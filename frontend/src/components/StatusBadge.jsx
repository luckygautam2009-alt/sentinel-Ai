/**
 * Color-coded status badge. Reads a `status` object shaped like
 * the /status API response and renders a live indicator.
 */
function StatusBadge({ status }) {
  if (!status) {
    return (
      <div className="flex items-center gap-2 px-4 py-2 rounded-full bg-slate-700 text-slate-300">
        <span className="w-2.5 h-2.5 rounded-full bg-slate-400 animate-pulse" />
        Connecting...
      </div>
    );
  }

  const { connection_state, latency_ms, queue_depth } = status;

  // Map each connection state to a color + label.
  const styles = {
    online: {
      dot: "bg-emerald-400",
      bg: "bg-emerald-950",
      text: "text-emerald-300",
      label: "Online",
    },
    degraded: {
      dot: "bg-amber-400",
      bg: "bg-amber-950",
      text: "text-amber-300",
      label: "Degraded",
    },
    offline: {
      dot: "bg-slate-400",
      bg: "bg-slate-800",
      text: "text-slate-300",
      label: "Offline",
    },
  };

  const style = styles[connection_state] ?? styles.offline;

  return (
    <div
      className={`flex items-center gap-2 px-4 py-2 rounded-full ${style.bg} ${style.text}`}
    >
      <span className={`w-2.5 h-2.5 rounded-full ${style.dot}`} />
      <span className="font-semibold">{style.label}</span>
      <span className="text-sm opacity-70">
        {latency_ms.toFixed(0)}ms
      </span>
      {queue_depth > 0 && (
        <span className="text-sm bg-black/20 px-2 py-0.5 rounded-full">
          {queue_depth} queued
        </span>
      )}
    </div>
  );
}

export default StatusBadge;