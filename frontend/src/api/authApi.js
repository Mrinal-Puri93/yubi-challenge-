import apiClient from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

const TOKEN_STORAGE_KEY = 'voiceguard_access_token';
const USER_STORAGE_KEY = 'voiceguard_auth_user';

export function getStoredToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function getStoredUser() {
  try {
    const raw = window.localStorage.getItem(USER_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setStoredSession(token, user) {
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token || '');
    window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user || null));
  } catch {
    // Ignore storage unavailability in headless test environments
  }
}

export function clearStoredSession() {
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    window.localStorage.removeItem(USER_STORAGE_KEY);
  } catch {
    // Ignore storage unavailability
  }
}

export async function loginUser({ username, password }) {
  const { data } = await apiClient.post(API_ENDPOINTS.AUTH_LOGIN, {
    username,
    password,
  });
  setStoredSession(data.access_token, data.user);
  return data;
}

export async function bootstrapAdmin() {
  const { data } = await apiClient.post(API_ENDPOINTS.AUTH_BOOTSTRAP);
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get(API_ENDPOINTS.AUTH_ME);
  return data;
}

export async function listSecurityAuditLogs({ limit = 25 } = {}) {
  const { data } = await apiClient.get(API_ENDPOINTS.SECURITY_AUDIT_LOGS, {
    params: { limit },
  });
  return data;
}

export async function getSecurityEnvStatus() {
  const { data } = await apiClient.get(API_ENDPOINTS.SECURITY_ENV_STATUS);
  return data;
}

export async function purgeExpiredAudio({ dryRun = true } = {}) {
  const { data } = await apiClient.post(API_ENDPOINTS.SECURITY_RETENTION_PURGE, {
    dry_run: dryRun,
  });
  return data;
}
