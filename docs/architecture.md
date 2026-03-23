# Architecture Diagram

```mermaid
flowchart LR
    A[Rover Simulator<br/>simulator/rover_sim.py]
    B[FastAPI Ingestion Service<br/>backend/main.py]
    C[(SQLite Database<br/>mission_control.db)]
    D[Validation Rules<br/>backend/validation.py]
    E[Anomaly Detection<br/>backend/anomaly.py]
    F[Mission Control Dashboard<br/>dashboard/index.html]

    A -->|POST /telemetry| B
    B -->|store packets/state/alerts/anomalies| C
    B --> D
    B --> E
    D -->|alert events| C
    E -->|anomaly events| C
    F -->|GET /status<br/>GET /alerts<br/>GET /anomalies<br/>GET /telemetry/recent| B
```

## Data Flow Summary

1. Simulator emits one telemetry packet per second.
2. Backend validates packet schema and mission rules.
3. Backend stores telemetry, updates vehicle state, manages alert lifecycle.
4. Backend runs anomaly checks using rolling history.
5. Dashboard polls backend APIs and renders operator-facing mission status.
