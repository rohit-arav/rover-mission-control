from dataclasses import dataclass
from statistics import mean, pstdev

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import TelemetryPacket
from .schemas import Severity

WINDOW_SIZE = 20
ZSCORE_THRESHOLD = 2.5
ZSCORE_CRITICAL_THRESHOLD = 4.0

MOTOR_DELTA_WARNING = 1.8
MOTOR_DELTA_CRITICAL = 3.0

BATTERY_DROP_WARNING = 0.35
BATTERY_DROP_CRITICAL = 0.75

SIGNAL_DROP_WARNING = 1.8
SIGNAL_DROP_CRITICAL = 3.5

RISK_JUMP_WARNING = 0.25
RISK_JUMP_CRITICAL = 0.55


@dataclass
class AnomalyDetection:
    anomaly_type: str
    severity: Severity
    message: str
    score: float


def _zscore(current: float, baseline: list[float]) -> float:
    if len(baseline) < 4:
        return 0.0
    sigma = pstdev(baseline)
    if sigma < 1e-9:
        return 0.0
    return (current - mean(baseline)) / sigma


def _delta_series(rows_asc: list[TelemetryPacket], attr: str) -> list[float]:
    if len(rows_asc) < 2:
        return []
    series: list[float] = []
    for idx in range(1, len(rows_asc)):
        current = getattr(rows_asc[idx], attr)
        previous = getattr(rows_asc[idx - 1], attr)
        series.append(float(current) - float(previous))
    return series


def _anomaly_severity(delta: float, critical_delta: float, z_value: float) -> Severity:
    if delta >= critical_delta or z_value >= ZSCORE_CRITICAL_THRESHOLD:
        return Severity.CRITICAL
    return Severity.WARNING


def detect_anomalies(db: Session, current_row: TelemetryPacket) -> list[AnomalyDetection]:
    history_desc = (
        db.execute(
            select(TelemetryPacket)
            .where(
                TelemetryPacket.vehicle_id == current_row.vehicle_id,
                TelemetryPacket.id < current_row.id,
            )
            .order_by(TelemetryPacket.id.desc())
            .limit(WINDOW_SIZE)
        )
        .scalars()
        .all()
    )
    if not history_desc:
        return []

    history_asc = list(reversed(history_desc))
    previous = history_desc[0]
    anomalies: list[AnomalyDetection] = []

    motor_delta = current_row.motor_temp_c - previous.motor_temp_c
    motor_baseline = [d for d in _delta_series(history_asc, "motor_temp_c") if d > 0]
    motor_baseline_mean = mean(motor_baseline) if motor_baseline else 0.0
    motor_z = _zscore(motor_delta, motor_baseline)
    if motor_delta >= MOTOR_DELTA_WARNING or motor_z >= ZSCORE_THRESHOLD:
        anomalies.append(
            AnomalyDetection(
                anomaly_type="MOTOR_TEMP_RISE_SPIKE",
                severity=_anomaly_severity(
                    delta=motor_delta,
                    critical_delta=MOTOR_DELTA_CRITICAL,
                    z_value=motor_z,
                ),
                message=(
                    "Motor temperature rose faster than recent baseline "
                    f"(delta={motor_delta:.2f}C vs baseline={motor_baseline_mean:.2f}C)."
                ),
                score=round(max(motor_delta, motor_z), 3),
            )
        )

    battery_drop = previous.battery_percent - current_row.battery_percent
    battery_baseline = [(-d) for d in _delta_series(history_asc, "battery_percent") if d < 0]
    battery_baseline_mean = mean(battery_baseline) if battery_baseline else 0.0
    battery_z = _zscore(battery_drop, battery_baseline)
    if battery_drop >= BATTERY_DROP_WARNING or battery_z >= ZSCORE_THRESHOLD:
        anomalies.append(
            AnomalyDetection(
                anomaly_type="BATTERY_DRAIN_ANOMALY",
                severity=_anomaly_severity(
                    delta=battery_drop,
                    critical_delta=BATTERY_DROP_CRITICAL,
                    z_value=battery_z,
                ),
                message=(
                    "Battery charge dropped faster than expected "
                    f"(delta={battery_drop:.3f}% vs baseline={battery_baseline_mean:.3f}%)."
                ),
                score=round(max(battery_drop, battery_z), 3),
            )
        )

    signal_drop = previous.signal_strength_db - current_row.signal_strength_db
    signal_baseline = [(-d) for d in _delta_series(history_asc, "signal_strength_db") if d < 0]
    signal_baseline_mean = mean(signal_baseline) if signal_baseline else 0.0
    signal_z = _zscore(signal_drop, signal_baseline)
    if signal_drop >= SIGNAL_DROP_WARNING or signal_z >= ZSCORE_THRESHOLD:
        anomalies.append(
            AnomalyDetection(
                anomaly_type="SIGNAL_DROP_ANOMALY",
                severity=_anomaly_severity(
                    delta=signal_drop,
                    critical_delta=SIGNAL_DROP_CRITICAL,
                    z_value=signal_z,
                ),
                message=(
                    "Signal strength decreased sharply relative to recent packets "
                    f"(delta={signal_drop:.2f}dB vs baseline={signal_baseline_mean:.2f}dB)."
                ),
                score=round(max(signal_drop, signal_z), 3),
            )
        )

    risk_jump = current_row.risk_score - previous.risk_score
    risk_baseline = [d for d in _delta_series(history_asc, "risk_score") if d > 0]
    risk_baseline_mean = mean(risk_baseline) if risk_baseline else 0.0
    risk_z = _zscore(risk_jump, risk_baseline)
    if risk_jump >= RISK_JUMP_WARNING or risk_z >= ZSCORE_THRESHOLD:
        anomalies.append(
            AnomalyDetection(
                anomaly_type="RISK_SCORE_JUMP",
                severity=_anomaly_severity(
                    delta=risk_jump,
                    critical_delta=RISK_JUMP_CRITICAL,
                    z_value=risk_z,
                ),
                message=(
                    "Overall rover risk increased sharply over a short interval "
                    f"(delta={risk_jump:.3f} vs baseline={risk_baseline_mean:.3f})."
                ),
                score=round(max(risk_jump, risk_z), 3),
            )
        )

    return anomalies
