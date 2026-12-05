import { API_ENDPOINTS } from '../api/endpoints.js';
import { POLICIES_DATA } from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getPoliciesData() {
  return resolveTelemetry(API_ENDPOINTS.POLICIES, {
    policies: POLICIES_DATA,
  });
}
