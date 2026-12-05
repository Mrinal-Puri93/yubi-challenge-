import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export async function evaluateCallSafety(callId, options = {}) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.SAFETY_EVALUATE}/${callId}`,
    {
      agent_id: options.agentId || null,
      provider: options.provider || null,
      model: options.model || null,
      run_llm: options.runLlm ?? true,
      run_rag: options.runRag ?? true,
    },
    { timeout: 90000 }
  );
  return data;
}

export async function getSafetySummary() {
  const { data } = await apiClient.get(API_ENDPOINTS.SAFETY_SUMMARY);
  return data;
}

export async function listSafetyViolations({
  severity = 'all',
  detectionLayer = 'all',
  findingNature = 'all',
  search = '',
  limit = 10,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (severity && severity !== 'all') params.severity = severity;
  if (detectionLayer && detectionLayer !== 'all') params.detection_layer = detectionLayer;
  if (findingNature && findingNature !== 'all') params.finding_nature = findingNature;
  if (search && search.trim()) params.search = search.trim();

  const { data } = await apiClient.get(API_ENDPOINTS.SAFETY_VIOLATIONS, { params });
  return data;
}

export async function getSafetyViolationDetail(violationId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.SAFETY_VIOLATIONS}/${violationId}`);
  return data;
}
