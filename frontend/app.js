/**
 * Shared frontend API client & auth helpers for TeamFlow.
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
        credentials: 'include',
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

  function setStoredUser(user) {
    try {
      if (user) {
        localStorage.setItem('teamflow_user', JSON.stringify(user));
      } else {
        localStorage.removeItem('teamflow_user');
      }
    } catch (e) {}
  }

  function getStoredUser() {
    try {
      var raw = localStorage.getItem('teamflow_user');
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function _drawUserPill(el, user) {
    if (!el) return;
    if (!user || (!user.name && !user.email)) {
      el.innerHTML =
        '<a href="landing.html" class="inline-flex items-center gap-1.5 text-light-primary hover:underline">' +
        '<span>Sign In</span>' +
        '</a>';
      el.classList.remove('hidden');
      return;
    }

    var avatarHtml = user.picture
      ? '<img src="' + escapeHtml(user.picture) + '" alt="" class="w-5 h-5 rounded-full object-cover border border-light-outline-variant" referrerpolicy="no-referrer">'
      : '';
    var label = escapeHtml(user.name || user.email);
    el.innerHTML =
      '<span class="inline-flex items-center gap-2">' +
        avatarHtml +
        '<span>' + label + '</span>' +
        '<button type="button" data-teamflow-logout="1" class="ml-1 pl-2 border-l border-light-outline-variant text-light-primary hover:underline font-label text-label-sm">Sign out</button>' +
      '</span>';
    el.classList.remove('hidden');

    var logoutBtn = el.querySelector('[data-teamflow-logout="1"]');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', async function () {
        try {
          await apiRequest('/auth/logout', { method: 'POST' });
        } catch (err) {}
        setStoredUser(null);
        global.location.href = 'landing.html';
      });
    }
  }

  async function renderUserPill(elementId) {
    var el = document.getElementById(elementId);
    if (!el) return null;

    var cached = getStoredUser();
    if (cached) {
      _drawUserPill(el, cached);
    }

    try {
      var status = await apiRequest('/auth/status');
      if (status && status.authenticated && status.user) {
        setStoredUser(status.user);
        _drawUserPill(el, status.user);
        return status.user;
      }
      setStoredUser(null);
      _drawUserPill(el, null);
      return null;
    } catch (err) {
      _drawUserPill(el, cached);
      return cached;
    }
  }

  global.TeamFlowAPI = {
    baseUrl: API_BASE,
    getHealth: function () { return apiRequest('/health'); },
    getAuthStatus: function () { return apiRequest('/auth/status'); },
    getCurrentUser: function () { return apiRequest('/auth/me'); },
    loginWithEmail: function (payload) {
      return apiRequest('/auth/login', { method: 'POST', body: JSON.stringify(payload) });
    },
    signupWithEmail: function (payload) {
      return apiRequest('/auth/signup', { method: 'POST', body: JSON.stringify(payload) });
    },
    logout: async function () {
      try {
        await apiRequest('/auth/logout', { method: 'POST' });
      } finally {
        setStoredUser(null);
      }
    },
    startGoogleAuth: function (mode) {
      var url = API_BASE + '/auth/google/login?mode=' + encodeURIComponent(mode || 'login') +
        '&next=' + encodeURIComponent('/userdashboard.html');
      global.location.href = url;
    },
    setStoredUser: setStoredUser,
    getStoredUser: getStoredUser,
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
