# 90-Second Demo Script

This project is a simulated rover mission-assurance platform.  
The rover sends telemetry every second to a FastAPI backend, which validates packets, stores mission history in SQLite, and evaluates rule-based safety checks.

The system separates two layers of monitoring:

- Alerts for deterministic rule violations, like low battery or safe-mode motion.
- Anomalies for unusual statistical patterns, like rapid motor temperature rise or sharp risk-score jumps.

The rover itself is adaptive. It computes a continuous risk score and transitions behavior across nominal, cautious, degraded, and protective states while preserving hard safety constraints.

On the dashboard, you can see:

- current rover status and risk breakdown,
- active alerts and recent alert history,
- recent anomalies with severity and scores,
- behavior timeline and telemetry stream.

In this demo, fault windows trigger overheating, battery stress, and signal degradation.  
You can watch the backend react in real time: alerts activate and resolve, anomalies are detected without spamming due to cooldown dedup, and rover behavior becomes more conservative as risk rises.

The result is a compact but realistic mission-control system that combines simulation, ingestion, rules, anomaly analytics, and operator monitoring.
