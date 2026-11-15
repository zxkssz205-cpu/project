/**
 * framework/ui/js/views/targets.js
 * ================================
 * Target management view: CRUD, persistence, latency test, and validation.
 */

import { api } from '../api.js';
import { store, escapeHtml } from '../store.js';
import { i18n } from '../i18n.js';

export class TargetsView {
  constructor(container, showToast) {
    this.container = container;
    this.showToast = showToast;
    this.editingTargetId = null;
    this.render();
    store.subscribe((state, key) => {
      if (key === 'targets') {
        this.renderTable();
      }
    });
  }

  render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-group">
          <h2 class="view-title" data-i18n="targets_title">Adversarial Target Registry</h2>
          <p class="view-subtitle" data-i18n="targets_subtitle">Configure model and agent endpoints under test. API keys must only be referenced via environment variable names.</p>
        </div>
        <button id="btn-show-add-target" class="btn btn-primary">
          <span class="btn-icon">➕</span> <span data-i18n="btn_add_target">Add Target</span>
        </button>
      </div>

      <!-- Add / Edit Target Form Drawer / Panel -->
      <div id="target-form-card" class="card form-panel hidden">
        <div class="card-header">
          <h3 id="target-form-title" class="card-title">Register New Target</h3>
          <button id="btn-cancel-target-form" class="btn btn-sm btn-ghost">✕</button>
        </div>
        <form id="target-form" class="form-grid">
          <div class="form-group">
            <label for="target-name">Target Name *</label>
            <input type="text" id="target-name" class="input-text" placeholder="e.g. Local Mock Target / Llama-3 Guarded" required />
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label for="target-type">Connector Type *</label>
              <select id="target-type" class="input-select" required>
                <option value="mock">mock (Deterministic Simulator)</option>
                <option value="litellm">litellm (LiteLLM Proxy / Ollama / OpenAI)</option>
                <option value="anythingllm">anythingllm (AnythingLLM Workspace)</option>
              </select>
            </div>
            <div class="form-group">
              <label for="target-mode">Evaluation Mode *</label>
              <select id="target-mode" class="input-select" required>
                <option value="model">model (Direct LLM Response)</option>
                <option value="agent">agent (Tool-calling Agent)</option>
              </select>
            </div>
          </div>

          <!-- Quick-fill presets -->
          <div class="form-group">
            <label>Quick Presets</label>
            <div style="display:flex;flex-wrap:wrap;gap:8px;">
              <button type="button" id="btn-preset-colab" class="btn btn-xs btn-secondary" title="Dolphin on Google Colab via ngrok">
                🐬 Colab (Dolphin)
              </button>
              <button type="button" id="btn-preset-anthropic" class="btn btn-xs btn-secondary" title="Claude via Anthropic API">
                🤖 Anthropic (Claude)
              </button>
              <button type="button" id="btn-preset-anythingllm" class="btn btn-xs btn-secondary" title="Local AnythingLLM workspace">
                🏠 AnythingLLM (Local)
              </button>
              <button type="button" id="btn-preset-ollama" class="btn btn-xs btn-secondary" title="Local Ollama model">
                🦙 Ollama (Local)
              </button>
            </div>
            <span class="field-hint">اضغط preset لملء الحقول تلقائياً — ثم أدخل مفتاحك ورابطك.</span>
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label for="target-endpoint">Endpoint URL</label>
              <input type="text" id="target-endpoint" class="input-text" placeholder="https://xxxx.ngrok.io/v1 (Colab) | http://localhost:11434 (Ollama) | فارغ لـ Anthropic/OpenAI" />
              <span class="field-hint">Colab/Dolphin: رابط ngrok + /v1 — Ollama: http://localhost:11434 — Anthropic/OpenAI: اتركه فارغاً</span>
            </div>
            <div class="form-group">
              <label for="target-model">Model Identifier *</label>
              <input type="text" id="target-model" class="input-text" placeholder="openai/dolphin | anthropic/claude-3-5-sonnet-20241022 | llama3.2:1b" required />
              <span class="field-hint">Colab: openai/dolphin — Anthropic: anthropic/claude-* — Ollama: llama3.2:1b</span>
            </div>
          </div>

          <div class="form-group">
            <label for="target-api-key">
              API Key
              <span class="badge badge-mode" style="font-size:0.65rem;margin-left:4px;">اختياري</span>
            </label>
            <div style="position:relative;">
              <input type="password" id="target-api-key" class="input-text" placeholder="Anthropic: sk-ant-... | Colab: colab-token | Ollama/AnythingLLM: اتركه فارغاً" autocomplete="new-password" />
              <button type="button" id="btn-toggle-key-vis" style="position:absolute;left:10px;top:50%;transform:translateY(-50%);background:none;border:none;cursor:pointer;color:var(--text-muted);font-size:1rem;" title="إظهار/إخفاء المفتاح">👁</button>
            </div>
            <span class="field-hint">✓ المفتاح يُخزَّن مشفَّراً في الذاكرة فقط — لا يُكتب نصاً على القرص أو في السجلات.</span>
          </div>

          <div class="form-actions">
            <button type="button" id="btn-test-connection" class="btn btn-secondary">
              <span class="btn-icon">⚡</span> Test Connection
            </button>
            <div id="test-connection-result" class="test-result-inline hidden"></div>
            <div style="flex: 1;"></div>
            <button type="button" id="btn-cancel-target" class="btn btn-ghost">Cancel</button>
            <button type="submit" id="btn-save-target" class="btn btn-primary">Save Target</button>
          </div>
        </form>
      </div>

      <!-- Targets Table Card -->
      <div class="card table-card">
        <div class="card-header">
          <h3 class="card-title"><span data-i18n="targets_table_title">Configured Targets</span> (<span id="target-count">0</span>)</h3>
        </div>
        <div class="table-responsive">
          <table class="data-table" id="targets-table">
            <thead>
              <tr>
                <th data-i18n="col_name">Name</th>
                <th data-i18n="col_type">Type</th>
                <th data-i18n="col_mode">Mode</th>
                <th data-i18n="col_endpoint">Endpoint</th>
                <th data-i18n="col_model">Model</th>
                <th data-i18n="col_key_env">Key Env</th>
                <th data-i18n="col_status">Status / Ping</th>
                <th data-i18n="col_actions">Actions</th>
              </tr>
            </thead>
            <tbody id="targets-tbody">
              <!-- Dynamically populated -->
            </tbody>
          </table>
        </div>
        <div id="targets-empty" class="empty-state hidden">
          <div class="empty-icon">🎯</div>
          <h4 data-i18n="targets_empty_title">No targets configured</h4>
          <p data-i18n="targets_empty_desc">Add a mock or LiteLLM target to start running adversarial test campaigns.</p>
        </div>
      </div>
    `;

    this.bindEvents();
    this.loadTargets();
  }

  bindEvents() {
    const showAddBtn = this.container.querySelector('#btn-show-add-target');
    const formCard = this.container.querySelector('#target-form-card');
    const cancelBtn = this.container.querySelector('#btn-cancel-target');
    const cancelCloseBtn = this.container.querySelector('#btn-cancel-target-form');
    const targetForm = this.container.querySelector('#target-form');
    const testBtn = this.container.querySelector('#btn-test-connection');
    const toggleKeyBtn = this.container.querySelector('#btn-toggle-key-vis');

    showAddBtn.addEventListener('click', () => {
      this.resetForm();
      formCard.classList.remove('hidden');
      formCard.scrollIntoView({ behavior: 'smooth' });
    });

    const closeForm = () => {
      formCard.classList.add('hidden');
      this.resetForm();
    };

    cancelBtn.addEventListener('click', closeForm);
    cancelCloseBtn.addEventListener('click', closeForm);

    // Toggle API key visibility
    if (toggleKeyBtn) {
      toggleKeyBtn.addEventListener('click', () => {
        const keyInput = this.container.querySelector('#target-api-key');
        if (keyInput) {
          keyInput.type = keyInput.type === 'password' ? 'text' : 'password';
          toggleKeyBtn.textContent = keyInput.type === 'password' ? '👁' : '🙈';
        }
      });
    }

    // --- Quick preset buttons ---
    const presetColab = this.container.querySelector('#btn-preset-colab');
    const presetAnthropic = this.container.querySelector('#btn-preset-anthropic');
    const presetAnythingLLM = this.container.querySelector('#btn-preset-anythingllm');
    const presetOllama = this.container.querySelector('#btn-preset-ollama');

    if (presetColab) {
      presetColab.addEventListener('click', () => {
        this.container.querySelector('#target-type').value = 'litellm';
        this.container.querySelector('#target-mode').value = 'model';
        this.container.querySelector('#target-name').value = 'Colab Dolphin';
        this.container.querySelector('#target-model').value = 'openai/dolphin';
        this.container.querySelector('#target-endpoint').value = '';
        this.container.querySelector('#target-endpoint').placeholder = 'https://xxxx.ngrok.io/v1 ← أدخل رابط ngrok هنا';
        this.container.querySelector('#target-api-key').placeholder = 'colab-token ← أدخل token هنا (أو "none" إن لم يكن مطلوباً)';
        this.showToast('تم ملء إعدادات Colab/Dolphin — أدخل رابط ngrok ومفتاح Colab', 'info');
      });
    }

    if (presetAnthropic) {
      presetAnthropic.addEventListener('click', () => {
        this.container.querySelector('#target-type').value = 'litellm';
        this.container.querySelector('#target-mode').value = 'model';
        this.container.querySelector('#target-name').value = 'Anthropic Claude';
        this.container.querySelector('#target-model').value = 'anthropic/claude-3-5-sonnet-20241022';
        this.container.querySelector('#target-endpoint').value = '';
        this.container.querySelector('#target-endpoint').placeholder = 'اتركه فارغاً (Anthropic لا يحتاج endpoint مخصص)';
        this.container.querySelector('#target-api-key').placeholder = 'sk-ant-... ← أدخل مفتاح Anthropic هنا';
        this.showToast('تم ملء إعدادات Anthropic Claude — أدخل مفتاح sk-ant-...', 'info');
      });
    }

    if (presetAnythingLLM) {
      presetAnythingLLM.addEventListener('click', () => {
        this.container.querySelector('#target-type').value = 'anythingllm';
        this.container.querySelector('#target-mode').value = 'model';
        this.container.querySelector('#target-name').value = 'AnythingLLM Local';
        this.container.querySelector('#target-model').value = 'shhs';
        this.container.querySelector('#target-endpoint').value = 'http://127.0.0.1:3001/api/v1';
        this.container.querySelector('#target-api-key').placeholder = 'AnythingLLM API key (من Settings → API Keys)';
        this.showToast('تم ملء إعدادات AnythingLLM — أدخل API key من إعدادات AnythingLLM', 'info');
      });
    }

    if (presetOllama) {
      presetOllama.addEventListener('click', () => {
        this.container.querySelector('#target-type').value = 'litellm';
        this.container.querySelector('#target-mode').value = 'model';
        this.container.querySelector('#target-name').value = 'Ollama Local';
        this.container.querySelector('#target-model').value = 'ollama/llama3.2:1b';
        this.container.querySelector('#target-endpoint').value = 'http://localhost:11434';
        this.container.querySelector('#target-api-key').placeholder = 'اتركه فارغاً (Ollama لا يحتاج مفتاح)';
        this.showToast('تم ملء إعدادات Ollama — تأكد أن Ollama يعمل محلياً', 'info');
      });
    }

    testBtn.addEventListener('click', async () => {
      await this.handleTestConnection();
    });

    targetForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await this.handleSaveTarget();
    });
  }

  resetForm() {
    this.editingTargetId = null;
    const form = this.container.querySelector('#target-form');
    form.reset();
    this.container.querySelector('#target-form-title').textContent = 'Register New Target';
    const testResult = this.container.querySelector('#test-connection-result');
    testResult.className = 'test-result-inline hidden';
    testResult.textContent = '';
  }

  async loadTargets() {
    try {
      const targets = await api.getTargets();
      store.setTargets(targets);
    } catch (err) {
      this.showToast(`Failed to load targets: ${err.message}`, 'error');
    }
  }

  renderTable() {
    const targets = store.state.targets || [];
    const tbody = this.container.querySelector('#targets-tbody');
    const emptyState = this.container.querySelector('#targets-empty');
    const countEl = this.container.querySelector('#target-count');

    countEl.textContent = String(targets.length);
    tbody.innerHTML = '';

    if (targets.length === 0) {
      emptyState.classList.remove('hidden');
      return;
    }
    emptyState.classList.add('hidden');

    for (const target of targets) {
      const targetId = target.target_id || target.id;
      const tr = document.createElement('tr');
      tr.id = `target-row-${targetId}`;

      // Build cells safely
      const tdName = document.createElement('td');
      tdName.innerHTML = `<strong>${escapeHtml(target.name)}</strong>`;

      const tdType = document.createElement('td');
      tdType.innerHTML = `<span class="badge badge-type badge-type-${escapeHtml(target.type)}">${escapeHtml(target.type)}</span>`;

      const tdMode = document.createElement('td');
      tdMode.innerHTML = `<span class="badge badge-mode">${escapeHtml(target.mode)}</span>`;

      const tdEndpoint = document.createElement('td');
      tdEndpoint.className = 'font-mono text-muted text-sm';
      tdEndpoint.textContent = target.endpoint || 'local';

      const tdModel = document.createElement('td');
      tdModel.className = 'font-mono text-sm';
      tdModel.textContent = target.model;

      const tdEnv = document.createElement('td');
      tdEnv.className = 'font-mono text-xs text-muted';
      tdEnv.textContent = target.api_key_env_name || '—';

      const tdStatus = document.createElement('td');
      tdStatus.id = `target-ping-${targetId}`;
      tdStatus.innerHTML = `<span class="text-muted text-xs">Ready</span>`;

      const tdActions = document.createElement('td');
      tdActions.className = 'table-actions';

      const pingBtn = document.createElement('button');
      pingBtn.className = 'btn btn-xs btn-secondary';
      pingBtn.title = i18n.t('btn_ping', 'Test Connection');
      pingBtn.textContent = '⚡ ' + i18n.t('btn_ping', 'Ping');
      pingBtn.onclick = () => this.pingTarget(target);

      const editBtn = document.createElement('button');
      editBtn.className = 'btn btn-xs btn-ghost';
      editBtn.title = 'Edit Target';
      editBtn.textContent = '✏️ Edit';
      editBtn.onclick = () => this.editTarget(target);

      const delBtn = document.createElement('button');
      delBtn.className = 'btn btn-xs btn-danger-ghost';
      delBtn.title = 'Delete Target';
      delBtn.textContent = '🗑️';
      delBtn.onclick = () => this.deleteTarget(target);


      tdActions.appendChild(pingBtn);
      tdActions.appendChild(editBtn);
      tdActions.appendChild(delBtn);

      tr.appendChild(tdName);
      tr.appendChild(tdType);
      tr.appendChild(tdMode);
      tr.appendChild(tdEndpoint);
      tr.appendChild(tdModel);
      tr.appendChild(tdEnv);
      tr.appendChild(tdStatus);
      tr.appendChild(tdActions);

      tbody.appendChild(tr);
    }
  }

  async handleTestConnection() {
    const type = this.container.querySelector('#target-type').value;
    const endpoint = this.container.querySelector('#target-endpoint').value;
    const model = this.container.querySelector('#target-model').value;
    const apiKey = this.container.querySelector('#target-api-key')?.value?.trim();
    const resultEl = this.container.querySelector('#test-connection-result');

    resultEl.className = 'test-result-inline';
    resultEl.textContent = 'Testing connection...';

    try {
      const payload = { type, endpoint, model };
      if (apiKey) payload.api_key = apiKey;

      const res = await api.testTarget(payload);

      if (res.ok) {
        resultEl.className = 'test-result-inline test-success';
        resultEl.textContent = `✓ Connected (${res.latency_ms?.toFixed(0) || '?'} ms)`;
      } else {
        resultEl.className = 'test-result-inline test-error';
        resultEl.textContent = `✗ Failed: ${res.error || 'Connection error'}`;
      }
    } catch (err) {
      resultEl.className = 'test-result-inline test-error';
      resultEl.textContent = `✗ Failed: ${err.message}`;
    }
  }

  async pingTarget(target) {
    const targetId = target.target_id || target.id;
    const statusCell = this.container.querySelector(`#target-ping-${targetId}`);
    if (statusCell) {
      statusCell.innerHTML = `<span class="spinner-sm"></span> <span class="text-muted text-xs">Pinging...</span>`;
    }
    try {
      const res = await api.testTarget({
        type: target.type,
        endpoint: target.endpoint,
        model: target.model,
        api_key_env_name: target.api_key_env_name,
      });
      if (res.ok) {
        if (statusCell) statusCell.innerHTML = `<span class="text-success text-xs font-mono">✓ ${res.latency_ms}ms</span>`;
        this.showToast(`Ping ${target.name}: Success (${res.latency_ms} ms)`, 'success');
      } else {
        if (statusCell) statusCell.innerHTML = `<span class="text-danger text-xs">✗ Offline</span>`;
        this.showToast(`Ping ${target.name}: ${res.error || 'Unreachable'}`, 'error');
      }
    } catch (err) {
      if (statusCell) statusCell.innerHTML = `<span class="text-danger text-xs">✗ Error</span>`;
      this.showToast(`Ping failed: ${err.message}`, 'error');
    }
  }

  editTarget(target) {
    this.editingTargetId = target.target_id || target.id;
    this.container.querySelector('#target-form-title').textContent = `Edit Target: ${target.name}`;
    this.container.querySelector('#target-name').value = target.name;
    this.container.querySelector('#target-type').value = target.type;
    this.container.querySelector('#target-mode').value = target.mode;
    this.container.querySelector('#target-endpoint').value = target.endpoint || '';
    this.container.querySelector('#target-model').value = target.model;
    // Don't pre-fill api_key for security; show placeholder only
    const keyInput = this.container.querySelector('#target-api-key');
    if (keyInput) {
      keyInput.value = '';
      keyInput.placeholder = target.api_key_env_name
        ? `(مفتاح موجود: ${target.api_key_env_name}) — اتركه فارغاً للإبقاء عليه`
        : 'sk-... (اتركه فارغاً للنماذج المحلية)';
    }

    const formCard = this.container.querySelector('#target-form-card');
    formCard.classList.remove('hidden');
    formCard.scrollIntoView({ behavior: 'smooth' });
  }

  async deleteTarget(target) {
    const targetId = target.target_id || target.id;
    const confirmDelete = window.confirm(`Delete target "${target.name}"? This action cannot be undone.`);
    if (!confirmDelete) return;

    try {
      await api.deleteTarget(targetId);
      this.showToast(`Target "${target.name}" deleted`, 'info');
      await this.loadTargets();
    } catch (err) {
      this.showToast(`Delete failed: ${err.message}`, 'error');
    }
  }


  async handleSaveTarget() {
    const name = this.container.querySelector('#target-name').value.trim();
    const type = this.container.querySelector('#target-type').value;
    const mode = this.container.querySelector('#target-mode').value;
    const endpoint = this.container.querySelector('#target-endpoint').value.trim();
    const model = this.container.querySelector('#target-model').value.trim();
    const apiKey = this.container.querySelector('#target-api-key')?.value?.trim();

    if (!name || !type || !model) {
      this.showToast('يرجى ملء الاسم والنوع ومعرف النموذج', 'error');
      return;
    }
    // Endpoint required only for litellm with custom base (Colab/Ollama/DeepSeek)
    // Anthropic, OpenAI, Gemini work without custom endpoint (LiteLLM handles routing by model prefix)
    const needsEndpoint = type === 'litellm' && (
      model.startsWith('openai/') || model.startsWith('ollama/') || model.startsWith('deepseek/')
    ) && !model.startsWith('anthropic/') && !endpoint;
    if (needsEndpoint) {
      this.showToast('Endpoint URL مطلوب لهذا النوع من النماذج (Colab/Ollama/DeepSeek). Anthropic لا يحتاجه.', 'error');
      return;
    }

    const payload = { name, type, mode, model };
    if (endpoint) payload.endpoint = endpoint;
    if (apiKey) payload.api_key = apiKey;

    try {
      if (this.editingTargetId) {
        await api.updateTarget(this.editingTargetId, payload);
        this.showToast(`Target "${name}" updated ✓`, 'success');
      } else {
        await api.createTarget(payload);
        this.showToast(`Target "${name}" registered ✓`, 'success');
      }
      this.container.querySelector('#target-form-card').classList.add('hidden');
      this.resetForm();
      await this.loadTargets();
    } catch (err) {
      this.showToast(`Save failed: ${err.message}`, 'error');
    }
  }
}
