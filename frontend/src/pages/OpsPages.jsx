import { useEffect, useState } from "react";
import { Bell, Check, Cpu, Route, Settings, Shield, Users } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { DemoBanner, StatCard, StatusBadge } from "../components/StatCard";
import CityWasteMapView from "../maps/CityWasteMapView";

// PAGE 7: Collection Route Optimization
export function RouteOptimizationPage() {
  const [routes, setRoutes] = useState([]);
  const [bins, setBins] = useState([]);
  const [minFill, setMinFill] = useState(65);
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.routes().then((d) => setRoutes(d.routes || []));
    api.bins().then((d) => setBins(d.bins || []));
  };
  useEffect(() => { load(); }, []);

  const optimize = async () => {
    setBusy(true);
    try {
      await api.optimizeRoutes({ min_fill_pct: Number(minFill), avg_speed_kmh: 24 });
      load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <DemoBanner text="Route optimizer uses Google OR-Tools CVRP when installed, or Nearest-Neighbor + 2-opt CVRP fallback. No live traffic feed is connected (static Haversine × 1.28 road factor)." />
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
        <label className="text-xs text-slate-300">Min Bin Fill Threshold: <b>{minFill}%</b></label>
        <input type="range" min="30" max="90" value={minFill} onChange={(e) => setMinFill(e.target.value)} />
        <button onClick={optimize} disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500">
          <Route className="h-4 w-4" /> {busy ? "Optimizing…" : "Optimize Collection Routes"}
        </button>
      </div>

      <CityWasteMapView bins={bins} routes={routes} heightClass="h-[380px]" />

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {routes.map((r) => (
          <div key={r.id} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 text-xs space-y-1.5">
            <div className="flex justify-between font-bold">
              <span>{r.route_code} — {r.vehicle_code}</span>
              <StatusBadge status={r.status} />
            </div>
            <p className="text-slate-400">Driver: {r.driver_name} | Solver: <b className="text-sky-400">{r.solver_used}</b></p>
            <p>Distance: <b>{r.total_distance_km} km</b> | Est. Time: <b>{r.estimated_duration_min} min</b> | Load: <b>{r.total_load_kg} kg</b> ({r.bin_count} bins)</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// PAGE 8: Environmental Analytics
export function SustainabilityPage() {
  const [data, setData] = useState(null);
  useEffect(() => { api.sustainability().then(setData); }, []);
  if (!data) return <div className="p-4 text-slate-400">Loading sustainability metrics…</div>;
  const t = data.totals;

  return (
    <div className="space-y-5">
      <DemoBanner text={data.disclaimer} />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Processed (Demo)" value={`${t.total_processed_measured_kg} kg`} accent="blue" />
        <StatCard label="Dry Recycled" value={`${t.dry_recycled_kg} kg`} sublabel={`${t.dry_recycling_rate_pct}% rate`} accent="emerald" />
        <StatCard label="Organic Composted" value={`${t.organic_composted_kg} kg`} sublabel="Wet waste diverted" accent="emerald" />
        <StatCard label="Est. CO₂e Avoided" value={`${t.estimated_co2e_avoided_kg} kg`} sublabel="Calculated estimate" accent="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="text-sm font-semibold mb-3">Waste by Category (Diverted vs Landfill kg)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_category}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="diverted_kg" fill="#10b981" name="Diverted (kg)" />
                <Bar dataKey="landfill_kg" fill="#f59e0b" name="Landfill (kg)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
          <h3 className="text-sm font-semibold">AI Efficiency Recommendations</h3>
          <ul className="space-y-2 text-xs text-slate-300 list-disc pl-4">
            {data.recommendations.map((rec, i) => <li key={i}>{rec}</li>)}
          </ul>
          <h4 className="text-xs font-semibold text-slate-400 pt-2">Documented Emission Factor Assumptions</h4>
          <div className="max-h-40 overflow-y-auto text-[11px] divide-y divide-slate-800">
            {data.conversion_factors.map((f) => (
              <div key={f.category} className="py-1 flex justify-between">
                <span className="capitalize font-medium">{f.category}</span>
                <span className="text-slate-400">{f.co2e_factor_kg_per_kg} kg CO₂e/kg</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

// PAGE 9: AI Model Performance
export function ModelPerformancePage() {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => api.models().then(setData);
  useEffect(() => { load(); }, []);

  const trainNow = async () => {
    setBusy(true);
    try {
      await api.trainModels();
      load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-400">Real evaluation logs only — zero fabricated accuracy metrics.</p>
        <button onClick={trainNow} disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white">
          <Cpu className="h-4 w-4" /> {busy ? "Training…" : "Run Bin-Fill Baseline Training"}
        </button>
      </div>
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="text-slate-400 border-b border-slate-700">
            <tr><th className="py-2">Model</th><th>Type</th><th>Dataset</th><th>MAE</th><th>RMSE</th><th>R²</th><th>mAP50</th><th>Real Eval?</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {(data?.metrics || []).map((m) => (
              <tr key={m.id}>
                <td className="py-2 font-medium">{m.model_name}</td>
                <td>{m.model_type}</td>
                <td className="text-slate-400">{m.dataset_name}</td>
                <td>{m.mae ?? "—"}</td>
                <td>{m.rmse ?? "—"}</td>
                <td>{m.r2_score ?? "—"}</td>
                <td>{m.map50 ?? "—"}</td>
                <td><StatusBadge status={m.is_evaluated_on_real_data ? "ok" : "manual_review"} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// PAGE 10: Device and Sensor Management
export function DevicesPage() {
  const [bins, setBins] = useState([]);
  const [machine, setMachine] = useState(null);
  useEffect(() => {
    api.bins().then((d) => setBins(d.bins || []));
    api.sortingStatus().then((d) => setMachine(d.machine));
  }, []);

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 text-xs space-y-1">
        <h3 className="text-sm font-semibold">Sorting Controller Hardware</h3>
        <p>{machine?.name} — Mode: <b>{machine?.mode}</b> | Connected: <b>{machine?.hardware_connected ? "YES" : "NO (Simulation)"}</b></p>
      </div>
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">Registered Smart Bin Sensor Nodes ({bins.length})</h3>
        <table className="w-full text-xs text-left">
          <thead className="text-slate-400 border-b border-slate-700">
            <tr><th className="py-2">Code</th><th>Location</th><th>Battery</th><th>Temp</th><th>Status</th><th>Mode</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {bins.map((b) => (
              <tr key={b.id}>
                <td className="py-2 font-medium">{b.bin_code}</td>
                <td>{b.label}</td>
                <td>{b.battery_pct.toFixed(0)}%</td>
                <td>{b.temperature_c}°C</td>
                <td><StatusBadge status={b.sensor_status} /></td>
                <td className="text-slate-400">{b.is_simulated ? "Simulated" : "Physical"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// PAGE 11: Alerts and Notifications
export function AlertsPage() {
  const [items, setItems] = useState([]);
  const load = () => api.notifications().then((d) => setItems(d.notifications || []));
  useEffect(() => { load(); }, []);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
      <h3 className="text-sm font-semibold flex items-center gap-2"><Bell className="h-4 w-4 text-amber-400" /> System Alerts & Notifications</h3>
      {items.map((n) => (
        <div key={n.id} className={`rounded-lg border p-3 text-xs flex items-start justify-between gap-3 ${n.is_read ? "border-slate-800 opacity-60" : "border-slate-700 bg-slate-950/60"}`}>
          <div>
            <div className="flex items-center gap-2 mb-1">
              <StatusBadge status={n.severity} />
              <span className="font-semibold">{n.title}</span>
            </div>
            <p className="text-slate-400">{n.message}</p>
          </div>
          {!n.is_read && (
            <button onClick={() => api.markRead(n.id).then(load)} className="rounded border border-slate-700 px-2.5 py-1 hover:bg-slate-800 inline-flex items-center gap-1">
              <Check className="h-3 w-3" /> Read
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

// PAGE 12: User and Role Management
export function UsersRolesPage() {
  const [data, setData] = useState({ users: [], roles: [] });
  const [logs, setLogs] = useState([]);
  useEffect(() => {
    api.users().then(setData);
    api.auditLogs().then((d) => setLogs(d.logs || []));
  }, []);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-4 overflow-x-auto">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2"><Users className="h-4 w-4 text-emerald-400" /> Users</h3>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 border-b border-slate-700">
              <tr><th className="py-2">Name</th><th>Email</th><th>Role</th><th>Lang</th><th>Points</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {data.users.map((u) => (
                <tr key={u.id}>
                  <td className="py-2 font-medium">{u.full_name}</td>
                  <td className="text-slate-400">{u.email}</td>
                  <td><StatusBadge status={u.role} /></td>
                  <td className="uppercase">{u.preferred_language}</td>
                  <td>{u.sustainability_points}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5">
          <h3 className="text-sm font-semibold flex items-center gap-2"><Shield className="h-4 w-4 text-sky-400" /> RBAC Roles</h3>
          {data.roles.map((r) => (
            <div key={r.id} className="rounded bg-slate-950/60 p-2.5 text-xs">
              <p className="font-bold capitalize text-emerald-400">{r.name}</p>
              <p className="text-slate-400">{r.description}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">Recent Audit Logs ({logs.length})</h3>
        <table className="w-full text-xs text-left">
          <thead className="text-slate-400 border-b border-slate-700">
            <tr><th className="py-2">Actor</th><th>Action</th><th>Resource</th><th>Time</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {logs.slice(0, 20).map((l) => (
              <tr key={l.id}>
                <td className="py-2 text-slate-300">{l.actor_email}</td>
                <td className="font-mono text-emerald-400">{l.action}</td>
                <td className="text-slate-400">{l.resource} {l.resource_id ? `(${l.resource_id})` : ""}</td>
                <td className="text-slate-500">{l.created_at ? new Date(l.created_at).toLocaleString() : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// PAGE 13: System Configuration
export function ConfigPage() {
  const [cfg, setCfg] = useState(null);
  const [saved, setSaved] = useState("");
  useEffect(() => { api.config().then(setCfg); }, []);

  const save = async () => {
    const updated = await api.updateConfig({
      sorting_min_confidence: Number(cfg.sorting_min_confidence),
      yolo_confidence_threshold: Number(cfg.yolo_confidence_threshold),
      operating_mode: cfg.operating_mode,
    });
    setCfg(updated);
    setSaved("Configuration updated.");
    setTimeout(() => setSaved(""), 3000);
  };

  if (!cfg) return <div className="p-4 text-slate-400">Loading config…</div>;
  return (
    <div className="max-w-xl rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
      <h3 className="text-sm font-semibold flex items-center gap-2"><Settings className="h-4 w-4 text-emerald-400" /> Ecosystem Configuration</h3>
      <div className="space-y-3 text-xs">
        <div>
          <label className="text-slate-400">Operating Mode</label>
          <select value={cfg.operating_mode} onChange={(e) => setCfg({ ...cfg, operating_mode: e.target.value })} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2">
            <option value="SIMULATION">SIMULATION (Software-Only)</option>
            <option value="HARDWARE">HARDWARE (Raspberry Pi / ESP32)</option>
          </select>
        </div>
        <div>
          <label className="text-slate-400">Minimum Sorting Confidence Interlock: <b>{cfg.sorting_min_confidence}</b></label>
          <input type="range" min="0.3" max="0.95" step="0.05" value={cfg.sorting_min_confidence} onChange={(e) => setCfg({ ...cfg, sorting_min_confidence: e.target.value })} className="w-full" />
        </div>
        <div>
          <label className="text-slate-400">YOLO Detection Threshold: <b>{cfg.yolo_confidence_threshold}</b></label>
          <input type="range" min="0.1" max="0.9" step="0.05" value={cfg.yolo_confidence_threshold} onChange={(e) => setCfg({ ...cfg, yolo_confidence_threshold: e.target.value })} className="w-full" />
        </div>
        <button onClick={save} className="rounded-lg bg-emerald-600 px-4 py-2 font-semibold text-white hover:bg-emerald-500">Save Configuration</button>
        {saved && <p className="text-emerald-400">{saved}</p>}
      </div>
    </div>
  );
}
