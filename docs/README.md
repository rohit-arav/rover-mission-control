# Rover Telemetry Monitoring System

A mission-style telemetry monitoring platform that simulates a rover sending real-time health data to a FastAPI backend for validation, alerting, anomaly detection, and dashboard-based operator monitoring.

The system models realistic rover behavior, enforces safety rules, detects unusual telemetry patterns, and provides a live mission control interface for tracking vehicle state.

---

## Demo

Real-time rover telemetry monitoring with alerts, anomaly detection, and adaptive behavior.

### 1. Status and Active Alerts

<p align="center">
  <img src="docs/media/demo1.gif" />
</p>

---

### 2. Alert History and Validation Events

<p align="center">
  <img src="docs/media/demo2.gif" />
</p>

---

### 3. Behavior Timeline and Risk Evolution

<p align="center">
  <img src="docs/media/demo3.gif" />
</p>

---

## Key Features

- Real-time rover telemetry simulator  
- FastAPI ingestion service with state tracking  
- Rule-based alert system with lifecycle management  
- Timing, sequence, and latency validation  
- Adaptive rover behavior with risk scoring  
- Rolling-window anomaly detection with severity levels  
- Alert history and anomaly timeline  
- Mission control dashboard UI  
- Automated tests for ingestion and validation rules  

---

## Architecture

Rover Simulator  
↓  
FastAPI Ingestion API  
↓  
SQLite Database  
↓  
Validation Rules + Alert Engine  
↓  
Anomaly Detection Layer  
↓  
Dashboard UI (HTML / JS)

The simulator emits telemetry packets every second.  
The backend validates packets, updates vehicle state, triggers alerts, and records anomaly events.  
The dashboard polls the API and displays current status, alerts, and telemetry history.

---

## Dashboard Overview

The dashboard displays live rover state including:

- Battery level  
- Motor temperature  
- Signal strength  
- Behavior state  
- Risk score  
- Packet latency  

Tables show:

- Active alerts  
- Alert history  
- Behavior timeline  
- Anomaly events  
- Recent telemetry packets  

---

## Demo Scenarios

The simulator injects fault conditions to demonstrate system behavior.

- Motor overheating  
- Low battery reserve protection  
- Weak signal  
- Late packet detection  
- Out-of-order packet detection  
- Timestamp rollback detection  
- Risk score spike anomaly  

These scenarios trigger alerts and anomaly events visible in the dashboard.

---

## Tech Stack

Backend  
- Python  
- FastAPI  
- SQLAlchemy  
- SQLite  

Simulator  
- Python  
- Async telemetry loop  
- Adaptive behavior logic  

Dashboard  
- HTML  
- CSS  
- JavaScript  

Analytics  
- Rolling-window statistics  
- Anomaly scoring  
- Severity classification  

Testing  
- pytest  

---

## Project Structure

backend/  
simulator/  
dashboard/  
tests/  
docs/  
  media/  
    demo1.gif  
    demo2.gif  
    demo3.gif  
README.md  
requirements.txt  

---

## Design Decisions

Alerts and anomalies are handled separately.

Alerts are deterministic rule violations:
- battery below threshold  
- temperature too high  
- packet out of order  
- late packet  
- invalid timestamp  

Anomalies are statistical deviations:
- sudden temperature rise  
- rapid battery drop  
- signal change spike  
- risk score jump  

Adaptive rover behavior uses a weighted risk score based on:

- battery level  
- thermal load  
- signal strength  
- context state  

Behavior transitions use hysteresis to prevent oscillation.  
Hard safety constraints override adaptive behavior when required.

---

## Run Locally

Start backend

uvicorn backend.main:app --reload

Start simulator

python simulator/rover_sim.py

Start dashboard

python -m http.server 8080 --directory dashboard

Open in browser

http://127.0.0.1:8080

---

## Future Improvements

- Multi-rover support  
- WebSocket streaming  
- Replay / log viewer mode  
- ML-based anomaly model  
- Orbit visualization  
- Docker setup  

---

## Why This Project

This project was designed to simulate a mission-style telemetry assurance system rather than a simple dashboard.

It demonstrates:

- Real-time data ingestion  
- Validation and alert lifecycle logic  
- Statistical anomaly detection  
- Adaptive system behavior  
- Operator-facing monitoring UI  

The goal is to model how real monitoring systems track vehicle health and respond to abnormal conditions.