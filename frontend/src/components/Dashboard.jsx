import { useEffect, useState, memo } from "react";
import { createTask, listTasks, setNetworkOverride, forceSync, clearLogs, restartBackend } from "../api/client";
import { useNetworkStatus } from "../hooks/useNetworkStatus";
import StatusBadge from "./StatusBadge";
import TaskInput from "./TaskInput";
import TaskQueueView from "./TaskQueueView";

/* ── Toast notification component ───────────────────────────────────────── */
const Toast = memo(function Toast({ toast, onDismiss }) {
  if (!toast) return null;
  const styles = {
    success: "bg-emerald-950/95 border-emerald-700/60 text-emerald-200",
    warning: "bg-amber-950/95 border-amber-700/60 text-amber-200",
    error:   "bg-red-950/95 border-red-700/60 text-red-200",
    info:    "bg-slate-900/95 border-slate-700/60 text-slate-200",
  };
  const icons = { success: "✓", warning: "⚠", error: "✕", info: "ℹ" };
  return (
    <div
      className={`flex items-center justify-between gap-3 px-4 py-3 rounded-xl border text-sm shadow-2xl backdrop-blur animate-slide-in ${styles[toast.type] ?? styles.info}`}
      style={{ boxShadow: "0 8px 32px rgba(0,0,0,0.5)" }}
    >
      <div className="flex items-center gap-2.5">
        <span className="font-bold opacity-80 text-base">{icons[toast.type]}</span>
        <span className="leading-snug">{toast.message}</span>
      </div>
      <button onClick={onDismiss} className="opacity-40 hover:opacity-80 text-lg leading-none transition flex-shrink-0">×</button>
    </div>
  );
});

/* ── Demo mode control bar ───────────────────────────────────────────────── */
const DemoBar = memo(function DemoBar({ onOverride }) {
  return (
    <div className="glass rounded-xl px-4 py-2.5 flex items-center gap-2 flex-wrap">
      <span className="text-[11px] font-semibold uppercase tracking-widest text-slate-500 mr-1">Demo</span>
      <div className="h-3 w-px bg-slate-700 mx-1" />
      {[
        { label: "Force Online",   value: "online",   cls: "bg-emerald-950/80 text-emerald-300 border-emerald-800/50 hover:bg-emerald-900/80" },
        { label: "Force Degraded", value: "degraded", cls: "bg-amber-950/80 text-amber-300 border-amber-800/50 hover:bg-amber-900/80" },
        { label: "Force Offline",  value: "offline",  cls: "bg-slate-800/80 text-slate-300 border-slate-700/50 hover:bg-slate-700/80" },
      ].map(({ label, value, cls }) => (
        <button
          key={value}
          onClick={() => onOverride(value)}
          className={`px-3 py-1 text-[11px] font-semibold rounded-full border transition ${cls}`}
        >
          {label}
        </button>
      ))}
      <button
        onClick={() => onOverride(null)}
        className="ml-auto px-3 py-1 text-[11px] font-medium rounded-full bg-slate-900/80 text-slate-500 border border-slate-800 hover:text-slate-300 hover:border-slate-700 transition"
      >
        Reset (Real probe)
      </button>
    </div>
  );
});

/* ── Main Dashboard ──────────────────────────────────────────────────────── */
function Dashboard() {
  const { status } = useNetworkStatus();
  const [tasks, setTasks]           = useState([]);
  const [isSyncing, setIsSyncing]   = useState(false);
  const [isClearing, setIsClearing] = useState(false);
  const [isRestarting, setIsRestarting] = useState(false);
  const [toast, setToast]           = useState(null);

  /* toast helper */
  function showToast(message, type = "info") {
    setToast({ message, type });
    const t = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(t);
  }

  /* poll task list */
  async function refreshTasks() {
    try {
      const data = await listTasks();
      const fresh = [...data.tasks].reverse();
      setTasks(prev => {
        const same =
          prev.length === fresh.length &&
          prev.every((t, i) =>
            t.id === fresh[i].id &&
            t.status === fresh[i].status &&
            t.result === fresh[i].result &&
            t.error  === fresh[i].error
          );
        return same ? prev : fresh;
      });
    } catch {
      /* silent — backend may be restarting */
    }
  }

  useEffect(() => {
    refreshTasks();
    const id = setInterval(refreshTasks, 2000);
    return () => clearInterval(id);
  }, []);

  async function handleRestartBackend() {
    setIsRestarting(true);
    showToast("Starting backend process...", "info");
    try {
      await restartBackend();
      showToast("Backend process started successfully!", "success");
      await refreshTasks();
    } catch (err) {
      showToast(`Backend restart failed: ${err.message}`, "error");
    } finally {
      setIsRestarting(false);
    }
  }

  /* submit task */
  async function handleSubmit(prompt, priority, imageData = null, imageMediaType = null) {
    try {
      const created = await createTask(prompt, priority, imageData, imageMediaType);
      if (created.status === "completed") {
        showToast(`✓ Completed via ${created.route?.toUpperCase()}`, "success");
      } else if (created.status === "queued_offline") {
        showToast("Task queued offline — will sync when back online.", "warning");
      } else if (created.status === "failed" && created.error) {
        showToast(created.error, "error");
      }
    } catch (err) {
      showToast(`Submit failed: ${err.message}`, "error");
    } finally {
      await refreshTasks();
    }
  }

  async function handleDemoOverride(state) {
    await setNetworkOverride(state);
    showToast(`Network override: ${state ?? "Real Network"}`, "info");
  }

  async function handleSyncNow() {
    setIsSyncing(true);
    try {
      const res = await forceSync();
      if (res.synced_count > 0) {
        showToast(`Synced ${res.synced_count} task(s) — ${res.failed_count} failed`, "success");
      } else if (status?.connection_state === "offline") {
        showToast("Cannot sync while offline.", "warning");
      } else {
        showToast("No offline tasks to sync.", "info");
      }
      await refreshTasks();
    } catch (err) {
      showToast(`Sync failed: ${err.message}`, "error");
    } finally {
      setIsSyncing(false);
    }
  }

  async function handleClearLogs() {
    setIsClearing(true);
    try {
      await clearLogs();
      setTasks([]);
      showToast("Execution log cleared.", "info");
    } catch (err) {
      showToast(`Clear failed: ${err.message}`, "error");
    } finally {
      setIsClearing(false);
    }
  }

  const offlineCount = tasks.filter(t => t.status === "queued_offline").length;
  const isOnline     = status?.connection_state === "online" || status?.connection_state === "degraded";

  return (
    <div className="min-h-screen bg-[#020817] text-white bg-grid" style={{ fontFamily: "'Inter', system-ui, sans-serif" }}>

      {/* ── Ambient glow blobs ────────────────────────────────────────── */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="absolute -top-40 -left-40 w-96 h-96 rounded-full opacity-10"
          style={{ background: "radial-gradient(circle, #34d399, transparent)" }} />
        <div className="absolute -bottom-40 -right-40 w-96 h-96 rounded-full opacity-8"
          style={{ background: "radial-gradient(circle, #818cf8, transparent)" }} />
      </div>

      {/* ── Header ───────────────────────────────────────────────────── */}
      <header
        className="sticky top-0 z-20 border-b border-white/5 px-6 py-3 flex items-center justify-between"
        style={{ background: "rgba(2,8,23,0.85)", backdropFilter: "blur(20px)" }}
      >
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center text-base flex-shrink-0"
            style={{
              background: "linear-gradient(135deg, rgba(52,211,153,0.25), rgba(129,140,248,0.25))",
              border: "1px solid rgba(52,211,153,0.3)",
              boxShadow: "0 0 12px rgba(52,211,153,0.15)",
            }}
          >
            ⚡
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight leading-none" style={{
              background: "linear-gradient(135deg, #f1f5f9, #94a3b8)",
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
            }}>
              Sentinel AI
            </h1>
            <p className="text-[11px] text-slate-600 leading-none mt-0.5">
              Offline-first desktop assistant
            </p>
          </div>
        </div>

        {/* Right: Sync + Status */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleSyncNow}
            disabled={isSyncing}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-semibold transition disabled:opacity-50"
            style={{
              background: "rgba(99,102,241,0.12)",
              border: "1px solid rgba(99,102,241,0.25)",
              color: "#a5b4fc",
            }}
          >
            <span className={isSyncing ? "animate-spin inline-block" : "inline-block"}>🔄</span>
            <span>Sync Now</span>
            {offlineCount > 0 && (
              <span className="bg-indigo-500/30 px-1.5 py-0.5 rounded-full text-[10px] text-indigo-200 border border-indigo-500/20">
                {offlineCount}
              </span>
            )}
          </button>

          <StatusBadge status={status} />
        </div>
      </header>

      {/* ── Main content ─────────────────────────────────────────────── */}
      <main className="max-w-3xl mx-auto px-4 sm:px-6 py-8 flex flex-col gap-5">

        {/* Toast */}
        <Toast toast={toast} onDismiss={() => setToast(null)} />

        {/* Backend offline warning */}
        {!status && (
          <div
            className="flex items-center justify-between gap-3 px-4 py-3.5 rounded-xl border text-sm animate-slide-in"
            style={{
              background: "rgba(251,191,36,0.06)",
              borderColor: "rgba(251,191,36,0.25)",
              color: "#fde68a",
            }}
          >
            <div className="flex items-start gap-3">
              <span className="text-lg mt-0.5">⚠️</span>
              <div>
                <p className="font-semibold mb-0.5">Backend initializing or offline</p>
                <p className="text-xs opacity-70">
                  Backend auto-spawns on launch. If it was manually stopped, click restart to launch uvicorn automatically.
                </p>
              </div>
            </div>
            <button
              onClick={handleRestartBackend}
              disabled={isRestarting}
              className="px-3.5 py-1.5 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-200 font-medium text-xs hover:bg-amber-500/30 transition disabled:opacity-50 whitespace-nowrap"
            >
              {isRestarting ? "Starting..." : "⚡ Restart Backend"}
            </button>
          </div>
        )}

        {/* Backend not reachable (hard offline) */}
        {status === "offline" && (
          <div
            className="flex items-start gap-3 px-4 py-3.5 rounded-xl border text-sm animate-slide-in"
            style={{
              background: "rgba(251,191,36,0.06)",
              borderColor: "rgba(251,191,36,0.25)",
              color: "#fde68a",
            }}
          >
            <span className="text-lg mt-0.5">⚠️</span>
            <div>
              <p className="font-semibold mb-0.5">Backend not reachable</p>
              <p className="text-xs opacity-70">
                Run <code className="font-mono bg-black/30 px-1.5 py-0.5 rounded text-amber-300">./start.sh</code> from
                the project root to start both services, or manually start uvicorn in <code className="font-mono bg-black/30 px-1 rounded text-amber-300">backend/</code>.
              </p>
            </div>
          </div>
        )}


        {/* Demo bar */}
        <DemoBar onOverride={handleDemoOverride} />

        {/* Input area */}
        <section
          className="rounded-2xl border"
          style={{
            background: "rgba(15,23,42,0.7)",
            borderColor: "rgba(148,163,184,0.1)",
            boxShadow: "0 1px 3px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.04)",
          }}
        >
          <div className="px-4 pt-4 pb-3 border-b border-white/5">
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 rounded-full" style={{ background: "#34d399" }} />
              <span className="text-xs font-semibold uppercase tracking-widest text-slate-500">
                Command Input
              </span>
            </div>
          </div>
          <div className="p-4">
            <TaskInput onSubmit={handleSubmit} />
          </div>
        </section>

        {/* Execution log */}
        <section className="flex flex-col gap-3">
          <TaskQueueView
            tasks={tasks}
            onClearLogs={handleClearLogs}
            isClearing={isClearing}
          />
        </section>

      </main>

      {/* ── Footer ───────────────────────────────────────────────────── */}
      <footer className="text-center py-6 text-[11px] text-slate-700">
        Sentinel AI · Offline-first · {isOnline ? "Cloud AI enabled" : "Offline mode"}
      </footer>
    </div>
  );
}

export default Dashboard;