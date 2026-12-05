import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  try {
    const token = window.localStorage.getItem('voiceguard_access_token');
    if (token) {
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${token}`;
    }
  } catch {
    // Ignore localStorage unavailability in test runners
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const serverError = error.response?.data?.error;
    const normalizedMessage =
      serverError?.message ||
      error.message ||
      'Unable to reach VoiceGuard AI API';

    const normalizedError = new Error(normalizedMessage);
    normalizedError.status = error.response?.status ?? null;
    normalizedError.code = serverError?.code ?? error.code ?? 'NETWORK_ERROR';
    normalizedError.details = serverError?.details ?? null;

    return Promise.reject(normalizedError);
  }
);

export { API_BASE_URL };
export default apiClient;
