'use strict';
/* The first thing to run, kept tiny on purpose: until app.js and the data arrive (seconds, on a slow line)
   it makes the menu open the page that was pressed, says that the data is on its way, and remembers a press
   on a button that cannot work yet, so that nothing on the screen feels dead. app.js takes over from here. */
window.SHELL = (() => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const VIEWS = ['home', 'plenum', 'government', 'mk', 'party', 'rankings', 'compare', 'committees', 'committee', 'schedule', 'insights', 'lobbyists', 'press', 'method', 'embed'];
  let timer = 0;
  const S = {
    ready: false, pressed: null,
    // #k25/party-25-name -> { era: '25', v: 'party', arg: '25-name', tab: null }
    parse(hash = location.hash) {
      let h; try { h = decodeURIComponent(hash.slice(1)) } catch (e) { h = '' }
      h = h || 'home';
      const em = h.match(/^k(\d+)\/?(.*)$/), era = em ? em[1] : null; if (em) h = em[2] || 'home';
      let v = h, arg = null, tab = null, item = null;
      const m = h.match(/^(mk|party|committee|rankings|compare|press|embed|schedule|insights|lobbyists)-(.+)$/); if (m) { v = m[1]; arg = m[2] }
      // #mk-30812-bills-crime: a person, a part of their page, a topic in it
      if (v === 'mk') { const q = arg.match(/^(\d+)(?:-([a-z]+))?(?:-([a-z_]+|\d{4}))?$/); if (q) { arg = q[1]; tab = q[2] || null; item = q[3] || null } }
      if (v === 'ministers') v = 'government';
      if (v === 'mks' || v === 'parties') { tab = v; v = 'plenum' }
      if (!VIEWS.includes(v)) v = 'home';
      return { era, v, arg, tab, item };
    },
    show(v) {
      $$('.view').forEach(s => { s.hidden = s.id !== 'v-' + v });
      document.body.classList.toggle('embed', v === 'embed');
      const nav = { mk: 'plenum', party: 'plenum', committee: 'committees' }[v] || v;
      $$('.nav a, .tabbar a').forEach(a => a.dataset.r === nav ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
      $('#moreNav summary').toggleAttribute('aria-current', ['insights', 'lobbyists', 'compare', 'press', 'method'].includes(nav)); $('#moreNav').open = false;
    },
    // the last person's page must not pass for the new one's
    clear(v) { const box = { mk: '#mkBody', party: '#partyBody', committee: '#cmtBody', lobbyists: '#lbBody' }[v]; if (box) $(box).innerHTML = '' },
    waiting(on, v) {
      clearTimeout(timer); document.body.classList.toggle('waiting', on); $('#wait').hidden = !on || v === 'method';
      if (!on) return;
      S.clear(v);
      $('#waitTxt').textContent = 'טוען נתונים…';
      timer = setTimeout(() => { $('#waitTxt').textContent = 'החיבור איטי, עוד רגע…' }, 6000);
    },
    // carries out the press that was remembered, if its button is still there
    replay(only) {
      const b = S.pressed; if (!b || (only && !b.matches(only))) return;
      S.pressed = null; b.classList.remove('pend'); if (b.isConnected && b.offsetParent) b.click();
    },
  };
  const early = () => { if (S.ready) return; const { v } = S.parse(); S.show(v); S.waiting(true, v); scrollTo(0, 0) };
  addEventListener('hashchange', early); early();
  // an address of an earlier Knesset cannot be drawn without the rest of the data: ask for it now, not after d/core.json
  const more = $('#dMore'), { era } = S.parse();
  if (more && era && +era < +more.dataset.now) { const l = document.createElement('link'); l.rel = 'preload'; l.as = 'fetch'; l.crossOrigin = 'anonymous'; l.href = more.content; document.head.append(l) }
  document.addEventListener('click', e => {
    if (S.ready) return;
    const b = e.target.closest('main button, #tabMore, #openPalette'); if (!b || (S.menus && !b.closest('main'))) return;
    e.preventDefault(); e.stopPropagation(); if (S.pressed) S.pressed.classList.remove('pend'); S.pressed = b; b.classList.add('pend');
  }, true);
  return S;
})();
