/* Campus Route polish layer: "Mark all as read", mobile top bar brand, scroll shadow.
   Loaded after app.js and features.js. It wraps their render functions the same way
   features.js does, so the original files stay untouched. The CSP allows only external
   scripts and no inline styles, so all styling goes through classes and CSSOM. */
(function () {
  "use strict";

  var reduceMotion = function () {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  };
  var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  var MAX_STAGGER = 10;

  /* Double-tick icon for the button. */
  if (typeof ICONS === "object" && !ICONS.checks) {
    ICONS.checks = '<path d="M2 12.5 6.5 17 15 7"/><path d="m11 15.5 1.5 1.5L22 7"/>';
  }

  function plural(n, one, many) { return n === 1 ? one : many; }

  /* ------------------------------------------------------------------
     Student notifications page
     ------------------------------------------------------------------ */
  var baseRenderNotifications = renderNotifications;
  renderNotifications = function (content) {
    baseRenderNotifications(content);
    if (!state.notifications.length) return;
    var head = content.querySelector(".page-head");
    if (!head) return;
    var unread = state.notifications.filter(function (n) { return !n.read_at; }).length;
    head.insertAdjacentHTML("beforeend",
      '<div class="head-actions">' +
        (unread
          ? '<span class="count-chip" role="status">' + unread + " unread</span>" +
            '<button class="btn secondary small mark-all" type="button" data-action="read-all">' +
              ic("checks") + "<span>Mark all as read</span></button>"
          : '<span class="count-chip clear" role="status">' + ic("check") + "All caught up</span>") +
      "</div>");
  };

  var busy = false;

  async function markAllStudent(button) {
    var rows = Array.prototype.slice.call(document.querySelectorAll(".notification:not(.read)"));
    if (busy || !rows.length) return;
    busy = true;
    button.disabled = true;
    button.classList.add("is-loading");
    rows.forEach(function (row, i) {
      row.style.setProperty("--i", String(Math.min(i, MAX_STAGGER)));
      row.classList.add("marking");
    });
    try {
      var settle = reduceMotion() ? 0 : 320 + Math.min(rows.length, MAX_STAGGER) * 60;
      var results = await Promise.all([api("/api/notifications/read-all", "POST", {}), wait(settle)]);
      await refresh();
      var n = results[0] && typeof results[0].updated === "number" ? results[0].updated : rows.length;
      toast(n + " " + plural(n, "notification", "notifications") + " marked as read.");
    } catch (error) {
      rows.forEach(function (row) { row.classList.remove("marking"); });
      button.disabled = false;
      button.classList.remove("is-loading");
      toast(error && error.message ? error.message : "Could not update notifications.");
    } finally {
      busy = false;
    }
  }

  /* ------------------------------------------------------------------
     Staff reminders card (support queue)
     ------------------------------------------------------------------ */
  var baseRenderQueue = renderQueue;
  renderQueue = function (content) {
    baseRenderQueue(content);
    var card = content.querySelector(".staff-notice-card");
    var head = card && card.querySelector(".card-head");
    if (!head) return;
    var count = card.querySelectorAll(".staff-notice").length;
    if (count < 2) return; /* one reminder already has its own "Mark read" */
    var pill = head.querySelector(".pill");
    var wrap = document.createElement("div");
    wrap.className = "head-actions";
    wrap.innerHTML =
      '<button class="btn secondary small mark-all" type="button" data-action="read-all-staff">' +
      ic("checks") + "<span>Mark all as read</span></button>";
    if (pill) wrap.insertBefore(pill, wrap.firstChild);
    head.appendChild(wrap);
  };

  async function markAllStaff(button) {
    var card = button.closest(".staff-notice-card");
    if (busy || !card) return;
    busy = true;
    button.disabled = true;
    button.classList.add("is-loading");
    var count = card.querySelectorAll(".staff-notice").length;
    try {
      var results = await Promise.all([
        api("/api/staff/notifications/read-all", "POST", {}),
        wait(reduceMotion() ? 0 : 120)
      ]);
      card.classList.add("marking");
      await wait(reduceMotion() ? 0 : 420);
      await refresh();
      var n = results[0] && typeof results[0].updated === "number" ? results[0].updated : count;
      toast(n + " " + plural(n, "reminder", "reminders") + " marked as read.");
    } catch (error) {
      card.classList.remove("marking");
      button.disabled = false;
      button.classList.remove("is-loading");
      toast(error && error.message ? error.message : "Could not update reminders.");
    } finally {
      busy = false;
    }
  }

  /* Capture phase: runs before the handlers in app.js / features.js.
     "read" (single) only gets an instant visual cue; the original handler still does the work. */
  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-action]");
    if (!button) return;
    var action = button.dataset.action;
    if (action === "read") {
      var row = button.closest(".notification");
      if (row) row.classList.add("marking");
    } else if (action === "read-all") {
      event.preventDefault();
      markAllStudent(button);
    } else if (action === "read-all-staff") {
      event.preventDefault();
      markAllStaff(button);
    }
  }, true);

  /* ------------------------------------------------------------------
     Mobile: brand in the top bar (the sidebar turns into a bottom tab bar)
     ------------------------------------------------------------------ */
  var baseRenderShell = renderShell;
  renderShell = function () {
    baseRenderShell.apply(this, arguments);
    var left = document.querySelector(".topbar-left");
    if (left && !left.querySelector(".m-brand")) {
      left.insertAdjacentHTML("beforeend",
        '<div class="m-brand"><img src="/logo.svg" alt=""><span>Campus Route</span></div>');
    }
    syncScrolled();
  };

  /* Hairline shadow under the top bar once the page has scrolled. */
  function syncScrolled() {
    document.body.classList.toggle("is-scrolled", (window.scrollY || 0) > 4);
  }
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; syncScrolled(); });
  }, { passive: true });
})();
