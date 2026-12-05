import { API_ENDPOINTS } from '../api/endpoints.js';
import { REPORTS_DATA } from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getReportsData() {
  return resolveTelemetry(API_ENDPOINTS.REPORTS, {
    reports: REPORTS_DATA,
  });
}
