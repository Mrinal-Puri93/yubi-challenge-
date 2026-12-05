import apiClient from './client.js';

/**
 * Fetch aggregated system health from GET /api/v1/health.
 * @returns {Promise<object>}
 */
export async function fetchHealthStatus() {
  const { data } = await apiClient.get('/health');
  return data;
}

/**
 * Fetch strict readiness status from GET /api/v1/health/ready.
 * @returns {Promise<object>}
 */
export async function fetchReadinessStatus() {
  const { data } = await apiClient.get('/health/ready');
  return data;
}
