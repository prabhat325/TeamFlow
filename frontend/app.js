/**
 * Shared frontend API client & helpers for TeamFlow.
 */
(function (global) {
  function resolveApiBase() {
    try {
      var override = localStorage.getItem('teamflow_api_base');
      if (override) return override.replace(/\/$/, '');
    } catch (e) {}

    var loc = global.location;
    if (!loc || loc.protocol === 'file:') {
      return 'http://127.0.0.1:8000';
    }
    var devPorts = ['5500', '5173', '3000', '4173'];
    if (devPorts.indexOf(String(loc.port)) !== -1) {
      return 'http://127.0.0.1:8000';
    }
    return loc.origin;
  }

  var API_BASE = resolveApiBase();

  async function apiRequest(path, options) {
    var opts = Object.assign(
      {
        headers: { 'Content-Type': 'application/json' }
      },
      options || {}
    );
    var res = await fetch(API_BASE + path, opts);
    var text = await res.text();
    var data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch (e) {
      data = { detail: text };
    }
    if (!res.ok) {
      var msg = (data && data.detail) ? data.detail : ('HTTP ' + res.status);
      throw new Error(msg);
    }
    return data;
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getQueryParams() {
    return new URLSearchParams(global.location.search || '');
  }

  function formatActionStyle(action) {
    var a = String(action || '').toLowerCase();
    if (a.indexOf('approve') === 0) {
      return {
        label: a.toUpperCase(),
        badgeClass: 'bg-success-container text-on-success-container',
        shortLabel: a === 'approve_replacement' ? 'Approve Replacement' : 'Approve Refund'
      };
    }
    if (a === 'escalate_to_human') {
      return {
        label: 'ESCALATE_TO_HUMAN',
        badgeClass: 'bg-warning-container text-on-warning-container',
        shortLabel: 'Escalate'
      };
    }
    if (a === 'deny_request') {
      return {
        label: 'DENY_REQUEST',
        badgeClass: 'bg-light-error-container text-light-on-error-container',
        shortLabel: 'Deny'
      };
    }
    if (a === 'request_more_info') {
      return {
        label: 'REQUEST_MORE_INFO',
        badgeClass: 'bg-info-container text-on-info-container',
        shortLabel: 'More Info'
      };
    }
    return {
      label: a ? a.toUpperCase() : 'QUEUED',
      badgeClass: 'bg-info-container text-on-info-container',
      shortLabel: 'Queued'
    };
  }

  function renderUserPill(elementId) {
    var el = document.getElementById(elementId);
    if (!el) return;
    try {
      var raw = localStorage.getItem('teamflow_user');
      if (!raw) return;
      var user = JSON.parse(raw);
      if (user && (user.name || user.email)) {
        el.textContent = user.name || user.email;
        el.classList.remove('hidden');
      }
    } catch (e) {}
  }

  global.TeamFlowAPI = {
    baseUrl: API_BASE,
    getHealth: function () { return apiRequest('/health'); },
    getWorkflows: function () { return apiRequest('/workflows'); },
    getCases: function () { return apiRequest('/cases'); },
    createCase: function (payload) {
      return apiRequest('/cases', { method: 'POST', body: JSON.stringify(payload) });
    },
    getTraces: function (orderId, limit) {
      var q = [];
      if (orderId) q.push('order_id=' + encodeURIComponent(orderId));
      if (limit) q.push('limit=' + encodeURIComponent(limit));
      return apiRequest('/traces' + (q.length ? '?' + q.join('&') : ''));
    },
    getBenchmark: function () { return apiRequest('/benchmark'); },
    runWorkflow: function (payload) {
      return apiRequest('/run', { method: 'POST', body: JSON.stringify(payload) });
    },
    compareWorkflows: function (payload) {
      return apiRequest('/compare', { method: 'POST', body: JSON.stringify(payload) });
    },
    escapeHtml: escapeHtml,
    getQueryParams: getQueryParams,
    formatActionStyle: formatActionStyle,
    renderUserPill: renderUserPill
  };
})(window);
