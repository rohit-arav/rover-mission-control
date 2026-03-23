import argparse
import math
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import requests


@dataclass
class RoverState:
    vehicle_id: str = "rover_1"
    packet_seq: int = 0
    mode: str = "TRAVERSE"
    behavior_state: str = "NOMINAL"
    risk_score: float = 0.0
    battery_risk: float = 0.0
    thermal_risk: float = 0.0
    signal_risk: float = 0.0
    context_risk: float = 0.0
    fault_state: str = "NONE"
    battery_percent: float = 100.0
    battery_voltage: float = 25.2
    cpu_temp_c: float = 48.0
    motor_temp_c: float = 45.0
    speed_mps: float = 1.2
    position_x: float = 0.0
    position_y: float = 0.0
    signal_strength_db: float = -68.0


class RoverSimulator:
    def __init__(self) -> None:
        self.state = RoverState()
        self.battery_reserve_percent = 5.0
        self.battery_depleted_percent = 0.5

    def _fault_window(self, seq: int) -> str:
        window = ((seq - 1) % 100) + 1
        if 41 <= window <= 60:
            return "OVERHEAT"
        if 61 <= window <= 80:
            return "LOW_BATTERY"
        if 81 <= window <= 100:
            return "SIGNAL_LOSS"
        return "NONE"

    def _clamp(self, value: float, low: float, high: float) -> float:
        return max(low, min(value, high))

    def _target_mode_from_behavior(self, behavior_state: str) -> str:
        if behavior_state == "PROTECTIVE":
            return "SAFE_MODE"
        if behavior_state == "DEGRADED":
            return "IDLE"
        return "TRAVERSE"

    def _choose_behavior_state(self, score: float) -> str:
        current = self.state.behavior_state
        if current == "PROTECTIVE":
            if score < 0.68:
                return "DEGRADED"
            return "PROTECTIVE"
        if current == "DEGRADED":
            if score >= 0.78:
                return "PROTECTIVE"
            if score < 0.42:
                return "CAUTIOUS"
            return "DEGRADED"
        if current == "CAUTIOUS":
            if score >= 0.58:
                return "DEGRADED"
            if score < 0.18:
                return "NOMINAL"
            return "CAUTIOUS"
        if score >= 0.32:
            return "CAUTIOUS"
        return "NOMINAL"

    def _compute_risk_components(self, fault: str) -> tuple[float, float, float, float]:
        battery_risk = self._clamp((35.0 - self.state.battery_percent) / 35.0, 0.0, 1.0)
        motor_risk = self._clamp((self.state.motor_temp_c - 70.0) / 35.0, 0.0, 1.0)
        cpu_risk = self._clamp((self.state.cpu_temp_c - 70.0) / 25.0, 0.0, 1.0)
        signal_risk = self._clamp((-85.0 - self.state.signal_strength_db) / 25.0, 0.0, 1.0)
        thermal_risk = self._clamp(0.7 * motor_risk + 0.3 * cpu_risk, 0.0, 1.0)
        context_risk = {
            "NONE": 0.0,
            "OVERHEAT": 0.2,
            "LOW_BATTERY": 0.22,
            "SIGNAL_LOSS": 0.16,
        }.get(fault, 0.0)
        return battery_risk, thermal_risk, signal_risk, context_risk

    def step(self) -> dict:
        self.state.packet_seq += 1
        seq = self.state.packet_seq
        fault = self._fault_window(seq)
        self.state.fault_state = fault

        battery_risk, thermal_risk, signal_risk, context_risk = self._compute_risk_components(fault)
        self.state.battery_risk = round(battery_risk, 3)
        self.state.thermal_risk = round(thermal_risk, 3)
        self.state.signal_risk = round(signal_risk, 3)
        self.state.context_risk = round(context_risk, 3)

        target_risk = self._clamp(
            0.35 * battery_risk + 0.35 * thermal_risk + 0.15 * signal_risk + 0.15 * context_risk,
            0.0,
            1.0,
        )
        self.state.risk_score = round((0.7 * self.state.risk_score + 0.3 * target_risk), 3)
        self.state.behavior_state = self._choose_behavior_state(self.state.risk_score)

        target_mode = self._target_mode_from_behavior(self.state.behavior_state)
        if fault == "LOW_BATTERY" and self.state.battery_percent < 18:
            target_mode = "SAFE_MODE"
        if seq % 12 <= 2 and target_mode == "TRAVERSE":
            target_mode = "IDLE"
        if self.state.battery_percent <= self.battery_reserve_percent:
            # Preserve a minimum reserve: rover enters protective safe mode.
            self.state.behavior_state = "PROTECTIVE"
            target_mode = "SAFE_MODE"
        self.state.mode = target_mode

        target_speed_by_behavior = {
            "NOMINAL": 1.2,
            "CAUTIOUS": 0.85,
            "DEGRADED": 0.45,
            "PROTECTIVE": 0.0,
        }
        target_speed = target_speed_by_behavior[self.state.behavior_state]
        if self.state.mode == "IDLE":
            target_speed = min(target_speed, 0.1)
        if self.state.mode == "SAFE_MODE":
            target_speed = 0.0
        if self.state.battery_percent <= self.battery_reserve_percent:
            target_speed = 0.0

        if fault == "OVERHEAT":
            target_speed = min(target_speed, 0.6)
        elif fault == "LOW_BATTERY":
            target_speed = min(target_speed, 0.35)
        elif fault == "SIGNAL_LOSS":
            target_speed = min(target_speed, 0.75)

        # Rate-limit speed transitions for smoother dynamics.
        max_speed_delta = 0.25
        speed_delta = self._clamp(target_speed - self.state.speed_mps, -max_speed_delta, max_speed_delta)
        self.state.speed_mps += speed_delta

        load_factor = self._clamp(self.state.speed_mps / 1.4, 0.0, 1.0)
        behavior_power_mult = {
            "NOMINAL": 1.0,
            "CAUTIOUS": 0.92,
            "DEGRADED": 0.8,
            "PROTECTIVE": 0.65,
        }[self.state.behavior_state]

        # Slower baseline drain so missions run longer than a few minutes.
        base_battery_drain = 0.012 + 0.06 * load_factor
        if fault == "LOW_BATTERY":
            base_battery_drain += 0.09
        if self.state.mode == "SAFE_MODE" and fault != "LOW_BATTERY":
            # Solar-like trickle recovery while safe and low activity.
            base_battery_drain -= 0.018
        if self.state.battery_percent <= self.battery_depleted_percent:
            # Depleted battery: no driving, heartbeat-only behavior.
            base_battery_drain = min(base_battery_drain, -0.01)
            self.state.mode = "SAFE_MODE"
            self.state.behavior_state = "PROTECTIVE"
            self.state.speed_mps = 0.0

        self.state.battery_percent -= base_battery_drain * behavior_power_mult

        motor_delta = (-0.24 + 0.9 * load_factor)
        if fault == "OVERHEAT":
            motor_delta += 1.05
        self.state.motor_temp_c += motor_delta

        cpu_delta = (-0.08 + 0.32 * load_factor)
        if fault == "OVERHEAT":
            cpu_delta += 0.24
        self.state.cpu_temp_c += cpu_delta

        signal_delta = math.sin(seq / 9.0) * 0.22
        if fault == "SIGNAL_LOSS":
            signal_delta -= 1.35
        elif fault == "OVERHEAT":
            signal_delta += 0.05
        self.state.signal_strength_db += signal_delta

        # Keep one deterministic safe-mode violation for rule demoing.
        if seq % 55 == 0 and self.state.battery_percent > self.battery_reserve_percent:
            self.state.mode = "SAFE_MODE"
            self.state.speed_mps = 0.25

        self.state.battery_percent = max(0.0, self.state.battery_percent)
        self.state.battery_voltage = 22.0 + (self.state.battery_percent / 100.0) * 3.2
        self.state.cpu_temp_c = max(35.0, min(self.state.cpu_temp_c, 98.0))
        self.state.motor_temp_c = max(30.0, min(self.state.motor_temp_c, 120.0))
        self.state.signal_strength_db = max(-120.0, min(self.state.signal_strength_db, -40.0))

        heading = seq / 14.0
        self.state.position_x += self.state.speed_mps * math.cos(heading)
        self.state.position_y += self.state.speed_mps * math.sin(heading)

        rover_timestamp = datetime.now(timezone.utc)
        if 90 <= (((seq - 1) % 100) + 1) <= 100:
            # Simulate delayed telemetry by backdating the rover packet time.
            rover_timestamp = rover_timestamp - timedelta(seconds=3.5)
        if seq % 120 == 110:
            # Simulate a rover clock rollback event.
            rover_timestamp = rover_timestamp - timedelta(seconds=5)

        return {
            "vehicle_id": self.state.vehicle_id,
            "timestamp": rover_timestamp.isoformat(),
            "packet_seq": self.state.packet_seq,
            "mode": self.state.mode,
            "behavior_state": self.state.behavior_state,
            "risk_score": round(self.state.risk_score, 3),
            "battery_risk": self.state.battery_risk,
            "thermal_risk": self.state.thermal_risk,
            "signal_risk": self.state.signal_risk,
            "context_risk": self.state.context_risk,
            "fault_state": self.state.fault_state,
            "battery_percent": round(self.state.battery_percent, 2),
            "battery_voltage": round(self.state.battery_voltage, 2),
            "cpu_temp_c": round(self.state.cpu_temp_c, 2),
            "motor_temp_c": round(self.state.motor_temp_c, 2),
            "speed_mps": round(self.state.speed_mps, 2),
            "position_x": round(self.state.position_x, 2),
            "position_y": round(self.state.position_y, 2),
            "signal_strength_db": round(self.state.signal_strength_db, 2),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Rover telemetry simulator")
    parser.add_argument(
        "--backend-url",
        default="http://127.0.0.1:8000/telemetry",
        help="Telemetry ingestion endpoint",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Seconds between packets",
    )
    args = parser.parse_args()

    sim = RoverSimulator()
    print(f"Sending telemetry to {args.backend_url} every {args.interval}s")
    while True:
        packet = sim.step()
        try:
            response = requests.post(args.backend_url, json=packet, timeout=5)
            response.raise_for_status()
            print(
                f"seq={packet['packet_seq']} mode={packet['mode']} "
                f"behavior={packet['behavior_state']} risk={packet['risk_score']} "
                f"risk_parts(b={packet['battery_risk']},t={packet['thermal_risk']},"
                f"s={packet['signal_risk']},c={packet['context_risk']}) "
                f"battery={packet['battery_percent']}% "
                f"motor={packet['motor_temp_c']}C signal={packet['signal_strength_db']}dB"
            )
        except requests.RequestException as exc:
            print(f"send_failed seq={packet['packet_seq']} error={exc}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
