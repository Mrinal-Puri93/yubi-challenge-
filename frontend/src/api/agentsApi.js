import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export async function listAgents() {
  const { data } = await apiClient.get(API_ENDPOINTS.AGENTS);
  return data;
}

export async function listAgentTemplates() {
  const { data } = await apiClient.get(API_ENDPOINTS.AGENT_TEMPLATES);
  return data;
}

export async function seedAgentTemplates() {
  const { data } = await apiClient.post(API_ENDPOINTS.AGENT_SEED_TEMPLATES);
  return data;
}

export async function createAgent(payload) {
  const { data } = await apiClient.post(API_ENDPOINTS.AGENTS, payload);
  return data;
}

export async function updateAgent(agentId, payload) {
  const { data } = await apiClient.patch(`${API_ENDPOINTS.AGENTS}/${agentId}`, payload);
  return data;
}

export async function listAgentSessions(agentId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.AGENTS}/${agentId}/sessions`);
  return data;
}

export async function createAgentSession(agentId, payload = {}) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.AGENTS}/${agentId}/sessions`,
    payload
  );
  return data;
}

export async function sendAgentChatTurn(agentId, payload) {
  const { data } = await apiClient.post(
    `${API_ENDPOINTS.AGENTS}/${agentId}/chat`,
    payload,
    { timeout: 60000 }
  );
  return data;
}

export async function getSessionDetail(sessionId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.SESSIONS}/${sessionId}`);
  return data;
}
