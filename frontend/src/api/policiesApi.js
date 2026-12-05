import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export const ALLOWED_POLICY_EXTENSIONS = ['.pdf', '.txt'];
export const MAX_POLICY_SIZE_BYTES = 25 * 1024 * 1024; // 25 MB

export function validatePolicyFile(file) {
  if (!file) return 'Please select a PDF or TXT policy document.';
  const name = String(file.name || '').toLowerCase();
  const validExt = ALLOWED_POLICY_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!validExt) {
    return 'Unsupported format. Please upload a .pdf or .txt policy document.';
  }
  if (file.size <= 0) {
    return 'Selected policy file is empty.';
  }
  if (file.size > MAX_POLICY_SIZE_BYTES) {
    return 'Policy file exceeds the 25 MB upload limit.';
  }
  return null;
}

export async function uploadPolicyDocument(
  { file, title, policyKey, category, description },
  onProgress
) {
  const formData = new FormData();
  formData.append('file', file);
  if (title) formData.append('title', title);
  if (policyKey) formData.append('policy_key', policyKey);
  if (category) formData.append('category', category);
  if (description) formData.append('description', description);

  const { data } = await apiClient.post(API_ENDPOINTS.POLICIES_UPLOAD, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
    onUploadProgress: (event) => {
      if (!onProgress || !event.total) return;
      onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
    },
  });
  return data;
}

export async function listPolicyDocuments({
  latestOnly = false,
  category = 'all',
  search = '',
  limit = 20,
  offset = 0,
} = {}) {
  const params = { latest_only: latestOnly, limit, offset };
  if (category && category !== 'all') params.category = category;
  if (search && search.trim()) params.search = search.trim();
  const { data } = await apiClient.get(API_ENDPOINTS.POLICIES, { params });
  return data;
}

export async function getPolicyDetail(policyId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.POLICIES}/${policyId}`);
  return data;
}

export async function reindexPolicyDocument(policyId) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.POLICIES}/${policyId}/reindex`,
    {},
    { timeout: 120000 }
  );
  return data;
}

export async function deletePolicyDocument(policyId) {
  await apiClient.delete(`${API_ENDPOINTS.POLICIES}/${policyId}`);
}

export async function searchPoliciesRag({
  query,
  topK = 5,
  minScore = 0.25,
  latestOnly = true,
  policyId = null,
}) {
  const { data } = await apiClient.post(API_ENDPOINTS.POLICIES_SEARCH, {
    query,
    top_k: Number(topK),
    min_score: Number(minScore),
    latest_only: Boolean(latestOnly),
    policy_id: policyId || null,
    source_context: 'policy_search',
  });
  return data;
}

export async function listPolicyRetrievalHistory({ limit = 15, offset = 0 } = {}) {
  const { data } = await apiClient.get(API_ENDPOINTS.POLICIES_HISTORY, {
    params: { limit, offset },
  });
  return data;
}
