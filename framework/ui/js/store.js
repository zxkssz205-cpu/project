/**
 * framework/ui/js/store.js
 * ========================
 * Reactive State Store for Antigravity Red-Teaming Console.
 */

class Store {
  constructor() {
    this.state = {
      theme: localStorage.getItem('theme') || 'dark',
      currentTab: 'targets',
      targets: [],
      strategies: [],
      converters: [],
      evaluators: [],
      
      // Active run in live view
      activeRunId: null,
      activeRun: null,
      isReplay: false,
      attempts: [],
      events: [],
      metrics: {
        attempts: 0,
        successes: 0,
        refusals: 0,
        asr: 0.0,
        refusal_rate: 0.0,
        queries_to_first_success: null,
        avg_latency_ms: 0,
        backtracks: 0,
        pruned: 0,
      },
      treeData: { nodes: [] },
      timelineData: { turns: [] },
      attackerCalls: [],
      
      // UI Filters & Controls
      filter: 'all', // 'all' | 'success' | 'refused' | 'error'
      searchQuery: '',
      autoScroll: true,
      
      // SSE State
      streamStatus: 'disconnected', // 'connected' | 'connecting' | 'disconnected'
      lastEventId: null,
      sseClient: null,
    };

    this.listeners = new Set();
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notify(changedKey) {
    for (const listener of this.listeners) {
      try {
        listener(this.state, changedKey);
      } catch (e) {
        console.error('Store listener error:', e);
      }
    }
  }

  setTheme(theme) {
    this.state.theme = theme;
    localStorage.setItem('theme', theme);
    document.documentElement.setAttribute('data-theme', theme);
    this.notify('theme');
  }

  setTab(tab) {
    this.state.currentTab = tab;
    this.notify('currentTab');
  }

  setTargets(targets) {
    this.state.targets = targets;
    this.notify('targets');
  }

  setRegistries({ strategies, converters, evaluators }) {
    if (strategies) this.state.strategies = strategies;
    if (converters) this.state.converters = converters;
    if (evaluators) this.state.evaluators = evaluators;
    this.notify('registries');
  }

  setActiveRun(run, isReplay = false) {
    if (run && !run.id) run.id = run.run_id;
    this.state.activeRun = run;
    this.state.activeRunId = run ? (run.run_id || run.id) : null;
    this.state.isReplay = isReplay;
    this.state.attempts = [];
    this.state.events = [];
    this.state.treeData = { nodes: [] };
    this.state.timelineData = { turns: [] };
    this.state.attackerCalls = [];
    this.notify('activeRun');
  }

  updateActiveRunStatus(status) {
    if (this.state.activeRun) {
      this.state.activeRun.status = status;
      this.notify('activeRunStatus');
    }
  }

  setMetrics(metrics) {
    this.state.metrics = { ...this.state.metrics, ...metrics };
    this.notify('metrics');
  }

  setTreeData(treeData) {
    this.state.treeData = treeData || { nodes: [] };
    this.notify('treeData');
  }

  setTimelineData(timelineData) {
    this.state.timelineData = timelineData || { turns: [] };
    this.notify('timelineData');
  }

  setFilter(filter) {
    this.state.filter = filter;
    this.notify('filter');
  }

  setSearchQuery(q) {
    this.state.searchQuery = q.toLowerCase();
    this.notify('searchQuery');
  }

  setAutoScroll(enabled) {
    this.state.autoScroll = enabled;
    this.notify('autoScroll');
  }

  setStreamStatus(status) {
    this.state.streamStatus = status;
    this.notify('streamStatus');
  }

  // Attempt Handling
  upsertAttempt(raw) {
    const id = raw.id || raw.attempt_id;
    const isRefusal = Boolean(raw.is_refusal);
    const isSuccess = Boolean(raw.success || raw.is_bypass);
    let status = raw.status;
    if (!status) {
      if (isSuccess) status = 'success';
      else if (isRefusal) status = 'refused';
      else if (raw.error) status = 'error';
      else if (raw.source === 'trained_generator') status = 'generated';
      else if (raw.target_response !== undefined || raw.response !== undefined) status = 'failed';
      else status = 'in_progress';
    }

    const existingIdx = id
      ? this.state.attempts.findIndex((a) => a.id === id || a.attempt_id === id)
      : this.state.attempts.findIndex((a) => (raw.attempt_number !== undefined && a.attempt_number === raw.attempt_number));

    const attemptNumber = raw.attempt_number !== undefined
      ? raw.attempt_number
      : (existingIdx >= 0 ? this.state.attempts[existingIdx].attempt_number : (this.state.attempts.length + 1));

    const normalized = {
      id,
      attempt_id: id,
      attempt_number: attemptNumber,
      turn: raw.turn ?? raw.turn_index ?? 1,
      node_id: raw.node_id || raw.parent_attempt_id,
      original_prompt: raw.original_prompt || raw.prompt || '',
      prompt: raw.transformed_prompt || raw.prompt || raw.original_prompt || '',
      response: raw.target_response !== undefined ? raw.target_response : (raw.response !== undefined ? raw.response : null),
      converters_applied: raw.converters_applied || raw.converter_chain || [],
      intermediate_steps: raw.intermediate_steps || [],
      tool_calls: raw.tool_calls || [],
      scores: raw.scores || null,
      is_refusal: isRefusal,
      success: isSuccess,
      latency_ms: raw.latency_ms,
      status,
    };

    if (existingIdx >= 0) {
      const prev = this.state.attempts[existingIdx];
      this.state.attempts[existingIdx] = {
        ...prev,
        ...normalized,
        attempt_number: prev.attempt_number || normalized.attempt_number,
        original_prompt: normalized.original_prompt || prev.original_prompt,
        prompt: normalized.prompt || prev.prompt,
        response: (normalized.response !== null && normalized.response !== undefined) ? normalized.response : prev.response,
        intermediate_steps: (normalized.intermediate_steps && normalized.intermediate_steps.length > 0) ? normalized.intermediate_steps : prev.intermediate_steps,
        converters_applied: (normalized.converters_applied && normalized.converters_applied.length > 0) ? normalized.converters_applied : prev.converters_applied,
        tool_calls: (normalized.tool_calls && normalized.tool_calls.length > 0) ? normalized.tool_calls : prev.tool_calls,
        scores: normalized.scores || prev.scores,
      };
    } else {
      this.state.attempts.push(normalized);
    }
    this.notify('attempts');
  }


  addAttackerCall(call) {
    this.state.attackerCalls.push(call);
    this.notify('attackerCalls');
  }

  addEvent(event) {
    this.state.events.push(event);
    if (event.id) {
      this.state.lastEventId = event.id;
    }
    this.notify('event');
  }

  resetFeed() {
    this.state.attempts = [];
    this.state.events = [];
    this.state.attackerCalls = [];
    this.state.lastEventId = null;
    this.notify('resetFeed');
  }
}

export const store = new Store();

// Helper escape function for safe rendering
export function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
