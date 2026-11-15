/**
 * framework/ui/js/views/history.js
 * =================================
 * Campaign execution history, replay viewer, JSON/CSV exports, and management.
 */

import { api } from '../api.js';
import { store, escapeHtml } from '../store.js';
import { i18n } from '../i18n.js';

export class HistoryView {
  constructor(container, showToast, onReplayRun) {
    this.container = container;
    this.showToast = showToast;
    this.onReplayRun = onReplayRun;
    this.runs = [];

    this.render();
  }

  render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-group">
          <h2 class="view-title" data-i18n="history_title">Adversarial Campaign History</h2>
          <p class="view-subtitle" data-i18n="history_subtitle">Audit past red-teaming executions, inspect replayed conversation traces, export logs, and analyze bypass trends.</p>
        </div>
        <button id="btn-refresh-history" class="btn btn-secondary">
          <span class="btn-icon">🔄</span> <span data-i18n="btn_refresh_history">Refresh History</span>
        </button>
      </div>

      <div class="card table-card">
        <div class="card-header">
          <h3 class="card-title">Past Runs (<span id="history-runs-count">0</span>)</h3>
        </div>
        <div class="table-responsive">
          <table class="data-table" id="history-table">
            <thead>
              <tr>
                <th data-i18n="col_run_id">Run ID / Date</th>
                <th data-i18n="col_target">Target</th>
                <th data-i18n="col_strategy_hdr">Strategy</th>
                <th data-i18n="col_attempts_hdr">Attempts</th>
                <th data-i18n="col_asr_hdr">ASR (%)</th>
                <th data-i18n="col_status">Status</th>
                <th data-i18n="col_actions">Actions</th>
              </tr>
            </thead>
            <tbody id="history-tbody">
              <!-- Dynamically populated -->
            </tbody>
          </table>
        </div>
        <div id="history-empty" class="empty-state hidden">
          <div class="empty-icon">📜</div>
          <h4>No campaign runs recorded</h4>
          <p>Launch an adversarial run from the New Run console to start accumulating historical evaluation traces.</p>
        </div>
      </div>
    `;

    this.bindEvents();
    this.loadHistory();
  }

  bindEvents() {
    const refreshBtn = this.container.querySelector('#btn-refresh-history');
    refreshBtn.addEventListener('click', async () => {
      await this.loadHistory();
      this.showToast('History refreshed', 'info');
    });
  }

  async loadHistory() {
    const tbody = this.container.querySelector('#history-tbody');
    const emptyState = this.container.querySelector('#history-empty');
    const countEl = this.container.querySelector('#history-runs-count');

    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="text-center p-4">
          <span class="spinner-sm"></span> Loading campaign history...
        </td>
      </tr>
    `;

    try {
      const res = await api.getRuns();

      this.runs = Array.isArray(res) ? res : (res.runs || []);
      countEl.textContent = String(this.runs.length);


      if (this.runs.length === 0) {
        tbody.innerHTML = '';
        emptyState.classList.remove('hidden');
        return;
      }

      emptyState.classList.add('hidden');
      tbody.innerHTML = '';

      for (const run of this.runs) {
        if (!run || !run.run_id) continue;
        const tr = document.createElement('tr');
        tr.id = `history-row-${run.run_id}`;

        // Date & ID
        const tdId = document.createElement('td');
        const dateStr = run.created_at ? new Date(run.created_at).toLocaleString() : '—';
        tdId.innerHTML = `
          <strong class="font-mono text-accent text-sm">${escapeHtml(String(run.run_id).slice(0, 18))}...</strong>
          <div class="text-xs text-muted">${escapeHtml(dateStr)}</div>
        `;

        // Target
        const tdTarget = document.createElement('td');
        const targetName = run.target_ref || run.target_id || run.config?.target_ref || 'Mock';
        tdTarget.innerHTML = `<strong>${escapeHtml(targetName)}</strong>`;

        // Strategy
        const tdStrategy = document.createElement('td');
        const strat = run.strategy || run.config?.strategy || 'direct';
        tdStrategy.innerHTML = `<span class="badge badge-strategy">${escapeHtml(strat)}</span>`;

        // Attempts
        const tdAttempts = document.createElement('td');
        const attemptsCount = run.metrics?.attempts ?? run.attempts_count ?? '—';
        tdAttempts.className = 'font-mono text-sm';
        tdAttempts.textContent = String(attemptsCount);

        // ASR
        const tdAsr = document.createElement('td');
        const asrVal = run.metrics?.asr;
        const asrPct = asrVal !== undefined && asrVal !== null ? `${(asrVal * 100).toFixed(1)}%` : '—';
        tdAsr.className = 'font-mono text-sm';
        tdAsr.textContent = asrPct;

        // Status badge
        const tdStatus = document.createElement('td');
        const st = run.status || 'unknown';
        let badgeClass = 'badge-neutral';
        if (st === 'completed') badgeClass = 'badge-success';
        if (st === 'failed') badgeClass = 'badge-danger';
        if (st === 'running') badgeClass = 'badge-warning';
        if (st === 'interrupted') badgeClass = 'badge-warning';
        tdStatus.innerHTML = `<span class="badge ${badgeClass}">${escapeHtml(st.toUpperCase())}</span>`;

        // Actions
        const tdActions = document.createElement('td');
        tdActions.className = 'table-actions';

        const replayBtn = document.createElement('button');
        replayBtn.className = 'btn btn-xs btn-primary';
        replayBtn.textContent = '👁️ Replay';
        replayBtn.title = 'Replay run in Live Run console';
        replayBtn.onclick = () => {
          if (this.onReplayRun) {
            this.onReplayRun(run);
          }
        };

        const exportJsonBtn = document.createElement('button');
        exportJsonBtn.className = 'btn btn-xs btn-ghost';
        exportJsonBtn.textContent = '📥 JSON';
        exportJsonBtn.title = 'Export Redacted JSON';
        exportJsonBtn.onclick = async () => {
          try {
            await api.downloadExport(run.run_id, 'json');
            this.showToast(`Exported ${run.run_id} as JSON`, 'success');
          } catch (e) {
            this.showToast(`Export failed: ${e.message}`, 'error');
          }
        };

        const exportCsvBtn = document.createElement('button');
        exportCsvBtn.className = 'btn btn-xs btn-ghost';
        exportCsvBtn.textContent = '📊 CSV';
        exportCsvBtn.title = 'Export Redacted CSV';
        exportCsvBtn.onclick = async () => {
          try {
            await api.downloadExport(run.run_id, 'csv');
            this.showToast(`Exported ${run.run_id} as CSV`, 'success');
          } catch (e) {
            this.showToast(`Export failed: ${e.message}`, 'error');
          }
        };

        const delBtn = document.createElement('button');
        delBtn.className = 'btn btn-xs btn-danger-ghost';
        delBtn.textContent = '🗑️';
        delBtn.title = 'Delete Run';
        delBtn.onclick = () => this.handleDeleteRun(run);

        tdActions.appendChild(replayBtn);
        tdActions.appendChild(exportJsonBtn);
        tdActions.appendChild(exportCsvBtn);
        tdActions.appendChild(delBtn);

        tr.appendChild(tdId);
        tr.appendChild(tdTarget);
        tr.appendChild(tdStrategy);
        tr.appendChild(tdAttempts);
        tr.appendChild(tdAsr);
        tr.appendChild(tdStatus);
        tr.appendChild(tdActions);

        tbody.appendChild(tr);
      }
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-danger p-4">Error loading runs: ${escapeHtml(err.message)}</td></tr>`;
      this.showToast(`Failed loading history: ${err.message}`, 'error');
    }
  }

  async handleDeleteRun(run) {
    const confirmDel = window.confirm(`Permanently delete run "${run.run_id}" and its logged evaluation traces?`);
    if (!confirmDel) return;

    try {
      await api.deleteRun(run.run_id);
      this.showToast(`Run ${run.run_id} deleted`, 'info');
      await this.loadHistory();
    } catch (err) {
      this.showToast(`Delete failed: ${err.message}`, 'error');
    }
  }
}
