/* Picks up the theme and text size chosen on the Anthracite Collieries site (both sites share
   one address on GitHub Pages, so they share saved settings). Falls back to dark. Runs in <head>. */
(function () {
  'use strict';
  var s = {};
  try { s = JSON.parse(localStorage.getItem('collieries:settings')) || {}; } catch (e) { /* storage blocked */ }
  var theme = s.theme;
  if (theme === 'auto') theme = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  if (theme !== 'light' && theme !== 'mine') theme = 'dark';
  var root = document.documentElement;
  root.setAttribute('data-theme', theme);
  if (s.textSize === 'large' || s.textSize === 'xlarge') root.setAttribute('data-text-size', s.textSize);
})();
