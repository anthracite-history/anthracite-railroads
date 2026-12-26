/* Site menu, built into <div id="site-menu"> on every page. */
(function () {
  'use strict';

  var host = document.getElementById('site-menu');
  if (!host) return;

  var COLLIERIES = 'https://anthracite-history.github.io/anthracite-collieries/';
  var ICONS = {
    map: '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',
    about: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    colliery: '<path d="M6 21 12 6l6 15M12 6v15M8.4 15h7.2M4 21h16"/><circle cx="12" cy="4.5" r="1.8"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>'
  };
  var PAGES = [
    { href: 'index.html', label: 'Map', note: 'Explore the railroads', icon: 'map' },
    { href: 'about.html', label: 'About and sources', note: 'How the map was made', icon: 'about' },
    { href: COLLIERIES, label: 'Anthracite Collieries', note: 'The mines these lines served', icon: 'colliery' }
  ];

  function svg(name) {
    return '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + '</svg>';
  }

  var current = (location.pathname.split('/').pop() || 'index.html').toLowerCase();

  host.innerHTML =
    '<button type="button" class="menu-toggle" aria-expanded="false" aria-controls="site-menu-panel" aria-label="Menu">' +
      svg('menu') + '<span class="menu-toggle-text">Menu</span>' +
    '</button>' +
    '<nav class="menu-panel" id="site-menu-panel" aria-label="Pages" hidden><ul>' +
      PAGES.map(function (p) {
        return '<li><a href="' + p.href + '"' + (p.href === current ? ' aria-current="page"' : '') + '>' +
          svg(p.icon) +
          '<span class="menu-text"><span class="menu-label">' + p.label + '</span>' +
          '<span class="menu-note">' + p.note + '</span></span></a></li>';
      }).join('') +
    '</ul></nav>';

  var toggle = host.querySelector('.menu-toggle');
  var panel = host.querySelector('.menu-panel');

  function setOpen(open) {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  }
  toggle.addEventListener('click', function () { setOpen(panel.hidden); });
  document.addEventListener('click', function (e) { if (!host.contains(e.target)) setOpen(false); });
  host.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { setOpen(false); toggle.focus(); }
  });
})();
