import { API_ENDPOINTS } from '../api/endpoints.js';
import {
  SAFETY_CATEGORY_SCORES,
  SAFETY_EVALUATIONS_DATA,
} from '../data/mockTelemetry.js';
import { resolveTelemetry } from './serviceHelper.js';

export function getSafetyEvaluationsData() {
  return resolveTelemetry(API_ENDPOINTS.SAFETY_EVALUATIONS, {
    categoryScores: SAFETY_CATEGORY_SCORES,
    evaluations: SAFETY_EVALUATIONS_DATA,
  });
}
