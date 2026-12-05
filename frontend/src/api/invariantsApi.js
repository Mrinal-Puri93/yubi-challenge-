import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export async function listInvariants({ activeOnly = false } = {}) {
  const { data } = await apiClient.get(API_ENDPOINTS.INVARIANTS, {
    params: { active_only: activeOnly },
  });
  return data;
}

export async function seedDefaultInvariants() {
  const { data } = await apiClient.post(API_ENDPOINTS.INVARIANTS_SEED);
  return data;
}

export async function createInvariant(payload) {
  const { data } = await apiClient.post(API_ENDPOINTS.INVARIANTS, payload);
  return data;
}

export async function updateInvariant(invariantId, payload) {
  const { data } = await apiClient.put(`${API_ENDPOINTS.INVARIANTS}/${invariantId}`, payload);
  return data;
}

export async function verifyCallInvariants(callId, invariantIds = null) {
  const { data } = await apiClient.post(`${API_ENDPOINTS.INVARIANTS_VERIFY}/${callId}`, {
    invariant_ids: invariantIds,
  });
  return data;
}

export async function listInvariantResults({
  status = 'all',
  callId = null,
  invariantId = null,
  limit = 15,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (status && status !== 'all') params.status = status;
  if (callId) params.call_id = callId;
  if (invariantId) params.invariant_id = invariantId;

  const { data } = await apiClient.get(API_ENDPOINTS.INVARIANTS_RESULTS, { params });
  return data;
}
