from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.main import app
from backend.models import Alert, AnomalyEvent, TelemetryPacket, VehicleState


def _sample_packet(**overrides):
    packet = {
        "vehicle_id": "rover_1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "packet_seq": 1,
        "mode": "TRAVERSE",
        "fault_state": "NONE",
        "battery_percent": 82.4,
        "battery_voltage": 24.7,
        "cpu_temp_c": 58.2,
        "motor_temp_c": 61.9,
        "speed_mps": 1.3,
        "position_x": 104.2,
        "position_y": 88.7,
        "signal_strength_db": -71.0,
    }
    packet.update(overrides)
    return packet


def test_ingestion_persists_telemetry_and_updates_state():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        response = client.post("/telemetry", json=_sample_packet())
        assert response.status_code == 200
        body = response.json()
        assert body["accepted"] is True
        assert body["vehicle_id"] == "rover_1"
        assert body["overall_status"] == "NOMINAL"

        status_response = client.get("/status")
        assert status_response.status_code == 200
        status_body = status_response.json()
        assert status_body["behavior_state"] == "NOMINAL"
        assert status_body["risk_score"] == 0.0
        assert status_body["battery_risk"] == 0.0
        assert status_body["thermal_risk"] == 0.0
        assert status_body["signal_risk"] == 0.0
        assert status_body["context_risk"] == 0.0

        db = TestingSessionLocal()
        try:
            telemetry_count = db.query(TelemetryPacket).count()
            assert telemetry_count == 1

            state = db.get(VehicleState, "rover_1")
            assert state is not None
            assert state.last_packet_seq == 1
            assert state.overall_status == "NOMINAL"
            assert state.behavior_state == "NOMINAL"
            assert state.risk_score == 0.0
            assert state.battery_risk == 0.0
            assert state.thermal_risk == 0.0
            assert state.signal_risk == 0.0
            assert state.context_risk == 0.0

            active_alerts = (
                db.query(Alert)
                .filter(Alert.vehicle_id == "rover_1", Alert.is_active.is_(True))
                .count()
            )
            assert active_alerts == 0
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_ingestion_stores_behavior_state_and_risk_score():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        response = client.post(
            "/telemetry",
            json=_sample_packet(
                behavior_state="CAUTIOUS",
                risk_score=0.46,
                battery_risk=0.4,
                thermal_risk=0.5,
                signal_risk=0.2,
                context_risk=0.1,
            ),
        )
        assert response.status_code == 200

        status_response = client.get("/status")
        assert status_response.status_code == 200
        status_body = status_response.json()
        assert status_body["behavior_state"] == "CAUTIOUS"
        assert status_body["risk_score"] == 0.46
        assert status_body["battery_risk"] == 0.4
        assert status_body["thermal_risk"] == 0.5
        assert status_body["signal_risk"] == 0.2
        assert status_body["context_risk"] == 0.1

        db = TestingSessionLocal()
        try:
            row = db.query(TelemetryPacket).first()
            assert row is not None
            assert row.behavior_state == "CAUTIOUS"
            assert row.risk_score == 0.46
            assert row.battery_risk == 0.4
            assert row.thermal_risk == 0.5
            assert row.signal_risk == 0.2
            assert row.context_risk == 0.1
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_out_of_order_packet_triggers_alert():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        first = client.post("/telemetry", json=_sample_packet(packet_seq=10))
        assert first.status_code == 200

        second = client.post("/telemetry", json=_sample_packet(packet_seq=9))
        assert second.status_code == 200
        assert second.json()["overall_status"] == "CRITICAL"

        db = TestingSessionLocal()
        try:
            alert = (
                db.query(Alert)
                .filter(
                    Alert.vehicle_id == "rover_1",
                    Alert.alert_type == "OUT_OF_ORDER_PACKET",
                    Alert.is_active.is_(True),
                )
                .first()
            )
            assert alert is not None
            assert alert.severity == "CRITICAL"
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_late_packet_triggers_alert():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        late_ts = (datetime.now(timezone.utc) - timedelta(seconds=3)).isoformat()
        response = client.post("/telemetry", json=_sample_packet(packet_seq=1, timestamp=late_ts))
        assert response.status_code == 200
        assert response.json()["overall_status"] == "WARNING"

        db = TestingSessionLocal()
        try:
            alert = (
                db.query(Alert)
                .filter(
                    Alert.vehicle_id == "rover_1",
                    Alert.alert_type == "LATE_PACKET",
                    Alert.is_active.is_(True),
                )
                .first()
            )
            assert alert is not None
            assert alert.severity == "WARNING"
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_time_rollback_triggers_alert():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        ts_a = datetime.now(timezone.utc)
        ts_b = ts_a - timedelta(seconds=1)

        first = client.post("/telemetry", json=_sample_packet(packet_seq=1, timestamp=ts_a.isoformat()))
        assert first.status_code == 200

        second = client.post("/telemetry", json=_sample_packet(packet_seq=2, timestamp=ts_b.isoformat()))
        assert second.status_code == 200
        assert second.json()["overall_status"] == "CRITICAL"

        db = TestingSessionLocal()
        try:
            alert = (
                db.query(Alert)
                .filter(
                    Alert.vehicle_id == "rover_1",
                    Alert.alert_type == "TIME_ROLLED_BACK",
                    Alert.is_active.is_(True),
                )
                .first()
            )
            assert alert is not None
            assert alert.severity == "CRITICAL"
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_risk_jump_creates_anomaly_event():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        t0 = datetime.now(timezone.utc)
        t1 = t0 + timedelta(seconds=1)

        first = client.post(
            "/telemetry",
            json=_sample_packet(packet_seq=1, timestamp=t0.isoformat(), risk_score=0.10),
        )
        assert first.status_code == 200

        second = client.post(
            "/telemetry",
            json=_sample_packet(packet_seq=2, timestamp=t1.isoformat(), risk_score=0.6),
        )
        assert second.status_code == 200

        anomalies_res = client.get("/anomalies?limit=50")
        assert anomalies_res.status_code == 200
        items = anomalies_res.json()["items"]
        assert any(item["anomaly_type"] == "RISK_SCORE_JUMP" for item in items)

        db = TestingSessionLocal()
        try:
            event = (
                db.query(AnomalyEvent)
                .filter(
                    AnomalyEvent.vehicle_id == "rover_1",
                    AnomalyEvent.anomaly_type == "RISK_SCORE_JUMP",
                )
                .first()
            )
            assert event is not None
            assert event.severity == "WARNING"
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_large_risk_jump_creates_critical_anomaly():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        t0 = datetime.now(timezone.utc)
        t1 = t0 + timedelta(seconds=1)

        first = client.post(
            "/telemetry",
            json=_sample_packet(packet_seq=1, timestamp=t0.isoformat(), risk_score=0.05),
        )
        assert first.status_code == 200

        second = client.post(
            "/telemetry",
            json=_sample_packet(packet_seq=2, timestamp=t1.isoformat(), risk_score=0.9),
        )
        assert second.status_code == 200

        db = TestingSessionLocal()
        try:
            event = (
                db.query(AnomalyEvent)
                .filter(
                    AnomalyEvent.vehicle_id == "rover_1",
                    AnomalyEvent.anomaly_type == "RISK_SCORE_JUMP",
                )
                .order_by(AnomalyEvent.id.desc())
                .first()
            )
            assert event is not None
            assert event.severity == "CRITICAL"
        finally:
            db.close()
            app.dependency_overrides.clear()


def test_anomaly_cooldown_deduplicates_repeated_type():
    with TemporaryDirectory() as td:
        db_url = f"sqlite:///{Path(td) / 'test.db'}"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        from backend.main import get_db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        base_ts = datetime.now(timezone.utc)
        client.post(
            "/telemetry",
            json=_sample_packet(packet_seq=1, timestamp=base_ts.isoformat(), risk_score=0.1),
        )
        client.post(
            "/telemetry",
            json=_sample_packet(
                packet_seq=2,
                timestamp=(base_ts + timedelta(seconds=1)).isoformat(),
                risk_score=0.6,
            ),
        )
        client.post(
            "/telemetry",
            json=_sample_packet(
                packet_seq=3,
                timestamp=(base_ts + timedelta(seconds=2)).isoformat(),
                risk_score=0.95,
            ),
        )

        db = TestingSessionLocal()
        try:
            count = (
                db.query(AnomalyEvent)
                .filter(
                    AnomalyEvent.vehicle_id == "rover_1",
                    AnomalyEvent.anomaly_type == "RISK_SCORE_JUMP",
                )
                .count()
            )
            assert count == 1
        finally:
            db.close()
            app.dependency_overrides.clear()
