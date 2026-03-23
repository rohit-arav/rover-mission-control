from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TelemetryPacket(Base):
    __tablename__ = "telemetry_packets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    rover_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    server_received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    packet_seq: Mapped[int] = mapped_column(Integer, index=True)
    mode: Mapped[str] = mapped_column(String(32))
    behavior_state: Mapped[str] = mapped_column(String(32), default="NOMINAL")
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    battery_risk: Mapped[float] = mapped_column(Float, default=0.0)
    thermal_risk: Mapped[float] = mapped_column(Float, default=0.0)
    signal_risk: Mapped[float] = mapped_column(Float, default=0.0)
    context_risk: Mapped[float] = mapped_column(Float, default=0.0)
    fault_state: Mapped[str] = mapped_column(String(32))
    battery_percent: Mapped[float] = mapped_column(Float)
    battery_voltage: Mapped[float] = mapped_column(Float)
    cpu_temp_c: Mapped[float] = mapped_column(Float)
    motor_temp_c: Mapped[float] = mapped_column(Float)
    speed_mps: Mapped[float] = mapped_column(Float)
    position_x: Mapped[float] = mapped_column(Float)
    position_y: Mapped[float] = mapped_column(Float)
    signal_strength_db: Mapped[float] = mapped_column(Float)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    alert_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    first_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    anomaly_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(255))
    score: Mapped[float] = mapped_column(Float)
    packet_seq: Mapped[int] = mapped_column(Integer, index=True)
    rover_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class VehicleState(Base):
    __tablename__ = "vehicle_state"

    vehicle_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    last_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    server_received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_packet_seq: Mapped[int] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(32))
    behavior_state: Mapped[str] = mapped_column(String(32), default="NOMINAL")
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    battery_risk: Mapped[float] = mapped_column(Float, default=0.0)
    thermal_risk: Mapped[float] = mapped_column(Float, default=0.0)
    signal_risk: Mapped[float] = mapped_column(Float, default=0.0)
    context_risk: Mapped[float] = mapped_column(Float, default=0.0)
    fault_state: Mapped[str] = mapped_column(String(32))
    battery_percent: Mapped[float] = mapped_column(Float)
    battery_voltage: Mapped[float] = mapped_column(Float)
    cpu_temp_c: Mapped[float] = mapped_column(Float)
    motor_temp_c: Mapped[float] = mapped_column(Float)
    speed_mps: Mapped[float] = mapped_column(Float)
    position_x: Mapped[float] = mapped_column(Float)
    position_y: Mapped[float] = mapped_column(Float)
    signal_strength_db: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    overall_status: Mapped[str] = mapped_column(String(16), default="NOMINAL")
