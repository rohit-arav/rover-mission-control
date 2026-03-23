from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from .anomaly import detect_anomalies
from .database import Base, engine, get_db
from .models import Alert, AnomalyEvent, TelemetryPacket, VehicleState
from .schemas import (
    AnomaliesResponse,
    AnomalyItem,
    AlertsResponse,
    AlertItem,
    IngestResponse,
    Severity,
    StatusResponse,
    TelemetryIn,
    TelemetryRecentResponse,
    TelemetryStored,
)
from .validation import RuleViolation, apply_alert_lifecycle, derive_overall_status, evaluate_rules

LATE_PACKET_THRESHOLD_MS = 2000
ANOMALY_DEDUP_COOLDOWN_SECONDS = 8


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ensure_vehicle_state_columns() -> None:
    with engine.connect() as conn:
        rows = conn.execute(text("PRAGMA table_info(vehicle_state)")).fetchall()
        columns = {row[1] for row in rows}
        if "latency_ms" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN latency_ms INTEGER DEFAULT 0")
            )
        if "behavior_state" not in columns:
            conn.execute(
                text(
                    "ALTER TABLE vehicle_state ADD COLUMN behavior_state "
                    "TEXT DEFAULT 'NOMINAL'"
                )
            )
        if "risk_score" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN risk_score FLOAT DEFAULT 0.0")
            )
        if "battery_risk" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN battery_risk FLOAT DEFAULT 0.0")
            )
        if "thermal_risk" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN thermal_risk FLOAT DEFAULT 0.0")
            )
        if "signal_risk" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN signal_risk FLOAT DEFAULT 0.0")
            )
        if "context_risk" not in columns:
            conn.execute(
                text("ALTER TABLE vehicle_state ADD COLUMN context_risk FLOAT DEFAULT 0.0")
            )
        conn.commit()


def _ensure_telemetry_packet_columns() -> None:
    with engine.connect() as conn:
        rows = conn.execute(text("PRAGMA table_info(telemetry_packets)")).fetchall()
        columns = {row[1] for row in rows}
        if "behavior_state" not in columns:
            conn.execute(
                text(
                    "ALTER TABLE telemetry_packets ADD COLUMN behavior_state "
                    "TEXT DEFAULT 'NOMINAL'"
                )
            )
        if "risk_score" not in columns:
            conn.execute(
                text("ALTER TABLE telemetry_packets ADD COLUMN risk_score FLOAT DEFAULT 0.0")
            )
        if "battery_risk" not in columns:
            conn.execute(
                text("ALTER TABLE telemetry_packets ADD COLUMN battery_risk FLOAT DEFAULT 0.0")
            )
        if "thermal_risk" not in columns:
            conn.execute(
                text("ALTER TABLE telemetry_packets ADD COLUMN thermal_risk FLOAT DEFAULT 0.0")
            )
        if "signal_risk" not in columns:
            conn.execute(
                text("ALTER TABLE telemetry_packets ADD COLUMN signal_risk FLOAT DEFAULT 0.0")
            )
        if "context_risk" not in columns:
            conn.execute(
                text("ALTER TABLE telemetry_packets ADD COLUMN context_risk FLOAT DEFAULT 0.0")
            )
        conn.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_vehicle_state_columns()
    _ensure_telemetry_packet_columns()
    yield


app = FastAPI(title="Mission Control V1", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/telemetry", response_model=IngestResponse)
def ingest_telemetry(payload: TelemetryIn, db: Session = Depends(get_db)) -> IngestResponse:
    now = datetime.now(timezone.utc)
    state = db.get(VehicleState, payload.vehicle_id)
    payload_ts = _as_utc(payload.timestamp)
    latency_ms = int((now - payload_ts).total_seconds() * 1000)

    telemetry_row = TelemetryPacket(
        vehicle_id=payload.vehicle_id,
        rover_timestamp=payload_ts,
        server_received_at=now,
        packet_seq=payload.packet_seq,
        mode=payload.mode.value,
        behavior_state=payload.behavior_state.value,
        risk_score=payload.risk_score,
        battery_risk=payload.battery_risk,
        thermal_risk=payload.thermal_risk,
        signal_risk=payload.signal_risk,
        context_risk=payload.context_risk,
        fault_state=payload.fault_state.value,
        battery_percent=payload.battery_percent,
        battery_voltage=payload.battery_voltage,
        cpu_temp_c=payload.cpu_temp_c,
        motor_temp_c=payload.motor_temp_c,
        speed_mps=payload.speed_mps,
        position_x=payload.position_x,
        position_y=payload.position_y,
        signal_strength_db=payload.signal_strength_db,
    )
    db.add(telemetry_row)
    db.flush()

    anomaly_detections = detect_anomalies(db, telemetry_row)
    for detection in anomaly_detections:
        recent_same_type = (
            db.execute(
                select(AnomalyEvent)
                .where(
                    AnomalyEvent.vehicle_id == payload.vehicle_id,
                    AnomalyEvent.anomaly_type == detection.anomaly_type,
                )
                .order_by(AnomalyEvent.detected_at.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )
        if recent_same_type is not None:
            elapsed = (now - _as_utc(recent_same_type.detected_at)).total_seconds()
            if elapsed < ANOMALY_DEDUP_COOLDOWN_SECONDS:
                continue

        db.add(
            AnomalyEvent(
                vehicle_id=payload.vehicle_id,
                anomaly_type=detection.anomaly_type,
                severity=detection.severity.value,
                message=detection.message,
                score=detection.score,
                packet_seq=payload.packet_seq,
                rover_timestamp=payload_ts,
                detected_at=now,
            )
        )

    violations = evaluate_rules(payload)
    if latency_ms > LATE_PACKET_THRESHOLD_MS:
        violations.append(
            RuleViolation(
                alert_type="LATE_PACKET",
                severity=Severity.WARNING,
                message=f"Telemetry packet latency exceeds {LATE_PACKET_THRESHOLD_MS} ms",
            )
        )
    last_state_ts = _as_utc(state.last_timestamp) if state is not None else None
    if last_state_ts is not None and payload_ts < last_state_ts:
        violations.append(
            RuleViolation(
                alert_type="TIME_ROLLED_BACK",
                severity=Severity.CRITICAL,
                message=(
                    "Incoming rover timestamp is older than the last accepted "
                    "rover timestamp"
                ),
            )
        )
    if state is not None and payload.packet_seq <= state.last_packet_seq:
        violations.append(
            RuleViolation(
                alert_type="OUT_OF_ORDER_PACKET",
                severity=Severity.CRITICAL,
                message="Incoming packet sequence is not strictly increasing",
            )
        )
    active_alerts = apply_alert_lifecycle(db, payload.vehicle_id, violations, now)
    overall_status = derive_overall_status(active_alerts)

    if state is None:
        state = VehicleState(vehicle_id=payload.vehicle_id)
        db.add(state)

    state.last_timestamp = payload_ts
    state.server_received_at = now
    state.last_packet_seq = payload.packet_seq
    state.mode = payload.mode.value
    state.behavior_state = payload.behavior_state.value
    state.risk_score = payload.risk_score
    state.battery_risk = payload.battery_risk
    state.thermal_risk = payload.thermal_risk
    state.signal_risk = payload.signal_risk
    state.context_risk = payload.context_risk
    state.fault_state = payload.fault_state.value
    state.battery_percent = payload.battery_percent
    state.battery_voltage = payload.battery_voltage
    state.cpu_temp_c = payload.cpu_temp_c
    state.motor_temp_c = payload.motor_temp_c
    state.speed_mps = payload.speed_mps
    state.position_x = payload.position_x
    state.position_y = payload.position_y
    state.signal_strength_db = payload.signal_strength_db
    state.latency_ms = max(latency_ms, 0)
    state.overall_status = overall_status

    db.commit()

    return IngestResponse(
        accepted=True,
        vehicle_id=payload.vehicle_id,
        packet_seq=payload.packet_seq,
        alert_count=len(active_alerts),
        overall_status=overall_status,
        server_received_at=now,
    )


@app.get("/status", response_model=StatusResponse)
def get_status(db: Session = Depends(get_db)) -> StatusResponse:
    state = db.execute(select(VehicleState).limit(1)).scalars().first()
    if state is None:
        raise HTTPException(status_code=404, detail="No rover state available yet")

    active_alert_count = (
        db.query(Alert)
        .filter(Alert.vehicle_id == state.vehicle_id, Alert.is_active.is_(True))
        .count()
    )

    return StatusResponse(
        vehicle_id=state.vehicle_id,
        last_timestamp=state.last_timestamp,
        server_received_at=state.server_received_at,
        latency_ms=state.latency_ms,
        last_packet_seq=state.last_packet_seq,
        mode=state.mode,
        behavior_state=state.behavior_state,
        risk_score=state.risk_score,
        battery_risk=state.battery_risk,
        thermal_risk=state.thermal_risk,
        signal_risk=state.signal_risk,
        context_risk=state.context_risk,
        fault_state=state.fault_state,
        battery_percent=state.battery_percent,
        battery_voltage=state.battery_voltage,
        cpu_temp_c=state.cpu_temp_c,
        motor_temp_c=state.motor_temp_c,
        speed_mps=state.speed_mps,
        position_x=state.position_x,
        position_y=state.position_y,
        signal_strength_db=state.signal_strength_db,
        overall_status=state.overall_status,
        active_alert_count=active_alert_count,
    )


@app.get("/alerts", response_model=AlertsResponse)
def get_alerts(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> AlertsResponse:
    rows = (
        db.execute(select(Alert).order_by(desc(Alert.last_triggered_at)).limit(limit))
        .scalars()
        .all()
    )
    items = [AlertItem.model_validate(row) for row in rows]
    return AlertsResponse(count=len(items), items=items)


@app.get("/anomalies", response_model=AnomaliesResponse)
def get_anomalies(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> AnomaliesResponse:
    rows = (
        db.execute(
            select(AnomalyEvent)
            .order_by(desc(AnomalyEvent.detected_at), desc(AnomalyEvent.id))
            .limit(limit)
        )
        .scalars()
        .all()
    )
    items = [AnomalyItem.model_validate(row) for row in rows]
    return AnomaliesResponse(count=len(items), items=items)


@app.get("/telemetry/recent", response_model=TelemetryRecentResponse)
def get_telemetry_recent(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> TelemetryRecentResponse:
    rows = (
        db.execute(
            select(TelemetryPacket).order_by(
                desc(TelemetryPacket.rover_timestamp),
                desc(TelemetryPacket.id),
            ).limit(limit)
        )
        .scalars()
        .all()
    )

    items = [
        TelemetryStored(
            vehicle_id=row.vehicle_id,
            timestamp=row.rover_timestamp,
            server_received_at=row.server_received_at,
            packet_seq=row.packet_seq,
            mode=row.mode,
            behavior_state=row.behavior_state,
            risk_score=row.risk_score,
            battery_risk=row.battery_risk,
            thermal_risk=row.thermal_risk,
            signal_risk=row.signal_risk,
            context_risk=row.context_risk,
            fault_state=row.fault_state,
            battery_percent=row.battery_percent,
            battery_voltage=row.battery_voltage,
            cpu_temp_c=row.cpu_temp_c,
            motor_temp_c=row.motor_temp_c,
            speed_mps=row.speed_mps,
            position_x=row.position_x,
            position_y=row.position_y,
            signal_strength_db=row.signal_strength_db,
        )
        for row in rows
    ]

    return TelemetryRecentResponse(count=len(items), items=items)
