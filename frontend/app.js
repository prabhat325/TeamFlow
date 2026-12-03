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
      var host = loc.hostname || '127.0.0.1';
      return (loc.protocol || 'http:') + '//' + host + ':8000';
    }
    return loc.origin;
  }

  var API_BASE = resolveApiBase();

  async function apiRequest(path, options) {
    var extraHeaders = (options && options.headers) ? options.headers : {};
    var opts = Object.assign(
      {
        credentials: 'include'
      },
      options || {},
      {
        headers: Object.assign({ 'Content-Type': 'application/json' }, extraHeaders)
      }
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
      var msg = 'HTTP ' + res.status;
      if (data && data.detail) {
        if (typeof data.detail === 'string') {
          msg = data.detail;
        } else if (Array.isArray(data.detail)) {
          msg = data.detail.map(function (d) {
            return (d && d.msg) ? d.msg : JSON.stringify(d);
          }).join('; ');
        } else {
          msg = JSON.stringify(data.detail);
        }
      }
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

  var _googleAuthVerified = null;

  function isGoogleUser(user) {
    return Boolean(user && user.email && user.provider === 'google');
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
    el.classList.add('inline-flex');

    var logoutBtn = el.querySelector('[data-teamflow-logout="1"]');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', async function () {
        if (global.TeamFlowAPI && typeof global.TeamFlowAPI.logout === 'function') {
          await global.TeamFlowAPI.logout().catch(function () {});
        } else {
          try {
            await apiRequest('/auth/logout', { method: 'POST' });
          } catch (err) {}
          _googleAuthVerified = false;
          setStoredUser(null);
        }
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
        _googleAuthVerified = isGoogleUser(status.user);
        setStoredUser(status.user);
        _drawUserPill(el, status.user);
        return status.user;
      }
      _googleAuthVerified = false;
      setStoredUser(null);
      _drawUserPill(el, null);
      return null;
    } catch (err) {
      _googleAuthVerified = false;
      _drawUserPill(el, cached);
      return cached;
    }
  }

  function buildLandingRedirectUrl(message, nextPath) {
    var msg = message || 'Please sign in with Google to access the Agent Runner.';
    var url = 'landing.html?auth_error=' + encodeURIComponent(msg);
    if (nextPath && nextPath.indexOf('/') === 0 && nextPath.indexOf('//') !== 0) {
      url += '&next=' + encodeURIComponent(nextPath);
    }
    return url;
  }

  async function requireGoogleAuth(options) {
    var opts = options || {};
    var redirectOnFail = opts.redirect !== false;
    var message = opts.message || 'Please sign in with Google to access the Agent Runner.';
    try {
      var status = await apiRequest('/auth/status');
      if (status && status.authenticated && isGoogleUser(status.user)) {
        _googleAuthVerified = true;
        setStoredUser(status.user);
        return status.user;
      }
    } catch (err) {}

    _googleAuthVerified = false;
    setStoredUser(null);
    if (redirectOnFail && global.location) {
      var loc = global.location;
      var currentPath = (loc.pathname || '/ticketandagentrunner.html') + (loc.search || '');
      if (currentPath.indexOf('/') !== 0) currentPath = '/' + currentPath;
      global.location.replace(buildLandingRedirectUrl(message, currentPath));
    }
    return null;
  }

  function installRunnerLinkGuard(options) {
    var opts = options || {};
    if (!global.document || global.document._teamflowRunnerGuardInstalled) return;
    global.document._teamflowRunnerGuardInstalled = true;

    global.document.addEventListener('click', async function (e) {
      var target = e.target && e.target.closest ? e.target.closest('a[href]') : null;
      if (!target) return;
      var href = target.getAttribute('href') || '';
      var isRunner = href.indexOf('ticketandagentrunner.html') !== -1;
      var isCompare = href.indexOf('comparisonmetrics.html') !== -1;
      if (!isRunner && !isCompare) return;
      if (_googleAuthVerified === true) return;

      e.preventDefault();
      if (e.stopPropagation) e.stopPropagation();

      var user = await requireGoogleAuth({ redirect: false });
      if (user) {
        global.location.href = href;
        return;
      }

      var featureName = isCompare ? 'Compare & Metrics' : 'Agent Runner';
      var normalizedNext = href.indexOf('/') === 0 ? href : ('/' + href);
      if (typeof opts.onBlocked === 'function') {
        opts.onBlocked(normalizedNext, featureName);
      } else {
        global.location.href = buildLandingRedirectUrl(
          'Please sign in with Google to access ' + featureName + '.',
          normalizedNext
        );
      }
    }, true);
  }

  global.TeamFlowAPI = {
    baseUrl: API_BASE,
    getHealth: function () { return apiRequest('/health'); },
    getAuthStatus: async function () {
      var status = await apiRequest('/auth/status');
      _googleAuthVerified = Boolean(status && status.authenticated && isGoogleUser(status.user));
      return status;
    },
    getCurrentUser: async function () {
      var res = await apiRequest('/auth/me');
      _googleAuthVerified = Boolean(res && res.authenticated && isGoogleUser(res.user));
      return res;
    },
    loginWithEmail: async function (payload) {
      var res = await apiRequest('/auth/login', { method: 'POST', body: JSON.stringify(payload) });
      _googleAuthVerified = Boolean(res && res.authenticated && isGoogleUser(res.user));
      return res;
    },
    signupWithEmail: async function (payload) {
      var res = await apiRequest('/auth/signup', { method: 'POST', body: JSON.stringify(payload) });
      _googleAuthVerified = Boolean(res && res.authenticated && isGoogleUser(res.user));
      return res;
    },
    logout: async function () {
      try {
        await apiRequest('/auth/logout', { method: 'POST' });
      } finally {
        _googleAuthVerified = false;
        setStoredUser(null);
      }
    },
    startGoogleAuth: function (mode, nextPath) {
      var targetNext = nextPath;
      if (!targetNext) {
        var qNext = getQueryParams().get('next');
        targetNext = (qNext && qNext.indexOf('/') === 0 && qNext.indexOf('//') !== 0)
          ? qNext
          : '/userdashboard.html';
      }
      var url = API_BASE + '/auth/google/login?mode=' + encodeURIComponent(mode || 'login') +
        '&next=' + encodeURIComponent(targetNext);
      global.location.href = url;
    },
    isGoogleUser: isGoogleUser,
    requireGoogleAuth: requireGoogleAuth,
    installRunnerLinkGuard: installRunnerLinkGuard,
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
