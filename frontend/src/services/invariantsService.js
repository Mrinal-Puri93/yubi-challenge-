import { API_ENDPOINTS } from '../api/endpoints.js';
import {
  INVARIANTS_DATA,
  INVARIANT_TREND_SERIES,
} from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getInvariantsData() {
  return resolveTelemetry(API_ENDPOINTS.INVARIANTS, {
    invariants: INVARIANTS_DATA,
    trendSeries: INVARIANT_TREND_SERIES,
  });
}
