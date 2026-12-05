import { useCallback, useEffect, useState } from 'react';
import { fetchHealthStatus } from '../api/healthApi.js';

/**
 * Polls the backend health endpoint and exposes refresh controls.
 * @param {number} pollIntervalMs
 */
export function useHealthStatus(pollIntervalMs = 30000) {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastCheckedAt, setLastCheckedAt] = useState(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchHealthStatus();
      setHealth(data);
      setError(null);
      setLastCheckedAt(new Date().toISOString());
    } catch (err) {
      setError(err.message || 'Failed to query backend health endpoint');
      setLastCheckedAt(new Date().toISOString());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    if (!pollIntervalMs) return undefined;

    const timerId = setInterval(refresh, pollIntervalMs);
    return () => clearInterval(timerId);
  }, [pollIntervalMs, refresh]);

  return {
    health,
    loading,
    error,
    lastCheckedAt,
    refresh,
  };
}
