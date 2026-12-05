import apiClient from '../api/client.js';
import { USE_LIVE_TELEMETRY } from '../api/endpoints.js';
import { SAMPLE_DATA_TAG } from '../data/mockTelemetry.js';

/**
 * Queries the backend API when live telemetry is enabled; otherwise returns
 * clearly labelled sample preview data without triggering failed Phase 0 requests.
 *
 * @template T
 * @param {string} endpoint
 * @param {T} sampleData
 * @returns {Promise<{ source: 'live-api' | 'sample-preview', label: string, data: T }>}
 */
export async function resolveTelemetry(endpoint, sampleData) {
  if (USE_LIVE_TELEMETRY) {
    const { data } = await apiClient.get(endpoint);
    return {
      source: 'live-api',
      label: 'LIVE TELEMETRY',
      data,
    };
  }

  return {
    source: 'sample-preview',
    label: SAMPLE_DATA_TAG,
    data: sampleData,
  };
}
