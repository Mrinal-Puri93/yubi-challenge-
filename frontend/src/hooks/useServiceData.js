import { useCallback, useEffect, useState } from 'react';

/**
 * Loads asynchronous data from a domain service with standardized state management.
 * @template T
 * @param {() => Promise<{ source: string, label: string, data: T }>} fetcher
 */
export function useServiceData(fetcher) {
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetcher();
      setPayload(result);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to load telemetry');
    } finally {
      setLoading(false);
    }
  }, [fetcher]);

  useEffect(() => {
    reload();
  }, [reload]);

  return {
    data: payload?.data ?? null,
    source: payload?.source ?? 'sample-preview',
    sourceLabel: payload?.label ?? 'SAMPLE PREVIEW DATA',
    loading,
    error,
    reload,
  };
}
