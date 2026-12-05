/**
 * Format an ISO timestamp string into a concise local time representation.
 * @param {string | null | undefined} isoString
 * @returns {string}
 */
export function formatTimestamp(isoString) {
  if (!isoString) return 'Not checked yet';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return 'Invalid timestamp';
  return parsed.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

/**
 * Format an ISO timestamp into date + time for tables and audit logs.
 * @param {string | null | undefined} isoString
 * @returns {string}
 */
export function formatDateTime(isoString) {
  if (!isoString) return '--';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return '--';
  return parsed.toLocaleString([], {
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Format millisecond latency values consistently.
 * @param {number | null | undefined} latencyMs
 * @returns {string}
 */
export function formatLatency(latencyMs) {
  if (typeof latencyMs !== 'number' || Number.isNaN(latencyMs)) {
    return '-- ms';
  }
  return `${latencyMs.toFixed(1)} ms`;
}

/**
 * Format large integer counts with locale separators.
 * @param {number | null | undefined} value
 * @returns {string}
 */
export function formatNumber(value) {
  if (typeof value !== 'number' || Number.isNaN(value)) return '--';
  return value.toLocaleString();
}

/**
 * Format percentage values with configurable precision.
 * @param {number | null | undefined} value
 * @param {number} decimals
 * @returns {string}
 */
export function formatPercent(value, decimals = 1) {
  if (typeof value !== 'number' || Number.isNaN(value)) return '--%';
  return `${value.toFixed(decimals)}%`;
}

/**
 * Format call duration in seconds as mm:ss.
 * @param {number | null | undefined} seconds
 * @returns {string}
 */
export function formatDuration(seconds) {
  if (typeof seconds !== 'number' || Number.isNaN(seconds) || seconds < 0) {
    return '0:00';
  }
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

/**
 * Convert an internal service key to a human-friendly display name.
 * @param {string} key
 * @returns {string}
 */
export function formatServiceLabel(key) {
  const labels = {
    postgres: 'PostgreSQL Database',
    redis: 'Redis Cache & Queue',
    qdrant: 'Qdrant Vector Store',
  };
  return labels[key] || key;
}
