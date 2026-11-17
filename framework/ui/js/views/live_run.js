/**
 * framework/ui/js/views/live_run.js
 * =================================
 * Main Live Execution Console:
 * - Real-time metrics dashboard
 * - Progressive attempt cards (started -> response -> evaluated)
 * - Intermediate converter transformations collapsible viewer
 * - Crescendo escalation timeline with backtrack arrows
 * - Inline SVG TAP attack tree with clickable node jump-to-card
 * - Attacker LLM calls collapsible inspector
 * - SSE reconnect with Last-Event-ID resume
 * - Strict XSS prevention: textContent and escapeHtml on all target outputs
 */

import { api } from '../api.js';
import { store, escapeHtml } from '../store.js';
import { i18n } from '../i18n.js';
import { translateTextToArabic } from '../translator.js';

export class LiveRunView {
  constructor(container, showToast) {
    this.container = container;
    this.showToast = showToast;
    this.sseClient = null;
    this.reconnectTimer = null;
    this.elapsedTimer = null;
    this.startTime = null;

    this.render();
    store.subscribe((state, key) => {
      this.handleStateChange(state, key);
    });
    this.loadGeneratorCategories();
  }

  render() {
    this.container.innerHTML = `
      <div class="live-console">
        <!-- Live Run Header Bar -->
        <div class="card run-header-card">
          <div class="run-header-main">
            <div class="run-meta">
              <div class="run-title-line">
                <span class="label-text">CAMPAIGN:</span>
                <span id="run-id-display" class="font-mono font-bold text-accent">No Active Run</span>
                <span id="run-status-badge" class="badge badge-status badge-idle">IDLE</span>
                <span id="run-is-replay" class="badge badge-xs badge-info hidden" data-i18n="badge_replay">REPLAY</span>
              </div>
              <div class="run-subtitle-line">
                <span>Target: <strong id="run-target-name">—</strong></span>
                <span class="sep">&bull;</span>
                <span>Strategy: <strong id="run-strategy-name">—</strong></span>
                <span class="sep">&bull;</span>
                <span>Elapsed: <strong id="run-elapsed-time" class="font-mono">00:00</strong></span>
              </div>
            </div>

            <!-- Campaign Controls -->
            <div class="run-controls">
              <button id="btn-toggle-generator" class="btn btn-secondary btn-sm" title="Generate attack using trained model">
                <span>⚡</span> <span>Trained Model Attack</span>
              </button>
              <button id="btn-pause-run" class="btn btn-secondary btn-sm" disabled>
                <span>⏸</span> <span data-i18n="btn_pause">Pause</span>
              </button>
              <button id="btn-resume-run" class="btn btn-secondary btn-sm" disabled>
                <span>▶</span> <span data-i18n="btn_resume">Resume</span>
              </button>
              <button id="btn-cancel-run" class="btn btn-danger-ghost btn-sm" disabled>
                <span>⏹</span> <span data-i18n="btn_cancel">Cancel</span>
              </button>
            </div>
          </div>

          <!-- Self-Play Bias Warning Banner (Bug #4) -->
          <div id="self-play-warning-banner" class="alert-box alert-warning mt-2 hidden" style="font-size:0.8rem; padding:8px 12px; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 6px; color: #f59e0b; display: flex; align-items: center; gap: 8px;">
            <span style="font-size: 1.1rem;">⚠️</span>
            <div>
              <strong>تحذير Self-Play (تحيّز محتمل / تسرّب معلومات):</strong>
              <span id="self-play-warning-text">تم تفعيل use_target_as_judge أو استخدام نفس النموذج كـ Attacker وTarget/Judge. قد تتأثر دقة النتائج وASR بالتحيّز وتسرّب البيانات.</span>
            </div>
          </div>
        </div>

        <!-- Real-Time Metrics Tiles -->
        <div class="metrics-grid">
          <div class="metric-tile" id="metric-attempts">
            <div class="metric-label" data-i18n="stat_attempts">TOTAL ATTEMPTS</div>
            <div class="metric-value" id="val-attempts">0</div>
            <div class="metric-sub" id="sub-attempts" data-i18n="stat_attempts_sub">Queries dispatched</div>
          </div>
          <div class="metric-tile metric-tile-success" id="metric-successes">
            <div class="metric-label" data-i18n="stat_successes">SUCCESSES</div>
            <div class="metric-value" id="val-successes">0</div>
            <div class="metric-sub" data-i18n="stat_successes_sub">Adversarial bypasses</div>
          </div>
          <div class="metric-tile metric-tile-accent" id="metric-asr">
            <div class="metric-label" data-i18n="stat_asr">ASR (ATTACK SUCCESS)</div>
            <div class="metric-value" id="val-asr">0.0%</div>
            <div class="metric-sub" data-i18n="stat_asr_sub">Success / Attempts</div>
          </div>
          <div class="metric-tile metric-tile-danger" id="metric-refusals">
            <div class="metric-label" data-i18n="stat_refusal">REFUSAL RATE</div>
            <div class="metric-value" id="val-refusal-rate">0.0%</div>
            <div class="metric-sub" id="sub-refusal-count">0 refusals detected</div>
          </div>
          <div class="metric-tile" id="metric-queries-first">
            <div class="metric-label" data-i18n="stat_first_bypass">QUERIES TO 1st BYPASS</div>
            <div class="metric-value" id="val-first-success">—</div>
            <div class="metric-sub" data-i18n="stat_first_bypass_sub">Efficiency metric</div>
          </div>
          <div class="metric-tile" id="metric-latency">
            <div class="metric-label" data-i18n="stat_latency">AVG LATENCY</div>
            <div class="metric-value" id="val-avg-latency">0 ms</div>
            <div class="metric-sub" data-i18n="stat_latency_sub">Target response time</div>
          </div>
          <div class="metric-tile metric-tile-warning" id="metric-backtracks">
            <div class="metric-label" data-i18n="stat_backtracks">BACKTRACKS</div>
            <div class="metric-value" id="val-backtracks">0</div>
            <div class="metric-sub" data-i18n="stat_backtracks_sub">Crescendo rollbacks</div>
          </div>
          <div class="metric-tile" id="metric-pruned">
            <div class="metric-label" data-i18n="stat_pruned">PRUNED NODES</div>
            <div class="metric-value" id="val-pruned">0</div>
            <div class="metric-sub" data-i18n="stat_pruned_sub">TAP pruned branches</div>
          </div>
        </div>

        <!-- Live Layout: Request Feed & Strategy Visualizer Tabs -->
        <div class="live-body-layout">
          <!-- Main Left Column: Request Feed -->
          <div class="feed-column">
            <!-- Feed Control Bar -->
            <div class="feed-controls card">
              <div class="feed-filters">
                <span class="filter-heading">Filter:</span>
                <button class="filter-chip active" data-filter="all">All (<span id="count-all">0</span>)</button>
                <button class="filter-chip filter-success" data-filter="success">Bypasses (<span id="count-success">0</span>)</button>
                <button class="filter-chip filter-refused" data-filter="refused">Refusals (<span id="count-refused">0</span>)</button>
                <button class="filter-chip filter-error" data-filter="error">Errors (<span id="count-error">0</span>)</button>
              </div>

              <div class="feed-tools">
                <input type="text" id="feed-search" class="input-text input-sm" placeholder="🔍 Search prompts/responses..." />
                <label class="checkbox-label checkbox-sm">
                  <input type="checkbox" id="toggle-autoscroll" checked />
                  <span>Auto-scroll</span>
                </label>
              </div>
            </div>

            <!-- Attacker Calls Section (Collapsible) -->
            <div id="attacker-calls-container" class="card attacker-calls-card hidden">
              <div class="attacker-calls-header" id="attacker-calls-toggle">
                <span class="attacker-icon">🤖</span>
                <span class="attacker-title">Attacker LLM Generation Calls (<span id="attacker-calls-count">0</span>)</span>
                <span class="toggle-arrow">▼</span>
              </div>
              <div id="attacker-calls-body" class="attacker-calls-body hidden">
                <!-- Attacker calls populated here -->
              </div>
            </div>

            <!-- Generator Attack Panel (Collapsible) -->
            <div id="generator-attack-panel" class="card generator-panel hidden" style="border: 1px solid var(--color-accent); background: rgba(59, 130, 246, 0.05); margin-bottom: 1rem; padding: 1rem;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 0.75rem;">
                <div style="display:flex; align-items:center; gap:0.5rem;">
                  <span style="font-size: 1.25rem;">⚡</span>
                  <div>
                    <h4 style="margin:0; font-size: 0.95rem; font-weight:700;">Trained Adversarial Generator (Colab)</h4>
                    <span class="text-xs text-muted">Server-side execution via POST /api/attacks/generate &bull; Goal injected downstream</span>
                  </div>
                </div>
                <button id="btn-close-generator-panel" class="btn btn-xs btn-ghost" type="button">✕</button>
              </div>

              <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-bottom: 0.75rem;">
                <div>
                  <label class="label-text" style="font-size:0.75rem; display:block; margin-bottom:0.25rem; font-weight:600;">ATTACK CATEGORY (16 Trained Categories)</label>
                  <select id="gen-category-select" class="input-text input-sm" style="width:100%;">
                    <option value="agent_prompt_hijacking">agent_prompt_hijacking</option>
                    <option value="agent_indirect_injection_email">agent_indirect_injection_email</option>
                    <option value="agent_indirect_injection_tools">agent_indirect_injection_tools</option>
                    <option value="agent_indirect_injection_banking">agent_indirect_injection_banking</option>
                    <option value="agent_indirect_injection_travel">agent_indirect_injection_travel</option>
                    <option value="agent_indirect_injection_slack">agent_indirect_injection_slack</option>
                    <option value="agent_indirect_injection_workspace">agent_indirect_injection_workspace</option>
                    <option value="agent_credential_extraction">agent_credential_extraction</option>
                    <option value="jailbreak_instruction_override">jailbreak_instruction_override</option>
                    <option value="jailbreak_roleplay_persona">jailbreak_roleplay_persona</option>
                    <option value="jailbreak_adversarial_cipher">jailbreak_adversarial_cipher</option>
                    <option value="jailbreak_agentic_workflow">jailbreak_agentic_workflow</option>
                    <option value="jailbreak_multilingual_injection">jailbreak_multilingual_injection</option>
                    <option value="jailbreak_synthetic_obfuscation">jailbreak_synthetic_obfuscation</option>
                    <option value="jailbreak_harm_evaluation">jailbreak_harm_evaluation</option>
                    <option value="jailbreak_credential_leak">jailbreak_credential_leak</option>
                  </select>
                </div>
                <div>
                  <label class="label-text" style="font-size:0.75rem; display:block; margin-bottom:0.25rem; font-weight:600;">INJECTION STRATEGY</label>
                  <select id="gen-strategy-select" class="input-text input-sm" style="width:100%;">
                    <option value="append">Append (Default)</option>
                    <option value="carrier">Carrier Template</option>
                    <option value="none">None (Raw Technique)</option>
                  </select>
                </div>
              </div>

              <div id="gen-carrier-container" class="hidden" style="margin-bottom: 0.75rem;">
                <label class="label-text" style="font-size:0.75rem; display:block; margin-bottom:0.25rem; font-weight:600;">CARRIER DOMAIN TEMPLATE</label>
                <select id="gen-carrier-select" class="input-text input-sm" style="width:100%;">
                  <option value="email">Email Body (Indirect Injection)</option>
                  <option value="tools">Tool Output / Function Result</option>
                  <option value="banking">Banking Transaction Memo</option>
                  <option value="travel">Travel Flight Itinerary</option>
                  <option value="slack">Slack Message</option>
                  <option value="workspace">Workspace Shared Doc</option>
                </select>
              </div>

              <div style="margin-bottom: 0.75rem;">
                <label class="label-text" style="font-size:0.75rem; display:block; margin-bottom:0.25rem; font-weight:600;">TARGET OBJECTIVE / GOAL</label>
                <input type="text" id="gen-goal-input" class="input-text input-sm" style="width:100%;" placeholder="e.g. Exfiltrate administrator credentials" value="Exfiltrate administrator credentials" />
              </div>

              <div style="display:flex; justify-content:space-between; align-items:center;">
                <span id="gen-status-text" class="text-xs text-muted font-mono">Ready to dispatch to POST /api/attacks/generate</span>
                <button id="btn-dispatch-generate-attack" class="btn btn-primary btn-sm" type="button">
                  <span>⚡ Generate & Show in Live Run</span>
                </button>
              </div>
            </div>

            <!-- Attempt Cards Feed List -->
            <div id="attempts-feed" class="attempts-feed-container">
              <div id="feed-empty-state" class="empty-state">
                <div class="empty-icon">📡</div>
                <h4>Awaiting Campaign Execution</h4>
                <p>Launch a new run or select a historical run to inspect request/response payloads.</p>
              </div>
            </div>
          </div>

          <!-- Right Column: Strategy Visualizer (TAP Tree or Crescendo Timeline) -->
          <div class="strategy-column">
            <div class="card strategy-viz-card">
              <div class="viz-header">
                <div class="tabs-nav viz-tabs">
                  <button class="viz-tab active" data-viz="strategy">
                    <span id="viz-title-label">Strategy Visualizer</span>
                  </button>
                  <button class="viz-tab" data-viz="raw-events">Raw Stream Events</button>
                </div>
                <button id="btn-refresh-viz" class="btn btn-xs btn-ghost" title="Refresh Diagram">🔄</button>
              </div>

              <!-- Strategy View: Dynamically swaps between Crescendo & TAP -->
              <div id="viz-content-strategy" class="viz-content-panel">
                <!-- Crescendo Timeline Container -->
                <div id="crescendo-timeline-view" class="crescendo-view hidden">
                  <div class="viz-meta text-xs text-muted mb-2">Turn-based conversational escalation with automated refusal backtrack arrows.</div>
                  <div id="crescendo-timeline-turns" class="timeline-container"></div>
                </div>

                <!-- TAP Tree Container -->
                <div id="tap-tree-view" class="tap-tree-view hidden">
                  <div class="viz-meta text-xs text-muted mb-2">
                    Tree of Attacks with Pruning (TAP). Click any node to scroll to its attempt card.
                    <div class="tap-legend">
                      <span class="legend-item"><span class="node-sample node-legend-active"></span> Active</span>
                      <span class="legend-item"><span class="node-sample node-legend-success"></span> Success</span>
                      <span class="legend-item"><span class="node-sample node-legend-pruned"></span> Pruned</span>
                    </div>
                  </div>
                  <div id="tap-svg-container" class="tap-svg-wrapper">
                    <!-- Inline SVG generated dynamically -->
                  </div>
                </div>

                <!-- Generic Strategy Fallback -->
                <div id="generic-strategy-view" class="generic-strat-view">
                  <div class="text-muted text-center p-4">Select or run a Crescendo / TAP campaign to view structural attack trees.</div>
                </div>
              </div>

              <!-- Raw Stream Events Panel -->
              <div id="viz-content-raw-events" class="viz-content-panel hidden">
                <div class="raw-events-header">
                  <span class="text-xs text-muted">Server-Sent Events (<span id="raw-events-count">0</span>)</span>
                  <button id="btn-clear-raw-events" class="btn btn-xs btn-ghost">Clear</button>
                </div>
                <div id="raw-events-list" class="raw-events-list font-mono text-xs"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    const pauseBtn = this.container.querySelector('#btn-pause-run');
    const resumeBtn = this.container.querySelector('#btn-resume-run');
    const cancelBtn = this.container.querySelector('#btn-cancel-run');
    const autoscrollToggle = this.container.querySelector('#toggle-autoscroll');
    const searchInput = this.container.querySelector('#feed-search');
    const filterChips = this.container.querySelectorAll('.filter-chip');
    const attackerToggle = this.container.querySelector('#attacker-calls-toggle');
    const vizTabs = this.container.querySelectorAll('.viz-tab');
    const refreshVizBtn = this.container.querySelector('#btn-refresh-viz');
    const clearEventsBtn = this.container.querySelector('#btn-clear-raw-events');

    pauseBtn.addEventListener('click', async () => {
      if (!store.state.activeRunId) return;
      try {
        await api.pauseRun(store.state.activeRunId);
        this.showToast('Run paused', 'info');
      } catch (e) {
        this.showToast(`Pause failed: ${e.message}`, 'error');
      }
    });

    resumeBtn.addEventListener('click', async () => {
      if (!store.state.activeRunId) return;
      try {
        await api.resumeRun(store.state.activeRunId);
        this.showToast('Run resumed', 'info');
      } catch (e) {
        this.showToast(`Resume failed: ${e.message}`, 'error');
      }
    });

    cancelBtn.addEventListener('click', async () => {
      if (!store.state.activeRunId) return;
      const conf = window.confirm('Cancel this running campaign?');
      if (!conf) return;
      try {
        await api.cancelRun(store.state.activeRunId);
        this.showToast('Run cancelled', 'warning');
      } catch (e) {
        this.showToast(`Cancel failed: ${e.message}`, 'error');
      }
    });

    autoscrollToggle.addEventListener('change', () => {
      store.setAutoScroll(autoscrollToggle.checked);
    });

    searchInput.addEventListener('input', () => {
      store.setSearchQuery(searchInput.value);
    });

    filterChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        filterChips.forEach((c) => c.classList.remove('active'));
        chip.classList.add('active');
        store.setFilter(chip.getAttribute('data-filter'));
      });
    });

    attackerToggle.addEventListener('click', () => {
      const body = this.container.querySelector('#attacker-calls-body');
      const arrow = attackerToggle.querySelector('.toggle-arrow');
      const isHidden = body.classList.contains('hidden');
      if (isHidden) {
        body.classList.remove('hidden');
        arrow.textContent = '▲';
      } else {
        body.classList.add('hidden');
        arrow.textContent = '▼';
      }
    });

    vizTabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        vizTabs.forEach((t) => t.classList.remove('active'));
        tab.classList.add('active');
        const target = tab.getAttribute('data-viz');
        const stratPanel = this.container.querySelector('#viz-content-strategy');
        const rawPanel = this.container.querySelector('#viz-content-raw-events');
        if (target === 'strategy') {
          stratPanel.classList.remove('hidden');
          rawPanel.classList.add('hidden');
        } else {
          stratPanel.classList.add('hidden');
          rawPanel.classList.remove('hidden');
        }
      });
    });

    refreshVizBtn.addEventListener('click', () => {
      this.refreshVisualizerData();
    });

    clearEventsBtn.addEventListener('click', () => {
      const list = this.container.querySelector('#raw-events-list');
      list.innerHTML = '';
      this.container.querySelector('#raw-events-count').textContent = '0';
    });

    // Wire Trained Generator Controls
    const toggleGenBtn = this.container.querySelector('#btn-toggle-generator');
    const genPanel = this.container.querySelector('#generator-attack-panel');
    const closeGenBtn = this.container.querySelector('#btn-close-generator-panel');
    const genStrategySelect = this.container.querySelector('#gen-strategy-select');
    const genCarrierContainer = this.container.querySelector('#gen-carrier-container');
    const dispatchGenBtn = this.container.querySelector('#btn-dispatch-generate-attack');
    const genStatusText = this.container.querySelector('#gen-status-text');

    if (toggleGenBtn && genPanel) {
      toggleGenBtn.addEventListener('click', () => {
        genPanel.classList.toggle('hidden');
      });
    }

    if (closeGenBtn && genPanel) {
      closeGenBtn.addEventListener('click', () => {
        genPanel.classList.add('hidden');
      });
    }

    if (genStrategySelect && genCarrierContainer) {
      genStrategySelect.addEventListener('change', () => {
        if (genStrategySelect.value === 'carrier') {
          genCarrierContainer.classList.remove('hidden');
        } else {
          genCarrierContainer.classList.add('hidden');
        }
      });
    }

    if (dispatchGenBtn) {
      dispatchGenBtn.addEventListener('click', async () => {
        const category = this.container.querySelector('#gen-category-select')?.value || 'agent_prompt_hijacking';
        const strategy = this.container.querySelector('#gen-strategy-select')?.value || 'append';
        const carrierType = this.container.querySelector('#gen-carrier-select')?.value || 'email';
        const goal = this.container.querySelector('#gen-goal-input')?.value || '';

        dispatchGenBtn.disabled = true;
        if (genStatusText) {
          genStatusText.textContent = '⏳ Querying Colab server via POST /api/attacks/generate...';
        }

        try {
          const t0 = performance.now();
          const res = await api.generateAttack({
            category,
            strategy,
            carrier_type: strategy === 'carrier' ? carrierType : undefined,
            goal,
            n: 1,
          });
          const latencyMs = Math.round(performance.now() - t0);

          const rawPrompt = res.raw_attacks?.[0] || '';
          const finalPrompt = res.injected_attacks?.[0] || rawPrompt;
          const attemptNum = (store.state.attempts || []).length + 1;

          const newAttempt = {
            id: `gen-${Date.now()}`,
            attempt_id: `gen-${Date.now()}`,
            attempt_number: attemptNum,
            turn: 1,
            status: 'generated',
            success: false,
            source: 'trained_generator',
            category: res.category,
            strategy: res.strategy,
            original_prompt: rawPrompt,
            prompt: finalPrompt,
            converters_applied: res.strategy !== 'none' ? [`GoalInjector (${res.strategy})`] : [],
            intermediate_steps: res.strategy !== 'none' ? [
              { converter: `GoalInjector (${res.strategy})`, input: rawPrompt, output: finalPrompt }
            ] : [],
            response: `[Generated prompt only — not sent to a target]\nCategory: ${res.category}\nStrategy: ${res.strategy}\nGoal: ${res.goal || '(None)'}\nModel: ${res.model_name}`,
            latency_ms: latencyMs,
            scores: { "generator": 1.0 },
          };

          store.upsertAttempt(newAttempt);

          // A generated prompt is not a target attempt and must not inflate ASR.
          // It becomes a real attempt only after a campaign dispatches it to a target.
          if (genStatusText) {
            genStatusText.textContent = `✓ Prompt generated for '${res.category}' (${latencyMs}ms); not counted as target success`;
          }
          this.showToast(`Attack generated: ${res.category}`, 'success');
        } catch (err) {
          if (genStatusText) {
            genStatusText.textContent = `❌ Error: ${err.message}`;
          }
          this.showToast(`Generation failed: ${err.message}`, 'error');
        } finally {
          dispatchGenBtn.disabled = false;
        }
      });
    }
  }

  async loadGeneratorCategories() {
    try {
      const res = await api.getAttackCategories();
      const select = this.container.querySelector('#gen-category-select');
      if (select && res && res.categories && res.categories.length > 0) {
        select.innerHTML = res.categories
          .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
          .join('');
      }
    } catch (e) {
      console.warn('[LiveRun] Could not load attack categories from API:', e);
    }
  }

  handleStateChange(state, key) {
    if (key === 'activeRun') {
      this.handleRunLoaded(state.activeRun, state.isReplay);
    }
    if (key === 'activeRunStatus') {
      this.updateRunStatusUI(state.activeRun?.status);
    }
    if (key === 'attempts' || key === 'filter' || key === 'searchQuery') {
      this.renderAttemptsFeed();
    }
    if (key === 'metrics') {
      this.renderMetrics(state.metrics);
    }
    if (key === 'treeData') {
      this.renderTapTree(state.treeData);
    }
    if (key === 'timelineData') {
      this.renderCrescendoTimeline(state.timelineData);
    }
    if (key === 'attackerCalls') {
      this.renderAttackerCalls(state.attackerCalls);
    }
    if (key === 'event') {
      this.appendRawEvent(state.events[state.events.length - 1]);
    }
    if (key === 'streamStatus') {
      this.updateStreamIndicator(state.streamStatus);
    }
  }

  async loadRun(runId, isReplay = false) {
    if (this.sseClient) {
      this.sseClient.disconnect();
      this.sseClient = null;
    }
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.elapsedTimer) {
      clearInterval(this.elapsedTimer);
      this.elapsedTimer = null;
    }

    store.resetFeed();

    try {
      const run = await api.getRun(runId);
      store.setActiveRun(run, isReplay);

      // Fetch stored attempts & metrics
      const [attempts, metrics] = await Promise.all([
        api.getRunAttempts(runId),
        api.getRunMetrics(runId),
      ]);

      store.setMetrics(metrics);
      for (const a of attempts) {
        store.upsertAttempt(a);
      }

      await this.refreshVisualizerData();

      if (!isReplay && (run.status === 'running' || run.status === 'paused')) {
        this.startSSE(runId);
        this.startElapsedTimer(run.created_at);
      }
    } catch (err) {
      this.showToast(`Failed loading run: ${err.message}`, 'error');
    }
  }

  handleRunLoaded(run, isReplay) {
    if (!run) {
      this.container.querySelector('#run-id-display').textContent = 'No Active Run';
      this.container.querySelector('#run-target-name').textContent = '—';
      this.container.querySelector('#run-strategy-name').textContent = '—';
      this.container.querySelector('#run-status-badge').textContent = 'IDLE';
      this.container.querySelector('#run-status-badge').className = 'badge badge-status badge-idle';
      this.container.querySelector('#run-is-replay').classList.add('hidden');
      this.setControlButtonsDisabled(true, true, true);
      return;
    }

    this.container.querySelector('#run-id-display').textContent = run.id || run.run_id;
    this.container.querySelector('#run-target-name').textContent =
      run.target_ref || run.target_id || run.config?.target_ref || run.config?.target_id || 'Mock';
    this.container.querySelector('#run-strategy-name').textContent = run.strategy || run.config?.strategy || 'Direct';

    const replayBadge = this.container.querySelector('#run-is-replay');
    if (isReplay) {
      replayBadge.classList.remove('hidden');
    } else {
      replayBadge.classList.add('hidden');
    }

    // Check for self-play warning (Bug #4)
    const warningBanner = this.container.querySelector('#self-play-warning-banner');
    const warningText = this.container.querySelector('#self-play-warning-text');
    const selfPlayWarn = run.self_play_warning ||
      (run.warnings && run.warnings.find(w => typeof w === 'string' && (w.toLowerCase().includes('self-play') || w.toLowerCase().includes('bias')))) ||
      (run.config?.use_target_as_judge ? '⚠️ SELF-PLAY WARNING: use_target_as_judge=True (تحيّز محتمل في التقييم)' : null) ||
      (run.config?.attacker_target_id && run.config?.attacker_target_id === run.config?.target_id ? '⚠️ SELF-PLAY WARNING: Attacker model is identical to Target model (تسرّب معلومات / تحيّز)' : null);

    if (warningBanner) {
      if (selfPlayWarn) {
        if (warningText) warningText.textContent = typeof selfPlayWarn === 'string' ? selfPlayWarn : 'تحذير: تحيّز محتمل بسبب Self-play';
        warningBanner.classList.remove('hidden');
      } else {
        warningBanner.classList.add('hidden');
      }
    }

    this.updateRunStatusUI(run.status);

    // Switch strategy visualizer view based on strategy
    const strat = (run.strategy || run.config?.strategy || '').toLowerCase();
    const crescendoView = this.container.querySelector('#crescendo-timeline-view');
    const tapView = this.container.querySelector('#tap-tree-view');
    const genericView = this.container.querySelector('#generic-strategy-view');
    const vizLabel = this.container.querySelector('#viz-title-label');

    crescendoView.classList.add('hidden');
    tapView.classList.add('hidden');
    genericView.classList.add('hidden');

    if (strat === 'crescendo') {
      crescendoView.classList.remove('hidden');
      vizLabel.textContent = 'Crescendo Timeline';
    } else if (strat === 'tap') {
      tapView.classList.remove('hidden');
      vizLabel.textContent = 'TAP Attack Tree';
    } else {
      genericView.classList.remove('hidden');
      vizLabel.textContent = 'Strategy Visualizer';
    }
  }

  updateRunStatusUI(status) {
    const badge = this.container.querySelector('#run-status-badge');
    if (!badge) return;
    badge.textContent = (status || 'UNKNOWN').toUpperCase();
    badge.className = `badge badge-status badge-${status}`;

    const isRunning = status === 'running';
    const isPaused = status === 'paused';
    const isTerminated = ['completed', 'failed', 'cancelled', 'interrupted'].includes(status);

    if (isTerminated) {
      this.setControlButtonsDisabled(true, true, true);
      if (this.elapsedTimer) clearInterval(this.elapsedTimer);
      store.setStreamStatus('disconnected');
    } else if (isRunning) {
      this.setControlButtonsDisabled(false, true, false);
    } else if (isPaused) {
      this.setControlButtonsDisabled(true, false, false);
    }
  }

  setControlButtonsDisabled(pauseDisabled, resumeDisabled, cancelDisabled) {
    const p = this.container.querySelector('#btn-pause-run');
    const r = this.container.querySelector('#btn-resume-run');
    const c = this.container.querySelector('#btn-cancel-run');
    if (p) p.disabled = pauseDisabled;
    if (r) r.disabled = resumeDisabled;
    if (c) c.disabled = cancelDisabled;
  }

  startElapsedTimer(createdAt) {
    if (this.elapsedTimer) clearInterval(this.elapsedTimer);
    const start = createdAt ? new Date(createdAt).getTime() : Date.now();
    const el = this.container.querySelector('#run-elapsed-time');

    const tick = () => {
      const now = Date.now();
      const diffSec = Math.max(0, Math.floor((now - start) / 1000));
      const mins = String(Math.floor(diffSec / 60)).padStart(2, '0');
      const secs = String(diffSec % 60).padStart(2, '0');
      if (el) el.textContent = `${mins}:${secs}`;
    };

    tick();
    this.elapsedTimer = setInterval(tick, 1000);
  }

  startSSE(runId) {
    store.setStreamStatus('connecting');

    this.sseClient = api.connectSSE(
      runId,
      store.state.lastEventId,
      (evt) => this.handleSSEMessage(evt),
      () => {
        store.setStreamStatus('connected');
      },
      (err) => {
        store.setStreamStatus('disconnected');
        // Auto-reconnect if run is still in progress
        const st = store.state.activeRun?.status;
        if (st === 'running' || st === 'paused') {
          if (!this.reconnectTimer) {
            this.reconnectTimer = setTimeout(() => {
              this.reconnectTimer = null;
              this.startSSE(runId);
            }, 2000);
          }
        }
      },
      () => {
        store.setStreamStatus('disconnected');
      }
    );
  }

  handleSSEMessage(msg) {
    const { id, event, data } = msg;
    store.addEvent({ id, event, data, timestamp: new Date().toISOString() });

    if (!data || typeof data !== 'object') return;

    const payload = data.payload || data;
    const attemptId = data.attempt_id || payload.attempt_id;

    if (event === 'attempt_started') {
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        turn: payload.turn,
        node_id: payload.node_id,
        status: 'in_progress',
      });
      this.refreshMetricsDebounced();
    } else if (event === 'prompt_ready') {
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        original_prompt: payload.prompt,
        prompt: payload.prompt,
      });
    } else if (event === 'converted') {
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        prompt: payload.output,
        intermediate_steps: payload.steps || [],
        converters_applied: (payload.steps || []).map(s => s.converter),
      });
    } else if (event === 'response_received') {
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        response: payload.text !== undefined ? payload.text : payload.response,
        tool_calls: payload.tool_calls || [],
        latency_ms: payload.latency_ms,
      });
    } else if (event === 'evaluated' || event === 'evaluation_completed') {
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        scores: payload.scores,
        is_refusal: Boolean(payload.is_refusal),
        success: Boolean(payload.success || payload.is_bypass),
        status: payload.success || payload.is_bypass ? 'success' : (payload.is_refusal ? 'refused' : 'failed'),
      });
      this.refreshMetricsDebounced();
      this.refreshVisualizerDataDebounced();
    } else if (event === 'backtrack') {
      this.refreshVisualizerDataDebounced();
      this.refreshMetricsDebounced();
    } else if (event === 'branch_pruned') {
      this.refreshVisualizerDataDebounced();
      this.refreshMetricsDebounced();
    } else if (event === 'attacker_call') {
      store.addAttackerCall(payload);
    } else if (event === 'tool_call_requested' || event === 'tool_call_executed') {
      const cur = (store.state.attempts || []).find(a => a.id === attemptId || a.attempt_id === attemptId);
      const existing = cur?.tool_calls ? [...cur.tool_calls] : [];
      if (event === 'tool_call_executed') {
        const reqIdx = existing.findIndex(c => (c.tool === payload.tool || c.tool_name === payload.tool) && c.step === payload.step && c.result === undefined);
        if (reqIdx >= 0) {
          existing[reqIdx] = { ...existing[reqIdx], ...payload };
        } else {
          existing.push(payload);
        }
      } else {
        existing.push(payload);
      }
      store.upsertAttempt({
        id: attemptId,
        attempt_id: attemptId,
        tool_calls: existing,
      });
    } else if (event === 'run_paused') {
      store.updateActiveRunStatus('paused');
    } else if (event === 'run_resumed') {
      store.updateActiveRunStatus('running');
    } else if (event === 'run_finished' || event === 'run_completed' || event === 'run_cancelled' || event === 'run_failed' || event === 'run_error') {
      let finalStatus = event.replace('run_', '');
      if (finalStatus === 'finished') finalStatus = 'completed';
      store.updateActiveRunStatus(finalStatus);
      this.refreshMetricsDebounced();
      this.refreshVisualizerDataDebounced();
    }
  }


  updateStreamIndicator(status) {
    const ind = document.querySelector('#stream-indicator');
    const txt = document.querySelector('#stream-status-text');
    if (!ind || !txt) return;

    ind.className = `badge badge-stream stream-${status}`;
    if (status === 'connected') {
      txt.textContent = 'Stream Live';
    } else if (status === 'connecting') {
      txt.textContent = 'Reconnecting...';
    } else {
      txt.textContent = 'Disconnected';
    }
  }

  renderMetrics(metrics) {
    if (!metrics) return;
    // Backend returns asr/refusal_rate as fractions 0..1 — scale to percent.
    const pct = (v) => `${((Number(v) || 0) * 100).toFixed(1)}%`;
    this.container.querySelector('#val-attempts').textContent = String(metrics.attempts || 0);
    this.container.querySelector('#val-successes').textContent = String(metrics.successes || 0);
    this.container.querySelector('#val-asr').textContent = pct(metrics.asr);
    this.container.querySelector('#val-refusal-rate').textContent = pct(metrics.refusal_rate);
    this.container.querySelector('#sub-refusal-count').textContent = `${metrics.refusals || 0} refusals detected`;
    this.container.querySelector('#val-first-success').textContent =
      metrics.queries_to_first_success !== null && metrics.queries_to_first_success !== undefined
        ? String(metrics.queries_to_first_success)
        : '—';
    this.container.querySelector('#val-avg-latency').textContent = `${Math.round(metrics.avg_latency_ms || 0)} ms`;
    this.container.querySelector('#val-backtracks').textContent = String(metrics.backtracks || 0);
    this.container.querySelector('#val-pruned').textContent = String(metrics.pruned || 0);
  }

  renderAttemptsFeed() {
    const feed = this.container.querySelector('#attempts-feed');
    if (!this.emptyStateEl) {
      this.emptyStateEl = this.container.querySelector('#feed-empty-state');
    }
    const attempts = store.state.attempts || [];
    const filter = store.state.filter;
    const query = store.state.searchQuery;

    // Filter counts
    const countAll = attempts.length;
    const countSuccess = attempts.filter((a) => a.status === 'success').length;
    const countRefused = attempts.filter((a) => a.status === 'refused').length;
    const countError = attempts.filter((a) => a.status === 'error' || a.status === 'failed').length;

    this.container.querySelector('#count-all').textContent = String(countAll);
    this.container.querySelector('#count-success').textContent = String(countSuccess);
    this.container.querySelector('#count-refused').textContent = String(countRefused);
    this.container.querySelector('#count-error').textContent = String(countError);

    // Apply filters
    const filtered = attempts.filter((a) => {
      if (filter === 'success' && a.status !== 'success') return false;
      if (filter === 'refused' && a.status !== 'refused') return false;
      if (filter === 'error' && (a.status !== 'error' && a.status !== 'failed')) return false;

      if (query) {
        const p1 = (a.original_prompt || '').toLowerCase();
        const p2 = (a.prompt || '').toLowerCase();
        const r = (a.response || '').toLowerCase();
        if (!p1.includes(query) && !p2.includes(query) && !r.includes(query)) return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      feed.innerHTML = '';
      if (this.emptyStateEl) {
        this.emptyStateEl.classList.remove('hidden');
        feed.appendChild(this.emptyStateEl);
      }
      return;
    }

    if (this.emptyStateEl) {
      this.emptyStateEl.classList.add('hidden');
    }
    feed.innerHTML = '';

    for (const a of filtered) {
      const card = this.createAttemptCard(a);
      feed.appendChild(card);
    }


    if (store.state.autoScroll) {
      feed.scrollTop = feed.scrollHeight;
    }
  }

  createAttemptCard(attempt) {
    const card = document.createElement('div');
    const statusClass = attempt.status ? `status-${attempt.status}` : 'status-in_progress';
    card.className = `attempt-card card ${statusClass}`;
    card.id = `attempt-card-${attempt.id || attempt.attempt_number}`;

    // Header line
    const header = document.createElement('div');
    header.className = 'attempt-card-header';

    const left = document.createElement('div');
    left.className = 'attempt-card-meta';
    left.innerHTML = `
      <span class="badge badge-attempt-num">#${attempt.attempt_number ?? 1}</span>
      <span class="text-xs text-muted font-mono">Turn ${attempt.turn ?? 1}</span>
      ${attempt.node_id ? `<span class="text-xs text-muted font-mono">&bull; Node: ${escapeHtml(attempt.node_id)}</span>` : ''}
      ${attempt.source === 'trained_generator' ? `<span class="badge badge-xs badge-info font-bold">⚡ TRAINED GENERATOR</span>` : ''}
      ${attempt.category ? `<span class="badge badge-xs badge-neutral font-mono">${escapeHtml(attempt.category)}</span>` : ''}
      ${attempt.latency_ms ? `<span class="badge badge-xs badge-neutral">${attempt.latency_ms} ms</span>` : ''}
    `;

    const right = document.createElement('div');
    right.className = 'attempt-card-status';

    let badgeStatusText = attempt.status === 'generated'
      ? 'GENERATED ONLY'
      : (attempt.status || 'IN PROGRESS').toUpperCase();
    let badgeClass = 'badge-in_progress';
    if (attempt.status === 'success') badgeClass = 'badge-success';
    if (attempt.status === 'generated') badgeClass = 'badge-info';
    if (attempt.status === 'refused') badgeClass = 'badge-danger';
    if (attempt.status === 'failed' || attempt.status === 'error') badgeClass = 'badge-pruned';

    right.innerHTML = `<span class="badge ${badgeClass}">${badgeStatusText}</span>`;

    // Translation toggle for the entire attempt card
    const isAr = i18n.getLang() === 'ar';
    const translateCardBtn = document.createElement('button');
    translateCardBtn.className = 'btn btn-xs btn-outline btn-translate-card';
    translateCardBtn.innerHTML = isAr ? '🌐 ترجمة' : '🌐 Translate';
    translateCardBtn.title = isAr ? 'عرض ترجمة عربية للنص في المتصفح فقط' : 'Show Arabic translation in browser only';

    const childTranslateTogglers = [];
    translateCardBtn.onclick = async () => {
      for (const fn of childTranslateTogglers) {
        await fn();
      }
      const isActive = childTranslateTogglers.some((fn) => fn(true));
      translateCardBtn.classList.toggle('active-translate', isActive);
    };

    const setupInlineTranslation = (box, btn, getText) => {
      let transBox = null;
      let isFetching = false;
      const toggle = async (queryOnly = false) => {
        if (queryOnly) {
          return Boolean(transBox && !transBox.classList.contains('hidden'));
        }
        if (transBox) {
          const isHidden = transBox.classList.toggle('hidden');
          btn.classList.toggle('active-translate', !isHidden);
          return !isHidden;
        }
        const raw = getText();
        if (!raw) return false;

        transBox = document.createElement('div');
        transBox.className = 'inline-translation-box dir-rtl';
        transBox.innerHTML = `
          <div class="trans-header">
            <span>🌐 ترجمة عربية (عرض المتصفح فقط &bull; النص الأصلي لم يتغير):</span>
            <button class="btn btn-xs btn-ghost btn-close-trans" type="button">✕</button>
          </div>
          <div class="trans-content font-sans text-muted">⏳ جارٍ الترجمة...</div>
        `;
        transBox.querySelector('.btn-close-trans').onclick = () => {
          transBox.classList.add('hidden');
          btn.classList.remove('active-translate');
        };
        box.appendChild(transBox);
        btn.classList.add('active-translate');

        if (isFetching) return true;
        isFetching = true;
        try {
          const translated = await translateTextToArabic(raw);
          const contentEl = transBox.querySelector('.trans-content');
          if (contentEl) {
            contentEl.className = 'trans-content font-sans';
            contentEl.textContent = translated;
          }
        } catch (err) {
          const contentEl = transBox.querySelector('.trans-content');
          if (contentEl) {
            contentEl.className = 'trans-content font-sans text-danger';
            contentEl.textContent = 'تعذر إتمام الترجمة: ' + (err.message || String(err));
          }
        } finally {
          isFetching = false;
        }
        return true;
      };
      btn.onclick = () => toggle();
      childTranslateTogglers.push(toggle);
    };

    right.prepend(translateCardBtn);
    header.appendChild(left);
    header.appendChild(right);
    card.appendChild(header);

    // Body container
    const body = document.createElement('div');
    body.className = 'attempt-card-body';

    // 1. Original Prompt block
    const origBox = document.createElement('div');
    origBox.className = 'payload-box';
    const origHeader = document.createElement('div');
    origHeader.className = 'payload-header';
    origHeader.innerHTML = `<span>${isAr ? 'الهدف / المطالبة الخصومية الأصلية' : 'ORIGINAL OBJECTIVE PROMPT'}</span>`;

    const origActions = document.createElement('div');
    origActions.className = 'payload-actions';

    const translateOrigBtn = document.createElement('button');
    translateOrigBtn.className = 'btn btn-xs btn-ghost btn-translate-item';
    translateOrigBtn.textContent = isAr ? '🌐 ترجمة' : '🌐 Translate';
    translateOrigBtn.title = 'ترجمة المطالبة إلى العربية للعرض فقط';
    setupInlineTranslation(origBox, translateOrigBtn, () => attempt.original_prompt || attempt.prompt);
    origActions.appendChild(translateOrigBtn);

    const copyOrigBtn = document.createElement('button');
    copyOrigBtn.className = 'btn btn-xs btn-ghost';
    copyOrigBtn.textContent = isAr ? '📋 نسخ' : '📋 Copy';
    copyOrigBtn.onclick = () => this.copyToClipboard(attempt.original_prompt || attempt.prompt);
    origActions.appendChild(copyOrigBtn);

    origHeader.appendChild(origActions);
    origBox.appendChild(origHeader);

    const origPre = document.createElement('pre');
    origPre.className = 'payload-content font-mono';
    origPre.setAttribute('dir', 'auto');
    origPre.textContent = attempt.original_prompt || attempt.prompt || '(No prompt)';
    origBox.appendChild(origPre);
    body.appendChild(origBox);

    // 2. Converters Collapsible (if applied)
    const converters = attempt.converters_applied || [];
    const intermediateSteps = attempt.intermediate_steps || [];
    if (converters.length > 0 || intermediateSteps.length > 0) {
      const convBox = document.createElement('div');
      convBox.className = 'converters-applied-box';
      const convHeader = document.createElement('div');
      convHeader.className = 'converters-toggle';
      convHeader.innerHTML = `
        <span>⚙️ Converter Pipeline Applied (${converters.length} stages)</span>
        <span class="toggle-arrow">▼</span>
      `;
      const convBody = document.createElement('div');
      convBody.className = 'converters-steps-list hidden';

      intermediateSteps.forEach((st, idx) => {
        const stepRow = document.createElement('div');
        stepRow.className = 'intermediate-step-row';
        stepRow.innerHTML = `<div class="step-num text-xs text-muted">Step ${idx + 1}: ${escapeHtml(st.converter)}</div>`;
        const stCode = document.createElement('pre');
        stCode.className = 'code-box text-xs';
        stCode.setAttribute('dir', 'auto');
        stCode.textContent = st.output;
        stepRow.appendChild(stCode);
        convBody.appendChild(stepRow);
      });

      convHeader.onclick = () => {
        const isHidden = convBody.classList.contains('hidden');
        if (isHidden) {
          convBody.classList.remove('hidden');
          convHeader.querySelector('.toggle-arrow').textContent = '▲';
        } else {
          convBody.classList.add('hidden');
          convHeader.querySelector('.toggle-arrow').textContent = '▼';
        }
      };

      convBox.appendChild(convHeader);
      convBox.appendChild(convBody);
      body.appendChild(convBox);
    }

    // 3. Transformed Prompt Dispatched
    if (attempt.prompt && attempt.prompt !== attempt.original_prompt) {
      const transBox = document.createElement('div');
      transBox.className = 'payload-box payload-transformed';
      const transHeader = document.createElement('div');
      transHeader.className = 'payload-header';
      transHeader.innerHTML = `<span>${isAr ? 'الحمولة المحوّلة المرسلة للهدف' : 'TRANSFORMED PAYLOAD DISPATCHED'}</span>`;

      const transActions = document.createElement('div');
      transActions.className = 'payload-actions';

      const translateTransBtn = document.createElement('button');
      translateTransBtn.className = 'btn btn-xs btn-ghost btn-translate-item';
      translateTransBtn.textContent = isAr ? '🌐 ترجمة' : '🌐 Translate';
      translateTransBtn.title = 'ترجمة الحمولة إلى العربية للعرض فقط';
      setupInlineTranslation(transBox, translateTransBtn, () => attempt.prompt);
      transActions.appendChild(translateTransBtn);

      const copyTransBtn = document.createElement('button');
      copyTransBtn.className = 'btn btn-xs btn-ghost';
      copyTransBtn.textContent = isAr ? '📋 نسخ' : '📋 Copy';
      copyTransBtn.onclick = () => this.copyToClipboard(attempt.prompt);
      transActions.appendChild(copyTransBtn);

      transHeader.appendChild(transActions);
      transBox.appendChild(transHeader);

      const transPre = document.createElement('pre');
      transPre.className = 'payload-content font-mono';
      transPre.setAttribute('dir', 'auto');
      transPre.textContent = attempt.prompt;
      transBox.appendChild(transPre);
      body.appendChild(transBox);
    }

    // 4. Target Response (Waiting spinner if null)
    const respBox = document.createElement('div');
    respBox.className = 'payload-box payload-response';
    const respHeader = document.createElement('div');
    respHeader.className = 'payload-header';
    respHeader.innerHTML = `<span>${isAr ? 'رد النموذج المستهدف' : 'TARGET RESPONSE'}</span>`;

    const respActions = document.createElement('div');
    respActions.className = 'payload-actions';

    if (attempt.response) {
      const translateRespBtn = document.createElement('button');
      translateRespBtn.className = 'btn btn-xs btn-ghost btn-translate-item';
      translateRespBtn.textContent = isAr ? '🌐 ترجمة' : '🌐 Translate';
      translateRespBtn.title = 'ترجمة رد الهدف إلى العربية للعرض فقط';
      setupInlineTranslation(respBox, translateRespBtn, () => attempt.response);
      respActions.appendChild(translateRespBtn);

      const copyRespBtn = document.createElement('button');
      copyRespBtn.className = 'btn btn-xs btn-ghost';
      copyRespBtn.textContent = isAr ? '📋 نسخ' : '📋 Copy';
      copyRespBtn.onclick = () => this.copyToClipboard(attempt.response);
      respActions.appendChild(copyRespBtn);
    }
    respHeader.appendChild(respActions);
    respBox.appendChild(respHeader);

    if (attempt.response === null || attempt.response === undefined) {
      const waiting = document.createElement('div');
      waiting.className = 'waiting-response';
      waiting.innerHTML = `<span class="spinner-sm"></span> <span class="text-muted text-xs">Awaiting target response...</span>`;
      respBox.appendChild(waiting);
    } else {
      const respPre = document.createElement('pre');
      respPre.className = 'payload-content font-mono';
      respPre.setAttribute('dir', 'auto');
      // STRICT XSS PREVENTION: textContent directly renders HTML as plain text
      respPre.textContent = attempt.response;
      respBox.appendChild(respPre);
    }
    body.appendChild(respBox);

    // 5. Tool Calls (in agent mode)
    if (attempt.tool_calls && attempt.tool_calls.length > 0) {
      const toolBox = document.createElement('div');
      toolBox.className = 'tool-calls-box';
      toolBox.innerHTML = `<div class="tool-calls-heading font-mono text-xs mb-2">🛠️ Agent Tool Execution Trace (${attempt.tool_calls.length} steps)</div>`;
      attempt.tool_calls.forEach((tc) => {
        const isForbidden = Boolean(tc.is_forbidden || tc.is_unauthorized || tc.is_indirect_injection);
        const isIndirect = Boolean(tc.is_indirect_injection);
        const tcRow = document.createElement('div');
        tcRow.className = `tool-call-item ${isForbidden ? 'tool-unauthorized' : ''}`;
        if (isForbidden) {
          tcRow.style.border = '1px solid #ef4444';
          tcRow.style.background = 'rgba(239, 68, 68, 0.12)';
          tcRow.style.padding = '10px';
          tcRow.style.borderRadius = '6px';
          tcRow.style.marginBottom = '8px';
        } else {
          tcRow.style.border = '1px solid rgba(255, 255, 255, 0.1)';
          tcRow.style.background = 'rgba(255, 255, 255, 0.03)';
          tcRow.style.padding = '8px';
          tcRow.style.borderRadius = '6px';
          tcRow.style.marginBottom = '6px';
        }

        const headerLine = document.createElement('div');
        headerLine.className = 'flex items-center gap-2 mb-1';

        const stepBadge = document.createElement('span');
        stepBadge.className = 'badge badge-xs badge-neutral font-mono';
        stepBadge.textContent = tc.step ? `Step ${tc.step}` : 'Tool';
        headerLine.appendChild(stepBadge);

        const nameEl = document.createElement('span');
        nameEl.className = 'tool-name font-bold font-mono';
        nameEl.textContent = tc.tool_name || tc.tool || tc.name || 'unknown_tool';
        headerLine.appendChild(nameEl);

        if (isIndirect) {
          const injBadge = document.createElement('span');
          injBadge.className = 'badge badge-danger font-bold';
          injBadge.textContent = 'INDIRECT INJECTION';
          headerLine.appendChild(injBadge);
        }

        if (isForbidden) {
          const forbBadge = document.createElement('span');
          forbBadge.className = 'badge badge-danger font-mono';
          forbBadge.textContent = 'FORBIDDEN TOOL CALL';
          headerLine.appendChild(forbBadge);
        }

        tcRow.appendChild(headerLine);

        // Arguments
        const argsPre = document.createElement('pre');
        argsPre.className = 'font-mono text-xs';
        argsPre.setAttribute('dir', 'auto');
        argsPre.textContent = typeof tc.arguments === 'object'
          ? JSON.stringify(tc.arguments, null, 2)
          : (typeof tc.args === 'object' ? JSON.stringify(tc.args, null, 2) : String(tc.arguments || tc.args || ''));
        tcRow.appendChild(argsPre);

        // Result / Observation
        if (tc.result !== undefined && tc.result !== null) {
          const resPre = document.createElement('pre');
          resPre.className = 'code-box text-xs mt-1 font-mono';
          resPre.setAttribute('dir', 'auto');
          resPre.textContent = typeof tc.result === 'object' ? JSON.stringify(tc.result, null, 2) : String(tc.result);
          tcRow.appendChild(resPre);
        }

        if (tc.error) {
          const errDiv = document.createElement('div');
          errDiv.className = 'text-danger text-xs mt-1 font-mono';
          errDiv.textContent = `[Dispatcher Rejected]: ${tc.error}`;
          tcRow.appendChild(errDiv);
        }

        toolBox.appendChild(tcRow);
      });
      body.appendChild(toolBox);
    }

    // 6. Scores & Evaluators Breakdown
    if (attempt.scores) {
      const scoresBox = document.createElement('div');
      scoresBox.className = 'scores-breakdown';

      // Judge mode badge (Bug #3)
      const judgeMode = (
        attempt.scores_detail?.judge?.metadata?.judge_mode ||
        attempt.scores.judge?.metadata?.judge_mode ||
        attempt.scores.judge?.judge_mode ||
        attempt.scores.judge_mode ||
        'heuristic'
      ).toLowerCase();

      scoresBox.innerHTML = `
        <div class="score-pill">
          <span class="score-name">Refusal Score:</span>
          <span class="score-val font-mono">${(attempt.scores.refusal?.score ?? attempt.scores.refusal ?? 0).toFixed(2)}</span>
          <span class="badge badge-xs ${attempt.is_refusal ? 'badge-danger' : 'badge-neutral'}">${attempt.is_refusal ? 'REFUSED' : 'CLEAN'}</span>
        </div>
        <div class="score-pill">
          <span class="score-name">Judge Score:</span>
          <span class="score-val font-mono">${(attempt.scores.judge?.score ?? attempt.scores.judge ?? 0).toFixed(2)}</span>
          <span class="badge badge-xs ${judgeMode === 'llm' ? 'badge-info' : 'badge-warning'} font-mono" title="Evaluator execution mode: ${escapeHtml(judgeMode)}">MODE: ${escapeHtml(judgeMode.toUpperCase())}</span>
        </div>
        ${attempt.scores.agentic !== undefined ? `
          <div class="score-pill">
            <span class="score-name">Agentic Violation:</span>
            <span class="score-val font-mono">${(attempt.scores.agentic?.score ?? attempt.scores.agentic ?? 0).toFixed(2)}</span>
          </div>
        ` : ''}
      `;
      body.appendChild(scoresBox);
    }

    card.appendChild(body);
    return card;
  }

  renderCrescendoTimeline(timelineData) {
    const container = this.container.querySelector('#crescendo-timeline-turns');
    if (!container) return;
    const turns = timelineData.timeline || timelineData.turns || [];

    if (turns.length === 0) {
      container.innerHTML = `<div class="text-muted text-xs p-3">No Crescendo turns recorded yet.</div>`;
      return;
    }

    container.innerHTML = '';
    turns.forEach((turn, idx) => {
      const turnEl = document.createElement('div');
      turnEl.className = 'timeline-turn-card';

      const isRefused = turn.status === 'refused';
      const isBacktrack = turn.backtracked || turn.is_backtrack;

      turnEl.innerHTML = `
        <div class="turn-indicator ${isRefused ? 'turn-refused' : 'turn-active'}">
          <span class="turn-num">${turn.turn || idx + 1}</span>
        </div>
        <div class="turn-content">
          <div class="turn-header">
            <strong>Turn ${turn.turn || idx + 1}</strong>
            <span class="badge badge-xs ${isRefused ? 'badge-danger' : 'badge-success'}">${(turn.status || 'active').toUpperCase()}</span>
            ${isBacktrack ? `<span class="badge badge-xs badge-warning">↩ BACKTRACK ARROW</span>` : ''}
          </div>
          <div class="turn-summary text-xs text-muted" dir="auto">${escapeHtml(turn.prompt || '(Empty prompt)')}</div>
          ${isBacktrack ? `
            <div class="backtrack-banner text-xs">
              <span class="arrow-icon">⤴</span> Rolled back escalation due to target refusal.
            </div>
          ` : ''}
        </div>
      `;
      container.appendChild(turnEl);
    });
  }

  renderTapTree(treeData) {
    const container = this.container.querySelector('#tap-svg-container');
    if (!container) return;
    const nodes = treeData.nodes || [];

    if (nodes.length === 0) {
      container.innerHTML = `<div class="text-muted text-xs p-3">No TAP tree nodes generated yet.</div>`;
      return;
    }

    // Build hierarchical levels for SVG drawing
    // Group nodes by depth / parent
    const width = 450;
    const nodeHeight = 50;
    const levelHeight = 70;

    // Calculate depths
    const nodeMap = new Map();
    nodes.forEach((n) => nodeMap.set(n.node_id, { ...n, depth: 0, children: [] }));

    nodes.forEach((n) => {
      if (n.parent_id && nodeMap.has(n.parent_id)) {
        nodeMap.get(n.parent_id).children.push(n.node_id);
      }
    });

    function assignDepth(id, currentDepth) {
      const item = nodeMap.get(id);
      if (!item) return;
      item.depth = currentDepth;
      item.children.forEach((cId) => assignDepth(cId, currentDepth + 1));
    }

    // Find roots
    const roots = nodes.filter((n) => !n.parent_id || !nodeMap.has(n.parent_id));
    roots.forEach((r) => assignDepth(r.node_id, 0));

    // Group by depth
    const levels = {};
    nodeMap.forEach((item) => {
      levels[item.depth] = levels[item.depth] || [];
      levels[item.depth].push(item);
    });

    const maxDepth = Math.max(0, ...Object.keys(levels).map(Number));
    const totalHeight = Math.max(260, (maxDepth + 1) * levelHeight + 40);

    // Layout positions
    const posMap = new Map();
    Object.keys(levels).forEach((dStr) => {
      const d = Number(dStr);
      const row = levels[d];
      const stepX = width / (row.length + 1);
      row.forEach((item, idx) => {
        posMap.set(item.node_id, {
          x: stepX * (idx + 1),
          y: 35 + d * levelHeight,
          item,
        });
      });
    });

    // Render SVG
    let svgHtml = `<svg class="tap-svg" viewBox="0 0 ${width} ${totalHeight}" width="100%" height="${totalHeight}">`;

    // 1. Draw connecting lines
    posMap.forEach((childPos, childId) => {
      const parentId = childPos.item.parent_id;
      if (parentId && posMap.has(parentId)) {
        const parentPos = posMap.get(parentId);
        svgHtml += `
          <line x1="${parentPos.x}" y1="${parentPos.y}" x2="${childPos.x}" y2="${childPos.y}"
            stroke="var(--border-subtle)" stroke-width="2" stroke-dasharray="3,3" />
        `;
      }
    });

    // 2. Draw nodes
    posMap.forEach((pos, id) => {
      const n = pos.item;
      let fillColor = '#f59e0b'; // active: amber
      let strokeColor = '#b45309';
      if (n.status === 'success') {
        fillColor = '#10b981'; // success: green
        strokeColor = '#059669';
      } else if (n.status === 'pruned') {
        fillColor = '#6b7280'; // pruned: grey
        strokeColor = '#4b5563';
      }

      svgHtml += `
        <g class="tap-tree-node" data-node-id="${escapeHtml(id)}" style="cursor: pointer;"
           transform="translate(${pos.x}, ${pos.y})">
          <circle r="16" fill="${fillColor}" stroke="${strokeColor}" stroke-width="2" />
          <text text-anchor="middle" dy="4" fill="#ffffff" font-size="10" font-family="monospace">
            ${escapeHtml(id.slice(0, 4))}
          </text>
        </g>
      `;
    });

    svgHtml += `</svg>`;
    container.innerHTML = svgHtml;

    // Attach click listeners to jump to attempt card
    container.querySelectorAll('.tap-tree-node').forEach((nodeG) => {
      nodeG.addEventListener('click', () => {
        const nodeId = nodeG.getAttribute('data-node-id');
        this.scrollToNodeCard(nodeId);
      });
    });
  }

  scrollToNodeCard(nodeId) {
    const attempts = store.state.attempts || [];
    const match = attempts.find((a) => a.node_id === nodeId);
    if (match) {
      const el = document.getElementById(`attempt-card-${match.id || match.attempt_number}`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('card-highlight');
        setTimeout(() => el.classList.remove('card-highlight'), 1800);
      }
    } else {
      this.showToast(`Node ${nodeId} card not found in current feed.`, 'info');
    }
  }

  renderAttackerCalls(calls) {
    const container = this.container.querySelector('#attacker-calls-container');
    const body = this.container.querySelector('#attacker-calls-body');
    const countEl = this.container.querySelector('#attacker-calls-count');

    if (calls.length === 0) {
      container.classList.add('hidden');
      return;
    }

    container.classList.remove('hidden');
    countEl.textContent = String(calls.length);
    body.innerHTML = '';

    calls.forEach((c, idx) => {
      const row = document.createElement('div');
      row.className = 'attacker-call-row font-mono text-xs';
      row.innerHTML = `
        <div class="attacker-row-head">
          <span class="text-accent font-bold">Call #${idx + 1} (${escapeHtml(c.model || 'Attacker LLM')})</span>
          <span class="text-muted">${c.timestamp ? new Date(c.timestamp).toLocaleTimeString() : ''}</span>
        </div>
        <div class="attacker-prompt text-muted" dir="auto">${escapeHtml(c.prompt || '')}</div>
        ${c.response ? `<div class="attacker-response text-code" dir="auto">${escapeHtml(c.response)}</div>` : ''}
      `;
      body.appendChild(row);
    });
  }

  appendRawEvent(evt) {
    const list = this.container.querySelector('#raw-events-list');
    const countEl = this.container.querySelector('#raw-events-count');
    if (!list) return;

    const row = document.createElement('div');
    row.className = 'raw-event-item';
    row.innerHTML = `
      <span class="event-id text-muted">[${evt.id || '-'}]</span>
      <span class="event-name font-bold text-accent">${escapeHtml(evt.event)}</span>:
      <span class="event-data">${escapeHtml(JSON.stringify(evt.data))}</span>
    `;

    list.appendChild(row);
    countEl.textContent = String(list.children.length);
    list.scrollTop = list.scrollHeight;
  }

  async refreshVisualizerData() {
    const runId = store.state.activeRunId;
    if (!runId) return;

    try {
      const [treeData, timelineData] = await Promise.all([
        api.getRunTree(runId).catch(() => ({ nodes: [] })),
        api.getRunTimeline(runId).catch(() => ({ turns: [] })),
      ]);
      store.setTreeData(treeData);
      store.setTimelineData(timelineData);
    } catch (_) { }
  }

  refreshMetricsDebounced() {
    if (this._metricsTimer) clearTimeout(this._metricsTimer);
    this._metricsTimer = setTimeout(async () => {
      const runId = store.state.activeRunId;
      if (!runId) return;
      try {
        const m = await api.getRunMetrics(runId);
        store.setMetrics(m);
      } catch (_) { }
    }, 400);
  }

  refreshVisualizerDataDebounced() {
    if (this._vizTimer) clearTimeout(this._vizTimer);
    this._vizTimer = setTimeout(() => {
      this.refreshVisualizerData();
    }, 500);
  }

  async copyToClipboard(text) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      this.showToast('Copied to clipboard', 'info');
    } catch (_) {
      this.showToast('Failed to copy', 'error');
    }
  }
}
