import { useEffect, useRef, useState } from "react";
import {
  Activity, AlertTriangle, Bot, Camera, CheckCircle2, Cpu, MapPin, Recycle,
  RefreshCw, ShieldAlert, Trash2, Truck, Upload,
} from "lucide-react";
import {
  Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../services/api";
import { DemoBanner, StatCard, StatusBadge } from "../components/StatCard";
import CityWasteMapView from "../maps/CityWasteMapView";

// PAGE 1: Main Dashboard
export function MainDashboardPage({ liveEvent }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");

  const load = () =>
    api.dashboard().then(setData).catch((e) => setErr(e.message));

  useEffect(() => { load(); }, []);
  useEffect(() => { if (liveEvent) load(); }, [liveEvent]);

  if (err) return <div className="p-4 text-rose-400">Error loading dashboard: {err}</div>;
  if (!data) return <div className="p-6 text-slate-400">Loading EcoSort Command Center…</div>;
  const k = data.kpis;

  return (
    <div className="space-y-5">
      <DemoBanner text={`Operating mode: ${data.operating_mode}. Dashboard metrics include clearly labeled demonstration seed data and calculated environmental estimates.`} />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
        <StatCard label="Waste Detected" value={k.total_waste_detected} sublabel="AI inference logs" icon={Camera} accent="blue" />
        <StatCard label="Segregated Events" value={k.total_waste_segregated} sublabel={`${k.sorting_success_rate}% success rate`} icon={Bot} accent="emerald" />
        <StatCard label="Collected (Demo)" value={`${k.total_waste_collected_kg} kg`} sublabel="6-month cumulative" icon={Recycle} accent="emerald" />
        <StatCard label="Smart Bins" value={k.active_smart_bins} sublabel={`${k.critical_bins} critical (≥90%)`} icon={Trash2} accent={k.critical_bins > 0 ? "red" : "amber"} />
        <StatCard label="Collection Vehicles" value={k.collection_vehicles} sublabel={`${k.pending_collection_tasks} pending tasks`} icon={Truck} accent="blue" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Monthly Waste Diversion Trend (Demonstration Data)</h3>
            <span className="text-xs text-slate-400">kg diverted vs landfill</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="month" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }} />
                <Area type="monotone" dataKey="diverted_kg" stackId="1" stroke="#10b981" fill="#10b981" fillOpacity={0.35} name="Diverted (kg)" />
                <Area type="monotone" dataKey="landfill_kg" stackId="1" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.25} name="Landfill (kg)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-3">
          <h3 className="text-sm font-semibold">Ecosystem Snapshot</h3>
          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-400">Dry Recycling Rate</span>
            <span className="font-semibold text-emerald-400">{k.recycling_percentage}%</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-400">Total Diversion Rate</span>
            <span className="font-semibold text-sky-400">{k.diversion_percentage}%</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-400">Open Citizen Reports</span>
            <span className="font-semibold text-amber-400">{k.open_citizen_reports}</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-400">Sorter Status</span>
            <StatusBadge status={data.machine_status?.status || "idle"} />
          </div>
          <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
            <p className="text-xs font-medium text-slate-400 mb-2">Recent Live Events</p>
            <div className="space-y-1.5 max-h-32 overflow-y-auto text-xs">
              {(data.recent_events || []).length === 0 ? (
                <p className="text-slate-500">No live WebSocket events yet. Trigger a detection or sorting simulation.</p>
              ) : (
                data.recent_events.slice().reverse().map((ev) => (
                  <div key={ev.event_id} className="rounded bg-slate-100 dark:bg-slate-800/70 px-2 py-1 flex justify-between">
                    <span className="font-medium text-emerald-400">{ev.type}</span>
                    <span className="text-slate-400">{new Date(ev.timestamp).toLocaleTimeString()}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// PAGE 2: Live AI Waste Detection
export function LiveDetectionPage() {
  const [history, setHistory] = useState([]);
  const [detectorStatus, setDetectorStatus] = useState(null);
  const [result, setResult] = useState(null);
  const [autoSort, setAutoSort] = useState(true);
  const [busy, setBusy] = useState(false);
  const [camActive, setCamActive] = useState(false);
  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const loadHistory = () =>
    api.detectionHistory().then((d) => {
      setHistory(d.detections || []);
      setDetectorStatus(d.detector_status);
    });

  useEffect(() => {
    loadHistory();
    return () => {
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const handleFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      const res = await api.detectImage(file, "upload", autoSort);
      setResult(res);
      loadHistory();
    } catch (err) {
      alert(err.message);
    } finally {
      setBusy(false);
    }
  };

  const toggleCamera = async () => {
    if (camActive) {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      setCamActive(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      streamRef.current = stream;
      if (videoRef.current) videoRef.current.srcObject = stream;
      setCamActive(true);
    } catch (err) {
      alert(`Camera unavailable: ${err.message}`);
    }
  };

  const captureFrame = async () => {
    if (!videoRef.current) return;
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    canvas.getContext("2d").drawImage(videoRef.current, 0, 0);
    canvas.toBlob(async (blob) => {
      if (!blob) return;
      setBusy(true);
      try {
        const res = await api.detectImage(new File([blob], "webcam.jpg", { type: "image/jpeg" }), "webcam", autoSort);
        setResult(res);
        loadHistory();
      } catch (err) {
        alert(err.message);
      } finally {
        setBusy(false);
      }
    }, "image/jpeg");
  };

  return (
    <div className="space-y-5">
      <DemoBanner text={`Detector mode: ${detectorStatus?.inference_mode || "loading"}. Never fabricates random labels or fake accuracy when YOLO weights are absent.`} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Upload Image or Live Webcam</h3>
            <label className="flex items-center gap-2 text-xs text-slate-400">
              <input type="checkbox" checked={autoSort} onChange={(e) => setAutoSort(e.target.checked)} className="rounded" />
              Trigger Sorting Simulator
            </label>
          </div>
          <div className="flex flex-wrap gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500">
              <Upload className="h-4 w-4" />
              {busy ? "Analyzing…" : "Upload Waste Image"}
              <input type="file" accept="image/*" onChange={handleFile} className="hidden" disabled={busy} />
            </label>
            <button onClick={toggleCamera} className="inline-flex items-center gap-2 rounded-lg border border-slate-600 px-4 py-2 text-xs font-medium hover:bg-slate-800">
              <Camera className="h-4 w-4" />
              {camActive ? "Stop Webcam" : "Start Webcam"}
            </button>
            {camActive && (
              <button onClick={captureFrame} disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500">
                Capture & Detect
              </button>
            )}
          </div>
          {camActive && <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg border border-slate-700" />}
          {result && (
            <div className="rounded-lg border border-slate-700 bg-slate-950/60 p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-sm capitalize text-emerald-400">
                  {result.predicted_category} ({(result.confidence * 100).toFixed(1)}%)
                </span>
                <StatusBadge status={result.requires_manual_review ? "manual_review" : "sorted"} />
              </div>
              <p><span className="text-slate-400">Mode:</span> {result.inference_mode} | <span className="text-slate-400">Latency:</span> {result.latency_ms} ms</p>
              <p><span className="text-slate-400">Destination:</span> {result.sorting_destination}</p>
              <p className="text-amber-300">{result.advisory_message}</p>
              <p className="text-slate-400">{result.note}</p>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h3 className="text-sm font-semibold mb-3">Recent Detection History</h3>
          <div className="overflow-x-auto max-h-80 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-700">
                <tr>
                  <th className="py-2">Category</th>
                  <th>Confidence</th>
                  <th>Mode</th>
                  <th>Latency</th>
                  <th>Destination</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {history.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2 capitalize font-medium">{d.predicted_category}</td>
                    <td>{(d.confidence * 100).toFixed(1)}%</td>
                    <td className="text-slate-400">{d.inference_mode}</td>
                    <td>{d.latency_ms} ms</td>
                    <td>{d.sorting_destination}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

// PAGE 3: Robotic Sorting Simulation
export function RoboticSortingPage() {
  const [machine, setMachine] = useState(null);
  const [events, setEvents] = useState([]);
  const [category, setCategory] = useState("plastic");
  const [confidence, setConfidence] = useState(0.84);
  const [simJam, setSimJam] = useState(false);
  const [animKey, setAnimKey] = useState(0);
  const [lastMsg, setLastMsg] = useState("");

  const load = () => {
    api.sortingStatus().then((d) => setMachine(d.machine));
    api.sortingHistory().then((d) => setEvents(d.events || []));
  };
  useEffect(() => { load(); }, []);

  const runSort = async () => {
    const res = await api.sortingSimulate({ category, confidence: Number(confidence), simulate_jam: simJam });
    setMachine(res.machine);
    setAnimKey((k) => k + 1);
    setLastMsg(res.event.reason);
    load();
  };

  const override = async (action, target_category = null) => {
    const res = await api.sortingOverride({ action, target_category });
    setMachine(res.machine);
    setLastMsg(res.message);
    load();
  };

  const angle = machine?.servo_angle_deg ?? 90;

  return (
    <div className="space-y-5">
      <DemoBanner text="Software SIMULATION Mode — no physical motors are connected. Safety interlock blocks hazardous waste, unknown items, and low-confidence (< 0.60) detections." />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Conveyor & Servo Gate Simulator ({machine?.machine_code || "SORT-SIM-01"})</h3>
            <StatusBadge status={machine?.status || "idle"} />
          </div>

          <div className="relative h-36 rounded-xl border border-slate-700 bg-slate-950 overflow-hidden flex items-center px-6">
            <div className="absolute inset-x-4 bottom-8 h-3 rounded bg-slate-800 border border-slate-700" />
            <div key={animKey} className="conveyor-item relative z-10 h-10 w-10 rounded-lg bg-emerald-500/90 border-2 border-white flex items-center justify-center text-[10px] font-bold text-slate-950 uppercase shadow-lg">
              {category.slice(0, 3)}
            </div>
            <div
              className="absolute right-12 bottom-10 origin-bottom h-20 w-2.5 rounded-full bg-sky-400 transition-transform duration-500"
              style={{ transform: `rotate(${angle - 90}deg)` }}
            />
            <div className="absolute right-4 top-3 text-right text-xs text-slate-400">
              <p>Servo Gate: <b className="text-sky-400">{angle}°</b></p>
              <p>Speed: {machine?.conveyor_speed_mps ?? 0.65} m/s</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs text-slate-400">Detected Category</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs">
                {["plastic", "paper", "cardboard", "metal", "glass", "organic", "e-waste", "general", "hazardous", "unknown"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-400">Confidence: {(confidence * 100).toFixed(0)}%</label>
              <input type="range" min="0.1" max="0.99" step="0.01" value={confidence} onChange={(e) => setConfidence(e.target.value)} className="mt-2.5 w-full" />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-300 mt-5">
              <input type="checkbox" checked={simJam} onChange={(e) => setSimJam(e.target.checked)} />
              Simulate Conveyor Jam
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            <button onClick={runSort} className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500">
              Run Sorting Cycle
            </button>
            <button onClick={() => override("force_sort", category)} className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500">
              Manual Override Sort
            </button>
            <button onClick={() => override("emergency_stop")} className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-500">
              <ShieldAlert className="h-4 w-4" /> EMERGENCY STOP
            </button>
            <button onClick={() => override("reset")} className="rounded-lg border border-slate-600 px-4 py-2 text-xs font-medium hover:bg-slate-800">
              Reset Interlocks
            </button>
          </div>
          {lastMsg && <p className="text-xs text-amber-300">{lastMsg}</p>}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <h3 className="text-sm font-semibold">Machine Safety Telemetry</h3>
          <p className="text-xs text-slate-400">Mode: <b className="text-slate-100">{machine?.mode}</b></p>
          <p className="text-xs text-slate-400">Hardware Connected: <b className="text-amber-400">{machine?.hardware_connected ? "YES" : "NO (Simulated)"}</b></p>
          <p className="text-xs text-slate-400">Emergency Stop: <b className={machine?.emergency_stop_engaged ? "text-rose-400" : "text-emerald-400"}>{machine?.emergency_stop_engaged ? "ENGAGED" : "Clear"}</b></p>
          <p className="text-xs text-slate-400">Total Sorted: <b>{machine?.total_sorted}</b> | Failed/Blocked: <b>{machine?.total_failed}</b></p>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
        <h3 className="text-sm font-semibold mb-3">Sorting Event Log</h3>
        <div className="overflow-x-auto max-h-64 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 border-b border-slate-700">
              <tr><th className="py-2">Category</th><th>Conf</th><th>Compartment</th><th>Servo</th><th>Status</th><th>Reason</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {events.map((e) => (
                <tr key={e.id}>
                  <td className="py-2 capitalize font-medium">{e.category}</td>
                  <td>{(e.confidence * 100).toFixed(0)}%</td>
                  <td>{e.target_compartment}</td>
                  <td>{e.servo_angle_deg}°</td>
                  <td><StatusBadge status={e.status} /></td>
                  <td className="text-slate-400">{e.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// PAGE 4: Smart Bin Monitoring
export function SmartBinsPage() {
  const [bins, setBins] = useState([]);
  const [selected, setSelected] = useState(null);
  const [pred, setPred] = useState(null);
  const [simFill, setSimFill] = useState(88);

  const load = () => api.bins().then((d) => setBins(d.bins || []));
  useEffect(() => { load(); }, []);

  const inspectBin = async (id) => {
    const detail = await api.binDetail(id);
    setSelected(detail);
    setSimFill(detail.bin.fill_level_pct);
  };

  const pushReading = async () => {
    if (!selected) return;
    await api.pushBinReading({ bin_id: selected.bin.id, fill_level_pct: Number(simFill), source: "simulator_ui" });
    load();
    inspectBin(selected.bin.id);
  };

  const runForecast = async () => {
    const res = await api.predictBins();
    setPred(res);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-400">Simulated ultrasonic + load-cell smart bins across 6 municipal wards.</p>
        <button onClick={runForecast} className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500">
          <Cpu className="h-4 w-4" /> Train & Compare Fill Predictors
        </button>
      </div>

      {pred && (
        <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-4 text-xs space-y-2">
          <p className="font-semibold text-sky-300">Baseline ML Comparison (Best: {pred.best_model} on {pred.sample_count} samples)</p>
          <p className="text-amber-300">{pred.warning}</p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {(pred.models || []).map((m) => (
              <div key={m.model_name} className="rounded bg-slate-900/80 p-2.5">
                <p className="font-semibold">{m.model_name}</p>
                <p className="text-slate-400">MAE: {m.mae} | RMSE: {m.rmse} | R²: {m.r2_score}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[540px] overflow-y-auto pr-1">
          {bins.map((b) => (
            <button
              key={b.id}
              onClick={() => inspectBin(b.id)}
              className={`text-left rounded-xl border p-3.5 transition ${selected?.bin?.id === b.id ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/70 hover:border-slate-700"}`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-200">{b.bin_code}</span>
                <StatusBadge status={b.priority} />
              </div>
              <p className="text-xs text-slate-400 mt-0.5 truncate">{b.label}</p>
              <div className="mt-2 h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className={`h-full ${b.fill_level_pct >= 90 ? "bg-rose-500" : b.fill_level_pct >= 75 ? "bg-amber-500" : "bg-emerald-500"}`}
                  style={{ width: `${Math.min(100, b.fill_level_pct)}%` }}
                />
              </div>
              <div className="mt-1.5 flex justify-between text-[11px] text-slate-400">
                <span className="capitalize">{b.waste_category} • {b.ward_name}</span>
                <span className="font-semibold text-white">{b.fill_level_pct}%</span>
              </div>
            </button>
          ))}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
          {selected ? (
            <>
              <h3 className="text-sm font-semibold">{selected.bin.bin_code} Telemetry</h3>
              <p className="text-xs text-slate-400">{selected.bin.label} ({selected.bin.ward_name})</p>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={selected.readings}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="id" hide />
                    <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                    <Line type="monotone" dataKey="fill_level_pct" stroke="#10b981" strokeWidth={2} dot={false} name="Fill %" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 pt-2 border-t border-slate-800">
                <label className="text-xs text-slate-400">Push Simulated Reading: {simFill}%</label>
                <input type="range" min="0" max="100" value={simFill} onChange={(e) => setSimFill(e.target.value)} className="w-full" />
                <button onClick={pushReading} className="w-full rounded-lg bg-sky-600 py-2 text-xs font-semibold text-white hover:bg-sky-500">
                  Send Sensor Reading
                </button>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-400">Select a smart bin to inspect historical fill readings and simulate ultrasonic sensor updates.</p>
          )}
        </div>
      </div>
    </div>
  );
}

// PAGE 5: City Waste Map
export function CityWasteMapPage() {
  const [bins, setBins] = useState([]);
  const [centers, setCenters] = useState([]);
  const [overview, setOverview] = useState(null);
  const [wards, setWards] = useState([]);

  useEffect(() => {
    api.bins().then((d) => setBins(d.bins || []));
    api.centers().then((d) => setCenters(d.centers || []));
    api.cityOverview().then(setOverview);
    api.cityWards().then((d) => setWards(d.wards || []));
  }, []);

  return (
    <div className="space-y-4">
      <DemoBanner text="Interactive GIS map of Hyderabad — KPHB Colony & nearby wards (Demo). Red/Amber markers indicate high-fill bins; Blue markers indicate simulated collection trucks; Teal markers indicate recycling/composting centers." />
      <CityWasteMapView bins={bins} centers={centers} vehicles={overview?.vehicles || []} heightClass="h-[460px]" />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {wards.map((w) => (
          <div key={w.id} className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 text-xs space-y-1">
            <div className="flex justify-between font-semibold">
              <span>{w.code} — {w.name}</span>
              <span className="text-emerald-400">{w.collection_efficiency_pct}% eff.</span>
            </div>
            <p className="text-slate-400">{w.zone} • {w.bin_count} bins • Avg fill {w.avg_fill_pct}%</p>
            <p className="text-rose-400">{w.critical_bins} critical bins</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// PAGE 6: Mobile App Reports
export function CitizenReportsPage() {
  const [reports, setReports] = useState([]);
  const [desc, setDesc] = useState("");
  const [rtype, setRtype] = useState("overflowing_bin");

  const load = () => api.reports().then((d) => setReports(d.reports || []));
  useEffect(() => { load(); }, []);

  const submit = async (e) => {
    e.preventDefault();
    if (!desc.trim()) return;
    await api.createReport({ report_type: rtype, description: desc, latitude: 17.442, longitude: 78.389, mask_location: true });
    setDesc("");
    load();
  };

  const advance = async (id, status) => {
    await api.updateReportStatus(id, status);
    load();
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <form onSubmit={submit} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3 h-fit">
        <h3 className="text-sm font-semibold">Submit Test Citizen Report</h3>
        <select value={rtype} onChange={(e) => setRtype(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs">
          <option value="overflowing_bin">Overflowing Bin</option>
          <option value="illegal_dumping">Illegal Dumping</option>
          <option value="collection_request">Collection Request</option>
        </select>
        <textarea value={desc} onChange={(e) => setDesc(e.target.value)} rows={4} placeholder="Describe waste issue…" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs" />
        <p className="text-[11px] text-slate-400">Location privacy masking is enabled by default (~110m rounding).</p>
        <button type="submit" className="w-full rounded-lg bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-500">Submit Report</button>
      </form>

      <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <h3 className="text-sm font-semibold mb-3">Citizen Reports Queue ({reports.length})</h3>
        <div className="space-y-2.5 max-h-[500px] overflow-y-auto">
          {reports.map((r) => (
            <div key={r.id} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold">{r.report_code} • <span className="capitalize text-sky-400">{r.report_type.replace(/_/g, " ")}</span></span>
                <StatusBadge status={r.status} />
              </div>
              <p className="text-slate-300">{r.description}</p>
              <div className="flex flex-wrap items-center justify-between gap-2 text-slate-500">
                <span>Coords: {r.latitude}, {r.longitude} {r.location_masked ? "(Masked)" : ""}</span>
                <div className="flex gap-1.5">
                  {["acknowledged", "in_progress", "resolved"].map((st) => (
                    <button key={st} onClick={() => advance(r.id, st)} className="rounded border border-slate-700 px-2 py-0.5 text-[10px] hover:bg-slate-800 capitalize">
                      {st.replace("_", " ")}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
