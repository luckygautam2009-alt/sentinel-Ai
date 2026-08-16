import { memo } from "react";

/**
 * Renders a live list of tasks with their status, route, and result.
 * Purely presentational — memoized to prevent re-renders when task list hasn't changed.
 */
const TaskQueueView = memo(function TaskQueueView({ tasks }) {
  if (tasks.length === 0) {
    return (
      <div className="text-center py-12 px-4 rounded-xl border border-slate-800/80 bg-slate-900/30">
        <div className="text-3xl mb-2">📥</div>
        <p className="text-slate-400 font-medium text-sm">No tasks submitted yet</p>
        <p className="text-slate-500 text-xs mt-1">Submit a task above to test Sentinel AI's routing engine.</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between px-1">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Execution Log ({tasks.length})
        </h2>
      </div>
      {tasks.map((task) => (
        <TaskRow key={task.id} task={task} />
      ))}
    </div>
  );
});

const TaskRow = memo(function TaskRow({ task }) {
  const statusStyles = {
    pending: "bg-slate-800 text-slate-300 border-slate-700",
    processing: "bg-blue-950/80 text-blue-300 border-blue-800/50 animate-pulse",
    completed: "bg-emerald-950/80 text-emerald-300 border-emerald-800/50",
    failed: "bg-red-950/80 text-red-300 border-red-800/50",
    queued_offline: "bg-amber-950/80 text-amber-300 border-amber-800/50",
  };

  const priorityStyles = {
    critical: "text-red-400 bg-red-950/40 border-red-800/30",
    high: "text-amber-400 bg-amber-950/40 border-amber-800/30",
    normal: "text-slate-300 bg-slate-800/50 border-slate-700/30",
    low: "text-slate-400 bg-slate-900 border-slate-800",
  };

  const routeLabel = {
    cloud: "☁️ Cloud LLM",
    edge: "📱 Edge (Ollama)",
    unresolved: "— Unresolved",
  };

  return (
    <div className="bg-slate-900/80 rounded-xl p-4 border border-slate-800 shadow-sm flex flex-col gap-2 hover:border-slate-700/80 transition">
      <div className="flex items-start justify-between gap-4">
        <p className="text-slate-100 font-medium text-sm leading-snug">{task.prompt}</p>
        <span
          className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border whitespace-nowrap flex items-center gap-1.5 ${
            statusStyles[task.status] ?? "bg-slate-800 text-slate-300 border-slate-700"
          }`}
        >
          {task.status === "processing" && (
            <span className="inline-block w-2 h-2 rounded-full bg-blue-400 animate-ping" />
          )}
          {task.status}
        </span>
      </div>

      <div className="flex items-center gap-2.5 text-xs text-slate-400">
        <span className="font-mono bg-slate-950 px-2 py-0.5 rounded border border-slate-800 text-slate-300">
          {routeLabel[task.route] ?? task.route}
        </span>
        <span>•</span>
        <span
          className={`px-2 py-0.5 rounded text-[11px] font-medium border capitalize ${
            priorityStyles[task.priority] ?? priorityStyles.normal
          }`}
        >
          {task.priority} priority
        </span>
      </div>

      {task.status === "processing" && (
        <div className="mt-1 text-xs text-blue-300 bg-blue-950/40 border border-blue-900/40 rounded-lg p-3 font-mono flex items-center gap-2">
          <svg className="animate-spin h-3.5 w-3.5 text-blue-400" viewBox="0 0 24 24" fill="none">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
          </svg>
          <span>Executing generation request...</span>
        </div>
      )}

      {task.result && (
        <div className="mt-1 text-xs text-slate-200 bg-slate-950/90 border border-slate-800/80 rounded-lg p-3 font-mono leading-relaxed whitespace-pre-wrap">
          {task.result}
        </div>
      )}

      {task.error && task.status !== "completed" && (
        <div className="mt-1 text-xs text-red-300 bg-red-950/30 border border-red-900/40 rounded-lg p-2.5 font-mono">
          <span className="font-bold">Error:</span> {task.error}
        </div>
      )}
    </div>
  );
});

export default TaskQueueView;