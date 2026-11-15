/**
 * framework/ui/js/views/settings.js
 * =================================
 * Settings view: Configure Attack Generator URL and API Key.
 * Securely persists to server-side storage without exposing raw secrets to the browser.
 */

import { api } from '../api.js';
import { escapeHtml } from '../store.js';
import { i18n } from '../i18n.js';

export class SettingsView {
  constructor(container, showToast) {
    this.container = container;
    this.showToast = showToast;
    this.currentSettings = null;
    this.render();
    this.loadSettings();
  }

  render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-group">
          <h2 class="view-title" data-i18n="settings_title">Attack Generator Configuration</h2>
          <p class="view-subtitle" data-i18n="settings_subtitle">Configure the adversarial attack generator endpoint and authorization key. Stored securely on the server.</p>
        </div>
      </div>

      <div class="settings-grid">
        <!-- Configuration Form Card -->
        <div class="card settings-card">
          <div class="card-header">
            <h3 class="card-title">
              <span class="card-icon">⚡</span>
              <span data-i18n="settings_title">Attack Generator Configuration</span>
            </h3>
            <span class="badge badge-info" id="settings-source-badge">Checking...</span>
          </div>
          <div class="card-body">
            <form id="generator-settings-form" class="form-grid">
              <div class="form-group">
                <label for="setting-generator-url">
                  <span data-i18n="lbl_generator_url">Generator API URL (Endpoint)</span> *
                </label>
                <input
                  type="text"
                  id="setting-generator-url"
                  class="input-text"
                  placeholder="https://your-tunnel.trycloudflare.com"
                  data-i18n-placeholder="generator_url_placeholder"
                  required
                />
                <span class="form-help" data-i18n="generator_url_desc">
                  Tunnel URL (Cloudflare/Colab) or local URL running the generator server (e.g. https://xxx.trycloudflare.com).
                </span>
              </div>

              <div class="form-group">
                <label for="setting-generator-key">
                  <span data-i18n="lbl_generator_key">Generator API Key (Bearer Token)</span>
                </label>
                <div class="input-password-wrapper">
                  <input
                    type="password"
                    id="setting-generator-key"
                    class="input-text"
                    placeholder="Enter new API key (leave blank to keep existing key)"
                    data-i18n-placeholder="generator_key_placeholder"
                    autocomplete="new-password"
                  />
                  <button type="button" id="btn-toggle-key-visibility" class="btn btn-sm btn-ghost" title="Toggle visibility">👁️</button>
                </div>
                <span class="form-help" data-i18n="generator_key_desc">
                  Authorization key required by the generator server. Encrypted and never exposed in client code.
                </span>
              </div>

              <div class="form-actions settings-actions">
                <button type="submit" id="btn-save-generator-settings" class="btn btn-primary">
                  <span class="btn-icon">💾</span>
                  <span data-i18n="btn_save_settings">Save Settings</span>
                </button>
                <button type="button" id="btn-test-generator-conn" class="btn btn-secondary">
                  <span class="btn-icon">🔌</span>
                  <span data-i18n="btn_test_generator">Test Connection</span>
                </button>
              </div>
            </form>

            <div id="settings-test-result" class="alert-box hidden mt-4"></div>
          </div>
        </div>

        <!-- Status & Architecture Card -->
        <div class="card status-card">
          <div class="card-header">
            <h3 class="card-title">
              <span class="card-icon">🛡️</span>
              <span data-i18n="generator_status_heading">Current Generator Status</span>
            </h3>
          </div>
          <div class="card-body">
            <div class="status-list">
              <div class="status-item">
                <span class="status-label" data-i18n="lbl_active_source">Active Source</span>
                <span class="status-val font-mono" id="status-val-source">--</span>
              </div>
              <div class="status-item">
                <span class="status-label" data-i18n="lbl_active_url">Active Endpoint</span>
                <span class="status-val font-mono text-truncate" id="status-val-url">--</span>
              </div>
              <div class="status-item">
                <span class="status-label" data-i18n="lbl_active_key">API Key Status</span>
                <span class="status-val" id="status-val-key">--</span>
              </div>
            </div>

            <div class="info-callout mt-4">
              <div class="callout-icon">🔒</div>
              <div class="callout-content">
                <strong>Zero Secret Leakage Guarantee:</strong>
                Credentials submitted here are encrypted server-side with machine-local Fernet keys. The raw key is never embedded in client bundles or transmitted to web browsers.
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    const form = this.container.querySelector('#generator-settings-form');
    if (form) {
      form.addEventListener('submit', (e) => this.handleSave(e));
    }

    const testBtn = this.container.querySelector('#btn-test-generator-conn');
    if (testBtn) {
      testBtn.addEventListener('click', () => this.handleTest());
    }

    const toggleVisBtn = this.container.querySelector('#btn-toggle-key-visibility');
    const keyInput = this.container.querySelector('#setting-generator-key');
    if (toggleVisBtn && keyInput) {
      toggleVisBtn.addEventListener('click', () => {
        const isPassword = keyInput.type === 'password';
        keyInput.type = isPassword ? 'text' : 'password';
        toggleVisBtn.textContent = isPassword ? '🙈' : '👁️';
      });
    }
  }

  async loadSettings() {
    try {
      const data = await api.getGeneratorSettings();
      this.currentSettings = data;
      this.updateUI(data);
    } catch (err) {
      console.warn('[SettingsView] Failed to load generator settings:', err);
    }
  }

  updateUI(data) {
    const urlInput = this.container.querySelector('#setting-generator-url');
    const sourceBadge = this.container.querySelector('#settings-source-badge');
    const valSource = this.container.querySelector('#status-val-source');
    const valUrl = this.container.querySelector('#status-val-url');
    const valKey = this.container.querySelector('#status-val-key');

    if (urlInput && data.url) {
      urlInput.value = data.url;
    }

    // Source labels
    let sourceLabel = i18n.t('source_none', 'Not Configured');
    let badgeClass = 'badge-secondary';

    if (data.source === 'server_settings') {
      sourceLabel = i18n.t('source_server', 'Server Storage (Encrypted)');
      badgeClass = 'badge-success';
    } else if (data.source === 'env') {
      sourceLabel = i18n.t('source_env', '.env File Fallback');
      badgeClass = 'badge-warning';
    } else if (data.source === 'hybrid') {
      sourceLabel = i18n.t('source_hybrid', 'Mixed (Server + .env)');
      badgeClass = 'badge-info';
    }

    if (sourceBadge) {
      sourceBadge.textContent = sourceLabel;
      sourceBadge.className = `badge ${badgeClass}`;
    }

    if (valSource) valSource.textContent = sourceLabel;
    if (valUrl) valUrl.textContent = data.url || '(none)';

    if (valKey) {
      if (data.has_key) {
        valKey.innerHTML = `<span class="text-success">● ${i18n.t('key_status_set', 'Configured')}</span> ${data.key_masked ? `(${escapeHtml(data.key_masked)})` : ''}`;
      } else {
        valKey.innerHTML = `<span class="text-danger">○ ${i18n.t('key_status_none', 'Not Set')}</span>`;
      }
    }
  }

  async handleSave(e) {
    e.preventDefault();
    const urlInput = this.container.querySelector('#setting-generator-url');
    const keyInput = this.container.querySelector('#setting-generator-key');
    const saveBtn = this.container.querySelector('#btn-save-generator-settings');

    const url = urlInput ? urlInput.value.trim() : '';
    const apiKey = keyInput ? keyInput.value.trim() : '';

    if (!url) {
      this.showToast('Please enter a valid Generator URL', 'error');
      return;
    }

    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.innerHTML = 'Saving...';
    }

    try {
      const res = await api.saveGeneratorSettings({ url, api_key: apiKey });
      this.showToast(i18n.t('settings_saved_success', 'Generator settings saved successfully on server.'), 'success');

      // Clear the password input for security, but update UI
      if (keyInput) keyInput.value = '';
      this.loadSettings();

      const resultBox = this.container.querySelector('#settings-test-result');
      if (resultBox) {
        resultBox.className = 'alert-box alert-success mt-4';
        resultBox.textContent = `Saved: Active URL is ${res.url}. Key is securely encrypted.`;
        resultBox.classList.remove('hidden');
      }
    } catch (err) {
      this.showToast(i18n.t('settings_save_error', 'Failed to save generator settings: ') + err.message, 'error');
    } finally {
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.innerHTML = `<span class="btn-icon">💾</span> <span data-i18n="btn_save_settings">${i18n.t('btn_save_settings', 'Save Settings')}</span>`;
      }
    }
  }

  async handleTest() {
    const testBtn = this.container.querySelector('#btn-test-generator-conn');
    const resultBox = this.container.querySelector('#settings-test-result');

    if (testBtn) {
      testBtn.disabled = true;
      testBtn.innerHTML = 'Testing...';
    }

    if (resultBox) {
      resultBox.className = 'alert-box alert-info mt-4';
      resultBox.textContent = 'Pinging generator health endpoint...';
      resultBox.classList.remove('hidden');
    }

    try {
      const res = await api.testGeneratorConnection();
      if (res.status === 'healthy') {
        resultBox.className = 'alert-box alert-success mt-4';
        resultBox.textContent = `✔ ${res.message || 'Connected to generator'}`;
        this.showToast(res.message || 'Connected to generator successfully!', 'success');
      } else {
        resultBox.className = 'alert-box alert-warning mt-4';
        resultBox.textContent = `⚠️ ${res.message || 'Generator returned an error'}`;
        this.showToast(res.message, 'warning');
      }
    } catch (err) {
      if (resultBox) {
        resultBox.className = 'alert-box alert-danger mt-4';
        resultBox.textContent = `❌ ${err.message}`;
      }
      this.showToast(err.message, 'error');
    } finally {
      if (testBtn) {
        testBtn.disabled = false;
        testBtn.innerHTML = `<span class="btn-icon">🔌</span> <span data-i18n="btn_test_generator">${i18n.t('btn_test_generator', 'Test Connection')}</span>`;
      }
    }
  }
}

