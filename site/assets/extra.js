'use strict';
/* The Knesset's schedule (agendas, and where the plenum is now) and the insights page. Loaded in the background
   after the first page is on the screen, so it never delays it. APP holds the helpers of app.js.
   Data: d/day.json (pipeline/fetch_day.py, every half hour on working days), d/insights.json
   (pipeline/insights.py), and who speaks right now straight from the Knesset's website. */
window.EXTRA = (() => {
  const { $, $$, esc, fmt, dt, av, plogo, gx, heat, now, billUrl, httpsU, safeUrl, person, people, fcol, getData, pager, paged, KN, ARCH, go } = APP;
  const LIVE = 'https://knesset.gov.il/WebSiteApi/knessetapi/Plenum/GetCurrentPlenumSpeakers';
  // where a session whose own address is not known yet can be found
  const LOBBY = 'https://main.knesset.gov.il/APPS/committees/lobby/sessions?SearchType=1';
  const DOW = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
  const MON = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר'];
  const at = s => new Date(s.length > 10 ? s : s + 'T00:00');
  const mins = (a, b) => (at(b) - at(a)) / 6e4;
  const dayName = d => `יום ${DOW[at(d).getDay()]}`, dayDate = d => `${at(d).getDate()} ב${MON[at(d).getMonth()]}`;
  const span = m => { m = Math.round(m); const h = Math.floor(m / 60), r = m % 60; return h ? `${h === 1 ? 'שעה' : h === 2 ? 'שעתיים' : h + ' שעות'}${r ? ` ו-${r} דק׳` : ''}` : `${r} דק׳` };
  const inDays = d => { const n = Math.round((at(d) - at(now().slice(0, 10))) / 864e5); return n === 0 ? 'היום' : n === 1 ? 'מחר' : n === 2 ? 'מחרתיים' : n === -1 ? 'אתמול' : '' };

  // ---------------------------------------------------------------- the day's agenda
  let DAY = null, DAYT = 0, SPEAK = null, timer = 0;
  async function load() {
    if (!DAY || Date.now() - DAYT > 6e5) { [DAY, SUMS] = await Promise.all([getData('d/day.json', 2, { cache: 'no-cache' }), getData('d/s/index.json', 1, { cache: 'no-cache' }).then(L => { PLS = L.pl; LOB = L.lob || {}; OUTS = L.out || {}; return new Set(L.ids) }).catch(() => new Set())]); DAYT = Date.now() }
    return DAY;
  }
  // ---- what happened in a session: d/s/<id>.json (pipeline/protocols.py), fetched when it is opened
  let SUMS = new Set(), PLS = [], LOB = {}, OUTS = {};
  const facOf = p => p.k[KN()]?.faction || '';
  const lnk = p => `<a href="#mk-${p.id}">${esc(p.name)}</a>`;
  const ppl = ids => ids.map(id => people().find(p => p.id === id)).filter(Boolean);
  // a vote: what it was on, how it ended, the numbers, and the chair's own words
  function voteLi(v) {
    const of = { rev: 'רוויזיה: האם להצביע מחדש', res: 'הסתייגות' }[v.of], r = v.ok === true ? ['y', 'התקבל'] : v.ok === false ? ['n', 'לא התקבל'] : null;
    const nn = [['בעד', v.y], ['נגד', v.n], ['נמנעו', v.a || null]].filter(x => x[1] != null).map(([l, x]) => `${l} <b>${esc(x)}</b>`).join(' · ');
    return `<li>${r ? `<em class="${r[0]}">${r[1]}</em>` : ''}<div><p>${esc([of, v.t].filter(Boolean).join(' · ') || (v.say ? '' : 'הצבעה'))}</p>${v.say ? `<q>${esc(v.say)}</q>` : ''}${nn ? `<small>${nn}${v.roll ? ' · הצבעה שמית' : ''}</small>` : ''}</div></li>`;
  }
  // who was there on behalf of others (pipeline/lobbyists.py). Only lobbyists who came: that a body whose own
  // people were there also has a lobbyist somewhere says nothing about this session (it is on the lobbyists' pages)
  const WHY = { label: () => 'הוצג/ה כשדלן/ית בפרוטוקול', client: a => `ברשימת השדלנים, והגיע/ה מטעם לקוח ${a.cf ? 'של החברה' : 'רשום'}: ${a.c}`, firm: () => 'ברשימת השדלנים, ושם חברת השדלנות מופיע בפרוטוקול', hand: () => 'ברשימת השדלנים, והזהות נבדקה ידנית', said: () => 'ברשימת השדלנים, וכך הציג/ה את עצמו/ה בדיון' };
  const TRADE = /(^|[^א-ת])[והל]?(שת?דל"?(ן|נית|נ(?=\/))|שלדן|שלדנית|לוביסטי?ת?)(?![א-ת])|לובינג/;
  const lobHTML = J => !J.lob ? '' : `<h5>שדלנים בישיבה</h5>${J.lob.length ? `<ul class="lbsl">${J.lob.map(a => `<li><p class="lbh">${a.id ? `<a class="lbn" href="#lobbyists-${esc(a.id)}">${esc(a.n)}</a>` : `<b class="lbn">${esc(a.n)}</b>`}<small>${esc(a.r || 'בפרוטוקול מופיע שם בלבד')}</small></p><p class="lbm">${a.lab || TRADE.test(a.r || '') ? '' : `<span class="chip lbun">${a.self ? 'לא צוין ברשימת הנוכחים, נאמר בדיון' : 'לא צוין שמדובר בשדלן/ית'}</span>`}<span>${a.w ? `${a.w === 1 ? 'מילה אחת' : `${fmt(a.w, 0)} מילים`}` : 'לא דיבר/ה לפי הפרוטוקול'}</span></p>${a.q ? `<q>${esc(a.q)}</q>` : ''}<p class="lby">${esc(WHY[a.ev]?.(a) || '')}</p></li>`).join('')}</ul>` : '<p class="lby">לא זוהו שדלנים ברשימת הנוכחים.</p>'}
      <p class="lby"><a href="#lobbyists">מי השדלנים ואיך הם מזוהים ←</a></p>`;
  // who was called to order, warned and sent out (pipeline/order.py), in the chair's words. A name that nobody
  // said, and that is known only from the order of the speakers, is marked so
  const many = (n, one, two, some) => n === 1 ? one : n === 2 ? two : `${fmt(n, 0)} ${some}`;
  const mate = (x, r) => { const p = typeof x === 'number' && people().find(q => q.id === x); return p ? lnk(p) : `<b class="lbn">${esc(typeof x === 'number' ? 'חבר/ת כנסת' : x)}</b>${r ? ` <small>${esc(r)}</small>` : ''}` };
  const chairN = x => { const p = typeof x === 'number' && people().find(q => q.id === x); return p ? p.name : typeof x === 'string' ? x : '' };
  const times = n => many(n, 'פעם אחת', 'פעמיים', 'פעמים');
  const callsOf = (c, w) => [c ? many(c, 'קריאה אחת לסדר', 'שתי קריאות לסדר', 'קריאות לסדר') : '', w ? many(w, 'אזהרה אחת', 'שתי אזהרות', 'אזהרות') : ''].filter(Boolean).join(' · ');
  const outMeta = e => [e.h || e.k === 'halt' ? (e.m ? `הפסקה של ${many(e.m, 'דקה', 'שתי דקות', 'דקות')}` : 'הפסקה') : e.m ? (e.m === 60 ? 'לשעה' : e.m === 1 ? 'לדקה' : e.m === 2 ? 'לשתי דקות' : `ל-${e.m} דקות`) : '', e.seen ? 'הפרוטוקול מתעד את היציאה' : ''].filter(Boolean).join(' · ');
  // the exchange as the protocol has it: who spoke, who cut in, and the chair's order at its end. me: whom it is about
  const line = (w, t, f, me) => `<li class="${f === 3 ? 'tk-o' : me ? 'tk-me' : f === 1 ? 'tk-c' : ''}"><p class="tk-w"><b>${esc(typeof w === 'number' && w ? chairN(w) || 'חבר/ת כנסת' : w || 'קריאה, לא נרשם של מי')}</b>${f === 1 || f === 3 ? '<small>ניהול הישיבה</small>' : f === 2 && w ? '<small>קריאת ביניים</small>' : ''}</p><p>${esc(t)}</p></li>`;
  const talk = (e, me) => `${e.bf ? `<p class="lby">עד ההרחקה, באותה ישיבה: ${callsOf(...e.bf)}.</p>` : ''}
      <ol class="talk">${(e.cx || []).map(([w, t, f]) => line(w, t, f, me != null && w === me)).join('')}${e.un || e.nr ? `<li class="tk-me"><p class="tk-w"><b>${esc(typeof me === 'number' ? chairN(me) : me)}</b></p><p class="lby">${e.un ? 'קרא/ה דברים שלא נרשמו בפרוטוקול.' : 'בפרוטוקול לא כתוב מה נאמר או קרה כאן.'}${e.pv ? ` הדברים האחרונים שכן נרשמו, מוקדם יותר באותה ישיבה: "${esc(e.pv)}"` : ''}</p></li>` : ''}${e.sh > 1 ? `<li class="tk-n">בזמן חילופי הדברים האלה הפרוטוקול רושם ${e.sh} פעמים "קריאות": כמה אנשים צועקים יחד, בלי מי ומה.</li>` : ''}${line(e.by, e.q, 3)}${(e.nx || []).map(([w, t, f]) => line(w, t, f)).join('')}${e.af ? line(me, e.af, 0, 1) : ''}</ol>${e.seen ? '<p class="lby">הפרוטוקול מתעד את היציאה מהאולם.</p>' : ''}`;
  const haltQ = (e, me) => `${e.cut?.length ? `<p class="lby">מי קטע את הדיון לפני ההפסקה: ${e.cut.map(([x, n]) => `${mate(x)} (${times(n)})`).join(', ')}.</p>` : ''}
      ${me == null ? '' : `<p class="lby">${e.how === 'count' ? 'ההפסקה נרשמה כאן לפי מספר הקטיעות שלפניה.' : 'ההפסקה נרשמה כאן כי זה מי שהיו"ר התווכח איתו או העיר לו ממש לפניה.'}</p>`}
      ${talk(e, me)}${e.said ? '' : '<p class="lby">היו"ר לא אמר למה. ההפסקה באה מיד אחרי קריאות לסדר, הרחקה או רצף של קריאות ביניים.</p>'}`;
  function ordHTML(J) {
    if (!J.ord) return '';
    const of = k => J.ord.filter(e => e.k === k), outs = of('out'), halts = of('halt'), T = new Map();
    let rest = 0;
    J.ord.forEach(e => { if (e.k !== 'call' && e.k !== 'warn') return; const x = e.how === 'name' ? e.p ?? e.n : null; if (x == null) { rest++; return } const t = T.get(x) || [0, 0, e.r]; t[e.k === 'call' ? 0 : 1]++; T.set(x, t) });
    const L = outs.map(e => `<li><p class="lbh">${(e.p ?? e.n) != null ? mate(e.p ?? e.n, e.r) : '<b class="lbn">לא ידוע מי</b>'}${outMeta(e) ? ` <small>${outMeta(e)}</small>` : ''}</p><q>${esc(e.q)}</q><details class="inc"><summary>מה קדם להרחקה</summary>${talk(e, e.p ?? e.n)}</details>${e.how === 'turn' ? '<p class="lby">השם לא נאמר. הזיהוי לפי סדר הדוברים.</p>' : e.how ? '' : '<p class="lby">השם לא נאמר, וסדר הדוברים לא מספיק כדי לדעת.</p>'}</li>`);
    const C = [...T].sort((a, b) => b[1][0] + b[1][1] - a[1][0] - a[1][1]).map(([x, [c, w]]) => `<li>${mate(x)} <small>${callsOf(c, w)}</small></li>`);
    return `<h5>מי הורחק מהדיון</h5>${L.length ? paged(L, 5, 'ul', 'lbsl orsl') : '<p class="lby">לא נרשמה הרחקה.</p>'}
      ${halts.length ? `<h5>הפסקות בגלל מהומה</h5><ul class="lbsl orsl">${halts.map(e => `<li><p class="lbh">${e.how && !e.gone ? `בעקבות ${mate(e.p ?? e.n)}` : 'בלי אדם אחד שאפשר לייחס לו'} <small>${outMeta(e)}</small></p><q>${esc(e.q)}</q><details class="inc"><summary>מה קדם להפסקה</summary>${haltQ(e, e.how && !e.gone ? e.p ?? e.n : null)}</details></li>`).join('')}</ul>` : ''}
      ${C.length || rest ? `<details class="smym"><summary>קריאות לסדר ואזהרות: ${fmt(J.ord.length - outs.length - halts.length, 0)}</summary><ul class="lbrep">${C.join('')}</ul>${rest ? `<p class="lby">${C.length ? 'ועוד' : ''} ${many(rest, 'אחת שבה', 'שתיים שבהן', 'שבהן')} השם לא נאמר.</p>` : ''}</details>` : ''}`;
  }
  function sumHTML(J) {
    const top = Math.max(...J.sp.map(x => x.w), 1), c = J.kind === 'c';
    const stat = [J.mins ? [span(J.mins), 'משך'] : 0, J.att ? [J.att, 'ח"כים נכחו'] : 0, [J.nsp, 'דוברים'], J.votes.length + (J.minor?.[0] || 0) ? [J.votes.length + (J.minor?.[0] || 0), 'הצבעות'] : ['ללא', 'הצבעות'], J.heckle ? [fmt(J.heckle, 0), 'קריאות ביניים'] : 0, J.ord?.some(e => e.k === 'out') ? [J.ord.filter(e => e.k === 'out').length, 'הרחקות'] : 0].filter(Boolean);
    const say = J.sp.map(x => { const p = x.id && people().find(q => q.id === x.id);
      return `<li>${p ? av(p, 'sm') : '<i class="gst"></i>'}<div><p>${p ? lnk(p) : `<b>${esc(x.n)}</b>`}<small>${esc([x.c && c ? 'ניהל/ה את הישיבה' : '', p ? facOf(p) : x.r || ''].filter(Boolean).join(' · '))}</small><span class="shw"><span class="shr" title="חלק מהמילים שנאמרו"><i style="width:${(x.w / top * 100).toFixed(0)}%"></i></span><b class="shp">${x.w < 1 ? 'פחות מ-1' : fmt(x.w, 0)}%</b></span></p>${x.q ? `<q>${esc(x.q)}</q>` : ''}</div></li>` });
    return `<dl class="sst">${stat.map(([n, l]) => `<div><dd>${n}</dd><dt>${l}</dt></div>`).join('')}</dl>
      ${ordHTML(J)}
      ${J.open ? `<h5>היו"ר בפתיחה</h5><blockquote><q>${esc(J.open.q)}</q><cite>${esc(J.open.n)}</cite></blockquote>` : ''}
      ${J.items?.length ? `<h5>על מה דיברו</h5><ul class="its">${J.items.map(x => { const P = ppl(x.sp); return `<li><p>${x.t.map(esc).join('<br>')}</p>${P.length ? `<small>${P.slice(0, 6).map(lnk).join(', ')}${P.length > 6 ? ` ועוד ${P.length - 6}` : ''}</small>` : ''}</li>` }).join('')}</ul>` : ''}
      ${J.votes.length || J.minor ? `<h5>מה הוצבע</h5>${paged(J.votes.map(voteLi), 6, 'ul', 'vts')}${J.minor ? `<p class="smy-f">${J.minor[0]} הצבעות על הסתייגויות${J.minor[1] ? `, ${J.minor[1]} התקבלו` : ', כולן נדחו'}.</p>` : ''}` : ''}
      ${say.length ? `<h5>מי דיבר, וכמה</h5>${paged(say, 6, 'ul', 'says')}` : ''}
      ${lobHTML(J)}
      ${J.close ? `<h5>היו"ר לקראת הסיום</h5><blockquote><q>${esc(J.close.q)}</q><cite>${esc(J.close.n)}</cite></blockquote>` : ''}
      <p class="smy-n">ציטוטים ונתונים מהפרוטוקול הרשמי. לכל ח"כ: תחילת הנאום הארוך ביותר.${safeUrl(httpsU(J.doc)) ? ` <a href="${esc(httpsU(J.doc))}" target="_blank" rel="noopener">לפרוטוקול המלא ↗</a>` : ''}</p>`;
  }
  const sumBox = id => SUMS.has(id) ? `<div class="smy" data-sum="${id}"><p class="smy-n">טוען…</p></div>` : '';
  const outTag = id => OUTS[id] ? ` <em class="has ortag">${many(OUTS[id], 'הרחקה אחת', 'שתי הרחקות', 'הרחקות')}</em>` : '';
  const sumFold = id => SUMS.has(id) ? `<details class="smyd"><summary>מה היה בישיבה?${LOB[id] ? ` <em class="lbtag">${LOB[id] === 1 ? 'שדלן/ית בישיבה' : `${esc(LOB[id])} שדלנים בישיבה`}</em>` : ''}${outTag(id)}</summary>${sumBox(id)}</details>` : '';
  const fill = el => el.querySelectorAll?.('[data-sum]').forEach(async b => {
      const id = b.dataset.sum; if (b.dataset.on) return; b.dataset.on = 1;
      try { b.innerHTML = sumHTML(await getData(`d/s/${id}.json`, 2, { cache: 'no-cache' })) } catch (x) { delete b.dataset.on; b.innerHTML = '<p class="smy-n">הסיכום לא נטען. סגרו ופתחו שוב.</p>' }
    });
  document.addEventListener('toggle', e => { if (e.target.open && e.target.className !== 'smym') fill(e.target) }, true);
  // the sessions on a committee's own page
  const deco = box => {
    $$('[data-sid]', box).forEach(l => { const id = +l.dataset.sid; if (SUMS.has(id) && !$('.smyd', l)) l.insertAdjacentHTML('beforeend', sumFold(id)) });
    $$('.told [data-sum]', box).forEach(b => { const t = $('summary > span', b.parentElement); if (t && !$('.ortag', t)) t.insertAdjacentHTML('beforeend', outTag(b.dataset.sum)) });
    $$('.told details[open]', box).forEach(fill);   // opened before this file arrived
  };

  // before / on / over / open: started, and nobody has published an end yet
  // whoever is speaking speaks in the last sitting that began, and in no other
  const lastBegun = () => { const n = now(); return Object.values(DAY?.days || {}).flatMap(x => x.pl).filter(s => s.start <= n && mins(s.start, n) < 24 * 60).sort((a, b) => a.start.localeCompare(b.start)).pop() };
  const stateOf = s => { const n = now(); if (n < s.start) return 'before'; if (SPEAK?.name && lastBegun()?.start === s.start) return 'on'; if (s.end && n >= s.end) return 'over'; return mins(s.start, n) > 16 * 60 ? 'over' : 'open' };
  const yesterday = () => { const d = at(now()); d.setDate(d.getDate() - 1); const p = x => String(x).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}` };
  const norm = s => String(s || '').replace(/["'׳״.,\-–()]/g, ' ').replace(/^\s*הצעת\s+/, '').replace(/\s+/g, ' ').trim();
  // the subject on the plenum's board, as an item of the agenda: the same words, or most of them
  function itemNow(s) {
    const t = norm(SPEAK?.subject); if (!t) return -1;
    const W = new Set(t.split(' ').filter(w => w.length > 2)); let best = [-1, 0];
    s.items.forEach((x, i) => { const w = norm(x.n).split(' ').filter(z => z.length > 2); if (!w.length) return; const hit = w.filter(z => W.has(z)).length / Math.min(w.length, Math.max(3, W.size)); if (hit > best[1]) best = [i, hit] });
    return best[1] >= .6 ? best[0] : -1;
  }
  async function speaker() {
    try {
      const c = new AbortController(), t = setTimeout(() => c.abort(), 8000);
      const j = await (await fetch(`${LIVE}?var=${Date.now() % 1000}`, { signal: c.signal, cache: 'no-store' })).json(); clearTimeout(t);
      SPEAK = { name: (j.speaker1Name || '').trim(), faction: (j.speaker1Faction || '').trim(), subject: (j.currentSubject || '').trim() };
    } catch (e) { SPEAK = null }
  }
  const voteOf = (s, i) => (s.votes || []).filter(v => v.i === i).pop();
  const resHTML = v => v?.r ? `<span class="x-vr ${v.r[0] > v.r[1] ? 'yes' : 'no'}"><b>${v.r[0] > v.r[1] ? 'אושר' : 'נדחה'}</b> ${v.r[0]} בעד, ${v.r[1]} נגד${v.r[2] ? `, ${v.r[2]} נמנעו` : ''}</span>` : '';
  const isBill = x => /הצעת חוק|חוק/.test(x.t);

  function sitting(s) {
    const st = stateOf(s), n = now(), cur = st === 'on' ? itemNow(s) : -1, V = s.votes || [];
    const left = mins(n, s.start), d = s.start.slice(0, 10), t = s.start.slice(11);
    const head = st === 'before' ? [`מתחילה ב-${t}`, left < 24 * 60 ? `בעוד ${span(left)}` : `${inDays(d) || dayName(d)}`] : st === 'on' ? ['בדיון עכשיו', `מ-${t}, כבר ${span(mins(s.start, n))}`]
      : st === 'open' ? [`התחילה ב-${t}`, 'שעת הסיום עוד לא פורסמה'] : [`הסתיימה${s.end ? ` ב-${s.end.slice(11)}` : ''}`, `התחילה ב-${t}${s.end ? `, נמשכה ${span(mins(s.start, s.end))}` : ''}`];
    const who = st === 'on' && SPEAK?.name ? people().find(p => SPEAK.name.includes(p.name) || p.name.includes(SPEAK.name.replace(/^(ח"כ|השר|השרה|היו"ר)\s+/, ''))) : null;
    const items = s.items.map((x, i) => {
      const v = voteOf(s, x.i), done = st === 'over' || !!v || (cur >= 0 && i < cur), on = i === cur;
      return `<li class="${on ? 'on' : done ? 'done' : ''}"><span class="x-dot" aria-hidden="true"></span><div><small>${esc(x.t)}${on ? ' · <b>עכשיו</b>' : v ? ` · הצבעה ב-${v.at}` : ''}</small><p>${isBill(x) && x.i ? `<a href="${billUrl(x.i)}" target="_blank" rel="noopener">${esc(x.n)}</a>` : esc(x.n)}</p>${resHTML(v)}</div></li>`;
    });
    const rest = V.filter(v => !s.items.some(x => x.i === v.i)), most = 12;
    return `<article class="sit ${st}"><header><h3>מליאת הכנסת${s.special ? ' · ישיבה מיוחדת' : ''}${s.n ? ` <small>ישיבה ${s.n}</small>` : ''}</h3><p class="sst"><span class="live-dot${st === 'on' ? '' : ' off'}"></span><b>${head[0]}</b> · ${head[1]}</p></header>
      ${sumFold(s.id)}
      ${st === 'on' ? `<div class="spk">${who ? av(who) : ''}<div><small>${who ? gx(who, 'נואם עכשיו', 'נואמת עכשיו') : 'נואם/ת עכשיו'}</small><b>${who ? `<a href="#mk-${who.id}">${esc(who.name)}</a>` : esc(SPEAK.name)}</b>${SPEAK.subject ? `<p>${esc(SPEAK.subject)}</p>` : ''}</div></div>` : ''}
      ${items.length ? `<ol class="x-ag">${items.slice(0, most).join('')}</ol>${items.length > most ? `<details class="fold in"><summary><span>עוד ${items.length - most} סעיפים</span></summary><ol class="x-ag">${items.slice(most).join('')}</ol></details>` : ''}`
        : `<p class="sub">סדר היום עוד לא פורסם. הכנסת מפרסמת אותו בדרך כלל ביום הישיבה או ביום שלפניה.</p>`}
      ${rest.length ? `<h4>הצבעות נוספות בישיבה</h4><ul class="vl">${rest.slice(0, 8).map(v => `<li><time>${v.at}</time><div><p>${esc(v.n)}</p>${v.s && v.s !== v.n ? `<small>${esc(v.s)}</small>` : ''}${resHTML(v)}</div></li>`).join('')}</ul>` : ''}
      ${s.laid ? `<p class="sub laid">${s.laid === 1 ? 'עוד מסמך אחד הונח' : `עוד ${fmt(s.laid, 0)} הצעות ומסמכים הונחו`} על שולחן הכנסת, בלי דיון.</p>` : ''}</article>`;
  }
  // the committees of a day as small cards that open, in groups: by what is on now, or by the part of the day
  function cmtList(C, d) {
    const n = now(), today = n.slice(0, 10) === d;
    const state = c => c.off ? 'off' : n < c.start ? 'up' : (c.end ? n < c.end : mins(c.start, n) < 120) ? 'on' : 'done';
    const card = c => { const st = state(c), T = c.topics, u = safeUrl(httpsU(c.url));
      return `<details class="cmi ${st}"><summary><time>${c.start.slice(11)}</time><span><b>${esc(c.cn)}</b>${c.off ? `<em>${esc(c.off)}</em>` : SUMS.has(c.id) ? '<em class="has">סיכום</em>' : ''}${LOB[c.id] ? `<em class="has lbtag">${LOB[c.id] === 1 ? 'שדלן/ית' : `${esc(LOB[c.id])} שדלנים`}</em>` : ''}${outTag(c.id)}${T.length ? `<small>${esc(T[0])}</small>` : ''}</span></summary>
        <div>${sumBox(c.id)}${T.length > 1 ? `<ul>${T.map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : T.length ? `<p>${esc(T[0])}</p>` : '<p>הנושא לא פורסם.</p>'}${c.note ? `<p>${esc(c.note)}</p>` : ''}
        <p class="cmr">${[c.end ? `${c.start.slice(11)}–${c.end.slice(11)}` : '', c.type && c.type !== 'פתוחה' ? 'ישיבה ' + c.type : '', c.room].filter(Boolean).map(esc).join(' · ')}</p>
        <p class="cml"><a href="#committee-${c.c}">לעמוד הוועדה ←</a><a href="${esc(u || LOBBY)}" target="_blank" rel="noopener">${u ? 'לישיבה באתר הכנסת' : 'לרשימת הישיבות באתר הכנסת'} ↗</a></p></div></details>` };
    const h = c => +c.start.slice(11, 13), live = C.filter(c => !c.off), off = C.filter(c => c.off);
    const G = today ? [['עכשיו', live.filter(c => state(c) === 'on')], ['בהמשך היום', live.filter(c => state(c) === 'up')], ['הסתיימו', live.filter(c => state(c) === 'done'), 1]]
      : [['בוקר', live.filter(c => h(c) < 12)], ['צהריים', live.filter(c => h(c) >= 12 && h(c) < 16)], ['אחר הצהריים וערב', live.filter(c => h(c) >= 16)]];
    if (off.length) G.push(['בוטלו', off, 1]);
    const phone = matchMedia('(max-width:700px)').matches, open = G.some(([, L, f]) => L.length && !f);   // something to see without opening a group
    return G.filter(([, L]) => L.length).map(([t, L, f]) => { const g = X => `<div class="cmg">${X.map(card).join('')}</div>`, few = phone && L.length > 7;
      const grid = few ? `${g(L.slice(0, 5))}<details class="cmf more5"><summary>עוד ${L.length - 5} ועדות</summary>${g(L.slice(5))}</details>` : g(L), hd = `${t} <small>${L.length}</small>`;
      return f && open ? `<details class="cmf"><summary>${hd}</summary>${grid}</details>` : `<h4 class="cmh">${hd}</h4>${grid}` }).join('');
  }
  // ---- three pages show it: the plenum's (pl), the committees' (cm), and the schedule, with all of it
  const PICKS = {};
  const NOTE = () => `<p class="dnote">לפי מאגר הנתונים והיומן של הכנסת. נבדק כל חצי שעה בימי עבודה; השינוי האחרון נקלט ב-${dt(DAY.at)} ב-${DAY.at.slice(11)}.${stateNow() === 'on' ? ' מי נואם עכשיו: ישירות מאתר הכנסת.' : ''}</p>`;
  const daysOf = only => Object.keys(DAY.days).filter(d => only === 'pl' ? DAY.days[d].pl.length : only === 'cm' ? DAY.days[d].cm.length : true);
  function pickDay(only) {
    const K = daysOf(only), t = now().slice(0, 10), y = yesterday();
    // a sitting that began yesterday and goes on past midnight is still today's story
    if (only !== 'cm' && DAY.days[y]?.pl.some(s => ['on', 'open'].includes(stateOf(s)) && (!s.end || s.end > now()))) return y;
    const left = d => (only === 'cm' ? 0 : DAY.days[d].pl.filter(s => d > t || stateOf(s) !== 'over').length) + (only === 'pl' ? 0 : DAY.days[d].cm.filter(c => !c.off && (d > t || (c.end || c.start) >= now())).length);
    return K.find(d => d >= t && left(d)) || K.find(d => d >= t) || K[K.length - 1];
  }
  const countLine = (D, only) => { const live = D.cm.filter(c => !c.off).length, off = D.cm.length - live;
    return [only === 'cm' ? '' : D.pl.length ? (D.pl.length === 1 ? 'ישיבת מליאה' : `${D.pl.length} ישיבות מליאה`) : 'אין ישיבת מליאה', only === 'pl' ? '' : live ? (live === 1 ? 'ישיבת ועדה אחת' : `${live} ישיבות ועדה`) : 'אין ישיבות ועדה', only !== 'pl' && off ? (off === 1 ? 'אחת בוטלה' : `${off} בוטלו`) : ''].filter(Boolean).join(' · ') };
  const dateLine = d => { const r = inDays(d); return `${r ? r + ', ' : ''}${dayName(d)}, ${dayDate(d)}` };
  function tabs(K, d, dots) {
    const t = now().slice(0, 10);
    return `<div class="dtabs" role="group" aria-label="בחירת יום">${K.map(k => `<button type="button" data-day="${k}" aria-pressed="${k === d}"${k === t ? ' class="today"' : ''}><b>${inDays(k) && k !== yesterday() ? inDays(k) : DOW[at(k).getDay()]}</b><small>${at(k).getDate()}.${at(k).getMonth() + 1}</small>${dots && DAY.days[k].pl.length ? '<i title="יש ישיבת מליאה"></i>' : ''}</button>`).join('')}</div>`;
  }
  function wire(box, on) {
    $$('[data-day]', box).forEach(b => b.addEventListener('click', () => { on(b.dataset.day); $(`.dtabs [data-day="${b.dataset.day}"]`, box)?.focus({ preventScroll: true }) }));
    const p = $('.dtabs [aria-pressed=true]', box), T = $('.dtabs', box); if (p && T.scrollWidth > T.clientWidth) T.scrollLeft = p.offsetLeft - T.clientWidth / 2 + p.offsetWidth / 2;
  }
  function draw(box, only) {
    if (only === 'all') { drawSchedule(box); return }
    if (only === 'pl') { brief(box); return }
    const K = daysOf(only); if (!K.length) { box.hidden = true; return }
    const d = K.includes(PICKS[only]) ? PICKS[only] : pickDay(only), D = DAY.days[d];
    box.innerHTML = `<div class="ksh"><h2>סדר היום בוועדות</h2><p class="sub">${dateLine(d)} · ${countLine(D, only)}</p></div>
      ${tabs(K, d)}<div class="dgrid one"><section class="cday">${cmtList(D.cm, d)}</section></div>
      <p class="dall"><a class="more" href="#schedule-${d}">ללו"ז המלא, עם המליאה ←</a></p>${NOTE()}`;
    wire(box, k => { PICKS[only] = k; draw(box, only) });
  }
  // the Knesset page: only the gist, and the way to the schedule
  function brief(box) {
    const n = now(), t = n.slice(0, 10), all = Object.values(DAY.days), S = all.flatMap(x => x.pl);
    const s = S.find(x => stateOf(x) === 'on') || S.find(x => stateOf(x) === 'open') || S.find(x => stateOf(x) === 'before') || S[S.length - 1];
    const C = all.flatMap(x => x.cm).filter(c => !c.off && (c.end ? n < c.end : mins(c.start, n) < 60)).slice(0, 3);
    if (!s && !C.length) { box.hidden = true; return }
    let P = '';
    if (s) {
      const st = stateOf(s), d = s.start.slice(0, 10), h = s.start.slice(11), cur = st === 'on' ? itemNow(s) : -1, voted = s.items.filter(x => voteOf(s, x.i)?.r);
      const X = cur >= 0 ? s.items.slice(cur, cur + 3) : st === 'over' && voted.length ? voted.slice(0, 3) : st === 'open' ? (s.items.filter(x => !voteOf(s, x.i)).slice(0, 3)) : s.items.slice(0, 3);
      const head = st === 'on' ? 'בדיון עכשיו' : st === 'open' ? `התכנסה ב-${h}` : st === 'before' ? `${inDays(d) || dayName(d)} ב-${h}` : `הסתיימה, ${inDays(d) || dayName(d)}`;
      const sub = st === 'before' ? (inDays(d) ? `${dayName(d)}, ${dayDate(d)}` : dayDate(d)) : st === 'on' ? `מ-${h}` : dateLine(d);
      P = `<article class="brf${st === 'on' ? ' on' : ''}"><p class="bk"><span class="live-dot${st === 'on' ? '' : ' off'}"></span>המליאה</p><h3>${head}</h3><p class="sub">${sub}</p>
        ${st === 'on' && SPEAK?.name ? `<p class="bs"><small>נואם/ת עכשיו</small><b>${esc(SPEAK.name)}</b></p>` : ''}
        ${X.length ? `<ul>${X.map((x, i) => `<li${cur >= 0 && !i ? ' class="on"' : ''}>${esc(x.n)}${st === 'over' || cur < 0 ? resHTML(voteOf(s, x.i)) : ''}</li>`).join('')}</ul>${s.items.length > X.length ? `<p class="sub">מתוך ${s.items.length} סעיפים בסדר היום</p>` : ''}` : '<p class="sub">סדר היום עוד לא פורסם.</p>'}
        <a class="more" href="#schedule-${d}">לסדר היום המלא ←</a></article>`;
    }
    const cd = C[0]?.start.slice(0, 10), Q = C.length ? `<article class="brf"><p class="bk">הוועדות</p><h3>${C.some(c => n >= c.start) ? 'יושבות עכשיו' : inDays(cd) || dayName(cd)}</h3><p class="sub">${countLine({ pl: [], cm: DAY.days[cd].cm }, 'cm')}</p>
      <ul>${C.map(c => `<li${n >= c.start ? ' class="on"' : ''}><a href="#committee-${c.c}"><time>${c.start.slice(0, 10) === cd ? '' : DOW[at(c.start.slice(0, 10)).getDay()] + ' '}${c.start.slice(11)}</time> ${esc(c.cn)}</a>${c.topics[0] ? `<small>${esc(c.topics[0])}</small>` : ''}</li>`).join('')}</ul>
      <a class="more" href="#schedule-${cd}">לכל הישיבות ←</a></article>` : '';
    box.innerHTML = `<div class="ksh"><h2>${s && s.start.slice(0, 10) === t || cd === t ? 'היום בכנסת' : 'בקרוב בכנסת'}</h2><a class="more" href="#schedule">ללו"ז המלא ←</a></div><div class="brfs">${P}${Q}</div>`;
  }

  // ---------------------------------------------------------------- the schedule: everything, by day or by week
  let WEEK = false, WK = null;
  const sunday = d => { const x = at(d); x.setDate(x.getDate() - x.getDay()); const p = n => String(n).padStart(2, '0'); return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())}` };
  const plus = (d, n) => { const x = at(d); x.setDate(x.getDate() + n); const p = m => String(m).padStart(2, '0'); return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())}` };
  // one lane for the plenum and one for each committee, over the hours of the day
  function lanes(d, D) {
    const n = now(), today = n.slice(0, 10) === d, C = D.cm.filter(c => !c.off); if (!D.pl.length && C.length < 2) return '';
    const L = [...D.pl.map(s => ({ n: 'מליאת הכנסת', p: 1, X: [s] }))]; const by = {};
    if (C.length) L.push({ n: `ועדות (${C.length} ישיבות)`, k: 'sum', X: C });   // on a phone: all the committees in one lane
    C.forEach(c => { if (!by[c.c]) L.push(by[c.c] = { n: c.cn, k: 'each', X: [] }); by[c.c].X.push(c) });
    const endOf = (x, p) => x.end || (() => { const m = mins(d, x.start) + (p ? 300 : 60); return `${m >= 1440 ? plus(d, 1) : d}T${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}` })();
    const all = L.flatMap(l => l.X.map(x => [mins(d, x.start), mins(d, endOf(x, l.p))])), a = Math.floor(Math.min(...all.map(x => x[0]), today ? Math.max(mins(d, n), 420) : 1e9) / 60), z = Math.max(a + 6, Math.ceil(Math.max(...all.map(x => x[1])) / 60));
    const pos = m => APP.clamp((m / 60 - a) / (z - a) * 100, 0, 100), step = z - a > 12 ? 2 : 1, H = []; for (let i = a; i < z; i += step) H.push(i);
    return `<div class="lanes" role="img" aria-label="לוח הזמנים של היום"><div class="lh">${H.map(i => `<span${pos(i * 60) > 84 ? ' class="e"' : ''} style="inset-inline-start:${pos(i * 60)}%">${String(i % 24).padStart(2, '0')}:00</span>`).join('')}</div>
      ${L.map(l => `<div class="ln ${l.p ? 'p' : l.k}"><b>${esc(l.n)}</b><div>${l.X.map(x => { const s0 = mins(d, x.start), e0 = mins(d, endOf(x, l.p)); return `<i class="${x.end ? '' : 'open'}${today && n >= x.start && n < endOf(x, l.p) ? ' on' : ''}" style="inset-inline-start:${pos(s0)}%;width:${Math.max(1.2, pos(e0) - pos(s0))}%" title="${x.start.slice(11)}${x.end ? '–' + x.end.slice(11) : ''}"></i>` }).join('')}</div></div>`).join('')}
      <div class="lg-l">${H.map(i => `<u style="inset-inline-start:${pos(i * 60)}%"></u>`).join('')}${today && mins(d, n) / 60 <= z ? `<em style="inset-inline-start:${pos(mins(d, n))}%"><b>${n.slice(11)}</b></em>` : ''}</div></div>
      ${L.some(l => l.X.some(x => !x.end)) ? '<p class="inn ln-n">פס דוהה: שעת הסיום לא פורסמה.</p>' : ''}`;
  }
  function weekHTML(w) {
    const t = now().slice(0, 10), n = now(), K = [...Array(7).keys()].map(i => plus(w, i)).filter((d, i) => i < 5 || DAY.days[d]);
    const item = (x, p, d) => { const st = x.off ? 'off' : p ? { before: '', on: 'on', open: 'on', over: 'past' }[stateOf(x)] : n < x.start ? '' : (x.end ? n < x.end : mins(x.start, n) < 120) ? 'on' : 'past';
      const T = p ? x.items.slice(0, 3).map(i => i.n) : x.topics.slice(0, 1);
      return `<li class="${p ? 'p ' : ''}${st}"><a href="${p ? `#schedule-${d}` : `#committee-${x.c}`}"${p ? ` data-day="${d}"` : ''}><time>${x.start.slice(11)}${p && x.end ? `–${x.end.slice(11)}` : ''}</time><b>${p ? 'מליאת הכנסת' : esc(x.cn)}</b>${x.off ? `<em>${esc(x.off)}</em>` : ''}${T.map(q => `<small>${esc(q)}</small>`).join('')}${p && x.items.length > 3 ? `<small>ועוד ${x.items.length - 3} סעיפים</small>` : ''}</a></li>` };
    return `<div class="wk" style="--n:${K.length}">${K.map(d => { const D = DAY.days[d] || { pl: [], cm: [] }, X = [...D.pl.map(x => [x, 1]), ...D.cm.map(x => [x, 0])].sort((p, q) => p[0].start.localeCompare(q[0].start));
      return `<section class="${d === t ? 'today' : d < t ? 'gone' : ''}"><h3>${DAY.days[d] ? `<button type="button" data-day="${d}">` : '<span>'}${DOW[at(d).getDay()]} <small>${at(d).getDate()}.${at(d).getMonth() + 1}${d === t ? ' · היום' : ''}</small>${DAY.days[d] ? '</button>' : '</span>'}</h3>${X.length ? `<ul>${X.map(([x, p]) => item(x, p, d)).join('')}</ul>` : `<p class="sub">${d > t ? 'עוד לא פורסמו ישיבות' : 'אין ישיבות'}</p>`}</section>` }).join('')}</div>`;
  }
  // the plenum's sittings from before the days above, each with what happened in it
  const earlier = () => PLS.filter(([, s]) => !DAY.days[s.slice(0, 10)]?.pl.length).map(([id, s, m, t]) => `<li><p><b>${dt(s)}</b> <small>${s.slice(11)}${m ? ` · ${span(m)}` : ''}</small></p>${t ? `<p>${esc(t)}</p>` : ''}${sumFold(id)}</li>`);
  function drawSchedule(box) {
    const K = daysOf('all'); if (!K.length) { box.innerHTML = '<p class="sub">אין ישיבות בשבועות הקרובים.</p>'; return }
    const d = K.includes(PICKS.all) ? PICKS.all : pickDay('all'), D = DAY.days[d], w = WK || sunday(d), W = [...new Set(K.map(sunday))], i = W.indexOf(w);
    const inW = K.filter(k => sunday(k) === w), sum = { pl: inW.flatMap(k => DAY.days[k].pl), cm: inW.flatMap(k => DAY.days[k].cm) };
    const cur = sunday(now().slice(0, 10)), name = w === cur ? 'השבוע' : w === plus(cur, 7) ? 'השבוע הבא' : w === plus(cur, -7) ? 'השבוע שעבר' : 'שבוע';
    box.innerHTML = `<div class="sbar"><div class="seg" role="group" aria-label="תצוגה"><button type="button" data-w="0" aria-pressed="${!WEEK}">יום</button><button type="button" data-w="1" aria-pressed="${WEEK}">שבוע</button></div>
      <p class="sub">${WEEK ? `<b>${name}</b>, ${dayDate(w)} עד ${dayDate(plus(w, 4))} · ${countLine(sum, 'all')}` : `<b>${dateLine(d)}</b> · ${countLine(D, 'all')}`}</p></div>
      ${WEEK ? `<div class="wnav"><button type="button" class="btn" data-go="${W[i - 1] || ''}"${i > 0 ? '' : ' disabled'}>→ השבוע הקודם</button><button type="button" class="btn" data-go="${W[i + 1] || ''}"${i < W.length - 1 ? '' : ' disabled'}>השבוע הבא ←</button></div>${weekHTML(w)}`
        : `${tabs(K, d, true)}${lanes(d, D)}<div class="dgrid one">${D.pl.map(sitting).join('')}${D.cm.length ? `<section class="cday"><h3>הוועדות</h3>${cmtList(D.cm, d)}</section>` : ''}</div>`}${NOTE()}`;
    const L = earlier();
    if (L.length) { box.insertAdjacentHTML('beforeend', '<section class="bef"><h3>ישיבות המליאה הקודמות</h3><ul></ul></section>'); APP.pager($('.bef ul', box), L, { n: 5, step: 15, word: 'ישיבות', key: 'bef' }) }
    const say = () => { window.history.replaceState(null, '', WEEK ? '#schedule-week' : `#schedule-${PICKS.all || d}`); drawSchedule(box) };
    $$('[data-w]', box).forEach(x => x.addEventListener('click', () => { WEEK = x.dataset.w === '1'; WK = null; PICKS.all = d; say(); $(`[data-w="${WEEK ? 1 : 0}"]`, box)?.focus({ preventScroll: true }) }));
    $$('[data-go]', box).forEach(x => x.addEventListener('click', () => { WK = x.dataset.go; const j = $$('[data-go]', box).indexOf(x); drawSchedule(box); $$('[data-go]', box)[j]?.focus({ preventScroll: true }) }));
    $$('.wk a[data-day]', box).forEach(x => x.addEventListener('click', e => e.preventDefault()));
    wire(box, k => { WEEK = false; WK = null; PICKS.all = k; say() });
  }
  async function schedule(box, arg) {
    if (ARCH()) { box.innerHTML = `<p class="note">הלו"ז קיים רק לכנסת הנוכחית. <a href="#k${APP.nowK()}/schedule">ללו"ז של היום ←</a></p>`; return }
    WEEK = arg === 'week'; WK = null; if (/^\d{4}-\d\d-\d\d$/.test(arg || '')) PICKS.all = arg; else if (!WEEK) delete PICKS.all;
    await load(); if (sitsNow().length) await speaker(); drawSchedule(box); tick(box, 'all');
  }
  const sitsNow = () => Object.values(DAY?.days || {}).flatMap(x => x.pl).filter(s => { const n = now(); return mins(s.start, n) >= -10 && mins(s.start, n) < 24 * 60 });
  const stateNow = () => sitsNow().some(s => stateOf(s) === 'on') ? 'on' : '';
  // looks again every minute, only while the page is on the screen and a sitting may be on
  function tick(box, only) {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (box.isConnected && box.offsetParent && !document.hidden) { if (sitsNow().length) await speaker(); await load().catch(() => { }); const open = $$('details[open]', box).length; if (!open) draw(box, only) }
      tick(box, only);
    }, 6e4);
  }
  async function day(box, only) {
    if (ARCH()) { box.hidden = true; box.innerHTML = ''; return }
    try { await load(); if (sitsNow().length) await speaker() } catch (e) { box.hidden = true; return }
    box.hidden = false; draw(box, only); tick(box, only);
  }
  // the next plenum sitting in one line, for the home page and the top of the Knesset page
  async function next() {
    try { await load(); if (sitsNow().length) await speaker() } catch (e) { return '' }
    const S = Object.values(DAY.days).flatMap(x => x.pl).filter(s => ['on', 'open', 'before'].includes(stateOf(s))).sort((a, b) => a.start.localeCompare(b.start))[0];
    if (!S) return '';
    const st = stateOf(S), d = S.start.slice(0, 10);
    return st === 'on' ? `<b>המליאה בדיון עכשיו</b>${SPEAK?.name ? ` · ${esc(SPEAK.name)}` : ''}` : st === 'open' ? `המליאה התכנסה ב-${S.start.slice(11)}` : `הישיבה הבאה של המליאה: <b>${inDays(d) || dayName(d)}, ${S.start.slice(11)}</b>`;
  }
  // the fresh sessions of one committee, over the ones that came with the daily data
  async function sessions(c) {
    try { await load() } catch (e) { return c.sessions || [] }
    const K = Object.keys(DAY.days), a = K[0], z = K[K.length - 1];
    const fresh = K.flatMap(d => DAY.days[d].cm).filter(x => String(x.c) === String(c.id)).map(x => ({ ...x, status: x.off || 'פעילה' }));
    return [...(c.sessions || []).filter(x => x.start.slice(0, 10) < a || x.start.slice(0, 10) > z), ...fresh].sort((p, q) => q.start.localeCompare(p.start));
  }

  // ---------------------------------------------------------------- insights
  const who = (id, sub) => { const p = person(id); if (!p) return ''; return `<a class="x-who" href="#mk-${id}">${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${sub ?? esc(p.k[KN()]?.faction || '')}</small></span></a>` };
  const bill = (n, id) => id ? `<a href="${billUrl(id)}" target="_blank" rel="noopener">${esc(n)}</a>` : esc(n);
  const SIDE = s => s > 0 ? 'בעד' : 'נגד';
  // ---- order in the debates: who was sent out and who was warned (d/order.json; one person's removals in d/o/)
  const bloc = (p, k) => p?.k[k]?.mkBloc || p?.k[k]?.bloc;
  const isCo = (id, k) => bloc(person(id), k) === 'co';
  const sides = (x, k) => {
    return [['co', 'קואליציה'], ['op', 'אופוזיציה']].map(([b, name]) => { const L = x.mk.filter(m => person(m[0]) && isCo(m[0], k) === (b === 'co')), of = people().filter(p => p.k[k] && p.k[k].track !== 'speaker' && (bloc(p, k) === 'co') === (b === 'co')).length, sum = i => L.reduce((a, m) => a + (m[i] || 0), 0);
      return { b, name, L, of, out: sum(1), call: sum(2), halt: sum(5), third: sum(6), went: sum(7), avg: sum(1) / Math.max(1, of) } });
  };
  const ORTAB = {}, OPENI = new Set();   // what was chosen in it, and who was opened, for whoever comes back from a member's page
  function orderCard(x, k, arch) {
    if (!APP.back()) { delete ORTAB[k]; OPENI.clear() }
    const T = x.tot, n = (x.read.c || 0) + (x.read.p || 0), M = x.mk.filter(m => person(m[0])), tab = ORTAB[k] ||= { v: 'mk', s: 0, c: 0 };
    const row = (a, v, l, s, d, tag) => `<li>${a}<span class="v"><b>${v}</b><small>${l}</small></span><p class="ors">${s}${tag ? ` <em class="ortag">${tag}</em>` : ''}</p>${d || ''}</li>`;
    const list = (L, n, key) => paged(L, n, 'ol', 'x-rk orr', `ord${k}${key}`);
    const inc = (key, me, i) => `<details${OPENI.has(key + (i ?? '')) ? ' open' : ''} data-inc="${esc(key)}"${me != null ? ` data-me="${esc(me)}"` : ''}${i != null ? ` data-i="${i}"` : ''}><summary>מה קרה בכל פעם</summary><div></div></details>`;
    const outsW = o => o === 1 ? 'הרחקה' : 'הרחקות';
    // the two sides of the house, each against its own average
    const S = sides(x, k);
    const pct = s => s.third >= 10 ? `${Math.round(s.went / s.third * 100)}%` : '–';
    const versus = `<table class="orv"><thead><tr><td></td>${S.map(s => `<th scope="col">${s.name}</th>`).join('')}</tr></thead><tbody>
      <tr><th scope="row">הרחקות</th>${S.map(s => `<td><b>${fmt(s.out, 0)}</b></td>`).join('')}</tr>
      <tr><th scope="row">בממוצע לחבר/ת כנסת</th>${S.map(s => `<td><b>${fmt(s.avg, 1)}</b></td>`).join('')}</tr>
      <tr><th scope="row">קריאות לסדר על כל הרחקה</th>${S.map(s => `<td><b>${s.out >= 10 ? fmt(s.call / s.out, 1) : '–'}</b></td>`).join('')}</tr>
      <tr><th scope="row">מי שהגיעו לקריאה שלישית והורחקו באותה ישיבה</th>${S.map(s => `<td><b>${pct(s)}</b>${s.third >= 10 ? `<small>${fmt(s.went, 0)} מתוך ${fmt(s.third, 0)}</small>` : ''}</td>`).join('')}</tr>
      <tr><th scope="row">גרמו להפסקת הדיון, בלי שהורחקו</th>${S.map(s => `<td><b>${fmt(s.halt, 0)}</b></td>`).join('')}</tr></tbody></table>`;
    const views = {
      mk: () => { const w = tab.s;
        const side = s => { const L = s.L.filter(m => w ? m[2] + m[3] : m[1] || m[5]).sort((a, b) => w ? b[2] + b[3] - a[2] - a[3] || b[1] - a[1] : b[1] - a[1] || b[5] - a[5] || b[2] + b[3] - a[2] - a[3]);
          return `<section class="orside"><h3>${s.name}</h3>${L.length ? list(L.map(([p, o, c, r, ses, h]) => { const halt = h ? `${gx(person(p), 'גרם', 'גרמה')} להפסקה ${times(h)}` : '', far = !w && o >= 5 && o >= s.avg * 5 ? `פי ${fmt(o / s.avg, 0)} מהממוצע ב${s.name}` : '', d = o || h ? inc(`${k}-${p}`, p) : '';
            return w ? row(who(p), fmt(c + r, 0), 'קריאות ואזהרות', [callsOf(c, r), o ? many(o, 'הרחקה אחת', 'שתי הרחקות', 'הרחקות') : '', halt].filter(Boolean).join(' · '), d) : row(who(p), fmt(o, 0), outsW(o), [o ? (ses === 1 ? 'בישיבה אחת' : `ב-${ses} ישיבות`) : '', callsOf(c, r), halt].filter(Boolean).join(' · '), d, far) }), 8, `${s.b}${w}`) : '<p class="sub">עוד אין.</p>'}</section>` };
        return `${versus}<div class="seg sm" role="group" aria-label="סדר הרשימה"><button type="button" data-s="0" aria-pressed="${!w}">לפי הרחקות</button><button type="button" data-s="1" aria-pressed="${!!w}">לפי אזהרות</button></div><div class="orsides">${S.map(side).join('')}</div>
          <p class="inn">רוב יושבי הראש הם מהקואליציה, והם מחליטים את מי להרחיק. לכן כל צד מוצג לבד, וכל אחד מושווה לממוצע של הצד שלו. סיעות שבין הגושים מופיעות עם האופוזיציה.</p>` },
      g: () => x.g.length ? `<p class="sub">${many(x.g.length, 'אורח אחד הורחק', 'שני אורחים הורחקו', 'אורחים הורחקו')}. השם והתפקיד הם כפי שנרשמו בפרוטוקול.</p>${x.g.length > 12 ? '<input type="search" class="orq" placeholder="חיפוש לפי שם או ארגון" aria-label="חיפוש אורח">' : ''}<div class="orl2">${guests('')}</div><p class="inn">כולל מי שהורחק פעם אחת. מי שהפרוטוקול לא כתב את שמו נספר בסך הכול, ולא מופיע כאן.</p>` : '<p class="sub">עוד לא הורחקו אורחים.</p>',
      by: () => { const C = x.cm, r = tab.c || !C, far = new Set((C?.l || []).filter(c => c[4] > 1).map(c => c[0]));
        return `${C ? `<div class="seg sm" role="group" aria-label="סדר הרשימה"><button type="button" data-c="0" aria-pressed="${!r}">לפי קצב</button><button type="button" data-c="1" aria-pressed="${!!r}">לפי מספר</button></div>` : ''}
          ${r ? `<p class="sub">מי הורה על הכי הרבה הרחקות, במליאה ובוועדות.</p>${list(x.by.filter(b => b[1] && person(b[0])).map(([p, o, c, w, s]) => row(who(p), fmt(o, 0), outsW(o), [s ? `ניהול של ${s === 1 ? 'ישיבה אחת' : `${fmt(s, 0)} ישיבות`}` : '', callsOf(c, w)].filter(Boolean).join(' · '))), 10, 'by')}`
          : `<p class="sub">הרחקות לכל 10 ישיבות ועדה. הממוצע של יושבי הראש: <b>${fmt(C.mean * 10, 1)}</b>.</p>${list(C.l.filter(c => person(c[0])).map(([p, s, o, rate]) => row(who(p), fmt(rate * 10, 1), 'ל-10 ישיבות', o ? `${many(o, 'הרחקה אחת', 'שתי הרחקות', 'הרחקות')} ב-${fmt(s, 0)} ישיבות` : `אף הרחקה ב-${fmt(s, 0)} ישיבות`, '', far.has(p) ? 'חריג לעומת הממוצע' : '')), 10, 'by')}`}
          <p class="inn">${C ? `הקצב מחושב רק למי שניהל ${C.min} ישיבות ועדה או יותר. מי שחורג מהממוצע ביותר מסטיית תקן אחת מאבד נקודות בתחום "עבודה בוועדות" בציון חבר הכנסת (למי שנמדד כשר אין תחום כזה). מי שמרחיק מעט לא מקבל בונוס. ` : 'עוד אין מספיק ישיבות כדי להשוות קצב בין יושבי ראש. '}נספרות גם הרחקות שבהן לא נאמר שם.</p>` },
    };
    const guests = q => { const L = x.g.map((g, i) => [g, i]).filter(([g]) => !q || `${g[0]} ${g[1]}`.includes(q)).map(([[name, r, o, c, w, ses, h], i]) => row(`<span class="x-who"><span><b>${esc(name)}</b><small>${esc(r) || 'התפקיד לא נכתב בפרוטוקול'}</small></span></span>`, fmt(o, 0), outsW(o), [o ? (ses === 1 ? 'בישיבה אחת' : `ב-${ses} ישיבות`) : '', callsOf(c, w), h ? `גרם/ה להפסקה ${times(h)}` : ''].filter(Boolean).join(' · '), inc(`${k}-g${i / 10 | 0}`, name, i % 10)));
      return L.length ? list(L, 10, `g${q}`) : '<p class="sub">לא נמצא אורח כזה.</p>' };
    const V = [['mk', 'חברי כנסת'], ['g', 'אורחים'], ['by', 'מי ניהל']];
    const box = document.createElement('section'); box.className = 'ins orc'; box.id = 'insOrder';
    const draw = () => { box.innerHTML = `<h2>מי הורחק מהדיונים</h2><p class="x-lead"><b class="x-big">${fmt(T.out || 0, 0)} הרחקות</b> ב-${fmt(T.ses || 0, 0)} מתוך ${fmt(n, 0)} ישיבות של המליאה והוועדות.${arch ? ` <a href="${arch[0]}">לכנסת ה-${arch[1]} ←</a>` : ''}</p>
      <div class="seg" role="group" aria-label="מה להציג">${V.map(([v, l]) => `<button type="button" data-v="${v}" aria-pressed="${tab.v === v}">${l}</button>`).join('')}</div><div class="orb">${views[tab.v]()}</div>
      <p class="inn">מהפרוטוקולים הרשמיים, לפי כללים קבועים. ברשימות נספר רק מי שהיו"ר אמר את שמו או שהפרוטוקול כתב שיצא. <a href="#method">איך זה נספר ←</a></p>` };
    box.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const a = ['v', 's', 'c'].find(a => b.dataset[a]); if (!a) return; tab[a] = a === 'v' ? b.dataset.v : +b.dataset[a]; draw(); $(`[data-${a}="${tab[a]}"]`, box).focus({ preventScroll: true }) });
    box.addEventListener('input', e => { if (e.target.className === 'orq') $('.orl2', box).innerHTML = guests(e.target.value.trim()) });
    draw(); return box;
  }
  const docA = e => safeUrl(httpsU(e.doc)) ? `<p class="lby"><a href="${esc(httpsU(e.doc))}" target="_blank" rel="noopener">לפרוטוקול ↗</a></p>` : '';
  // one person's removals, each with what led to it. open: how many of them are open from the start
  // sent out twice in one session: which of the two it is (the list is from the newest). all: the whole list, when L is a part of it
  const nth = (x, all) => { const S = x.h ? [] : all.filter(y => y.s === x.s && !y.h); return S.length > 1 ? `<em class="ortag">הרחקה ${S.length - S.indexOf(x)} מתוך ${S.length} באותה ישיבה</em>` : '' };
  // what is in a list, so that its number is the one above it: "108 removals and one break"
  const tell = L => { const h = L.filter(x => x.h).length, o = L.length - h; return [o ? many(o, 'הרחקה אחת', 'שתי הרחקות', 'הרחקות') : '', h ? many(h, 'הפסקת דיון אחת', 'שתי הפסקות דיון', 'הפסקות דיון') : ''].filter(Boolean).join(h > 2 ? ' ו-' : ' ו') };
  const time1 = (L, me, open, all = L) => L.map((x, i) => `<li><details class="inc"${i < open ? ' open' : ''}><summary><b>${x.cn ? esc(x.cn) : 'מליאת הכנסת'}</b> <small>${[dt(x.d), outMeta({ ...x, seen: 0 })].filter(Boolean).join(' · ')}</small>${nth(x, all)}${x.t ? `<small class="ort">${esc(x.t)}</small>` : ''}</summary>${x.h ? haltQ(x, me) : talk(x, me)}${docA(x)}</details></li>`);
  // a person's whole list, a page at a time and never all at once. dates: with a choice of years and dates above it.
  // gives back what shows one year ('' for all of them)
  function incidents(box, L, me, { n, dates, onYear }) {
    let from = '', to = ''; const years = [...new Set(L.map(x => x.d.slice(0, 4)))].sort().reverse(), filter = dates && L.length > n;
    const inp = (k, t) => `<label>${t}<input type="date" data-dt="${k}" min="${esc(years[years.length - 1])}-01-01" max="${esc(years[0])}-12-31"></label>`;
    box.innerHTML = `${filter ? `<div class="orf">${years.length > 1 ? `<div class="oryr" role="group" aria-label="סינון לפי שנה">${['', ...years].map(y => `<button type="button" data-y="${esc(y)}">${y ? esc(y) : 'כל השנים'} <small>${L.filter(x => x.d.startsWith(y)).length}</small></button>`).join('')}</div>` : ''}<div class="ordt">${inp('from', 'מתאריך')}${inp('to', 'עד תאריך')}</div></div>` : ''}${L.length > n ? '<p class="bres" role="status"></p>' : ''}<ul class="lbsl orsl"></ul>`;
    const year = () => !from && !to ? '' : from.slice(4) === '-01-01' && to === `${from.slice(0, 4)}-12-31` ? from.slice(0, 4) : null;
    const draw = () => {
      const [a, z] = from && to && from > to ? [to, from] : [from, to], R = L.filter(x => (!a || x.d >= a) && (!z || x.d <= z)), y = year();
      const when = y ? `בשנת ${y}` : a && z ? (a === z ? `ב-${dt(a)}` : `מ-${dt(a)} עד ${dt(z)}`) : a ? `מ-${dt(a)} והלאה` : z ? `עד ${dt(z)}` : '';
      $$('.oryr button', box).forEach(b => b.setAttribute('aria-pressed', b.dataset.y === y));
      pager($('.orsl', box), time1(R, me, 0, L), { n, done: at => { const p = $('.bres', box); if (p) p.innerHTML = R.length ? `<b>${tell(R)}</b>${when ? ` ${when}` : ''}${R.length > n ? ` · מוצגים ${at * n + 1}–${Math.min(R.length, at * n + n)}` : ''}` : `לא נמצאו הרחקות ${when}.` } });
    };
    const pick = y => { from = y && `${y}-01-01`; to = y && `${y}-12-31`; $$('[data-dt]', box).forEach(i => { i.value = i.dataset.dt === 'from' ? from : to }); draw() };
    box.onclick = e => { const b = e.target.closest('[data-y]'); if (b) { pick(b.dataset.y); onYear?.(b.dataset.y) } };
    // a year that is still being typed (0002, 0020...) is not a date yet
    box.onchange = e => { const k = e.target.dataset.dt, v = e.target.value; if (!k || v && v < '1900') return; if (k === 'from') from = v; else to = v; draw(); onYear?.(year() || '') };
    draw(); return y => { if (filter && (!y || years.includes(y)) && year() !== y) pick(y) };
  }
  document.addEventListener('toggle', async e => {
    const d = e.target, key = d.dataset?.inc; if (!key || !d.isConnected) return; OPENI[d.open ? 'add' : 'delete'](key + (d.dataset.i ?? '')); if (!d.open || d.dataset.on) return; d.dataset.on = 1;
    const b = $('div', d); b.innerHTML = '<p class="smy-n">טוען…</p>';
    try { let L = await getData(`d/o/${key}.json`, 2, { cache: 'no-cache' }); if (d.dataset.i) L = L[+d.dataset.i];
      const me = d.dataset.i ? d.dataset.me : +d.dataset.me;
      // a guest has no page of their own, so the whole list is here; a member's is on their page, and here the last ones
      if (d.dataset.i) { incidents(b, L, me, { n: 5 }); if (L.length === 1) $('.inc', b).open = true }
      else b.innerHTML = `<ul class="lbsl orsl">${time1(L.length > 4 ? L.slice(0, 3) : L, me, L.length === 1 ? 1 : 0, L).join('')}</ul>` + (L.length > 4 ? `<p class="lby">אלה 3 האחרונות, מתוך ${tell(L)}.</p><a class="orall" href="#mk-${me}-order-list">לרשימה המלאה בעמוד של ${esc(person(me).name)} ←</a>` : '') } catch (x) { delete d.dataset.on; b.innerHTML = '<p class="smy-n">לא נטען. סגרו ופתחו שוב.</p>' }
  }, true);
  const TOPICS = [['', 'בקצרה'], ['order', 'סדר בדיונים'], ['votes', 'הצבעות'], ['together', 'שיתופי פעולה'], ['laws', 'חקיקה ומליאה']];
  async function insights(box, arg) {
    const at = TOPICS.some(t => t[0] === arg) ? arg : '';
    const [J, O] = await Promise.all([getData('d/insights.json', 2, { cache: 'no-cache' }), getData('d/order.json', 2, { cache: 'no-cache' }).catch(() => ({}))]), k = KN(), x = J[k]; if (!x) { box.innerHTML = '<p>אין עדיין תובנות לכנסת הזו.</p>'; return }
    const old = Object.keys(J).sort()[0], early = x.votes < 100, pl = x.plenum;
    const card = (cls, t, lead, body, note) => `<section class="ins ${cls}"><h2>${t}</h2><p class="x-lead">${lead}</p>${body}${note ? `<p class="inn">${note}</p>` : ''}</section>`;
    const few = (cls, L, n, tag, name) => paged(L, n, tag, cls, `ins${k}${name}`);
    const H = [], G = { order: [], votes: [], together: [], laws: [] }, top = [];
    const gate = (t, name, big, text, extra) => top.push(`<a class="ins insgate" href="#insights-${t}"><h2>${name}</h2><p class="x-lead"><b class="x-big">${big}</b> ${text}</p>${extra || ''}<span class="insgo">לפירוט ←</span></a>`);
    const face1 = (id, t) => { const p = person(id); return p ? `<span class="x-who">${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${t}</small></span></span>` : '' };
    const o = O[k]?.tot && O[k];
    if (o) { const L = o.mk.filter(m => person(m[0]) && m[1]), one = b => L.find(m => isCo(m[0], k) === b), c = one(true), p = one(false);
      gate('order', 'סדר בדיונים', `${fmt(o.tot.out || 0, 0)} הרחקות`, 'של חברי כנסת ואורחים מהמליאה ומהוועדות. הכי הרבה בכל צד:', `<span class="insf">${[[p, 'אופוזיציה'], [c, 'קואליציה']].filter(([m]) => m).map(([m, n]) => face1(m[0], `${n} · ${many(m[1], 'הרחקה אחת', 'שתי הרחקות', 'הרחקות')}`)).join('')}</span>`) }
    if (x.listed) gate('votes', 'הצבעות', `${x.loyal} מתוך ${x.listed}`, 'חברי כנסת לא הצביעו אף פעם נגד רוב הסיעה שלהם.', x.rebels[0] ? `<span class="insf">${face1(x.rebels[0].p, `הכי הרבה נגד הסיעה: ${times(x.rebels[0].n)}`)}</span>` : '');
    if (x.pairs[0]) gate('together', 'שיתופי פעולה', `${x.pairs[0].n} הצעות חוק`, 'הגיש יחד הזוג הבולט מקואליציה ומאופוזיציה:', `<span class="insf">${face1(x.pairs[0].a, '')}${face1(x.pairs[0].b, '')}</span>`);
    if (x.funnel[0]) gate('laws', 'חקיקה ומליאה', x.funnel[3] ? `1 מכל ${Math.round(x.funnel[0] / x.funnel[3])}` : fmt(x.funnel[0], 0), x.funnel[3] ? 'הצעות חוק פרטיות הפכה לחוק.' : 'הצעות חוק פרטיות הוגשו, ועוד אף אחת לא הפכה לחוק.', pl?.n ? `<p class="insp">${fmt(pl.n, 0)} ישיבות מליאה, ${fmt(pl.avg)} שעות בממוצע.</p>` : '');
    if (early && k !== old) H.push(`<p class="note">הכנסת ה-${k} רק התחילה: עד היום ${x.votes} הצבעות על חוקים בלבד, ולכן חלק מהתובנות עוד חסרות. <a href="#k${old}/insights">לתובנות של הכנסת ה-${old}, על ${fmt(J[old].votes, 0)} הצבעות ←</a></p>`);
    if (x.listed) G.votes.push(card('', 'מי הצביע נגד הסיעה שלו?', `<b class="x-big">${x.loyal} מתוך ${x.listed}</b> חברי הכנסת לא הצביעו אפילו פעם אחת נגד רוב הסיעה שלהם.`,
      x.rebels.length ? few('x-rk', x.rebels.map(r => `<li>${who(r.p)}<span class="v"><b>${r.n}</b><small>מתוך ${fmt(r.of, 0)} (${fmt(r.n / r.of * 100)}%)</small></span><details><summary>ההצבעות האחרונות</summary><ul>${r.last.map(([d, n, s, v]) => `<li>${dt(d)} · ${esc(s)} · <b>${SIDE(v)}</b> · ${esc(n)}</li>`).join('')}</ul></details></li>`), 5, 'ol', 'חברי כנסת') : '',
      'רק הצבעות על חוקים שבהן לפחות שני שלישים מהסיעה הצביעו יחד. הימנעות לא נספרת. ייתכנו גם טעויות הצבעה.'));
    if (x.pairs.length) G.together.push(card('', 'חברים מעבר לקווים', 'קואליציה ואופוזיציה שמגישות חוקים יחד: הזוגות עם הכי הרבה הצעות חוק משותפות.',
      few('x-pr', x.pairs.map(r => `<li><div>${who(r.a)}<i aria-hidden="true">+</i>${who(r.b)}</div><p><b>${r.n}</b> הצעות משותפות${r.laws ? `, <b>${r.laws === 1 ? 'אחת הפכה' : r.laws + ' הפכו'}</b> לחוק` : ''}${r.ex ? `<small>למשל: ${esc(r.ex)}</small>` : ''}</p></li>`), 5, 'ol', 'זוגות')));
    if (x.bridges.length) G.together.push(card('half', 'בוני הגשרים', 'חלק ההצעות שהגישו יחד עם מישהו מהצד השני.',
      `<ol class="br">${x.bridges.map(r => `<li>${who(r.p)}<span class="v"><b>${r.pct}%</b><small>${r.n} מתוך ${r.of}</small></span><span class="x-bar"><i style="width:${r.pct}%"></i></span></li>`).join('')}</ol>`));
    if (x.funnel[0]) { const F = x.funnel, L = ['הוגשו', 'עברו טרומית', 'עברו קריאה ראשונה', 'הפכו לחוק']; G.laws.push(card('half', 'הדרך של הצעת חוק פרטית', F[3] ? `רק <b class="x-big">1 מכל ${Math.round(F[0] / F[3])}</b> הצעות הפכה לחוק.` : 'עוד אף הצעה לא הפכה לחוק.',
      `<div class="fu">${F.map((n, i) => `<div><span>${L[i]}</span><span class="x-bar"><i style="width:${Math.max(1, Math.sqrt(n / F[0]) * 100)}%"></i></span><b>${fmt(n, 0)}</b></div>`).join('')}</div>`, 'אורך הפסים מוקטן (שורש) כדי שגם השלבים האחרונים ייראו. הצעות שמוזגו נספרות בנפרד.')) }
    if (x.close.length) G.votes.push(card('', 'ההצבעות הצמודות', 'הצבעות על חוקים שהוכרעו על חודו של קול.',
      few('clv', x.close.map(c => { const [f, a] = c.r, t = f + a; return `<li><p>${bill(c.b, c.id)}</p><small>${dt(c.d)} · ${esc(c.st)} · ${f > a ? 'עבר' : 'נפל'} על הפרש של ${Math.abs(f - a) === 1 ? 'קול אחד' : Math.abs(f - a) === 0 ? 'אפס קולות' : Math.abs(f - a) + ' קולות'}</small><div class="x-fa"><b>${f}</b><span><i style="width:${f / t * 100}%"></i></span><b>${a}</b></div></li>` }), 5, 'ul', 'הצבעות')));
    if (pl) { const h = pl.hour || [], mx = Math.max(...h, 1), tot = h.reduce((a, b) => a + b, 0), night = [22, 23, 0, 1, 2, 3, 4, 5].reduce((a, i) => a + (h[i] || 0), 0), top = h.indexOf(mx), order = [...Array(24).keys()].map(i => (i + 8) % 24);
      G.laws.push(card('', 'מתי הכנסת באמת מצביעה?', tot ? `<b class="x-big">${Math.round(night / tot * 100)}%</b> מההצבעות במליאה נערכו בין 22:00 ל-06:00. השעה העמוסה ביותר: ${String(top).padStart(2, '0')}:00.` : '',
        `${tot ? `<div class="hrs" role="img" aria-label="מספר ההצבעות בכל שעה">${order.map(i => `<div class="${i >= 22 || i < 6 ? 'x-n' : ''}" title="${String(i).padStart(2, '0')}:00 · ${h[i]} הצבעות"><i style="height:${h[i] / mx * 100}%"></i>${(i - 8 + 24) % 4 === 0 ? `<small>${String(i).padStart(2, '0')}</small>` : ''}</div>`).join('')}</div>` : ''}
        <div class="st4"><div><b>${fmt(pl.n, 0)}</b><small>ישיבות מליאה</small></div><div><b>${fmt(pl.hours, 0)}</b><small>שעות בסך הכול</small></div><div><b>${fmt(pl.avg)}</b><small>שעות לישיבה, בממוצע</small></div><div><b>${pl.night}</b><small>ישיבות שנמשכו אחרי חצות</small></div></div>
        <h3>הישיבות הארוכות ביותר</h3><ol class="x-lg">${pl.long.map(l => `<li><b>${span(l.h * 60)}</b><small>${dayName(l.start.slice(0, 10))}, ${dt(l.start)} · מ-${l.start.slice(11)} עד ${l.end.slice(11)}${l.end.slice(0, 10) > l.start.slice(0, 10) ? ' למחרת' : ''}</small></li>`).join('')}</ol>`)) }
    if (x.factions.length > 3 && !early) G.votes.push(card('', 'כמה כל סיעה מצביעה כאיש אחד', 'בכמה מהקולות הצביעו חברי הסיעה כמו הרוב שלה.',
      `<ul class="fc2">${x.factions.map(([f, pct]) => `<li>${plogo(f, 'sm')}<span>${esc(f)}</span><b>${fmt(pct)}%</b></li>`).join('')}</ul>`));
    const live = TOPICS.filter(([t]) => !t || (t === 'order' ? o : G[t].length));
    box.innerHTML = `<nav class="seg insn" aria-label="נושאי התובנות">${live.map(([t, l]) => `<a href="#insights${t ? '-' + t : ''}"${t === at ? ' aria-current="page"' : ''}>${l}</a>`).join('')}</nav>${at ? '' : H.join('')}${(at ? G[at] : top).join('') || (at === 'order' ? '' : '<p class="sub">עוד אין נתונים בנושא הזה.</p>')}`;
    if (at === 'order' && o) box.append(orderCard(o, k, k !== old && O[old] ? [`#k${old}/insights-order`, old] : null));
  }
  // how one person votes and with whom they work, on their own page
  function personBox(p, k) {
    const x = p.ins?.[k] || {};
    const L = [], nm = id => { const q = person(id); return q ? `<a href="#mk-${id}">${esc(q.name)}</a> <small>(${esc(q.k[k]?.faction || '')})</small>` : '' };
    if (x.n && !x.ag) L.push(`<li><b>אף פעם</b><span>לא ${gx(p, 'הצביע', 'הצביעה')} נגד רוב הסיעה ${gx(p, 'שלו', 'שלה')}, מתוך ${fmt(x.n, 0)} הצבעות על חוקים</span></li>`);
    if (x.other) L.push(`<li><b>${x.other[1]}%</b><span>הסכמה עם ${nm(x.other[0])}: מי שמחוץ לסיעה ומצביע הכי דומה ${gx(p, 'לו', 'לה')}</span></li>`);
    if (x.across && x.across[1] >= 5 && x.across[0] !== x.other?.[0]) L.push(`<li><b>${x.across[1]}%</b><span>הסכמה עם ${nm(x.across[0])}: ${gx(p, 'הקרוב', 'הקרובה')} ביותר ${gx(p, 'אליו', 'אליה')} מהצד השני</span></li>`);
    if (x.mix) L.push(`<li><b>${Math.round(x.mix[0] / x.mix[1] * 100)}%</b><span>מהצעות החוק ${gx(p, 'שלו', 'שלה')} הוגשו יחד עם הצד השני (${x.mix[0]} מתוך ${x.mix[1]})${x.mix[2] ? `. ${gx(p, 'השותף העיקרי', 'השותף העיקרי')}: ${nm(x.mix[2])}, ${x.mix[3]} הצעות` : ''}</span></li>`);
    // every vote against most of their own party, the last ones first
    const V = (x.last || []).map(([d, n, st, v, b]) => `<li><span class="vch"><span class="${v > 0 ? 'f' : 'a'}">${SIDE(v)}</span></span><div>${bill(n, b)}<small>${dt(d)} · ${esc(st)} · רוב הסיעה הצביע ${SIDE(-v)}</small></div></li>`);
    const own = V.length ? `<section class="box sec"><h3>${gx(p, 'הצביע', 'הצביעה')} נגד הסיעה <small>${times(x.ag)}, מתוך ${fmt(x.n, 0)} הצבעות על חוקים</small></h3><div class="agv">${paged(V, 5, 'ul')}</div><p class="inn">נספר רק כשלפחות שני שלישים מהסיעה הצביעו יחד. הימנעות לא נספרת, וייתכנו גם טעויות הצבעה. <a href="#insights-votes">מי עוד הצביע כך ←</a></p></section>` : '';
    return own + (L.length ? `<section class="box sec"><h3>${gx(p, 'עם מי הוא', 'עם מי היא')} מצביע${gx(p, '', 'ה')} ועובד${gx(p, '', 'ת')} <small>הכנסת ה-${k}</small></h3><ul class="pins">${L.join('')}</ul></section>` : '');
  }
  // order in the debates on one person's page: how often, beside their own side of the house, and what happened
  // each time; and, for whoever leads committees, how often they send others out
  async function orderBox(box, p, k, onYear) {
    // whether there is a list of incidents is known from the person's own data, so both files are asked for together
    const own = p.ord?.[k], get = () => getData(`d/o/${k}-${p.id}.json`, 2, { cache: 'no-cache' }), soon = own && (own[0] || own[3]) ? get() : null; soon?.catch(() => { });
    const x = (await getData('d/order.json', 2, { cache: 'no-cache' }))[k]; if (!x) { box.innerHTML = '<p class="sub">עוד אין נתונים לכנסת הזו.</p>'; return }
    const m = x.mk.find(r => r[0] === p.id) || [p.id, 0, 0, 0, 0, 0, 0, 0], [, o, c, w, , h, third, went] = m, s = sides(x, k).find(z => z.b === (bloc(p, k) === 'co' ? 'co' : 'op'));
    const L = o || h ? await (soon || get()) : [], n = (x.read.c || 0) + (x.read.p || 0);
    const g = (b, t) => `<div class="gauge"><b class="num">${b}</b><span>${t}</span></div>`;
    // a number beside its average: below it, above it, or at least twice it (when there are five cases or more).
    // the line under the number is the same scale for both, with the average marked on it
    const vs = (v, avg, t, whose, d = 0, cases = v) => {
      if (!avg) return g(fmt(v, d), t);
      const q = v / avg, lv = q >= 2 && cases >= 5 ? 'hi' : q > 1.1 ? 'up' : q >= .9 ? 'eq' : 'lo', top = Math.max(v, avg * 2);
      const say = !v ? 'מתחת לממוצע' : q >= 2 ? `פי ${fmt(q, q < 10 ? 1 : 0)} מהממוצע` : lv === 'eq' ? 'קרוב לממוצע' : `${fmt(Math.abs(q - 1) * 100, 0)}% ${q > 1 ? 'מעל הממוצע' : 'מתחת לממוצע'}`;
      return `<div class="gauge vs ${lv}"><b class="num">${fmt(v, d)}</b><span>${t}</span><div class="pbarx" aria-hidden="true"><i style="width:${(v / top * 100).toFixed(1)}%"></i><u style="inset-inline-start:${(avg / top * 100).toFixed(1)}%"></u></div><em>${say}</em><small>${whose}: ${fmt(avg, 1)}</small></div>`;
    };
    const mean = i => s.L.reduce((t, z) => t + z[i], 0) / Math.max(1, s.of), avgOf = `ממוצע ב${s.name}`;
    const led = x.cm?.l.find(r => r[0] === p.id), by = x.by.find(r => r[0] === p.id);
    const lead = !o && !c && !w ? `${gx(p, 'לא הורחק', 'לא הורחקה')} ו${gx(p, 'לא נקרא', 'לא נקראה')} לסדר באף אחת מ-${fmt(n, 0)} הישיבות שנבדקו.` : '';
    box.innerHTML = `<section class="box sec ordbox"><h3>הרחקות וקריאות לסדר <small>הכנסת ה-${k}</small></h3>
      ${o || c || w || h ? `<div class="gauges g4">${vs(o, mean(1), o === 1 ? 'הרחקה מדיון' : 'הרחקות מדיונים', avgOf)}${vs(c, mean(2), c === 1 ? 'קריאה לסדר' : 'קריאות לסדר', avgOf)}${vs(w, mean(3), w === 1 ? 'אזהרה לפני הרחקה' : 'אזהרות לפני הרחקה', avgOf)}${h ? g(fmt(h, 0), `${h === 1 ? 'הפסקת דיון' : 'הפסקות דיון'} ${gx(p, 'שגרם לה', 'שגרמה לה')} בלי ${gx(p, 'שהורחק', 'שהורחקה')}`.replace('לה בלי', h === 1 ? 'לה בלי' : 'להן בלי')) : ''}</div>` : ''}
      <p class="ordl">${lead}${third ? ` ${gx(p, 'הגיע', 'הגיעה')} לקריאה שלישית ב-${third === 1 ? 'ישיבה אחת' : `${third} ישיבות`}${went === third ? (third === 1 ? `, ${gx(p, 'והורחק', 'והורחקה')} ממנה` : `, ${gx(p, 'והורחק', 'והורחקה')} מכולן`) : went ? `, ${gx(p, 'והורחק', 'והורחקה')} מ-${went} מהן` : `, ${gx(p, 'ולא הורחק', 'ולא הורחקה')}`}.` : ''}</p>
      ${L.length ? '<div class="orlist"><h4 class="sh4">מה קרה בכל פעם</h4><div></div></div>' : ''}</section>
      ${led?.[2] || by?.[1] ? `<section class="box sec"><h3>${gx(p, 'כשהוא מנהל', 'כשהיא מנהלת')} את הישיבה</h3><div class="gauges g4">${led ? g(fmt(led[2], 0), `${led[2] === 1 ? 'הרחקה' : 'הרחקות'} ב-${fmt(led[1], 0)} ישיבות ועדה ${gx(p, 'שניהל', 'שניהלה')}`) + vs(led[3] * 10, x.cm.mean * 10, 'הרחקות לכל 10 ישיבות', 'ממוצע של יושבי הראש', 1, led[2]) : g(fmt(by[1], 0), `${by[1] === 1 ? 'הרחקה' : 'הרחקות'} ב-${by[4] === 1 ? 'ישיבה אחת' : `${fmt(by[4], 0)} ישיבות`} ${gx(p, 'שניהל', 'שניהלה')}`)}</div></section>` : ''}
      <p class="inn">מהפרוטוקולים הרשמיים, לפי כללים קבועים. האתר לא קובע מי צדק. <a href="#method">איך זה נספר ←</a> · <a href="#insights-order">השוואה לכל חברי הכנסת ←</a></p>`;
    // the address names the year on the screen (#mk-<id>-order-2025), or only leads to the list (-order-list)
    if (!L.length) return; const list = $('.orlist', box), year = incidents($('div', list), L, p.id, { n: 10, dates: true, onYear });
    box.show = item => { year(/^\d{4}$/.test(item) ? item : ''); requestAnimationFrame(() => list.scrollIntoView({ block: 'start' })) };
  }
  return { day, next, sessions, deco, schedule, insights, personBox, orderBox };
})();
