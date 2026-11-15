/**
 * framework/ui/js/app.js
 * =======================
 * Application Root Controller: tab switching, theme toggle, toast notifications,
 * startup interrupted run check, and view lifecycle management.
 */

import { api } from './api.js?v=2.0.3';
import { store } from './store.js?v=2.0.3';
import { i18n } from './i18n.js?v=2.0.3';
import { TargetsView } from './views/targets.js?v=2.0.3';
import { NewRunView } from './views/new_run.js?v=2.0.3';
import { LiveRunView } from './views/live_run.js?v=2.0.3';
import { HistoryView } from './views/history.js?v=2.0.3';
import { SettingsView } from './views/settings.js?v=2.0.4';

class App {
  constructor() {
    this.toastContainer = document.getElementById('toast-container');
    this.themeToggleBtn = document.getElementById('theme-toggle');
    this.themeIcon = document.getElementById('theme-icon');
    this.langToggleBtn = document.getElementById('lang-toggle');
    this.interruptedBanner = document.getElementById('interrupted-banner');
    this.dismissBannerBtn = document.getElementById('dismiss-banner');
    this.store = store;
    this.api = api;
    this.i18n = i18n;

    // Init Theme and Language
    this.initTheme();
    this.initLang();

    // Mount Views
    const targetsContainer = document.getElementById('view-targets');
    const newRunContainer = document.getElementById('view-new-run');
    const liveRunContainer = document.getElementById('view-live-run');
    const historyContainer = document.getElementById('view-history');
    const settingsContainer = document.getElementById('view-settings');

    this.liveRunView = new LiveRunView(liveRunContainer, (msg, type) => this.showToast(msg, type));

    this.targetsView = new TargetsView(targetsContainer, (msg, type) => this.showToast(msg, type));

    this.newRunView = new NewRunView(
      newRunContainer,
      (msg, type) => this.showToast(msg, type),
      (createdRun) => {
        // Jump to live run
        this.switchTab('live-run');
        this.liveRunView.loadRun(createdRun.run_id, false);
      }
    );

    this.historyView = new HistoryView(
      historyContainer,
      (msg, type) => this.showToast(msg, type),
      (run) => {
        // Jump to live run in replay mode
        this.switchTab('live-run');
        this.liveRunView.loadRun(run.run_id, true);
      }
    );

    this.settingsView = new SettingsView(
      settingsContainer,
      (msg, type) => this.showToast(msg, type)
    );

    this.initNavigation();
    this.initKeyboardShortcuts();
    this.checkInterruptedRuns();
  }

  initTheme() {
    const currentTheme = store.state.theme;
    document.documentElement.setAttribute('data-theme', currentTheme);
    this.themeIcon.textContent = currentTheme === 'dark' ? '🌙' : '☀️';

    this.themeToggleBtn.addEventListener('click', () => {
      const nextTheme = store.state.theme === 'dark' ? 'light' : 'dark';
      store.setTheme(nextTheme);
      this.themeIcon.textContent = nextTheme === 'dark' ? '🌙' : '☀️';
    });
  }

  initLang() {
    i18n.apply();
    if (this.langToggleBtn) {
      this.langToggleBtn.addEventListener('click', () => {
        i18n.toggleLang();
        i18n.apply();
        this.refreshCurrentView();
      });
    }
  }

  refreshCurrentView() {
    const currentTab = store.state.currentTab || 'targets';
    if (currentTab === 'targets') this.targetsView.render();
    else if (currentTab === 'new-run') this.newRunView.render();
    else if (currentTab === 'history') this.historyView.loadHistory();
    else if (currentTab === 'settings') {
      this.settingsView.render();
      this.settingsView.loadSettings();
    }
    else if (currentTab === 'live-run' && this.liveRunView.currentRunId) {
      this.liveRunView.loadRun(this.liveRunView.currentRunId, this.liveRunView.isReplay);
    }
    i18n.apply();
  }

  initNavigation() {
    const validTabs = ['targets', 'new-run', 'live-run', 'history', 'settings'];
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach((btn) => {
      btn.addEventListener('click', () => {
        const tab = btn.getAttribute('data-tab');
        this.switchTab(tab);
        try {
          window.location.hash = tab;
        } catch (_) { }
      });
    });
    window.addEventListener('hashchange', () => {
      const h = (window.location.hash || '').replace('#', '');
      if (validTabs.includes(h) && h !== store.state.currentTab) {
        this.switchTab(h);
      }
    });
    const initial = (window.location.hash || '').replace('#', '');
    if (validTabs.includes(initial) && initial !== 'targets') {
      this.switchTab(initial);
    }
  }

  switchTab(tabName) {
    store.setTab(tabName);

    // Update nav buttons
    document.querySelectorAll('.nav-item').forEach((btn) => {
      if (btn.getAttribute('data-tab') === tabName) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    // Update view containers
    const views = {
      targets: document.getElementById('view-targets'),
      'new-run': document.getElementById('view-new-run'),
      'live-run': document.getElementById('view-live-run'),
      history: document.getElementById('view-history'),
      settings: document.getElementById('view-settings'),
    };

    Object.keys(views).forEach((k) => {
      if (k === tabName) {
        views[k].classList.remove('hidden');
        views[k].classList.add('active');
      } else {
        views[k].classList.add('hidden');
        views[k].classList.remove('active');
      }
    });

    // If switching to history, reload runs
    if (tabName === 'history' && this.historyView) {
      this.historyView.loadHistory();
    } else if (tabName === 'settings' && this.settingsView) {
      this.settingsView.loadSettings();
    }
  }

  initKeyboardShortcuts() {
    window.addEventListener('keydown', (e) => {
      // Ctrl+1 through Ctrl+4 for rapid tab switching
      if (e.ctrlKey || e.metaKey) {
        if (e.key === '1') {
          e.preventDefault();
          this.switchTab('targets');
        } else if (e.key === '2') {
          e.preventDefault();
          this.switchTab('new-run');
        } else if (e.key === '3') {
          e.preventDefault();
          this.switchTab('live-run');
        } else if (e.key === '4') {
          e.preventDefault();
          this.switchTab('history');
        } else if (e.key === '5') {
          e.preventDefault();
          this.switchTab('settings');
        }
      }
    });
  }

  async checkInterruptedRuns() {
    try {
      const res = await api.getRuns();
      const runs = Array.isArray(res) ? res : (res.runs || []);
      const interrupted = runs.filter((r) => r.status === 'interrupted');

      if (interrupted.length > 0) {
        const bannerText = document.getElementById('interrupted-banner-text');
        bannerText.textContent = `Notice: ${interrupted.length} run(s) from previous server sessions were safely marked as 'interrupted'.`;
        this.interruptedBanner.classList.remove('hidden');

        this.dismissBannerBtn.addEventListener('click', () => {
          this.interruptedBanner.classList.add('hidden');
        });
      }
    } catch (_) { }
  }

  showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    let icon = 'ℹ️';
    if (type === 'success') icon = '✓';
    if (type === 'error') icon = '✗';
    if (type === 'warning') icon = '⚠️';

    toast.innerHTML = `
      <span class="toast-icon">${icon}</span>
      <span class="toast-message">${document.createTextNode(message).textContent}</span>
    `;

    this.toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.classList.add('toast-fade-out');
      setTimeout(() => {
        if (toast.parentNode) {
          toast.parentNode.removeChild(toast);
        }
      }, 300);
    }, 3500);
  }
}

// Bootstrap on DOM ready
document.addEventListener('DOMContentLoaded', () => {
  window.__app = new App();
});
