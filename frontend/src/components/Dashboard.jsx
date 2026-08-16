import { useEffect, useState } from "react";
import { createTask, listTasks, setNetworkOverride, forceSync } from "../api/client";
import { useNetworkStatus } from "../hooks/useNetworkStatus";
import StatusBadge from "./StatusBadge";
import TaskInput from "./TaskInput";
import TaskQueueView from "./TaskQueueView";

function Dashboard() {
  const { status } = useNetworkStatus();
  const [tasks, setTasks] = useState([]);
  const [isSyncing, setIsSyncing] = useState(false);
  const [toast, setToast] = useState(null);

  function showToast(message, type = "info") {
    setToast({ message, type });
    setTimeout(() => setToast(null), 4000);
  }

  async function refreshTasks() {
    try {
      const data = await listTasks();
      const newTasks = [...data.tasks].reverse();
      setTasks((prev) => {
        if (
          prev.length === newTasks.length &&
          prev.every(
            (t, idx) =>
              t.id === newTasks[idx].id &&
              t.status === newTasks[idx].status &&
              t.result === newTasks[idx].result &&
              t.error === newTasks[idx].error
          )
        ) {
          return prev;
        }
        return newTasks;
      });
    } catch (err) {
      console.error("Failed to fetch tasks:", err);
    }
  }

  useEffect(() => {
    refreshTasks();
    const intervalId = setInterval(refreshTasks, 2000);
    return () => clearInterval(intervalId);
  }, []);

  async function handleSubmit(prompt, priority, imageData = null, imageMediaType = null) {
    try {
      const created = await createTask(prompt, priority, imageData, imageMediaType);
      if (created.status === "completed") {
        showToast(`Task completed via ${created.route.toUpperCase()}`, "success");
      } else if (created.status === "queued_offline") {
        showToast("Task queued offline — will auto-sync when online.", "warning");
      } else if (created.status === "failed" && created.error) {
        showToast(created.error, "error");
      }
    } catch (err) {
      showToast(`Error submitting task: ${err.message}`, "error");
    } finally {
      await refreshTasks();
    }
  }

  async function handleDemoOverride(state) {
    await setNetworkOverride(state);
    showToast(`Network state override: ${state ?? "Real Network"}`, "info");
  }

  async function handleSyncNow() {
    setIsSyncing(true);
    try {
      const res = await forceSync();
      if (res.synced_count > 0) {
        showToast(`Synced ${res.synced_count} tasks! (${res.failed_count} failed)`, "success");
      } else if (status?.connection_state === "offline") {
        showToast("Cannot sync while OFFLINE.", "warning");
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

  const queuedOfflineCount = tasks.filter((t) => t.status === "queued_offline").length;

  return (
    <div className="min-h-screen bg-slate-950 text-white font-sans">
      <header className="border-b border-slate-800/80 bg-slate-900/40 backdrop-blur px-8 py-4 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center font-bold text-emerald-400">
            ⚡
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-100">Sentinel AI</h1>
            <p className="text-xs text-slate-400 font-medium">
              AI should fail gracefully, not catastrophically.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button
            onClick={handleSyncNow}
            disabled={isSyncing}
            className="flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-indigo-950 text-indigo-300 border border-indigo-800/60 hover:bg-indigo-900 disabled:opacity-50 transition"
          >
            {isSyncing ? (
              <span className="animate-spin text-xs">🔄</span>
            ) : (
              <span>🔄 Sync Now</span>
            )}
            {queuedOfflineCount > 0 && (
              <span className="bg-indigo-500/30 px-1.5 py-0.5 rounded-full text-[10px] text-indigo-200">
                {queuedOfflineCount}
              </span>
            )}
          </button>
          <StatusBadge status={status} />
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-8 py-8 flex flex-col gap-6">
        {/* Notification Toast Alert */}
        {toast && (
          <div
            className={`p-3 rounded-lg border text-sm flex items-center justify-between transition ${
              toast.type === "success"
                ? "bg-emerald-950/80 border-emerald-800 text-emerald-300"
                : toast.type === "warning"
                ? "bg-amber-950/80 border-amber-800 text-amber-300"
                : toast.type === "error"
                ? "bg-red-950/80 border-red-800 text-red-300"
                : "bg-slate-900 border-slate-800 text-slate-300"
            }`}
          >
            <span>{toast.message}</span>
            <button
              onClick={() => setToast(null)}
              className="text-xs opacity-60 hover:opacity-100 ml-4"
            >
              ✕
            </button>
          </div>
        )}

        {/* Demo-mode network override controls */}
        <div className="flex items-center gap-2 bg-slate-900/60 border border-slate-800/80 rounded-xl p-3.5 backdrop-blur">
          <span className="text-xs font-medium text-slate-400 mr-1">Demo Mode:</span>
          <button
            onClick={() => handleDemoOverride("online")}
            className="px-3 py-1 text-xs font-medium rounded-full bg-emerald-950 text-emerald-300 border border-emerald-800/40 hover:bg-emerald-900 transition"
          >
            Force Online
          </button>
          <button
            onClick={() => handleDemoOverride("degraded")}
            className="px-3 py-1 text-xs font-medium rounded-full bg-amber-950 text-amber-300 border border-amber-800/40 hover:bg-amber-900 transition"
          >
            Force Degraded
          </button>
          <button
            onClick={() => handleDemoOverride("offline")}
            className="px-3 py-1 text-xs font-medium rounded-full bg-slate-800 text-slate-300 border border-slate-700/50 hover:bg-slate-700 transition"
          >
            Force Offline
          </button>
          <button
            onClick={() => handleDemoOverride(null)}
            className="px-3 py-1 text-xs font-medium rounded-full bg-slate-900 text-slate-400 border border-slate-800 hover:bg-slate-800 ml-auto transition"
          >
            Reset (Real probe)
          </button>
        </div>

        <TaskInput onSubmit={handleSubmit} onDemoOverride={handleDemoOverride} />
        <TaskQueueView tasks={tasks} />
      </main>
    </div>
  );
}

export default Dashboard;