const SETTINGS_STORAGE_KEY = 'voiceguard.ui.preferences';

export const DEFAULT_UI_PREFERENCES = {
  latencyAlertThresholdMs: 75,
  criticalRiskScoreThreshold: 80,
  healthPollIntervalSec: 30,
  autoExpandCriticalAlerts: true,
};

export function loadLocalUiPreferences() {
  try {
    const raw = window.localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) return DEFAULT_UI_PREFERENCES;
    return { ...DEFAULT_UI_PREFERENCES, ...JSON.parse(raw) };
  } catch {
    return DEFAULT_UI_PREFERENCES;
  }
}

export function saveLocalUiPreferences(prefs) {
  try {
    window.localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage quota or sandbox restrictions
  }
}
