export function StatCard({ label, value, sublabel, icon: Icon, accent = "emerald" }) {
  const accentMap = {
    emerald: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    blue: "text-sky-400 bg-sky-500/10 border-sky-500/20",
    amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    red: "text-rose-400 bg-rose-500/10 border-rose-500/20",
    slate: "text-slate-300 bg-slate-500/10 border-slate-500/20",
  };
  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
            {label}
          </p>
          <p className="mt-1.5 text-2xl font-bold text-slate-900 dark:text-white">{value}</p>
          {sublabel && (
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{sublabel}</p>
          )}
        </div>
        {Icon && (
          <div className={`rounded-lg border p-2 ${accentMap[accent] || accentMap.emerald}`}>
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  );
}

export function StatusBadge({ status }) {
  const s = (status || "").toLowerCase();
  let cls = "bg-slate-500/15 text-slate-300 border-slate-500/30";
  if (["sorted", "online", "available", "completed", "resolved", "ok", "connected"].includes(s)) {
    cls = "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
  } else if (["warning", "high", "pending", "in_progress", "acknowledged", "manual_review", "en_route"].includes(s)) {
    cls = "bg-amber-500/15 text-amber-400 border-amber-500/30";
  } else if (["critical", "emergency_stop", "emergency_stopped", "jammed", "blocked_low_confidence", "anomaly", "offline"].includes(s)) {
    cls = "bg-rose-500/15 text-rose-400 border-rose-500/30";
  } else if (["planned", "assigned", "submitted", "simulation"].includes(s)) {
    cls = "bg-sky-500/15 text-sky-400 border-sky-500/30";
  }
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${cls}`}>
      {String(status || "unknown").replace(/_/g, " ")}
    </span>
  );
}

export function DemoBanner({ text }) {
  return (
    <div className="mb-4 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-800 dark:text-amber-300">
      <strong className="font-semibold">Transparency Notice:</strong>{" "}
      {text || "Operating in SIMULATION / DEMONSTRATION mode. Simulated sensors and indicative emission factors are clearly labeled."}
    </div>
  );
}
