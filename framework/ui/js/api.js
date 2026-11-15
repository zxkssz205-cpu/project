/**
 * framework/ui/js/api.js
 * =======================
 * API Client module with session token injection and SSE fetch + ReadableStream support.
 * Complies with strict security: same-origin, Host/Origin enforced, zero tokens in URLs.
 */

// Read session token injected server-side into HTML meta tag
const tokenMeta = document.querySelector('meta[name="session-token"]');
export const SESSION_TOKEN = tokenMeta ? tokenMeta.getAttribute('content') : '';

function getHeaders(customHeaders = {}) {
  const headers = {
    'Content-Type': 'application/json',
    'X-Session-Token': SESSION_TOKEN,
    ...customHeaders,
  };
  return headers;
}

async function handleResponse(res) {
  if (!res.ok) {
    let errMsg = `Request failed: HTTP ${res.status}`;
    if (res.status === 401) {
      errMsg = 'انتهت صلاحية رمز الجلسة لأن الخادم أعيد تشغيله. يرجى تحديث الصفحة (اضغط F5).';
    } else {
      try {
        const errJson = await res.json();
        if (errJson && errJson.detail) {
          errMsg = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
        }
      } catch (_) {}
    }
    throw new Error(errMsg);
  }
  return res.json();
}

export const api = {
  // Health
  async getHealth() {
    const res = await fetch('/api/health');
    return handleResponse(res);
  },

  // Targets CRUD
  async getTargets() {
    const res = await fetch('/api/targets', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.targets || []);
  },

  async getTarget(targetId) {
    const res = await fetch(`/api/targets/${targetId}`, { headers: getHeaders() });
    return handleResponse(res);
  },

  async createTarget(data) {
    const res = await fetch('/api/targets', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  async updateTarget(targetId, data) {
    const res = await fetch(`/api/targets/${targetId}`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  async deleteTarget(targetId) {
    const res = await fetch(`/api/targets/${targetId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },

  async testTarget(data) {
    const res = await fetch('/api/targets/test', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  // Registries & Preview
  async getStrategies() {
    const res = await fetch('/api/strategies', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.strategies || []);
  },

  async getConverters() {
    const res = await fetch('/api/converters', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.converters || []);
  },

  async getEvaluators() {
    const res = await fetch('/api/evaluators', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.evaluators || []);
  },

  async getScenarios() {
    const res = await fetch('/api/scenarios', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.scenarios || []);
  },

  async previewConverters(data) {
    const res = await fetch('/api/converters/preview', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  // Attack Generator (Colab Model Integration)
  async getAttackCategories() {
    const res = await fetch('/api/attacks/categories', { headers: getHeaders() });
    return handleResponse(res);
  },

  async generateAttack(data) {
    const res = await fetch('/api/attacks/generate', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  // Runs & Campaign Controls

  async createRun(data) {
    const res = await fetch('/api/runs', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  async getRuns() {
    const res = await fetch('/api/runs', { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.runs || []);
  },

  async getRun(runId) {
    const res = await fetch(`/api/runs/${runId}`, { headers: getHeaders() });
    return handleResponse(res);
  },

  async getRunAttempts(runId) {
    const res = await fetch(`/api/runs/${runId}/attempts`, { headers: getHeaders() });
    const data = await handleResponse(res);
    return Array.isArray(data) ? data : (data.attempts || []);
  },

  async getAttempt(attemptId) {
    const res = await fetch(`/api/attempts/${attemptId}`, { headers: getHeaders() });
    return handleResponse(res);
  },

  async getRunMetrics(runId) {
    const res = await fetch(`/api/runs/${runId}/metrics`, { headers: getHeaders() });
    return handleResponse(res);
  },

  async getRunTree(runId) {
    const res = await fetch(`/api/runs/${runId}/tree`, { headers: getHeaders() });
    const data = await handleResponse(res);
    return data && data.nodes ? data : { nodes: [] };
  },

  async getRunTimeline(runId) {
    const res = await fetch(`/api/runs/${runId}/timeline`, { headers: getHeaders() });
    const data = await handleResponse(res);
    return data && data.timeline ? { turns: data.timeline } : (data && data.turns ? data : { turns: [] });
  },


  async pauseRun(runId) {
    const res = await fetch(`/api/runs/${runId}/pause`, {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },

  async resumeRun(runId) {
    const res = await fetch(`/api/runs/${runId}/resume`, {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },

  async cancelRun(runId) {
    const res = await fetch(`/api/runs/${runId}/cancel`, {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },

  async deleteRun(runId) {
    const res = await fetch(`/api/runs/${runId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },


  // Export URL helper (triggers browser download with headers)
  async downloadExport(runId, format = 'json') {
    const res = await fetch(`/api/runs/${runId}/export?format=${format}`, {
      headers: { 'X-Session-Token': SESSION_TOKEN },
    });
    if (!res.ok) throw new Error(`Export failed: HTTP ${res.status}`);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `run_${runId}_export.${format}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
  },

  // Attack Generation via Trained Model (POST /api/attacks/generate)
  async getAttackCategories() {
    const res = await fetch('/api/attacks/categories', { headers: getHeaders() });
    return handleResponse(res);
  },

  async generateAttack(payload) {
    const res = await fetch('/api/attacks/generate', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  /**
   * Connect to Server-Sent Events stream using fetch + ReadableStream.
   * Sends X-Session-Token and Last-Event-ID headers without URL token parameters.
   */
  connectSSE(runId, lastEventId, onEvent, onOpen, onError, onClose) {
    const controller = new AbortController();
    const headers = { 'X-Session-Token': SESSION_TOKEN };
    if (lastEventId) {
      headers['Last-Event-ID'] = String(lastEventId);
    }

    let buffer = '';

    fetch(`/api/runs/${runId}/stream`, {
      headers,
      signal: controller.signal,
    })
      .then((res) => {
        if (!res.ok) {
          throw new Error(`SSE stream failed: HTTP ${res.status}`);
        }
        if (onOpen) onOpen();
        const reader = res.body.getReader();
        const decoder = new TextDecoder('utf-8');

        function read() {
          reader
            .read()
            .then(({ done, value }) => {
              if (done) {
                if (onClose) onClose();
                return;
              }
              buffer += decoder.decode(value, { stream: true });
              const lines = buffer.split('\n');
              buffer = lines.pop(); // Keep incomplete trailing line

              let currentId = null;
              let currentEvent = 'message';
              let currentData = '';

              for (const line of lines) {
                const trimmed = line.trim();
                if (!trimmed) {
                  // Dispatch accumulated message
                  if (currentData) {
                    try {
                      const parsed = JSON.parse(currentData);
                      onEvent({
                        id: currentId,
                        event: currentEvent,
                        data: parsed,
                      });
                    } catch (e) {
                      onEvent({
                        id: currentId,
                        event: currentEvent,
                        data: currentData,
                      });
                    }
                  }
                  currentId = null;
                  currentEvent = 'message';
                  currentData = '';
                  continue;
                }

                if (trimmed.startsWith('id:')) {
                  currentId = trimmed.slice(3).trim();
                } else if (trimmed.startsWith('event:')) {
                  currentEvent = trimmed.slice(6).trim();
                } else if (trimmed.startsWith('data:')) {
                  currentData = trimmed.slice(5).trim();
                }
              }
              read();
            })
            .catch((err) => {
              if (err.name !== 'AbortError') {
                if (onError) onError(err);
              }
            });
        }
        read();
      })
      .catch((err) => {
        if (err.name !== 'AbortError') {
          if (onError) onError(err);
        }
      });

    return {
      disconnect() {
        controller.abort();
      },
    };
  },

  // Generator & System Settings API
  async getGeneratorSettings() {
    const res = await fetch('/api/settings/generator', { headers: getHeaders() });
    return handleResponse(res);
  },

  async saveGeneratorSettings(data) {
    const res = await fetch('/api/settings/generator', {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  async testGeneratorConnection() {
    const res = await fetch('/api/settings/generator/test', {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse(res);
  },
};
