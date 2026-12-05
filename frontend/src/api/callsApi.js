import apiClient, { API_BASE_URL } from './client.js';
import { API_ENDPOINTS } from './endpoints.js';

export const ALLOWED_AUDIO_EXTENSIONS = ['.wav', '.mp3', '.m4a'];
export const MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024; // 50 MB

/**
 * Validate audio file extension and size client-side prior to upload.
 * @param {File} file
 * @returns {string | null} Error message or null when valid
 */
export function validateAudioFile(file) {
  if (!file) return 'Please select an audio file.';

  const name = String(file.name || '').toLowerCase();
  const hasAllowedExt = ALLOWED_AUDIO_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasAllowedExt) {
    return 'Unsupported file type. Please upload a .wav, .mp3, or .m4a audio file.';
  }

  if (file.size <= 0) {
    return 'The selected audio file is empty.';
  }

  if (file.size > MAX_AUDIO_SIZE_BYTES) {
    return 'Audio file exceeds the 50 MB upload limit.';
  }

  return null;
}

/**
 * Upload an audio file via POST /api/v1/calls/upload with progress reporting.
 */
export async function uploadCallAudio(
  { file, title, agentName, language, autoTranscribe = false },
  onProgress
) {
  const formData = new FormData();
  formData.append('file', file);
  if (title) formData.append('title', title);
  if (agentName) formData.append('agent_name', agentName);
  if (language) formData.append('language', language);
  formData.append('auto_transcribe', String(Boolean(autoTranscribe)));

  const { data } = await apiClient.post(API_ENDPOINTS.CALLS_UPLOAD, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
    onUploadProgress: (event) => {
      if (!onProgress || !event.total) return;
      const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
      onProgress(pct, event.loaded, event.total);
    },
  });

  return data;
}

/**
 * Trigger Faster-Whisper transcription via POST /api/v1/calls/transcribe.
 */
export async function transcribeCallAudio({
  callId,
  language,
  modelSize,
  background = true,
}) {
  const { data } = await apiClient.post(
    API_ENDPOINTS.CALLS_TRANSCRIBE,
    {
      call_id: callId,
      language: language || null,
      model_size: modelSize || null,
      background,
    },
    { timeout: background ? 15000 : 180000 }
  );
  return data;
}

/**
 * Submit a manual transcript via POST /api/v1/calls/transcribe.
 */
export async function submitManualTranscript({
  callId,
  title,
  agentName,
  language,
  manualText,
}) {
  const { data } = await apiClient.post(API_ENDPOINTS.CALLS_TRANSCRIBE, {
    call_id: callId || null,
    title: title || null,
    agent_name: agentName || null,
    language: language || null,
    manual_text: manualText,
  });
  return data;
}

/**
 * Fetch uploaded calls & manual transcripts from GET /api/v1/calls.
 */
export async function listUploadedCalls({
  status = 'all',
  search = '',
  limit = 20,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (status && status !== 'all') params.status = status;
  if (search && search.trim()) params.search = search.trim();

  const { data } = await apiClient.get(API_ENDPOINTS.CALLS, { params });
  return data;
}

/**
 * Fetch call details via GET /api/v1/calls/{call_id}.
 */
export async function getUploadedCallDetail(callId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.CALLS}/${callId}`);
  return data;
}

/**
 * Fetch call transcript via GET /api/v1/calls/{call_id}/transcript.
 */
export async function getUploadedCallTranscript(callId) {
  const { data } = await apiClient.get(`${API_ENDPOINTS.CALLS}/${callId}/transcript`);
  return data;
}

/**
 * Build direct streaming audio URL for <audio> playback.
 */
export function getCallAudioUrl(callId) {
  return `${API_BASE_URL}${API_ENDPOINTS.CALLS}/${callId}/audio`;
}
