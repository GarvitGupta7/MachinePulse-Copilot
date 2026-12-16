import React from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import { Device, Incident, Machine, ResearchExperimentRun, ResearchModel, ResearchRobustnessRun, ResearchRunProgress, Session, TELEMETRY_WS_BASE, request } from "./api";
import { computeAmplitudeSpectrum, makeSyntheticVibrationWaveform, SpectrumBin } from "./spectrum";

type Point = { t: number; temperature?: number; rpm?: number; current?: number; vibration?: number };
type View = "command" | "machines" | "monitor" | "simulator" | "devices" | "research" | "incidents";
type HistoryEvent = { timestamp: string; sensor_type: string; unit: string; values: Record<string, number | null> };
type WaveformBuffer = { samples: { timestamp: number; value: number }[]; sampleRateHz: number; axis: string; unit: string; source: string };

const nav: [View, string, string][] = [
  ["command", "Overview", "01"], ["machines", "Assets", "02"], ["monitor", "Live telemetry", "03"],
  ["simulator", "Simulation lab", "04"], ["devices", "Connections", "05"],
  ["incidents", "Incidents", "06"], ["research", "Research", "07"],
];

function Spark({ data, keyName, unit }: { data: Point[]; keyName: keyof Point; unit: string }) {
  const vals = data.map((x) => Number(x[keyName] ?? 0)).slice(-50);
  const max = Math.max(...vals, 1), min = Math.min(...vals, 0), range = max - min || 1;
  const pts = vals.map((v, i) => `${(i / Math.max(vals.length - 1, 1)) * 100},${42 - ((v - min) / range) * 36}`).join(" ");
  return <div className="spark"><svg viewBox="0 0 100 48" preserveAspectRatio="none"><polyline points={pts} /></svg>
    <strong>{vals.length ? vals[vals.length - 1].toFixed(keyName === "rpm" ? 0 : 2) : "--"} <small>{unit}</small></strong></div>;
}

function SpectrumPlot({ bins }: { bins: SpectrumBin[] }) {
  const maximum = Math.max(...bins.map((bin) => bin.amplitude), Number.EPSILON);
  const points = bins.map((bin, index) =>
    `${(index / Math.max(bins.length - 1, 1)) * 600},${190 - (bin.amplitude / maximum) * 170}`,
  ).join(" ");
  return <svg className="spectrumPlot" viewBox="0 0 600 210" role="img" aria-label="Single-sided vibration amplitude spectrum">
    <line x1="0" y1="190" x2="600" y2="190" />
    <polyline points={points} />
  </svg>;
}

function ResearchProgress({ status, progress, error }: {
  status: string;
  progress: ResearchRunProgress | null;
  error: string | null;
}) {
  if (!progress && status === "completed") return null;
  const percent = Math.max(0, Math.min(100, progress?.percent ?? 0));
  return <div className={`runProgress ${status}`}>
    <div className="runProgressHeading"><b>{status === "queued" ? "Queued" : status === "running" ? "Running" : status === "failed" ? "Failed" : "Completed"}</b><span>{percent}%</span></div>
    <progress value={percent} max={100} aria-label="Research run progress" />
    <p>{progress?.stage || "Waiting for a worker"}</p>
    {progress?.checks.length ? <ul>{progress.checks.map((check) => <li className={check.status} key={check.name}>
      <span>{check.name}</span><b>{check.status}</b>
      {check.mae !== undefined && check.rmse !== undefined && <small>MAE {check.mae.toFixed(2)} · RMSE {check.rmse.toFixed(2)}{check.delta_mae !== undefined ? ` · ΔMAE ${check.delta_mae >= 0 ? "+" : ""}${check.delta_mae.toFixed(2)}` : ""}</small>}
    </li>)}</ul> : null}
    {error && <p className="runError">{error}</p>}
  </div>;
}

function Control({ label, value, unit, min, max, onChange }: { label: string; value: number; unit: string; min: number; max: number; onChange: (v: number) => void }) {
  return <label className="control"><span><b>{label}</b><em>{value.toFixed(0)} {unit}</em></span>
    <input type="range" min={min} max={max} value={value} onChange={(e) => onChange(Number(e.target.value))} /></label>;
}

function App() {
  const [view, setView] = React.useState<View>("command");
  const [online, setOnline] = React.useState(false);
  const [machines, setMachines] = React.useState<Machine[]>([]);
  const [devices, setDevices] = React.useState<Device[]>([]);
  const [sessions, setSessions] = React.useState<Session[]>([]);
  const [incidents, setIncidents] = React.useState<Incident[]>([]);
  const [researchModels, setResearchModels] = React.useState<ResearchModel[]>([]);
  const [researchError, setResearchError] = React.useState("");
  const [experimentRuns, setExperimentRuns] = React.useState<ResearchExperimentRun[]>([]);
  const [robustnessRuns, setRobustnessRuns] = React.useState<ResearchRobustnessRun[]>([]);
  const [researchRunError, setResearchRunError] = React.useState("");
  const [history, setHistory] = React.useState<HistoryEvent[]>([]);
  const [selected, setSelected] = React.useState("");
  const [points, setPoints] = React.useState<Point[]>([]);
  const [waveformBuffer, setWaveformBuffer] = React.useState<WaveformBuffer | null>(null);
  const [wsState, setWsState] = React.useState("disconnected");
  const [lastTelemetryAt, setLastTelemetryAt] = React.useState<number | null>(null);
  const [clockNow, setClockNow] = React.useState(Date.now());
  const [error, setError] = React.useState("");
  const [success, setSuccess] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [activeTabs, setActiveTabs] = React.useState<Record<string, string>>({});
  const [machineSearch, setMachineSearch] = React.useState("");
  const [deviceSearch, setDeviceSearch] = React.useState("");
  const [machineModal, setMachineModal] = React.useState(false);
  const [machineEditId, setMachineEditId] = React.useState("");
  const [machineDraft, setMachineDraft] = React.useState({ machine_id: "", name: "", machine_type: "electric_motor" });
  const [deviceModal, setDeviceModal] = React.useState(false);
  const [deviceDraft, setDeviceDraft] = React.useState({ device_id: "", name: "", source: "simulation" });
  const [incidentTitle, setIncidentTitle] = React.useState("");
  const [incidentDescription, setIncidentDescription] = React.useState("");
  const [incidentSeverity, setIncidentSeverity] = React.useState<Incident["severity"]>("medium");
  const [actionDrafts, setActionDrafts] = React.useState<Record<string, string>>({});
  const [resolutionDrafts, setResolutionDrafts] = React.useState<Record<string, string>>({});

  const refresh = React.useCallback(async () => {
    try {
      await request("/health");
      setOnline(true);
      const [m, d, s, i] = await Promise.all([
        request<Machine[]>("/machines"),
        request<Device[]>("/devices"),
        request<Session[]>("/simulation/sessions"),
        request<Incident[]>("/incidents"),
      ]);
      setMachines(m); setDevices(d); setSessions(s); setIncidents(i);
      if (!m.some((item) => item.machine_id === selected && item.is_active)) {
        setSelected(m.find((item) => item.is_active)?.machine_id ?? "");
      }
      if (selected) setHistory(await request<HistoryEvent[]>(`/telemetry/${selected}?limit=500`));
      setError("");
      try {
        setResearchModels(await request<ResearchModel[]>("/research/models"));
        setResearchError("");
      } catch (e) {
        setResearchModels([]);
        setResearchError((e as Error).message);
      }
      try {
        const [experiments, robustness] = await Promise.all([
          request<ResearchExperimentRun[]>("/research/runs?run_type=experiment"),
          request<ResearchRobustnessRun[]>("/research/runs?run_type=robustness"),
        ]);
        setExperimentRuns(experiments);
        setRobustnessRuns(robustness);
        setResearchRunError("");
      } catch (e) {
        setResearchRunError((e as Error).message);
      }
    } catch (e) {
      setOnline(false);
      setError((e as Error).message);
    }
  }, [selected]);

  React.useEffect(() => { void refresh(); }, [refresh]);
  React.useEffect(() => { const timer = window.setInterval(() => setClockNow(Date.now()), 1000); return () => window.clearInterval(timer); }, []);
  const hasActiveResearchRuns = experimentRuns.some((run) => run.status === "queued" || run.status === "running")
    || robustnessRuns.some((run) => run.status === "queued" || run.status === "running");
  React.useEffect(() => {
    if (!hasActiveResearchRuns) return;
    let stopped = false;
    const poll = async () => {
      try {
        const [experiments, robustness] = await Promise.all([
          request<ResearchExperimentRun[]>("/research/runs?run_type=experiment"),
          request<ResearchRobustnessRun[]>("/research/runs?run_type=robustness"),
        ]);
        if (!stopped) {
          setExperimentRuns(experiments);
          setRobustnessRuns(robustness);
          setResearchRunError("");
        }
      } catch (e) {
        if (!stopped) setResearchRunError((e as Error).message);
      }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 1000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [hasActiveResearchRuns]);

  React.useEffect(() => {
    if (!selected) { setWsState("disconnected"); return; }
    setPoints([]); setLastTelemetryAt(null); setWaveformBuffer(null);
    let stopped = false, ws: WebSocket | undefined, retryTimer: number | undefined, attempts = 0;
    const connect = () => {
      if (stopped) return;
      setWsState(attempts === 0 ? "connecting" : "reconnecting");
      ws = new WebSocket(`${TELEMETRY_WS_BASE}/${selected}`);
      ws.onopen = () => setWsState("live");
      ws.onclose = () => { if (stopped) return; setWsState("reconnecting"); const delay = Math.min(1000 * (2 ** Math.min(attempts, 4)), 15000); attempts += 1; retryTimer = window.setTimeout(connect, delay); };
      ws.onerror = () => { setWsState("reconnecting"); ws?.close(); };
      ws.onmessage = (event) => {
        try {
          const x = JSON.parse(event.data), v = x.values || {};
          setLastTelemetryAt(Date.now()); attempts = 0;
          if (x.sensor_type === "vibration" && x.metadata?.signal_representation === "waveform_window") {
            const sampleRateHz = Number(x.sampling_rate_hz);
            const timestamp = Date.parse(x.timestamp);
            const axis = x.metadata.axis;
            const rawSamples = x.metadata.samples;
            const unit = typeof x.unit === "string" ? x.unit : "";
            const source = typeof x.source === "string" ? x.source : "unknown";
            if (
              Number.isFinite(sampleRateHz)
              && sampleRateHz > 0
              && Number.isFinite(timestamp)
              && ["x", "y", "z"].includes(axis)
              && Array.isArray(rawSamples)
              && rawSamples.length >= 32
              && rawSamples.every((sample: unknown) => typeof sample === "number" && Number.isFinite(sample))
            ) {
              const samples = rawSamples.slice(-512).map((value: number, index: number) => ({
                timestamp: timestamp + (index * 1000) / sampleRateHz,
                value,
              }));
              setWaveformBuffer((current) => {
                const nextBuffer = { samples, sampleRateHz, axis, unit, source };
                if (
                  !current
                  || current.axis !== axis
                  || current.sampleRateHz !== sampleRateHz
                  || current.unit !== unit
                  || current.source !== source
                ) return nextBuffer;
                const previous = current.samples[current.samples.length - 1];
                const expectedTimestamp = previous?.timestamp + 1000 / sampleRateHz;
                const tolerance = Math.max(2, 250 / sampleRateHz);
                if (!previous || Math.abs(samples[0].timestamp - expectedTimestamp) > tolerance) return nextBuffer;
                return { ...nextBuffer, samples: [...current.samples, ...samples].slice(-512) };
              });
            }
          }
          if (x.sensor_type === "vibration" && x.metadata?.signal_representation === "waveform_sample") {
            const sampleRateHz = Number(x.sampling_rate_hz);
            const timestamp = Date.parse(x.timestamp);
            const axis = ["x", "y", "z"].find((key) => typeof v[key] === "number") || "";
            const value = axis ? Number(v[axis]) : Number.NaN;
            const unit = typeof x.unit === "string" ? x.unit : "";
            const source = typeof x.source === "string" ? x.source : "unknown";
            if (Number.isFinite(sampleRateHz) && sampleRateHz > 0 && Number.isFinite(timestamp) && Number.isFinite(value)) {
              setWaveformBuffer((current) => {
                const sample = { timestamp, value };
                if (!current || current.axis !== axis || current.sampleRateHz !== sampleRateHz || current.unit !== unit || current.source !== source) {
                  return { samples: [sample], sampleRateHz, axis, unit, source };
                }
                const previous = current.samples[current.samples.length - 1];
                if (!previous || timestamp <= previous.timestamp) {
                  return { ...current, samples: [sample] };
                }
                const observedRate = 1000 / (timestamp - previous.timestamp);
                if (Math.abs(observedRate - sampleRateHz) > sampleRateHz * 0.25) {
                  return { ...current, samples: [sample] };
                }
                return { ...current, samples: [...current.samples, sample].slice(-512) };
              });
            }
          }
          setPoints((p) => {
            const next: Point = { t: Date.now() };
            if (x.sensor_type === "vibration") {
              if (typeof v.magnitude === "number") next.vibration = v.magnitude;
              else if (["x", "y", "z"].some((k) => typeof v[k] === "number")) next.vibration = Math.sqrt((v.x || 0) ** 2 + (v.y || 0) ** 2 + (v.z || 0) ** 2);
            } else if (typeof v.value === "number" && ["temperature", "rpm", "current"].includes(x.sensor_type)) (next as Record<string, number>)[x.sensor_type === "temperature" ? "temperature" : x.sensor_type === "rpm" ? "rpm" : "current"] = v.value;
            const last = p[p.length - 1]; return [...p, { ...(last || {}), ...next }].slice(-120);
          });
        } catch { /* Ignore malformed stream frames. */ }
      };
    };
    connect();
    return () => { stopped = true; if (retryTimer !== undefined) window.clearTimeout(retryTimer); ws?.close(); };
  }, [selected]);

  const reportSuccess = (message: string) => { setSuccess(message); setError(""); window.setTimeout(() => setSuccess(""), 4000); };

  async function saveMachine() {
    if (!machineDraft.name.trim()) { setError("Machine name is required."); return; }
    const editing = Boolean(machineEditId);
    setBusy(true);
    try {
      if (machineEditId) await request(`/machines/${machineEditId}`, { method: "PATCH", body: JSON.stringify({ name: machineDraft.name.trim(), machine_type: machineDraft.machine_type }) });
      else await request("/machines", { method: "POST", body: JSON.stringify({ machine_id: machineDraft.machine_id.trim(), name: machineDraft.name.trim(), machine_type: machineDraft.machine_type }) });
      setMachineModal(false); setMachineEditId(""); setMachineDraft({ machine_id: "", name: "", machine_type: "electric_motor" }); reportSuccess(editing ? "Machine updated." : "Machine registered."); await refresh();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function deactivateMachine(id: string) {
    if (!window.confirm("Deactivate this machine? It will remain in the audit registry.")) return;
    setBusy(true);
    try { await request(`/machines/${id}`, { method: "DELETE" }); reportSuccess("Machine deactivated."); await refresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function saveDevice() {
    if (!selected || !deviceDraft.device_id.trim() || !deviceDraft.name.trim()) { setError("Select a machine and complete device details."); return; }
    setBusy(true);
    try { await request("/devices", { method: "POST", body: JSON.stringify({ device_id: deviceDraft.device_id.trim(), machine_id: selected, name: deviceDraft.name.trim(), source: deviceDraft.source }) }); setDeviceModal(false); setDeviceDraft({ device_id: "", name: "", source: "simulation" }); reportSuccess("Device registered."); await refresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function deactivateDevice(id: string) {
    if (!window.confirm("Deactivate this device?")) return;
    setBusy(true);
    try { await request(`/devices/${id}`, { method: "DELETE" }); reportSuccess("Device deactivated."); await refresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function startLab() {
    if (!selected) return;
    setBusy(true);
    let device = devices.find((d) => d.machine_id === selected && d.source === "simulation" && d.is_active);
    try {
      if (!device) device = await request<Device>("/devices", { method: "POST", body: JSON.stringify({ device_id: `sim_${selected}`, machine_id: selected, name: "Virtual Sensor Array", source: "simulation" }) });
      await request("/simulation/sessions", { method: "POST", body: JSON.stringify({ machine_id: selected, device_id: device.device_id, interval_seconds: 0.5 }) });
      reportSuccess("Simulation environment started."); await refresh();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function stopSession(id: string) { setBusy(true); try { await request(`/simulation/sessions/${id}`, { method: "DELETE" }); reportSuccess("Simulation stopped."); await refresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  async function pauseResumeSession(run: Session) { setBusy(true); try { await request(`/simulation/sessions/${run.session_id}/${run.status === "paused" ? "resume" : "pause"}`, { method: "POST" }); reportSuccess(run.status === "paused" ? "Simulation resumed." : "Simulation paused."); await refresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  async function resetLab(run: Session) { await stopSession(run.session_id); await startLab(); }

  async function updateLab(section: "operating" | "health" | "perturbations", key: string, value: number | string | null) {
    const run = sessions.find((x) => x.machine_id === selected && (x.status === "running" || x.status === "paused"));
    if (!run) return;
    const current = { ...(run[section] as unknown as Record<string, unknown>), [key]: value };
    try { await request(`/simulation/sessions/${run.session_id}`, { method: "PATCH", body: JSON.stringify({ [section]: current }) }); await refresh(); } catch (e) { setError((e as Error).message); }
  }

  async function createIncident() {
    if (!selected || incidentTitle.trim().length < 3) { setError("Select a machine and enter an incident title of at least 3 characters."); return; }
    setBusy(true);
    try {
      await request<Incident>("/incidents", { method: "POST", body: JSON.stringify({ machine_id: selected, title: incidentTitle.trim(), description: incidentDescription.trim(), severity: incidentSeverity, source: sourceLabel, evidence: { source: sourceLabel, latest_readings: { temperature: latest.temperature ?? null, rpm: latest.rpm ?? null, current: latest.current ?? null, vibration_magnitude_g: latest.vibration ?? null }, telemetry_freshness: freshnessLabel, observed_at: lastTelemetryAt ? new Date(lastTelemetryAt).toISOString() : null } }) });
      setIncidentTitle(""); setIncidentDescription(""); reportSuccess("Incident created."); await refresh();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function acknowledgeIncident(id: string) { try { await request(`/incidents/${id}/acknowledge`, { method: "POST" }); reportSuccess("Incident acknowledged."); await refresh(); } catch (e) { setError((e as Error).message); } }
  async function recordAction(id: string) { const action = actionDrafts[id]?.trim(); if (!action) return; try { await request(`/incidents/${id}/actions`, { method: "POST", body: JSON.stringify({ action }) }); setActionDrafts((p) => ({ ...p, [id]: "" })); reportSuccess("Maintenance action recorded."); await refresh(); } catch (e) { setError((e as Error).message); } }
  async function resolveIncident(id: string) { const resolution = resolutionDrafts[id]?.trim(); if (!resolution) { setError("Enter a resolution note."); return; } try { await request(`/incidents/${id}/resolve`, { method: "POST", body: JSON.stringify({ resolution }) }); setResolutionDrafts((p) => ({ ...p, [id]: "" })); reportSuccess("Incident resolved."); await refresh(); } catch (e) { setError((e as Error).message); } }

  async function runRulExperiment() {
    setBusy(true);
    try {
      const run = await request<ResearchExperimentRun>("/research/experiments/run", { method: "POST" });
      setExperimentRuns((current) => [run, ...current.filter((item) => item.run_id !== run.run_id)]);
      setResearchRunError("");
      reportSuccess("FD001 RUL experiment started; live stages are shown below.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function runRulRobustness() {
    setBusy(true);
    try {
      const run = await request<ResearchRobustnessRun>("/research/robustness/run", { method: "POST" });
      setRobustnessRuns((current) => [run, ...current.filter((item) => item.run_id !== run.run_id)]);
      setResearchRunError("");
      reportSuccess("FD001 RUL robustness suite started; scenarios are shown below.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function exportTelemetry() {
    const rows = history.length ? history : points.map((p) => ({ timestamp: new Date(p.t).toISOString(), sensor_type: "live_buffer", unit: "", values: p as unknown as Record<string, number | null> }));
    const csv = ["timestamp,sensor_type,unit,values", ...rows.map((r) => `${r.timestamp},${r.sensor_type},${r.unit},"${JSON.stringify(r.values).replace(/"/g, '""')}"`)].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `machinepulse-${selected || "telemetry"}.csv`;
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    reportSuccess("Telemetry export downloaded.");
  }

  const machine = machines.find((m) => m.machine_id === selected);
  const active = sessions.filter((s) => s.status === "running" || s.status === "paused");
  const latest = points[points.length - 1] || {};
  const demoRpm = latest.rpm ?? 1500;
  const demoMagnitude = latest.vibration ?? 0.08;
  const demoSpectrum = React.useMemo(
    () => computeAmplitudeSpectrum(makeSyntheticVibrationWaveform(demoRpm, demoMagnitude), 512),
    [demoRpm, demoMagnitude],
  );
  const measuredSpectrum = React.useMemo(
    () => waveformBuffer && waveformBuffer.samples.length >= 32
      ? computeAmplitudeSpectrum(waveformBuffer.samples.map((sample) => sample.value), waveformBuffer.sampleRateHz)
      : [],
    [waveformBuffer],
  );
  const spectrumBins = measuredSpectrum.length ? measuredSpectrum : demoSpectrum;
  const spectrumPeak = spectrumBins.slice(1).reduce(
    (peak, bin) => bin.amplitude > peak.amplitude ? bin : peak,
    spectrumBins[1] || { frequencyHz: 0, amplitude: 0 },
  );
  const showingMeasuredSpectrum = measuredSpectrum.length > 0;
  const spectrumSourceLabel = !showingMeasuredSpectrum
    ? "Synthetic waveform demo · not a measurement"
    : waveformBuffer?.source === "hardware"
      ? "Measured hardware waveform"
      : waveformBuffer?.source === "replay"
        ? "Replayed waveform sample window"
        : "Sampled simulation waveform";
  const telemetryAgeSeconds = lastTelemetryAt === null ? null : Math.max(0, (clockNow - lastTelemetryAt) / 1000);
  const freshnessLabel = telemetryAgeSeconds === null ? "No data received" : telemetryAgeSeconds > 5 ? "Stale" : "Current";
  const sourceLabel = devices.find((d) => d.machine_id === selected && d.is_active)?.source ?? "Unknown";
  const tab = (name: string) => activeTabs[view] || ({
    command: "Overview", machines: "Registry", monitor: "Live", simulator: "Environment",
    devices: "All devices", incidents: "Inbox", research: "Datasets",
  } as Record<string, string>)[view];
  const setTab = (name: string) => setActiveTabs((p) => ({ ...p, [view]: name }));
  const tabs: Record<View, string[]> = {
    command: ["Overview", "Live", "Diagnostics", "Incidents", "Maintenance", "Data"],
    machines: ["Registry", "Active", "Inactive"], monitor: ["Live", "Spectrum", "History", "Quality"],
    simulator: ["Environment", "Ground truth", "Telemetry"], devices: ["All devices", "Simulation", "Hardware", "Benchmark replay"],
    incidents: ["Inbox", "Open", "Acknowledged", "Resolved"], research: ["Datasets", "Experiments", "Models", "Robustness"],
  };

  const handleSubtab = (name: string) => {
    setTab(name);
    if (view === "command") { if (name === "Live" || name === "Data") setView("monitor"); else if (name === "Incidents" || name === "Maintenance") setView("incidents"); else if (name === "Diagnostics") setView("monitor"); }
  };

  const filteredMachines = machines.filter((m) => m.name.toLowerCase().includes(machineSearch.toLowerCase()) || m.machine_id.toLowerCase().includes(machineSearch.toLowerCase()));
  const displayedMachines = tab("Registry") === "Active" ? filteredMachines.filter((m) => m.is_active) : tab("Registry") === "Inactive" ? filteredMachines.filter((m) => !m.is_active) : filteredMachines;
  const filteredDevices = devices.filter((d) => d.name.toLowerCase().includes(deviceSearch.toLowerCase()) || d.machine_id.toLowerCase().includes(deviceSearch.toLowerCase()) || d.device_id.toLowerCase().includes(deviceSearch.toLowerCase()));
  const sourceForTab: Record<string, string> = { Simulation: "simulation", Hardware: "hardware", "Benchmark replay": "replay" };
  const displayedDevices = sourceForTab[tab("All devices")] ? filteredDevices.filter((d) => d.source === sourceForTab[tab("All devices")]) : filteredDevices;
  const displayedIncidents = tab("Inbox") === "Inbox" ? incidents : incidents.filter((i) => i.status === tab("Inbox").toLowerCase());

  const MotorBlueprint = () => <svg className="motorBlueprint" viewBox="0 0 520 260" role="img" aria-label="Electric motor schematic"><defs><linearGradient id="body" x1="0" x2="1"><stop offset="0" stopColor="#dce5ea"/><stop offset=".55" stopColor="#f7f9fa"/><stop offset="1" stopColor="#cbd7dd"/></linearGradient></defs><g fill="none" stroke="#607d8b" strokeWidth="2"><path d="M105 205h330M145 205l15-30h230l15 30"/><rect x="155" y="74" width="240" height="110" rx="48" fill="url(#body)"/><path d="M192 79v100M220 76v106M248 74v110M276 74v110M304 74v106M332 76v106M360 80v99" opacity=".55"/><circle cx="155" cy="129" r="43" fill="#edf3f5"/><circle cx="155" cy="129" r="17" fill="#c2d0d7"/><path d="M60 129h78" strokeWidth="12"/><path d="M395 96h32v66h-32" fill="#d8e3e8"/><rect x="232" y="38" width="88" height="38" rx="5" fill="#d8e3e8"/><path d="M245 38V26h62v12"/></g><g fill="#164e63" fontFamily="IBM Plex Mono" fontSize="10"><text x="18" y="112">SHAFT</text><text x="234" y="18">TERMINAL</text><text x="430" y="132">FAN</text></g></svg>;

  return <div className="app">
    <div className="masthead"><div className="brand"><div className="pulse">MP</div><div><b>MachinePulse</b><span>Machine intelligence & predictive maintenance</span></div></div>
      <nav className="primaryNav">{[["command","Overview"],["machines","Machines"],["research","Research"]].map(([id,label]) => <button key={id} className={view === id ? "active" : ""} onClick={() => setView(id as View)}>{label}</button>)}</nav>
      <div className="mastActions"><label className="assetPicker"><span>Active machine</span><select value={selected} onChange={(e) => setSelected(e.target.value)}><option value="">Select machine</option>{machines.filter((item) => item.is_active).map((m) => <option key={m.machine_id} value={m.machine_id}>{m.name}</option>)}</select></label><span className={online ? "coreState online" : "coreState"}><i />{online ? "Core online" : "Core offline"}</span></div>
    </div>
    <div className="workspaceNav"><div className="workspaceIdentity"><span>{machine?.name || "MachinePulse workspace"}</span><small>{machine ? machine.machine_type.replace(/_/g, " ") : "Select or register an asset"}</small></div><nav>{nav.filter(([id]) => !["command","machines","research"].includes(id)).map(([id,label]) => <button key={id} className={view === id ? "active" : ""} onClick={() => setView(id)}>{label}</button>)}</nav></div>
    <main><header className="pageHeader"><div><span className="breadcrumb">MachinePulse / {nav.find((n) => n[0] === view)?.[1]}</span><h1>{view === "command" ? (machine?.name || "Machine overview") : nav.find((n) => n[0] === view)?.[1]}</h1></div><div className="headerStatus"><button className="iconAction" onClick={() => void refresh()} disabled={busy}>Refresh</button><span className={`statusPill ${wsState === "live" ? "live" : ""}`}>{wsState === "live" ? "Stream connected" : wsState}</span><span className={`statusPill ${freshnessLabel === "Current" ? "live" : freshnessLabel === "Stale" ? "warn" : ""}`}>Telemetry: {freshnessLabel}</span></div></header>
      <div className="subtabs">{tabs[view].map((name) => <button key={name} className={tab(name) === name ? "active" : ""} onClick={() => handleSubtab(name)}>{name}</button>)}</div>
      {success && <div className="success">{success}</div>} {error && <div className="error">{error}</div>}

      {view === "command" && <div className="overviewBlueprint"><section className="blueprintStage"><div className="blueprintTop"><div><span className="sectionKicker">MACHINE OVERVIEW</span><h2>{machine?.name || "Select an active machine"}</h2><p>{machine ? "Live operating context and condition summary" : "Register a machine to begin monitoring."}</p></div><div className="healthStamp unassessed"><small>RUL ASSESSMENT</small><strong>Not available</strong><span>No validated model for motor telemetry</span></div></div><div className="machineScene"><article className="metricTile"><div className="metricLabel">TEMPERATURE</div><div className="metricValue">{latest.temperature?.toFixed(1) || "--"}<small>°C</small></div><Spark data={points} keyName="temperature" unit="°C" /></article><div className="motorWrap"><MotorBlueprint /><div className="machineTag"><span>{machine?.machine_type.replace(/_/g," ") || "Electric motor"}</span><b>{wsState === "live" ? "CONNECTED" : "STANDBY"}</b></div></div><article className="metricTile"><div className="metricLabel">SPEED</div><div className="metricValue">{latest.rpm?.toFixed(0) || "--"}<small>rpm</small></div><Spark data={points} keyName="rpm" unit="rpm" /></article><article className="metricTile"><div className="metricLabel">VIBRATION MAGNITUDE</div><div className="metricValue">{latest.vibration?.toFixed(2) || "--"}<small>g</small></div><Spark data={points} keyName="vibration" unit="g" /></article><div className="healthRail unassessed"><span>RUL PREDICTION</span><strong>Not available</strong><small>No validated motor-compatible RUL inference</small></div><article className="metricTile"><div className="metricLabel">CURRENT</div><div className="metricValue">{latest.current?.toFixed(2) || "--"}<small>A</small></div><Spark data={points} keyName="current" unit="A" /></article></div></section><section className="overviewLower"><div className="telemetryPanel"><div className="panelTitle"><div><span className="sectionKicker">LIVE TELEMETRY</span><h3>Vibration magnitude</h3></div><button onClick={() => setView("monitor")}>Open live workspace →</button></div><Spark data={points} keyName="vibration" unit="g" /></div><aside className="activityPanel"><span className="sectionKicker">OPERATING CONTEXT</span><h3>Current state</h3><dl><div><dt>Source</dt><dd>{active.length ? "Simulation" : "Standby"}</dd></div><div><dt>Active streams</dt><dd>{active.length}</dd></div><div><dt>Buffered samples</dt><dd>{points.length}</dd></div></dl><button onClick={() => setView("simulator")}>Open simulation lab</button></aside></section></div>}

      {view === "machines" && <section className="workspacePanel"><div className="panelTitle"><div><span className="sectionKicker">ASSET REGISTRY</span><h3>Machines</h3></div><div className="toolbar"><input className="search" value={machineSearch} onChange={(e) => setMachineSearch(e.target.value)} placeholder="Search machines" /><button onClick={() => { setMachineEditId(""); setMachineDraft({ machine_id: "", name: "", machine_type: "electric_motor" }); setMachineModal(true); }} disabled={busy}>+ Register machine</button></div></div><div className="assetTable">{displayedMachines.map((m) => <div className="assetRow" key={m.machine_id}><button className="assetSelect" onClick={() => { setSelected(m.machine_id); setView("command"); }}><span className="assetGlyph">M</span><span><b>{m.name}</b><small>{m.machine_id}</small></span><span>{m.machine_type.replace(/_/g," ")}</span><em className={m.is_active ? "healthy" : ""}>{m.is_active ? "Active" : "Inactive"}</em></button>{m.is_active && <div className="rowActions"><button onClick={() => { setMachineEditId(m.machine_id); setMachineDraft({ machine_id: m.machine_id, name: m.name, machine_type: m.machine_type }); setMachineModal(true); }}>Edit</button><button onClick={() => void deactivateMachine(m.machine_id)}>Deactivate</button></div>}</div>)}{!displayedMachines.length && <div className="empty">No machines match this view.</div>}</div></section>}

      {view === "devices" && <section className="workspacePanel"><div className="panelTitle"><div><span className="sectionKicker">CONNECTION REGISTRY</span><h3>Devices</h3></div><div className="toolbar"><input className="search" value={deviceSearch} onChange={(e) => setDeviceSearch(e.target.value)} placeholder="Search connections" /><button onClick={() => setDeviceModal(true)} disabled={!selected || busy}>+ Register device</button></div></div><div className="assetTable">{displayedDevices.map((d) => <div className="assetRow" key={d.device_id}><span className="assetGlyph">D</span><span><b>{d.name}</b><small>{d.device_id}</small></span><span>{d.machine_id}</span><em className={d.is_active ? "healthy" : ""}>{d.source} · {d.is_active ? "Active" : "Inactive"}</em>{d.is_active && <button className="deactivateButton" onClick={() => void deactivateDevice(d.device_id)}>Deactivate</button>}</div>)}{!displayedDevices.length && <div className="empty">No connections match this view.</div>}</div></section>}

      {view === "monitor" && <section className="hybridGrid"><div className="liveSummary"><span className="sectionKicker">LIVE SUMMARY</span><article className="metricTile"><div className="metricLabel">SPEED</div><div className="metricValue">{latest.rpm?.toFixed(0)||"--"}<small>rpm</small></div></article><article className="metricTile"><div className="metricLabel">CURRENT</div><div className="metricValue">{latest.current?.toFixed(2)||"--"}<small>A</small></div></article><article className="metricTile"><div className="metricLabel">TEMPERATURE</div><div className="metricValue">{latest.temperature?.toFixed(1)||"--"}<small>°C</small></div></article><article className="metricTile"><div className="metricLabel">VIBRATION</div><div className="metricValue">{latest.vibration?.toFixed(2)||"--"}<small>g</small></div></article></div><div className="mainTelemetry"><div className="panelTitle"><div><span className="sectionKicker">LIVE TELEMETRY</span><h3>{tab("Live")}</h3></div><div className="toolbar"><button onClick={() => void refresh()}>Refresh</button><button onClick={exportTelemetry}>Export CSV</button></div></div>{tab("Live") === "Live" && <div className="signalChart"><Spark data={points} keyName="vibration" unit="g" /></div>}{tab("Live") === "Spectrum" && <div className="spectrumPlaceholder">
        <span>FREQUENCY SPECTRUM · VIBRATION</span>
        <div className={`spectrumNotice ${showingMeasuredSpectrum ? "measured" : "synthetic"}`}>
          <strong>{spectrumSourceLabel}</strong>
          <p>{showingMeasuredSpectrum
            ? `Using the latest ${waveformBuffer?.samples.length ?? 0} contiguous ${waveformBuffer?.axis ?? ""}-axis ${waveformBuffer?.source ?? ""} samples at ${waveformBuffer?.sampleRateHz} Hz.`
            : waveformBuffer
              ? `Received ${waveformBuffer.samples.length}/32 contiguous measured samples; showing the demo until a usable real waveform arrives.`
              : "The simulator only emits scalar vibration summaries. This demonstration synthesizes a waveform from the latest RPM and magnitude; it is not physical motor data."}</p>
        </div>
        <div className="spectrumReadouts">
          <div><small>Peak frequency</small><b>{spectrumPeak.frequencyHz.toFixed(1)} Hz</b></div>
          <div><small>Peak amplitude</small><b>{spectrumPeak.amplitude.toFixed(4)} {showingMeasuredSpectrum ? waveformBuffer?.unit : "g"}</b></div>
          <div><small>Sample rate</small><b>{showingMeasuredSpectrum ? `${waveformBuffer?.sampleRateHz} Hz` : "512 Hz · demo"}</b></div>
          <div><small>Resolution</small><b>{spectrumBins.length > 1 ? `${spectrumBins[1].frequencyHz.toFixed(2)} Hz` : "--"}</b></div>
        </div>
        <SpectrumPlot bins={spectrumBins} />
        <div className="spectrumAxis"><span>0 Hz</span><span>{((showingMeasuredSpectrum ? waveformBuffer?.sampleRateHz ?? 0 : 512) / 2).toFixed(0)} Hz · Nyquist</span></div>
        <p className="spectrumFootnote">FFT uses the latest power-of-two sample window, mean removal, and a Hann window. For real data, send <code>metadata.signal_representation = "waveform_window"</code> with signed samples, an axis, and the actual sample rate; single-sample events are also supported. Scalar summaries are never transformed as if they were waveforms.</p>
      </div>}{tab("Live") === "History" && <div className="historyTable">{history.slice(0,100).map((row,i)=><div key={i}><b>{row.sensor_type}</b><span>{row.timestamp}</span><code>{JSON.stringify(row.values)}</code></div>)}{!history.length && <div className="empty">No persisted telemetry yet.</div>}</div>}{tab("Live") === "Quality" && <div className="qualityGrid"><div><small>Freshness</small><b>{freshnessLabel}</b></div><div><small>Buffered samples</small><b>{points.length}</b></div><div><small>Persisted events</small><b>{history.length}</b></div></div>}</div><aside className="insightRail"><span className="sectionKicker">CONDITION</span><h3>Machine state</h3><div className="insight"><small>RUL model</small><b>Not available</b></div><div className="insight"><small>Telemetry freshness</small><b>{freshnessLabel}</b></div><div className="insight"><small>Source</small><b>{sourceLabel}</b></div></aside></section>}

      {view === "simulator" && <section className="workspacePanel"><div className="panelTitle"><div><span className="sectionKicker">VIRTUAL MACHINE ENVIRONMENT</span><h3>Machine Simulation Laboratory</h3></div><span>{machine?.name || "Select machine"}</span></div>{(() => { const run = active.find((x) => x.machine_id === selected); return run ? <div className="simLab"><div className="simNotice"><b>Simulation-tested environment</b><span>Ground-truth controls generate telemetry; they are not ML predictions.</span></div>{tab("Environment") === "Environment" && <div className="controlColumns"><div><h4>Operating state</h4><Control label="Load" value={run.operating.load_pct} unit="%" min={0} max={150} onChange={(v)=>updateLab("operating","load_pct",v)} /><Control label="Speed" value={run.operating.speed_pct} unit="% rated" min={20} max={120} onChange={(v)=>updateLab("operating","speed_pct",v)} /><Control label="Cooling efficiency" value={run.operating.cooling_efficiency_pct} unit="%" min={10} max={100} onChange={(v)=>updateLab("operating","cooling_efficiency_pct",v)} /></div><div><h4>Machine health state</h4><Control label="Imbalance severity" value={run.health.imbalance_severity_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("health","imbalance_severity_pct",v)} /><Control label="Degradation" value={run.health.degradation_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("health","degradation_pct",v)} /><Control label="Thermal stress" value={run.health.thermal_stress_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("health","thermal_stress_pct",v)} /></div><div><h4>Sensor perturbations</h4><Control label="Noise" value={run.perturbations.noise_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("perturbations","noise_pct",v)} /><Control label="Drift" value={run.perturbations.drift_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("perturbations","drift_pct",v)} /><Control label="Missing samples" value={run.perturbations.missing_sample_pct} unit="%" min={0} max={100} onChange={(v)=>updateLab("perturbations","missing_sample_pct",v)} /></div></div>}{tab("Environment") === "Ground truth" && <div className="groundTruthGrid"><div><small>Status</small><b>{run.status}</b></div><div><small>Imbalance</small><b>{run.health.imbalance_severity_pct}%</b></div><div><small>Degradation</small><b>{run.health.degradation_pct}%</b></div><div><small>Thermal stress</small><b>{run.health.thermal_stress_pct}%</b></div></div>}{tab("Environment") === "Telemetry" && <div className="signalChart"><Spark data={points} keyName="vibration" unit="g" /></div>}<div className="labActions"><span>Elapsed {run.elapsed_seconds.toFixed(1)} s · No trained-model decision generated.</span><div className="toolbar"><button onClick={()=>void pauseResumeSession(run)}>{run.status === "paused" ? "Resume" : "Pause"}</button><button onClick={()=>void resetLab(run)}>Reset</button><button onClick={()=>void stopSession(run.session_id)}>Stop</button></div></div></div> : <div className="empty simStart"><p>Start a stateful virtual machine environment and manipulate operating, health and sensor-quality conditions.</p><button disabled={!selected || busy} onClick={()=>void startLab()}>{busy ? "Starting..." : "Start virtual machine"}</button></div>; })()}</section>}

      {view === "incidents" && <section className="incidentWorkspace"><div className="workspacePanel"><div className="panelTitle"><div><span className="sectionKicker">MAINTENANCE OPERATIONS</span><h3>Open a machine incident</h3></div><span>{incidents.filter((i)=>i.status !== "resolved").length} active</span></div><p className="incidentHelp">Create an investigation record from observed evidence. This form does not claim an automated detector raised the incident.</p><div className="incidentForm"><label>Machine<select value={selected} onChange={(e)=>setSelected(e.target.value)}><option value="">Select machine</option>{machines.filter((m)=>m.is_active).map((m)=><option key={m.machine_id} value={m.machine_id}>{m.name}</option>)}</select></label><label>Title<input value={incidentTitle} onChange={(e)=>setIncidentTitle(e.target.value)} placeholder="Vibration increase requires inspection" maxLength={200}/></label><label>Description<textarea value={incidentDescription} onChange={(e)=>setIncidentDescription(e.target.value)} placeholder="What was observed?" rows={3}/></label><label>Severity<select value={incidentSeverity} onChange={(e)=>setIncidentSeverity(e.target.value as Incident["severity"])}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label><button onClick={()=>void createIncident()} disabled={!selected || incidentTitle.trim().length < 3 || busy}>Create incident with current evidence</button></div></div><div className="incidentList"><div className="panelTitle"><div><span className="sectionKicker">INCIDENT REGISTER</span><h3>Investigation history</h3></div><span>{displayedIncidents.length} records</span></div>{displayedIncidents.map((item)=><article className="incidentCard" key={item.incident_id}><div className="incidentCardTop"><div><span className={`severityTag severity-${item.severity}`}>{item.severity}</span><span className={`incidentStatus status-${item.status}`}>{item.status}</span><h3>{item.title}</h3><p>{item.description || "No description supplied."}</p></div><small>{item.machine_id}<br />{new Date(item.created_at).toLocaleString()}</small></div><div className="incidentEvidence"><b>Evidence snapshot</b><span>Source: {String(item.evidence.source ?? item.source)}</span><span>Telemetry freshness: {String(item.evidence.telemetry_freshness ?? "not recorded")}</span>{item.evidence.latest_readings != null && <span>Readings: {JSON.stringify(item.evidence.latest_readings)}</span>}</div>{item.actions.length > 0 && <div className="incidentTimeline"><b>Maintenance actions</b>{item.actions.map((a,i)=><p key={i}>{a.action}<small>{a.actor} · {new Date(a.timestamp).toLocaleString()}</small></p>)}</div>}<div className="incidentTimeline"><b>Audit trail</b>{item.audit_log.map((a,i)=><p key={i}>{a.event.replace(/_/g," ")} — {a.detail}<small>{a.actor} · {new Date(a.timestamp).toLocaleString()}</small></p>)}</div>{item.status !== "resolved" && <div className="incidentActions">{item.status === "open" && <button onClick={()=>void acknowledgeIncident(item.incident_id)}>Acknowledge</button>}<div className="incidentActionForm"><input value={actionDrafts[item.incident_id] || ""} onChange={(e)=>setActionDrafts((p)=>({...p,[item.incident_id]:e.target.value}))} placeholder="Record maintenance action"/><button onClick={()=>void recordAction(item.incident_id)} disabled={(actionDrafts[item.incident_id] || "").trim().length < 3}>Record action</button></div><div className="incidentActionForm"><input value={resolutionDrafts[item.incident_id] || ""} onChange={(e)=>setResolutionDrafts((p)=>({...p,[item.incident_id]:e.target.value}))} placeholder="Resolution note required"/><button onClick={()=>void resolveIncident(item.incident_id)} disabled={(resolutionDrafts[item.incident_id] || "").trim().length < 3}>Resolve</button></div></div>}</article>)}{!displayedIncidents.length && <div className="empty">No incidents match this view.</div>}</div></section>}

      {view === "research" && <section className="researchWorkspace">
        <div className="researchIntro"><span className="sectionKicker">RESEARCH & EVIDENCE</span><h2>{tab("Datasets")}</h2><p>Research outputs are only presented when backed by reproducible runs and recorded provenance.</p></div>
        {tab("Datasets") === "Datasets" && <div className="researchCards">
          <article><small>BENCHMARK · FD001 · RUL</small><h3>NASA C-MAPSS</h3><p>The registered baseline reports official test MAE 11.89 cycles and RMSE 17.00 cycles over 100 turbofan engines. These benchmark results do not validate RUL predictions for local motors.</p><button onClick={() => setTab("Models")}>View model metrics</button></article>
          <article><small>SIMULATION · VIRTUAL MACHINE</small><h3>Generated telemetry</h3><p>Use the Simulation Lab to produce and persist controlled telemetry. Simulator ground truth is distinct from model evidence.</p><button onClick={() => setView("simulator")}>Open simulation lab</button></article>
        </div>}
        {tab("Datasets") === "Experiments" && <>
          <div className="researchStatus">
            <span className="statusPill live">Reproducible benchmark workflow</span>
            <h3>Run the C-MAPSS FD001 RUL baseline</h3>
            <p>This trains the configured HistGradientBoosting RUL baseline, evaluates an engine-held-out validation split and the official FD001 test set, then saves the run and its provenance. It does not overwrite the registered model artifact and does not evaluate local motor telemetry.</p>
            <button onClick={() => void runRulExperiment()} disabled={busy}>{busy ? "Starting experiment..." : "Run baseline experiment"}</button>
          </div>
          {researchRunError && <div className="error">{researchRunError}</div>}
          {experimentRuns.length > 0 ? <div className="researchCards">{experimentRuns.map((run) => <article key={run.run_id}>
            <small>FD001 RUL EXPERIMENT · {new Date(run.created_at).toLocaleString()}</small>
            <h3>{run.result?.model_id || "C-MAPSS FD001 RUL baseline"}</h3>
            <ResearchProgress status={run.status} progress={run.progress} error={run.error} />
            {run.result && <>
              <p>Official test: MAE {run.result.official_test_metrics.mae.toFixed(2)} cycles, RMSE {run.result.official_test_metrics.rmse.toFixed(2)} cycles over {run.result.official_test_metrics.engines} engines.</p>
              <p>Engine-holdout validation: MAE {run.result.validation_metrics.mae.toFixed(2)}, RMSE {run.result.validation_metrics.rmse.toFixed(2)} over {run.result.validation_metrics.engines} engines.</p>
              <p>Protocol SHA-256: <code>{run.result.provenance.protocol_sha256}</code></p>
              <span>{run.result.scope}</span>
            </>}
          </article>)}</div> : <div className="empty">No experiment runs yet. Run the baseline above to create the first saved result.</div>}
        </>}
        {tab("Datasets") === "Models" && (researchError ? <div className="researchStatus"><span className="statusPill warn">Model registry unavailable</span><h3>Unable to load benchmark models</h3><p>{researchError}</p></div> : researchModels.length ? <div className="researchCards">{researchModels.map((model) => <article key={model.model_id}><small>{model.status.toUpperCase()} · {model.target_unit.toUpperCase()}</small><h3>{model.model_id}</h3><p>{model.domain} · {model.task}</p><p>Engine-holdout validation: MAE {model.validation_metrics.mae.toFixed(2)}, RMSE {model.validation_metrics.rmse.toFixed(2)} over {model.validation_metrics.engines} engines.</p><p>Official FD001 test: MAE {model.official_test_metrics.mae.toFixed(2)}, RMSE {model.official_test_metrics.rmse.toFixed(2)} over {model.official_test_metrics.engines} engines.</p><strong>{model.artifact_available ? "Model artifact available" : "Model artifact not installed"}</strong><p>Benchmark-only RUL inference. This turbofan model is not compatible with local motor telemetry and is never applied to the active machine.</p></article>)}</div> : <div className="researchStatus"><span className="statusPill warn">No benchmark model registered</span><h3>Train the C-MAPSS FD001 baseline</h3><p>No benchmark model metadata is installed. Run the reproducible training command to generate the model and its evaluation report. No validated RUL estimate is available for local motor telemetry.</p></div>)}
        {tab("Datasets") === "Robustness" && <>
          <div className="researchStatus">
            <span className="statusPill live">Deterministic benchmark stress test</span>
            <h3>Evaluate FD001 RUL under sensor corruption</h3>
            <p>Runs the registered RUL model against official FD001 test engines with fixed-seed Gaussian sensor noise, sensor offsets, and randomly missing sensor channels. Noise and offsets are scaled to training-set sensor variability; missing channels use training-set medians. These are synthetic benchmark perturbations, not motor validation.</p>
            <button onClick={() => void runRulRobustness()} disabled={busy}>{busy ? "Starting robustness suite..." : "Run robustness suite"}</button>
          </div>
          {researchRunError && <div className="error">{researchRunError}</div>}
          {robustnessRuns.length > 0 ? robustnessRuns.map((run) => <section className="workspacePanel researchRun" key={run.run_id}>
            <div className="panelTitle"><div><span className="sectionKicker">FD001 ROBUSTNESS RUN · {new Date(run.created_at).toLocaleString()}</span><h3>{run.result?.model_id || "Sensor corruption suite"}</h3></div>{run.result && <span>{run.result.engines} test engines · seed {run.result.seed}</span>}</div>
            <ResearchProgress status={run.status} progress={run.progress} error={run.error} />
            {run.result && <>
            <p>Clean baseline: MAE {run.result.baseline_metrics.mae.toFixed(2)} cycles; RMSE {run.result.baseline_metrics.rmse.toFixed(2)} cycles.</p>
            <div className="researchResultTable">
              <div className="researchResultHeader"><span>Scenario</span><span>MAE</span><span>Δ MAE</span><span>RMSE</span><span>Δ RMSE</span></div>
              {run.result.scenarios.map((scenario) => <div className="researchResultRow" key={scenario.name}>
                <span>{scenario.name}</span><b>{scenario.mae.toFixed(2)}</b><span>{scenario.delta_mae >= 0 ? "+" : ""}{scenario.delta_mae.toFixed(2)}</span><b>{scenario.rmse.toFixed(2)}</b><span>{scenario.delta_rmse >= 0 ? "+" : ""}{scenario.delta_rmse.toFixed(2)}</span>
              </div>)}
            </div>
            <p className="researchScope">{run.result.scope}</p>
            </>}
          </section>) : <div className="empty">No robustness runs yet. Run the fixed-seed suite above to compare clean and perturbed benchmark performance.</div>}
        </>}
      </section>}
    </main>

    {machineModal && <div className="modalBackdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setMachineModal(false); }}><div className="modal" role="dialog" aria-modal="true"><div className="panelTitle"><div><span className="sectionKicker">ASSET REGISTRY</span><h3>{machineEditId ? "Edit machine" : "Register machine"}</h3></div><button className="closeButton" onClick={()=>setMachineModal(false)}>Close</button></div><div className="formGrid"><label>Machine ID<input value={machineDraft.machine_id} disabled={!!machineEditId} onChange={(e)=>setMachineDraft((p)=>({...p,machine_id:e.target.value}))} placeholder="machine_03"/></label><label>Name<input value={machineDraft.name} onChange={(e)=>setMachineDraft((p)=>({...p,name:e.target.value}))} placeholder="Production Motor 3"/></label><label>Machine type<select value={machineDraft.machine_type} onChange={(e)=>setMachineDraft((p)=>({...p,machine_type:e.target.value}))}><option value="electric_motor">Electric motor</option><option value="pump">Pump</option><option value="compressor">Compressor</option><option value="generic">Generic</option></select></label></div><div className="modalActions"><button onClick={()=>setMachineModal(false)}>Cancel</button><button className="primary" onClick={()=>void saveMachine()} disabled={busy || (!machineEditId && !machineDraft.machine_id.trim()) || !machineDraft.name.trim()}>{busy ? "Saving..." : "Save machine"}</button></div></div></div>}
    {deviceModal && <div className="modalBackdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setDeviceModal(false); }}><div className="modal" role="dialog" aria-modal="true"><div className="panelTitle"><div><span className="sectionKicker">CONNECTION REGISTRY</span><h3>Register device</h3></div><button className="closeButton" onClick={()=>setDeviceModal(false)}>Close</button></div><div className="formGrid"><label>Device ID<input value={deviceDraft.device_id} onChange={(e)=>setDeviceDraft((p)=>({...p,device_id:e.target.value}))} placeholder="sensor_array_01"/></label><label>Name<input value={deviceDraft.name} onChange={(e)=>setDeviceDraft((p)=>({...p,name:e.target.value}))} placeholder="Virtual Sensor Array"/></label><label>Source<select value={deviceDraft.source} onChange={(e)=>setDeviceDraft((p)=>({...p,source:e.target.value}))}><option value="simulation">Simulation</option><option value="hardware">Hardware</option><option value="replay">Benchmark replay</option></select></label></div><div className="modalActions"><button onClick={()=>setDeviceModal(false)}>Cancel</button><button className="primary" onClick={()=>void saveDevice()} disabled={busy || !deviceDraft.device_id.trim() || !deviceDraft.name.trim()}>{busy ? "Saving..." : "Save device"}</button></div></div></div>}
  </div>;
}

createRoot(document.getElementById("root")!).render(<App />);
