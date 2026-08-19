import { memo, useState } from "react";

/* ── Intent → icon mapping ─────────────────────────────────────────────── */
const INTENT_ICONS = {
  SET_VOLUME: "🔊",
  MUTE: "🔇",
  UNMUTE: "🔊",
  INCREASE_VOLUME: "🔊",
  DECREASE_VOLUME: "🔉",
  SET_BRIGHTNESS: "☀️",
  INCREASE_BRIGHTNESS: "🌤️",
  DECREASE_BRIGHTNESS: "🌑",
  OPEN_APP: "🚀",
  OPEN_WEBSITE: "🌐",
  TAKE_SCREENSHOT: "📸",
  PLAY_MUSIC: "▶️",
  PAUSE_MUSIC: "⏸️",
  RESUME_MUSIC: "▶️",
  SKIP_MUSIC: "⏭️",
  PREVIOUS_MUSIC: "⏮️",
  SET_TIMER: "⏱️",
  WHATSAPP_OPEN: "💬",
  WHATSAPP_MESSAGE: "💬",
  CALL_CONTACT: "📞",
  DICTATE_TO_APP: "✍️",
  COMPOUND_ACTION: "⚡",
  ASK_AI: "🤖",
};

function getIntentFromTask(task) {
  const r = (task.result || "").toLowerCase();
  const p = (task.prompt || "").toLowerCase();
  if (task.route === "cloud") return "ASK_AI";
  if (p.match(/\blikho\b|\btype\b|\bdictate\b/)) return "DICTATE_TO_APP";
  if (p.includes("call")) return "CALL_CONTACT";
  if (p.includes("message") || (p.includes("whatsapp") && p.includes("bolo"))) return "WHATSAPP_MESSAGE";
  if (p.includes("whatsapp")) return "WHATSAPP_OPEN";
  if (p.match(/\bvolume\b/)) return r.includes("muted") ? "MUTE" : r.includes("unmuted") ? "UNMUTE" : "SET_VOLUME";
  if (p.includes("brightness")) return "SET_BRIGHTNESS";
  if (p.includes("screenshot")) return "TAKE_SCREENSHOT";
  if (p.includes("timer")) return "SET_TIMER";
  if (p.match(/\bplay\b|\bchalao\b|\bbajao\b|\bsong\b|\bspotify\b/)) return "PLAY_MUSIC";

  if (p.match(/\bpause\b|\bstop music\b/)) return "PAUSE_MUSIC";
  if (p.match(/\bopen\b|\blaunch\b|\bkholo\b/)) return "OPEN_APP";
  if (p.match(/\byoutube\b|\bgithub\b|\btwitter\b|\binstagram\b/)) return "OPEN_WEBSITE";
  return "OPEN_APP";
}

/* ── Status pill ───────────────────────────────────────────────────────── */
const STATUS_PILL = {
  pending:        { cls: "bg-slate-800/80 border-slate-700/50 text-slate-400",    label: "Pending",  dot: "bg-slate-500" },
  processing:     { cls: "bg-blue-950/80 border-blue-700/50 text-blue-300",       label: "Running",  dot: "bg-blue-400 animate-ping" },
  completed:      { cls: "bg-emerald-950/80 border-emerald-700/50 text-emerald-300", label: "Success", dot: "bg-emerald-400" },
  failed:         { cls: "bg-red-950/80 border-red-700/50 text-red-300",          label: "Failed",   dot: "bg-red-400" },
  queued_offline: { cls: "bg-amber-950/80 border-amber-700/50 text-amber-300",    label: "Queued",   dot: "bg-amber-400" },
};

/* ── Route badge ─────────────────────────────────────────────────────────── */
function RouteBadge({ task }) {
  if (task.route === "cloud") {
    return (
      <span className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-sky-950/70 border border-sky-700/40 text-sky-300 text-[10px] font-semibold">
        ☁️ Gemini
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-violet-950/70 border border-violet-700/40 text-violet-300 text-[10px] font-semibold">
      🖥️ Local
    </span>
  );
}

/* ── Timestamp formatter ─────────────────────────────────────────────────── */
function formatTime(iso) {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return null;
  }
}

/* ── Individual task card ────────────────────────────────────────────────── */
const TaskCard = memo(function TaskCard({ task }) {
  const [expanded, setExpanded] = useState(false);
  const pill    = STATUS_PILL[task.status] ?? STATUS_PILL.pending;
  const intent  = getIntentFromTask(task);
  const icon    = INTENT_ICONS[intent] ?? "⚡";
  const prio    = task.priority;
  const ts      = formatTime(task.completed_at || task.created_at);
  const hasResult = task.result && task.result.length > 0;
  const hasError  = task.error && task.status !== "completed";
  const isLong    = (task.result || "").length > 200;

  const PRIO_COLORS = {
    critical: "text-red-400",
    high:     "text-amber-400",
    normal:   "text-slate-400",
    low:      "text-slate-600",
  };

  return (
    <div
      className="rounded-xl border transition-all duration-200 hover:border-slate-600/60 animate-slide-in overflow-hidden"
      style={{
        background: "rgba(15,23,42,0.75)",
        borderColor: task.status === "completed"
          ? "rgba(52,211,153,0.12)"
          : task.status === "failed"
          ? "rgba(239,68,68,0.12)"
          : task.status === "processing"
          ? "rgba(96,165,250,0.15)"
          : "rgba(148,163,184,0.08)",
      }}
    >
      {/* ── Header row ────────────────────────────────────────────── */}
      <div className="flex items-start gap-3 px-4 pt-3.5 pb-2">
        {/* Intent icon */}
        <div
          className="w-8 h-8 rounded-lg flex items-center justify-center text-sm flex-shrink-0 mt-0.5"
          style={{
            background: "rgba(148,163,184,0.07)",
            border: "1px solid rgba(148,163,184,0.12)",
          }}
        >
          {icon}
        </div>

        {/* Prompt */}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-slate-100 leading-snug truncate" title={task.prompt}>
            {task.prompt}
          </p>
          <div className="flex items-center gap-2 mt-1.5 flex-wrap">
            <RouteBadge task={task} />

            {/* Priority */}
            <span className={`text-[10px] font-semibold capitalize ${PRIO_COLORS[prio] ?? PRIO_COLORS.normal}`}>
              {prio}
            </span>

            {/* Timestamp */}
            {ts && <span className="text-[10px] text-slate-600 font-mono">{ts}</span>}
          </div>
        </div>

        {/* Status pill */}
        <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-bold flex-shrink-0 ${pill.cls}`}>
          <span className={`w-1.5 h-1.5 rounded-full inline-block ${pill.dot}`} />
          {pill.label}
        </div>
      </div>

      {/* ── Processing shimmer ─────────────────────────────────────── */}
      {task.status === "processing" && (
        <div className="mx-4 mb-3 rounded-lg overflow-hidden h-8 shimmer border border-blue-900/20" />
      )}

      {/* ── Result block ──────────────────────────────────────────── */}
      {hasResult && (
        <div className="mx-4 mb-3">
          <div
            className={`text-xs font-mono text-slate-200 rounded-lg px-3 py-2.5 border leading-relaxed whitespace-pre-wrap overflow-hidden transition-all duration-300 ${
              isLong && !expanded ? "max-h-24" : ""
            }`}
            style={{
              background: "rgba(2,8,23,0.7)",
              borderColor: "rgba(148,163,184,0.08)",
              maskImage: isLong && !expanded ? "linear-gradient(to bottom, black 60%, transparent)" : "none",
              WebkitMaskImage: isLong && !expanded ? "linear-gradient(to bottom, black 60%, transparent)" : "none",
            }}
          >
            {task.result}
          </div>
          {isLong && (
            <button
              onClick={() => setExpanded(v => !v)}
              className="mt-1.5 px-2 text-[11px] text-slate-500 hover:text-slate-300 transition"
            >
              {expanded ? "▲ Show less" : "▼ Show more"}
            </button>
          )}
        </div>
      )}

      {/* ── Error block ───────────────────────────────────────────── */}
      {hasError && (
        <div
          className="mx-4 mb-3 rounded-lg px-3 py-2.5 border text-xs font-mono text-red-300 leading-relaxed"
          style={{ background: "rgba(127,29,29,0.2)", borderColor: "rgba(239,68,68,0.2)" }}
        >
          <span className="font-bold text-red-400">Error: </span>{task.error}
        </div>
      )}
    </div>
  );
});

/* ── Empty state ─────────────────────────────────────────────────────────── */
function EmptyState() {
  return (
    <div
      className="flex flex-col items-center justify-center py-16 px-6 rounded-2xl border text-center"
      style={{
        background: "rgba(15,23,42,0.4)",
        borderColor: "rgba(148,163,184,0.07)",
        backgroundImage: "radial-gradient(circle at 50% 50%, rgba(52,211,153,0.03), transparent 60%)",
      }}
    >
      <div className="text-4xl mb-3 opacity-40">📋</div>
      <p className="text-slate-400 font-semibold text-sm mb-1">No tasks yet</p>
      <p className="text-slate-600 text-xs max-w-xs leading-relaxed">
        Submit a command above — voice or text. Every action is logged here with its intent, route, and result.
      </p>
      <div className="mt-5 flex gap-2 flex-wrap justify-center">
        {["open whatsapp", "play kesariya", "volume 40%", "youtube kholo"].map(ex => (
          <span key={ex} className="px-2.5 py-1 rounded-full text-[11px] font-mono bg-slate-900/80 border border-slate-800 text-slate-500">
            {ex}
          </span>
        ))}
      </div>
    </div>
  );
}

/* ── TaskQueueView ───────────────────────────────────────────────────────── */
const TaskQueueView = memo(function TaskQueueView({ tasks, onClearLogs, isClearing }) {
  const completed = tasks.filter(t => t.status === "completed").length;
  const failed    = tasks.filter(t => t.status === "failed").length;

  return (
    <div className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between px-0.5">
        <div className="flex items-center gap-2.5">
          <span className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">
            Execution Log
          </span>
          {tasks.length > 0 && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-800/80 border border-slate-700/50 text-slate-400">
              {tasks.length}
            </span>
          )}
          {tasks.length > 0 && (
            <div className="flex items-center gap-1.5 text-[10px]">
              {completed > 0 && <span className="text-emerald-500 font-semibold">{completed} ✓</span>}
              {failed    > 0 && <span className="text-red-500 font-semibold">{failed} ✗</span>}
            </div>
          )}
        </div>

        {onClearLogs && tasks.length > 0 && (
          <button
            onClick={onClearLogs}
            disabled={isClearing}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium text-slate-500 border border-slate-800 hover:bg-red-950/40 hover:text-red-400 hover:border-red-800/50 transition disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <span>🗑️</span>
            <span>{isClearing ? "Clearing…" : "Clear"}</span>
          </button>
        )}
      </div>

      {/* Task cards or empty state */}
      {tasks.length === 0 ? (
        <EmptyState />
      ) : (
        <div className="flex flex-col gap-2.5">
          {tasks.map(task => <TaskCard key={task.id} task={task} />)}
        </div>
      )}
    </div>
  );
});

export default TaskQueueView;