const API_BASE = "http://127.0.0.1:8000";

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function setClass(id, className) {
  const el = document.getElementById(id);
  if (el) el.className = className;
}

function fmtNumber(value, digits = 2) {
  if (value === null || value === undefined) return "-";
  return Number(value).toFixed(digits);
}

async function loadStatus() {
  const res = await fetch(`${API_BASE}/status`);
  if (!res.ok) return;
  const s = await res.json();

  setText("vehicle_id", s.vehicle_id);
  setText("overall_status", s.overall_status);
  setText("mode", s.mode);
  setText("behavior_state", s.behavior_state);
  setText("risk_score", fmtNumber(s.risk_score, 3));
  setText("battery_percent", `${fmtNumber(s.battery_percent)}%`);
  setText("battery_voltage", fmtNumber(s.battery_voltage));
  setText("cpu_temp_c", fmtNumber(s.cpu_temp_c));
  setText("motor_temp_c", fmtNumber(s.motor_temp_c));
  setText("signal_strength_db", fmtNumber(s.signal_strength_db));
  setText("latency_ms", `${s.latency_ms}`);
  setClass("latency_ms", s.latency_ms > 2000 ? "severity-warning" : "");
  setText("battery_risk", fmtNumber(s.battery_risk, 3));
  setText("thermal_risk", fmtNumber(s.thermal_risk, 3));
  setText("signal_risk", fmtNumber(s.signal_risk, 3));
  setText("context_risk", fmtNumber(s.context_risk, 3));
}

async function loadAlerts() {
  const res = await fetch(`${API_BASE}/alerts?limit=100`);
  if (!res.ok) return;
  const data = await res.json();
  const activeBody = document.getElementById("alerts_body");
  const historyBody = document.getElementById("alerts_history_body");
  activeBody.innerHTML = "";
  historyBody.innerHTML = "";

  const active = data.items.filter((item) => item.is_active);
  const visibleActive = active.slice(0, 10);
  if (visibleActive.length === 0) {
    activeBody.innerHTML = `<tr><td colspan="4">No active alerts</td></tr>`;
  }

  for (const a of visibleActive) {
    const sevClass =
      a.severity === "CRITICAL"
        ? "severity-critical"
        : a.severity === "WARNING"
          ? "severity-warning"
          : "";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${a.alert_type}</td>
      <td class="${sevClass}">${a.severity}</td>
      <td>${a.message}</td>
      <td>${new Date(a.last_triggered_at).toLocaleTimeString()}</td>
    `;
    activeBody.appendChild(row);
  }

  const history = data.items.slice(0, 20);
  if (history.length === 0) {
    historyBody.innerHTML = `<tr><td colspan="6">No alert history yet</td></tr>`;
    return;
  }

  for (const a of history) {
    const sevClass =
      a.severity === "CRITICAL"
        ? "severity-critical"
        : a.severity === "WARNING"
          ? "severity-warning"
          : "";
    const statusClass = a.is_active ? "status-active" : "status-resolved";
    const resolved = a.resolved_at
      ? new Date(a.resolved_at).toLocaleTimeString()
      : "-";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${a.alert_type}</td>
      <td class="${sevClass}">${a.severity}</td>
      <td>${new Date(a.first_triggered_at).toLocaleTimeString()}</td>
      <td>${new Date(a.last_triggered_at).toLocaleTimeString()}</td>
      <td>${resolved}</td>
      <td class="${statusClass}">${a.is_active ? "ACTIVE" : "RESOLVED"}</td>
    `;
    historyBody.appendChild(row);
  }
}

async function loadAnomalies() {
  const res = await fetch(`${API_BASE}/anomalies?limit=100`);
  if (!res.ok) return;
  const data = await res.json();
  const body = document.getElementById("anomalies_body");
  body.innerHTML = "";

  const items = data.items.slice(0, 20);
  if (items.length === 0) {
    body.innerHTML = `<tr><td colspan="6">No anomalies detected</td></tr>`;
    return;
  }

  for (const a of items) {
    const sevClass =
      a.severity === "CRITICAL"
        ? "severity-critical"
        : a.severity === "WARNING"
          ? "severity-warning"
          : "";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${new Date(a.detected_at).toLocaleTimeString()}</td>
      <td>${a.anomaly_type}</td>
      <td class="${sevClass}">${a.severity}</td>
      <td>${fmtNumber(a.score, 3)}</td>
      <td>${a.packet_seq}</td>
      <td>${a.message}</td>
    `;
    body.appendChild(row);
  }
}

async function loadTelemetry() {
  const res = await fetch(`${API_BASE}/telemetry/recent?limit=50`);
  if (!res.ok) return;
  const data = await res.json();
  const body = document.getElementById("telemetry_body");
  const traceBody = document.getElementById("behavior_trace_body");
  body.innerHTML = "";
  traceBody.innerHTML = "";

  const traceItems = data.items.slice(0, 20);
  for (const t of traceItems) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${new Date(t.timestamp).toLocaleTimeString()}</td>
      <td>${t.packet_seq}</td>
      <td>${t.mode}</td>
      <td>${t.behavior_state}</td>
      <td>${fmtNumber(t.risk_score, 3)}</td>
    `;
    traceBody.appendChild(row);
  }

  const telemetryItems = data.items.slice(0, 20);
  for (const t of telemetryItems) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${new Date(t.timestamp).toLocaleTimeString()}</td>
      <td>${t.packet_seq}</td>
      <td>${t.mode}</td>
      <td>${t.behavior_state}</td>
      <td>${fmtNumber(t.risk_score, 3)}</td>
      <td>${fmtNumber(t.battery_percent)}</td>
      <td>${fmtNumber(t.motor_temp_c)}</td>
      <td>${fmtNumber(t.signal_strength_db)}</td>
      <td>${fmtNumber(t.speed_mps)}</td>
    `;
    body.appendChild(row);
  }
}

async function refresh() {
  try {
    await Promise.all([loadStatus(), loadAlerts(), loadAnomalies(), loadTelemetry()]);
  } catch (error) {
    console.error("Dashboard refresh failed", error);
  }
}

refresh();
setInterval(refresh, 2000);
