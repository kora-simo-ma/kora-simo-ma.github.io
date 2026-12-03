/* Kora v15: small progressive-enhancement script. Every page works without it
   (content and links are real HTML); this only adds filters, tabs, favorites. */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };

  // clock in header
  var clk = $('#clk');
  if (clk) {
    var tick = function () {
      var d = new Date(), p = function (n) { return ('0' + n).slice(-2); };
      clk.textContent = p(d.getHours()) + ':' + p(d.getMinutes()) + ' بتوقيتك';
    };
    tick(); setInterval(tick, 15000);
  }

  // match list: status chips + league select
  var box = $('.matches[data-filter]');
  if (box) {
    var rows = $$('.m', box), heads = $$('.sub', box), empty = $('.empty', box);
    var st = { f: 'all', l: '' };
    var apply = function () {
      var shown = 0;
      rows.forEach(function (m) {
        var ok = (st.f === 'all' || m.getAttribute('data-s') === st.f) && (!st.l || m.getAttribute('data-k') === st.l);
        m.style.display = ok ? '' : 'none'; if (ok) shown++;
      });
      heads.forEach(function (h) {
        var any = rows.some(function (m) { return m.getAttribute('data-k') === h.getAttribute('data-k') && m.style.display !== 'none'; });
        h.style.display = any ? '' : 'none';
      });
      if (empty) empty.hidden = shown > 0;
    };
    var chips = $('#st', box);
    if (chips) chips.addEventListener('click', function (e) {
      var t = e.target.closest('span'); if (!t) return;
      $$('span', chips).forEach(function (x) { x.classList.remove('on'); });
      t.classList.add('on'); st.f = t.getAttribute('data-f'); apply();
    });
    var sel = $('#lg', box);
    if (sel) sel.addEventListener('change', function () { st.l = this.value; apply(); });
    // whole row opens the match page
    rows.forEach(function (r) {
      r.style.cursor = 'pointer';
      r.addEventListener('click', function (e) {
        if (e.target.closest('a')) return;
        var a = $('a.ml', r); if (a) location.href = a.href;
      });
    });
  }

  // news category tabs
  var nt = $('#nt');
  if (nt) nt.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    $$('button', nt).forEach(function (x) { x.classList.toggle('on', x === b); });
    var c = b.getAttribute('data-c');
    $$('#nl .it,.lead').forEach(function (a) {
      var tg = $('.tag', a).textContent;
      a.style.display = (!c || tg === c) ? '' : 'none';
    });
  });


  // tennis + photo tabs
  var tt = $('#tt');
  if (tt) tt.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    $$('button', tt).forEach(function (x) { x.classList.toggle('on', x === b); });
    $$('.tpn').forEach(function (p) { p.hidden = p.getAttribute('data-p') !== b.getAttribute('data-p'); });
  });
  var pt = $('#pt');
  if (pt) pt.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    $$('button', pt).forEach(function (x) { x.classList.toggle('on', x === b); });
    var c = b.getAttribute('data-c');
    $$('#pg a').forEach(function (a) { a.style.display = (!c || a.getAttribute('data-cat') === c) ? '' : 'none'; });
  });

  // standings tabs
  var lt = $('#lt');
  if (lt) lt.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    $$('button', lt).forEach(function (x) { x.classList.toggle('on', x === b); });
    $$('table.st').forEach(function (t) { t.parentNode.hidden = t.getAttribute('data-i') !== b.getAttribute('data-i'); });
    lt.scrollTo({ left: b.offsetLeft + b.offsetWidth / 2 - lt.clientWidth / 2, behavior: 'smooth' });
  });

  // team search (teams page + favorites page)
  function norm(x) {
    return (x || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[^a-z0-9\u0600-\u06FF ]/g, '').replace(/\s+/g, ' ').trim();
  }
  function filt(inp, root, msg) {
    var q = norm(inp.value), any = false;
    $$('.tg', root).forEach(function (g) {
      var n = 0;
      $$('[data-k]', g).forEach(function (x) {
        var ok = !q || x.getAttribute('data-k').indexOf(q) > -1;
        x.style.display = ok ? '' : 'none'; if (ok) n++;
      });
      g.style.display = n ? '' : 'none'; if (n) any = true;
    });
    msg.hidden = any;
    var nb = $('#tm-nat'); if (nb && inp.id === 'tm-q') nb.style.display = q ? 'none' : '';
  }
  [['tm-q', 'tm-body', 'tm-no'], ['fv-q', 'fv-body', 'fv-no']].forEach(function (a) {
    var i = document.getElementById(a[0]), r = document.getElementById(a[1]), m = document.getElementById(a[2]);
    if (!i || !r || !m) return;
    i.addEventListener('input', function () { filt(i, r, m); });
    i.addEventListener('search', function () { filt(i, r, m); });
  });

  // favorites (stored on the visitor's device only)
  var fb = document.getElementById('fv-body');
  if (fb) {
    var K = 'kora_fav', s;
    try { s = JSON.parse(localStorage.getItem(K) || '[]'); if (!Array.isArray(s)) s = []; } catch (e) { s = []; }
    var info = {};
    $$('.fav', fb).forEach(function (f) {
      var b = $('button', f), a = $('a', f), im = $('img', f);
      info[b.dataset.t] = { href: a ? a.getAttribute('href') : '', src: im ? im.getAttribute('src') : '' };
    });
    var esc = function (t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); };
    var render = function () {
      $$('button', fb).forEach(function (b) {
        var on = s.indexOf(b.dataset.t) > -1;
        b.classList.toggle('on', on); b.setAttribute('aria-pressed', on);
      });
      document.getElementById('fe').hidden = s.length > 0;
      document.getElementById('fl').innerHTML = s.map(function (x) {
        var c = info[x] || {};
        return '<div class="fav">' + (c.src ? '<img src="' + esc(c.src) + '" alt="">' : '') +
          '<span>★ ' + (c.href ? '<a href="' + esc(c.href) + '">' + esc(x) + '</a>' : esc(x)) + '</span></div>';
      }).join('');
    };
    fb.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      var i = s.indexOf(b.dataset.t); i > -1 ? s.splice(i, 1) : s.push(b.dataset.t);
      try { localStorage.setItem(K, JSON.stringify(s)); } catch (x) {}
      render();
    });
    render();
  }
})();

;(function(){ if ('serviceWorker' in navigator) window.addEventListener('load', function(){ navigator.serviceWorker.register('/sw.js').catch(function(){}); }); })();
