import { useEffect, useState, useRef } from "react";
import { getStatus } from "../api/client";

/**
 * Polls GET /status every 2 seconds and listens to system online/offline events.
 * Immediately updates status when browser network adapter status changes.
 */
export function useNetworkStatus() {
  const [status, setStatus] = useState(() => {
    if (typeof window !== "undefined" && !navigator.onLine) {
      return { connection_state: "offline", latency_ms: 0, queue_depth: 0 };
    }
    return null;
  });
  const [error, setError] = useState(null);
  const prevStatusRef = useRef(status);

  useEffect(() => {
    let isMounted = true;

    function updateStatusIfChanged(newStatus) {
      const prev = prevStatusRef.current;
      if (
        !prev ||
        prev.connection_state !== newStatus.connection_state ||
        Math.abs(prev.latency_ms - newStatus.latency_ms) > 100 ||
        prev.queue_depth !== newStatus.queue_depth
      ) {
        prevStatusRef.current = newStatus;
        setStatus(newStatus);
      }
    }

    async function poll() {
      // If browser adapter is offline, force immediate offline status
      if (!navigator.onLine) {
        updateStatusIfChanged({
          connection_state: "offline",
          latency_ms: 0,
          queue_depth: prevStatusRef.current?.queue_depth ?? 0,
        });
        return;
      }

      try {
        const data = await getStatus();
        if (isMounted) {
          updateStatusIfChanged(data);
          setError(null);
        }
      } catch (err) {
        if (isMounted) {
          setError(err.message);
        }
      }
    }

    poll();
    const intervalId = setInterval(poll, 2000);

    const handleOffline = () => {
      if (isMounted) {
        updateStatusIfChanged({
          connection_state: "offline",
          latency_ms: 0,
          queue_depth: prevStatusRef.current?.queue_depth ?? 0,
        });
      }
    };

    const handleOnline = () => {
      if (isMounted) {
        poll();
      }
    };

    window.addEventListener("offline", handleOffline);
    window.addEventListener("online", handleOnline);

    return () => {
      isMounted = false;
      clearInterval(intervalId);
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
    };
  }, []);

  return { status, error };
}