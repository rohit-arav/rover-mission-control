# Mission Control Rover Simulator

Mission Control is a mission-style rover telemetry and assurance platform. A simulated rover streams telemetry to a FastAPI backend, where packets are validated, stored, checked against operational rules, analyzed for anomalies, and surfaced on a ground-control dashboard for live monitoring.

## Architecture

`Rover Simulator` -> `FastAPI Ingestion Service` -> `SQLite` -> `Rules + Anomaly Detection` -> `Dashboard`

See `docs/architecture.md` for a simple diagram.

## Core Features

- **Telemetry simulation**: rover emits packeted telemetry every second.
- **Adaptive rover behavior**: `behavior_state` and `risk_score` adjust rover decisions under stress.
- **Validation rules**: mission-style checks with alert lifecycle management.
- **Timing validation**: late packet and time rollback detection.
- **Anomaly detection**: rolling trend analysis with z-score + spike checks.
- **Anomaly quality controls**: severity policy (`WARNING`/`CRITICAL`) and 8s cooldown dedup.
- **Operations dashboard**: status, alerts, anomaly feed, behavior timeline, telemetry history.

## Tech Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- HTML/CSS/JavaScript
- pytest

## Project Layout

```text
mission-control/
├── backend/
│   ├── anomaly.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── database.py
│   ├── validation.py
│   └── seed.py
├── simulator/
│   └── rover_sim.py
├── dashboard/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── docs/
│   ├── architecture.md
│   └── demo-script.md
├── tests/
│   ├── test_ingestion.py
│   └── test_validation.py
└── requirements.txt
```

## Quick Start

From `mission-control/`:

1) Create and activate a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2) Install dependencies

```bash
pip install -r requirements.txt
```

3) Run backend

```bash
uvicorn backend.main:app --reload
```

4) Run simulator (separate terminal)

```bash
source .venv/bin/activate
python simulator/rover_sim.py
```

5) Run dashboard static server (separate terminal)

```bash
python -m http.server 8080 --directory dashboard
```

Open `http://127.0.0.1:8080`.

## API Endpoints

- `POST /telemetry` ingest telemetry packet
- `GET /status` latest rover status and risk breakdown
- `GET /alerts?limit=100` recent alerts (`1..200`)
- `GET /anomalies?limit=100` recent anomaly events (`1..200`)
- `GET /telemetry/recent?limit=50` recent telemetry (`1..200`)

## Demo Scenarios

- Overheating window (`OVERHEAT` fault) triggers thermal alerts/anomalies
- Low-battery stress and reserve protection (`SAFE_MODE` protective behavior)
- Signal degradation (`SIGNAL_LOSS` fault) triggers weak-signal checks/anomalies
- Late packet detection (`LATE_PACKET`) via backdated rover timestamps
- Out-of-order packet detection (`OUT_OF_ORDER_PACKET`)
- Time rollback detection (`TIME_ROLLED_BACK`)
- Risk score jump anomaly with severity escalation and cooldown dedup

## Alerts vs Anomalies

- **Alerts**: deterministic mission-rule violations with active/resolved lifecycle
- **Anomalies**: statistically unusual observations with event-style logging

## Tests

```bash
source .venv/bin/activate
pytest
```

## Safe Push Check

Use the helper script before pushing to avoid publishing from the wrong GitHub account.

```bash
./scripts/safe-push.sh rohit-arav
```

It verifies:

- current `gh` authenticated user
- `origin` remote owner
- current branch target

If owner/account do not match, it stops with fix instructions instead of pushing.
