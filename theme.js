(function () {
  // Wrapped in try/catch: a hardened/locked-down browser (some corporate and
  // government builds) throws a SecurityError the moment script touches
  // localStorage. Unguarded, that would abort this head script on every page.
  try {
    var stored = localStorage.getItem('polytechniques_theme');
    if (stored === 'light' || stored === 'dark') {
      document.documentElement.setAttribute('data-theme', stored);
    }
    if (localStorage.getItem('polytechniques_cvd') === '1') document.documentElement.setAttribute('data-cvd', '');
  } catch (e) { /* storage blocked: fall back to the OS colour scheme */ }
})();

function isDarkTheme() {
  var current = document.documentElement.getAttribute('data-theme');
  if (current === 'dark') return true;
  if (current === 'light') return false;
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
}

function updateThemeToggleIcons() {
  var dark = isDarkTheme();
  var btns = document.querySelectorAll('.theme-toggle-btn:not([aria-pressed])');  // the pressed-state ones are nav.js's
  for (var i = 0; i < btns.length; i++) {
    btns[i].textContent = dark ? '☀️' : '🌙';
    btns[i].setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
    btns[i].title = dark ? 'Switch to light theme' : 'Switch to dark theme';
  }
}

function togglePolyTheme() {
  var next = isDarkTheme() ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  try { localStorage.setItem('polytechniques_theme', next); } catch (e) { /* storage blocked: theme won't persist */ }
  updateThemeToggleIcons();
}

function toggleCvdColors() {
  var on = document.documentElement.toggleAttribute('data-cvd');
  try { localStorage.setItem('polytechniques_cvd', on ? '1' : '0'); } catch (e) { /* storage blocked: lasts for this page only */ }
}

document.addEventListener('DOMContentLoaded', updateThemeToggleIcons);
