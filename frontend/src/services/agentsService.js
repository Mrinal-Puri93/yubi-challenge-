import { API_ENDPOINTS } from '../api/endpoints.js';
import { AGENTS_DATA } from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getAgentsData() {
  return resolveTelemetry(API_ENDPOINTS.AGENTS, {
    agents: AGENTS_DATA,
  });
}
