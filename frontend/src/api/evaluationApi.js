import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export async function createEvaluationRun(payload = {}) {
  const { data } = await apiClient.post(API_ENDPOINTS.EVALUATION_RUNS, payload, {
    timeout: 120000,
  });
  return data;
}

export async function listEvaluationRuns({ limit = 20, offset = 0 } = {}) {
  const { data } = await apiClient.get(API_ENDPOINTS.EVALUATION_RUNS, {
    params: { limit, offset },
  });
  return data;
}

export async function getEvaluationRunDetail(runId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.EVALUATION_RUNS}/${runId}`);
  return data;
}

export async function getEvaluationMetrics() {
  const { data } = await apiClient.get(API_ENDPOINTS.EVALUATION_METRICS);
  return data;
}

export async function getBenchmarkOverview() {
  const { data } = await apiClient.get(API_ENDPOINTS.EVALUATION_BENCHMARK);
  return data;
}
