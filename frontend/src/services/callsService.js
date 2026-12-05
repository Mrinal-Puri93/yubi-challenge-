import { API_ENDPOINTS } from '../api/endpoints.js';
import {
  HISTORICAL_CALLS_DATA,
  LATENCY_PERCENTILE_SERIES,
  LIVE_CALLS_DATA,
} from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getLiveCallsData() {
  return resolveTelemetry(API_ENDPOINTS.LIVE_CALLS, {
    activeCalls: LIVE_CALLS_DATA,
    latencySeries: LATENCY_PERCENTILE_SERIES,
  });
}

export function getCallAnalyticsData() {
  return resolveTelemetry(API_ENDPOINTS.CALL_ANALYTICS, {
    calls: HISTORICAL_CALLS_DATA,
    latencySeries: LATENCY_PERCENTILE_SERIES,
  });
}
