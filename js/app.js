/* Anthracite Railroads of Pennsylvania: the map page.
   Reads data/*.json and data/*.geojson (format: DATA-FORMAT.md) and draws them with Leaflet. */
(function () {
  'use strict';

  var COLLIERIES_SITE = 'https://anthracite-history.github.io/anthracite-collieries/';
  var THIS_YEAR = new Date().getFullYear();
  var FIRST_YEAR = 1820;
  var REGION = [[40.45, -77.0], [41.75, -75.3]];

  var KIND_LABEL = {
    main: 'Main line', branch: 'Branch', spur: 'Colliery spur', siding: 'Siding', plane: 'Inclined plane',
    gravity: 'Gravity road', trolley: 'Trolley line',
    station: 'Station', yard: 'Yard', tunnel: 'Tunnel', bridge: 'Bridge or trestle', 'coal-pocket': 'Coal pocket',
    'coaling-tower': 'Coaling tower', roundhouse: 'Roundhouse', junction: 'Junction', wreck: 'Wreck'
  };
  var STATUS_LABEL = {
    active: 'Active', 'out-of-service': 'Out of service', 'rail-trail': 'Rail-trail (you can walk it)',
    abandoned: 'Abandoned', unknown: 'Not yet checked'
  };
  var METHOD_LABEL = {
    'traced-topo': 'Traced from a USGS topographic map', 'traced-mine-map': 'Traced from a mine map',
    'traced-valuation-map': 'Traced from an ICC valuation map', osm: 'From OpenStreetMap, checked against old maps',
    pasda: 'From PASDA / PennDOT rail data', survey: 'From a field survey'
  };
  // weight in pixels, and dash pattern, for each kind of track
  var LINE_STYLE = {
    main: { weight: 4.5 }, branch: { weight: 3.5 }, spur: { weight: 2.5 }, siding: { weight: 2 },
    plane: { weight: 3.5, dash: '3 7' }, gravity: { weight: 3.5, dash: '12 7' }, trolley: { weight: 2.5, dash: '2 6' }
  };

  var $ = function (id) { return document.getElementById(id); };
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function link(url, text) {
    return /^https?:\/\//.test(url || '') ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(text) + '</a>' : esc(text);
  }

  var state = { year: null, off: {}, walk: false };   // year null = all years
  var data = { railroads: {}, groups: {}, sheets: {}, collieries: {} };
  var records = [];       // one per feature: { p, layers, isPoint, shown, rr }
  var byId = {};
  var selected = null;

  // ---------- Map and base maps ----------

  var map = L.map('map', { zoomControl: true, minZoom: 7, maxZoom: 18 });
  map.fitBounds(REGION);
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');

  var satellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 18, attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics'
  });
  var streets = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  });
  // Scanned USGS paper topo maps (sheet dates vary). Detail stops at zoom 15.
  var oldTopo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/USA_Topo_Maps/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 18, maxNativeZoom: 15, opacity: 0.7,
    attribution: 'Scanned USGS topographic maps &copy; 2013 National Geographic Society, i-cubed, via Esri'
  });
  satellite.addTo(map);
  L.control.layers(
    { 'Satellite': satellite, 'Street map': streets },
    { 'Historic USGS topo maps': oldTopo },
    { position: 'topright' }
  ).addTo(map);
  L.control.scale({ position: 'bottomright' }).addTo(map);

  map.createPane('casing').style.zIndex = 395;
  map.createPane('track').style.zIndex = 400;
  map.createPane('hit').style.zIndex = 410;

  // ---------- Who owned it, and is it there, in a given year ----------

  function ownerAt(p, year) {
    var found = null;
    p.owners.forEach(function (o, i) {
      // A later owner whose start year isn't known is only certain for today.
      var from = o.from == null ? (i === 0 ? -Infinity : THIS_YEAR) : o.from;
      var to = o.to == null ? Infinity : o.to;
      if (from <= year && year <= to) found = o;
    });
    return found || longestOwner(p);
  }
  function longestOwner(p) {
    var best = p.owners[0], bestSpan = -1;
    if (p.principal) {       // the railroad the line is best known under, when the data says so
      var named = p.owners.filter(function (o) { return o.railroad === p.principal; })[0];
      if (named) return named;
    }
    p.owners.forEach(function (o) {
      var from = o.from == null ? (p.opened || FIRST_YEAR) : o.from;
      var to = o.to == null ? (p.abandoned || THIS_YEAR) : o.to;
      if (to - from > bestSpan) { best = o; bestSpan = to - from; }
    });
    return best;
  }
  function existsIn(p, year) {
    // Gone today, but the year it went isn't known yet: draw it for every past year, not for today.
    if (p.abandoned == null && year >= THIS_YEAR && (p.status === 'abandoned' || p.status === 'rail-trail')) return p.status === 'rail-trail';
    // Opening year not known: fall back to the earliest year any owner is known to have held it.
    var start = p.opened;
    if (start == null) p.owners.forEach(function (o) { if (o.from != null && (start == null || o.from < start)) start = o.from; });
    return (start == null || start <= year) && (p.abandoned == null || year < p.abandoned);
  }
  function railroadNow(p) {
    return (state.year == null ? longestOwner(p) : ownerAt(p, state.year)).railroad;
  }
  function color(id) { return (data.railroads[id] || data.railroads.unknown).color; }

  // ---------- Drawing ----------

  function addFeature(f, isPoint) {
    var p = f.properties, layers;
    if (isPoint) {
      var ll = [f.geometry.coordinates[1], f.geometry.coordinates[0]];
      layers = [L.circleMarker(ll, { pane: 'hit', radius: 7, weight: 3, fillColor: '#16181b', fillOpacity: 1, bubblingMouseEvents: false })];
    } else {
      var st = LINE_STYLE[p.kind] || LINE_STYLE.branch;
      layers = [
        L.geoJSON(f, { pane: 'casing', interactive: false, style: { color: '#0b0c0d', weight: st.weight + 3, opacity: 0.75, lineCap: 'round' } }),
        L.geoJSON(f, { pane: 'track', interactive: false, style: { weight: st.weight, opacity: 1, dashArray: st.dash || null, lineCap: st.dash ? 'butt' : 'round' } }),
        // wide invisible line on top, so thin track is easy to tap on a phone
        L.geoJSON(f, { pane: 'hit', bubblingMouseEvents: false, style: { color: '#000', weight: 22, opacity: 0 } })
      ];
    }
    var rec = { p: p, layers: layers, isPoint: isPoint, shown: false, rr: 'unknown' };
    var top = layers[layers.length - 1];
    top.on('click', function () { select(rec, false); });
    top.bindTooltip(esc(p.name), { sticky: !isPoint, className: 'rr-label', direction: 'top' });
    records.push(rec);
    byId[p.id] = rec;
  }

  function paint(rec) {
    var c = state.walk ? getComputedStyle(document.documentElement).getPropertyValue('--trail').trim() : color(rec.rr);
    var isSel = rec === selected;
    if (rec.isPoint) {
      rec.layers[0].setStyle({ color: c, radius: isSel ? 10 : 7 });
    } else {
      var st = LINE_STYLE[rec.p.kind] || LINE_STYLE.branch;
      rec.layers[0].setStyle({ color: isSel ? '#ffffff' : '#0b0c0d', weight: st.weight + (isSel ? 6 : 3), opacity: isSel ? 0.95 : 0.75 });
      rec.layers[1].setStyle({ color: c });
    }
  }

  function refresh() {
    var counts = {};
    records.forEach(function (rec) {
      var p = rec.p;
      rec.rr = railroadNow(p);
      var there = state.year == null || existsIn(p, state.year);
      if (there && (!state.walk || p.status === 'rail-trail')) counts[rec.rr] = (counts[rec.rr] || 0) + 1;
      var show = there && !state.off[rec.rr] && (!state.walk || p.status === 'rail-trail');
      if (show !== rec.shown) {
        rec.layers.forEach(function (l) { if (show) l.addTo(map); else map.removeLayer(l); });
        rec.shown = show;
      }
      if (show) paint(rec);
    });
    updateLegend(counts);
  }

  // ---------- Legend ----------

  var legendEl;
  function buildLegend() {
    var ctl = L.control({ position: 'topleft' });
    ctl.onAdd = function () {
      var el = L.DomUtil.create('details', 'legend');
      el.open = !window.matchMedia('(max-width: 720px)').matches;
      var html = '<summary>Railroads</summary><div class="legend-body">' +
        '<div class="legend-tools"><button type="button" class="link-btn" data-all="on">Show all</button>' +
        '<button type="button" class="link-btn" data-all="off">Hide all</button></div>';
      Object.keys(data.groups).forEach(function (g) {
        var ids = Object.keys(data.railroads).filter(function (id) { return data.railroads[id].group === g; });
        if (!ids.length) return;
        html += '<p class="legend-heading">' + esc(data.groups[g]) + '</p>';
        ids.forEach(function (id) {
          var r = data.railroads[id];
          html += '<label class="legend-row" data-rr="' + esc(id) + '" title="' + esc(r.name) + '">' +
            '<input type="checkbox" checked><span class="swatch" style="background:' + esc(r.color) + '"></span>' +
            '<span class="label">' + esc(r.short) + '</span><span class="count">0</span></label>';
        });
      });
      html += '<p class="legend-heading">Show only</p>' +
        '<label class="legend-row walk"><input type="checkbox" id="walk-only"><span class="swatch"></span>' +
        '<span class="label">Where I can walk it today</span><span class="count" id="walk-count">0</span></label>' +
        '<p class="legend-heading"><label for="topo-opacity">Historic topo map strength</label></p>' +
        '<input type="range" class="legend-range" id="topo-opacity" min="20" max="100" step="5" value="70">' +
        '<ul class="legend-key" aria-label="Line styles">' +
        keyRow(null, 'Main line, branch, spur (by thickness)') + keyRow('12 7', 'Gravity road') +
        keyRow('3 7', 'Inclined plane') + keyRow('2 6', 'Trolley line') + '</ul></div>';
      el.innerHTML = html;
      L.DomEvent.disableClickPropagation(el);
      L.DomEvent.disableScrollPropagation(el);
      legendEl = el;
      return el;
    };
    ctl.addTo(map);

    legendEl.addEventListener('change', function (e) {
      var row = e.target.closest('[data-rr]');
      if (row) { state.off[row.getAttribute('data-rr')] = !e.target.checked; refresh(); }
      else if (e.target.id === 'walk-only') { state.walk = e.target.checked; refresh(); }
    });
    legendEl.addEventListener('input', function (e) {
      if (e.target.id === 'topo-opacity') oldTopo.setOpacity(e.target.value / 100);
    });
    legendEl.addEventListener('click', function (e) {
      var mode = e.target.getAttribute && e.target.getAttribute('data-all');
      if (!mode) return;
      Object.keys(data.railroads).forEach(function (id) { state.off[id] = mode === 'off'; });
      legendEl.querySelectorAll('[data-rr] input').forEach(function (i) { i.checked = mode === 'on'; });
      refresh();
    });
  }
  function keyRow(dash, text) {
    return '<li><svg width="26" height="6" aria-hidden="true"><path d="M1 3H25" stroke="currentColor" stroke-width="3"' +
      (dash ? ' stroke-dasharray="' + dash + '"' : ' stroke-linecap="round"') + '/></svg>' + esc(text) + '</li>';
  }
  function updateLegend(counts) {
    if (!legendEl) return;
    legendEl.querySelectorAll('[data-rr]').forEach(function (row) {
      var id = row.getAttribute('data-rr'), n = counts[id] || 0;
      row.querySelector('.count').textContent = n;
      row.classList.toggle('is-off', !!state.off[id]);
      row.classList.toggle('is-empty', n === 0);
    });
    $('walk-count').textContent = records.filter(function (r) {
      return r.p.status === 'rail-trail' && (state.year == null || existsIn(r.p, state.year));
    }).length;
  }

  // ---------- Year slider ----------

  var yearInput = $('year'), yearOut = $('year-out'), allYears = $('all-years');
  yearInput.min = FIRST_YEAR;
  yearInput.max = THIS_YEAR;
  yearInput.value = THIS_YEAR;
  function readYear() {
    state.year = allYears.checked ? null : Number(yearInput.value);
    yearInput.disabled = allYears.checked;
    yearOut.textContent = state.year == null ? 'All' : (state.year === THIS_YEAR ? 'Today' : state.year);
    yearInput.setAttribute('aria-valuetext', state.year === THIS_YEAR ? 'Today' : String(yearInput.value));
    refresh();
    if (selected) showPanel(selected);
  }
  yearInput.addEventListener('input', readYear);
  allYears.addEventListener('change', readYear);
  $('yearbar').addEventListener('submit', function (e) { e.preventDefault(); });

  // ---------- Detail panel ----------

  var panel = $('panel');
  function years(from, to, open) {
    if (from == null && to == null) return 'Years not known';
    return (from == null ? '?' : from) + '–' + (to == null ? (open ? 'today' : '?') : to);
  }
  function showPanel(rec) {
    var p = rec.p;
    var rrId = railroadNow(p), rr = data.railroads[rrId] || data.railroads.unknown;
    $('panel-tag').textContent = (KIND_LABEL[p.kind] || p.kind) + ' · ' + (p.field === 'Outlet' ? 'Outlet to market' : p.field + ' Field');
    $('panel-tag').style.setProperty('--line-color', rr.color);
    $('panel-name').textContent = p.name;

    var facts = [[state.year == null ? 'Railroad' : 'Railroad in ' + state.year, rr.name]];
    facts.push(['Opened', p.opened == null ? 'Not known yet' : p.opened]);
    if (p.abandoned != null) facts.push(['Abandoned', p.abandoned]);
    else if (p.status === 'abandoned') facts.push(['Abandoned', 'Year not known yet']);
    facts.push(['Today', STATUS_LABEL[p.status] || p.status]);
    if (p.trail && p.trail.name) facts.push(['Trail', link(p.trail.url, p.trail.name), true]);
    if (p.gauge_in != null) facts.push(['Gauge', gauge(p.gauge_in) + ' (narrower or wider than standard)']);
    if (p.towns && p.towns.length) facts.push(['Towns', p.towns.join(', ')]);
    if (p.on_line && byId[p.on_line]) facts.push(['On line', '<a href="#' + esc(p.on_line) + '">' + esc(byId[p.on_line].p.name) + '</a>', true]);
    var here = records.filter(function (r) { return r.isPoint && r.p.on_line === p.id; });
    if (here.length) facts.push(['On this line', here.map(function (r) { return '<a href="#' + esc(r.p.id) + '">' + esc(r.p.name) + '</a>'; }).join(', '), true]);
    $('panel-facts').innerHTML = facts.map(function (r) {
      return '<dt>' + esc(r[0]) + '</dt><dd>' + (r[2] ? r[1] : esc(r[1])) + '</dd>';
    }).join('');

    $('panel-history').textContent = p.history;

    $('panel-owners').innerHTML = p.owners.map(function (o, i) {
      var r = data.railroads[o.railroad] || data.railroads.unknown;
      var last = i === p.owners.length - 1;
      return '<li><span class="dot" style="background:' + esc(r.color) + '"></span>' +
        '<span class="years">' + esc(years(o.from, o.to, last && p.abandoned == null && (p.status === 'active' || p.status === 'out-of-service'))) + '</span>' +
        '<span>' + esc(r.name) + (o.note ? '<span class="note">' + esc(o.note) + '</span>' : '') + '</span></li>';
    }).join('');

    var served = (p.collieries || []).filter(function (id) { return data.collieries[id]; });
    $('panel-collieries-wrap').hidden = !served.length;
    $('panel-collieries').innerHTML = served.map(function (id) {
      return '<li>' + link(COLLIERIES_SITE + '#' + encodeURIComponent(id), data.collieries[id].name) + '</li>';
    }).join('');

    var loc = p.located, sheet = data.sheets[loc.sheet];
    var where = METHOD_LABEL[loc.method] || loc.method;
    if (sheet) where += ': ' + sheet.title + (sheet.year ? ', ' + (sheet.year_approx ? 'about ' : '') + sheet.year : '') +
      (sheet.scale ? ', 1:' + sheet.scale.toLocaleString('en-US') : '');
    var checked = (loc.checked || []).map(function (id) { return data.sheets[id]; }).filter(Boolean).map(function (s) {
      return s.title + ', ' + s.year;
    });
    if (checked.length) where += '. Checked against: ' + checked.join('; ');
    $('panel-located').innerHTML = esc(where) + '. Estimated to be within about <strong>' + esc(loc.accuracy_m) +
      ' m (' + Math.round(loc.accuracy_m * 3.28084 / 10) * 10 + ' ft)</strong> of the true position.' +
      (loc.note ? ' ' + esc(loc.note) : '');

    $('panel-sources').innerHTML = p.sources.map(function (s) {
      return '<li>' + link(s.url, s.title) + '</li>';
    }).join('');
  }
  function gauge(inches) {
    var ft = Math.floor(inches / 12), rest = +(inches - ft * 12).toFixed(2);
    return ft + ' ft' + (rest ? ' ' + rest + ' in' : '');
  }

  function select(rec, zoom) {
    var old = selected;
    selected = rec;
    if (old && old.shown) paint(old);
    if (!rec.shown) {           // hidden by the legend, the year or the walk filter: show it again
      state.off[rec.rr] = false;
      if (state.walk && rec.p.status !== 'rail-trail') { state.walk = false; $('walk-only').checked = false; }
      if (state.year != null && !existsIn(rec.p, state.year)) { allYears.checked = true; readYear(); }
      var box = legendEl.querySelector('[data-rr="' + rec.rr + '"] input');
      if (box) box.checked = true;
      refresh();
    } else paint(rec);
    showPanel(rec);
    panel.classList.add('open');
    panel.setAttribute('aria-hidden', 'false');
    document.body.classList.add('panel-open');
    panel.scrollTop = 0;
    if (location.hash !== '#' + rec.p.id) history.pushState(null, '', '#' + rec.p.id);
    if (zoom) {
      if (rec.isPoint) map.setView(rec.layers[0].getLatLng(), Math.max(map.getZoom(), 15));
      else {
        // keep the line clear of the side panel (desktop) or the bottom sheet (phone)
        var phone = window.matchMedia('(max-width: 720px)').matches;
        map.fitBounds(rec.layers[0].getBounds(), {
          paddingTopLeft: [!phone && legendEl.open ? legendEl.offsetWidth + 40 : 60, 60],
          paddingBottomRight: phone ? [60, panel.offsetHeight + 40] : [panel.offsetWidth + 60, 90],
          maxZoom: 16
        });
      }
      panel.focus({ preventScroll: true });
    }
  }
  function closePanel() {
    var old = selected;
    selected = null;
    if (old && old.shown) paint(old);
    panel.classList.remove('open');
    panel.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('panel-open');
    if (location.hash) history.pushState(null, '', location.pathname + location.search);
  }
  panel.querySelector('.panel-close').addEventListener('click', closePanel);
  map.on('click', closePanel);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && selected && !searchOpen()) closePanel();
  });
  $('copy-link').addEventListener('click', function () {
    var btn = this;
    var done = function (ok) {
      btn.textContent = ok ? 'Link copied' : 'Copy the address from the bar above';
      setTimeout(function () { btn.textContent = 'Copy link to this'; }, 2500);
    };
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () { done(true); }, function () { done(false); });
    else done(false);
  });

  function route() {
    var id = decodeURIComponent(location.hash.replace(/^#/, ''));
    if (id && byId[id]) select(byId[id], true);
    else if (!id && selected) closePanel();
  }
  window.addEventListener('hashchange', route);
  window.addEventListener('popstate', route);

  // ---------- Search: stations, lines, towns, collieries ----------

  var input = $('search-input'), results = $('search-results');
  var index = [], hits = [], active = -1;
  function searchOpen() { return !results.hidden; }

  function buildIndex() {
    var towns = {};
    records.forEach(function (rec) {
      var p = rec.p;
      index.push({ text: p.name, meta: KIND_LABEL[p.kind] || p.kind, color: color(longestOwner(p).railroad), go: function () { select(rec, true); } });
      (p.towns || []).forEach(function (t) { (towns[t] = towns[t] || []).push(rec); });
    });
    Object.keys(towns).forEach(function (t) {
      index.push({ text: t, meta: 'Town', color: null, go: function () { fitRecords(towns[t]); } });
    });
    Object.keys(data.collieries).forEach(function (id) {
      var c = data.collieries[id];
      var served = records.filter(function (r) { return (r.p.collieries || []).indexOf(id) !== -1; });
      index.push({
        text: c.name, meta: served.length ? 'Colliery · ' + served.length + (served.length === 1 ? ' line' : ' lines') : 'Colliery',
        color: null,
        go: function () {
          if (served.length === 1) select(served[0], true);
          else if (served.length) fitRecords(served);
          else map.setView([c.lat, c.lon], 15);
        }
      });
    });
  }
  function fitRecords(list) {
    var b = L.latLngBounds([]);
    list.forEach(function (r) { b.extend(r.isPoint ? r.layers[0].getLatLng() : r.layers[0].getBounds()); });
    if (b.isValid()) map.fitBounds(b, { padding: [60, 60], maxZoom: 15 });
  }
  function runSearch() {
    var q = input.value.trim().toLowerCase();
    if (!q) { hideResults(); return; }
    hits = index.filter(function (it) { return it.text.toLowerCase().indexOf(q) !== -1; })
      .sort(function (a, b) {
        return (a.text.toLowerCase().indexOf(q) === 0 ? 0 : 1) - (b.text.toLowerCase().indexOf(q) === 0 ? 0 : 1) || a.text.localeCompare(b.text);
      }).slice(0, 12);
    active = -1;
    results.innerHTML = hits.length ? hits.map(function (it, i) {
      return '<li role="option" id="hit-' + i + '" data-i="' + i + '" aria-selected="false">' +
        '<span class="dot" style="background:' + (it.color ? esc(it.color) : 'transparent') + '"></span>' +
        '<span class="name">' + esc(it.text) + '</span><span class="meta">' + esc(it.meta) + '</span></li>';
    }).join('') : '<li class="empty" role="option" aria-disabled="true">Nothing by that name yet</li>';
    results.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  }
  function hideResults() {
    results.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  }
  function setActive(i) {
    if (!hits.length) return;
    active = (i + hits.length) % hits.length;
    results.querySelectorAll('li').forEach(function (li, n) { li.setAttribute('aria-selected', String(n === active)); });
    input.setAttribute('aria-activedescendant', 'hit-' + active);
    $('hit-' + active).scrollIntoView({ block: 'nearest' });
  }
  function choose(i) {
    var it = hits[i];
    if (!it) return;
    hideResults();
    input.value = it.text;
    it.go();
  }
  input.addEventListener('input', runSearch);
  input.addEventListener('focus', function () { if (input.value.trim()) runSearch(); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (!searchOpen()) runSearch(); setActive(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
    else if (e.key === 'Enter') { e.preventDefault(); choose(active < 0 ? 0 : active); }
    else if (e.key === 'Escape') { hideResults(); }
  });
  results.addEventListener('mousedown', function (e) { e.preventDefault(); });  // keep focus in the box
  results.addEventListener('click', function (e) {
    var li = e.target.closest('[data-i]');
    if (li) choose(Number(li.getAttribute('data-i')));
  });
  document.addEventListener('click', function (e) { if (!e.target.closest('.search')) hideResults(); });

  // ---------- Load ----------

  function get(path) {
    return fetch(path).then(function (r) {
      if (!r.ok) throw new Error(path + ' (' + r.status + ')');
      return r.json();
    });
  }
  Promise.all([
    get('data/railroads.json'), get('data/sheets.json'), get('data/collieries-index.json'),
    get('data/lines.geojson'), get('data/points.geojson')
  ]).then(function (d) {
    data.railroads = d[0].railroads;
    data.groups = d[0].groups;
    data.sheets = d[1].sheets;
    data.collieries = d[2].collieries;
    d[3].features.forEach(function (f) { addFeature(f, false); });
    d[4].features.forEach(function (f) { addFeature(f, true); });
    buildLegend();
    buildIndex();
    refresh();
    route();
  }).catch(function (err) {
    var s = $('status');
    s.textContent = 'The map data could not be loaded: ' + err.message;
    s.hidden = false;
  });
})();
