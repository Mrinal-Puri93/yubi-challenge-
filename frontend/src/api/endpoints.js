/**
 * Centralized API endpoint definitions.
 * Phase 0 active endpoints: HEALTH, HEALTH_READY.
 * Phase 2+ planned endpoints are prepared here for seamless backend integration.
 */
export const API_ENDPOINTS = {
  HEALTH: '/health',
  HEALTH_READY: '/health/ready',
  CALLS: '/calls',
  CALLS_UPLOAD: '/calls/upload',
  CALLS_TRANSCRIBE: '/calls/transcribe',
  AGENTS: '/agents',
  AGENT_TEMPLATES: '/agents/templates',
  AGENT_SEED_TEMPLATES: '/agents/seed-templates',
  SESSIONS: '/sessions',
  OVERVIEW_METRICS: '/telemetry/overview',
  LIVE_CALLS: '/calls/live',
  CALL_ANALYTICS: '/calls/analytics',
  POLICIES: '/policies',
  POLICIES_UPLOAD: '/policies/upload',
  POLICIES_SEARCH: '/policies/search',
  POLICIES_HISTORY: '/policies/history',
  SAFETY_EVALUATE: '/safety/evaluate',
  SAFETY_VIOLATIONS: '/safety/violations',
  SAFETY_SUMMARY: '/safety/summary',
  SAFETY_EVALUATIONS: '/safety/evaluations',
  INVARIANTS: '/invariants',
  INVARIANTS_SEED: '/invariants/seed-defaults',
  INVARIANTS_VERIFY: '/invariants/verify',
  INVARIANTS_RESULTS: '/invariants/results',
  EVALUATION_RUNS: '/evaluation/runs',
  EVALUATION_METRICS: '/evaluation/metrics',
  EVALUATION_BENCHMARK: '/evaluation/benchmark',
  MONITORING_CONVERSATIONS: '/monitoring/conversations',
  MONITORING_ALERTS: '/monitoring/alerts',
  MONITORING_WS: '/monitoring/ws',
  PERFORMANCE_METRICS: '/performance/metrics',
  AUTH_BOOTSTRAP: '/auth/bootstrap',
  AUTH_LOGIN: '/auth/login',
  AUTH_ME: '/auth/me',
  AUTH_USERS: '/auth/users',
  SECURITY_AUDIT_LOGS: '/security/audit-logs',
  SECURITY_ENV_STATUS: '/security/env-status',
  SECURITY_RETENTION_PURGE: '/security/retention/purge',
  REPORTS: '/reports',
  SETTINGS: '/settings',
};

export const USE_LIVE_TELEMETRY =
  import.meta.env.VITE_ENABLE_LIVE_TELEMETRY === 'true';
