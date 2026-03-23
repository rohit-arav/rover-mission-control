from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Alert
from .schemas import Severity, TelemetryIn


@dataclass
class RuleViolation:
    alert_type: str
    severity: Severity
    message: str


def evaluate_rules(packet: TelemetryIn) -> list[RuleViolation]:
    violations: list[RuleViolation] = []

    if packet.battery_percent < 10:
        violations.append(
            RuleViolation(
                alert_type="CRITICAL_BATTERY",
                severity=Severity.CRITICAL,
                message="Battery percent is below 10%",
            )
        )
    elif packet.battery_percent < 20:
        violations.append(
            RuleViolation(
                alert_type="LOW_BATTERY",
                severity=Severity.WARNING,
                message="Battery percent is below 20%",
            )
        )

    if packet.motor_temp_c > 85:
        violations.append(
            RuleViolation(
                alert_type="HIGH_MOTOR_TEMP",
                severity=Severity.WARNING,
                message="Motor temperature exceeds threshold",
            )
        )

    if packet.signal_strength_db < -90:
        violations.append(
            RuleViolation(
                alert_type="WEAK_SIGNAL",
                severity=Severity.WARNING,
                message="Signal strength is below threshold",
            )
        )

    if packet.mode == "SAFE_MODE" and packet.speed_mps > 0:
        violations.append(
            RuleViolation(
                alert_type="SAFE_MODE_VIOLATION",
                severity=Severity.CRITICAL,
                message="Rover is moving while in SAFE_MODE",
            )
        )

    return violations


def apply_alert_lifecycle(
    db: Session,
    vehicle_id: str,
    violations: list[RuleViolation],
    now: datetime,
) -> list[Alert]:
    active_alerts = db.execute(
        select(Alert).where(Alert.vehicle_id == vehicle_id, Alert.is_active.is_(True))
    ).scalars().all()

    active_by_type = {alert.alert_type: alert for alert in active_alerts}
    triggered_types = {violation.alert_type for violation in violations}

    for violation in violations:
        existing = active_by_type.get(violation.alert_type)
        if existing:
            existing.last_triggered_at = now
            existing.severity = violation.severity.value
            existing.message = violation.message
        else:
            db.add(
                Alert(
                    vehicle_id=vehicle_id,
                    alert_type=violation.alert_type,
                    severity=violation.severity.value,
                    message=violation.message,
                    is_active=True,
                    first_triggered_at=now,
                    last_triggered_at=now,
                    resolved_at=None,
                )
            )

    for active in active_alerts:
        if active.alert_type not in triggered_types:
            active.is_active = False
            active.resolved_at = now

    db.flush()
    return db.execute(
        select(Alert).where(Alert.vehicle_id == vehicle_id, Alert.is_active.is_(True))
    ).scalars().all()


def derive_overall_status(active_alerts: list[Alert]) -> str:
    severities = {alert.severity for alert in active_alerts}
    if "CRITICAL" in severities:
        return "CRITICAL"
    if "WARNING" in severities:
        return "WARNING"
    return "NOMINAL"
