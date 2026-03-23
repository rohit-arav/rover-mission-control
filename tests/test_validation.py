from datetime import datetime, timezone

from backend.schemas import TelemetryIn
from backend.validation import evaluate_rules


def _packet(**overrides) -> TelemetryIn:
    payload = {
        "vehicle_id": "rover_1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "packet_seq": 10,
        "mode": "TRAVERSE",
        "fault_state": "NONE",
        "battery_percent": 50.0,
        "battery_voltage": 24.8,
        "cpu_temp_c": 55.0,
        "motor_temp_c": 60.0,
        "speed_mps": 1.0,
        "position_x": 0.0,
        "position_y": 0.0,
        "signal_strength_db": -70.0,
    }
    payload.update(overrides)
    return TelemetryIn(**payload)


def test_low_battery_warning_rule():
    violations = evaluate_rules(_packet(battery_percent=15.0))
    types = {v.alert_type for v in violations}
    assert "LOW_BATTERY" in types


def test_critical_battery_rule():
    violations = evaluate_rules(_packet(battery_percent=8.0))
    types = {v.alert_type for v in violations}
    assert "CRITICAL_BATTERY" in types
    assert "LOW_BATTERY" not in types


def test_high_motor_temperature_rule():
    violations = evaluate_rules(_packet(motor_temp_c=90.0))
    types = {v.alert_type for v in violations}
    assert "HIGH_MOTOR_TEMP" in types


def test_safe_mode_violation_rule():
    violations = evaluate_rules(_packet(mode="SAFE_MODE", speed_mps=0.5))
    types = {v.alert_type for v in violations}
    assert "SAFE_MODE_VIOLATION" in types
