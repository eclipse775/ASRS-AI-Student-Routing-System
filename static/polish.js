/* Campus Route polish layer: mobile top bar brand and scroll shadow.
   "Mark all as read" lives in app.js (student) and features.js (staff). */
(function () {
  "use strict";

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
