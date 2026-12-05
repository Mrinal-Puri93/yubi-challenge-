import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';
import * as agentsApi from './api/agentsApi.js';
import * as callsApi from './api/callsApi.js';
import * as evaluationApi from './api/evaluationApi.js';
import * as healthApi from './api/healthApi.js';
import * as invariantsApi from './api/invariantsApi.js';
import * as monitoringApi from './api/monitoringApi.js';
import * as policiesApi from './api/policiesApi.js';
import * as safetyApi from './api/safetyApi.js';

describe('VoiceGuard AI Phase 1 Dashboard', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/');
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      status: 'healthy',
      service: 'VoiceGuard AI',
      version: '0.1.0',
      environment: 'development',
      timestamp: '2026-12-04T00:00:00Z',
      services: {
        postgres: { status: 'up', latency_ms: 2.1, message: 'PostgreSQL ok' },
        redis: { status: 'up', latency_ms: 1.0, message: 'Redis ok' },
        qdrant: { status: 'up', latency_ms: 3.4, message: 'Qdrant ok' },
      },
    });
    vi.spyOn(agentsApi, 'listAgents').mockResolvedValue({
      items: [],
      total: 0,
      providers: [
        {
          provider: 'gemini',
          display_name: 'Google Gemini',
          configured: false,
          default_model: 'gemini-2.5-flash',
          models: ['gemini-2.5-flash'],
        },
        {
          provider: 'groq',
          display_name: 'Groq',
          configured: false,
          default_model: 'llama-3.3-70b-versatile',
          models: ['llama-3.3-70b-versatile'],
        },
      ],
    });
    vi.spyOn(agentsApi, 'listAgentTemplates').mockResolvedValue([]);
    vi.spyOn(policiesApi, 'listPolicyDocuments').mockResolvedValue({
      items: [],
      total: 0,
      limit: 6,
      offset: 0,
    });
    vi.spyOn(policiesApi, 'listPolicyRetrievalHistory').mockResolvedValue([]);
    vi.spyOn(callsApi, 'listUploadedCalls').mockResolvedValue({
      items: [],
      total: 0,
      limit: 30,
      offset: 0,
    });
    vi.spyOn(safetyApi, 'getSafetySummary').mockResolvedValue({
      total_evaluations: 0,
      total_violations: 0,
      avg_safety_score: null,
      severity_distribution: { Critical: 0, High: 0, Medium: 0, Low: 0 },
      layer_distribution: { rule_based: 0, llm_evaluation: 0, rag_policy: 0 },
      nature_distribution: { deterministic: 0, probabilistic: 0, rag_evidence: 0 },
      category_distribution: {},
      recent_evaluations: [],
    });
    vi.spyOn(safetyApi, 'listSafetyViolations').mockResolvedValue({
      items: [],
      total: 0,
      limit: 6,
      offset: 0,
    });
    vi.spyOn(invariantsApi, 'listInvariants').mockResolvedValue([]);
    vi.spyOn(invariantsApi, 'listInvariantResults').mockResolvedValue({
      items: [],
      total: 0,
      limit: 6,
      offset: 0,
      status_counts: { PASS: 0, FAIL: 0, UNKNOWN: 0, NOT_APPLICABLE: 0 },
    });
    vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValue({
      dataset_version: 'synthetic-v1.0',
      total_runs: 0,
      total_dataset_samples: 20,
      methodology_disclosure: 'Synthetic benchmark disclosure',
      latest_run: null,
      history: [],
    });
    vi.spyOn(evaluationApi, 'getBenchmarkOverview').mockResolvedValue({
      dataset_version: 'synthetic-v1.0',
      total_dataset_samples: 20,
      dataset_category_counts: {},
      methodology_disclosure: 'Synthetic benchmark disclosure',
      latest_run: null,
      agent_comparison: [],
      category_comparison: [],
      version_comparison: [],
    });
    vi.spyOn(monitoringApi, 'listLiveConversations').mockResolvedValue([]);
    vi.spyOn(monitoringApi, 'listMonitoringAlerts').mockResolvedValue({
      items: [],
      total: 0,
      limit: 6,
      offset: 0,
      status_counts: {},
      severity_counts: {},
    });
  });

  it('renders Overview Dashboard with all 6 KPI cards and sample data disclosure', async () => {
    render(<App />);

    expect(
      screen.getByRole('heading', { name: 'Overview Dashboard' })
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/API healthy/i)).toBeInTheDocument();
    });

    expect(screen.getByText('Total Calls Analyzed')).toBeInTheDocument();
    expect(screen.getByText('Safety Violations')).toBeInTheDocument();
    expect(screen.getByText('Critical Alerts')).toBeInTheDocument();
    expect(screen.getByText('Invariant Pass Rate')).toBeInTheDocument();
    expect(screen.getByText('Avg Evaluation Latency')).toBeInTheDocument();
    expect(screen.getByText('Agent Performance')).toBeInTheDocument();
    expect(screen.getByText(/Preview Mode/i)).toBeInTheDocument();
  });

  it('navigates across all 9 Phase 1 dashboard pages via the sidebar', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/API healthy/i)).toBeInTheDocument();
    });

    const routes = [
      ['Voice Processing', 'Voice Processing & Transcripts'],
      ['Live Call Monitoring', 'Live Call Monitoring'],
      ['Call Analytics', 'Call Analytics'],
      ['Agent Management', 'Agent Management'],
      ['Policy Center', 'Policy Center'],
      ['Safety Evaluation', 'Safety Evaluation'],
      ['Invariant Verification', 'Invariant Verification'],
      ['Benchmarking', 'Evaluation & Benchmarking'],
      ['Reports', 'Reports'],
      ['Settings', 'Settings'],
      ['Overview Dashboard', 'Overview Dashboard'],
    ];

    for (const [linkText, headingText] of routes) {
      const links = screen.getAllByRole('link', { name: linkText });
      fireEvent.click(links[0]);
      await waitFor(() => {
        expect(
          screen.getByRole('heading', { name: headingText })
        ).toBeInTheDocument();
      });
    }
  });

  it('opens Sign In JWT modal from Topbar', async () => {
    render(<App />);
    const signInBtn = screen.getByRole('button', { name: /Sign In/i });
    fireEvent.click(signInBtn);
    expect(screen.getByText(/VoiceGuard AI Sign In/i)).toBeInTheDocument();
  });
});
