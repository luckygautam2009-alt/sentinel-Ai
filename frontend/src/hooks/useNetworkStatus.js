import { useEffect, useState } from "react";
import { getStatus } from "../api/client";

/**
 * Polls GET /status every 2 seconds and exposes the latest value.
 * Any component that calls useNetworkStatus() automatically re-renders
 * whenever new status data arrives.
 */
export function useNetworkStatus() {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let isMounted = true; // guards against updating state after unmount

    async function poll() {
      try {
        const data = await getStatus();
        if (isMounted) {
          setStatus(data);
          setError(null);
        }
      } catch (err) {
        if (isMounted) {
          setError(err.message);
        }
      }
    }

    poll(); // fetch immediately on mount, don't wait 2s for the first one
    const intervalId = setInterval(poll, 2000);

    // Cleanup: stop polling when the component unmounts
    return () => {
      isMounted = false;
      clearInterval(intervalId);
    };
  }, []);

  return { status, error };
}