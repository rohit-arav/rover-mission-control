from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Mode(str, Enum):
    IDLE = "IDLE"
    TRAVERSE = "TRAVERSE"
    SAFE_MODE = "SAFE_MODE"


class FaultState(str, Enum):
    NONE = "NONE"
    LOW_BATTERY = "LOW_BATTERY"
    OVERHEAT = "OVERHEAT"
    SIGNAL_LOSS = "SIGNAL_LOSS"


class BehaviorState(str, Enum):
    NOMINAL = "NOMINAL"
    CAUTIOUS = "CAUTIOUS"
    DEGRADED = "DEGRADED"
    PROTECTIVE = "PROTECTIVE"


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class OverallStatus(str, Enum):
    NOMINAL = "NOMINAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class TelemetryIn(BaseModel):
    vehicle_id: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    packet_seq: int = Field(ge=0)
    mode: Mode
    behavior_state: BehaviorState = BehaviorState.NOMINAL
    risk_score: float = Field(default=0.0, ge=0.0, le=1.0)
    battery_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    thermal_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    signal_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    context_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    fault_state: FaultState
    battery_percent: float = Field(ge=0, le=100)
    battery_voltage: float
    cpu_temp_c: float
    motor_temp_c: float
    speed_mps: float = Field(ge=0)
    position_x: float
    position_y: float
    signal_strength_db: float


class TelemetryStored(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vehicle_id: str
    timestamp: datetime
    server_received_at: datetime
    packet_seq: int
    mode: Mode
    behavior_state: BehaviorState
    risk_score: float
    battery_risk: float
    thermal_risk: float
    signal_risk: float
    context_risk: float
    fault_state: FaultState
    battery_percent: float
    battery_voltage: float
    cpu_temp_c: float
    motor_temp_c: float
    speed_mps: float
    position_x: float
    position_y: float
    signal_strength_db: float


class TelemetryRecentResponse(BaseModel):
    count: int
    items: list[TelemetryStored]


class AlertItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: str
    alert_type: str
    severity: Severity
    message: str
    is_active: bool
    first_triggered_at: datetime
    last_triggered_at: datetime
    resolved_at: datetime | None


class AlertsResponse(BaseModel):
    count: int
    items: list[AlertItem]


class AnomalyItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: str
    anomaly_type: str
    severity: Severity
    message: str
    score: float
    packet_seq: int
    rover_timestamp: datetime
    detected_at: datetime


class AnomaliesResponse(BaseModel):
    count: int
    items: list[AnomalyItem]


class StatusResponse(BaseModel):
    vehicle_id: str
    last_timestamp: datetime
    server_received_at: datetime
    latency_ms: int
    last_packet_seq: int
    mode: Mode
    behavior_state: BehaviorState
    risk_score: float
    battery_risk: float
    thermal_risk: float
    signal_risk: float
    context_risk: float
    fault_state: FaultState
    battery_percent: float
    battery_voltage: float
    cpu_temp_c: float
    motor_temp_c: float
    speed_mps: float
    position_x: float
    position_y: float
    signal_strength_db: float
    overall_status: OverallStatus
    active_alert_count: int


class IngestResponse(BaseModel):
    accepted: bool
    vehicle_id: str
    packet_seq: int
    alert_count: int
    overall_status: OverallStatus
    server_received_at: datetime
