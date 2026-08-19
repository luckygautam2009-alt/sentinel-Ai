/**
 * StatusBadge — premium animated status indicator.
 * States: connecting (null), online, degraded, offline.
 */
function StatusBadge({ status }) {
  /* ── Connecting (no data yet) ─────────────────────────────────────────── */
  if (!status) {
    return (
      <div className="flex items-center gap-2.5 px-3.5 py-1.5 rounded-full bg-slate-800/80 border border-slate-700/50 backdrop-blur">
        <span className="relative flex h-2 w-2">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-slate-400 opacity-60" />
          <span className="relative inline-flex rounded-full h-2 w-2 bg-slate-500" />
        </span>
        <span className="text-xs font-semibold text-slate-400 tracking-wide">Connecting…</span>
      </div>
    );
  }

  const { connection_state, latency_ms, queue_depth } = status;

  const STATE_CONFIG = {
    online: {
      dot: "bg-emerald-400",
      ping: "bg-emerald-400",
      bg: "bg-emerald-950/60",
      border: "border-emerald-800/50",
      text: "text-emerald-300",
      label: "Online",
      pulse: true,
    },
    degraded: {
      dot: "bg-amber-400",
      ping: "bg-amber-300",
      bg: "bg-amber-950/60",
      border: "border-amber-800/50",
      text: "text-amber-300",
      label: "Degraded",
      pulse: true,
    },
    offline: {
      dot: "bg-slate-500",
      ping: "bg-slate-500",
      bg: "bg-slate-800/70",
      border: "border-slate-700/50",
      text: "text-slate-400",
      label: "Offline",
      pulse: false,
    },
  };

  const cfg = STATE_CONFIG[connection_state] ?? STATE_CONFIG.offline;
  const latencyStr = latency_ms != null ? `${Math.round(latency_ms)}ms` : null;

  return (
    <div
      className={`flex items-center gap-2.5 px-3.5 py-1.5 rounded-full border backdrop-blur transition-all duration-500 ${cfg.bg} ${cfg.border}`}
    >
      {/* Animated dot */}
      <span className="relative flex h-2 w-2 flex-shrink-0">
        {cfg.pulse && (
          <span
            className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-60 ${cfg.ping}`}
          />
        )}
        <span className={`relative inline-flex rounded-full h-2 w-2 ${cfg.dot}`} />
      </span>

      <span className={`text-xs font-bold tracking-wide ${cfg.text}`}>
        {cfg.label}
      </span>

      {latencyStr && (
        <span className={`text-[11px] opacity-60 ${cfg.text}`}>{latencyStr}</span>
      )}

      {queue_depth > 0 && (
        <span className="ml-0.5 bg-black/25 px-1.5 py-0.5 rounded-full text-[10px] font-semibold text-slate-300 border border-white/10">
          {queue_depth} queued
        </span>
      )}
    </div>
  );
}

export default StatusBadge;