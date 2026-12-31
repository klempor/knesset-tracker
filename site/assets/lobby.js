'use strict';
/* The lobbyists' page, the page of one firm or lobbyist, and the lobbyists of one committee. Loaded only
   when it is needed. Data: d/lobbyists.json (pipeline/lobbyists.py), which joins the Knesset's list of
   lobbyists with the protocols. Nobody is called a lobbyist here without a ground for it, and the ground
   is written by every appearance. */
window.LOBBY = (() => {
  const { $, $$, esc, fmt, dt, billUrl, httpsU, safeUrl, getData, pager, nowK } = APP;
  let J = null, L = [], BYID = {}, FIRMS = [], ALONE = [], SES = [], CL = [], OUT = [], FL = [], tab = 'firms', q = '', top = 0, back = false;
  const url = u => safeUrl(httpsU(u));
  const n1 = (n, one, many) => n === 1 ? one : `${fmt(n, 0)} ${many}`;
  const flat = s => String(s || '').toLowerCase().replace(/["'׳״.,\-–()]/g, ' ').replace(/\s+/g, ' ').trim();
  const ref = x => '#lobbyists-' + encodeURIComponent(x);
  const TOLD = /(^|[^א-ת])[והל]?(שת?דל"?(ן|נית|נ(?=\/))|שלדן|שלדנית|לוביסטי?ת?)(?![א-ת])|לובינג/;
  const open = a => !a.lab && !TOLD.test(a.r || '');   // the list of those present does not say "lobbyist"

  // the sessions of these people, each once: [{ s, A: [who of them was there] }]
  const meets = X => { const M = new Map(); X.forEach(x => x.at.forEach(({ s, a }) => { if (!M.has(s.id)) M.set(s.id, { s, A: [] }); M.get(s.id).A.push(a) }));
    return [...M.values()].sort((a, b) => b.s.d.localeCompare(a.s.d)) };

  async function load() {
    if (J) return J;
    const R = await getData('d/lobbyists.json', 2, { cache: 'no-cache' });
    FL = R.fl.map(([k, n, c]) => ({ k, n, c: new Set(c) }));
    L = R.l; L.forEach(x => { BYID[x.id] = x; x.at = [] });
    SES = Object.entries(R.s).map(([id, s]) => ({ id: +id, ...s })).sort((a, b) => b.d.localeCompare(a.d));   // (an object's numeric keys come in their own order)
    const out = {};
    SES.forEach(s => s.lob.forEach(a => { const x = BYID[a.id]; if (x) x.at.push({ s, a }); else (out[a.as || a.n] ||= { n: a.as || a.n, at: [] }).at.push({ s, a }) }));
    OUT = Object.values(out).sort((a, b) => b.at.length - a.at.length || a.n.localeCompare(b.n, 'he'));
    const F = {}, C = {};
    L.filter(x => !x.left).forEach(x => {
      if (x.f) (F[x.f] ||= { n: x.f, l: [] }).l.push(x); else ALONE.push(x);
      x.c.forEach(c => { const k = C[c] ||= { n: c, by: new Map() }; const w = x.f || x.n; k.by.set(w, [...(k.by.get(w) || []), x]) });
    });
    FIRMS = Object.values(F).map(f => ({ ...f, c: [...new Set(f.l.flatMap(x => x.c))].sort((a, b) => a.localeCompare(b, 'he')), at: meets(f.l) }))
      .sort((a, b) => b.l.length - a.l.length || b.c.length - a.c.length || a.n.localeCompare(b.n, 'he'));
    FIRMS.forEach(f => f.l.sort((a, b) => b.at.length - a.at.length || a.n.localeCompare(b.n, 'he')));
    ALONE.sort((a, b) => b.at.length - a.at.length || b.c.length - a.c.length);
    CL = Object.values(C).sort((a, b) => b.by.size - a.by.size || a.n.localeCompare(b.n, 'he'));
    return J = R;
  }

  // ---- one appearance
  const WHY = {
    label: () => 'הוצג/ה כשדלן/ית בפרוטוקול',
    client: a => `השם ברשימת השדלנים, והגיע/ה מטעם לקוח ${a.cf ? 'של החברה' : 'רשום'}: ${a.c}`,
    firm: () => 'השם ברשימת השדלנים, והפרוטוקול מציין את חברת השדלנות',
    hand: () => 'השם ברשימת השדלנים, והזהות נבדקה ידנית',
    said: a => `השם ברשימת השדלנים, וכך הציג/ה את עצמו/ה בישיבה${a.c ? `: ${a.c}` : ''}`,
  };
  const words = a => a.w ? `${n1(a.w, 'מילה אחת', 'מילים')}${a.p >= 1 ? ` (${fmt(a.p, 0)}% מהדיון)` : ''}` : 'לא דיבר/ה לפי הפרוטוקול';
  const role = a => a.r ? `בפרוטוקול: "${esc(a.r)}"${a.on ? ' · באמצעים מקוונים' : ''}` : 'בפרוטוקול מופיע שם בלבד';
  const hid = a => open(a) ? `<span class="chip lbun">${a.self ? 'לא צוין ברשימת הנוכחים, נאמר בדיון' : 'לא צוין שמדובר בשדלן/ית'}</span>` : '';
  const topics = s => s.t.map(([t, b]) => `<li>${b ? `<a href="${esc(billUrl(b))}" target="_blank" rel="noopener">${esc(t)}</a>` : esc(t)}</li>`).join('');
  const doc = s => url(s.doc) ? `<a href="${esc(url(s.doc))}" target="_blank" rel="noopener">לפרוטוקול ↗</a>` : '';
  const person = a => { const x = BYID[a.id]; return `<a class="lbn" href="${ref(x ? x.id : a.as || a.n)}">${esc(x ? x.n : a.as || a.n)}</a>` };
  const appear = a => `<p class="lbr">${role(a)}</p><p class="lbm">${hid(a)}<span>${words(a)}</span></p>${a.q ? `<q>${esc(a.q)}</q>` : ''}<p class="lby">איך זוהה: ${esc(WHY[a.ev]?.(a) || '')}</p>`;
  // one session: a line, and what was said in it once it is opened
  const meet = many => ({ s, A }) => `<details class="lbv"><summary><time datetime="${esc(s.d.slice(0, 10))}"><i>${esc(dt(s.d).slice(0, 5))}</i>${esc(s.d.slice(0, 4))}</time><span><b>${esc(s.t[0]?.[0] || s.cn)}</b><small>${esc(s.cn)}${many ? ` · ${A.map(a => esc(BYID[a.id]?.n || a.n)).join(', ')}` : ''}</small></span></summary><div class="lbb">
      ${s.t.length > 1 ? `<h4>על סדר היום</h4><ul class="lbt">${topics(s)}</ul>` : ''}<ul class="lbsl">${A.map(a => `<li>${many ? `<p class="lbh">${person(a)}</p>` : ''}${appear(a)}</li>`).join('')}</ul>
      <p class="lbgo"><a href="#k${esc(s.k)}/committee-${esc(s.ci)}">${esc(s.cn)}, הכנסת ה-${esc(s.k)}</a>${s.t.length === 1 && s.t[0][1] ? `<a href="${esc(billUrl(s.t[0][1]))}" target="_blank" rel="noopener">להצעת החוק ↗</a>` : ''}${doc(s)}</p></div></details>`;

  // ---- the page of a firm, or of one lobbyist
  const chips = x => `${x.party ? `<span class="chip mv">חבר/ה בגוף הבוחר של ${esc(x.party)}</span>` : ''}${x.temp ? '<span class="chip">היתר זמני</span>' : ''}`;
  const TONE = 6, tone = n => [...n].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 997, 7) % TONE;   // the same person, the same colour
  const face = (n, big) => `<span class="lbi t${tone(n)}${big ? ' big' : ''}" aria-hidden="true">${esc(n.replace(/["'()]/g, '').split(/[\s-]+/).filter(Boolean).map(w => w[0]).slice(0, 2).join(''))}</span>`;
  const site = x => `<a href="https://main.knesset.gov.il/About/Lobbyist/Pages/LobbyistDetails.aspx?l_id=${x.id}" target="_blank" rel="noopener">לדף באתר הכנסת ↗</a>`;
  const met = n => n ? n1(n, 'ישיבה אחת', 'ישיבות') : 'לא זוהו ישיבות';
  const fig = (n, one, many) => `<div><b>${fmt(n, 0)}</b><span>${n === 1 ? one : many}</span></div>`;
  const sect = (h, t) => t && `<section class="lbz"><h2>${h}</h2>${t}</section>`;
  const SVG = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const ICON = {
    health: 'M20.8 5.6a5.4 5.4 0 0 0-7.7 0L12 6.7l-1.1-1.1a5.4 5.4 0 1 0-7.7 7.7L12 22l8.8-8.7a5.4 5.4 0 0 0 0-7.7M3.5 12H8l2-3 3 6 2-3h5.5',
    money: 'M3 21h18M5 21V10M9.7 21V10M14.3 21V10M19 21V10M12 3 3 8h18z', energy: 'M13 2 4 14h7l-1 8 9-12h-7z', build: 'M4 21V5l8-3v19M12 9l8 3v9M2 21h20M7 8h2M7 12h2M7 16h2M15.5 15h1.5',
    move: 'M5 17H3v-5l2-6h12l4 6v5h-2M9 17h6M3 12h18M7 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4M17 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4', media: 'M3 7h18v13H3zM8 2l4 5 4-5M10 11v5l4-2.5z',
    tech: 'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4', food: 'M12 22V9M12 13C7 13 5 10 5 6c5 0 7 3 7 7M12 9c0-4 2-6 7-7 0 5-2 7-7 7',
    trade: 'M5 8h14l1 13H4zM8.5 10V6a3.5 3.5 0 0 1 7 0v4', edu: 'M12 4 1 9l11 5 11-5zM5 11.5V17c4 3 10 3 14 0v-5.5M23 9v6', local: 'M3 21h18M5 21V9l7-6 7 6v12M10 21v-6h4v6M12 9h.01',
    social: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M2 21c0-5 3-7 7-7s7 2 7 7M16 3.5a4 4 0 0 1 0 7M18 14.5c3 .8 4 3 4 6.5', work: 'M3 8h18v12H3zM8 8V4h8v4M3 13h18', civic: 'M5 22V3M5 4c5-3 8 3 14 0v10c-6 3-9-3-14 0', other: 'M5 12h.01M12 12h.01M19 12h.01',
  };
  // the clients by what they deal in, the field with most of them first
  const field = (C, n = 8) => { const li = c => `<li>${esc(c)}</li>`;
    return FL.map(f => ({ ...f, c: C.filter(c => f.c.has(c)) })).filter(f => f.c.length).sort((a, b) => (a.k === 'other') - (b.k === 'other') || b.c.length - a.c.length)
      .map(f => `<div class="lbk1 f-${esc(f.k)}"><h3><i>${SVG(ICON[f.k] || ICON.other)}</i>${esc(f.n)}<b>${f.c.length}</b></h3><ul class="lbcl">${f.c.slice(0, n).map(li).join('')}</ul>${f.c.length > n + 1 ? `<details class="lbmore"><summary>עוד ${f.c.length - n}</summary><ul class="lbcl">${f.c.slice(n).map(li).join('')}</ul></details>` : f.c.slice(n).map(c => `<ul class="lbcl">${li(c)}</ul>`).join('')}</div>`).join('') };
  // how often: [[name, how many sessions]], out of `of`
  const tally = L => { const N = new Map(); L.forEach(x => N.set(x, (N.get(x) || 0) + 1)); return [...N].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'he')) };
  const bars = (cls, h, N, of, press) => { if (!N.length) return ''; const max = N[0][1], pc = n => Math.round(100 * n / of);
    return `<div class="lbst ${cls}"><h3>${h}</h3><p class="lbtop"><b>${esc(N[0][0])}</b><span>${met(N[0][1])}${of > N[0][1] ? ` מתוך ${fmt(of, 0)}` : ''}</span></p>${N.length > 1 ? `<ul>${N.slice(0, 6).map(([t, n]) => { const x = `<span>${esc(t)}</span><b>${fmt(n, 0)}</b><i><u style="width:${(100 * n / max).toFixed(1)}%"></u></i>`, tip = `${t}: ${fmt(n, 0)} מתוך ${fmt(of, 0)} ישיבות (${pc(n)}%)`;
      return `<li title="${esc(tip)}">${press ? `<button type="button" data-c="${esc(t)}">${x}</button>` : `<div>${x}</div>`}</li>` }).join('')}</ul>` : ''}${N.length > 6 ? `<p class="lby">ועוד ${N.length - 6}</p>` : ''}</div>` };
  // the titles the protocol gave a person in one session: there may be several
  const AS = [['יועץ/ת משפטי/ת', /יוע"?מ"?שי?ת?(?![א-ת])|(יועצ?ת?|יועץ|ייעוץ) ה?משפטית?/], ['מנכ"ל/ית', /מנכ"?לי?ת?(?![א-ת])/], ['יו"ר', /(^|[^א-ת])יו"ר/], ['קשרי ממשל', /קשרי ממשל|הקשר עם הכנסת/], ['נציג/ה', /(^|[^א-ת])נציגת?(?![א-ת])/],
    ['עו"ד', /(^|[^א-ת])(עו"ד|עורכת? דין)/], ['דובר/ת', /(^|[^א-ת])דוברת?(?![א-ת])/]];
  const titles = a => { const r = String(a.r || '').replace(/[״“”]/g, '"').replace(/משרד (עו"ד|עורכי דין)/g, ''), T = open(a) ? [] : ['שדלן/ית'];
    AS.forEach(([n, t]) => { if (t.test(r)) T.push(n) }); if (!T.includes('יועץ/ת משפטי/ת') && /(^|[^א-ת])יועצ?ת?ץ?(?![א-ת])/.test(r)) T.push('יועץ/ת');
    return T.length ? T : [r ? 'שם הארגון, בלי תפקיד' : 'שם בלבד'] };
  // whom this person spoke for in the most sessions: in one firm, each has clients of their own
  const forWhom = x => { const T = tally(meets([x]).flatMap(v => [...new Set(v.A.map(a => a.c).filter(Boolean))])); if (!T.length) return '';
    const short = c => c.length > 42 ? c.split(/ - |\(|,/)[0].trim() : c;
    return `<span class="lbwho"><small>${T.length > 2 ? 'הופיע/ה בעיקר בשם' : 'הופיע/ה בשם'}</small>${T.slice(0, 2).map(([c, n]) => `<em class="f-${esc(FL.find(f => f.c.has(c))?.k || 'other')}" title="${esc(`${c}: ${met(n)}`)}">${esc(short(c))}</em>`).join('')}</span>` };
  const mate = (x, f) => `<a class="lbf" href="${ref(x.id)}">${face(x.n)}<span class="lbx"><b>${esc(x.n)}</b><small>${met(x.at.length)}${x.c.length > f.c.length * .8 ? '' : ` · ${n1(x.c.length, 'לקוח אחד', 'לקוחות')}`}</small>${chips(x)}${forWhom(x)}</span></a>`;
  // f: a firm; x: a lobbyist; o: one who is not in the list
  function entity(box, { f, x, o }) {
    const V = f ? f.at : meets([x || o]), C = f ? f.c : x?.c || [], name = (f || x || o).n;
    const sub = o ? 'הוצג/ה כשדלן/ית בפרוטוקול, ולא נמצא/ת ברשימת השדלנים הנוכחית' : f ? 'חברת שדלנות' : x.left ? `לא ברשימת השדלנים מאז ${esc(dt(x.left))}` : x.f ? `שדלן/ית ב<a href="${ref(x.f)}">${esc(x.f)}</a>` : 'שדלן/ית עצמאי/ת';
    const K = tally(V.map(v => v.s.cn)), B = tally(V.flatMap(v => [...new Set(v.A.map(a => a.c).filter(Boolean))])), pick = V.length > 6 && K.length > 1;
    box.innerHTML = `<a class="back" href="#lobbyists">→ כל השדלנים</a>
      <header class="lbhd">${face(name, 1)}<div><h1>${esc(name)}</h1><p class="sub">${sub}</p>${x ? `<p class="lbgo">${chips(x)}${site(x)}</p>` : ''}</div>
      <div class="lbnum">${f ? fig(f.l.length, 'שדלן/ית', 'שדלנים') : ''}${o ? '' : fig(C.length, 'לקוח', 'לקוחות')}${fig(V.length, 'ישיבת ועדה', 'ישיבות ועדה')}${fig(K.length, 'ועדה', 'ועדות')}</div></header>
      ${V.length ? `<div class="lbsts">${bars('s-c', f ? 'הוועדות שבהן הכי נוכחים' : 'הוועדות עם הכי הרבה נוכחות', K, V.length, pick)}${f ? '' : bars('s-t', 'בתור מה הוצג/ה', tally(V.flatMap(v => [...new Set(v.A.flatMap(titles))])), V.length)}${bars('s-b', f ? 'בשם מי הופיעו' : 'בשם מי הופיע/ה', B, V.length)}</div>` : ''}
      ${C.length ? sect('הלקוחות', `<div class="lbks">${field(C)}</div>`) : ''}
      ${f ? sect(f.l.length === 1 ? 'השדלן/ית' : 'השדלנים', `<div class="lbg">${f.l.map(y => mate(y, f)).join('')}</div>`) : ''}
      ${sect('פעילות בוועדות', V.length ? `${pick ? `<div class="lbflt" id="lbAct">${[['', V.length], ...K.slice(0, 6)].map(([c, n]) => `<button type="button" data-c="${esc(c)}">${esc(c || 'כל הוועדות')} <small>${n}</small></button>`).join('')}</div>` : ''}<div class="lbvs"></div>` : '<p class="sub">לא זוהו ישיבות.</p>')}`;
    const put = c => { const e = $('.lbvs', box); if (!e) return; $$('.lbflt button', box).forEach(y => y.setAttribute('aria-pressed', y.dataset.c === c));
      pager(e, V.filter(v => !c || v.s.cn === c).map(meet(!!f && f.l.length > 1)), { n: 10, step: 30, word: 'ישיבות', key: `lbv${name}|${c}` }) };
    $$('.lbflt button', box).forEach(b => b.addEventListener('click', () => put(b.dataset.c)));
    $$('.lbst button', box).forEach(b => b.addEventListener('click', () => { put(b.dataset.c); $('#lbAct').scrollIntoView({ block: 'start' }) }));   // a committee's bar opens its sessions
    put(''); return name;
  }

  // ---- the list
  const TOO = { 'הוט': 'hot', 'יס': 'yes', 'מקס': 'max', 'בריטיש': 'british' };   // written in English in the list
  const hit = s => !q || q.split(' ').every(w => flat(s).includes(w)) || (TOO[q] && flat(s).split(' ').includes(TOO[q]));
  // what was searched for, when it is not the name on the card
  const some = (L, one, many) => L.length ? `<small class="lbq">${L.length === 1 ? one : many}: ${L.slice(0, 3).map(esc).join(' · ')}${L.length > 3 ? ` ועוד ${L.length - 3}` : ''}</small>` : '';
  const why = (n, c) => !q || hit(n) ? '' : some(c.filter(hit), 'לקוח', 'לקוחות');
  const firm = f => `<a class="lbf" href="${ref(f.n)}"><span class="lbno"><b>${f.l.length}</b><small>${f.l.length === 1 ? 'שדלן/ית' : 'שדלנים'}</small></span><span class="lbx"><b>${esc(f.n)}</b><small>${n1(f.c.length, 'לקוח אחד', 'לקוחות')} · ${met(f.at.length)}</small>${why(f.n, f.c)}</span></a>`;
  const solo = x => `<a class="lbf" href="${ref(x.id)}">${face(x.n)}<span class="lbx"><b>${esc(x.n)}</b><small>${n1(x.c.length, 'לקוח אחד', 'לקוחות')} · ${met(x.at.length)}</small>${why(x.n, x.c)}${forWhom(x)}</span></a>`;
  const worker = x => `<a class="lbf" href="${ref(x.id)}">${face(x.n)}<span class="lbx"><b>${esc(x.n)}</b><small class="lbfn">${esc(x.f)}</small><small>${n1(x.c.length, 'לקוח אחד', 'לקוחות')} · ${met(x.at.length)}</small>${forWhom(x)}</span></a>`;
  const other = o => `<a class="lbf" href="${ref(o.n)}">${face(o.n)}<span class="lbx"><b>${esc(o.n)}</b><small>${met(o.at.length)}</small></span></a>`;
  const client = c => `<li class="lbk"><b>${esc(c.n)}</b><p>${[...c.by].map(([w, X]) => `<a href="${ref(X[0].f || X[0].id)}">${esc(w)}</a>`).join(' · ')}</p></li>`;
  function lists() {
    const B = $('#lbList'), none = '<p class="sub">לא נמצא. נסו חלק מהשם.</p>';
    if (tab === 'clients') {
      const C = CL.filter(c => hit(c.n));
      B.innerHTML = C.length ? '<ul class="lbcls"></ul>' : none; if (C.length) pager($('.lbcls', B), C.map(client), { n: 30, step: 60, word: 'לקוחות', key: 'lbc' + q });
      return;
    }
    // a search for a person finds the person, and not the firm they work in
    const M = q ? L.filter(x => x.f && !x.left && hit(x.n)) : [], F = FIRMS.filter(f => hit(f.n) || f.c.some(hit)), A = ALONE.filter(x => hit(x.n) || x.c.some(hit)), O = OUT.filter(o => hit(o.n));
    B.innerHTML = `${M.length ? `<h2 class="lbh2">שדלנים</h2><div class="lbg">${M.map(worker).join('')}</div>` : ''}${F.length ? `<h2 class="lbh2">חברות</h2><div class="lbg">${F.map(firm).join('')}</div>` : ''}${A.length ? `<h2 class="lbh2">שדלנים עצמאיים</h2><div class="lbg">${A.map(solo).join('')}</div>` : ''}
      ${O.length ? `<details class="lbout"${q ? ' open' : ''}><summary>הוצגו כשדלנים בוועדות, ולא נמצאים ברשימה הנוכחית <small>${O.length}</small></summary><div class="lbg"></div></details>` : ''}${M.length + F.length + A.length + O.length ? '' : none}`;
    if (O.length) pager($('.lbout .lbg', B), O.map(other), { n: 20, step: 50, word: 'אנשים', key: 'lbo' + q });
  }
  function main(box) {
    const now = L.filter(x => !x.left);
    box.innerHTML = `<div class="figs lbfig">${fig(now.length, 'שדלן רשום', 'שדלנים רשומים')}${fig(FIRMS.length, 'חברת שדלנות', 'חברות שדלנות')}${fig(CL.length, 'לקוח', 'לקוחות')}${fig(SES.length, 'ישיבת ועדה עם שדלנים', 'ישיבות ועדה עם שדלנים')}</div>
      <div class="kfind"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg><input id="lbQ" type="search" autocomplete="off" placeholder="חיפוש שדלן, חברה או לקוח" aria-label="חיפוש שדלן, חברה או לקוח"></div>
      <div class="seg" id="lbTabs">${[['firms', 'חברות ושדלנים'], ['clients', 'לקוחות']].map(([k, l]) => `<button type="button" data-t="${k}" aria-pressed="${k === tab}">${l}</button>`).join('')}</div>
      <div id="lbList"></div>
      <p class="lbsrc">רשימת השדלנים: <a href="${esc(url(J.source) || '#method')}" target="_blank" rel="noopener">אתר הכנסת</a>, ${esc(dt(J.fetched))} · <a href="#method" data-goto="mLobby">איך מזהים שדלנים בישיבות</a></p>`;
    $('#lbQ').value = q;
    $$('#lbTabs button').forEach(b => b.addEventListener('click', () => {
      tab = b.dataset.t; $$('#lbTabs button').forEach(y => y.setAttribute('aria-pressed', y === b)); lists();
      history.replaceState(null, '', location.hash.replace(/lobbyists.*$/, tab === 'clients' ? 'lobbyists-clients' : 'lobbyists'));   // so that "back" returns to it
    }));
    let wait = 0; $('#lbQ').addEventListener('input', e => { clearTimeout(wait); wait = setTimeout(() => { q = flat(e.target.value); lists() }, 120) });
    $('#lbList').addEventListener('click', e => { if (e.target.closest('a')) top = scrollY });
    lists();
  }
  // whoever comes back from a firm finds the list as they left it; whoever comes from another page, a new one
  addEventListener('hashchange', () => { if (!/^#(k\d+\/)?lobbyists/.test(location.hash)) back = false });
  // #lobbyists, #lobbyists-clients, #lobbyists-<id>, #lobbyists-<the name of a firm, or of one who is not in the list>
  async function page(box, arg) {
    await load();
    const x = BYID[arg], f = !x && FIRMS.find(y => y.n === arg), o = !x && !f && OUT.find(y => y.n === arg), is = x || f || o;
    $('#v-lobbyists .ph').hidden = !!is;
    if (is) { back = true; return entity(box, { f, x, o }) }
    if (!back) { q = ''; top = 0 }
    tab = arg === 'clients' ? arg : 'firms'; main(box);
    if (back && top) { const y = top; requestAnimationFrame(() => scrollTo(0, y)) }
    back = false;
  }

  // ---- on a committee's page: who came to it most
  async function committee(id, k) {
    await load();
    const S = SES.filter(s => String(s.ci) === String(id) && s.k === String(k)); if (!S.length) return '';
    const P = {}; S.forEach(s => s.lob.forEach(a => { (P[a.id || a.as || a.n] ||= { a, n: 0 }).n++ }));
    const R = Object.values(P).sort((a, b) => b.n - a.n), li = ({ a, n }) => `<li><span>${person(a)}<small>${BYID[a.id] ? esc(BYID[a.id].f || 'שדלן/ית עצמאי/ת') : `${esc(a.r || '')} · לא ברשימה הנוכחית`}</small></span><b>${n1(n, 'ישיבה אחת', 'ישיבות')}</b></li>`;
    return `<section class="box lbcm"><h3>שדלנים בוועדה <small>הכנסת ה-${esc(k)} · זוהו ב${S.length === 1 ? 'ישיבה אחת' : `-${S.length} ישיבות`}</small></h3><ul>${R.slice(0, 8).map(li).join('')}</ul>${R.length > 8 ? `<details class="lbmore"><summary>עוד ${R.length - 8}</summary><ul>${R.slice(8).map(li).join('')}</ul></details>` : ''}<p class="lby"><a href="#lobbyists">לכל השדלנים ←</a></p></section>`;
  }
  return { page, committee, load, rows: () => L.filter(x => !x.left).map(x => ({ ...x, at: x.at })), all: () => SES, name: a => BYID[a.id]?.n || a.n, why: a => WHY[a.ev]?.(a) || '' };
})();
