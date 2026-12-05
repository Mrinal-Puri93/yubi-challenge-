import { API_ENDPOINTS } from '../api/endpoints.js';
import {
  AGENTS_DATA,
  CALL_TREND_SERIES,
  HISTORICAL_CALLS_DATA,
  OVERVIEW_KPIS,
  VIOLATION_CATEGORIES,
} from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getOverviewDashboardData() {
  return resolveTelemetry(API_ENDPOINTS.OVERVIEW_METRICS, {
    kpis: OVERVIEW_KPIS,
    trends: CALL_TREND_SERIES,
    violationCategories: VIOLATION_CATEGORIES,
    agents: AGENTS_DATA,
    recentFlaggedCalls: HISTORICAL_CALLS_DATA.filter((c) => c.severity !== 'low'),
  });
}
