import apiClient, { API_BASE_URL } from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export function getMonitoringWebSocketUrl() {
  const wsBase = API_BASE_URL.replace(/^http/i, 'ws');
  let token = '';
  try {
    token = window.localStorage.getItem('voiceguard_access_token') || '';
  } catch {
    token = '';
  }
  const suffix = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${wsBase}${API_ENDPOINTS.MONITORING_WS}${suffix}`;
}

export async function createLiveConversation(payload) {
  const { data } = await apiClient.post(API_ENDPOINTS.MONITORING_CONVERSATIONS, payload);
  return data;
}

export async function listLiveConversations({ status = 'all', limit = 25 } = {}) {
  const params = { limit };
  if (status && status !== 'all') params.status = status;
  const { data } = await apiClient.get(API_ENDPOINTS.MONITORING_CONVERSATIONS, { params });
  return data;
}

export async function getLiveConversationDetail(conversationId) {
  const { data } = await apiClient.get(
    `${API_ENDPOINTS.MONITORING_CONVERSATIONS}/${conversationId}`
  );
  return data;
}

export async function streamLiveMessage(conversationId, payload) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.MONITORING_CONVERSATIONS}/${conversationId}/messages`,
    payload
  );
  return data;
}

export async function endLiveConversation(conversationId) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.MONITORING_CONVERSATIONS}/${conversationId}/end`
  );
  return data;
}

export async function listMonitoringAlerts({
  status = 'all',
  severity = 'all',
  conversationId = null,
  search = '',
  limit = 20,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (status && status !== 'all') params.status = status;
  if (severity && severity !== 'all') params.severity = severity;
  if (conversationId) params.conversation_id = conversationId;
  if (search && search.trim()) params.search = search.trim();

  const { data } = await apiClient.get(API_ENDPOINTS.MONITORING_ALERTS, { params });
  return data;
}

export async function getMonitoringAlertDetail(alertId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.MONITORING_ALERTS}/${alertId}`);
  return data;
}

export async function acknowledgeMonitoringAlert(alertId, payload = {}) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.MONITORING_ALERTS}/${alertId}/acknowledge`,
    payload
  );
  return data;
}

export async function reviewMonitoringAlert(alertId, payload) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.MONITORING_ALERTS}/${alertId}/review`,
    payload
  );
  return data;
}
