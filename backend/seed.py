from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine
from .models import TelemetryPacket, VehicleState


def seed_once(db: Session) -> None:
    now = datetime.now(timezone.utc)
    packet = TelemetryPacket(
        vehicle_id="rover_1",
        rover_timestamp=now,
        server_received_at=now,
        packet_seq=1,
        mode="IDLE",
        fault_state="NONE",
        battery_percent=100.0,
        battery_voltage=25.2,
        cpu_temp_c=45.0,
        motor_temp_c=42.0,
        speed_mps=0.0,
        position_x=0.0,
        position_y=0.0,
        signal_strength_db=-65.0,
    )
    db.add(packet)

    state = VehicleState(
        vehicle_id="rover_1",
        last_timestamp=now,
        server_received_at=now,
        last_packet_seq=1,
        mode="IDLE",
        fault_state="NONE",
        battery_percent=100.0,
        battery_voltage=25.2,
        cpu_temp_c=45.0,
        motor_temp_c=42.0,
        speed_mps=0.0,
        position_x=0.0,
        position_y=0.0,
        signal_strength_db=-65.0,
        overall_status="NOMINAL",
    )
    db.merge(state)
    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed_once(session)
        print("Seeded mission_control.db with initial rover data.")
    finally:
        session.close()
