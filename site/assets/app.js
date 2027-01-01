'use strict';
/* בית הנבחרים – the whole site in one script. No build step, no dependencies.
   Data: d/core.json first, d/p/<id>.json for a person's page and d/more.json in the background, all cut
   from data.json by pipeline/split_data.py; portraits in img/f (faces) and img/p (portraits). */
(() => {

// ---------- site settings (edit these) ----------
const SITE = {
  name: 'בית הנבחרים',
  contact: '',          // e-mail for journalists and partner organisations, e.g. 'press@example.org'
};

// ---------- tiny helpers ----------
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const NF = {}, nf = d => NF[d] ??= new Intl.NumberFormat('he-IL', { maximumFractionDigits: d }); // kept: building one is slow
const fmt = (n, d = 1) => n == null || isNaN(n) ? '—' : nf(d).format(Number(n));
const nowIL = () => new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Jerusalem' }).replace(' ', 'T').slice(0, 16);
const dt = s => s ? String(s).slice(0, 10).split('-').reverse().join('.') : '';
const nis = n => n == null ? '—' : '₪' + nf(0).format(Math.round(n));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const f2 = v => (+v).toFixed(2);
const initials = n => { const w = String(n || '').replace(/["'׳״]/g, '').split(/\s+/).filter(Boolean); return (w[0]?.[0] || '') + (w.length > 1 ? w[w.length - 1][0] : '') };
const safeUrl = u => /^https:\/\//.test(u || '') ? u : null;
const gx = (p, m, f) => p && p.female ? f : m;
const hoverable = () => matchMedia('(hover:hover) and (pointer:fine)').matches;
const sheetMode = () => matchMedia('(hover:none),(max-width:640px)').matches;
// a filter changes what the page shows, not where the reader stands: the next draw leaves this element where it was
// on the screen, also when something above it came or went
let STAY = null, VIA = false, BACK = false; const LEFT = {};   // VIA: a link was pressed. BACK: this page was reached by going back. LEFT: where each page was left
const goStay = (h, el) => { STAY = { el, top: el.getBoundingClientRect().top }; go(h) };
const via = () => { VIA = true; setTimeout(() => { VIA = false }, 300) };   // (a press may lead nowhere)
const go = h => { if (location.hash !== h) { via(); location.hash = h } else route() };
const toast = t => { const el = document.createElement('div'); el.className = 'toast'; el.textContent = t; document.body.append(el); setTimeout(() => el.remove(), 2400) };
const pageUrl = h => location.origin + location.pathname + h;
// people have small static pages (p/<id>.html) whose link previews show their own card on WhatsApp, Facebook and X
const shareUrl = id => D?.pages ? location.origin + location.pathname.replace(/[^/]*$/, '') + 'p/' + id + '.html' : pageUrl('#mk-' + id);

const POS = { 29: 'יו"ר הקואליציה', 30: 'יו"ר הקואליציה', 31: 'משנה לראש הממשלה', 39: 'שר', 57: 'שרה', 40: 'סגן שר', 59: 'סגנית שר', 285079: 'סגן שר', 285080: 'סגנית שר', 41: 'יו"ר ועדה', 45: 'ראש הממשלה', 50: 'סגן ראש הממשלה', 65: 'סגנית ראש הממשלה', 51: 'מ"מ ראש הממשלה', 73: 'ראש הממשלה החילופי', 70: 'סגן יו"ר הכנסת', 71: 'סגנית יו"ר הכנסת', 122: 'יו"ר הכנסת', 123: 'יו"ר הכנסת', 130: 'ראשת האופוזיציה', 131: 'ראש האופוזיציה', 285078: 'יו"ר הכנסת הזמני' };
const ML = { vote: 'השתתפות בהצבעות', cmtRate: 'נוכחות בוועדות שהוא חבר בהן', cmtCount: 'ישיבות ועדה (בכל הוועדות)', bills: 'הצעות חוק (יוזם ראשון)', advanced: 'הצעות שהתקדמו (טרומית וחוקים)', prelim: 'הצעות שעברו טרומית', laws: 'חוקים שעברו', queries: 'שאילתות', motions: 'הצעות לסדר היום', chair: 'ניהול ועדה', presence: 'נוכחות במשכן', answer: 'מענה לשאילתות', speed: 'מהירות מענה' };
const U = { vote: v => fmt(v) + '%', cmtRate: v => fmt(v) + '%', cmtCount: v => fmt(v) + ' לחודש', bills: v => fmt(v) + ' לחודש', advanced: v => fmt(v, 2) + ' לחודש', prelim: v => fmt(v, 2) + ' לחודש', laws: v => fmt(v, 2) + ' לחודש', queries: v => fmt(v, 2) + ' לחודש', motions: v => fmt(v, 2) + ' לחודש', chair: v => fmt(v * 100, 0) + '% מהזמן', presence: v => fmt(v) + ' שעות בשבוע', answer: v => fmt(v) + '%', speed: v => fmt(v, 0) + ' ימים' };
const PAL = ['#0A3542', '#507282', '#9F2214', '#855914', '#B25538', '#737144', '#7895A4', '#3c6e47', '#6b4c9a', '#b07b1e', '#2d6a8a', '#8a3d62', '#4f7d2c', '#a34a28', '#36557a'];
const IC = {
  email: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>',
  phone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>',
  web: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
  share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>',
  vs: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3v18M16 3v18M3 8h5M16 16h5"/></svg>',
  ext: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
};

// ---------- data ----------
let D, P = [], BY = {}, PARTY = [], NOW, CUR, ERA = null, NMNOW = {}, NM = {}, FC = {}, GOV = [], GOVBY = {}, BILLS = {}, PHOTO = new Set(), LIVE = null, VOTEPCT = {}, SM = {}, SEATS = {}, LOGO = {};
const face = id => PHOTO.has(+id) ? `img/f/${id}.webp` : null;
// a face in the plenum drawing: cut from the one small picture of all the sitting members (img/now.webp),
// so that a hall of 120 faces is one file; a face that is not in it (the archive) is a file of its own
const FACES = document.getElementById('dFaces')?.getAttribute('href');
const svgFace = (id, x, y, w, cls = '', whole = false) => {
  const n = whole ? -1 : (D.sprite?.ids || []).indexOf(+id), c = D.sprite?.cols;
  if (n < 0) return face(id) ? `<image ${cls ? `class="${cls}" ` : ''}href="${face(id)}" x="${f2(x)}" y="${f2(y)}" width="${f2(w)}" height="${f2(w)}" clip-path="url(#cc)" preserveAspectRatio="xMidYMid slice"/>` : '';
  return `<svg ${cls ? `class="${cls}" ` : ''}x="${f2(x)}" y="${f2(y)}" width="${f2(w)}" height="${f2(w)}" viewBox="0 0 64 64"><g clip-path="url(#cf)"><image href="${FACES}" x="${-64 * (n % c)}" y="${-64 * Math.floor(n / c)}" width="${64 * c}" height="${64 * Math.ceil(D.sprite.ids.length / c)}"/></g></svg>`;
};
// the same for a small round face in the page
const htmlFace = id => { const n = (D.sprite?.ids || []).indexOf(+id), c = D.sprite?.cols, r = n < 0 ? 0 : Math.ceil(D.sprite.ids.length / c); return n < 0 ? (face(id) ? `<img src="${face(id)}" alt="" loading="lazy">` : '') : `<i class="fs" style="background:url(${FACES}) ${f2(n % c / (c - 1) * 100)}% ${f2(r > 1 ? Math.floor(n / c) / (r - 1) * 100 : 0)}% / ${c * 100}% auto"></i>` };
const portrait = id => PHOTO.has(+id) ? `img/p/${id}.webp` : null;
const hashCol = n => { let h = 0; for (const c of n || '') h = (h * 31 + c.charCodeAt(0)) >>> 0; return PAL[h % PAL.length] };
const fcol = name => FC[name]?.color || PARTY.find(x => x.name === name && x.color)?.color || hashCol(name);
const latestK = p => Object.keys(p.k || {}).sort().pop();
const curFaction = p => NM[p.id]?.faction || GOVBY[p.id]?.faction || (latestK(p) ? p.k[latestK(p)].faction : '') || '';
const pcol = p => fcol(curFaction(p));
// the latest full score; an interim score of a new Knesset only when there is nothing else
const bestScore = p => { const ks = Object.keys(p.k || {}).sort().reverse().filter(k => p.k[k].score != null); const k = ks.find(z => !p.k[z].interim) || ks[0]; return k ? { s: p.k[k].score, k, interim: !!p.k[k].interim, t: p.k[k].track } : null };
const scol = s => s == null ? 'var(--mute)' : s >= 66 ? 'var(--good)' : s <= 33 ? 'var(--bad)' : 'var(--mid)';
const heat = s => { if (s == null) return '#8492a6'; const t = clamp(s / 100, 0, 1); const a = [226, 80, 60], b = [238, 186, 64], c = [40, 190, 128]; const m = t < .5 ? a.map((v, i) => v + (b[i] - v) * t * 2) : b.map((v, i) => v + (c[i] - v) * (t - .5) * 2); return `rgb(${m.map(Math.round).join(',')})` };
const isDeputy = g => (g.titles || []).length > 0 && (g.titles || []).every(t => /^(סגן|סגנית) (שר|השר|שרת|השרה)/.test(t));
const serving = p => !!NMNOW[p.id];
// the Knesset being viewed: the current one, or an earlier one from the archive (see setEra)
const KN = () => CUR.knesset;
const ARCH = () => CUR.knesset !== NOW.knesset;
const isInterim = k => P.some(p => p.k[k]?.interim && p.k[k].score != null);
const fullScored = k => hasScores(k) && !isInterim(k);
const years = k => k === NOW.knesset ? `${(CUR.since || P.map(p => p.k[k]?.mkFrom).filter(Boolean).sort()[0] || '').slice(0, 4)}–היום` : (() => { const xs = P.map(p => p.k[k]).filter(Boolean); return `${xs.map(x => x.mkFrom).sort()[0].slice(0, 4)}–${xs.map(x => x.mkTo).sort().pop().slice(0, 4)}` })();
const intTag = (k, short) => isInterim(k) ? (short ? ' (ביניים)' : ' · ציון ביניים') : '';

const av = (p, cls = '', col) => { const c = col || pcol(p); const f = face(p.id); return `<span class="av ${cls}" style="--c:${esc(c)}" aria-hidden="true">${f ? `<img src="${f}" alt="" loading="lazy" decoding="async">` : esc(initials(p.name))}</span>` };
const ring = (s, cls = '') => `<span class="ring ${cls}${s == null ? ' none' : ''}" style="--p:${s == null ? 0 : f2(clamp(s, 0, 100))};--rc:${heat(s)}" role="img" aria-label="${s == null ? 'אין ציון' : 'ציון ' + Math.round(s) + ' מתוך 100'}"><i class="arc"></i><b>${s == null ? '—' : Math.round(s)}</b></span>`;
// three groups: the coalition, those between the blocs (support from outside / abstain / unaffiliated), the opposition
const grp = c => c === true ? 'co' : c === 'outside' || c === 'neutral' ? 'out' : c === 'mixed' ? 'mixed' : 'op';
const GRPL = { co: 'קואליציה', out: 'בין הגושים', op: 'אופוזיציה', mixed: 'חלקה בקואליציה' };
const sideLabel = m => m ? (grp(m.coalition) === 'out' && m.coalNote?.label) || GRPL[grp(m.coalition)] : '';
const sideChip = m => !m || m.nonMk ? '' : `<span class="chip ${grp(m.coalition)}">${esc(sideLabel(m))}</span>`;
const logoOf = name => LOGO[name] || PARTY.find(x => x.name === name && x.logo)?.logo || null;
const plogo = (name, cls = '') => { const l = logoOf(name); return l ? `<span class="plogo ${cls}"><img src="${esc(l)}" alt="${esc(name)}" loading="lazy"></span>` : `<span class="pdot ${cls}" style="--c:${esc(fcol(name))}"></span>` };
// the first composite score of a new Knesset comes after half a year of data
const SCD = {}, scoreDate = k => SCD[k] ??= (() => { const fr = P.map(p => p.k[k]?.mkFrom).filter(Boolean).sort()[0]; if (!fr) return ''; const d = new Date(fr); d.setDate(d.getDate() + 183); return d.toLocaleDateString('he-IL', { month: 'long', year: 'numeric' }) })();
const hasScores = k => P.some(p => p.k[k]?.score != null);
const chipsFor = (p, max = 3) => { const m = NM[p.id], g = GOVBY[p.id]; let h = sideChip(m); if (m?.inGov || g) h += `<span class="chip gov">${isDeputy(g || {}) ? 'סגן/ית שר' : 'בממשלה'}</span>`; if (m?.moved) h += `<span class="chip mv">${gx(p, 'עבר סיעה', 'עברה סיעה')}</span>`; if (g && !m) h += `<span class="chip">${gx(p, 'אינו חבר כנסת', 'אינה חברת כנסת')}</span>`; (m?.badges || []).filter(b => !g || !(g.titles || []).includes(b)).slice(0, max).forEach(b => h += `<span class="chip gd">${esc(b)}</span>`); return h };
const roleLine = p => { const g = GOVBY[p.id], m = NM[p.id]; if (g) return (g.titles || [g.roles]).join(' · '); if (m?.primary) return m.primary; return '' };

// ---------- shared SVG defs (gradients and the circle clip used for every portrait) ----------
document.body.insertAdjacentHTML('afterbegin', `<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
<clipPath id="cc" clipPathUnits="objectBoundingBox"><circle cx=".5" cy=".5" r=".5"/></clipPath><clipPath id="cf"><circle cx="32" cy="32" r="32"/></clipPath>
<radialGradient id="gFloor" cx="50%" cy="38%" r="62%"><stop offset="0" stop-color="#21507f"/><stop offset=".55" stop-color="#173b61"/><stop offset="1" stop-color="#0e2540"/></radialGradient>
<radialGradient id="gSeat" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="#4a84bd"/><stop offset="1" stop-color="#1d4370"/></radialGradient>
<linearGradient id="gStone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f3ead8"/><stop offset="1" stop-color="#d6c6a6"/></linearGradient>
<pattern id="pStone" width="24" height="8" patternUnits="userSpaceOnUse"><path d="M0 .2H24M0 4.2H24M6 .2V4.2M18 4.2V8.2" stroke="#b6a17a" stroke-width=".35" fill="none"/></pattern>
<linearGradient id="gPanel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4a2f1b"/><stop offset="1" stop-color="#2c1a0e"/></linearGradient>
<radialGradient id="gCarpet" cx="50%" cy="45%" r="70%"><stop offset="0" stop-color="#1d3553"/><stop offset="1" stop-color="#0b1626"/></radialGradient>
<linearGradient id="gTable" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#93593a"/><stop offset=".5" stop-color="#74432a"/><stop offset="1" stop-color="#55301b"/></linearGradient>
<linearGradient id="gLeather" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a271c"/><stop offset="1" stop-color="#1b110b"/></linearGradient>
<linearGradient id="gFlag" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#e4e8ef"/><stop offset=".5" stop-color="#fff"/><stop offset=".75" stop-color="#dfe3ea"/><stop offset="1" stop-color="#fff"/></linearGradient>
<filter id="fBlur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="12"/></filter>
</defs></svg>`);

// menorah emblem, drawn around (cx,cy) at scale s (1 = 20 units tall)
const menorah = (cx, cy, s, col, sw = .9) => { let h = `<g fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round">`; const top = cy - 10 * s; h += `<path d="M${cx} ${top}V${cy + 7 * s}M${cx - 6 * s} ${cy + 8 * s}H${cx + 6 * s}"/>`; for (const r of [3.2, 6.4, 9.6]) h += `<path d="M${f2(cx - r * s)} ${top}A${f2(r * s)} ${f2(r * s)} 0 0 0 ${f2(cx + r * s)} ${top}"/>`; h += '</g>'; for (const r of [-9.6, -6.4, -3.2, 0, 3.2, 6.4, 9.6]) h += `<circle cx="${f2(cx + r * s)}" cy="${f2(top - 1.2 * s)}" r="${f2(.9 * s)}" fill="${col}"/>`; return h };

// ======================================================================================
// THE PLENUM
// Every MK sits at the seat number on their page on the Knesset website; seat positions
// were measured from the Knesset's own seat diagrams. Seat 1 = Speaker; the ministers sit
// around the government table (see tableSeats).
// ======================================================================================
const VB = { x: -10, y: -36, w: 300, h: 322 };
const HC = { x: 140, y: 125 };
let MODE = 'faction', HI = null, PIN = null, Z = { k: 1, x: 0, y: 0 }, PULSE = null;

// The government table: the ministers sit along the outside of the U in the government's protocol
// order, the PM in the middle of the curve facing the Speaker, then alternating to each side.
// (Seats 2–28 of the Knesset chart are updated only weeks after a new government is formed.)
const U_L = 109, U_R = 170, U_TOP = 49, U_Y = 149, U_RX = 30.5, U_RY = 27;
function tableSeats(n) {
  const pts = []; for (let i = 0; i <= 200; i++) pts.push([U_L, U_TOP + (U_Y - U_TOP) * i / 200, 'l']);
  for (let i = 1; i <= 200; i++) { const t = Math.PI - Math.PI * i / 200; pts.push([139.5 + U_RX * Math.cos(t), U_Y + U_RY * Math.sin(t), 'a']) }
  for (let i = 1; i <= 200; i++) pts.push([U_R, U_Y - (U_Y - U_TOP) * i / 200, 'r']);
  const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const L = cum[cum.length - 1], sp = n > 1 ? Math.min(12.8, (L - 8) / (n - 1)) : 0;
  const at = s => { let i = cum.findIndex(c => c >= s); if (i < 0) i = pts.length - 1; const [x, y, w] = pts[i]; return { x: +x.toFixed(2), y: +y.toFixed(2), f: w === 'l' ? [117, y] : w === 'r' ? [163, y] : [139.5, U_Y] } };
  return Array.from({ length: n }, (_, i) => { const k = Math.ceil(i / 2), off = i === 0 ? 0 : (i % 2 ? 1 : -1) * k; return at(L / 2 + off * sp) });
}
// who sits where: the ministers who are MKs around the government table, every other member in their
// seat. Ministers who are not MKs do not sit in the plenum's member seats; they are in the cabinet room.
// For an earlier Knesset (the archive) the seats are not on record, so each party is seated together
// in a wedge, the coalition on one side and the opposition on the other, as the hall is arranged.
function layout() {
  const S = CUR.seatMap.seats, out = [];
  const table = (CUR.table || []).filter(pid => NM[pid]); const T = tableSeats(table.length);
  table.forEach((pid, i) => { const m = NM[pid]; out.push({ pid, m, key: 't' + i, x: T[i].x, y: T[i].y, f: T[i].f, table: true, r: i === 0 ? 5.9 : 5.4, pm: i === 0 }) });
  const seat = (m, n) => { const [x, y] = S[n]; out.push({ pid: m.pid, m, key: String(n), x, y, f: +n === 1 ? [140, 125] : [HC.x, HC.y], r: +n === 1 ? 5.9 : 5.4 }) };
  if (!ARCH()) (CUR.members || []).forEach(m => { if (m.table == null && m.seat && S[m.seat]) seat(m, m.seat) });
  else {
    const rest = CUR.members.filter(m => !table.includes(m.pid)); const sp = rest.find(m => m.speaker); if (sp && S[1]) seat(sp, 1);
    const benches = Object.keys(S).filter(n => +n >= 29).map(n => { const [x, y] = S[n]; let a = Math.atan2(y - HC.y, x - HC.x); if (a < -Math.PI / 2) a += 2 * Math.PI; return { n, a } }).sort((p, q) => p.a - q.a);
    const size = f => rest.filter(m => m.faction === f).length;
    const fs = [...new Set(rest.filter(m => m !== sp).map(m => m.faction))];
    const co = fs.filter(f => FC[f]?.coalition === true || FC[f]?.coalition === 'mixed').sort((a, b) => size(b) - size(a)), op = fs.filter(f => !co.includes(f)).sort((a, b) => size(a) - size(b));
    let i = 0; for (const f of [...co, ...op]) rest.filter(m => m.faction === f && m !== sp).sort((a, b) => (b.coalition === true) - (a.coalition === true)).forEach(m => { if (benches[i]) { m.aseat = benches[i].n; seat(m, benches[i].n); i++ } });
  }
  SM = {}; SEATS = {}; out.forEach(s => { SM[s.pid] = s.m; SEATS[s.key] = s });
  return out;
}
const seatOf = pid => Object.values(SEATS).find(s => s.pid === pid);
const seatText = m => !m ? '' : m.table != null || (ARCH() && (CUR.table || []).includes(m.pid)) ? 'ליד שולחן הממשלה' : m.speaker ? 'בכיסא יו"ר הכנסת' : m.seat && !ARCH() ? (m.seatApprox ? 'מושב משוער' : `מושב ${m.seat}`) : '';

function plenum() {
  const svg = $('#plenum'), S = CUR.seatMap.seats; Z = { k: 1, x: 0, y: 0 }; PULSE = null; HI = null;
  svg.setAttribute('viewBox', `${VB.x} ${VB.y} ${VB.w} ${VB.h}`);
  const seats = layout();
  let h = '<g id="pz" style="transform-origin:0 0;transform-box:view-box">';
  // the hall floor and the government "well"
  const R = 151, y0 = 24, dx = Math.sqrt(R * R - (HC.y - y0) ** 2);
  h += `<path d="M${f2(HC.x - dx)} ${y0}A${R} ${R} 0 1 0 ${f2(HC.x + dx)} ${y0}Z" fill="url(#gFloor)"/>`;
  h += `<path d="M${f2(HC.x - dx)} ${y0}A${R} ${R} 0 1 0 ${f2(HC.x + dx)} ${y0}" fill="none" stroke="#c9a45c" stroke-opacity=".4" stroke-width=".7"/>`;
  h += `<path d="M77 125A63 63 0 0 0 203 125L203 30L77 30Z" fill="#ffffff" fill-opacity=".045"/>`;
  // stone wall, emblem, presidium and podium
  h += `<rect x="4" y="-34" width="272" height="28" rx="2.5" fill="url(#gStone)"/><rect x="4" y="-34" width="272" height="28" rx="2.5" fill="url(#pStone)" opacity=".7"/>`;
  h += `<rect x="4" y="-7.5" width="272" height="1.6" fill="#c9a45c"/>`;
  h += menorah(140, -19.5, .72, '#9a7a3c', .75) + `<text x="140" y="-8.9" text-anchor="middle" font-size="3.2" font-weight="800" fill="#8a6a2c" font-family="Heebo,sans-serif">הכנסת</text>`;
  h += `<rect x="86" y="-5" width="108" height="23" rx="4" fill="#0c2036" stroke="#c9a45c" stroke-opacity=".35" stroke-width=".4"/>`;
  h += `<path d="M93 16Q140 25 187 16" fill="none" stroke="#5e3b22" stroke-width="5" stroke-linecap="round"/><path d="M93 16Q140 25 187 16" fill="none" stroke="#b4825a" stroke-width="4" stroke-linecap="round"/><path d="M93 15.2Q140 24.2 187 15.2" fill="none" stroke="#e2b88a" stroke-width=".5" stroke-linecap="round"/>`;
  h += `<rect x="133.5" y="27" width="13" height="6" rx="1.6" fill="#b4825a" stroke="#5e3b22" stroke-width=".5"/><path d="M140 27v-2.4" stroke="#222" stroke-width=".5"/><circle cx="140" cy="24.5" r=".7" fill="#333"/>`;
  h += `<text class="hlabel" x="140" y=".4" text-anchor="middle" font-size="2.6">נשיאות הכנסת</text>`;
  // the government table: a U inside the well
  const Up = 'M117 44L117 149A23 20 0 0 0 163 149L163 44';
  h += `<path d="${Up}" fill="none" stroke="#5e3b22" stroke-width="7.4" stroke-linecap="round"/><path d="${Up}" fill="none" stroke="#b4825a" stroke-width="6.3" stroke-linecap="round"/><path d="${Up}" fill="none" stroke="#e2b88a" stroke-width=".45" stroke-dasharray="3 1.5" opacity=".7"/>`;
  h += `<text x="140" y="108" text-anchor="middle" font-size="3.4" font-weight="600" fill="#e9cf94" fill-opacity=".75">שולחן</text><text x="140" y="113" text-anchor="middle" font-size="3.4" font-weight="600" fill="#e9cf94" fill-opacity=".75">הממשלה</text>`;
  // members' benches: one continuous curved desk per block of seats in each ring
  const rings = {};
  for (const [n, [x, y]] of Object.entries(S)) {
    if (+n < 29) continue; const ddx = x - HC.x, ddy = y - HC.y, r = Math.hypot(ddx, ddy); let a = Math.atan2(ddy, ddx); if (a < -Math.PI / 2) a += 2 * Math.PI;
    (rings[Math.round((r - 75) / 20)] ||= []).push({ n: +n, r, a });
  }
  for (const list of Object.values(rings)) {
    list.sort((p, q) => p.a - q.a); const steps = list.slice(1).map((s, i) => s.a - list[i].a).sort((p, q) => p - q); const med = steps[Math.floor(steps.length / 2)] || .1;
    const blocks = [[list[0]]]; for (let i = 1; i < list.length; i++) { if (list[i].a - list[i - 1].a > med * 1.75) blocks.push([]); blocks[blocks.length - 1].push(list[i]) }
    for (const b of blocks) {
      const rr = b.reduce((s, q) => s + q.r, 0) / b.length - 7.8, a0 = b[0].a - 6.6 / rr, a1 = b[b.length - 1].a + 6.6 / rr;
      const p0 = [HC.x + rr * Math.cos(a0), HC.y + rr * Math.sin(a0)], p1 = [HC.x + rr * Math.cos(a1), HC.y + rr * Math.sin(a1)];
      const d = `M${f2(p0[0])} ${f2(p0[1])}A${f2(rr)} ${f2(rr)} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${f2(p1[0])} ${f2(p1[1])}`;
      h += `<path d="${d}" fill="none" stroke="#5e3b22" stroke-width="5" stroke-linecap="round"/><path d="${d}" fill="none" stroke="#b4825a" stroke-width="4.1" stroke-linecap="round"/>`;
      const rh = rr - 1.4, q0 = [HC.x + rh * Math.cos(a0), HC.y + rh * Math.sin(a0)], q1 = [HC.x + rh * Math.cos(a1), HC.y + rh * Math.sin(a1)];
      h += `<path d="M${f2(q0[0])} ${f2(q0[1])}A${f2(rh)} ${f2(rh)} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${f2(q1[0])} ${f2(q1[1])}" fill="none" stroke="#e2b88a" stroke-width=".45" stroke-linecap="round" opacity=".8"/>`;
    }
  }
  // chairs (blue upholstery) only where someone sits, then the people in them
  let chairs = '', people = '';
  for (const s of seats) {
    const { x, y, m } = s, [fx, fy] = s.f; let ux = x - fx, uy = y - fy; const ul = Math.hypot(ux, uy) || 1; ux /= ul; uy /= ul;
    const bx = x + ux * 5.7, by = y + uy * 5.7, vx = -uy * 4.7, vy = ux * 4.7;
    chairs += `<path d="M${f2(bx + vx)} ${f2(by + vy)}L${f2(bx - vx)} ${f2(by - vy)}" stroke="#12304f" stroke-width="3.6" stroke-linecap="round"/><path d="M${f2(bx + vx * .92)} ${f2(by + vy * .92 - .3)}L${f2(bx - vx * .92)} ${f2(by - vy * .92 - .3)}" stroke="#2f6399" stroke-width="2.3" stroke-linecap="round"/>`;
    chairs += `<circle cx="${x}" cy="${y}" r="6.2" fill="url(#gSeat)" stroke="#0e2540" stroke-width=".4"/>`;
    const p = BY[s.pid]; if (!p) continue;
    const ph = face(s.pid), c = fcol(m.faction), d = (Math.hypot(x - 140, y - 60) / 200 * .9 + Math.random() * .12).toFixed(2), r = s.r;
    people += `<g class="st in" data-pid="${s.pid}" data-key="${s.key}" tabindex="0" role="button" aria-label="${esc(p.name)}, ${esc(m.faction)}, ${esc(seatText(m))}" style="--d:${d}s">`
      + `<circle class="bg" cx="${x}" cy="${y}" r="${r}" fill="${esc(c)}"/><text class="ini" x="${x}" y="${f2(y + 2.1)}" text-anchor="middle">${esc(initials(p.name))}</text>`
      + (ph ? svgFace(s.pid, x - r, y - r, 2 * r, 'ph') : '')
      + `<circle class="tn" cx="${x}" cy="${y}" r="${r}" fill="transparent" opacity="0"/><circle cx="${x}" cy="${y}" r="${f2(r + 1.05)}" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width=".45"/><circle class="rg" cx="${x}" cy="${y}" r="${f2(r + .15)}" fill="none" stroke="${esc(c)}" stroke-width="1.25" ${m.nonMk ? 'stroke-dasharray="1.6 .9"' : ''}/></g>`;
  }
  h += chairs + people + '<g id="lens" class="lens"></g></g>';
  svg.innerHTML = h;
  // votes percentile among the members, for the "votes" colouring
  const vr = (CUR.members || []).map(m => [m.pid, BY[m.pid]?.k[KN()]?.voteRate]).filter(v => v[1] != null).sort((a, b) => a[1] - b[1]);
  VOTEPCT = {}; vr.forEach(([pid, v], i) => VOTEPCT[pid] = vr.length > 1 ? i / (vr.length - 1) * 100 : 50);
  // the activity score of the Knesset on view only; until it exists the mode is hidden. The archive has no live presence or "new" list
  $('.modes [data-m=score]').hidden = !hasScores(KN()); $('.modes [data-m=live]').hidden = ARCH(); $('.modes [data-m=new]').hidden = ARCH();
  if ((ARCH() && ['live', 'new'].includes(MODE)) || (MODE === 'score' && !hasScores(KN()))) { MODE = 'faction'; $$('.modes button').forEach(x => x.setAttribute('aria-pressed', x.dataset.m === MODE)) }
  $('#plenH').textContent = ARCH() ? `מליאת הכנסת ה-${KN()}` : 'מליאת הכנסת';
  // only the archive needs a word: the seats of that time are not known
  $('#plenLede').hidden = !ARCH(); $('#plenLede').textContent = ARCH() ? `המליאה כפי שהייתה ב-${dt(CUR.end)}. מקומות הישיבה של אז אינם במאגר, ולכן כל סיעה מוצגת יחד.` : '';
  $('#kickTxt').textContent = ARCH() ? `ארכיון · הכנסת ה-${KN()} · ${years(KN())}` : `הכנסת ה-${KN()} · מליאת הכנסת`;
  paint(); meter(); legend(); tally();
  $('#changes').hidden = true;
  if (!ARCH() && (NOW.changes || []).length) { $('#changes').hidden = false; $('#changesL').innerHTML = NOW.changes.map(c => `<li><b>${esc(c.names.join(', '))}</b>: ${esc(c.note)} · <a href="${esc(safeUrl(c.source) || '#')}" rel="noopener" target="_blank">מקור</a></li>`).join('') }
}

const SIDE = { co: '#34c48c', out: '#9fb3cf', op: '#ec6a55', mixed: '#e7b03a' };
const OFF = '#4a5d75';
const MODEF = {
  faction: m => ({ ring: fcol(m.faction), w: 1.6 }),
  side: m => { const c = SIDE[grp(m.coalition)]; return { ring: c, w: 1.8, bg: c } },
  role: m => { const g = m.inGov || GOVBY[m.pid]; const b = (m.badges || []).length; return { ring: g ? '#6aa5ff' : b ? '#e9cf94' : OFF, w: g || b ? 2 : 1, dim: !g && !b } },
  score: (m, p) => { const s = p.k[KN()]?.score; return s != null ? { ring: heat(s), tint: heat(s), w: 1.9 } : { ring: OFF, dim: true } },
  vote: (m) => { const v = VOTEPCT[m.pid]; return v != null ? { ring: heat(v), tint: heat(v), w: 1.9 } : { ring: OFF, dim: true } },
  live: m => LIVE && LIVE.has(m.pid) ? { ring: '#3ee08f', w: 2.2 } : { ring: OFF, dim: true },
  women: (m, p) => p.female ? { ring: '#f59ac6', w: 2 } : { ring: OFF, dim: true },
  new: (m, p) => m.nonMk || Object.keys(p.k).some(k => k < KN()) ? { ring: OFF, dim: true } : { ring: '#e9cf94', w: 2 },
};
const count = f => (CUR.members || []).filter(m => BY[m.pid] && f(m, BY[m.pid])).length;
const LEG = {
  faction: () => ARCH() ? 'השרים שהיו חברי כנסת יושבים סביב שולחן הממשלה.' : 'מקום ריק = חבר הכנסת יושב סביב שולחן הממשלה. השרים שאינם חברי כנסת נמצאים ב<a href="#government">חדר הממשלה</a>.',
  side: () => ['co', 'out', 'op'].map(g => `<i style="background:${SIDE[g]}"></i>${GRPL[g]} ${count(m => grp(m.coalition) === g)}`).join(' ') + ' · בין הגושים: תומכים בממשלה מבחוץ, נמנעים או לא משויכים',
  role: () => `<i style="background:#6aa5ff"></i>חברי ממשלה ${count(m => m.inGov || GOVBY[m.pid])} <i style="background:#e9cf94"></i>בעלי תפקיד בכנסת: יו"ר, סגני יו"ר, יו"ר ועדות וראשי סיעות`,
  score: () => `ציון הפעילות בכנסת ה-${KN()}${intTag(KN())}: <i style="background:${heat(10)}"></i>נמוך <i style="background:${heat(50)}"></i>בינוני <i style="background:${heat(90)}"></i>גבוה · מעומעם = אין עדיין ציון`,
  vote: () => `השתתפות בהצבעות בכנסת ה-${KN()}, ביחס לשאר חברי הכנסת: <i style="background:${heat(5)}"></i>מצביעים הכי מעט <i style="background:${heat(95)}"></i>הכי הרבה`,
  live: () => LIVE ? (LIVE.size ? `<i style="background:#3ee08f"></i>${LIVE.size} חברי כנסת נמצאים עכשיו במשכן, לפי עדכון סדרני הכנסת` : 'כרגע אף חבר כנסת לא רשום כנוכח במשכן (מחוץ לשעות העבודה, או שהכנסת לא עדכנה)') : 'נתוני הנוכחות בזמן אמת לא זמינים כרגע',
  women: () => `<i style="background:#f59ac6"></i>${count((m, p) => p.female)} נשים מתוך ${(CUR.members || []).length} חברי כנסת`,
  new: () => `<i style="background:#e9cf94"></i>${count((m, p) => !Object.keys(p.k).some(k => k < KN()))} חברי כנסת שלא כיהנו בכנסת הקודמת`,
};
function paint() {
  const svg = $('#plenum'); if (!svg) return; const photos = $('#photosTog').checked;
  $$('.st', svg).forEach(el => {
    const pid = +el.dataset.pid, m = SM[pid], p = BY[pid]; const r = MODEF[MODE](m, p);
    const rg = $('.rg', el); rg.setAttribute('stroke', r.ring); rg.setAttribute('stroke-width', r.w || 1.25);
    $('.bg', el).setAttribute('fill', photos ? fcol(m.faction) : (r.bg || r.tint || r.ring));
    const tn = $('.tn', el); tn.setAttribute('fill', r.tint || 'transparent'); tn.setAttribute('opacity', r.tint && photos ? .42 : 0);
    const ph = $('.ph', el); if (ph) ph.style.opacity = photos ? 1 : 0;
    el.classList.toggle('dim', !!r.dim || (HI != null && m.faction !== HI));
  });
  $('#mleg').innerHTML = LEG[MODE]();
  $$('#meter .bar i').forEach(i => i.style.opacity = HI == null || i.dataset.f === HI ? 1 : .2);
}
const facOrder = () => { const rank = f => ({ co: 0, mixed: 1, out: 2, op: 3 })[grp(FC[f]?.coalition)]; return [...new Set((CUR.members || []).map(m => m.faction))].sort((a, b) => rank(a) - rank(b) || (FC[b]?.seats || 0) - (FC[a]?.seats || 0)) };
const groups = () => { const ms = CUR.members || []; return { co: ms.filter(m => grp(m.coalition) === 'co'), out: ms.filter(m => grp(m.coalition) === 'out'), op: ms.filter(m => grp(m.coalition) === 'op') } };
function meter() {
  const G = groups(); const seq = []; const add = list => facOrder().forEach(f => list.filter(m => m.faction === f).forEach(m => seq.push(m))); add(G.co); add(G.out); add(G.op);
  const w = n => n / seq.length * 100;
  $('#meter').innerHTML = `<div class="mbar"><div class="bar">${seq.map(m => `<i data-f="${esc(m.faction)}" style="background:${esc(fcol(m.faction))}"></i>`).join('')}</div><div class="mk61" style="inset-inline-start:calc(${w(61)}% - 1px)"><span>רוב: 61</span></div></div><div class="blocs"><span class="co" style="flex:${G.co.length}">קואליציה <b>${G.co.length}</b></span>${G.out.length ? `<span class="out" style="flex:${G.out.length}">בין הגושים <b>${G.out.length}</b></span>` : ''}<span class="op" style="flex:${G.op.length}">אופוזיציה <b>${G.op.length}</b></span></div>${ARCH() ? `<p class="conf">הקואליציה והאופוזיציה כפי שהיו בסוף הכנסת ה-${KN()}, לפי התאריכים שבהם כל סיעה נכנסה לממשלה או יצאה ממנה.</p>` : NOW.confidence ? `<p class="conf">${esc(NOW.confidence.note)} (${dt(NOW.confidence.date)}). הממשלה נשענת על ${G.co.length} חברי קואליציה ועל תמיכה או הימנעות של ${G.out.length} חברי כנסת מחוץ לה. <a href="${esc(safeUrl(NOW.confidence.source) || '#')}" target="_blank" rel="noopener">מקור</a></p>` : ''}`;
}
function legend() {
  $('#legend').innerHTML = facOrder().map(f => { const x = FC[f]; const gl = grp(x?.coalition) === 'out' && x?.label ? x.label : GRPL[grp(x?.coalition)]; return `<a href="#party-${encodeURIComponent(KN() + '-' + f)}" data-f="${esc(f)}" style="--c:${esc(fcol(f))}">${plogo(f, 'sm')}<span><b>${esc(f)}</b><small><em class="gn ${grp(x?.coalition)}">${x?.seats || ''}</em><span class="gl"> · ${esc(gl)}</span></small></span></a>` }).join('');
}
function tally() {
  const G = groups();
  $('#tally').innerHTML = `<div class="co"><b class="num">${G.co.length}</b><span>קואליציה</span></div>${G.out.length ? `<div class="out"><b class="num">${G.out.length}</b><span>בין הגושים</span></div>` : ''}<div class="op"><b class="num">${G.op.length}</b><span>אופוזיציה</span></div>${ARCH() ? `<div><b class="num">${(CUR.table || []).filter(pid => NM[pid]).length}</b><span>ליד שולחן הממשלה</span></div>` : `<div><b class="num" id="liveN">${LIVE ? LIVE.size : '—'}</b><span>במשכן עכשיו</span></div>`}`;
}

// popover card (plenum, cabinet, committees)
function cardHTML(pid) {
  const p = BY[pid]; if (!p) return ''; const m = NM[pid] || SM[pid], g = GOVBY[pid]; const f = curFaction(p), c = fcol(f); const K = KN(), xc = p.k?.[K];
  const role = g ? (g.titles || [g.roles])[0] : (m?.primary || ''); const pt = portrait(pid);
  const prev = Object.keys(p.k || {}).filter(k => k < K && p.k[k].score != null).sort().pop(), px = prev && p.k[prev], old = px && xc && xc.score == null;
  // this Knesset only; an earlier Knesset's score is shown apart, with its number: in full when there is none yet in this one
  const head = (x, k) => `<div class="ps-h">${x.track === 'minister' && x.score != null ? gx(p, 'ציון שר', 'ציון שרה') : 'ציון'}${x.interim ? ' ביניים' : ''} · הכנסת ה-${k}${x.score != null ? ` · מקום ${x.rank} מתוך ${x.of}${x.track === 'minister' ? ' שרים' : ''}` : ''}</div>`;
  const pls = old ? `<div class="ps2">${ring(px.score, 'md')}<div class="pls mini">${pillRows(px)}</div></div>` : xc && xc.score != null ? `<div class="ps2">${ring(xc.score, 'md')}<div class="pls mini">${pillRows(xc)}</div></div>` : xc ? `<div class="ps2 none">${ring(null, 'md')}<p>${esc(whyNo(p, xc, K, true))}</p></div>` : '';
  const extra = g ? (g.titles || []).slice(1) : (m?.badges || []).slice(1);
  return `<button class="x" type="button" aria-label="סגירה">✕</button><div class="pt" style="--c:${esc(c)}"><div class="pimg">${pt ? `<img src="${pt}" alt="">` : `<b>${esc(initials(p.name))}</b>`}</div><div class="pb"><h4>${esc(p.name)}</h4>${role ? `<div class="r1">${esc(role)}</div>` : ''}<div class="f">${plogo(f, 'xs')}${esc(f)}${m?.moved ? ` · רשמית: ${esc(m.official)}` : ''}${m ? ` · ${seatText(m)}` : ''}</div><div class="chips">${sideChip(NM[pid])}${m?.moved ? '<span class="chip mv">עבר/ה סיעה</span>' : ''}${extra.slice(0, 2).map(t => `<span class="chip">${esc(t)}</span>`).join('')}${g && !NM[pid] ? `<span class="chip">${gx(p, 'אינו חבר כנסת', 'אינה חברת כנסת')}</span>` : ''}</div></div></div>
  ${old ? `<div class="nowk">הכנסת ה-${K}: ${esc(whyNo(p, xc, K, true))}</div>${head(px, prev)}${pls}` : xc ? head(xc, K) + pls : ''}${(() => { const t0 = xc ? traits(p, K) : null, nx = z => !/^(הוצאות לשכה|חיסכון בהוצאות)/.test(z), t = t0 && { good: t0.good.filter(nx), bad: t0.bad.filter(nx) }; return t && (t.good.length || t.bad.length) ? `<div class="traits sm">${t.good.slice(0, 2).map(z => `<span class="tg good">${esc(z)}</span>`).join('')}${t.bad.slice(0, 2).map(z => `<span class="tg bad">${esc(z)}</span>`).join('')}</div>` : '' })()}${(() => {
    // a short overview: what they push, and what their office spends; the details are on the profile
    const L = D.topics?.labels || {}, T = Object.entries(xc?.topics?.i || {}).filter(([t, n]) => t !== 'other' && n >= 2).sort((a, b) => b[1] - a[1]).slice(0, 3);
    const e = (p.expenses || [])[0], more = e?.rank && e.of > 1 ? Math.round((e.of - e.rank) / (e.of - 1) * 100) : null;
    const lines = [];
    if (T.length) lines.push(`<div class="cl"><span>${gx(p, 'מקדם חקיקה', 'מקדמת חקיקה')}</span><b>${T.map(([t]) => esc(L[t] || t)).join(' · ')}</b></div>`);
    // where they stand: the issues they voted on consistently (this Knesset, else the last one)
    const stOf = x => clearStances(x).slice(0, 3).map(e => e[2].side);
    const S0 = stOf(xc), S = S0.length ? S0 : prev ? stOf(p.k[prev]) : [];
    // a side worded as an objection gets its own line: "objected to", not "supported the objection to"
    const NO = /^(נגד |התנגדות ל)/, yes = S.filter(z => !NO.test(z)), no = S.filter(z => NO.test(z)).map(z => z.replace(NO, ''));
    [[yes, gx(p, 'תמך בהצבעות ב:', 'תמכה בהצבעות ב:')], [no, gx(p, 'התנגד בהצבעות ל:', 'התנגדה בהצבעות ל:')]].forEach(([Z, t]) => Z.length && lines.push(`<div class="cl"><span>${t}</span><b>${Z.map(esc).join(' · ')}${!S0.length ? ` <small>(הכנסת ה-${prev})</small>` : ''}</b></div>`));
    if (e) lines.push(`<div class="cl"><span>הוצאות לשכה</span><b>${esc(nis(e.total))} <small>ב-${esc(e.period)}</small>${more != null ? ` <em style="color:${heat(100 - more)}">${more >= 50 ? `יותר מ-${more}%` : `פחות מ-${100 - more}%`} מחברי הכנסת</em>` : ''}</b></div>`);
    return lines.length ? `<div class="clines">${lines.join('')}</div>` : '' })()}${px && !old ? `<div class="prevk">בכנסת ה-${prev}: ציון${px.track === 'minister' ? ' ' + gx(p, 'שר', 'שרה') : ''} <b style="color:${scol(px.score)}">${Math.round(px.score)}</b> · מקום ${px.rank} מתוך ${px.of}${px.track === 'minister' ? ' שרים' : ''}</div>` : ''}${m?.moved ? `<div class="f" style="padding:0 14px 10px;font-size:13px;color:var(--mute)">${esc(m.moved.note)}</div>` : ''}
  <div class="go">${p.k && Object.keys(p.k).length ? `<a class="pri" href="#mk-${p.id}">לדף המלא ←</a><a href="#compare-${p.id}">השוואה</a>` : ''}</div>`;
}
function popper(box, card, sel, opts = {}) {
  let pinned = null;
  const place = el => {
    if (sheetMode()) { card.style.left = ''; card.style.top = ''; return }
    // the seat is its circle: the element itself measures as wide as the shared picture its face is cut from
    const r = [el, ...el.querySelectorAll('circle')].map(e => e.getBoundingClientRect()).reduce((a, b, i) => i === 1 || b.width > a.width ? b : a);
    const H = box.getBoundingClientRect(), cw = card.offsetWidth || 340, ch = card.offsetHeight || 270, W = document.documentElement.clientWidth, gap = 14;
    // above the seat when it fits; otherwise beside it, on the side with more room. Always inside the screen
    const mid = r.left + r.width / 2, top = 70;
    let x = clamp(mid - cw / 2, 8, Math.max(8, W - cw - 8)), y = r.top - ch - gap;
    if (y < top) {
      x = clamp(mid < W / 2 ? r.right + gap : r.left - cw - gap, 8, Math.max(8, W - cw - 8));
      y = clamp(r.top + r.height / 2 - ch / 2, top, Math.max(top, innerHeight - ch - 8));
    }
    card.style.left = x - H.left + 'px'; card.style.top = y - H.top + 'px';
  };
  const show = (el, pin) => { card.innerHTML = cardHTML(+el.dataset.pid); card.classList.add('on'); card.classList.toggle('pin', !!pin); place(el); opts.onShow?.(el) };
  const hide = () => { if (pinned) return; card.classList.remove('on'); opts.onHide?.() };
  const unpin = () => { pinned = null; card.classList.remove('on', 'pin'); opts.onUnpin?.(); opts.onHide?.() };
  box.addEventListener('pointerover', e => { const el = e.target.closest(sel); if (!el || e.pointerType === 'touch' || pinned || opts.busy?.()) return; show(el) });
  box.addEventListener('pointerout', e => { const el = e.target.closest(sel); if (el && !el.contains(e.relatedTarget)) hide() });
  box.addEventListener('click', e => {
    if (e.target.closest('.x')) { unpin(); return }
    if (e.target.closest('.pop')) return;
    if (opts.busy?.(true)) return;
    const el = e.target.closest(sel); if (!el) { unpin(); return }
    const pid = +el.dataset.pid; const ok = BY[pid] && Object.keys(BY[pid].k || {}).length;
    if (hoverable() && !pinned) { if (ok) go('#mk-' + pid); return }
    if (pinned === el && ok) { go('#mk-' + pid); return }
    pinned = el; show(el, true);
  });
  box.addEventListener('focusin', e => { const el = e.target.closest(sel); if (el) show(el) });
  box.addEventListener('focusout', e => { if (!box.contains(e.relatedTarget)) { pinned = null; hide() } });
  box.addEventListener('keydown', e => { const el = e.target.closest(sel); if (el && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); if (BY[+el.dataset.pid]?.k) go('#mk-' + el.dataset.pid) } if (e.key === 'Escape') unpin() });
  return { show, unpin, pin: el => { pinned = el; show(el, true) } };
}

// magnifier bubble over a hovered seat
function lens(el) {
  const g = $('#lens'); if (!g) return; if (!el) { g.innerHTML = PULSE ? PULSE : ''; return }
  const { x, y } = SEATS[el.dataset.key]; const r = 13 / Z.k; if (r < 6.6) { g.innerHTML = PULSE || ''; return }
  const p = BY[+el.dataset.pid], m = SM[+el.dataset.pid], ph = face(p.id), c = MODEF[MODE](m, p).ring;
  const last = p.name.split(' ').slice(-2).join(' '), fs = 3.6 / Z.k, ly = y + r + 5.2 / Z.k, tw = (last.length * 2.05 + 4) / Z.k;
  g.innerHTML = (PULSE || '') + `<circle cx="${x}" cy="${y}" r="${f2(r + 1 / Z.k)}" fill="#000" opacity=".35" transform="translate(0 ${f2(1.2 / Z.k)})"/><circle cx="${x}" cy="${y}" r="${f2(r)}" fill="${esc(fcol(m.faction))}"/>`
    + (ph ? `<image href="${ph}" x="${f2(x - r)}" y="${f2(y - r)}" width="${f2(2 * r)}" height="${f2(2 * r)}" clip-path="url(#cc)" preserveAspectRatio="xMidYMid slice"/>` : `<text x="${x}" y="${f2(y + r * .33)}" text-anchor="middle" fill="#fff" font-weight="800" font-size="${f2(r * .8)}">${esc(initials(p.name))}</text>`)
    + `<circle cx="${x}" cy="${y}" r="${f2(r)}" fill="none" stroke="${esc(c)}" stroke-width="${f2(1.8 / Z.k)}"/><rect x="${f2(x - tw / 2)}" y="${f2(ly - fs * .95)}" width="${f2(tw)}" height="${f2(fs * 1.45)}" rx="${f2(fs * .7)}" fill="#07111d" opacity=".88"/><text x="${x}" y="${f2(ly + fs * .2)}" text-anchor="middle" fill="#fff" font-size="${f2(fs)}" font-weight="600">${esc(last)}</text>`;
}

// zoom & pan
const svgPt = (cx, cy) => { const svg = $('#plenum'); const pt = svg.createSVGPoint(); pt.x = cx; pt.y = cy; return pt.matrixTransform(svg.getScreenCTM().inverse()) };
const clampZ = () => { const k = Z.k; Z.x = clamp(Z.x, (VB.x + VB.w) * (1 - k), VB.x * (1 - k)); Z.y = clamp(Z.y, (VB.y + VB.h) * (1 - k), VB.y * (1 - k)) };
const applyZ = anim => { const pz = $('#pz'); if (!pz) return; if (Z.k > 1.6 && !pz.dataset.big) { pz.dataset.big = 1; $$('.st', pz).forEach(g => { const o = $('svg.ph', g), s = SEATS[g.dataset.key]; if (!o || !s) return; const t = document.createElementNS('http://www.w3.org/2000/svg', 'g'); t.innerHTML = svgFace(s.pid, s.x - s.r, s.y - s.r, 2 * s.r, 'ph', true); const im = t.firstElementChild; im.style.opacity = o.style.opacity; im.addEventListener('load', () => o.remove(), { once: true }); o.after(im) }) } pz.style.transition = anim ? 'transform .55s cubic-bezier(.2,.8,.2,1)' : 'none'; pz.style.transform = `translate(${f2(Z.x)}px,${f2(Z.y)}px) scale(${f2(Z.k)})`; $('#hall').classList.toggle('zoomed', Z.k > 1.01) };
const setZ = (k, ux, uy, anim = true) => { k = clamp(k, 1, 5); if (ux == null) { ux = VB.x + VB.w / 2; uy = VB.y + VB.h / 2 } const lx = (ux - Z.x) / Z.k, ly = (uy - Z.y) / Z.k; Z.x = ux - k * lx; Z.y = uy - k * ly; Z.k = k; clampZ(); applyZ(anim); lens(null) };
function focusSeat(pid) {
  const st = seatOf(pid); if (!st) return; const { x, y } = st;
  if (Z.k > 1.01) setZ(1);
  PULSE = `<circle class="pulse-ring" cx="${x}" cy="${y}" r="6.4"/><circle class="pulse-ring" cx="${x}" cy="${y}" r="6.4" style="animation-delay:.7s"/>`; lens(null);
  $$('#plenum .st.hit').forEach(e => e.classList.remove('hit')); const el = $(`#plenum .st[data-pid="${pid}"]`); el?.classList.add('hit');
  $('#hall').scrollIntoView({ behavior: 'smooth', block: 'center' });
  setTimeout(() => { if (el) PLEN.pin(el) }, 450);
}
let PLEN;
function initPlenumUI() {
  const hall = $('#hall'), svg = $('#plenum');
  const ptrs = new Map(); let DR = { moved: false };
  PLEN = popper(hall, $('#pop'), '.st', {
    onShow: el => { lens(el); $$('#plenum .st.hit').forEach(e => e !== el && e.classList.remove('hit')) },
    onHide: () => lens(null),
    onUnpin: () => { PULSE = null; $$('#plenum .st.hit').forEach(e => e.classList.remove('hit')) },
    busy: click => { if (click) { const m = DR.moved; DR.moved = false; return m } return DR.active && DR.moved },
  });
  hall.addEventListener('pointerdown', e => {
    if (e.target.closest('.pop')) return; ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; DR = { pinch: { d: Math.hypot(a.x - b.x, a.y - b.y), k: Z.k }, moved: true } }
    else DR = { sx: e.clientX, sy: e.clientY, x: Z.x, y: Z.y, moved: false, active: Z.k > 1.01 };
  });
  hall.addEventListener('pointermove', e => {
    if (!ptrs.has(e.pointerId)) return; ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (ptrs.size === 2 && DR.pinch) { const [a, b] = [...ptrs.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y); const u = svgPt((a.x + b.x) / 2, (a.y + b.y) / 2); setZ(DR.pinch.k * d / DR.pinch.d, u.x, u.y, false); e.preventDefault(); return }
    if (DR.active) { const s = VB.w / svg.getBoundingClientRect().width; const dx = (e.clientX - DR.sx), dy = (e.clientY - DR.sy); if (Math.abs(dx) + Math.abs(dy) > 5) { DR.moved = true; hall.classList.add('dragging'); lens(null) } if (DR.moved) { Z.x = DR.x + dx * s; Z.y = DR.y + dy * s; clampZ(); applyZ(false) } }
  });
  const end = e => { ptrs.delete(e.pointerId); if (ptrs.size < 2 && DR.pinch) DR.pinch = null; if (!ptrs.size) { DR.active = false; hall.classList.remove('dragging') } };
  hall.addEventListener('pointerup', end); hall.addEventListener('pointercancel', end); hall.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') end(e) });
  hall.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); const u = svgPt(e.clientX, e.clientY); setZ(Z.k * Math.exp(-e.deltaY * .01), u.x, u.y, false) }, { passive: false });
  svg.addEventListener('dblclick', e => { if (e.target.closest('.st')) return; const u = svgPt(e.clientX, e.clientY); setZ(Z.k > 3 ? 1 : Z.k * 2, u.x, u.y) });
  $('#zin').onclick = () => setZ(Z.k * 1.6); $('#zout').onclick = () => setZ(Z.k / 1.6); $('#zreset').onclick = () => { PULSE = null; setZ(1) };
  $$('.modes button').forEach(b => b.addEventListener('click', () => { MODE = b.dataset.m; $$('.modes button').forEach(x => x.setAttribute('aria-pressed', x === b)); paint() }));
  $('#photosTog').addEventListener('change', paint);
  const lg = $('#legend'); lg.addEventListener('pointerover', e => { const a = e.target.closest('a[data-f]'); if (a) { HI = a.dataset.f; paint() } }); lg.addEventListener('pointerout', () => { HI = null; paint() });
  lg.addEventListener('focusin', e => { const a = e.target.closest('a[data-f]'); if (a) { HI = a.dataset.f; paint() } }); lg.addEventListener('focusout', () => { HI = null; paint() });
  // seat finder
  suggest($('#seatFind'), $('#seatSugg'), q => {
    const all = Object.values(SEATS).map(s => BY[s.pid]).filter(Boolean);
    return all.filter(p => p.name.includes(q)).slice(0, 7).map(p => ({ html: `${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))} · ${esc(seatText(SM[p.id]))}</small></span>`, act: () => focusSeat(p.id) }));
  });
}

// live presence (the Knesset publishes who is in the building right now; CORS is open)
async function fetchLive() {
  try {
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 8000);
    const r = await fetch('https://knesset.gov.il/WebSiteApi/knessetapi/MKs/GetMksPresence', { signal: ctl.signal, cache: 'no-store' }); clearTimeout(t);
    const j = await r.json(); LIVE = new Set((j.Mks || []).filter(m => m.IsPresent).map(m => D.siteIds[String(m.MkID)]).filter(Boolean));
  } catch (e) {
    const last = D.presence?.last; LIVE = last && Date.now() - new Date(last.t) < 3600e3 ? new Set(last.present) : null;
  }
  const n = LIVE ? LIVE.size : null; ['#liveDot', '#liveDot2', '#liveDot3'].forEach(q => $(q)?.classList.toggle('off', !n || ARCH()));
  if ($('#liveTxt')) $('#liveTxt').textContent = n ? `${n} חברי כנסת במשכן עכשיו` : 'נוכחות במשכן: אין כרגע נתון עדכני';
  if (!ARCH()) $('#kickTxt').textContent = n ? `שידור חי · ${n} חברי כנסת במשכן עכשיו` : `הכנסת ה-${NOW.knesset} · מליאת הכנסת`;
  if ($('#liveN')) $('#liveN').textContent = n == null ? '—' : n;
  const lb = $('.modes [data-m=live]'); lb.disabled = !LIVE; lb.title = LIVE ? '' : 'נתוני הנוכחות לא זמינים כרגע';
  if (MODE === 'live') paint();
}

// generic search suggestions with keyboard support
function suggest(input, box, find) {
  let items = [], idx = -1;
  const close = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); idx = -1 };
  const render = () => { box.innerHTML = items.length ? items.map((it, i) => `<button type="button" role="option" data-i="${i}" class="${i === idx ? 'on' : ''}">${it.html}</button>`).join('') : '<button type="button" disabled>לא נמצא</button>'; box.hidden = false; input.setAttribute('aria-expanded', 'true') };
  input.addEventListener('input', () => { const q = input.value.trim(); if (q.length < 1) { close(); return } items = find(q); idx = items.length ? 0 : -1; render() });
  input.addEventListener('keydown', e => {
    if (box.hidden) return;
    if (e.key === 'ArrowDown') { idx = Math.min(items.length - 1, idx + 1); render(); e.preventDefault() }
    else if (e.key === 'ArrowUp') { idx = Math.max(0, idx - 1); render(); e.preventDefault() }
    else if (e.key === 'Enter' && items[idx]) { e.preventDefault(); const it = items[idx]; close(); input.value = ''; input.blur(); it.act() }
    else if (e.key === 'Escape') close();
  });
  box.addEventListener('click', e => { const b = e.target.closest('[data-i]'); if (!b) return; const it = items[+b.dataset.i]; close(); input.value = ''; it.act() });
  document.addEventListener('click', e => { if (!box.contains(e.target) && e.target !== input) close() });
}

// ======================================================================================
// THE CABINET ROOM
// ======================================================================================
// the ministry as people say it, for the name plates (whole words, never cut)
const MINSHORT = [[/^לביטחון לאומי/, 'ביטחון לאומי'], [/^לביטחון הפנים/, 'ביטחון הפנים'], [/^לירושלים ומורשת/, 'ירושלים ומורשת'], [/^לירושלים ומסורת/, 'ירושלים ומסורת'], [/^לנושאים אסטרטגיים/, 'אסטרטגיה והסברה'], [/^לפיתוח הפריפריה/, 'הפריפריה, הנגב והגליל'], [/^לשוויון חברתי/, 'שוויון חברתי'], [/^לקידום מעמד האישה/, 'מעמד האישה'], [/^לשירותי דת/, 'שירותי דת'], [/^לשיתוף פעולה אזורי/, 'שיתוף פעולה אזורי'], [/^להגנת הסביבה/, 'הגנת הסביבה'], [/^בלי תיק/, 'בלי תיק'], [/^החדשנות/, 'החדשנות והמדע'], [/^החקלאות/, 'החקלאות'], [/^הנגב, הגליל/, 'הנגב והגליל'], [/^הקשר בין הממשלה לכנסת/, 'הקשר לכנסת'], [/^הרווחה/, 'הרווחה'], [/^התפוצות/, 'התפוצות'], [/^התחבורה/, 'התחבורה'], [/^ההתיישבות/, 'ההתיישבות'], [/^האנרגיה/, 'האנרגיה'], [/^הכלכלה/, 'הכלכלה'], [/^העלייה/, 'העלייה והקליטה'], [/^המשנה לראש הממשלה/, 'המשנה לרה"מ']];
const shortMin = t => { t = String(t || ''); if (/^ראש הממשלה/.test(t)) return 'ראש הממשלה'; if (/^מ"מ ראש הממשלה/.test(t)) return 'מ"מ רה"מ'; if (/^(סגן|סגנית) ראש הממשלה/.test(t)) return 'סגן רה"מ'; let s = t.replace(/^(השר|השרה|שר|שרת|שרה)\s+/, '').split(',')[0].trim(); if (/^במשרד /.test(s)) return s.split(' ').slice(0, 2).join(' ').replace('במשרד ראש', 'במשרד רה"מ'); for (const [re, v] of MINSHORT) if (re.test(s)) return v; return s };
// one or two lines of at most ~11 characters, split between words
const plateLines = t => { if (t.length <= 11 || !t.includes(' ')) return [t]; const w = t.split(' '); let best = [t], bd = 1e9; for (let i = 1; i < w.length; i++) { const a = w.slice(0, i).join(' '), b = w.slice(i).join(' '); const d = Math.max(a.length, b.length); if (d < bd) { bd = d; best = [a, b] } } return best };
const roleShort = (t, n = 17) => { t = String(t || '').split(',')[0]; return t.length > n ? t.slice(0, n - 1) + '…' : t };
const plateTitle = g => { const ts = g.titles || [g.roles]; return shortMin(ts.find(t => !/^(מ"מ|סגן|סגנית) ראש הממשלה/.test(t)) || ts[0]) };
const stadium = (cx, cy, a, R) => {
  const L = 4 * a + 2 * Math.PI * R; return {
    L, at: s => {
      s = ((s % L) + L) % L; if (s < a) return { x: cx + s, y: cy - R, nx: 0, ny: -1 }; s -= a;
      if (s < Math.PI * R) { const t = -Math.PI / 2 + s / R; return { x: cx + a + R * Math.cos(t), y: cy + R * Math.sin(t), nx: Math.cos(t), ny: Math.sin(t) } } s -= Math.PI * R;
      if (s < 2 * a) return { x: cx + a - s, y: cy + R, nx: 0, ny: 1 }; s -= 2 * a;
      if (s < Math.PI * R) { const t = Math.PI / 2 + s / R; return { x: cx - a + R * Math.cos(t), y: cy + R * Math.sin(t), nx: Math.cos(t), ny: Math.sin(t) } } s -= Math.PI * R;
      return { x: cx - a + s, y: cy - R, nx: 0, ny: -1 };
    }
  }
};
const flag = (x, y, dir) => { const w = 64, hgt = 92, fx = dir > 0 ? x + 3 : x - 3 - w; const sx = fx + w / 2, sy = y + hgt / 2; const tri = (up) => { const r = 11; const pts = [0, 1, 2].map(i => { const a = (up ? -90 : 90) + i * 120; return `${f2(sx + r * Math.cos(a * Math.PI / 180))},${f2(sy + r * Math.sin(a * Math.PI / 180))}` }).join(' '); return `<polygon points="${pts}" fill="none" stroke="#0038b8" stroke-width="2.6"/>` };
  return `<line x1="${x}" y1="${y - 18}" x2="${x}" y2="${y + 150}" stroke="#caa55c" stroke-width="3.5"/><circle cx="${x}" cy="${y - 20}" r="5" fill="#e9cf94"/><path d="M${fx} ${y}h${w}v${hgt}q${-w / 2} 8 ${-w} 0z" fill="url(#gFlag)"/><rect x="${fx}" y="${y + 9}" width="${w}" height="9" fill="#0038b8"/><rect x="${fx}" y="${y + hgt - 18}" width="${w}" height="9" fill="#0038b8"/>${tri(true)}${tri(false)}` };

// on a phone the wide table shrinks to a stamp, so there it stands upright: the PM at the head with a
// minister on each side, the rest down both sides in the same protocol order, and the last ones at the foot
const TALL = matchMedia('(max-width:860px)');
function cabinetTall(svg) {
  const mins = GOV.filter(g => !isDeputy(g)), deps = GOV.filter(isDeputy), n = mins.length;
  const W = 390, cx = W / 2, L = 104, R = W - L, SX = 56, Y0 = 164, Y1 = 246, P = 72;
  const rest = Math.max(0, n - 3), foot = rest < 4 ? 0 : rest % 2 ? 3 : 2, rows = Math.ceil((rest - foot) / 2);
  const top = Y0 + 18, B = Y1 + Math.max(0, rows - 1) * P + 80, fy = B + 28, dy = B + (foot ? 142 : 60), per = 5;
  const H = deps.length ? dy + Math.ceil(deps.length / per) * 94 + 4 : B + (foot ? 100 : 30);
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.classList.add('tall');
  let h = `<rect width="${W}" height="${H}" fill="url(#gCarpet)"/><rect width="${W}" height="94" fill="url(#gPanel)"/>`;
  for (let x = 6; x < W; x += 54) h += `<rect x="${x}" y="8" width="47" height="78" rx="2" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="1.5"/>`;
  h += `<rect y="93" width="${W}" height="2.5" fill="#c9a45c" opacity=".8"/><g transform="scale(.5)">${flag(50, 34, 1)}${flag(2 * W - 50, 34, -1)}</g>`;
  h += menorah(cx, 26, 1.35, '#e9cf94', 1.5) + `<text x="${cx}" y="63" text-anchor="middle" font-family="Heebo,sans-serif" font-weight="800" font-size="21" fill="#f1dcae">ממשלת ישראל ה-${esc(CUR.govNo)}</text><text x="${cx}" y="80" text-anchor="middle" font-size="12" fill="#d9c09a" font-weight="600">${n} שרים · ${deps.length} סגני שרים</text>`;
  const tb = (i, extra) => `<rect x="${L + i}" y="${top + i}" width="${R - L - 2 * i}" height="${B - top - 2 * i}" rx="${44 - i}" ${extra}/>`;
  h += `<rect x="${L}" y="${top + 10}" width="${R - L}" height="${B - top}" rx="44" fill="#000" opacity=".45"/>` + tb(0, 'fill="url(#gTable)" stroke="#2e190c" stroke-width="2"') + tb(8, 'fill="none" stroke="#e9cf94" stroke-opacity=".35"');
  const person = (g, x, y, r, i, side, name, role, plate, chair) => { const c = fcol(g.faction), ph = face(g.pid), pm = i === 0 && side !== 'd';
    return `<g class="cs in" data-pid="${g.pid}" tabindex="0" role="button" aria-label="${esc(g.name)}, ${esc((g.titles || [])[0] || '')}" style="--d:${(.1 + i * .03).toFixed(2)}s">${chair}<circle cx="${x}" cy="${y}" r="${r + 3}" fill="#1b110b"/><g class="phc"><circle cx="${x}" cy="${y}" r="${r}" fill="${esc(c)}"/>${ph ? `<image href="${ph}" x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" clip-path="url(#cc)" preserveAspectRatio="xMidYMid slice"/>` : `<text x="${x}" y="${y + r * .33}" text-anchor="middle" fill="#fff" font-weight="800" font-size="${f2(r * .8)}">${esc(initials(g.name))}</text>`}<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${pm ? '#e9cf94' : esc(c)}" stroke-width="${pm ? 3.5 : 2.5}" ${g.isMk ? '' : 'stroke-dasharray="5 2.5"'}/></g>${plate}${name}${role}</g>` };
  const tag = (g, x, y, edge, party) => { const l = plateLines(plateTitle(g)), w = Math.max(44, Math.max(...l.map(t => t.length)) * 5.3 + 11), hh = l.length * 11 + 7, px = edge === 's' ? x + w / 2 : edge === 'e' ? x - w / 2 : x, fw = (g.faction || '').length * 5.3;
    return `<rect x="${f2(px - w / 2)}" y="${f2(y - hh / 2)}" width="${f2(w)}" height="${hh}" rx="3" fill="#f1e7d0" stroke="#b08a4f"/><text class="plate" text-anchor="middle">${l.map((t, i) => `<tspan x="${f2(px)}" y="${f2(y - (l.length - 1) * 5.5 + 3.5 + i * 11)}">${esc(t)}</tspan>`).join('')}</text>${party ? `<text class="crole" x="${f2(edge === 's' ? Math.max(px, x + fw / 2) : Math.min(px, x - fw / 2))}" y="${f2(y + hh / 2 + 12)}" text-anchor="middle">${esc(g.faction || '')}</text>` : ''}` };
  const nm = (g, x, y) => `<text class="cname" x="${x}" y="${y}" text-anchor="middle"${g.name.length > 16 ? ' style="font-size:10.8px"' : ''}>${esc(g.name)}</text>`, fc = (g, x, y) => `<text class="crole" x="${x}" y="${y}" text-anchor="middle">${esc(g.faction || '')}</text>`;
  const lea = (x, y, w, hh) => `<rect class="chair" x="${x}" y="${y}" width="${w}" height="${hh}" rx="8" fill="url(#gLeather)" stroke="#0d0805"/>`;
  let seats = '';
  mins.forEach((g, i) => {
    if (i < 3) { const x = i === 0 ? cx : i === 1 ? cx - 112 : cx + 112, r = i ? 26 : 31; seats += person(g, x, Y0, r, i, 't', nm(g, x, 112), fc(g, x, 124), tag(g, x, Y0 + r + 7), lea(x - 24, Y0 - r - 5, 48, 16)) }
    else if (i >= n - foot) { const k = i - (n - foot), x = foot === 2 ? cx + (k ? 62 : -62) : cx + [-112, 112, 0][k]; seats += person(g, x, fy, 26, i, 'b', nm(g, x, fy + 42), fc(g, x, fy + 54), tag(g, x, B - 13), lea(x - 24, fy + 15, 48, 16)) }
    else { const k = i - 3, left = k % 2 === 0, x = left ? SX : W - SX, y = Y1 + Math.floor(k / 2) * P; seats += person(g, x, y, 26, i, 's', nm(g, x, y + 41), '', tag(g, left ? L + 5 : R - 5, y - 6, left ? 's' : 'e', true), lea(left ? x - 33 : x + 17, y - 22, 16, 44)) }
  });
  if (deps.length) {
    h += `<text x="${cx}" y="${dy - 34}" text-anchor="middle" font-size="12.5" font-weight="800" fill="#d9c09a" letter-spacing="1">סגני השרים</text>`;
    deps.forEach((g, i) => { const row = Math.floor(i / per), inRow = Math.min(per, deps.length - row * per), sp = 76, x = cx + (i % per - (inRow - 1) / 2) * sp, y = dy + row * 94, [a, ...b] = g.name.split(' ');
      const lines = [a, b.join(' ')].filter(Boolean).map((t, j) => `<tspan x="${x}" y="${y + 36 + j * 12}">${esc(t)}</tspan>`).join('');
      seats += person(g, x, y, 21, i, 'd', `<text class="cname" text-anchor="middle" style="font-size:12px">${lines}</text>`, `<text class="crole" x="${x}" y="${y + 61}" text-anchor="middle" style="font-size:9.8px">${esc(roleShort(shortMin(String((g.titles || [])[0] || '').replace(/^(סגן|סגנית) /, '')).replace(/^ראש הממשלה$/, 'במשרד רה"מ').replace(/^ל(?=ביטחון)/, ''), 15))}</text>`, '', '') });
  }
  svg.innerHTML = h + seats;
}
function cabinet(svg, mini = false) {
  if (!mini && TALL.matches) return cabinetTall(svg);
  svg.classList.remove('tall');
  const mins = GOV.filter(g => !isDeputy(g)), deps = GOV.filter(isDeputy); const n = mins.length;
  // a larger cabinet (an emergency government) gets a longer table, so the names do not collide
  const R = 150, A = Math.max(330, (n * 96 - 2 * Math.PI * (R + 60)) / 4), W = Math.max(1300, Math.round(2 * (A + R + 230))), H = deps.length ? 960 : 850, cx = W / 2, cy = 488;
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  let h = `<rect width="${W}" height="${H}" fill="url(#gCarpet)"/><rect width="${W}" height="170" fill="url(#gPanel)"/>`;
  for (let x = 14; x < W; x += 108) h += `<rect x="${x}" y="16" width="94" height="138" rx="3" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="2"/><rect x="${x + 2}" y="18" width="90" height="134" rx="3" fill="none" stroke="#fff" stroke-opacity=".05"/>`;
  h += `<rect y="168" width="${W}" height="4" fill="#c9a45c" opacity=".8"/>`;
  h += flag(cx - 102, 40, 1) + flag(cx + 102, 40, -1);
  h += `<circle cx="${cx}" cy="92" r="52" fill="#c9a45c" opacity=".08"/>` + menorah(cx, 96, 2.6, '#e9cf94', 2.2) + `<text x="${cx}" y="148" text-anchor="middle" font-family="Heebo,sans-serif" font-weight="800" font-size="17" fill="#e9cf94" letter-spacing="3">ישראל</text>`;
  // table
  const st = (a, r, dy = 0) => `M${cx - a} ${cy - r + dy}H${cx + a}A${r} ${r} 0 0 1 ${cx + a} ${cy + r + dy}H${cx - a}A${r} ${r} 0 0 1 ${cx - a} ${cy - r + dy}Z`;
  h += `<path d="${st(A, R, 22)}" fill="#000" opacity=".55" filter="url(#fBlur)"/><path d="${st(A, R)}" fill="url(#gTable)" stroke="#2e190c" stroke-width="3"/><path d="${st(A, R - 22)}" fill="none" stroke="#e9cf94" stroke-opacity=".35" stroke-width="1.5"/><path d="${st(A - 40, R - 70)}" fill="#fff" opacity=".035"/>`;
  const since = CUR.since || GOV.map(g => g.since).filter(Boolean).sort()[0];
  h += menorah(cx, cy - 34, 1.1, '#e9cf94', 1.3) + `<text x="${cx}" y="${cy + 8}" text-anchor="middle" font-family="Heebo,sans-serif" font-weight="800" font-size="34" fill="#f1dcae">ממשלת ישראל ה-${esc(CUR.govNo)}</text><text x="${cx}" y="${cy + 38}" text-anchor="middle" font-size="16" fill="#d9c09a" font-weight="600">${n} שרים · ${deps.length} סגני שרים${ARCH() ? (phasesOf()[GPH] ? ` · ${dt(phasesOf()[GPH].date)}–${dt(phasesOf()[GPH].to)}` : '') : since ? ` · הושבעה ב-${dt(since)}` : ''}</text>`;
  // seats around the table: the PM at the head, then by protocol order alternating to each side
  const T = stadium(cx, cy, A, R + 60), step = T.L / Math.max(n, 1);
  let seats = '';
  mins.forEach((g, i) => {
    const k = Math.ceil(i / 2), s = i === 0 ? 0 : (i % 2 ? -1 : 1) * k * step; const q = T.at(s); const pm = i === 0;
    const ang = Math.atan2(q.ny, q.nx) * 180 / Math.PI + 90; const bx = q.x + q.nx * 25, by = q.y + q.ny * 25; const bw = pm ? 76 : 62, bh = pm ? 26 : 22;
    const r = pm ? 32 : 27, c = fcol(g.faction), p = BY[g.pid]; const ph = face(g.pid);
    const plate = plateLines(plateTitle(g)), pw = Math.max(50, Math.max(...plate.map(l => l.length)) * 6.2 + 14), plh = plate.length * 11 + 8, px = q.x - q.nx * (plate.length > 1 ? 80 : 76), py = q.y - q.ny * (plate.length > 1 ? 80 : 76);
    const fx = q.x - q.nx * 50, fy = q.y - q.ny * 50;
    const lq = { x: q.x + q.nx * 64, y: q.y + q.ny * 64 }; let ny1, ny2; if (q.ny < -.35) { ny1 = lq.y - 10; ny2 = lq.y + 6 } else if (q.ny > .35) { ny1 = lq.y + 4; ny2 = lq.y + 20 } else { ny1 = lq.y - 4; ny2 = lq.y + 12 }
    const lx = lq.x + q.nx * 34;
    seats += `<g class="cs ${mini ? '' : 'in'}" data-pid="${g.pid}" ${mini ? '' : 'tabindex="0" role="button"'} aria-label="${esc(g.name)}, ${esc((g.titles || [])[0] || '')}" style="--d:${(.15 + i * .045).toFixed(2)}s">`
      + `<rect x="${f2(fx - 15)}" y="${f2(fy - 10)}" width="30" height="20" rx="3" fill="#1d2f4a" stroke="#0b1626" transform="rotate(${f2(ang)} ${f2(fx)} ${f2(fy)})"/>`
      + `<rect x="${f2(px - pw / 2)}" y="${f2(py - plh / 2)}" width="${f2(pw)}" height="${plh}" rx="3" fill="#f1e7d0" stroke="#b08a4f" stroke-width="1"/><text class="plate" x="${f2(px)}" y="${f2(py - (plate.length - 1) * 5.5 + 3.3)}" text-anchor="middle">${plate.map((l, i) => `<tspan x="${f2(px)}" dy="${i ? 11 : 0}">${esc(l)}</tspan>`).join('')}</text>`
      + `<rect class="chair" x="${f2(bx - bw / 2)}" y="${f2(by - bh / 2)}" width="${bw}" height="${bh}" rx="10" fill="url(#gLeather)" stroke="#0d0805" stroke-width="1.5" transform="rotate(${f2(ang)} ${f2(bx)} ${f2(by)})"/>`
      + `<circle cx="${f2(q.x)}" cy="${f2(q.y)}" r="${r + 5}" fill="#1b110b"/>`
      + `<g class="phc"><circle cx="${f2(q.x)}" cy="${f2(q.y)}" r="${r}" fill="${esc(c)}"/>${ph ? svgFace(g.pid, q.x - r, q.y - r, 2 * r, '', !mini) : `<text x="${f2(q.x)}" y="${f2(q.y + r * .33)}" text-anchor="middle" fill="#fff" font-weight="800" font-size="${f2(r * .8)}">${esc(initials(g.name))}</text>`}<circle cx="${f2(q.x)}" cy="${f2(q.y)}" r="${r}" fill="none" stroke="${pm ? '#e9cf94' : esc(c)}" stroke-width="${pm ? 4 : 3}" ${g.isMk ? '' : 'stroke-dasharray="6 3"'}/></g>`
      + `<text class="cname" x="${f2(lx)}" y="${f2(ny1)}" text-anchor="middle">${esc(g.name)}</text><text class="crole" x="${f2(lx)}" y="${f2(ny2)}" text-anchor="middle">${esc(g.faction || '')}</text></g>`;
  });
  if (deps.length) {
    const y = 885, sp = 150, x0 = cx - (deps.length - 1) * sp / 2;
    h += `<text x="${cx}" y="${y - 44}" text-anchor="middle" font-size="14" font-weight="800" fill="#d9c09a" letter-spacing="2">סגני השרים</text>`;
    deps.forEach((g, i) => {
      const x = x0 + i * sp, r = 22, c = fcol(g.faction), ph = face(g.pid);
      seats += `<g class="cs ${mini ? '' : 'in'}" data-pid="${g.pid}" ${mini ? '' : 'tabindex="0" role="button"'} aria-label="${esc(g.name)}, ${esc((g.titles || [])[0] || '')}" style="--d:${(1.2 + i * .06).toFixed(2)}s"><rect x="${x - 28}" y="${y + 10}" width="56" height="18" rx="8" fill="url(#gLeather)"/><circle cx="${x}" cy="${y}" r="${r + 4}" fill="#1b110b"/><g class="phc"><circle cx="${x}" cy="${y}" r="${r}" fill="${esc(c)}"/>${ph ? svgFace(g.pid, x - r, y - r, 2 * r, '', !mini) : ''}<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${esc(c)}" stroke-width="2.5"/></g><text class="cname" x="${x}" y="${y + 48}" text-anchor="middle" style="font-size:13px">${esc(g.name)}</text><text class="crole" x="${x}" y="${y + 64}" text-anchor="middle">${esc(roleShort((g.titles || [])[0], 26))}</text></g>`;
    });
  }
  svg.innerHTML = h + seats;
}

TALL.addEventListener('change', () => { if ($('#cab').dataset.done) cabinet($('#cab')) });

// in an earlier Knesset the government changed: pick a version, and the room, the table and the list follow
let GPH = null;
const phasesOf = () => ARCH() ? D.govs?.[KN()]?.phases || [] : [];
function useGovPhase(i) {
  const ph = phasesOf(); if (!ph.length) return; i = i == null ? ph.length - 1 : clamp(i, 0, ph.length - 1); if (GPH === i) return; GPH = i;
  const x = ph[i]; GOV = x.members.map(g => ({ ...g, gov: x.gov })); GOVBY = {}; GOV.forEach(g => GOVBY[g.pid] = g); CUR.govNo = x.gov; CUR.since = x.since; $('#cab') && delete $('#cab').dataset.done;
}
function govPhasesBar() {
  const ph = phasesOf(), el = $('#govPh'); if (!ph.length || ph.length < 2) { el.hidden = true; return }
  el.hidden = false;
  el.innerHTML = `<p class="gph-h">הממשלות והשינויים בהרכב בכנסת ה-${KN()}</p><div class="gph">${ph.map((x, i) => `<button type="button" data-ph="${i}" aria-pressed="${i === GPH}"><small>${dt(x.date)} – ${dt(x.to)}</small><b>${esc(x.label)}</b><em>הממשלה ה-${x.gov} · ${x.members.filter(g => !g.dep).length} שרים</em></button>`).join('')}</div>`;
  $$('[data-ph]', el).forEach(b => b.addEventListener('click', () => { useGovPhase(+b.dataset.ph); governmentPage(); animate($('#v-government')) }));
  $('[aria-pressed=true]', el)?.scrollIntoView({ block: 'nearest', inline: 'center' });
}
function governmentPage() {
  if (ARCH()) { if (GPH == null) useGovPhase(); govPhasesBar() } else $('#govPh').hidden = true;
  if (!$('#cab').dataset.done) {
    cabinet($('#cab')); $('#cab').dataset.done = 1; if (!$('#cabBox').dataset.pop) { $('#cabBox').dataset.pop = 1; popper($('#cabBox'), $('#cpop'), '.cs') }
    const mins = GOV.filter(g => !isDeputy(g)), deps = GOV.filter(isDeputy); const since = CUR.since || GOV.map(g => g.since).filter(Boolean).sort()[0];
    $('#govEy').textContent = `ממשלת ישראל ה-${CUR.govNo}${ARCH() ? ` · ארכיון` : ''}`;
    const PH = phasesOf()[GPH];
    const nonMk = GOV.filter(g => !g.isMk).length;
    $('#govSub').textContent = ARCH() ? `${PH ? `בין ${dt(PH.date)} ל-${dt(PH.to)}` : `בסוף הכנסת ה-${KN()}`}: ${mins.length} שרים ו-${deps.length} סגני שרים.` : `${mins.length} שרים ו-${deps.length} סגני שרים${since ? `, הושבעה ב-${dt(since)}` : ''}.`;
    $('#cabNote').textContent = nonMk ? `מסגרת מקווקוות: ${ARCH() ? 'התפטר/ה מהכנסת לפי החוק הנורבגי' : 'אינו/ה חבר/ת כנסת (התפטר/ה לפי החוק הנורבגי או לא נבחר/ה)'}.` : '';
    $('#govGridH').innerHTML = ARCH() ? `<div><p class="ey">השרים</p><h2>חברי הממשלה ה-${CUR.govNo}</h2><p>התפקידים בתקופה שנבחרה, והציון בכנסת ה-${KN()}.</p></div>` : `<div><p class="ey">השרים</p><h2>כל חברי הממשלה</h2><p>התפקידים, טלפון הלשכה, והציון מהכנסת הקודמת למי שכיהן בה.</p></div>`;
    $('#govGrid').innerHTML = GOV.map(g => {
      const p = BY[g.pid] || { id: g.pid, name: g.name, k: {} }; const c = fcol(g.faction); const pt = portrait(g.pid); const xk = ARCH() ? p.k[KN()] : null; const xm = asMin(xk); const b = xm?.score != null ? { s: xm.score, k: KN(), t: 'minister' } : xk?.score != null ? { s: xk.score, k: KN(), t: xk.track } : ARCH() ? null : bestScore(p); const lob = ARCH() ? null : (D.government || []).find(x => x.pid === g.pid);
      return `<a class="minc" data-q="${esc(g.name + ' ' + (g.titles || [g.roles]).join(' '))}" href="${Object.keys(p.k).length ? '#mk-' + p.id : '#government'}" style="--c:${esc(c)}"><div class="im">${pt ? `<img src="${pt}" alt="" loading="lazy">` : `<b>${esc(initials(g.name))}</b>`}</div><div class="tx"><b>${esc(g.name)}</b><div class="t1">${esc((g.titles || [g.roles]).join(' · '))}</div><small>${esc(g.faction || '')}${g.isMk ? '' : ' · ' + gx(p, 'אינו חבר כנסת', 'אינה חברת כנסת')}</small>${lob?.phone ? `<small class="tel"><span class="wd">טלפון הלשכה: </span><span dir="ltr">${esc(lob.phone.replace(/,\s*/g, ', '))}</span></small>` : ''}<small>${b ? `ציון<span class="wd">${b.interim ? ' ביניים' : ''}</span> <span class="wd">${trkName(p, b.t || 'mk')} · הכנסת </span><span class="nw">${b.t === 'minister' ? gx(p, 'שר', 'שרה') : 'ח"כ'} · </span>ה-${b.k}` : ARCH() ? esc(whyNo(p, xk, KN(), true)) || 'אין ציון' : 'אין ציון מכנסת קודמת'}</small></div>${ring(b ? b.s : null)}</a>`;
    }).join('');
    // the report is always about the government on the page: today's, or the archived one chosen
    const RK0 = ARCH() ? KN() : NOW.knesset, inGov = ARCH() ? null : new Set(mins.map(g => g.pid));
    $('#minEy').textContent = ARCH() ? `הממשלה ה-${D.govs?.[RK0]?.gov || CUR.govNo} · ${years(RK0)}` : `הממשלה ה-${CUR.govNo}${since ? ` · מאז ${dt(since)}` : ''}`;
    const mn = P.filter(p => (!inGov || inGov.has(p.id)) && asMin(p.k[RK0])?.score != null).sort((a, b) => asMin(b.k[RK0]).score - asMin(a.k[RK0]).score);
    const pre = RK0 === NOW.knesset ? '#' : `#k${RK0}/`, n5 = Math.min(5, Math.floor(mn.length / 2));
    const mcard = (p, good) => { const x = asMin(p.k[RK0]), t = traits(p, RK0, 'minister'), line = good ? t.good[0] : t.bad[0];
      const org = [...new Set(x.roles.filter(r => [39, 57, 45].includes(r.pos)).map(r => r.pos === 45 ? 'ראש הממשלה' : shortMin(r.org)))].slice(0, 2).join(' · ');
      return `<a class="stc" href="${pre}mk-${p.id}">${face(p.id) ? `<img src="${face(p.id)}" alt="" loading="lazy">` : `<span class="ini">${esc(initials(p.name))}</span>`}<span class="stn"><b>${esc(p.name)}</b><small>${esc(org)}</small>${line ? `<em class="${good ? 'good' : 'bad'}">${esc(line)}</em>` : ''}</span>${ring(x.score)}</a>` };
    const prevK = Object.keys(D.govs || {}).sort((a, b) => b - a)[0], prevG = prevK && D.govs[prevK].gov;
    $('#minStand').hidden = ARCH() && n5 < 3;
    $('#minStand .more').hidden = n5 < 3;
    if (n5 < 3) {
      const days = since ? Math.max(0, Math.round((new Date(D.generated) - new Date(since)) / 864e5)) : null;
      const q = mins.reduce((t, g) => t + (BY[g.pid]?.k[RK0]?.minister?.q || 0), 0);
      $('#minStandL').innerHTML = `<div class="minwait"><div><b>עוד אין ציון לשרי הממשלה הנוכחית</b><p>${days != null ? `הממשלה הושבעה ${days < 2 ? 'רק עכשיו' : `לפני ${days} ימים`}. ` : ''}ציון השר נמדד בעיקר לפי המענה של המשרד לשאילתות של חברי הכנסת, ועד עכשיו ${q ? `הופנו למשרדי השרים ${q} שאילתות` : 'עוד לא הופנו שאילתות למשרדי השרים'}. הציון יופיע כאן כשיצטברו מספיק שאילתות כדי למדוד מענה.</p></div>${prevG ? `<a class="btn dark" href="#k${prevK}/government" data-goto="minStand">לדוח השרים של הממשלה ה-${prevG} ←</a>` : ''}</div>`;
    } else $('#minStandL').innerHTML = `<div class="stcol"><h3 class="sth up">בראש הדירוג</h3>${mn.slice(0, n5).map(p => mcard(p, true)).join('')}</div><div class="stcol"><h3 class="sth down">בתחתית הדירוג</h3>${mn.slice(-n5).reverse().map(p => mcard(p, false)).join('')}</div>`;
    $('#minStand .more').setAttribute('href', `${pre}rankings-minister`);
    const gq = $('#govQ'); gq.value = ''; $('#govNone').hidden = true;
    gq.oninput = () => { const q = gq.value.trim(); let n = 0; $$('#govGrid .minc').forEach(a => { const on = !q || a.dataset.q.includes(q); a.hidden = !on; n += on }); $('#govNone').hidden = !!n };
  }
}

// ======================================================================================
// LANDING: where to go, and the state of play right now
// ======================================================================================
function plenumThumb() {
  const seats = layout(); const R = 151, y0 = 24, dx = Math.sqrt(R * R - (HC.y - y0) ** 2);
  let h = `<path d="M${f2(HC.x - dx)} ${y0}A${R} ${R} 0 1 0 ${f2(HC.x + dx)} ${y0}Z" fill="url(#gFloor)"/><path d="M117 44L117 149A23 20 0 0 0 163 149L163 44" fill="none" stroke="#b4825a" stroke-width="6" stroke-linecap="round"/>`;
  for (const { x, y, pid, m } of seats) { const c = fcol(m.faction), ph = face(pid); h += `<circle cx="${x}" cy="${y}" r="5.6" fill="${esc(c)}"/>${ph ? svgFace(pid, x - 4.8, y - 4.8, 9.6) : ''}` }
  return `<svg viewBox="-4 18 288 262" aria-hidden="true">${h}</svg>`;
}
function nowPanel() {
  const G = groups(), n = G.co.length + G.out.length + G.op.length, w = x => (x / n * 100).toFixed(2) + '%';
  if (ARCH()) {
    const xs = P.map(p => p.k[KN()]).filter(Boolean); const laws = new Set(xs.flatMap(x => (x.laws || []).map(l => l[0]))).size;
    $('#homeNow').innerHTML = `<div class="nowcard"><h3>הכנסת ה-${KN()} בסוף דרכה</h3>
    <div class="blocs3"><div class="co"><b class="num">${G.co.length}</b><span>קואליציה</span></div><div class="op"><b class="num">${G.op.length}</b><span>אופוזיציה</span></div></div>
    <div class="bar3"><i class="co" style="width:${w(G.co.length)}"></i><i class="op" style="width:${w(G.op.length)}"></i><span class="m61" style="inset-inline-start:${w(61)}"></span></div>
    <ul><li>${years(KN())} · ${xs.length} חברי כנסת כיהנו בה</li><li>הממשלה ה-${CUR.govNo}, ${GOV.filter(g => !isDeputy(g)).length} שרים בסופה</li><li>${fmt(laws, 0)} הצעות חוק פרטיות הפכו לחוק</li></ul>
    <a class="btn gold" href="#plenum">למליאה של אז ←</a></div>`;
    return;
  }
  const outF = facOrder().filter(f => grp(FC[f]?.coalition) === 'out');
  $('#homeNow').innerHTML = `<div class="nowcard"><h3>המצב במליאה עכשיו</h3>
    <div class="blocs3"><div class="co"><b class="num">${G.co.length}</b><span>קואליציה</span></div>${G.out.length ? `<div class="out"><b class="num">${G.out.length}</b><span>בין הגושים</span></div>` : ''}<div class="op"><b class="num">${G.op.length}</b><span>אופוזיציה</span></div></div>
    <div class="bar3"><i class="co" style="width:${w(G.co.length)}"></i><i class="out" style="width:${w(G.out.length)}"></i><i class="op" style="width:${w(G.op.length)}"></i><span class="m61" style="inset-inline-start:${w(61)}"></span></div>
    ${outF.length ? `<p>בין הגושים: ${outF.map(f => `<b>${esc(f)}</b> (${esc(FC[f].label || GRPL.out)})`).join(', ')}.</p>` : ''}
    ${NOW.confidence ? `<p>${esc(NOW.confidence.note)}, ב-${dt(NOW.confidence.date)}.</p>` : ''}
    <ul><li hidden><a href="#plenum" data-goto="sec-day" id="homeNext"></a></li><li><span class="live-dot off" id="liveDot3"></span><span id="liveTxt">נוכחות במשכן: בודקים…</span></li><li>${GOV.filter(g => !isDeputy(g)).length} שרים ו-${GOV.filter(isDeputy).length} סגני שרים בממשלה ה-${CUR.govNo}</li><li>עודכן ב-${dt(D.generated)}</li></ul>
    <a class="btn gold" href="#plenum">למליאה ←</a></div>`;
}
function gates() {
  const K = KN(), cur = (CUR.members || []).map(m => BY[m.pid]).filter(Boolean);
  const facesHTML = cur.filter(p => PHOTO.has(p.id)).sort((a, b) => (NM[a.id].seat || NM[a.id].aseat || 0) - (NM[b.id].seat || NM[b.id].aseat || 0)).slice(0, 21).map(p => htmlFace(p.id)).join('');
  const k25 = hasScores(K) ? K : [...new Set(P.flatMap(p => Object.keys(p.k)))].filter(hasScores).sort().pop();
  const top = k25 ? P.filter(p => p.k[k25]?.track === 'mk' && p.k[k25].score != null && (k25 !== NOW.knesset || NMNOW[p.id])).sort((a, b) => b.k[k25].score - a.k[k25].score).slice(0, 3) : [];
  const now = nowIL(); const nx = (NOW.committees || []).flatMap(c => (c.sessions || []).filter(x => x.start >= now && !cancelled(x)).map(x => ({ c, x }))).sort((a, b) => a.x.start.localeCompare(b.x.start))[0];
  const G = (href, cls, ey, title, body, vis) => `<a class="gate ${cls}" href="${href}"><div class="gv">${vis}</div><div class="gt"><p class="ey">${ey}</p><h2>${title}</h2><p>${body}</p><span class="go">כניסה ←</span></div></a>`;
  $('#gates').innerHTML =
    G('#plenum', 'big dark', `הכנסת ה-${K}`, 'הכנסת', ARCH() ? `כל ${cur.length} חברי הכנסת ה-${K} בסוף הקדנציה, לפי סיעה וגוש, והשרים סביב שולחן הממשלה.` : 'כל 120 חברי הכנסת במושבים שלהם, והשרים סביב שולחן הממשלה. לפי סיעה, גוש, נוכחות עכשיו והצבעות.', plenumThumb())
    + G('#government', 'big dark wood', `הממשלה ה-${CUR.govNo}`, 'חדר הממשלה', ARCH() ? `${GOV.filter(g => !isDeputy(g)).length} השרים בסוף הכנסת ה-${K}, ודוח השרים: מי ענה לשאילתות הציבור.` : `${GOV.filter(g => !isDeputy(g)).length} שרים סביב השולחן לפי הסדר הרשמי, עם התפקידים והטלפונים של הלשכות.`, '<svg id="gateCab"></svg>')
    + G('#mks', '', `${cur.length} חברי כנסת`, 'חברי הכנסת', 'דף אישי לכל אחד: נוכחות, הצבעות, חקיקה, שאילתות, הוצאות ופרטי קשר.', `<div class="gfaces">${facesHTML}</div>`)
    + G('#parties', '', `${(CUR.factions || []).length} סיעות`, 'המפלגות', 'ציון לכל מפלגה, מי בקואליציה ומי באופוזיציה, ומה עשו חברי כל סיעה.', `<div class="glogos">${[...new Map((CUR.factions || []).map(f => [logoOf(f.name) || f.name, f.name])).values()].map(n => plogo(n, 'md')).join('')}</div>`)
    + G('#rankings', '', k25 ? `הכנסת ה-${k25}${intTag(k25)}` : 'דירוגים', 'הדירוגים', 'מי עבד הכי קשה? ציון הוגן שמשווה כל אחד לחברי הגוש שלו, ודירוג לפי כל מדד.', `<ol class="gtop">${top.map(p => `<li>${av(p, 'sm')}<span>${esc(p.name)}</span>${ring(p.k[k25].score)}</li>`).join('')}</ol>`)
    + (ARCH() ? G('#k' + NOW.knesset + '/home', 'sm', 'חזרה להווה', `הכנסת ה-${NOW.knesset}`, 'הכנסת הנוכחית, הממשלה שלה והנתונים שמתעדכנים כל יום.', '') : G('#committees', 'sm', `${(NOW.committees || []).filter(c => c.members.length).length} ועדות`, 'הוועדות', nx ? `הישיבה הבאה: ${esc(nx.c.name)}, ${esc(dtt(nx.x.start))}` : 'מי יושב בכל ועדה ומה על סדר היום.', ''))
    + (ARCH() ? '' : G('#schedule', 'sm', 'היום והשבוע', 'הלו"ז', 'כל ישיבות המליאה והוועדות על לוח אחד, ומה קורה עכשיו.', ''))
    + G('#insights', 'sm', 'מאחורי ההצבעות', 'תובנות', 'מי הורחק מהדיונים, מי הצביע נגד הסיעה שלו, מי עובד עם הצד השני ומתי הכנסת באמת עובדת.', '')
    + G('#lobbyists', 'sm', 'מי מייצג את מי', 'שדלנות', 'השדלנים הרשומים בכנסת, הלקוחות שלהם, ובאילו דיונים בוועדות ישבו.', '')
    + G('#compare', 'sm', 'זה מול זה', 'השוואה', 'בחרו שני חברי כנסת או שרים, ושתפו את ההשוואה בקישור.', '')
    + (ARCH() ? '' : G('#press', 'sm', 'נתונים פתוחים', 'לעיתונאים ולארגונים', 'הורדת כל הנתונים, הטמעת כרטיס בכתבה, ושיתופי פעולה.', '')
    + G('#method', 'sm', 'שקיפות', 'איך מודדים', 'איך מחושב הציון, מאיפה מגיע כל נתון, ומה המגבלות.', ''));
  const sm = $$('#gates .gate.sm'); if (sm.length % 3 === 1) sm[sm.length - 1].classList.add('alone');   // the last row is one card
  cabinet($('#gateCab'), true);
  nowPanel();
  if (!$('#homeFind').dataset.done) $('#homeFind').dataset.done = 1, suggest($('#homeFind'), $('#homeSugg'), q => {
    const it = [];
    P.filter(p => p.name.includes(q)).slice(0, 6).forEach(p => it.push({ html: `${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))}${roleLine(p) ? ' · ' + esc(roleLine(p).split(' · ')[0]) : ''}</small></span>`, act: () => go('#mk-' + p.id) }));
    partiesOf(KN()).filter(p => p.name.includes(q)).slice(0, 3).forEach(p => it.push({ html: `${plogo(p.name, 'sm')}<span><b>${esc(p.name)}</b><small>מפלגה · ${p.seats || p.members.length} ${p.seats ? 'מושבים' : 'חברי כנסת'}</small></span>`, act: () => go('#party-' + encodeURIComponent(p.k + '-' + p.name)) }));
    (ARCH() ? [] : NOW.committees || []).filter(c => c.name.includes(q)).slice(0, 3).forEach(c => it.push({ html: `<span class="av sm" style="--c:var(--gold3)">ו</span><span><b>${esc(c.name)}</b><small>ועדה</small></span>`, act: () => go('#committee-' + c.id) }));
    return it;
  });
}

// ======================================================================================
// HOME PAGE SECTIONS
// ======================================================================================
const rowHTML = (p, n, k, val) => `<a class="row" href="#mk-${p.id}"><span class="n">${n}</span>${av(p, '', fcol(p.k[k]?.faction))}<span><b>${esc(p.name)}</b><small>${esc(p.k[k]?.faction)}${serving(p) ? ' · מכהן/ת עכשיו' : ''}</small></span>${val}</a>`;
function homeSections() {
  // what this part shows (the last full Knesset, the spending) comes with the rest of the data
  if (!MORE) return;
  const tb = P.reduce((s, p) => s + Object.values(p.k).reduce((a, x) => a + x.bills.lead, 0), 0);
  const FK = ARCH() ? KN() : [...new Set(P.flatMap(p => Object.keys(p.k)))].filter(fullScored).sort().pop();
  $$('.sumK').forEach(e => e.textContent = `סיכום הכנסת ה-${FK} · ${years(FK)}`); $$('.sumKn').forEach(e => e.textContent = `${e.textContent.startsWith('כ') ? '' : 'ה'}כנסת ה-${FK}`); $$('.sumGov').forEach(e => e.textContent = `הממשלה ה-${D.govs?.[FK]?.gov || CUR.govNo}`);
  $('#figs').innerHTML = [[(CUR.members || []).length, `חברי הכנסת ה-${KN()}`], [GOV.length, `חברי הממשלה ה-${CUR.govNo}`], [(D.votes.k25 || 0) + (D.votes.k26 || 0), 'הצבעות במליאה נבדקו'], [tb, 'הצעות חוק פרטיות נספרו']].map(([b, s]) => `<div><b class="num" data-count="${b}">0</b><span>${esc(s)}</span></div>`).join('');
  const mk = P.filter(p => p.k[FK]?.track === 'mk' && p.k[FK].score != null).sort((a, b) => b.k[FK].score - a.k[FK].score);
  $('#topMk').innerHTML = mk.slice(0, 5).map(p => rowHTML(p, p.k[FK].rank, FK, ring(p.k[FK].score))).join('');
  $('#botMk').innerHTML = mk.slice(-5).reverse().map(p => rowHTML(p, p.k[FK].rank, FK, ring(p.k[FK].score))).join('');
  const mn = P.filter(p => p.k[FK]?.track === 'minister' && p.k[FK].score != null).sort((a, b) => b.k[FK].score - a.k[FK].score);
  const mrow = p => { const x = p.k[FK]; const orgs = [...new Set(x.roles.filter(r => [39, 57, 45].includes(r.pos)).map(r => r.pos === 45 ? 'ראש הממשלה' : r.org))].slice(0, 2).join(' · '); return `<a class="row" href="#mk-${p.id}"><span class="n">${x.rank}</span>${av(p, '', fcol(x.faction))}<span><b>${esc(p.name)}</b><small>${esc(orgs)}${x.minister?.q ? ` · ענה על ${fmt(x.minister.ans / x.minister.q * 100, 0)}% מהשאילתות` : ''}</small></span>${ring(x.score)}</a>` };
  $('#topMin').innerHTML = mn.slice(0, 4).map(mrow).join(''); $('#botMin').innerHTML = mn.slice(-4).reverse().map(mrow).join('');
  const pb = PARTY.filter(p => p.k === FK && p.score != null).sort((a, b) => b.score - a.score);
  $('#pbars').innerHTML = pb.map(p => `<a class="pbar" href="#party-${encodeURIComponent(p.k + '-' + p.name)}"><span><b>${esc(p.name)}</b><small>${p.members.length} חברי כנסת לאורך הקדנציה</small></span><div class="t"><i data-w="${p.score}" style="width:0;background:${esc(fcol(p.name))}"></i><span class="fc">${p.members.filter(id => PHOTO.has(id)).slice(0, 6).map(id => `<img src="img/f/${id}.webp" alt="" loading="lazy">`).join('')}</span></div><span class="num">${Math.round(p.score)}</span></a>`).join('');
  const ey = D.expenseYears?.length ? D.expenseYears[D.expenseYears.length - 1] : null;
  if (ey) {
    const rows = P.filter(p => (p.expenses || []).some(e => e.period === ey)).map(p => ({ p, e: p.expenses.find(e => e.period === ey) })).sort((a, b) => b.e.total - a.e.total); const st = D.expenseStats[String(ey)];
    $('#expMore').href = `#k${expK(ey)}/rankings-exp`;
    $('#expSub').textContent = `בתקופה ${ey} (הדוח האחרון שהכנסת פרסמה) ${st.n} חברי כנסת הוציאו ${nis(st.total)} מתקציב הקשר עם הציבור. ההוצאה החציונית: ${nis(st.median)} לחבר כנסת.`;
    $('#expTop').innerHTML = rows.slice(0, 6).map(({ p, e }, i) => `<a class="row" href="#mk-${p.id}"><span class="n">${i + 1}</span>${av(p)}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))}${e.n ? ` · ${fmt(e.n, 0)} רכישות` : ''}</small></span><span class="val num">${esc(nis(e.total))}</span></a>`).join('');
    const cs = D.expenseTop || [], cm = cs[0]?.[1] || 1;
    $('#expCat').innerHTML = cs.map(([n, v]) => `<div class="fr"><span>${esc(n)}</span><div class="t"><i data-w="${v / cm * 100}" style="width:0"></i></div><b>${esc(nis(v))}</b></div>`).join('');
  }
}

// ======================================================================================
// PEOPLE PAGES
// ======================================================================================
// the four pillars of the MK score, and the minister track's two
const PILL = { attend: ['נוכחות', 'הצבעות במליאה, נוכחות בוועדות שהוא חבר בהן ובמשכן'], committee: ['עבודה בוועדות', 'בכמה ישיבות ועדה השתתף, בכל הוועדות'], legis: ['חקיקה', 'הצעות חוק כיוזם ראשון, והצעות שהתקדמו'], oversight: ['פיקוח על הממשלה', 'שאילתות לשרים והצעות לסדר היום'], answer: ['מענה לשאילתות', 'כמה מהשאילתות של חברי הכנסת למשרד נענו, ותוך כמה זמן'] };
const WT = x => D.weights[x?.track === 'minister' ? 'minister' : 'mk'];
const pillarsOf = x => x?.pillars ? Object.entries(WT(x)).filter(([pn]) => x.pillars[pn] != null).map(([pn, pl]) => [pn, x.pillars[pn], pl.w]) : [];
const pillRows = (x, ranks) => pillarsOf(x).map(([pn, v, w]) => `<div class="plr"><span><b>${PILL[pn][0]}</b><small>${ranks && x.pRank?.[pn] ? `מקום ${x.pRank[pn][0]} מתוך ${x.pRank[pn][1]} · ` : ''}${w}% מהציון</small></span><div class="plbar"><i style="width:${f2(clamp(v, 2, 100))}%;background:${heat(v)}"></i></div><b class="num">${Math.round(v)}</b></div>`).join('');
// one sentence for anyone without a score, the same everywhere
const whyNo = (p, x, k, short) => {
  if (!x) return '';
  if (x.track === 'speaker') return short ? 'יו"ר הכנסת · לא מדורג' : 'יו"ר הכנסת לא מדורג: הוא מנהל את הדיונים ולא משתתף בהם כמו חבר כנסת.';
  if (x.track === 'short' && x.minTo) return short ? gx(p, 'סיים כשר', 'סיימה כשרה') + ` · ציון ראשון ב-${dt(new Date(Date.parse(x.minTo) + 21 * 864e5).toISOString())}` : `${gx(p, 'כיהן', 'כיהנה')} כ${gx(p, 'שר', 'שרה')} בממשלה היוצאת עד ${dt(x.minTo)}, ומאז ${gx(p, 'חבר', 'חברת')} כנסת מן המניין. בזמן שכיהנו כשרים, שרים אינם מגישים הצעות חוק פרטיות ושאילתות ואינם חברים בוועדות, ולכן הימים האלה אינם נמדדים כעבודת חבר כנסת. ציון ביניים ניתן אחרי שלושה שבועות כחבר כנסת מן המניין${x.interim ? `, והוא צפוי להופיע ב-${dt(new Date(Date.parse(x.minTo) + 21 * 864e5).toISOString())}` : ''}.`;
  // a deputy minister's days are not counted as an MK's either
  const dep = x.track === 'short' && x.interim && (x.roles || []).filter(r => r.pos === 40).sort((a, b) => a.e.localeCompare(b.e)).pop();
  if (dep) { const on = dep.e >= D.generated, first = dt(new Date(Date.parse(dep.e) + 21 * 864e5).toISOString());
    return short ? (on ? gx(p, 'סגן שר · לא מדורג', 'סגנית שר · לא מדורגת') : `${gx(p, 'סיים כסגן שר', 'סיימה כסגנית שר')} · ציון ראשון ב-${first}`)
      : on ? `${gx(p, 'מכהן כסגן שר', 'מכהנת כסגנית שר')} מאז ${dt(dep.s)}. הימים האלה אינם נמדדים כעבודת חבר כנסת מן המניין, ולכן אין ציון.` : `${gx(p, 'כיהן כסגן שר', 'כיהנה כסגנית שר')} עד ${dt(dep.e)}. הימים האלה אינם נמדדים כעבודת חבר כנסת מן המניין, ולכן ציון ראשון צפוי ב-${first}.` }
  // back after a break (a minister's resignation, say) is not new: anyone with an earlier Knesset came back
  const came = `${Object.keys(p.k).some(q => q < k) ? gx(p, 'חזר', 'חזרה') : gx(p, 'נכנס', 'נכנסה')} לכנסת ב-${dt(x.mkFrom)}`;
  if (x.track === 'short') return x.interim ? (short ? `${came} · עוד אין ציון` : `${came}, לפני פחות משלושה שבועות, ולכן עוד אין ציון.`) : (short ? 'כהונה קצרה · אין ציון' : `${gx(p, 'כיהן', 'כיהנה')} בכנסת ה-${k} פחות משלושה חודשים, ולכן אין מספיק נתונים לציון.`);
  if (x.track === 'minister') { const q = x.minister?.q || 0;
    return short ? (q < 5 ? gx(p, 'שר', 'שרה') + ' · מעט מדי שאילתות למדידה' : 'מסלול השרים · עוד אין ציון') : `${gx(p, 'שר נמדד', 'שרה נמדדת')} בעיקר לפי המענה של המשרד לשאילתות של חברי הכנסת (70% מהציון). ${q < 5 ? `בזמן הכהונה הופנו למשרד ${q ? 'רק ' + q + ' שאילתות' : 'אפס שאילתות'}, מעט מדי כדי למדוד מענה, ולכן אין ציון שר: נוכחות לבדה אינה השוואה הוגנת לשרים שנמדדים גם על מענה.` : 'עוד אין מספיק נתונים לחישוב.'}` }
  return short ? 'אין מספיק נתונים' : 'אין מספיק נתונים לחישוב ציון.';
};
const blocName = b => b === 'co' ? 'הקואליציה' : 'האופוזיציה';
// the side to show: between the blocs is said so (its MK score is ranked with the opposition group)
const sideChipX = x => x?.side === 'mid' ? '<span class="chip mid">בין הגושים</span>' : mkb(x) ? `<span class="chip ${mkb(x)}">${mkb(x) === 'co' ? 'קואליציה' : 'אופוזיציה'}</span>` : '';
const sideWord = x => x?.side === 'mid' ? 'בין הגושים' : blocName(mkb(x));
// a member who was both a minister and a regular MK (3 months or more each) has a score on each
// track: the main one (where most of the term was spent) and x.alt. asT gives the record as one track.
const RANKF = { score: null, partial: false, raw: null, parts: null, pillars: null, rank: null, of: null, pRank: null, facRank: null, facOf: null, blocRank: null, blocOf: null };
const asT = (x, t) => !x ? null : x.track === t ? x : x.alt?.track === t ? { ...x, ...RANKF, ...x.alt } : null;
const asMin = x => asT(x, 'minister');
const mkb = x => x?.mkBloc || x?.bloc;
const trkName = (p, t) => t === 'minister' ? gx(p, 'כשר', 'כשרה') : gx(p, 'כחבר כנסת', 'כחברת כנסת');
const trkDays = (x, t) => Math.max(1, Math.round((t === 'minister' ? x.minDays : x.regDays) / 30.44));
const altNote = (p, x) => { const a = x?.alt; if (!a || a.score == null) return ''; return `${gx(p, 'הוא כיהן', 'היא כיהנה')} גם ${trkDays(x, a.track)} חודשים ${trkName(p, a.track)}, ושם ${gx(p, 'נמדד', 'נמדדה')} בנפרד: ציון <b>${Math.round(a.score)}</b>, מקום ${a.rank} מתוך ${a.of} ${a.track === 'minister' ? 'שרים' : 'חברי כנסת'}.` };
// Shakuf's Minister Meter judges a ministry's results (goals, promises, official data): a different
// question from this site's, which is accountability to the Knesset. Linked, not mixed in.
const MMETER = { 'התחבורה': 62229, 'לביטחון לאומי': 63072, 'לביטחון הפנים': 63072, 'להגנת הסביבה': 63459, 'החינוך': 64185 };
const mmeter = x => { const r = (x.roles || []).find(r => [39, 57].includes(r.pos) && Object.keys(MMETER).some(m => (r.org || '').includes(m))); if (!r) return null; const id = MMETER[Object.keys(MMETER).find(m => r.org.includes(m))]; return { org: r.org, url: `https://shakuf.co.il/data/${id}` } };
const prevScoreOf = (p, k) => { const z = Object.keys(p.k || {}).filter(q => q < k && p.k[q].score != null).sort().pop(); return z ? { k: z, x: p.k[z] } : null };
const pcard = (p, k) => {
  const x = p.k[k], cur = k === NOW.knesset, m = k === KN() ? NM[p.id] : null, f = m ? m.faction : x.faction, c = fcol(f); const pt = portrait(p.id);
  // MK cards compare MKs only: a minister's score is on another scale, so it is not shown among them
  const xm = asT(x, 'mk'), s = xm?.score ?? null, minOnly = s == null && !!asMin(x); const pv = cur && s == null ? prevScoreOf(p, k) : null;
  const role = m ? (GOVBY[p.id] ? (GOVBY[p.id].titles || [])[0] : m.primary) : '';
  const sub = s != null ? `מקום ${xm.rank} מתוך ${xm.of}${x.interim ? ' · ביניים' : ''}${xm.partial ? ' · חלקי' : ''}` : minOnly ? gx(p, 'שר · נמדד בדירוג השרים', 'שרה · נמדדת בדירוג השרים') : whyNo(p, x, k, true);
  const subH = esc(sub).replace(' · ביניים', '<span class="wd"> · ביניים</span>');
  // the score, as a coloured gauge; votes alone are not the measure, so they are not shown here
  const badge = ring(s);
  const bl = m ? sideChip(m) : x.bloc ? `<span class="chip ${x.bloc}">${x.bloc === 'co' ? 'קואליציה' : 'אופוזיציה'}</span>` : '';
  return `<a class="pc" href="#mk-${p.id}" style="--c:${esc(c)}"><div class="im">${pt ? `<img src="${pt}" alt="" loading="lazy" decoding="async">` : `<b>${esc(initials(p.name))}</b>`}<span class="sc${s == null ? ' none' : ''}">${badge}</span>${bl ? `<span class="tg">${bl}</span>` : ''}</div><div class="tx"><b>${esc(p.name)}</b><small class="fl">${plogo(f, 'xs')}${esc(f)}</small><small class="${role ? 'rl' : ''}">${role ? esc(role) : subH}</small>${role ? `<small>${subH}</small>` : ''}</div></a>`;
};
const mcard = (p, k, extra = '') => { const x = p.k[k] || {}; const s = x.score ?? null; const m = k === KN() ? NM[p.id] : null; return `<a class="mcard" href="#mk-${p.id}">${av(p)}<span class="nm"><b>${esc(p.name)}</b><small>${extra || esc(m ? m.faction : x.faction || '')}</small><small>${esc(s != null ? `מקום ${x.rank} מתוך ${x.of}` : whyNo(p, x, k, true))}</small></span>${ring(s)}</a>` };

let MK = null, MF = '';
const facOf = p => MK === NOW.knesset && NMNOW[p.id] ? NMNOW[p.id].faction : p.k[MK].faction;
const fillMkFilters = () => {
  const cnt = {}; P.filter(p => p.k[MK] && (MK !== NOW.knesset || NMNOW[p.id])).forEach(p => { const f = facOf(p); cnt[f] = (cnt[f] || 0) + 1 });
  const fs = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a] || a.localeCompare(b, 'he')); if (!fs.includes(MF)) MF = '';
  $('#mf').innerHTML = `<button type="button" data-f="" aria-pressed="${!MF}">כל המפלגות</button>` + fs.map(f => `<button type="button" data-f="${esc(f)}" aria-pressed="${MF === f}" style="--c:${esc(fcol(f))}">${plogo(f, 'sm')}<span>${esc(f)}</span><small>${cnt[f]}</small></button>`).join('');
  // a Knesset with no scores yet can't be sorted by score
  const so = $('#ms option[value=score]'), none = !hasScores(MK); so.hidden = none; if (none && $('#ms').value === 'score') $('#ms').value = 'vote';
  $('#mksNote').innerHTML = none ? `הכנסת ה-${esc(MK)} התחילה לפני זמן קצר, ולכן אין עדיין ציון פעילות. הציון הראשון יתפרסם ב${esc(scoreDate(MK))}.` : isInterim(MK) ? `<b>ציון ביניים:</b> הכנסת ה-${esc(MK)} התחילה לפני זמן קצר, והציונים מבוססים על השבועות הראשונים שלה. הם מחושבים בדיוק כמו הציון המלא, אבל עוד ישתנו הרבה. הציון המלא, על חצי שנה של עבודה, יתפרסם ב${esc(scoreDate(MK))}. שרים נמדדים בנפרד.` : MK !== NOW.knesset ? `הכנסת ה-${esc(MK)} (${years(MK)}): כל מי שכיהן בה, גם מי שעזב באמצע. הציון משווה כל אחד לחברי הגוש שלו.` : '';
};
// below the plenum: who stands out in the ranking, then every member (or every faction)
let KTAB = 'parties';
function knessetBelow(tab) {
  if (tab) KTAB = tab;
  $('#kpMks').hidden = KTAB !== 'mks'; $('#kpParties').hidden = KTAB !== 'parties';
  $$('.ktabs a').forEach(a => a.setAttribute('aria-selected', a.dataset.kt === KTAB));
  $('#ktMks').textContent = `חברי הכנסת (${P.filter(p => p.k[MK] && (MK !== NOW.knesset || NMNOW[p.id])).length})`;
  $('#ktParties').textContent = `הסיעות (${partiesOf(PK).length})`;
  standouts();
  if (KTAB === 'mks') { fillMkFilters(); renderMks() } else partiesView();
}
function standouts() {
  const k = MK, sec = $('#sec-stand');
  const L = P.filter(p => { const x = p.k[k]; return x?.score != null && x.track === 'mk' && (k !== NOW.knesset || NMNOW[p.id]) }).sort((a, b) => b.k[k].score - a.k[k].score);
  sec.hidden = L.length < 12; if (sec.hidden) return;
  const pre = k === NOW.knesset ? '#' : `#k${k}/`;
  const card = (p, good) => { const x = p.k[k], t = traits(p, k), line = good ? t.good[0] : t.bad[0], f = x.faction;
    return `<a class="stc" href="${pre}mk-${p.id}">${face(p.id) ? `<img src="${face(p.id)}" alt="" loading="lazy">` : `<span class="ini">${esc(initials(p.name))}</span>`}<span class="stn"><b>${esc(p.name)}</b><small>${plogo(f, 'xs')}${esc(f)} · ${blocName(mkb(x))}</small>${line ? `<em class="${good ? 'good' : 'bad'}">${esc(line)}</em>` : ''}</span>${ring(x.score)}</a>` };
  $('#standNote').innerHTML = `הציון משווה כל חבר כנסת לחברי הגוש שלו (קואליציה או אופוזיציה), כך ששני הגושים נמדדים באותו סרגל.${isInterim(k) ? ' <b>ציון ביניים</b>: הכנסת התחילה לפני זמן קצר.' : ''} שרים מדורגים בנפרד. <a class="more" href="${pre}rankings">לדירוג המלא ←</a>`;
  $('#stand').innerHTML = `<div class="stcol"><h3 class="sth up">בראש הדירוג</h3>${L.slice(0, 5).map(p => card(p, true)).join('')}</div><div class="stcol"><h3 class="sth down">בתחתית הדירוג</h3>${L.slice(-5).reverse().map(p => card(p, false)).join('')}</div>`;
}
const renderMks = () => {
  const q = $('#mq').value.trim(), s = $('#ms').value;
  let L = P.filter(p => p.k[MK]); if (MK === NOW.knesset) L = L.filter(p => NMNOW[p.id]); if (q) L = L.filter(p => p.name.includes(q)); if (MF) L = L.filter(p => facOf(p) === MF);
  const key = { score: p => asT(p.k[MK], 'mk')?.score ?? -1, vote: p => p.k[MK].voteRate ?? -1, bills: p => p.k[MK].bills.lead, laws: p => p.k[MK].bills.law, exp: p => p.expenses?.[0]?.total ?? -1, seat: p => -(NMNOW[p.id]?.seat ?? 999) };
  L.sort(s === 'name' ? (a, b) => a.name.localeCompare(b.name, 'he') : (a, b) => key[s](b) - key[s](a));
  $('#mc').textContent = L.length + ' חברי כנסת'; pager($('#mgrid'), L.map(p => pcard(p, MK)), { n: 24, key: `mks${MK}${s}${MF}|${q}` });
  if (!L.length) $('#mgrid').innerHTML = '<p>לא נמצאו תוצאות.</p>';
};

// mini plenum used on profiles and party pages
function seatMini(hi, photoPid) {
  const seats = layout(); let h = '';
  const R = 151, y0 = 24, dx = Math.sqrt(R * R - (HC.y - y0) ** 2);
  h += `<path d="M${f2(HC.x - dx)} ${y0}A${R} ${R} 0 1 0 ${f2(HC.x + dx)} ${y0}Z" fill="url(#gFloor)"/><path d="M117 44L117 149A23 20 0 0 0 163 149L163 44" fill="none" stroke="#b4825a" stroke-width="6" stroke-linecap="round"/>`;
  let top = '';
  for (const { x, y, pid, m } of seats) {
    const on = hi.has(pid);
    if (on && photoPid === pid && face(pid)) top += `<circle cx="${x}" cy="${y}" r="14" fill="#e9cf94"/><image href="${face(pid)}" x="${x - 12.5}" y="${y - 12.5}" width="25" height="25" clip-path="url(#cc)"/><circle class="pulse-ring" cx="${x}" cy="${y}" r="14"/>`;
    else if (on) top += `<circle cx="${x}" cy="${y}" r="6" fill="${esc(fcol(m.faction))}" stroke="#e9cf94" stroke-width="1.8"/>`;
    else h += `<circle cx="${x}" cy="${y}" r="5" fill="#2f5579"/>`;
  }
  return `<svg viewBox="-4 18 288 262" style="width:100%;height:auto;display:block;border-radius:14px;background:#0b1828" role="img" aria-label="מפת המליאה">${h + top}</svg>`;
}

// social networks: brand marks drawn in the current colour
const SOC = {
  facebook: ['פייסבוק', '<path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.5-1.5h1.6V4.4A21 21 0 0 0 14.3 4c-2.3 0-3.9 1.4-3.9 4v2.5H7.8v3h2.6V21z"/>'],
  x: ['X (טוויטר)', '<path d="M17.8 3h3L14.2 10.6 22 21h-6.1l-4.8-6.3L5.6 21h-3l7-8.1L2.2 3h6.2l4.4 5.8zm-1 16.2h1.7L7.4 4.7H5.6z"/>'],
  instagram: ['אינסטגרם', '<path fill-rule="evenodd" d="M7.5 3h9A4.5 4.5 0 0 1 21 7.5v9a4.5 4.5 0 0 1-4.5 4.5h-9A4.5 4.5 0 0 1 3 16.5v-9A4.5 4.5 0 0 1 7.5 3zm0 2A2.5 2.5 0 0 0 5 7.5v9A2.5 2.5 0 0 0 7.5 19h9a2.5 2.5 0 0 0 2.5-2.5v-9A2.5 2.5 0 0 0 16.5 5zM12 7.8a4.2 4.2 0 1 1 0 8.4 4.2 4.2 0 0 1 0-8.4zm0 2a2.2 2.2 0 1 0 0 4.4 2.2 2.2 0 0 0 0-4.4zM17 6a1 1 0 1 1 0 2 1 1 0 0 1 0-2z"/>'],
  tiktok: ['טיקטוק', '<path d="M14 3h2.8a4.6 4.6 0 0 0 4.2 4.2V10a7.4 7.4 0 0 1-4.2-1.3v6.6A5.7 5.7 0 1 1 11.1 9.6v2.9a2.9 2.9 0 1 0 2.9 2.8z"/>'],
  telegram: ['טלגרם', '<path d="M20.7 4.2 2.9 11.1c-1.2.5-1.2 1.2-.2 1.5l4.6 1.4 1.7 5.4c.2.6.4.8.9.8.4 0 .6-.2.9-.5l2.2-2.1 4.6 3.4c.8.5 1.5.2 1.7-.8l3-14.2c.3-1.3-.5-1.9-1.6-1.4zM8.6 13.7l9.3-5.9c.5-.3.9-.1.5.2l-7.9 7.2-.3 3.3z"/>'],
  youtube: ['יוטיוב', '<path fill-rule="evenodd" d="M21.6 7.2c.4 1.5.4 4.8.4 4.8s0 3.3-.4 4.8a2.5 2.5 0 0 1-1.8 1.8C18.3 19 12 19 12 19s-6.3 0-7.8-.4a2.5 2.5 0 0 1-1.8-1.8C2 15.3 2 12 2 12s0-3.3.4-4.8a2.5 2.5 0 0 1 1.8-1.8C5.7 5 12 5 12 5s6.3 0 7.8.4a2.5 2.5 0 0 1 1.8 1.8zM10 9v6l5.2-3z"/>'],
  threads: ['Threads', '<path d="M12.2 21c-5 0-8.2-3.1-8.2-9s3.2-9 8.2-9c3.9 0 6.6 1.9 7.6 5.4l-2 .6c-.8-2.6-2.7-4-5.6-4-3.8 0-6 2.5-6 7s2.2 7 6 7c2.8 0 4.7-1.3 4.7-3.4 0-1.1-.5-1.9-1.4-2.4-.3 2.6-1.8 4-4.2 4-2.1 0-3.6-1.2-3.6-3 0-2 1.7-3.2 4.4-3.2.6 0 1.1 0 1.6.1-.2-1.2-1-1.8-2.3-1.8-1 0-1.8.3-2.3 1l-1.6-1.1c.8-1.1 2.2-1.8 3.9-1.8 2.6 0 4.2 1.5 4.4 4.1 1.9.8 3 2.3 3 4.3 0 3.4-2.9 5.3-6.7 5.3zm-.3-8.3c-1.5 0-2.4.5-2.4 1.3 0 .7.7 1.1 1.6 1.1 1.3 0 2.1-.8 2.3-2.3a8 8 0 0 0-1.5-.1z"/>'],
  linkedin: ['לינקדאין', '<path d="M4.98 3.5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM3 9h4v12H3zm7 0h3.8v1.7c.5-1 1.9-2 3.9-2 4.1 0 4.3 2.7 4.3 6.1V21h-4v-5.5c0-1.3 0-3-1.9-3s-2.1 1.4-2.1 2.9V21h-4z"/>'],
  website: ['אתר אישי', '<path fill-rule="evenodd" d="M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20zm-2.4 11H4.1a8 8 0 0 0 5.2 6.5 15 15 0 0 1-1.7-6.5zm8.3 0h-3.5a15 15 0 0 1-1.7 6.5 8 8 0 0 0 5.2-6.5zM12 13h-2.4c.1 2.4.8 4.6 2.4 6.4 1.6-1.8 2.3-4 2.4-6.4zM9.3 4.5A8 8 0 0 0 4.1 11h3.5c.1-2.4.7-4.6 1.7-6.5zM12 4.6c-1.6 1.8-2.3 4-2.4 6.4h4.8c-.1-2.4-.8-4.6-2.4-6.4zm2.7-.1c1 1.9 1.6 4.1 1.7 6.5h3.5a8 8 0 0 0-5.2-6.5z"/>'],
};
const socIcon = k => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">${SOC[k][1]}</svg>`;
const socList = p => Object.entries(p.social || {}).filter(([k, u]) => SOC[k] && safeUrl(u));
// the row of networks under the name, at the top of the profile
const socRow = p => { const L = socList(p); return L.length ? `<div class="soc"><span>${gx(p, 'עקבו אחריו', 'עקבו אחריה')}</span>${L.map(([k, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener" title="${esc(SOC[k][0])}" aria-label="${esc(`${SOC[k][0]} של ${p.name}`)}" data-soc="${k}">${socIcon(k)}</a>`).join('')}</div>` : '' };
const contactBox = p => {
  const c = p.contact || {}; const items = []; const g = (D.government || []).find(x => x.pid === p.id);
  if (c.email) items.push(`<a href="mailto:${esc(c.email)}">${IC.email}<span>${esc(c.email)}</span></a>`);
  if (c.phone) items.push(`<div>${IC.phone}<span>טלפון בכנסת: <span dir="ltr">${esc(c.phone)}</span></span></div>`);
  if (g?.phone && g.phone !== c.phone) items.push(`<div>${IC.phone}<span>לשכת ${gx(p, 'השר', 'השרה')}: <span dir="ltr">${esc(g.phone)}</span></span></div>`);
  for (const [k, u] of socList(p)) items.push(`<a href="${esc(u)}" rel="noopener" target="_blank" class="sc-${k}">${socIcon(k)}<span>${esc(SOC[k][0])}</span></a>`);
  return items.length ? `<div class="box"><h3>${gx(p, 'כתבו לו', 'כתבו לה')}</h3><div class="contact">${items.join('')}</div><p style="font-size:13px;color:var(--mute);margin:10px 0 0">פרטי הקשר הרשמיים, כפי שהם מתפרסמים באתר הכנסת.</p></div>` : '';
};

const bar = (v, col, med) => `<div class="pbarx"><i data-w="${clamp(v || 0, 1.5, 100)}" style="width:0;background:${col || 'var(--n6)'}"></i>${med ? '<span class="md" title="חציון"></span>' : ''}</div>`;
function summary(p, k) { const h = summary0(p, k), a = altNote(p, p.k[k]); return a ? h.replace(/<\/p>$/, ' ' + a + '</p>') : h }
function summary0(p, k) {
  const x = p.k[k]; if (!x) return ''; const mo = Math.max(1, Math.round(x.mkDays / 30.44)); const n = esc(p.name.split(' ')[0]);
  if (x.track === 'minister' && x.minister) { const r = x.minister.q ? Math.round(x.minister.ans / x.minister.q * 100) : null; const ms = (x.roles || []).filter(r => [39, 57, 45].includes(r.pos)).map(r => r.s).sort()[0]; return `<p class="summary">בכנסת ה-${k}, ${esc(p.name)} ${x.minDays < 60 && k === NOW.knesset ? `${gx(p, 'מכהן', 'מכהנת')} ${gx(p, 'כשר', 'כשרה')} מאז ${dt(ms || x.mkFrom)}` : `${gx(p, 'כיהן', 'כיהנה')} ${Math.round(x.minDays / 30.44)} חודשים ${gx(p, 'כשר', 'כשרה')}`}. ${x.minister.q ? `למשרד שלו הופנו <b>${fmt(x.minister.q, 0)}</b> שאילתות של חברי כנסת, ונענו <b>${r}%</b> מהן${x.minister.medDays != null ? `, בחציון של <b>${fmt(x.minister.medDays, 0)}</b> ימים` : ''}. `.replace('שלו', gx(p, 'שלו', 'שלה')) : ''}${x.voteRate != null ? `${gx(p, 'הוא השתתף', 'היא השתתפה')} ב-<b>${fmt(x.voteRate, 0)}%</b> מההצבעות במליאה. ` : ''}${x.score != null ? `ציון: <b>${Math.round(x.score)}</b>, מקום ${x.rank} מתוך ${x.of} שרים.` : ''}</p>` }
  if (x.score != null) return `<p class="summary">${esc(p.name)} ${x.interim ? `${gx(p, 'מכהן', 'מכהנת')} בכנסת ה-${k} מאז ${dt(x.mkFrom)}` : `${gx(p, 'כיהן', 'כיהנה')} בכנסת ה-${k} ${mo} חודשים`}. ${gx(p, 'הוא השתתף', 'היא השתתפה')} ב-<b>${fmt(x.voteRate, 0)}%</b> מההצבעות במליאה${x.parts?.vote != null ? ` (יותר מ-${Math.round(x.parts.vote)}% מחברי ${blocName(mkb(x))})` : ''}, ${gx(p, 'הגיש', 'הגישה')} <b>${fmt(x.bills.lead, 0)}</b> הצעות חוק ${gx(p, 'כיוזם ראשון', 'כיוזמת ראשונה')}${x.bills.init > x.bills.lead ? ` (ועוד ${fmt(x.bills.init - x.bills.lead, 0)} ${gx(p, 'כיוזם שותף', 'כיוזמת שותפה')})` : ''}, ו-<b>${fmt(x.bills.law, 0)}</b> מההצעות ${gx(p, 'שלו', 'שלה')} הפכו לחוק. ${x.queries.n ? `${gx(p, 'הוא הגיש', 'היא הגישה')} <b>${fmt(x.queries.n, 0)}</b> שאילתות לשרים. ` : ''}ציון ${x.interim ? 'הביניים' : 'הפעילות'} של ${n}: <b>${Math.round(x.score)}</b>, מקום <b>${x.rank}</b> מתוך ${x.of}${x.blocRank ? `, ומקום ${x.blocRank} מתוך ${x.blocOf} בחברי ${blocName(mkb(x))}` : ''}.${x.interim ? ` הכנסת ה-${k} רק התחילה, ולכן זה ציון ביניים שעוד ישתנה.` : ''}</p>`;
  return `<p class="summary">${esc(p.name)} ${k === NOW.knesset ? `${gx(p, 'מכהן', 'מכהנת')} בכנסת ה-${k} מאז ${dt(x.mkFrom)}. עד היום ${gx(p, 'השתתף', 'השתתפה')}` : `${gx(p, 'כיהן', 'כיהנה')} בכנסת ה-${k} בין ${dt(x.mkFrom)} ל-${dt(x.mkTo)}, ${gx(p, 'השתתף', 'השתתפה')}`} ב-<b>${fmt(x.votesIn, 0)}</b> מתוך ${fmt(x.votesHeld, 0)} הצבעות במליאה${x.voteRate != null ? ` (<b>${fmt(x.voteRate, 0)}%</b>)` : ''}${x.bills.lead ? ` ו${gx(p, 'הגיש', 'הגישה')} <b>${fmt(x.bills.lead, 0)}</b> הצעות חוק` : ''}. ${esc(whyNo(p, x, k))}</p>`;
}
const fold = (title, lead, body, attrs = '') => `<details class="box fold" ${attrs}><summary><h3>${title}</h3><span class="lead">${lead}</span><span class="chev" aria-hidden="true"></span></summary><div class="fb">${body}</div></details>`;
// a section: the figures always show; long lists (bills, roles, purchases) open on demand
const sec = (title, lead, body, cls = '') => `<section class="box sec ${cls}"><h3>${title}${lead ? ` <small>${lead}</small>` : ''}</h3>${body}</section>`;
const inFold = (label, body, attrs = '') => `<details class="fold in" ${attrs}><summary><span>${label}</span><span class="chev" aria-hidden="true"></span></summary>${body}</details>`;
// what each component counts, in plain words
const DESC = { vote: 'מכל ההצבעות במליאה בזמן הכהונה – בכמה השתתף', cmtRate: 'מכל הישיבות של הוועדות שהוא חבר בהן – בכמה נכח, לפי רשימת הנוכחים בפרוטוקול', presence: 'שעות במשכן הכנסת בשבוע, בממוצע, לפי לוח הנוכחות של הכנסת (מעקב: זמן כנסת)', cmtCount: 'בכמה ישיבות ועדה השתתף בממוצע בחודש, בכל הוועדות', bills: 'הצעות חוק שהגיש כיוזם ראשון, בממוצע לחודש כהונה', advanced: 'הצעות שלו (גם כיוזם שותף) שעברו קריאה טרומית או יותר, לחודש', queries: 'שאילתות לשרים, בממוצע לחודש כהונה', motions: 'הצעות לסדר היום, בממוצע לחודש כהונה', answer: 'מהשאילתות שהופנו למשרד – כמה נענו', speed: 'כמה ימים עברו עד התשובה (חציון) – פחות זה טוב' };
const verdict = v => v == null ? ['אין נתון', 'na'] : v >= 67 ? ['גבוה', 'hi'] : v > 33 ? ['בינוני', 'mid'] : ['נמוך', 'lo'];
const peersOf = x => x.track === 'minister' ? 'השרים' : 'חברי ' + blocName(mkb(x));
function howBox(p, k, x) {
  const Wt = WT(x), med = (D.medians[k] || {})[x.track] || {}, peers = peersOf(x);
  return `<p class="howi">כל רכיב מושווה ל${peers} בכנסת ה-${k}: <b>ציון 70 ברכיב = ${gx(p, 'עקף', 'עקפה')} 70% מהם</b>, 50 = בדיוק באמצע. ציון התחום הוא ממוצע משוקלל של הרכיבים שלו, והציון הסופי הוא ממוצע משוקלל של התחומים.${x.track === 'mk' ? ' עצם ניהול ועדה אינו חלק מהציון, כי זה מינוי בהסכמים קואליציוניים. רק יו"ר שמרחיק משתתפים הרבה יותר משאר יושבי הראש מאבד נקודות.' : ''}</p>
  <div class="how">${Object.entries(Wt).filter(([pn]) => x.pillars?.[pn] != null).map(([pn, pl]) => `<div class="howp"><div class="howh"><b>${PILL[pn][0]}</b><span>${pl.w}% מהציון</span>${ring(x.pillars[pn])}</div>${Object.entries(pl.parts).filter(([m]) => x.parts && m in x.parts).map(([m, w]) => { const v = x.parts[m], [vt, vc] = verdict(v); return `<div class="howr"><div class="howd"><b>${esc(ML[m])}${Object.keys(pl.parts).length > 1 ? ` <small>· ${w}% מהתחום</small>` : ''}</b><small>${esc(DESC[m] || '')}</small></div><div class="howv"><span class="vd ${vc}">${vt}${v != null ? ` · ${Math.round(v)}` : ''}</span><small>${x.raw?.[m] != null ? `${gx(p, 'שלו', 'שלה')}: <b>${esc(U[m](x.raw[m]))}</b>` : 'אין נתון'}${med[m] != null ? ` · החציון: ${esc(U[m](med[m]))}` : ''}</small></div></div>` }).join('')}${pn === 'committee' ? handRow(p, x) : ''}</div>`).join('')}</div>`;
}
// a chair who sends people out: beside the other chairs, and the points it cost (build.py, heavy_hand)
const handRow = (p, x) => { const h = x.hand; if (!h) return ''; const ten = v => fmt(v * 10, 1);
  return `<div class="howr"><div class="howd"><b>הרחקות ${gx(p, 'כשניהל', 'כשניהלה')} ועדה</b><small>${h.off ? `חריגה של יותר מסטיית תקן אחת מהממוצע של יושבי הראש מורידה נקודות מהתחום` : 'בטווח הרגיל של יושבי הראש, ולכן לא משפיע על הציון'}</small></div><div class="howv"><span class="vd ${h.off ? 'lo' : 'na'}">${h.off ? `מינוס ${fmt(h.off, 1)}` : 'ללא שינוי'}</span><small>${gx(p, 'שלו', 'שלה')}: <b>${ten(h.r)} ל-10 ישיבות</b> · הממוצע: ${ten(h.m)}</small></div></div>` };
function scoreBox(p, k, x, two) {
  const head = two ? `הציון ${trkName(p, x.track)} <small>${trkDays(x, x.track)} חודשים · ביחס ל${peersOf(x)}</small>` : `הציון לפי תחומים <small>ביחס ל${peersOf(x)} בכנסת ה-${k}</small>`;
  const mm = x.track === 'minister' ? mmeter(x) : null;
  return `<div class="box scorebox" id="trk-${x.track}"><h3>${head}</h3>
    <div class="sbx">${ring(x.score, 'md')}<div class="pls">${pillRows(x, true)}</div></div>
    <p class="rk">${[x.track === 'minister' ? `מקום ${x.rank} מתוך ${x.of} שרים` : '', x.blocRank ? `מקום ${x.blocRank} מתוך ${x.blocOf} בחברי ${blocName(mkb(x))}` : '', x.facRank ? `מקום ${x.facRank} מתוך ${x.facOf} בסיעה` : '', x.partial ? 'נתונים חלקיים' : ''].filter(Boolean).join(' · ')}</p>
    ${x.track === 'minister' ? `<p class="mnote">הציון מודד <b>אחריותיות מול הכנסת</b>: מענה לשאילתות של חברי הכנסת והשתתפות בעבודת המליאה. הוא אינו מודד את תוצאות המדיניות של המשרד${mm ? `. את אלה בודק <a href="${esc(safeUrl(mm.url) || '#')}" rel="noopener" target="_blank">מדד "מיניסטר-מטר" של שקוף</a> (${esc(mm.org)}), לפי יעדים, הבטחות ונתונים רשמיים` : ''}.</p>` : ''}
    ${inFold('איך חושב הציון? כל רכיב, הערך ומול מי הוא מושווה', howBox(p, k, x))}</div>`;
}
// strengths in green, weak spots in red: the components where the member stands out from their peers
const PHR = {
  vote: (p, x) => [`השתתפות גבוהה בהצבעות (${fmt(x.voteRate, 0)}%)`, `השתתפות נמוכה בהצבעות (${fmt(x.voteRate, 0)}%)`],
  cmtRate: (p, x) => [`נוכחות גבוהה בוועדות ${gx(p, 'שלו', 'שלה')} (${fmt(x.cmt.rate, 0)}%)`, `נוכחות נמוכה בוועדות ${gx(p, 'שלו', 'שלה')} (${fmt(x.cmt.rate, 0)}%)`],
  presence: (p, x) => [`נוכחות רבה במשכן (${fmt(x.presence.week, 0)} שעות בשבוע)`, `נוכחות מעטה במשכן (${fmt(x.presence.week, 0)} שעות בשבוע)`],
  cmtCount: (p, x) => [`פעילות רבה בוועדות (${fmt(x.raw.cmtCount, 0)} ישיבות בחודש)`, x.raw.cmtCount < 1 ? 'כמעט לא משתתף בישיבות ועדה' : `מעט ישיבות ועדה (${fmt(x.raw.cmtCount, 1)} בחודש)`],
  bills: (p, x) => [`יזמות חקיקה רבה (${fmt(x.bills.lead, 0)} הצעות ${gx(p, 'כיוזם ראשון', 'כיוזמת ראשונה')})`, `מעט הצעות חוק (${fmt(x.bills.lead, 0)} ${gx(p, 'כיוזם ראשון', 'כיוזמת ראשונה')})`],
  advanced: (p, x) => [`קידום חקיקה: ${fmt(x.bills.prelim, 0)} הצעות עברו טרומית, ${fmt(x.bills.law, 0)} הפכו לחוק`, `מעט הצעות שהתקדמו (${fmt(x.bills.prelim, 0)} עברו טרומית)`],
  queries: (p, x) => [`פיקוח פעיל: ${fmt(x.queries.n, 0)} שאילתות לשרים`, `מעט שאילתות לשרים (${fmt(x.queries.n, 0)})`],
  motions: (p, x) => [`${fmt(x.motions.n, 0)} הצעות לסדר היום`, `מעט הצעות לסדר היום (${fmt(x.motions.n, 0)})`],
  answer: (p, x) => [`המשרד עונה לשאילתות (${fmt(x.minister.ans / x.minister.q * 100, 0)}% נענו)`, `המשרד עונה למעט שאילתות (${fmt(x.minister.ans / x.minister.q * 100, 0)}% נענו)`],
  speed: (p, x) => [`תשובות מהירות (${fmt(x.minister.medDays, 0)} ימים בחציון)`, `תשובות איטיות (${fmt(x.minister.medDays, 0)} ימים בחציון)`],
};
function traits(p, k, t) {
  const x = t ? asT(p.k[k], t) : p.k[k], good = [], bad = [];
  if (x?.score != null && x.parts) {
    for (const [m, v] of Object.entries(x.parts)) {
      if (v == null || !PHR[m] || (x.track === 'minister' && m === 'vote')) continue;
      try { const [g, b] = PHR[m](p, x); if (v >= 75) good.push([v, g]); else if (v <= 25) bad.push([100 - v, b]) } catch (e) { }
    }
  }
  const e = (p.expenses || [])[0];
  if (e?.rank && e.of >= 20 && Object.keys(p.k).includes(k) && (k === NOW.knesset || e.period.slice(0, 4) <= (x.mkTo || '').slice(0, 4))) {
    if (e.rank <= e.of * .2) bad.push([90, `הוצאות לשכה גבוהות: ${nis(e.total)} ב-${e.period} (יותר מ-${Math.round((e.of - e.rank) / Math.max(1, e.of - 1) * 100)}% מחברי הכנסת)`]);
    else if (e.rank >= e.of * .8) good.push([60, `חיסכון בהוצאות הלשכה: ${nis(e.total)} ב-${e.period}`]);
  }
  const top = a => a.sort((q, r) => r[0] - q[0]).slice(0, 3).map(z => z[1]);
  return { good: top(good), bad: top(bad) };
}
function summaryBox(p, k) {
  const x = p.k[k]; if (!x) return '';
  const { good, bad } = traits(p, k);
  const T = x.topics?.i || {}, L = D.topics?.labels || {};
  const pushes = Object.entries(T).filter(([t, n]) => t !== 'other' && n >= 2).sort((a, b) => b[1] - a[1]).slice(0, 3);
  const head = x.score != null ? `<b>ציון ${x.interim ? 'ביניים ' : ''}${Math.round(x.score)}</b> · מקום ${x.rank} מתוך ${x.of}${x.track === 'minister' ? ' שרים' : ''}${x.blocRank ? ` · מקום ${x.blocRank} מתוך ${x.blocOf} בחברי ${blocName(mkb(x))}` : ''}` : esc(whyNo(p, x, k, true));
  const months = Math.max(1, Math.round(x.mkDays / 30.44));
  return `<div class="sumbox"><p class="sumh">${x.interim || k === NOW.knesset ? `${gx(p, 'מכהן', 'מכהנת')} מאז ${dt(x.mkFrom)}` : `${months} חודשים בכנסת ה-${k}`} · ${head}</p>
    ${good.length || bad.length ? `<div class="traits">${good.map(t => `<span class="tg good">${esc(t)}</span>`).join('')}${bad.map(t => `<span class="tg bad">${esc(t)}</span>`).join('')}</div>` : x.score != null ? `<p class="sumn">אין תחום שבו ${gx(p, 'הוא בולט', 'היא בולטת')} במיוחד לטובה או לרעה: ${gx(p, 'קרוב', 'קרובה')} לאמצע בכל הרכיבים.</p>` : ''}
    ${pushes.length ? `<p class="sumt"><span class="suml">${gx(p, 'מקדם בעיקר חקיקה בנושאי', 'מקדמת בעיקר חקיקה בנושאי')}</span> ${pushes.map(([t, n]) => `<a class="sumst" href="${mkHref(p, 'bills', t)}"><b>${esc(L[t] || t)}</b> <small>(${n} הצעות)</small></a>`).join(' · ')}</p>` : ''}
    ${(() => { const C = clearStances(x).slice(0, 4); return C.length ? `<p class="sumt"><span class="suml">${gx(p, 'איך הצביע', 'איך הצביעה')} בסוגיות המרכזיות:</span> ${C.map(([, q, L]) => `<a class="sumst" href="${mkHref(p, 'votes', q.id)}">${esc(q.l)}: <b>${esc(L.side)}</b></a>`).join(' · ')}</p>` : '' })()}
    ${altNote(p, x) ? `<p class="sumt">${altNote(p, x)}</p>` : ''}</div>`;
}
// A person's page has parts, one on the screen at a time, each with an address of its own (#mk-<id>-<part>-<topic>).
// kBlock makes them all: { '': score, bills, votes, work, order, more }; a part with nothing in it is left out
const MKT = [['', 'סקירה'], ['bills', 'חקיקה ופיקוח'], ['votes', 'הצבעות'], ['work', 'ועדות ונוכחות'], ['order', 'סדר בדיונים'], ['more', 'תפקידים והוצאות']];
const mkHref = (p, tab, item) => `${ARCH() ? `#k${KN()}/` : '#'}mk-${p.id}${tab ? '-' + tab : ''}${item ? '-' + encodeURIComponent(item) : ''}`;
// the protocols were read for the sitting Knesset and the one before it
const hasOrder = k => +k >= +NOW.knesset - 1;
function kBlock(p, k) {
  const x = p.k[k], X = { bills: '', votes: '', work: '', order: '', more: '' }; let h = '';
  if (x.interim && x.score != null) h += `<p class="note"><b>ציון ביניים.</b> הכנסת ה-${k} התחילה ב-${dt(P.map(q => q.k[k]?.mkFrom).filter(Boolean).sort()[0])}, והציון מבוסס על השבועות הראשונים בלבד. הוא מחושב בדיוק כמו הציון המלא ועוד ישתנה; הציון המלא יתפרסם ב${scoreDate(k)}.</p>`;
  const two = x.alt?.score != null;
  if (x.score != null) h += scoreBox(p, k, x, two) + (two ? scoreBox(p, k, asT(x, x.alt.track), true) : '');
  else h += `<div class="box scorebox none"><div class="sbx">${ring(null, 'md')}<p>${esc(whyNo(p, x, k))}${k === NOW.knesset ? ' בינתיים, כל הפעילות עד היום:' : ''}</p></div></div>`;
  const g = (b, s, v) => `<div class="gauge"><b class="num">${esc(b)}</b><span>${esc(s)}</span>${v != null ? bar(v, heat(v)) : ''}</div>`;
  // a few sessions are too few for the score, not for showing the share itself
  const cr = x.cmt.rate ?? (x.cmt.expected ? x.cmt.attendedMember / x.cmt.expected * 100 : null);
  X.work += sec('נוכחות', `הכנסת ה-${k}`, `<div class="gauges g2">${g(x.voteRate != null ? fmt(x.voteRate) + '%' : '—', `השתתפות בהצבעות במליאה (${fmt(x.votesIn, 0)} מתוך ${fmt(x.votesHeld, 0)})`, x.voteRate)}${D.attendance.sessions ? g(cr != null ? fmt(cr) + '%' : '—', cr != null ? `נוכחות בישיבות של הוועדות ${gx(p, 'שהוא חבר', 'שהיא חברה')} בהן (${fmt(x.cmt.attendedMember, 0)} מתוך ${fmt(x.cmt.expected, 0)})${x.cmt.rate == null ? '. עוד מעט ישיבות, ולכן לא נספר בציון' : ''}` : `נוכחות בוועדות: עוד לא התפרסמו ישיבות של ועדות ${gx(p, 'שהוא חבר', 'שהיא חברה')} בהן`, cr) + g(fmt(x.cmt.attended, 0), 'ישיבות ועדה בסך הכול, בכל הוועדות') : ''}${x.rec?.of ? g(fmt(x.rec.days, 0), `ימי נוכחות מתועדת: ${gx(p, 'הצביע', 'הצביעה')} במליאה או ${gx(p, 'נרשם', 'נרשמה')} בפרוטוקול של ועדה. ${gx(p, 'הגיע', 'הגיעה')} ל-${fmt(x.rec.vd, 0)} מתוך ${fmt(x.rec.of, 0)} ימי הצבעות`, x.rec.vd / x.rec.of * 100) : ''}${x.presence ? (x.presence.of >= 5 ? g(fmt(x.presence.week, 0), `שעות במשכן בשבוע, בממוצע (${fmt(x.presence.hours, 0)} שעות ב-${x.presence.days} ימי נוכחות, עד ${dt(D.presence.to)})`) : g('—', 'שעות במשכן: עדיין נאספים נתונים')) : ''}</div>${x.presence ? `<p class="src">שעות במשכן: לפי לוח הנוכחות של הכנסת, שהאתר דוגם כל רבע שעה בימי עבודה${D.presence.oldTo ? `. הנתונים עד ${dt(D.presence.oldTo)}: מעקב של <a href="https://zmanknesset.co.il" target="_blank" rel="noopener">זמן כנסת</a>` : ''}.</p>` : ''}`);
  if (x.minister && x.minDays > 0) X.work += sec(gx(p, 'כשר', 'כשרה'), `${fmt(x.minDays / 30.44, 0)} חודשים`, `<div class="gauges g2">${g(fmt(x.minister.q, 0), 'שאילתות הופנו למשרד בזמן הכהונה')}${g(x.minister.q ? fmt(x.minister.ans / x.minister.q * 100) + '%' : '—', 'מהן נענו', x.minister.q ? x.minister.ans / x.minister.q * 100 : null)}${g(x.minister.medDays != null ? fmt(x.minister.medDays, 0) : '—', 'חציון ימים עד תשובה')}</div>`);
  const onlyMin = x.track === 'minister' && !x.alt && x.regDays < 90;
  const watch = !onlyMin || x.queries.n || x.motions.n ? sec('פיקוח על הממשלה', `הכנסת ה-${k}`, `<div class="gauges g2">${g(fmt(x.queries.n, 0), `שאילתות לשרים (${fmt(x.queries.answered, 0)} נענו)`)}${g(fmt(x.motions.n, 0), 'הצעות לסדר היום')}</div>`) : '';
  const b = x.bills, mx = Math.max(1, b.init);
  if (!onlyMin || b.init || b.joined) X.bills += sec('חקיקה', `הכנסת ה-${k}`, `<div class="funnel">${[[gx(p, 'הצעות חוק שיזם (ראשון או שותף)', 'הצעות חוק שיזמה (ראשונה או שותפה)'), b.init], ['עברו קריאה טרומית', b.prelim], ['עברו קריאה ראשונה', b.first], ['הפכו לחוק', b.law]].map(([l, v]) => `<div class="fr"><span>${l}</span><div class="t"><i data-w="${v / mx * 100}" style="width:0"></i></div><b class="num">${fmt(v, 0)}</b></div>`).join('')}</div>
  <div class="bsplit"><div><b class="num">${fmt(b.lead, 0)}</b><span>${gx(p, 'כיוזם ראשון', 'כיוזמת ראשונה')}</span><em>נספר בציון</em></div><div><b class="num">${fmt(b.init - b.lead, 0)}</b><span>${gx(p, 'כיוזם שותף', 'כיוזמת שותפה')}</span><em>נספר רק אם ההצעה התקדמה</em></div><div><b class="num">${fmt(b.joined, 0)}</b><span>${gx(p, 'הצטרף', 'הצטרפה')} אחרי ההגשה</span><em>לא נספר</em></div></div>${pushBox(p, x, k)}`) + (p.billsFile && b.init + b.joined ? sec(gx(p, 'הצעות החוק שלו', 'הצעות החוק שלה'), `${fmt(b.init + b.joined, 0)} הצעות`, '<div id="billsBox"><p class="sub" style="margin:0">טוען…</p></div>', 'billsec') : '');
  X.bills += watch;
  const ins = p.ins?.[k] ? '<div id="pins"></div>' : '';
  X.votes = ins + topicBox(p, x, k);
  const ro = x.roles.filter(r => POS[r.pos]).sort((a, z) => minorCmt.test(a.org || '') - minorCmt.test(z.org || ''));
  X.work += cmtTable(p, x, k);
  if (hasOrder(k)) X.order = '<div id="mkOrd"><p class="sub">טוען…</p></div>';
  X.more += sec('תפקידים וסיעות', `${x.factions.map(f => esc(f.name)).join(' ← ')}`, `${ro.length ? `<div class="rolechips">${[...new Set(ro.map(r => r.pos === 41 ? chairOf(r.org) : `${POS[r.pos]}${r.org && ![122, 123, 70, 71].includes(r.pos) ? ' – ' + r.org : ''}`))].slice(0, 3).map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}${!ro.length ? `<p class="sub" style="margin:0;font-size:15px">${gx(p, 'לא מילא', 'לא מילאה')} תפקיד מיוחד בכנסת ה-${k}.</p>` : ''}
  ${inFold('הרשימה המלאה, עם תאריכים', `<ul class="tl"><li><span>חבר/ת כנסת</span><small>${dt(x.mkFrom)} – ${dt(x.mkTo)}</small></li>${x.factions.map(f => `<li><span>סיעה: ${esc(f.name)}</span><small>${dt(f.s)} – ${dt(f.e)}</small></li>`).join('')}${ro.map(r => `<li><span>${esc(POS[r.pos])}${r.org && ![122, 123, 70, 71].includes(r.pos) ? ' – ' + esc(r.org) : ''}</span><small>${dt(r.s)} – ${dt(r.e)}</small></li>`).join('')}</ul>`)}`) + expBox(p);
  X[''] = h + gates2(p, x, k, X);
  return X;
}
// the other parts in one line each, on the first one
function gates2(p, x, k, X) {
  const b = x.bills, ord = p.ord?.[k], ag = p.ins?.[k], cm = (x.cmtList || []).filter(c => c.held), held = cm.reduce((a, c) => a + c.held, 0), att = cm.reduce((a, c) => a + c.att, 0);
  const n = (v, one, some) => v === 1 ? one : `${fmt(v, 0)} ${some}`, hand = x.hand || x.alt?.hand;
  const G = [
    ['bills', b.init ? n(b.init, 'הצעת חוק אחת', 'הצעות חוק') : n(x.queries.n, 'שאילתה אחת', 'שאילתות'), b.init ? (b.law ? `${n(b.law, 'אחת הפכה', 'הפכו')} לחוק · ${n(x.queries.n, 'שאילתה אחת', 'שאילתות')} לשרים` : `${n(x.queries.n, 'שאילתה אחת', 'שאילתות')} לשרים`) : 'לשרים'],
    ['votes', x.voteRate != null ? `${fmt(x.voteRate, 0)}% מההצבעות` : 'ההצבעות', ag?.n ? (ag.ag ? `${n(ag.ag, 'פעם אחת', 'פעמים')} נגד רוב הסיעה` : 'אף פעם לא נגד רוב הסיעה') : 'איך הצביע/ה בסוגיות המרכזיות'.replace('הצביע/ה', gx(p, 'הצביע', 'הצביעה'))],
    ['work', held ? `${Math.round(att / held * 100)}% נוכחות` : n(x.cmt.attended, 'ישיבת ועדה אחת', 'ישיבות ועדה'), held ? `בוועדות ${gx(p, 'שלו', 'שלה')} · ${n(x.cmt.attended, 'ישיבה אחת', 'ישיבות')} בסך הכול` : 'נוכחות, ועדות ותפקידים בהן'],
    ['order', ord?.[0] ? n(ord[0], 'הרחקה אחת', 'הרחקות') : gx(p, 'לא הורחק', 'לא הורחקה'), [ord?.[1] ? n(ord[1], 'קריאה אחת לסדר', 'קריאות לסדר') : 'בלי קריאות לסדר', hand?.off ? `${gx(p, 'מרחיק', 'מרחיקה')} הרבה ${gx(p, 'כשהוא מנהל', 'כשהיא מנהלת')}` : ''].filter(Boolean).join(' · ')],
  ].filter(([t]) => X[t]);
  return `<nav class="mkgates" aria-label="חלקי הדף">${G.map(([t, big, s]) => `<a class="box" href="${mkHref(p, t)}"><small>${MKT.find(z => z[0] === t)[1]}</small><b>${esc(big)}</b><span>${esc(s)}</span><i aria-hidden="true">←</i></a>`).join('')}</nav>`;
}
const ymd = d => d ? `${d.slice(5, 7)}.${d.slice(0, 4)}` : '';
// the committees: one row each, with the chair marked and the attendance in that committee
const minorCmt = /משותפת|המשנה|משנה ל|המיוחדת|מיוחדת/;
function cmtTable(p, x, k) {
  const L = (x.cmtList || []).filter(c => c.held || c.chair || (c.to && c.from && c.to > c.from)); if (!L.length) return '';
  const pre = k === NOW.knesset ? '#' : `#k${k}/`;
  const row = c => { const r = c.held ? c.att / c.held * 100 : null; return `<a class="ctr" href="${pre}committee-${c.id}"><span class="cn"><b>${esc(c.name.replace(/^ה?ו?ועדת? ?/, m => m))}</b><small>${c.chair ? `<em class="chairb">${gx(p, 'יו"ר', 'יו"ר')}</em> ` : ''}${ymd(c.from)} – ${c.to >= D.generated ? 'היום' : ymd(c.to)}</small></span><span class="ca">${c.held ? `${fmt(c.att, 0)} מתוך ${fmt(c.held, 0)} ישיבות` : 'אין נתוני נוכחות'}</span><span class="cb">${r != null ? `<i style="width:${f2(clamp(r, 2, 100))}%;background:${heat(r)}"></i>` : ''}</span><b class="cr num" style="color:${r != null ? heat(r) : 'var(--mute)'}">${r != null ? Math.round(r) + '%' : '—'}</b></a>` };
  // the standing committees first; joint, sub- and special committees (a few meetings each) are folded
  const minor = c => L.length > 6 && (minorCmt.test(c.name) || !c.chair && c.held < 30);
  const some = L.filter(c => !minor(c)), main = some.length ? some : L.slice(0, 4), rest = L.filter(c => !main.includes(c));
  const rows = main.map(row).join('') + (rest.length ? inFold(`ועדות משנה, משותפות ומיוחדות (${rest.length})`, `<div class="ctable sm">${rest.map(row).join('')}</div>`) : '');
  const tot = L.reduce((a, c) => a + c.held, 0), att = L.reduce((a, c) => a + c.att, 0);
  return sec('ועדות', `${L.length} ועדות${tot ? ` · ${Math.round(att / tot * 100)}% נוכחות בסך הכול` : ''}`, `<div class="ctable">${rows}</div><p class="sub" style="font-size:13px;margin:10px 0 0">נוכחות = בכמה מישיבות הוועדה, בזמן ש${gx(p, 'היה חבר', 'הייתה חברה')} בה, ${gx(p, 'הוא מופיע', 'היא מופיעה')} ברשימת הנוכחים בפרוטוקול. לחיצה על ועדה – לדף שלה.</p>`);
}
// what they push and how they vote, by topic
// where a member stands on an issue, in words: consistent, mostly, mixed with a lean, or no lean
function leanOf(q, a, b) {
  const n = a + b, s = a / n, side = s >= .5 ? q.plus : q.minus, m = Math.max(s, 1 - s);
  return { s, side, m, clear: n >= 3 && m >= .8, txt: m >= .9 ? `בעקביות בכיוון <b>${esc(side)}</b>` : m >= .7 ? `ברוב המקרים בכיוון <b>${esc(side)}</b>` : m >= .55 ? `באופן מעורב, עם נטייה ל<b>${esc(side)}</b>` : 'באופן מעורב, בלי נטייה ברורה' };
}
// the issues a member voted on clearly, for the summaries
function clearStances(x) {
  return (D.topics?.issues || []).map(q => { const v = x?.topics?.is?.[q.id]; if (!v) return null; const L = leanOf(q, v[0], v[1]); return L.clear ? [v[0] + v[1], q, L] : null })
    .filter(Boolean).sort((a, b) => b[0] - a[0]);
}
// what a member pushes: their bills by topic (under legislation). On their own page a topic leads to its bills
function pushBox(p, x, k, party) {
  const T = x.topics; if (!T) return ''; const L = D.topics?.labels || {}, SL = D.topics?.subs || {};
  const ini = Object.entries(T.i || {}).filter(([t]) => t !== 'other').sort((a, b) => b[1] - a[1]);
  if (!ini.length) return '';
  const mx = Math.max(1, ...ini.map(e => e[1])), to = !party && p.billsFile;
  const rows = ini.slice(0, 7).map(([t, n]) => { const top = Object.entries(T.si || {}).filter(([z]) => SL[z]?.[0] === t).sort((a, b) => b[1] - a[1])[0];
    return `<${to ? `a href="${mkHref(p, 'bills', t)}"` : 'div'} class="tr"><span>${esc(L[t] || t)}${top && top[1] >= 2 ? `<small class="tsb">בעיקר ${esc(SL[top[0]][1])}</small>` : ''}</span><span class="t"><i style="width:${f2(n / mx * 100)}%"></i></span><b class="num">${n}</b></${to ? 'a' : 'div'}>` }).join('');
  return `<div class="pushbox"><h4 class="sh4">${party ? 'מה הסיעה מקדמת' : gx(p, 'מה הוא מקדם', 'מה היא מקדמת')}: הצעות החוק לפי נושא</h4><p class="tsub">${party ? 'הצעות חוק שחברי הסיעה יזמו (ראשון או שותף); הצעה של כמה חברים נספרת פעם אחת לכל אחד' : `הצעות חוק ש${gx(p, 'יזם', 'יזמה')} (ראשון או שותף), עם תת-הנושא העיקרי${to ? '. לחיצה על נושא מציגה את ההצעות עצמן' : ''}`}</p><div class="topics">${rows}</div></div>`;
}
// how a member votes on the core issues
function topicBox(p, x, k, party) {
  const T = x.topics; if (!T) return ''; const IS = D.topics?.issues || [];
  const st = IS.map(q => ({ q, v: T.is?.[q.id] })).filter(e => e.v && e.v[0] + e.v[1] >= 2).sort((a, b) => (b.v[0] + b.v[1]) - (a.v[0] + a.v[1]));
  if (!st.length) return '';
  const lists = !party && p?.votesFile;
  const issue = ({ q, v: [a, b, d] }) => { const n = a + b, Lq = leanOf(q, a, b);
    const who = party ? 'חברי הסיעה הצביעו' : gx(p, 'הצביע', 'הצביעה');
    return `<details class="iss" data-i="${esc(q.id)}"><summary><div class="ih"><b>${esc(q.l)}</b><small class="num">${n} הצבעות</small></div>
      <div class="scale" role="img" aria-label="${esc(`${q.l}: ${a} הצבעות בכיוון ${q.plus}, ${b} בכיוון ${q.minus}`)}"><span class="pole p">${esc(q.plus)}</span><span class="trk"><i style="inset-inline-start:${f2((1 - Lq.s) * 100)}%"></i></span><span class="pole m">${esc(q.minus)}</span></div>
      <p class="iw">${who} ${Lq.txt}${a && b ? ` <span class="num">(${a} מול ${b})</span>` : ''}${d ? ` · <span class="dis">${party ? `${d} הצבעות של חברים נגד רוב הסיעה` : `${d} ${d === 1 ? 'הצבעה' : 'הצבעות'} נגד עמדת הסיעה`}</span>` : ''}</p></summary>
      <div class="ibody"><p class="iq">${esc(q.about)}.</p>${lists ? `<div class="ibl" data-k="${esc(k)}" data-pid="${p.id}"><p class="tsub">טוען…</p></div>` : ''}</div></details>` };
  return sec(party ? 'דפוס ההצבעה של הסיעה' : 'דפוס ההצבעה', `הכנסת ה-${k}`, `<div class="topics2"><p class="tsub">${party ? 'כל ההצבעות של חברי הסיעה' : `איך ${gx(p, 'הצביע', 'הצביעה')}`} על הצעות שנוקטות צד בסוגיות המרכזיות.${lists ? ' פתחו סוגיה כדי לראות את ההצעות עצמן ומה כל אחת עושה.' : ''}</p><div class="issgrid">${st.slice(0, st.length > 7 ? 6 : 7).map(issue).join('')}</div>${st.length > 7 ? `<details class="smym"><summary>עוד ${st.length - 6} סוגיות</summary><div class="issgrid">${st.slice(6).map(issue).join('')}</div></details>` : ''}</div>
    <details class="smym"><summary>איך נקבע הכיוון, ואילו הצבעות לא כאן</summary><p class="sub" style="font-size:14px;margin:4px 0 0">רוב ההצבעות במליאה (התקציב, פיזור הכנסת, חוקי הבחירות ורוב הצעות הממשלה) מתחלקות לפי קואליציה ואופוזיציה ולא מלמדות על עמדה, ולכן הן לא כאן. כאן רק הצעות שנוקטות צד בסוגיה מהותית, וכיוון כל הצעה נקבע לפי מה שהיא עושה, לא לפי מי שהגיש אותה: ועדת חקירה ממלכתית וועדה שחבריה ממונים בהסכמה פוליטית הן שני כיוונים הפוכים. "נגד עמדת הסיעה": כשרוב הסיעה (פי שניים לפחות) הצביע הפוך.</p></details>`);
}
// the bills behind an issue: what each does, and how the member voted at each reading
const VJ = {};
const getJ = u => VJ[u] ||= fetch(u, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json() }).catch(e => { delete VJ[u]; throw e });
const STG = { prelim: 'טרומית', first: 'ראשונה', second: 'שנייה', third: 'שלישית' };
async function issueBills(d) {
  const box = d.querySelector('.ibl'); if (!box || box.dataset.done) return; box.dataset.done = 1;
  const k = box.dataset.k, pid = box.dataset.pid, id = d.dataset.i, q = (D.topics?.issues || []).find(z => z.id === id);
  try {
    const [K, M] = await Promise.all([getJ(`v/k${k}.json`), getJ(`v/${pid}.json`)]);
    const mine = M[k] || [[], [], []], dis = new Set(mine[2] || []), rows = {};
    [0, 1].forEach(side => mine[side].forEach(vid => { const v = K.v[vid]; const is = v && K.i?.[v[0]]; if (!is || is[0] !== id) return;
      (rows[v[0]] ||= { bid: v[0], name: K.b[v[0]]?.[0] || '', dir: is[1], note: is[2], v: [] }).v.push([v[1], v[2], side, dis.has(+vid)]) }));
    const list = Object.values(rows).map(r => (r.v.sort((a, b) => a[0].localeCompare(b[0])), r.last = r.v[r.v.length - 1][0], r)).sort((a, b) => b.last.localeCompare(a.last));
    const line = r => { const plus = vs => (vs === 0) === (r.dir > 0);
      return `<li><b class="inote">${esc(r.note)}</b><a href="https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawBill.aspx?t=lawsuggestionssearch&lawitemid=${encodeURIComponent(r.bid)}" target="_blank" rel="noopener">${esc(r.name)}</a>
        <span class="vch">${r.v.map(([dd, stg, sd, ag]) => `<span class="${sd ? 'a' : 'f'}" title="${esc(dt(dd))}">${STG[stg] || stg}: ${sd ? 'נגד' : 'בעד'}</span>${ag ? '<span class="ag">נגד הסיעה</span>' : ''}`).join('')}<span class="dir">כלומר בכיוון ${esc(plus(r.v[r.v.length - 1][2]) ? q.plus : q.minus)}</span></span></li>` };
    box.innerHTML = list.length ? paged(list.map(line), 8, 'ul', 'vbills') : '<p class="tsub">לא נמצאו ההצבעות.</p>';
  } catch (e) { delete box.dataset.done; box.innerHTML = '<p class="tsub">לא הצלחנו לטעון את ההצבעות.</p>' }
}
document.addEventListener('toggle', e => { const d = e.target; if (d.matches?.('details.iss') && d.open) issueBills(d) }, true);
// the median spend on one expense category in one period, among the members who reported that period
const CATMED = {};
const catMed = (period, name) => { const key = period + '|' + name; if (key in CATMED) return CATMED[key]; return CATMED[key] = D.expenseMedians?.[period]?.[name] || null };
const expBox = p => {
  const E = p.expenses || []; if (!E.length) return ''; const y = E[0];
  // every purchase comes with the person's own file, when this part of the page is opened (mkTab)
  if (!y.items) return '<div id="mkExp"></div>';
  const st = D.expenseStats[y.period]; const top = y.items.slice(0, 7), itMax = Math.max(1, ...top.map(i => i[1])); const yrs = [...E].reverse(); const mx = Math.max(...yrs.map(e => e.total), 1);
  return sec('הוצאות לשכה', esc(y.period), `<p style="margin:0 0 14px;color:var(--mute);font-size:15px">לכל חבר כנסת יש תקציב שנתי להוצאות לשכה וקשר עם הציבור: פרסום, סקרים, ייעוץ, כיבוד, ציוד ועוד. הנתונים מקובצי האקסל שהכנסת מפרסמת (גולמיים, לא מבוקרים).</p>
  ${(() => { const more = y.rank && y.of ? Math.round((y.of - y.rank) / Math.max(1, y.of - 1) * 100) : null; const c = more == null ? 'var(--mute)' : heat(100 - more); const ratio = st?.median ? y.total / st.median : null;
    return `<div class="expm"><div class="expv"><b class="num" style="color:${c}">${esc(nis(y.total))}</b><span>${more == null ? '' : more >= 50 ? `${gx(p, 'הוציא', 'הוציאה')} יותר מ-<b style="color:${c}">${more}%</b> מחברי הכנסת` : `${gx(p, 'הוציא', 'הוציאה')} פחות מ-<b style="color:${c}">${100 - more}%</b> מחברי הכנסת`}${ratio ? ` · ${ratio >= 1 ? `פי ${fmt(ratio, 1)} מהחציון` : `${Math.round(ratio * 100)}% מהחציון`} (${esc(nis(st.median))})` : ''}</span></div>
    ${more != null ? `<div class="expbar" role="img" aria-label="מקום ${y.rank} מתוך ${y.of}"><i style="inset-inline-start:${f2(clamp(more, 1, 99))}%"></i></div><div class="expl"><span>הכי מעט</span><span>החציון</span><span>הכי הרבה</span></div>` : ''}</div>` })()}
  ${inFold('על מה הלך הכסף, ספקים ורכישות', `<h4 class="sh4">על מה הלך הכסף (${esc(y.period)})</h4><p class="tsub">אדום = יותר מפי 1.5 מהחציון של חברי הכנסת בסעיף הזה, ירוק = פחות מחצי ממנו.</p><div class="funnel">${top.map(([n, v]) => { const md = catMed(y.period, n), r = md ? v / md : null; const col = r == null ? 'var(--n6)' : r > 1.5 ? '#d9573f' : r < .5 ? '#2fa877' : 'var(--n6)'; return `<div class="fr"><span>${esc(n)}${md ? `<small style="display:block;color:var(--mute);font-size:12px">החציון: ${esc(nis(md))}</small>` : ''}</span><div class="t"><i data-w="${Math.max(0, v) / itMax * 100}" style="width:0;background:${col}"></i></div><b>${esc(nis(v))}</b></div>` }).join('')}</div>
  ${(y.suppliers || []).length ? `<h4 class="sh4">הספקים העיקריים</h4><ul class="tl">${y.suppliers.slice(0, 5).map(([n, v]) => `<li><span>${esc(n)}</span><small>${esc(nis(v))}</small></li>`).join('')}</ul>` : ''}
  ${(y.largest || []).length ? `<h4 class="sh4">הרכישות הגדולות</h4><ul class="tl">${y.largest.map(([v, c, sp, d]) => `<li><span>${esc(c)} · ${esc(sp)}</span><small>${esc(dt(d))} · ${esc(nis(v))}</small></li>`).join('')}</ul>` : ''}
  ${yrs.length > 1 ? `<h4 class="sh4">לאורך השנים</h4><div class="funnel">${yrs.map(e => `<div class="fr"><span>${esc(e.period)}</span><div class="t"><i data-w="${e.total / mx * 100}" style="width:0;background:var(--gold)"></i></div><b>${esc(nis(e.total))}</b></div>`).join('')}</div>` : ''}`)}`);
};

// every Knesset the person served in, with that Knesset's score and rank (never mixed together)
const history = (p, k) => { const ks = Object.keys(p.k).sort().reverse(); if (!ks.some(z => p.k[z].score != null) && ks.length < 2) return '';
  return `<div class="box"><h3>לאורך השנים</h3><div class="hist">${ks.map(z => { const x = p.k[z]; const per = `${x.mkFrom.slice(0, 4)}–${z === NOW.knesset ? 'היום' : x.mkTo.slice(0, 4)}`;
    return `<button type="button" data-kk="${z}" class="${z === k ? 'on' : ''}">${ring(x.score)}<span><b>הכנסת ה-${z}</b><small>${esc(x.faction)} · ${per}</small><small>${x.score != null ? `${x.interim ? 'ביניים · ' : ''}מקום ${x.rank} מתוך ${x.of}${x.track === 'minister' ? ' שרים' : ''}${x.blocRank ? ` · ${x.blocRank} מתוך ${x.blocOf} ב${blocName(mkb(x))}` : ''}${x.alt?.score != null ? ` · ${trkName(p, x.alt.track)}: ${Math.round(x.alt.score)}` : ''}` : esc(whyNo(p, x, z, true))}</small></span></button>` }).join('')}</div></div>` };
// the bills of one person in one Knesset, from b/<id>.json (written by the pipeline, loaded on demand)
const STAGE = { 4: ['חוק', 'law'], 3: ['קריאה ראשונה', 'first'], 2: ['טרומית', 'prelim'], 1: ['הוגשה', 'filed'] };
const ROLE = { 1: ['יוזם ראשון', 'יוזמת ראשונה'], 2: ['יוזם שותף', 'יוזמת שותפה'], 3: ['הצטרף', 'הצטרפה'] };
let BF = { role: 0, adv: false, topic: '' };
const TOPN = () => innerWidth < 640 ? 3 : 5;
async function billsBox(p, k) {
  const box = $('#billsBox'); if (!box) return;
  try { BILLS[p.id] ||= await (await fetch(`b/${p.id}.json`, { cache: 'no-cache' })).json() } catch (e) { box.innerHTML = '<p class="sub" style="margin:0">לא הצלחנו לטעון את רשימת ההצעות.</p>'; return }
  if (!document.body.contains(box)) return;
  const all = BILLS[p.id][k] || []; if (!all.length) { box.innerHTML = `<p class="sub" style="margin:0">אין הצעות חוק פרטיות בכנסת ה-${k}.</p>`; return }
  const TL = D.topics?.labels || {};
  // the topics: the main ones as buttons, and the others in a list that opens over the page
  const topics = base => {
    const tc = {}; base.forEach(b => { if (b[8]) tc[b[8]] = (tc[b[8]] || 0) + 1 });
    const T = Object.keys(tc).filter(t => t !== 'other').sort((a, b) => tc[b] - tc[a] || (TL[a] || a).localeCompare(TL[b] || b, 'he')); if (T.length < 2 && !BF.topic) return '';
    const n = TOPN(), head = T.length <= n + 1 ? T : T.slice(0, n); if (BF.topic && !head.includes(BF.topic)) head.splice(Math.max(0, head.length - (head.length >= n)), head.length >= n ? 1 : 0, BF.topic);
    const left = T.filter(t => !head.includes(t));
    const chip = (t, l) => `<button type="button" data-bt="${esc(t)}" aria-pressed="${BF.topic === t}">${esc(l)}${t ? ` <small>${tc[t] || 0}</small>` : ''}</button>`;
    return `<div class="btopics" role="group" aria-label="סינון לפי נושא">${chip('', 'כל הנושאים')}${head.map(t => chip(t, TL[t] || t)).join('')}${left.length ? `<button type="button" class="btmore" data-bo aria-expanded="false" aria-controls="btMenu">${left.length === 1 ? 'עוד נושא אחד' : `עוד ${left.length} נושאים`}</button><div class="btmenu" id="btMenu" role="group" aria-label="עוד נושאים" hidden>${left.map(t => `<button type="button" data-bt="${esc(t)}"><span>${esc(TL[t] || t)}</span><b class="num">${tc[t]}</b></button>`).join('')}</div>` : ''}</div>`;
  };
  const draw = focus => {
    const cnt = r => all.filter(b => b[2] === r).length, base = all.filter(b => (!BF.role || b[2] === BF.role) && (!BF.adv || b[3] >= 2)), L = base.filter(b => !BF.topic || b[8] === BF.topic), late = BF.role ? 0 : L.filter(b => b[2] === 3).length;
    box.innerHTML = `<div class="bfilt"><div class="seg sm">${[[0, 'הכול', all.length], [1, gx(p, 'יוזם ראשון', 'יוזמת ראשונה'), cnt(1)], [2, gx(p, 'יוזם שותף', 'יוזמת שותפה'), cnt(2)], [3, gx(p, 'הצטרף', 'הצטרפה'), cnt(3)]].filter(([r, , n]) => !r || n).map(([r, l, n]) => `<button type="button" data-br="${r}" aria-pressed="${BF.role === r}">${l} <small>${n}</small></button>`).join('')}</div><label class="tgl"><input type="checkbox" id="bAdv" ${BF.adv ? 'checked' : ''}> רק הצעות שהתקדמו</label></div>
    ${topics(base)}
    <p class="bres" role="status">${L.length === 1 ? 'הצעה אחת' : `${fmt(L.length, 0)} הצעות`}${BF.topic ? ` בנושא <b>${esc(TL[BF.topic] || BF.topic)}</b>` : ''}${late && BF.topic ? ` · ל-${fmt(late, 0)} מהן ${gx(p, 'הצטרף', 'הצטרפה')} אחרי ההגשה` : ''}</p>
    <ul class="blist"></ul>
    <details class="smym"><summary>מה נספר בציון</summary><p class="sub" style="font-size:14px;margin:4px 0 0">הצעות ש${gx(p, 'הגיש כיוזם ראשון', 'הגישה כיוזמת ראשונה')} (לחודש כהונה), וכל הצעה שעברה קריאה טרומית או הפכה לחוק, גם ${gx(p, 'כשותף', 'כשותפה')} ליוזמה. הצטרפות להצעה אחרי שהוגשה לא נספרת: זו חתימה, לא עבודת חקיקה. הנתונים: מאגר הכנסת.</p></details>`;
    pager($('.blist', box), L.length ? L.map(([id, name, role, st, desc, date, ni, num, b8]) => `<li><span class="bst ${STAGE[st][1]}">${STAGE[st][0]}</span><div><a href="https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawBill.aspx?t=lawsuggestionssearch&lawitemid=${encodeURIComponent(id)}" target="_blank" rel="noopener">${esc(name)}</a><small>${b8 && b8 !== 'other' && !BF.topic ? `<span class="btag">${esc(TL[b8] || '')}</span> ` : ''}${esc(ROLE[role][p.female ? 1 : 0])}${ni > 1 ? ` · ${fmt(ni, 0)} יוזמים` : ''}${num ? ` · פ/${esc(num)}` : ''}${desc && st < 4 ? ` · ${esc(desc)}` : ''}${date && st === 4 ? ` · פורסם ברשומות ${esc(dt(date))}` : ''}</small></div></li>`) : ['<li><div><small>אין הצעות בסינון הזה.</small></div></li>'], { n: 15 });
    if (focus) $(focus, box)?.focus({ preventScroll: true });
  };
  box.onclick = e => { const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    if ('br' in d) { BF.role = +d.br; draw(`[data-br="${d.br}"]`) }
    else if ('bo' in d) menu(b.getAttribute('aria-expanded') !== 'true');
    else if ('bt' in d) pick(d.bt) };
  // the list of further topics: under its button, never past the edge of the card; a press elsewhere or Esc closes it
  const away = e => { if (!box.isConnected || !e.target.closest?.('.btmenu,[data-bo]')) menu(false) };
  const menu = on => { const b = $('[data-bo]', box), m = $('.btmenu', box); document.removeEventListener('pointerdown', away); if (!b || !m) return;
    b.setAttribute('aria-expanded', on); m.hidden = !on; if (!on) return;
    m.scrollTop = 0; m.style.top = `${b.offsetTop + b.offsetHeight + 8}px`; m.style.left = `${Math.max(0, b.offsetLeft + b.offsetWidth - m.offsetWidth)}px`;
    m.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); document.addEventListener('pointerdown', away) };
  box.onkeydown = e => { const m = $('.btmenu:not([hidden])', box); if (!m) return;
    if (e.key === 'Escape') { menu(false); $('[data-bo]', box).focus() }
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const L = $$('button', m), i = L.indexOf(document.activeElement); L[e.key === 'ArrowDown' ? (i + 1) % L.length : (i < 1 ? L.length : i) - 1].focus() } };
  const pick = t => { BF.topic = t; draw(`.btopics [data-bt="${CSS.escape(t)}"]`); window.history.replaceState(null, '', mkHref(p, 'bills', t)); const r = $('.btopics', box)?.getBoundingClientRect(); if (r && r.top < 70) $('.billsec')?.scrollIntoView({ block: 'start' }) };
  box.onchange = e => { if (e.target.id === 'bAdv') { BF.adv = e.target.checked; draw('#bAdv') } };
  box.show = t => { BF = { role: 0, adv: false, topic: t }; draw() };
  draw();
}
let MKK = null, MKP = null;
function mkPage(id, tab, item) {
  const p = BY[id]; if (!p || !Object.keys(p.k || {}).length) { $('#mkBody').innerHTML = '<div class="wrap page"><p>לא נמצא.</p></div>'; return }
  const ks = Object.keys(p.k).sort().reverse();
  const k = MKK && p.k[MKK] ? MKK : p.k[KN()] ? KN() : ks[0]; const m = NM[p.id], g = GOVBY[p.id], sm = SM[p.id];
  const f = curFaction(p), c = fcol(f), pt = portrait(p.id); const role = roleLine(p);
  const sx = p.k[k]; const pv = sx.score == null ? prevScoreOf(p, k) : null;
  document.title = `${p.name} · ${SITE.name}`;
  const K = kBlock(p, k), live = MKT.filter(([t]) => K[t]);
  $('#mkBody').innerHTML = `<div class="prof-hero" style="--c:${esc(c)}"><div class="wrap">
    <div class="por">${pt ? `<img src="${pt}" alt="${esc(p.name)}">` : `<b>${esc(initials(p.name))}</b>`}</div>
    <div class="info"><a class="back" href="#mks">→ כל חברי הכנסת</a><div class="who"><h1>${esc(p.name)}</h1>${role ? `<div class="rl">${esc(role)}</div>` : ''}<div class="fa">${plogo(f, 'sm')}${esc(f)}${ARCH() ? (sm ? ` · ${seatText(sm)} בסוף הכנסת ה-${KN()}` : '') : sm ? ` · ${seatText(sm)} במליאה` : g ? '' : ` · ${gx(p, 'אינו מכהן', 'אינה מכהנת')} כיום בכנסת`}</div>
      <div class="chips">${chipsFor(p, 3)}</div></div>
      ${m?.moved ? `<p class="mvn">${esc(m.moved.note)} · <a style="color:var(--gold2)" href="${esc(safeUrl(m.moved.source) || '#')}" rel="noopener" target="_blank">מקור</a></p>` : ''}
      <div class="acts"><button class="btn gold" type="button" id="shareBtn">${IC.share}שיתוף</button><a class="btn ghost" href="#compare-${p.id}">${IC.vs}השוואה</a>${p.contact?.email ? `<a class="btn ghost" href="mailto:${esc(p.contact.email)}">${IC.email}${gx(p, 'כתבו לו', 'כתבו לה')}</a>` : ''}</div>${socRow(p)}</div>
    ${sx.score != null ? `<div class="score">${ring(sx.score, 'lg')}<small>ציון ${sx.interim ? 'ביניים ' : ''}${sx.alt?.score != null || sx.track === 'minister' ? trkName(p, sx.track) + ' ' : ''}· הכנסת ה-${k}<br><b style="color:#fff;font-size:18px">מקום ${sx.rank} מתוך ${sx.of}${sx.track === 'minister' ? ' שרים' : ''}</b></small>${sx.alt?.score != null ? `<button type="button" class="prevbtn" data-trk="${sx.alt.track}">${ring(sx.alt.score)}<small>${trkName(p, sx.alt.track)}<br>${trkDays(sx, sx.alt.track)} חודשים · מקום ${sx.alt.rank} מתוך ${sx.alt.of}</small></button>` : ''}</div>`
      : `<div class="score">${ring(null, 'lg')}<small>${esc(whyNo(p, sx, k, true))}</small>${pv ? `<button type="button" class="prevbtn" data-kk="${pv.k}">${ring(pv.x.score)}<small>${pv.x.track === 'minister' ? 'כ' + gx(p, 'שר', 'שרה') + ' ' : ''}בכנסת ה-${pv.k}<br>מקום ${pv.x.rank} מתוך ${pv.x.of}${pv.x.track === 'minister' ? ' שרים' : ''}</small></button>` : ''}</div>`}
  </div></div>
  <div class="page" style="padding-top:28px"><div class="wrap">
    ${ks.length > 1 ? `<div class="kseg"><span>${gx(p, 'הפעילות שלו', 'הפעילות שלה')} ב:</span><div class="seg" role="group" aria-label="כנסת">${ks.map(z => `<button type="button" data-kk="${z}" aria-pressed="${z === k}">הכנסת ה-${z}<small>${p.k[z].mkFrom.slice(0, 4)}–${z === NOW.knesset ? 'היום' : p.k[z].mkTo.slice(0, 4)}</small></button>`).join('')}</div></div>` : ''}
    <nav class="seg insn mktabs" id="mkTabs" aria-label="חלקי הדף">${live.map(([t, l]) => `<a href="${mkHref(p, t)}" data-mt="${t}">${l}</a>`).join('')}</nav>
    <div class="mkp" data-mp="">${summaryBox(p, k)}<div class="prof"><div>${K['']}</div><aside>${history(p, k)}${contactBox(p)}</aside></div></div>
    ${live.slice(1).map(([t], i) => `<div class="mkp" data-mp="${t}" hidden>${K[t]}${t === 'more' ? `<div class="secgrid">
      ${sm ? `<div class="box mkseat"><h3>המקום במליאה <small>${esc(seatText(sm))}</small></h3>${seatMini(new Set([p.id]), p.id)}<p style="margin:10px 0 0"><a class="more" href="#plenum" data-seat-focus="${p.id}">לראות במליאה ←</a></p></div>` : ''}
      <div class="box"><h3>אימות ושיתוף</h3><p style="font-size:14px;margin:0">מספר זיהוי במאגר הכנסת: <b>${p.id}</b></p>${p.siteId || (D.government || []).find(x => x.pid === p.id)?.siteId ? `<p style="font-size:14px;margin:8px 0 0"><a class="more" href="https://main.knesset.gov.il/mk/apps/mk/mk-personal-details/${encodeURIComponent(p.siteId || (D.government || []).find(x => x.pid === p.id).siteId)}" rel="noopener" target="_blank">לדף באתר הכנסת ${IC.ext.replace('<svg', '<svg width="15" height="15"')}</a></p>` : ''}<p style="font-size:14px;margin:8px 0 0"><a class="more" href="#press-${p.id}">הטמעת הכרטיס בכתבה ←</a></p></div></div>` : ''}${live[i + 2] ? `<a class="mknext" href="${mkHref(p, live[i + 2][0])}">הבא: ${live[i + 2][1]} ←</a>` : `<a class="mknext" href="${mkHref(p, '')}">→ חזרה לסקירה</a>`}</div>`).join('')}
  </div></div>`;
  MKP = { p, k, live: live.map(t => t[0]) }; BF = { role: 0, adv: false, topic: '' };
  if (p.ins) extra().then(X => { const e = $('#pins'); if (e) e.outerHTML = X.personBox(p, k) }).catch(() => { });
  $$('[data-kk]').forEach(b => b.addEventListener('click', () => { const t = b.closest('.hist') ? '' : $('#mkTabs [aria-current]')?.dataset.mt; MKK = b.dataset.kk; mkPage(id, t); animate($('#mkBody')); $('.kseg')?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }));
  $('#shareBtn').addEventListener('click', () => shareModal(p));
  $$('[data-trk]').forEach(b => b.addEventListener('click', () => { mkTab('', null, true); $('#trk-' + b.dataset.trk)?.scrollIntoView({ behavior: 'smooth', block: 'center' }) }));
  $$('[data-seat-focus]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); go('#plenum'); setTimeout(() => focusSeat(+a.dataset.seatFocus), 350) }));
  mkTab(tab, item, true);
}
// shows one part of the person's page, and in it a topic or an issue. still: the page does not move
function mkTab(tab, item, still) {
  const { p, k, live } = MKP, t = live.includes(tab || '') ? tab || '' : '', box = $(`.mkp[data-mp="${t}"]`);
  $$('#mkTabs a').forEach(a => a.dataset.mt === t ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  $$('.mkp').forEach(b => { b.hidden = b !== box });
  let at = null;
  if (t === 'bills' && $('#billsBox')) { const ok = item && Object.hasOwn(D.topics?.labels || {}, item) ? item : '', b = $('#billsBox');
    if (b.show) { if (ok !== BF.topic) b.show(ok) } else { BF.topic = ok; if (!b.dataset.on) { b.dataset.on = 1; billsBox(p, k) } }
    if (ok) at = $('.billsec') }
  if (t === 'more' && $('#mkExp')) { const e = $('#mkExp'); e.innerHTML = '<p class="sub">טוען…</p>';
    loadPerson(p.id).then(() => { if (e.isConnected) { e.outerHTML = expBox(p); animate(box) } }).catch(() => { e.innerHTML = '<p class="sub">ההוצאות לא נטענו. נסו שוב.</p>' }) }
  if (t === 'order') { const b = $('#mkOrd'); b.want = item; if (b.show && item) { b.show(item); return b }
    if (!b.dataset.on) { b.dataset.on = 1; extra().then(X => X.orderBox(b, p, k, y => window.history.replaceState(null, '', mkHref(p, 'order', y)))).then(() => { if (b.want && !b.closest('.mkp').hidden) b.show?.(b.want) }).catch(() => { delete b.dataset.on; b.innerHTML = '<p class="sub">לא הצלחנו לטעון. נסו שוב.</p>' }) } }
  if (t === 'votes' && item) { at = $(`details.iss[data-i="${CSS.escape(item)}"]`, box); if (at) { const f = at.parentElement.closest('details'); if (f) f.open = true; at.open = true } }
  if (at) requestAnimationFrame(() => at.scrollIntoView({ block: 'start' }));
  else if (!still) { const r = $('#mkTabs').getBoundingClientRect(); if (r.top < 70 || r.top > innerHeight * .7) $('#mkTabs').scrollIntoView({ block: 'start' }) }
  return at;
}

// ---------- share card (canvas) ----------
async function shareCard(p) {
  const W = 1080, H = 1080, cv = document.createElement('canvas'); cv.width = W; cv.height = H; const x = cv.getContext('2d');
  try { await Promise.all(['800 64px Heebo', '700 30px Heebo', '500 26px Heebo', '800 40px Heebo'].map(f => document.fonts.load(f))) } catch (e) { }
  const f = curFaction(p), c = fcol(f), b = bestScore(p), sx = b ? p.k[b.k] : p.k[latestK(p)];
  const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, '#07111d'); g.addColorStop(.6, '#102338'); g.addColorStop(1, c); x.fillStyle = g; x.fillRect(0, 0, W, H);
  const rg = x.createRadialGradient(W * .85, 200, 10, W * .85, 200, 600); rg.addColorStop(0, '#c9a45c33'); rg.addColorStop(1, '#c9a45c00'); x.fillStyle = rg; x.fillRect(0, 0, W, H);
  x.fillStyle = '#e9cf94'; x.fillRect(0, 0, W, 10);
  x.direction = 'rtl'; x.textAlign = 'right';
  x.fillStyle = '#e9cf94'; x.font = '800 40px Heebo, sans-serif'; x.fillText(SITE.name, W - 64, 92);
  x.fillStyle = '#9fb0c6'; x.font = '500 24px Heebo, sans-serif'; x.fillText('בחרת. עכשיו תבדוק. · לפי נתוני הכנסת הרשמיים', W - 64, 132);
  // portrait
  const src = portrait(p.id); const px = 64, py = 190, pw = 390, ph = 520;
  x.save(); x.beginPath(); x.roundRect(px, py, pw, ph, 28); x.clip(); x.fillStyle = c; x.fillRect(px, py, pw, ph);
  if (src) { const im = new Image(); im.src = src; try { await im.decode(); x.drawImage(im, px, py, pw, ph) } catch (e) { } }
  x.restore(); x.fillStyle = c; x.fillRect(px, py + ph - 12, pw, 12);
  // name & role
  const tx = W - 64, tw = W - 64 - (px + pw + 40); let fs = 74; x.font = `800 ${fs}px Heebo, sans-serif`; while (x.measureText(p.name).width > tw && fs > 40) { fs -= 2; x.font = `800 ${fs}px Heebo, sans-serif` }
  x.fillStyle = '#fff'; x.fillText(p.name, tx, 262);
  x.font = '700 30px Heebo, sans-serif'; x.fillStyle = '#e9cf94'; const role = (roleLine(p) || '').split(' · ')[0]; if (role) x.fillText(role.length > 30 ? role.slice(0, 29) + '…' : role, tx, 316);
  x.font = '500 28px Heebo, sans-serif'; x.fillStyle = '#c3cfdf'; x.fillText(f + (SM[p.id] ? ` · ${seatText(SM[p.id])}` : ''), tx, role ? 362 : 316);
  // score ring
  const cxr = tx - tw / 2, cyr = 520, rr = 110;
  x.lineWidth = 24; x.strokeStyle = '#ffffff1f'; x.beginPath(); x.arc(cxr, cyr, rr, 0, Math.PI * 2); x.stroke();
  if (b) { x.strokeStyle = b.s >= 66 ? '#34c48c' : b.s <= 33 ? '#ec6a55' : '#e7b03a'; x.lineCap = 'round'; x.beginPath(); x.arc(cxr, cyr, rr, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * b.s / 100); x.stroke() }
  x.textAlign = 'center'; x.fillStyle = '#fff'; x.font = '800 96px Heebo, sans-serif'; x.fillText(b ? Math.round(b.s) : '—', cxr, cyr + 32);
  x.font = '600 26px Heebo, sans-serif'; x.fillStyle = '#c3cfdf'; x.fillText(b ? `ציון פעילות · הכנסת ה-${b.k}` : 'חדש/ה בכנסת · אין ציון עדיין', cxr, cyr + rr + 58);
  if (b) { x.fillStyle = '#e9cf94'; x.font = '800 30px Heebo, sans-serif'; x.fillText(`מקום ${sx.rank} מתוך ${sx.of}`, cxr, cyr + rr + 100) }
  // stat tiles
  const st = [[sx?.voteRate != null ? fmt(sx.voteRate, 0) + '%' : '—', 'השתתפות בהצבעות'], [fmt(sx?.bills.init, 0), 'הצעות חוק'], [fmt(sx?.bills.law, 0), 'חוקים שעברו'], [fmt(sx?.queries.n, 0), 'שאילתות']];
  const ty = 780, gap = 18, bw = (W - 128 - gap * 3) / 4;
  st.forEach(([v, l], i) => { const bx = W - 64 - (i + 1) * bw - i * gap; x.fillStyle = '#ffffff12'; x.beginPath(); x.roundRect(bx, ty, bw, 150, 22); x.fill(); x.fillStyle = '#fff'; x.font = '900 56px Heebo, sans-serif'; x.fillText(v, bx + bw / 2, ty + 80); x.fillStyle = '#aab8cb'; x.font = '500 23px Heebo, sans-serif'; x.fillText(l, bx + bw / 2, ty + 122) });
  x.textAlign = 'right'; x.fillStyle = '#8fa1b8'; x.font = '500 22px Heebo, sans-serif'; x.fillText(`עודכן ${dt(D.generated)} · ${location.host || ''}`, W - 64, H - 50);
  x.textAlign = 'left'; x.fillText(sx ? `נתוני הכנסת ה-${b ? b.k : latestK(p)}` : '', 64, H - 50);
  return cv;
}
async function shareModal(p) {
  const url = shareUrl(p.id); const b = bestScore(p);
  const text = b ? `${p.name}: ציון פעילות ${Math.round(b.s)} מתוך 100, מקום ${p.k[b.k].rank} מתוך ${p.k[b.k].of} בכנסת ה-${b.k}. כל הנתונים:` : `${p.name} – כל הנתונים על העבודה בכנסת:`;
  const md = document.createElement('div'); md.className = 'modal'; md.innerHTML = `<div class="mb" role="dialog" aria-modal="true" aria-label="שיתוף"><button class="close" type="button" aria-label="סגירה">✕</button><h3>שיתוף הכרטיס של ${esc(p.name)}</h3><div id="shCv" style="aspect-ratio:1;background:var(--paper2);border-radius:14px;display:grid;place-items:center;color:var(--mute)">מכין תמונה…</div>
  <div class="shbtns"><button class="btn dark" type="button" data-a="native">${IC.share}שיתוף</button><a class="btn line" target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent(text + ' ' + url)}">וואטסאפ</a><a class="btn line" target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}">X / טוויטר</a><a class="btn line" target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}">פייסבוק</a><a class="btn line" target="_blank" rel="noopener" href="https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}">טלגרם</a><button class="btn line" type="button" data-a="copy">העתקת קישור</button><button class="btn line" type="button" data-a="dl">הורדת התמונה</button></div></div>`;
  document.body.append(md); const close = () => { md.remove(); document.removeEventListener('keydown', onk) }; const onk = e => { if (e.key === 'Escape') close() }; document.addEventListener('keydown', onk);
  md.addEventListener('click', e => { if (e.target === md || e.target.closest('.close')) close() }); $('.close', md).focus();
  let blob = null; try { const cv = await shareCard(p); cv.className = 'shimg'; $('#shCv', md).replaceWith(cv); blob = await new Promise(r => cv.toBlob(r, 'image/png')) } catch (e) { $('#shCv', md).textContent = 'לא ניתן ליצור תמונה בדפדפן הזה' }
  const file = blob ? new File([blob], `${p.name}.png`, { type: 'image/png' }) : null;
  md.addEventListener('click', async e => {
    const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return;
    if (a === 'copy') { try { await navigator.clipboard.writeText(url); toast('הקישור הועתק') } catch (er) { prompt('העתיקו את הקישור:', url) } }
    if (a === 'dl' && blob) { const u = URL.createObjectURL(blob); const l = document.createElement('a'); l.href = u; l.download = `${p.name} - ${SITE.name}.png`; l.click(); setTimeout(() => URL.revokeObjectURL(u), 2000) }
    if (a === 'native') { try { if (file && navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], text: text + ' ' + url }); else if (navigator.share) await navigator.share({ title: p.name, text, url }); else { await navigator.clipboard.writeText(url); toast('הקישור הועתק') } } catch (er) { } }
  });
}

// ======================================================================================
// ERAS: the current Knesset, or an earlier one from the archive
// ======================================================================================
// An earlier Knesset is rebuilt from what its members' records say about its last day: who served,
// in which faction, which bloc, and which of them sat in the government (built by the pipeline in D.govs).
const KS = () => [...new Set(P.flatMap(p => Object.keys(p.k)))].sort().reverse();
const ROLEP = [[45, 'ראש הממשלה'], [122, 'יו"ר הכנסת'], [123, 'יו"ר הכנסת'], [29, 'יו"ר הקואליציה'], [30, 'יו"ר הקואליציה'], [70, 'סגן יו"ר הכנסת'], [71, 'סגנית יו"ר הכנסת'], [41, 'יו"ר ועדה']];
function archiveOf(k) {
  const g = D.govs?.[k]; const xs = P.filter(p => p.k[k]); const end = g?.end || xs.map(p => p.k[k].mkTo).sort().pop();
  const gm = (g?.members || []).map(x => ({ ...x, gov: g.gov })); const gb = {}; gm.forEach(x => gb[x.pid] = x);
  const members = xs.filter(p => p.k[k].mkTo >= end).map(p => {
    const x = p.k[k], live = x.roles.filter(r => r.e >= end); const f = x.factions.length ? x.factions[x.factions.length - 1].name : x.faction;
    const pr = gb[p.id] ? (gb[p.id].titles || [])[0] : (ROLEP.find(([pos]) => live.some(r => r.pos === pos)) || [])[1] || '';
    return { pid: p.id, faction: f, official: f, coalition: (x.blocEnd || x.bloc) === 'co', inGov: !!gb[p.id], primary: pr, badges: pr ? [pr] : [], speaker: live.some(r => r.pos === 122 || r.pos === 123) };
  });
  const fac = {}; members.forEach(m => { const f = fac[m.faction] ||= { name: m.faction, seats: 0, co: 0, op: 0, out: 0 }; f.seats++; m.coalition ? f.co++ : f.op++ });
  const factions = Object.values(fac).map(f => ({ ...f, coalition: f.co && f.op ? 'mixed' : f.co > 0, color: PARTY.find(x => x.name === f.name && x.color)?.color, logo: LOGO[f.name] })).sort((a, b) => b.seats - a.seats);
  return { knesset: k, govNo: g?.gov || '', since: g?.since, end, members, factions, government: gm, table: gm.filter(x => !x.dep && x.isMk).map(x => x.pid), seatMap: NOW.seatMap };
}
// sets the Knesset being viewed; everything else reads it through CUR, NM, FC, GOV and GOVBY
function setEra(k) {
  if (!k || !KS().includes(k)) k = NOW.knesset; if (ERA === k) return; ERA = k;
  CUR = k === NOW.knesset ? { ...NOW, govNo: NOW.government?.[0]?.gov || '38' } : archiveOf(k);
  NM = {}; FC = {}; GOVBY = {}; (CUR.members || []).forEach(m => NM[m.pid] = m); (NOW.factions || []).forEach(f => FC[f.name] = f); (CUR.factions || []).forEach(f => FC[f.name] = { ...FC[f.name], ...f, color: f.color || FC[f.name]?.color });
  GOV = CUR.government || []; GOV.forEach(g => { GOVBY[g.pid] = g; if (!BY[g.pid]) BY[g.pid] = { id: g.pid, name: g.name, k: {}, contact: {}, female: /^(שרת|השרה|סגנית)/.test((g.titles || [g.roles])[0] || '') }; if (!g.faction) { const p = BY[g.pid]; const z = latestK(p); g.faction = z ? p.k[z].faction : '' } });
  GPH = null; layout(); MK = PK = RKK = k; MF = ''; homeDone = plenDone = false; $('#cab') && delete $('#cab').dataset.done;
  const arch = ARCH(); document.body.classList.toggle('archive', arch);
  $('#kNow').textContent = `הכנסת ה-${k}`; $('#archBar').hidden = !arch;
  if (arch) { $('#archTxt').innerHTML = `<b>ארכיון:</b> הכנסת ה-${k} (${years(k)}) והממשלה ה-${CUR.govNo}<span class="long">. הדירוגים, הסיעות והממשלה כפי שהיו אז</span>`; $('#archBack').href = `#k${NOW.knesset}/home`; $('#archBack').innerHTML = `<span class="long">חזרה ל</span>כנסת ה-${NOW.knesset} ←` }
  $('#kMenu').innerHTML = KS().map(z => `<a href="#k${z}/home" data-era="${z}" ${z === k ? 'aria-current="true"' : ''}><b>הכנסת ה-${z}${z === NOW.knesset ? ' · עכשיו' : ''}</b><small>${years(z)} · הממשלה ה-${z === NOW.knesset ? (NOW.government?.[0]?.gov || 38) : D.govs?.[z]?.gov || ''}</small></a>`).join('');
  $$('#mkK button, #partyK button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === k));
  $('#homeH').innerHTML = arch ? `הכנסת ה-${k}.<br><em>מה הם עשו בשבילך?</em>` : '120 נבחרים.<br><em>מה הם עושים בשבילך?</em>';
  $('#homeLede').textContent = arch ? 'בואו לראות מי באמת עבד, ומי בעיקר עשה רעש. בלי סיסמאות, רק הנתונים הרשמיים של הכנסת.' : 'בואו לראות מי באמת עובד, ומי בעיקר עושה רעש. בלי סיסמאות, רק הנתונים הרשמיים של הכנסת.';
  $('#homeKick').textContent = arch ? `ארכיון · הכנסת ה-${k} · ${years(k)}` : `הכנסת ה-${NOW.knesset} · מתעדכן כל יום`;
  $('#kickTxt').textContent = arch ? `ארכיון · הכנסת ה-${k}` : `הכנסת ה-${NOW.knesset} · מליאת הכנסת`;
}

// ======================================================================================
// PARTIES
// ======================================================================================
const P26 = () => (NOW.factions || []).map(f => {
  const K = NOW.knesset; const ms = (NOW.members || []).filter(m => m.faction === f.name).map(m => m.pid); const xs = ms.map(id => BY[id]?.k[K]).filter(Boolean); const vr = xs.map(x => x.voteRate).filter(v => v != null);
  const mk = xs.filter(x => x.track === 'mk' && x.score != null); const sc = mk.map(x => x.score);
  const pil = {}; ['attend', 'committee', 'legis', 'oversight'].forEach(pn => { const v = mk.map(x => x.pillars?.[pn]).filter(z => z != null); if (v.length >= 2) pil[pn] = v.reduce((a, b) => a + b, 0) / v.length });
  return { k: K, interim: isInterim(K), pillars: pil, name: f.name, members: ms, seats: f.seats, coalition: f.coalition, label: f.label, color: f.color, logo: f.logo, score: sc.length >= 2 ? sc.reduce((a, b) => a + b, 0) / sc.length : null, voteRate: vr.length ? vr.reduce((a, b) => a + b, 0) / vr.length : null, cmtRate: null, bills: xs.reduce((a, x) => a + x.bills.lead, 0), laws: new Set(xs.flatMap(x => (x.laws || []).map(l => l[0]))).size, queries: xs.reduce((a, x) => a + x.queries.n, 0) }
});
// the parties of a Knesset: the current one as it sits now, an earlier one as the pipeline totalled it
const partiesOf = k => k === NOW.knesset ? P26() : PARTY.filter(p => p.k === k).map(p => ({ ...p, coalition: FC[p.name] && ARCH() && KN() === k ? FC[p.name].coalition : undefined, seats: ARCH() && KN() === k ? FC[p.name]?.seats : undefined }));
const rankParties = L => { const r = L.filter(p => p.score != null).sort((a, b) => b.score - a.score); r.forEach((p, i) => { p.rank = p.rank || i + 1; p.of = p.of || r.length }); return L };
const sideTag = (c, label) => { const g = grp(c); return c == null ? '' : `<span class="tag ${g}">${esc(g === 'out' && label ? label : GRPL[g])}</span>` };
const faces = ids => `<div class="faces">${ids.slice(0, 14).map(id => `<span>${PHOTO.has(id) ? `<img src="img/f/${id}.webp" alt="" loading="lazy">` : esc(initials(BY[id]?.name))}</span>`).join('')}${ids.length > 14 ? `<span style="background:var(--paper2);color:var(--mute)">+${ids.length - 14}</span>` : ''}</div>`;
let PK = null;
let PSORT = 'score';
function partiesView() {
  const cur = PK === NOW.knesset, it = isInterim(PK);
  const L = rankParties(partiesOf(PK));
  $('#partiesNote').innerHTML = `${L.length} ${cur ? 'סיעות' : 'מפלגות'} בכנסת ה-${PK}${cur ? '' : ` (${years(PK)})`}. <b>ציון המפלגה</b> הוא ממוצע הציונים של חבריה${cur ? '' : ', משוקלל לפי משך הכהונה של כל אחד'}, ולכן הוא כולל את כל הפעילות שלהם: נוכחות בוועדות ובהצבעות, חקיקה, שאילתות והצעות לסדר.${it ? ` בכנסת ה-${PK} זה <b>ציון ביניים</b>, על השבועות הראשונים בלבד.` : ''}${!hasScores(PK) ? ` הציון יתפרסם ב${scoreDate(PK)}.` : ''} שרים נמדדים בנפרד ואינם בממוצע.`;
  const by = { score: (a, b) => (b.score ?? -1) - (a.score ?? -1), seats: (a, b) => (b.seats || b.members.length) - (a.seats || a.members.length), name: (a, b) => a.name.localeCompare(b.name, 'he') }[PSORT];
  L.sort(by);
  $('#partySort').innerHTML = [['score', 'לפי ציון'], ['seats', 'לפי גודל'], ['name', 'לפי שם']].map(([v, l]) => `<button type="button" data-ps="${v}" aria-pressed="${PSORT === v}">${l}</button>`).join('');
  $$('#partySort button').forEach(b => b.addEventListener('click', () => { PSORT = b.dataset.ps; partiesView() }));
  $('#partyGrid').innerHTML = L.map(p => { const n = p.seats || p.members.length; return `<a class="pcard" href="#party-${encodeURIComponent(p.k + '-' + p.name)}" style="--pc:${esc(fcol(p.name))}"><div class="hd">${plogo(p.name, 'lg')}<div class="nm"><h3>${esc(p.name)}</h3><div class="meta">${cur || p.seats ? (n === 1 ? 'מושב אחד' : `${n} מושבים`) : n === 1 ? 'חבר כנסת אחד' : `${n} חברי כנסת`} ${p.coalition != null ? sideTag(p.coalition, p.label) : ''}</div></div><div class="psc">${ring(p.score, 'md')}<small>${p.score != null ? `מקום ${p.rank} מתוך ${p.of}${it && cur ? '<br>ציון ביניים' : ''}` : 'אין ציון עדיין'}</small></div></div>${p.score != null ? `<div class="pmeter"><i style="width:${clamp(p.score, 2, 100)}%;background:${heat(p.score)}"></i></div>` : ''}${faces(p.members)}<div class="meta">${fmt(p.bills, 0)} הצעות חוק (יוזם ראשון) · ${fmt(p.laws, 0)} חוקים · ${fmt(p.queries, 0)} שאילתות</div></a>` }).join('');
}
function partyPage(key) {
  const [k, ...rest] = decodeURIComponent(key).split('-'); const name = rest.join('-'); const cur = k === NOW.knesset;
  const p = rankParties(partiesOf(k)).find(x => x.name === name); if (!p) { $('#partyBody').innerHTML = '<p>המפלגה לא נמצאה.</p>'; return }
  const ms = p.members.map(id => BY[id]).filter(Boolean); const others = [...PARTY.filter(x => x.name === name && x.k !== k && x.k !== NOW.knesset), ...(cur ? [] : P26().filter(x => x.name === name))]; const s = p.score; const c = fcol(name);
  const mks_ = q => asT(q.k[k], 'mk')?.score ?? -1;
  ms.sort((a, b) => mks_(b) - mks_(a) || (b.k[k]?.voteRate ?? -1) - (a.k[k]?.voteRate ?? -1));
  document.title = `${name} · ${SITE.name}`;
  $('#partyBody').innerHTML = `<a class="back" href="#parties">→ כל המפלגות</a>
  <div class="phead2">
    <div class="pid">${plogo(name, 'xl')}<div class="ptx"><h1 style="color:${esc(c)}">${esc(name)}</h1><p class="sub" style="margin:8px 0 0;font-size:18px">הכנסת ה-${k}${p.seats ? ` · ${p.seats} מושבים ` : ''}${p.coalition != null ? sideTag(p.coalition, p.label) : ''}${p.rank && s != null ? ` · מקום ${p.rank} מתוך ${p.of} מפלגות` : ''}${p.interim ? ' · ציון ביניים' : ''}</p>
    ${cur && s == null ? `<p class="sub" style="margin:6px 0 0">ציון הפעילות של הכנסת ה-${k} יתפרסם ב${scoreDate(k)}. בינתיים: כל הפעילות של חברי הסיעה עד היום.</p>` : ''}
    ${others.map(o => `<p style="margin:10px 0 0"><a class="more" href="#party-${encodeURIComponent(o.k + '-' + o.name)}">${o.score != null ? `בכנסת ה-${o.k}: ציון ${Math.round(o.score)}${o.rank ? `, מקום ${o.rank} מתוך ${o.of}` : ''}` : `לנתוני המפלגה בכנסת ה-${o.k}`} ←</a></p>`).join('')}</div>${s != null ? `<div class="psc big">${ring(s, 'lg')}<small>ציון ${p.interim ? 'ביניים ' : ''}המפלגה</small></div>` : ''}</div>
    ${k === KN() ? `<div class="pmini">${seatMini(new Set(p.members))}</div>` : ''}
  </div>
  <div class="figs five">${[[p.voteRate != null ? fmt(p.voteRate, 0) + '%' : '—', 'השתתפות ממוצעת בהצבעות'], [p.cmtRate != null ? fmt(p.cmtRate) + '%' : '—', 'נוכחות ממוצעת בוועדות'], [fmt(p.bills, 0), 'הצעות חוק (יוזם ראשון)'], [fmt(p.laws, 0), 'חוקים שעברו'], [fmt(p.queries, 0), 'שאילתות']].map(([b, t]) => `<div><b class="num">${esc(b)}</b><span>${esc(t)}</span></div>`).join('')}</div>
  ${Object.keys(p.pillars || {}).length ? `<div class="box" style="margin-bottom:30px"><h3>ציון המפלגה לפי תחומים <small>ממוצע הציונים של חברי הכנסת בסיעה בכל תחום</small></h3><div class="pls">${pillRows({ track: 'mk', pillars: p.pillars })}</div></div>` : ''}
  ${(() => { const T = { i: {}, v: {}, si: {}, sv: {}, is: {} }; ms.forEach(m => { const t = m.k[k]?.topics; for (const [a, z] of Object.entries(t?.is || {})) { const o = T.is[a] = T.is[a] || [0, 0, 0]; o[0] += z[0]; o[1] += z[1]; o[2] += z[2] } if (!t) return; for (const [a, n] of Object.entries(t.i || {})) T.i[a] = (T.i[a] || 0) + n; for (const [a, [f, g]] of Object.entries(t.v || {})) { const o = T.v[a] = T.v[a] || [0, 0]; o[0] += f; o[1] += g } for (const [a, n] of Object.entries(t.si || {})) T.si[a] = (T.si[a] || 0) + n; for (const [a, [f, g]] of Object.entries(t.sv || {})) { const o = T.sv[a] = T.sv[a] || [0, 0]; o[0] += f; o[1] += g } }); const pb = pushBox(null, { topics: T }, k, true); return topicBox(null, { topics: T }, k, true) + (pb ? sec('חקיקה', `הכנסת ה-${k}`, pb) : '') })()}
  <h2 style="font-size:32px;margin-bottom:6px">חברי הסיעה</h2><p class="sub" style="margin:0 0 16px">לפי הציון${p.interim ? ' (ביניים)' : ''}: כל הפעילות של כל אחד, מושווית לחברי הגוש שלו. שרים נמדדים במסלול נפרד.</p>
  <div class="pgrid"></div>`;
  pager($('#partyBody .pgrid'), ms.map(m => pcard(m, k)), { n: 24, key: `party${key}` });
}

// ======================================================================================
// RANKINGS
// ======================================================================================
const RANK = [
  { id: 'score', as: 'mk', l: 'ציון כללי', note: k => `ציון הפעילות המשוקלל של חברי הכנסת ה-${k}. כל רכיב מושווה רק לחברי כנסת מאותו גוש (קואליציה או אופוזיציה), כדי שלא ירוויחו או ייפגעו מעצם המקום שלהם. שרים נמדדים בנפרד.`, get: x => x.track === 'mk' ? x.score : null, show: x => ring(x.score), max: 100 },
  { id: 'minister', as: 'minister', l: 'שרים', note: k => `ציון השרים בכנסת ה-${k}: אחריותיות מול הכנסת – כמה מהשאילתות למשרד נענו ותוך כמה זמן, והשתתפות בהצבעות ובמשכן. מי שהיה גם שר וגם חבר כנסת מופיע בשני הדירוגים, כל אחד על התקופה שלו. הציון אינו מודד את תוצאות המדיניות של המשרד.`, get: x => x.track === 'minister' ? x.score : null, show: x => ring(x.score), max: 100 },
  ...['attend', 'committee', 'legis', 'oversight'].map(pn => ({ id: pn, as: 'mk', l: PILL[pn][0], note: k => `ציון התחום "${PILL[pn][0]}" של חברי הכנסת ה-${k}: ${PILL[pn][1]}. כמו הציון הכללי, כל רכיב מושווה לחברי הכנסת מאותו גוש. ${D.weights.mk[pn].w}% מהציון הכללי.`, get: x => x.track === 'mk' ? x.pillars?.[pn] ?? null : null, show: x => ring(x.pillars[pn]), max: 100 })),
  { id: 'vote', l: 'השתתפות בהצבעות', note: () => 'אחוז ההצבעות במליאה שבהן השתתף/ה, מתוך ההצבעות שהתקיימו בזמן הכהונה.', get: x => x.track !== 'short' || x.mkTo >= D.generated ? x.voteRate : null, show: x => fmt(x.voteRate, 0) + '%', max: 100, early: true },
  { id: 'bills', as: 'mk', l: 'הצעות חוק', note: () => 'הצעות חוק פרטיות שיזם/ה כיוזם/ת ראשון/ה, לחודש כהונה כחבר/ת כנסת (לא כשר/ה).', get: x => x.track === 'mk' ? x.raw?.bills : null, show: x => `${fmt(x.raw.bills, 1)} לחודש<small>${fmt(x.bills.lead, 0)} כיוזם/ת ראשון/ה</small>`, early: x => x.bills.lead, eshow: x => `${fmt(x.bills.lead, 0)} הצעות<small>כיוזם/ת ראשון/ה</small>` },
  { id: 'laws', as: 'mk', l: 'חוקים', note: () => 'הצעות חוק שיזם/ה והפכו לחוק, לחודש מאז שנכנס/ה לכנסת הזו.', get: x => x.track === 'mk' ? x.bills.law / sinceIn(x) : null, show: x => `${fmt(x.bills.law, 0)} חוקים<small>${fmt(x.bills.law / sinceIn(x), 2)} לחודש</small>` },
  { id: 'queries', as: 'mk', l: 'שאילתות', note: () => 'שאילתות לשרים, לחודש כהונה. שאילתה היא כלי הפיקוח הבסיסי של חבר כנסת על הממשלה.', get: x => x.track === 'mk' ? x.raw?.queries : null, show: x => `${fmt(x.queries.n, 0)} שאילתות<small>${fmt(x.raw.queries, 2)} לחודש</small>`, early: x => x.queries.n, eshow: x => `${fmt(x.queries.n, 0)} שאילתות` },
  { id: 'motions', as: 'mk', l: 'הצעות לסדר', note: () => 'הצעות לסדר היום, לחודש כהונה.', get: x => x.track === 'mk' ? x.raw?.motions : null, show: x => `${fmt(x.motions.n, 0)} הצעות<small>${fmt(x.raw.motions, 2)} לחודש</small>`, early: x => x.motions.n, eshow: x => `${fmt(x.motions.n, 0)} הצעות` },
  { id: 'exp', l: 'הוצאות לשכה', note: () => '', exp: true },
];
let RK = 'score', RKK = null;
function rankings(tab) {
  const ks = KS(); if (!RKK) RKK = KN();
  const k = RKK, early = !hasScores(k), it = isInterim(k);
  // a Knesset without scores yet: only the raw counts so far, for the members serving now
  const tabs = RANK.filter(r => r.exp || (early ? r.early : true));
  RK = tabs.find(r => r.id === tab) ? tab : tabs.find(r => r.id === RK) ? RK : tabs[0].id; const R = RANK.find(r => r.id === RK);
  $('#rankK').innerHTML = ks.map(z => `<button type="button" data-rk="${z}" aria-pressed="${z === k}">הכנסת ה-${z}${z === NOW.knesset ? ' (נוכחית)' : ''}</button>`).join('');
  // two rows: the scores, and the plain counts behind them
  const RAW = ['vote', 'bills', 'laws', 'queries', 'motions', 'exp'], tb = r => `<button type="button" data-r="${r.id}" aria-pressed="${r.id === RK}">${r.l}</button>`;
  const g1 = tabs.filter(r => !RAW.includes(r.id)), g2 = tabs.filter(r => RAW.includes(r.id));
  $('#rankTabs').innerHTML = (g1.length ? `<div class="rtg"><span>ציונים</span><div class="seg">${g1.map(tb).join('')}</div></div>` : '') + `<div class="rtg"><span>נתונים</span><div class="seg">${g2.map(tb).join('')}</div></div>`;
  const blocOk = !R.exp && !early && R.id !== 'minister';
  $('#rankBloc').hidden = !blocOk; if (!blocOk) RBL = '';
  $('#rankBloc').innerHTML = [['', 'כולם'], ['co', 'קואליציה'], ['op', 'אופוזיציה']].map(([v, l]) => `<button type="button" data-bl="${v}" aria-pressed="${RBL === v}">${l}</button>`).join('');
  $('#rankSub').innerHTML = early ? `הכנסת ה-${k} התחילה לפני זמן קצר: מוצגים נתוני הפעילות עד היום. דירוג מלא, כולל ציון משוקלל, יתפרסם ב${scoreDate(k)}.` : it ? `<b>דירוג ביניים</b> של הכנסת ה-${k}: על השבועות הראשונים שלה בלבד, ולכן הוא עוד ישתנה הרבה. הדירוג המלא יתפרסם ב${scoreDate(k)}.` : `כל חברי הכנסת ה-${k} (${years(k)}) לפי כל מדד בנפרד. מי שכיהן פחות משלושה חודשים אינו מדורג.`;
  let rows;
  if (R.exp) {
    const years = (D.expenseYears || []).filter(y => expK(y) === k), ey = [...years].reverse().find(y => !y.includes('(')) || years[years.length - 1];
    rows = P.map(p => ({ p, e: ey && (p.expenses || []).find(e => e.period === ey) })).filter(r => r.e).sort((a, b) => b.e.total - a.e.total); const mx = rows[0]?.e.total || 1;
    $('#rankNote').textContent = !ey ? '' : `הוצאות מתקציב הקשר עם הציבור בשנת ${ey}, מהגבוה לנמוך. החציון: ${nis(D.expenseStats[ey]?.median)}. הוצאה גבוהה אינה בהכרח פסולה – זה תקציב שמיועד לעבודה מול הציבור.`;
    ROWS = rows.map(({ p, e }, i) => ({ n: p.name, f: curFaction(p), h: `<a class="rl-row" href="#mk-${p.id}" data-n="${esc(p.name)}" data-f="${esc(curFaction(p))}"><span class="n">${i + 1}</span>${av(p)}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))}</small></span><div class="bb"><i style="width:${e.total / mx * 100}%;background:var(--gold)"></i></div><span class="val num">${nis(e.total)}</span></a>` }));
  } else {
    const get = early && typeof R.early === 'function' ? R.early : R.get, show = early && R.eshow ? R.eshow : R.show;
    const vx = p => !early && R.as ? asT(p.k[k], R.as) : p.k[k];
    rows = P.filter(p => p.k[k] && (!early || NMNOW[p.id] || p.k[k].mkTo >= D.generated) && vx(p) && get(vx(p)) != null && (!RBL || mkb(vx(p)) === RBL)).sort((a, b) => get(vx(b)) - get(vx(a))); const mx = R.max || (rows[0] ? get(vx(rows[0])) : 1) || 1;
    $('#rankNote').textContent = R.note(k);
    ROWS = rows.map((p, i) => { const x = vx(p), v = get(x); const bl = early ? sideChip(NMNOW[p.id]) : mkb(x) && x.track === 'mk' ? sideChipX(x) : ''; const two = !early && p.k[k].alt?.score != null ? ` · <em class="two">${x.track === 'minister' ? 'גם בדירוג חברי הכנסת' : 'גם בדירוג השרים'}</em>` : ''; return { n: p.name, f: (early ? NMNOW[p.id]?.faction : x.faction) || curFaction(p), h: `<a class="rl-row" href="#mk-${p.id}" data-n="${esc(p.name)}" data-f="${esc((early ? NMNOW[p.id]?.faction : x.faction) || curFaction(p))}"><span class="n">${i + 1}</span>${av(p, '', fcol(x.faction))}<span><b>${esc(p.name)}</b><small>${esc(early && NMNOW[p.id] ? NMNOW[p.id].faction : x.faction)}${!early && k !== NOW.knesset && serving(p) ? ' · מכהן/ת עכשיו' : ''}${two} ${bl}</small></span><div class="bb"><i style="width:${clamp(v / mx * 100, 1, 100)}%;background:${R.max ? heat(v) : 'var(--n6)'}"></i></div><span class="val num" style="font-size:${R.max ? 19 : 15}px">${show(x).replace(/<small>/, '<small style="display:block;font:400 12px var(--sans);color:var(--mute)">')}</span></a>` } });
  }
  rankFind();
  const none = R.exp && !ROWS.length, last = none && ks.find(z => (D.expenseYears || []).some(y => expK(y) === z)); $('.rankfind').hidden = none;
  if (none) {
    $('#rankList').innerHTML = `<div class="box rnone"><p><b>עדיין אין נתוני הוצאות לשכה על הכנסת ה-${k}.</b> הם יופיעו כאן אחרי שהכנסת תפרסם אותם.</p>${last ? `<a class="btn dark" href="#k${last}/rankings-exp">לנתונים האחרונים, מהכנסת ה-${last} ←</a>` : ''}</div>`;
    $('#rankList a')?.addEventListener('click', e => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); goStay(e.currentTarget.getAttribute('href'), $('#rankTabs')) });
  }
  rankStand(k, early);
  $$('#rankTabs button').forEach(b => b.addEventListener('click', () => goStay('#rankings-' + b.dataset.r, $('#rankTabs'))));
  // the Knesset buttons go to that Knesset's address, so the address always says what is shown
  $$('#rankK button').forEach(b => b.addEventListener('click', () => goStay(`#k${b.dataset.rk}/rankings-${RK}`, $('#rankK'))));
  $$('#rankBloc button').forEach(b => b.addEventListener('click', () => { RBL = b.dataset.bl; rankings(RK) }));
}
let RBL = '';
// months from entering the ranked Knesset until today, or its end. A law counts for whoever filed it also when it
// passes after they became a minister, so the time as a minister counts too: two people sworn in together with the
// same laws get the same rate
const sinceIn = x => { const end = RKK === NOW.knesset ? D.generated.slice(0, 10) : P.map(p => p.k[RKK]?.mkTo).filter(Boolean).sort().pop(); return Math.max(1, (new Date(end) - new Date(x.mkFrom)) / 864e5 / 30.44) };
// the Knesset a period of office expenses belongs to: the one that served in the middle of that year
const expK = y => KS().find(k => (P.map(p => p.k[k]?.mkFrom).filter(Boolean).sort()[0] || '9') <= `${String(y).slice(0, 4)}-07-01`);
// search by name and filter by faction, over the whole ranking: rows are not renumbered, so each keeps its true place
let RQ = '', RF = '', ROWS = [];
function rankFind() {
  const fs = [...new Set(ROWS.map(r => r.f).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'he'));
  const sel = $('#rankF'); if (RF && !fs.includes(RF)) RF = '';
  sel.innerHTML = '<option value="">כל הסיעות</option>' + fs.map(f => `<option${f === RF ? ' selected' : ''}>${esc(f)}</option>`).join('');
  $('#rankQ').value = RQ;
  const q = RQ.trim(), L = ROWS.filter(r => (!q || r.n.includes(q)) && (!RF || r.f === RF));
  pager($('#rankList'), L.map(r => r.h), { n: 20, key: `rank${RK}${KN()}${RBL}${RF}|${q}` });
  $('#rankCount').textContent = q || RF ? (L.length ? `${L.length} מתוך ${ROWS.length}` : 'אין תוצאות') : '';
  if (!sel.dataset.on) { sel.dataset.on = 1;
    $('#rankQ').addEventListener('input', e => { RQ = e.target.value; rankFind() });
    sel.addEventListener('change', e => { RF = e.target.value; rankFind() }) }
}
// the top of the overall ranking next to its bottom, above the full list
function rankStand(k, early) {
  const L = early ? [] : P.filter(p => { const x = asT(p.k[k], 'mk'); return x?.score != null && x.track === 'mk' && (k !== NOW.knesset || NMNOW[p.id]) }).sort((a, b) => asT(b.k[k], 'mk').score - asT(a.k[k], 'mk').score);
  const n = Math.min(5, Math.floor(L.length / 2)), sec = $('#rankStandS'); sec.hidden = n < 3; $('#rankAllH').hidden = sec.hidden; if (sec.hidden) return;
  const pre = k === NOW.knesset ? '#' : `#k${k}/`;
  const card = (p, good) => { const x = asT(p.k[k], 'mk'), t = traits(p, k, 'mk'), line = good ? t.good[0] : t.bad[0];
    return `<a class="stc" href="${pre}mk-${p.id}">${face(p.id) ? `<img src="${face(p.id)}" alt="" loading="lazy">` : `<span class="ini">${esc(initials(p.name))}</span>`}<span class="stn"><b>${esc(p.name)}</b><small>${plogo(x.faction, 'xs')}${esc(x.faction)} · ${sideWord(x)}</small>${line ? `<em class="${good ? 'good' : 'bad'}">${esc(line)}</em>` : ''}</span>${ring(x.score)}</a>` };
  $('#rankStandH').textContent = `המובילים מול התחתית · הכנסת ה-${k}`;
  $('#rankStandN').innerHTML = `לפי הציון הכללי${isInterim(k) ? ' (<b>ציון ביניים</b>)' : ''}. כל חבר כנסת מושווה לחברי הגוש שלו, כך שקואליציה ואופוזיציה נמדדות באותו סרגל. שרים מדורגים בנפרד.`;
  $('#rankStand').innerHTML = `<div class="stcol"><h3 class="sth up">בראש הדירוג</h3>${L.slice(0, n).map(p => card(p, true)).join('')}</div><div class="stcol"><h3 class="sth down">בתחתית הדירוג</h3>${L.slice(-n).reverse().map(p => card(p, false)).join('')}</div>`;
}

// ======================================================================================
// COMPARE
// ======================================================================================
const CMP_ROWS = [
  ['ציון פעילות', x => x.score, v => Math.round(v), 100],
  ['השתתפות בהצבעות', x => x.voteRate, v => fmt(v, 0) + '%', 100],
  ['הצעות חוק שיזמו', x => x.bills.init, v => fmt(v, 0)],
  ['עברו טרומית', x => x.bills.prelim, v => fmt(v, 0)],
  ['חוקים שעברו', x => x.bills.law, v => fmt(v, 0)],
  ['שאילתות', x => x.queries.n, v => fmt(v, 0)],
  ['הצעות לסדר היום', x => x.motions.n, v => fmt(v, 0)],
  ['ישיבות ועדה בחודש', x => x.raw?.cmtCount, v => fmt(v, 1), 0, 'כמה השתתפו בהן, בממוצע'],
  ['חודשי כהונה', x => x.mkDays / 30.44, v => fmt(v, 0)],
];
// the rows for two ministers: what the minister score measures
const CMP_MIN = [
  ['ציון שר', x => x.score, v => Math.round(v), 100],
  ['השתתפות בהצבעות', x => x.voteRate, v => fmt(v, 0) + '%', 100],
  ['שאילתות שהופנו למשרד', x => x.minister?.q, v => fmt(v, 0)],
  ['שאילתות שנענו', x => x.minister?.q ? x.minister.ans / x.minister.q * 100 : null, v => fmt(v, 0) + '%', 100],
  ['חודשי כהונה', x => x.mkDays / 30.44, v => fmt(v, 0)],
];
// the main role a member held in a Knesset: the government at its end, else the longest notable role. Leading a
// permanent committee comes before a deputy speaker, and both before leading a joint, special or sub-committee
const ROLE_RANK = [45, 73, 51, 31, 50, 65, 39, 57, 122, 123, 131, 130, 40, 59, 285079, 285080, 29, 30, 41, 70, 71];
const roleRank = r => r.pos === 41 && minorCmt.test(r.org || '') ? 99 : ROLE_RANK.indexOf(r.pos);
// the head of a committee: by its name, unless it is a joint, special or sub-committee whose name takes three lines
const chairOf = org => 'יו"ר ' + (!org ? 'ועדה' : !minorCmt.test(org) || org.length <= 50 ? org : /משנה/.test(org) ? 'ועדת משנה' : /משותפת/.test(org) ? 'ועדה משותפת' : 'ועדה מיוחדת');
function roleInK(p, k) {
  if (k === NOW.knesset) return (roleLine(p) || '').split(' · ')[0];
  if (p.govRole?.[k] != null) return p.govRole[k];
  const x = p.k[k]; if (!x) return '';
  const days = r => (new Date(r.e || D.generated) - new Date(r.s)) / 864e5;
  const R = (x.roles || []).filter(r => ROLE_RANK.includes(r.pos) && days(r) >= 90).sort((a, b) => roleRank(a) - roleRank(b) || days(b) - days(a));
  const r = R[0]; if (!r) return '';
  if ([39, 57].includes(r.pos)) return `${gx(p, 'שר', 'שרה')} ${shortMin(r.org)}`.trim();
  if (r.pos === 41) return chairOf(r.org);
  return POS[r.pos] || '';
}
const facInK = (p, k) => { const x = p.k[k]; return x ? (x.factions?.length ? x.factions[x.factions.length - 1].name : x.faction) : curFaction(p) };
const trackWord = (p, t) => t === 'minister' ? gx(p, 'נמדד כשר', 'נמדדה כשרה') : t === 'mk' ? gx(p, 'נמדד כחבר כנסת', 'נמדדה כחברת כנסת') : t === 'speaker' ? gx(p, 'יו"ר הכנסת: לא נמדד', 'יו"ר הכנסת: לא נמדדה') : gx(p, 'כיהן זמן קצר: אין ציון', 'כיהנה זמן קצר: אין ציון');
let CMP = [null, null], CMPK = null;
function compare(arg) {
  if (arg != null) { const ids = String(arg).split('-').map(Number).filter(Boolean); CMP = [ids[0] || null, ids[1] || null]; CMPK = null }
  const ps = CMP.map(id => id ? BY[id] : null);
  const common = ps[0] && ps[1] ? Object.keys(ps[0].k).filter(k => ps[1].k[k]).sort().reverse() : [];
  const k = CMPK && common.includes(CMPK) ? CMPK : (common.find(z => ps[0].k[z].score != null || ps[1].k[z].score != null) || common[0]);
  const side = (p, i) => `<div class="side">${p ? `${av(p, 'lg')}<h3>${esc(p.name)}</h3><div class="f">${esc(k ? facInK(p, k) : curFaction(p))}</div><div class="f" style="color:var(--blue);font-weight:600">${esc(k ? roleInK(p, k) : (roleLine(p) || '').split(' · ')[0])}</div>${k && p.k[k] ? `<div class="trk-chip">${esc(trackWord(p, p.k[k].track))}</div>` : ''}` : `<div class="av lg" style="--c:var(--line2);margin:0 auto 10px">?</div><h3 style="color:var(--mute)">בחרו ${i ? 'עוד' : ''} חבר/ת כנסת</h3>`}<div class="pick"><input type="search" data-i="${i}" placeholder="${p ? 'החלפה…' : 'הקלידו שם…'}" aria-label="בחירת חבר כנסת ${i + 1}" autocomplete="off"><div class="sugg" hidden></div></div></div>`;
  let rows = '', cmpNote = '';
  if (k) {
    // the same yardstick for both: their own track if it is the same, else a track both were measured on
    const ra = ps[0].k[k], rb = ps[1].k[k], scored = t => t === 'mk' || t === 'minister';
    const T = ra.track === rb.track && scored(ra.track) ? ra.track : ['mk', 'minister'].find(t => asT(ra, t)?.score != null && asT(rb, t)?.score != null) || null;
    const xa = T ? asT(ra, T) : ra, xb = T ? asT(rb, T) : rb;
    const nm = p => esc(p.name.split(' ').slice(-1)[0]);
    if (!T) cmpNote = `<p class="cmpnote"><b>לא נמדדים באותם מדדים.</b> ${esc(ps[0].name)} ${esc(trackWord(ps[0], ra.track))}, ו${esc(ps[1].name)} ${esc(trackWord(ps[1], rb.track))}. שר נמדד על מענה לשאילתות ועל השתתפות במליאה, וחבר כנסת על חקיקה, פיקוח ועבודה בוועדות, ולכן הציון הכללי לא מושווה כאן. מוצגים רק נתוני הפעילות עצמם.</p>`;
    else if (T !== ra.track || T !== rb.track) { const who = T !== ra.track ? ps[0] : ps[1], wx = T !== ra.track ? ra : rb;
      cmpNote = `<p class="cmpnote"><b>השוואה באותם מדדים.</b> ${esc(who.name)} ${esc(trackWord(who, wx.track))} בכנסת ה-${k}, ${gx(who, 'אבל נמדד', 'אבל נמדדה')} גם ${T === 'mk' ? gx(who, 'כחבר כנסת', 'כחברת כנסת') : gx(who, 'כשר', 'כשרה')}, ולכן ${T === 'mk' ? 'הציונים כאן הם כחברי כנסת' : 'הציונים כאן הם כשרים'}.</p>`; }
    const ROWS = (T === 'minister' ? CMP_MIN : CMP_ROWS).filter(r => T || r[0] !== 'ציון פעילות');
    rows = ROWS.map(([l, get, f, mx, note]) => { const a = get(xa), b = get(xb); if (a == null && b == null) return ''; const M = mx || Math.max(a || 0, b || 0, 1); const wa = a != null && (b == null || a > b), wb = b != null && (a == null || b > a); return `<div class="cmprow"><div class="v ${wa ? 'win' : ''}"><b class="num">${a == null ? '—' : f(a)}</b><div class="bb"><i style="width:${(a || 0) / M * 100}%"></i></div></div><div class="lab">${l}${note ? ` <small>${note}</small>` : ''}</div><div class="v ${wb ? 'win' : ''}"><div class="bb"><i style="width:${(b || 0) / M * 100}%"></i></div><b class="num">${b == null ? '—' : f(b)}</b></div></div>` }).join('');
    // office expenses: the latest period both have; if none, each one's latest, labelled
    const EA = ps[0].expenses || [], EB = ps[1].expenses || [], cp = EA.find(e => EB.some(z => z.period === e.period));
    const ea = cp || EA[0], eb = cp ? EB.find(z => z.period === cp.period) : EB[0];
    if (ea || eb) { const M = Math.max(ea?.total || 0, eb?.total || 0, 1);
      rows += `<div class="cmprow exp"><div class="v"><b class="num">${ea ? nis(ea.total) : '—'}</b><div class="bb"><i style="width:${(ea?.total || 0) / M * 100}%;background:var(--gold)"></i></div>${ea && !cp ? `<small>${esc(ea.period)}</small>` : ''}</div><div class="lab">הוצאות לשכה${cp ? ` <small>${esc(cp.period)}</small>` : ''}</div><div class="v"><div class="bb"><i style="width:${(eb?.total || 0) / M * 100}%;background:var(--gold)"></i></div><b class="num">${eb ? nis(eb.total) : '—'}</b>${eb && !cp ? `<small>${esc(eb.period)}</small>` : ''}</div></div>`; }
  }
  $('#cmpBody').innerHTML = `${common.length > 1 ? `<div class="seg" role="group" aria-label="כנסת" style="margin-bottom:16px">${common.map(z => `<button type="button" data-ck="${z}" aria-pressed="${z === k}">הכנסת ה-${z}</button>`).join('')}</div>` : ''}
  ${cmpNote}<div class="cmp">${side(ps[0], 0)}${side(ps[1], 1)}<div class="cmprows">${k ? rows : ps[0] && ps[1] ? '<p style="padding:20px;text-align:center;color:var(--mute)">השניים לא כיהנו באותה כנסת, ולכן אין נתונים להשוואה.</p>' : '<p style="padding:20px;text-align:center;color:var(--mute)">בחרו שניים כדי להשוות.</p>'}</div></div>
  ${ps[0] && ps[1] ? `<p style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap"><button class="btn dark" type="button" id="cmpCopy">${IC.share}העתקת קישור להשוואה</button><button class="btn line" type="button" id="cmpSwap">החלפת צדדים</button></p>` : ''}`;
  $$('#cmpBody .pick input').forEach(inp => { const i = +inp.dataset.i; suggest(inp, inp.nextElementSibling, q => P.filter(p => p.name.includes(q)).slice(0, 7).map(p => ({ html: `${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))} · כנסת ${Object.keys(p.k).sort().join(', ')}</small></span>`, act: () => { CMP[i] = p.id; window.history.replaceState(null, '', '#compare-' + CMP.map(x => x || 0).join('-')); compare() } }))) });
  $$('[data-ck]').forEach(b => b.addEventListener('click', () => { CMPK = b.dataset.ck; compare() }));
  $('#cmpCopy')?.addEventListener('click', async () => { const u = pageUrl('#compare-' + CMP.join('-')); try { await navigator.clipboard.writeText(u); toast('הקישור הועתק') } catch (e) { prompt('העתיקו את הקישור:', u) } });
  $('#cmpSwap')?.addEventListener('click', () => { CMP.reverse(); window.history.replaceState(null, '', '#compare-' + CMP.join('-')); compare() });
}

// ======================================================================================
// COMMITTEES
// ======================================================================================
const compBar = ids => { const c = {}; ids.forEach(id => { const f = NM[id]?.faction || BY[id]?.k[KN()]?.faction || '?'; c[f] = (c[f] || 0) + 1 }); return `<div class="comp" aria-hidden="true">${Object.entries(c).sort((a, b) => b[1] - a[1]).map(([f, n]) => `<i style="flex:${n};background:${esc(fcol(f))}" title="${esc(f)} ${n}"></i>`).join('')}</div>` };
const httpsU = u => u ? String(u).replace(/^http:\/\//, 'https://') : null;
const dtt = s => { if (!s) return ''; const d = new Date(s); return d.toLocaleDateString('he-IL', { weekday: 'long', day: 'numeric', month: 'long' }) + ' · ' + s.slice(11, 16) };
const cancelled = x => !!x.off || (!!x.status && x.status !== 'פעילה');
const billUrl = id => `https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawBill.aspx?t=lawsuggestionssearch&lawitemid=${encodeURIComponent(id)}`;
// a long list, a part at a time: H are its rows as HTML, and rest the rows that are still on the server.
// Long lists come a page at a time, with the numbers of the pages under them: nothing on the site opens into a scroll.
// The page is kept, so that going back finds the list as it was left; a link that leads to it anew starts at the first.
const OPENED = {}, LISTS = new Map(); let LID = 0;
const keep = (key, at) => { if (key) OPENED[key] = { at, v: parseHash().v } }, kept = key => OPENED[key]?.at || 0;
document.addEventListener('click', e => { const a = e.target.closest?.('a[href*="#"]'); if (!a || a.target === '_blank') return; via(); LEFT[location.hash] = scrollY; const { v } = parseHash(a.hash); for (const k in OPENED) if (OPENED[k].v === v) delete OPENED[k] }, true);
// the first page, the last, and the ones beside the page that is open
const pageNav = (at, of) => {
  if (of < 2) return '';
  const N = [...Array(of).keys()].filter(i => !i || i === of - 1 || Math.abs(i - at) < 2 || of < 7 || at < 3 && i < 4 || at > of - 4 && i > of - 5);
  const b = (i, t, more) => `<button type="button" data-pg="${i}"${more}>${t}</button>`;
  return b(at - 1, '→<span> הקודם</span>', ` aria-label="לעמוד הקודם"${at ? '' : ' disabled'}`) + N.map((i, j) => (j && i - N[j - 1] > 1 ? '<i aria-hidden="true">…</i>' : '') + b(i, i + 1, ` aria-label="עמוד ${i + 1} מתוך ${of}"${i === at ? ' aria-current="page"' : ''}`)).join('') + b(at + 1, '<span>הבא </span>←', ` aria-label="לעמוד הבא"${at < of - 1 ? '' : ' disabled'}`);
};
const navHTML = (at, of) => `<nav class="pgs" aria-label="עמודים ברשימה">${pageNav(at, of)}</nav>`;
// another page starts at its top, and the keyboard goes on from there
const toTop = el => { const f = el.firstElementChild, r = el.getBoundingClientRect(); if (f) { if (!f.matches('a')) f.tabIndex = -1; f.focus({ preventScroll: true }) } if (r.top < 70 || r.top > innerHeight * .6) el.scrollIntoView({ block: 'start' }) };
// a list as a part of a longer text: the rows H, n at a time, in a <tag class=cls>
function paged(H, n, tag, cls, key) {
  const open = `<${tag}${cls ? ` class="${cls}"` : ''}>`; if (H.length <= n + 1) return `${open}${H.join('')}</${tag}>`;
  const id = ++LID, of = Math.ceil(H.length / n), at = Math.min(kept(key), of - 1); LISTS.set(id, { H, n, key });
  if (LISTS.size > 200) for (const k of LISTS.keys()) if (k < id - 100 && !$(`[data-pl="${k}"]`)) LISTS.delete(k);
  return `<div class="pgl" data-pl="${id}">${open}${H.slice(at * n, at * n + n).join('')}</${tag}>${navHTML(at, of)}</div>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest?.('.pgl > .pgs > [data-pg]'); if (!b) return; const nav = b.parentElement, el = nav.previousElementSibling, { H, n, key } = LISTS.get(+nav.parentElement.dataset.pl), at = +b.dataset.pg;
  el.innerHTML = H.slice(at * n, at * n + n).join(''); nav.innerHTML = pageNav(at, Math.ceil(H.length / n)); keep(key, at); toTop(el);
});
// a list in a place of its own. rest: { n, load } rows that are fetched only when a page needs them; done: after each page
function pager(el, H, { n, key, rest, done }) {
  if (el.nextElementSibling?.matches('.pgs')) el.nextElementSibling.remove();
  el.insertAdjacentHTML('afterend', navHTML(0, 1)); const nav = el.nextElementSibling, of = () => Math.ceil((H.length + (rest?.n || 0)) / n);
  const show = async (at, press) => {
    at = Math.max(0, Math.min(at, of() - 1));
    if (rest && at * n + n > H.length) {
      nav.innerHTML = '<span class="pgw">טוען…</span>';
      try { H = H.concat(await rest.load()); rest = null } catch (e) { nav.innerHTML = `<button type="button" data-pg="${at}">לא נטען. לנסות שוב</button>`; return }
    }
    el.innerHTML = H.slice(at * n, at * n + n).join(''); nav.innerHTML = pageNav(at, of()); nav.hidden = of() < 2; keep(key, at); if (press) toTop(el); done?.(at);
  };
  nav.addEventListener('click', e => { const b = e.target.closest('[data-pg]'); if (b) show(+b.dataset.pg, true) });
  // what is known already is on the screen at once, whatever page is being fetched
  el.innerHTML = H.slice(0, n).join(''); show(kept(key));
}
const putSched = c => {
  const S = c.sessions || [];
  const now = nowIL(), over = x => x.end ? x.end <= now : x.start < now.slice(0, 11) + '00:00' || x.start.slice(0, 10) === now.slice(0, 10) && (new Date(now) - new Date(x.start)) > 72e5;
  const up = S.filter(x => !over(x)).sort((a, b) => a.start.localeCompare(b.start)), past = S.filter(over), held = past.filter(x => !cancelled(x)).length, next = up.filter(x => !cancelled(x)).length;
  const row = x => `<li data-sid="${x.id}" class="ses${over(x) ? '' : ' up'}${cancelled(x) ? ' off' : ''}"><div class="when"><b>${esc(dt(x.start))}</b><span>${esc(x.start.slice(11, 16))}</span></div><div class="what">${x.topics.length ? x.topics.map(t => `<div>${esc(t)}</div>`).join('') : '<div style="color:var(--mute)">ללא נושא מפורסם</div>'}<small>${esc(x.room || '')}${x.type && x.type !== 'פתוחה' ? ' · ישיבה ' + esc(x.type) : ''}${cancelled(x) ? ` · <b class="offb">${esc(x.off || x.status)}</b>` : x.start <= now && !over(x) ? ' · <b class="nowb">עכשיו</b>' : ''}</small></div>${safeUrl(httpsU(x.url)) ? `<a href="${esc(httpsU(x.url))}" rel="noopener" target="_blank" aria-label="לישיבה באתר הכנסת" title="לישיבה באתר הכנסת">↗</a>` : ''}</li>`;
  const box = $('#cmtBody .schedbox'); if (!box) return;
  const O = c.older, L = S.length || O ? `<h3>לוח הישיבות <small>${held + (O?.held || 0)} ישיבות התקיימו בכנסת ה-${NOW.knesset} · ${next} מתוכננות</small></h3>${up.length ? '<h4 class="sh4">ישיבות קרובות</h4><ul class="sched"></ul>' : ''}${past.length || O ? '<h4 class="sh4">ישיבות שהתקיימו</h4><ul class="sched"></ul>' : ''}` : '<h3>לוח הישיבות</h3><p class="sub" style="margin:0">עדיין לא התקיימו או נקבעו ישיבות.</p>';
  box.innerHTML = L; const U = $$('.sched', box), told = () => extra().then(X => X.deco($('#cmtBody'))).catch(() => { });
  if (up.length) pager(U[0], up.map(row), { n: 5, key: `up${c.id}` });
  // the earlier ones are in a file of their own, fetched when asked for
  if (past.length || O) pager(U[U.length - 1], past.map(row), { n: 6, key: `past${c.id}`, done: told,
    rest: O && { n: O.n, load: () => getData(`d/c/${c.id}.json`, 2, { cache: 'no-cache' }).then(R => R.filter(x => !S.some(y => y.id === x.id)).map(row)) } });
};
const SCHED = '<div class="box schedbox" style="margin-top:22px"></div>';
// an earlier Knesset's committees: everyone who sat on them during the term, and how often each came
function pastCommitteesView() {
  const k = KN(), L = D.pastCommittees?.[k] || [];
  const H = L.map(c => { const ch = c.chair.map(id => BY[id]).filter(Boolean);
    return `<a class="ccard" href="#committee-${c.id}"><div class="meta">ועדה · הכנסת ה-${k}</div><h3>${esc(c.name)}</h3>${ch.length ? `<div style="display:flex;gap:10px;align-items:center">${av(ch[0], 'sm')}<span class="meta">${ch.length > 1 ? 'יושבי ראש' : 'יו"ר'}: <b style="color:var(--ink)">${esc(ch.map(x => x.name).join(', '))}</b></span></div>` : ''}<div class="meta">${fmt(c.sessions, 0)} ישיבות · ${c.members.length} חברים לאורך הכנסת</div>${compBar(c.members)}</a>` });
  pager($('#cgrid'), H, { n: 12, key: `cmt${KN()}` }); if (!H.length) $('#cgrid').innerHTML = '<p class="sub">אין נתונים על הוועדות של הכנסת הזאת.</p>';
}
function pastCommitteePage(id) {
  const k = KN(), c = (D.pastCommittees?.[k] || []).find(x => String(x.id) === String(id)); if (!c) { $('#cmtBody').innerHTML = '<p>הוועדה לא נמצאה.</p>'; return }
  document.title = `${c.name} · ${SITE.name}`;
  const att = id => c.att?.[id] ?? 0; const ms = c.members.filter(id => BY[id]).sort((a, b) => c.chair.includes(b) - c.chair.includes(a) || att(b) - att(a));
  $('#cmtBody').innerHTML = `<a class="back" href="#committees">→ כל הוועדות</a><p class="kick" style="color:var(--gold3,#8f6f2f)">ארכיון · הכנסת ה-${k}</p><h1 style="font-size:clamp(30px,4.4vw,50px)">${esc(c.name)}</h1><p class="sub" style="margin:10px 0 18px">${fmt(c.sessions, 0)} ישיבות בכנסת ה-${k} · ${c.members.length} חברי כנסת היו חברים בה לאורך הכנסת. ליד כל אחד: בכמה מהישיבות ${'נכח'}, לפי רשימת הנוכחים בפרוטוקולים.</p>
  ${compBar(c.members)}
  <div class="mgrid" style="margin-top:20px"></div>`;
  pager($('#cmtBody .mgrid'), ms.map(id => mcard(BY[id], k, `${c.chair.includes(id) ? '<b style="display:inline;color:var(--blue)">יו"ר הוועדה</b> · ' : ''}${fmt(att(id), 0)} ישיבות${c.sessions ? ` (${fmt(att(id) / c.sessions * 100, 0)}%)` : ''}`)), { n: 24, key: `sat${id}` });
}
function committeesView() {
  $('#cmtDay').hidden = ARCH();
  if (ARCH()) return pastCommitteesView();
  extra().then(X => X.day($('#cmtDay'), 'cm')).catch(() => { });
  const L = NOW.committees || []; const now = nowIL(); const nextOf = c => (c.sessions || []).filter(x => x.start >= now && !cancelled(x)).sort((a, b) => a.start.localeCompare(b.start))[0];
  const H = L.map(c => { const ch = c.chair.map(id => BY[id]).filter(Boolean); const co = c.members.filter(id => NM[id]?.coalition === true).length; const nx = nextOf(c); const last = (c.sessions || []).find(x => x.start < now && !cancelled(x));
    return `<a class="ccard" href="#committee-${c.id}"><div class="meta">${esc(c.type || 'ועדה')}${c.current === false ? ` · סיימה את עבודתה${c.to ? ` ב-${dt(c.to)}` : ''}` : ''}</div><h3>${esc(c.name)}</h3>${ch.length ? `<div style="display:flex;gap:10px;align-items:center">${av(ch[0], 'sm')}<span class="meta">יו"ר: <b style="color:var(--ink)">${esc(ch.map(x => x.name).join(', '))}</b></span></div>` : noChair(c)}<div class="meta">${c.members.length ? `${c.members.length} חברים · ${co} מהקואליציה` : c.current === false ? '' : 'ההרכב טרם פורסם'}</div>${c.members.length ? compBar(c.members) : ''}${nx ? `<div class="meta" style="color:var(--blue);font-weight:600">הישיבה הבאה: ${esc(dtt(nx.start))}${nx.topics[0] ? ' – ' + esc(nx.topics[0].slice(0, 70)) : ''}</div>` : last ? `<div class="meta">ישיבה אחרונה: ${esc(dt(last.start))}${last.topics[0] ? ' – ' + esc(last.topics[0].slice(0, 70)) : ''}</div>` : ''}</a>` });
  pager($('#cgrid'), H, { n: 12, key: `cmt${KN()}` }); if (!H.length) $('#cgrid').innerHTML = '<p class="sub">אין עדיין ועדות.</p>';
}
// no chair today: who was the last one, or that none was chosen yet
const noChair = c => { const p = c.was && BY[c.was.pid]; return p ? `<div style="display:flex;gap:10px;align-items:center;margin:10px 0">${av(p, 'sm')}<span class="meta">יו"ר עד ${dt(c.was.to)}: <b style="color:var(--ink)">${esc(p.name)}</b></span></div>` : c.current === false ? '' : '<div class="meta">עוד לא נבחר יו"ר</div>' };
// its last sessions that have a summary; extra.js fills one when it is opened
const lastTold = c => { const L = c.told || [];
  return L.length ? `<section class="told"><h3>${L.length > 1 ? 'הסיכומים האחרונים שפורסמו' : 'הסיכום האחרון שפורסם'}</h3>${L.map(x => `<details class="smyd"><summary><time>${esc(dt(x.start))}</time><span>${esc(x.topics[0] || 'ללא נושא מפורסם')}${x.topics.length > 1 ? ` <small>ועוד ${x.topics.length - 1}</small>` : ''}</span></summary><div class="smy" data-sum="${x.id}"><p class="smy-n">טוען…</p></div></details>`).join('')}</section>` : '' };
function committeePage(id) {
  if (ARCH()) return pastCommitteePage(id);
  const c = (NOW.committees || []).find(x => String(x.id) === String(id)); if (!c) { $('#cmtBody').innerHTML = '<p>הוועדה לא נמצאה.</p>'; return }
  document.title = `${c.name} · ${SITE.name}`;
  if (!c.members.length) { $('#cmtBody').innerHTML = `<a class="back" href="#committees">→ כל הוועדות</a><h1 style="font-size:clamp(30px,4.4vw,50px)">${esc(c.name)}</h1><p class="sub">${esc(c.type || '')} · ${c.current === false ? `סיימה את עבודתה${c.to ? ` ב-${dt(c.to)}` : ''}` : 'ההרכב של הוועדה עוד לא פורסם במאגר הכנסת.'}</p>${noChair(c)}${lastTold(c)}${SCHED}`; putSched(c); return }
  const chair = c.chair[0]; const rest = c.members.filter(x => x !== chair).sort((a, b) => { const fa = NM[a]?.faction || '', fb = NM[b]?.faction || ''; return (NM[b]?.coalition === true) - (NM[a]?.coalition === true) || fa.localeCompare(fb, 'he') });
  const n = rest.length, top = Math.ceil(n / 2), bot = n - top, TL = 190, TR = 810, ty = 150, th = 110; const sx = (i, k) => TR - ((i + .5) * (TR - TL) / k);
  const all = [...rest.slice(0, top).map((pid, i) => ({ pid, x: sx(i, top), y: ty - 42, ly: ty - 80 })), ...rest.slice(top).map((pid, i) => ({ pid, x: sx(i, bot), y: ty + th + 42, ly: ty + th + 86 }))]; if (chair) all.push({ pid: chair, x: TR + 62, y: ty + th / 2, ly: ty + th / 2 + 52, chair: true });
  const last = pid => { const w = (BY[pid]?.name || '').split(' '); return w[w.length - 1] };
  let h = `<rect x="${TL}" y="${ty}" width="${TR - TL}" height="${th}" rx="${th / 2}" fill="#b4825a" stroke="#8a5d39" stroke-width="2"/><text x="${(TL + TR) / 2}" y="${ty + th / 2 + 5}" text-anchor="middle" font-weight="800" font-size="14" fill="#2b1f14">${esc(c.name.length > 50 ? c.name.slice(0, 48) + '…' : c.name)}</text>`;
  h += all.map(s => { const r = s.chair ? 30 : 25, col = fcol(NM[s.pid]?.faction), ph = face(s.pid); return `<g class="cs" data-pid="${s.pid}" tabindex="0" role="button" aria-label="${esc(BY[s.pid]?.name)}"><g class="phc"><circle cx="${s.x}" cy="${s.y}" r="${r}" fill="${esc(col)}"/>${ph ? `<image href="${ph}" x="${s.x - r}" y="${s.y - r}" width="${2 * r}" height="${2 * r}" clip-path="url(#cc)" preserveAspectRatio="xMidYMid slice"/>` : `<text x="${s.x}" y="${s.y + 5}" text-anchor="middle" fill="#fff" font-weight="800" font-size="14">${esc(initials(BY[s.pid]?.name))}</text>`}<circle cx="${s.x}" cy="${s.y}" r="${r}" fill="none" stroke="${s.chair ? '#c9a45c' : esc(col)}" stroke-width="${s.chair ? 4 : 3}"/></g><text x="${s.x}" y="${s.ly}" text-anchor="middle" font-weight="600" font-size="12.5" fill="#0c1a2a">${esc(last(s.pid))}</text>${s.chair ? `<text x="${s.x}" y="${s.ly + 17}" text-anchor="middle" font-weight="800" font-size="12" fill="#8f6f2f">יו"ר</text>` : ''}</g>` }).join('');
  const co = c.members.filter(id => NM[id]?.coalition === true).length;
  $('#cmtBody').innerHTML = `<a class="back" href="#committees">→ כל הוועדות</a><h1 style="font-size:clamp(30px,4.4vw,50px)">${esc(c.name)}</h1><p class="sub" style="margin:10px 0 0">${esc(c.type || '')} · ${c.members.length} חברים · ${co} מהקואליציה · ${c.members.length - co} מהאופוזיציה</p>${chair ? '' : noChair(c)}
  <div class="croom" id="croom"><svg viewBox="0 0 1000 ${ty + th + 110}" role="img" aria-label="שולחן ${esc(c.name)}">${h}</svg><div class="pop" id="rpop"></div></div>
  ${compBar(c.members)}<div class="chips" style="margin:12px 0 24px">${[...new Set(c.members.map(id => NM[id]?.faction))].map(f => `<span class="chip"><i style="background:${esc(fcol(f))}"></i>${esc(f)} ${c.members.filter(id => NM[id]?.faction === f).length}</span>`).join('')}</div>${lastTold(c)}
  <div class="mgrid">${[chair, ...rest].filter(id => id && BY[id]).map(id => mcard(BY[id], '26', id === chair ? '<b style="display:inline;color:var(--blue)">יו"ר הוועדה</b> · ' + esc(NM[id]?.faction || '') : '')).join('')}</div>${SCHED}`; putSched(c);
  popper($('#croom'), $('#rpop'), '.cs');
}

// ======================================================================================
// PRESS / DATA / EMBED
// ======================================================================================
const csv = rows => '\ufeff' + rows.map(r => r.map(v => { let s = String(v ?? ''); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && isNaN(s)) s = "'" + s; return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }).join(',')).join('\n');
const download = (name, text, type = 'text/csv;charset=utf-8') => { const u = URL.createObjectURL(new Blob([text], { type })); const a = document.createElement('a'); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 2000) };
const DL = {
  mks: () => download(`knesset-members-${D.generated}.csv`, csv([['מזהה כנסת', 'שם', 'סיעה', 'קואליציה/אופוזיציה', 'מקום במליאה', 'תפקיד', 'ציון כנסת 25', 'מקום', 'מתוך', 'השתתפות בהצבעות כנסת 25 %', 'הצעות חוק כנסת 25', 'חוקים כנסת 25', 'שאילתות כנסת 25', 'השתתפות בהצבעות כנסת 26 %', 'הצעות חוק כנסת 26', 'דוא"ל', 'טלפון'], ...P.filter(p => NM[p.id]).map(p => { const m = NM[p.id], a = p.k['25'], b = p.k['26']; return [p.id, p.name, m.faction, sideLabel(m), seatText(m), roleLine(p), a?.score ?? '', a?.rank ?? '', a?.of ?? '', a?.voteRate ?? '', a?.bills.init ?? '', a?.bills.law ?? '', a?.queries.n ?? '', b?.voteRate ?? '', b?.bills.init ?? '', p.contact?.email || '', p.contact?.phone || ''] })])),
  k25: () => download(`knesset-25-${D.generated}.csv`, csv([['מזהה כנסת', 'שם', 'סיעה', 'מסלול', 'ציון', 'מקום', 'מתוך', 'ימי כהונה', 'השתתפות בהצבעות %', 'הצבעות', 'מתוך הצבעות', 'הצעות חוק', 'טרומית', 'ראשונה', 'חוקים', 'שאילתות', 'הצעות לסדר', 'ועדות'], ...P.filter(p => p.k['25']).map(p => { const x = p.k['25']; return [p.id, p.name, x.faction, x.track, x.score ?? '', x.rank ?? '', x.of ?? '', x.mkDays, x.voteRate ?? '', x.votesIn, x.votesHeld, x.bills.init, x.bills.prelim, x.bills.first, x.bills.law, x.queries.n, x.motions.n, x.committees.length] })])),
  exp: async () => { await loadSpent(); download(`knesset-expenses-${D.generated}.csv`, csv([['מזהה כנסת', 'שם', 'תקופה', 'סה"כ ₪', 'רכישות', 'מקום', 'מתוך'], ...P.flatMap(p => (p.expenses || []).map(e => [p.id, p.name, e.period, e.total, e.n ?? '', e.rank ?? '', e.of ?? '']))])) },
  lob: async () => { const X = await lobby(); await X.load(); download(`lobbyists-${D.generated}.csv`, csv([['מספר באתר הכנסת', 'שם', 'חברה', 'חבר בגוף בוחר של', 'לקוח'], ...X.rows().flatMap(x => x.c.map(c => [x.id, x.n, x.f || 'עצמאי', x.party || '', c]))])) },
  lobs: async () => { const X = await lobby(); await X.load(); download(`lobbyists-sessions-${D.generated}.csv`, csv([['ישיבה', 'כנסת', 'תאריך', 'ועדה', 'נושא', 'שם ברשימת השדלנים', 'שם בפרוטוקול', 'תפקיד בפרוטוקול', 'איך זוהה', 'לקוח', 'מילים', 'פרוטוקול'], ...X.all().flatMap(s => s.lob.map(a => [s.id, s.k, s.d.slice(0, 10), s.cn, s.t.map(t => t[0]).join(' | '), a.id ? X.name(a) : '', a.n, a.r || '', X.why(a), a.c || '', a.w ?? '', s.doc]))])) },
  gov: () => download(`government-${D.generated}.csv`, csv([['מזהה כנסת', 'שם', 'תפקידים', 'סיעה', 'חבר/ת כנסת', 'מאז', 'טלפון לשכה'], ...GOV.map(g => [g.pid, g.name, (g.titles || [g.roles]).join(' · '), g.faction || '', g.isMk ? 'כן' : 'לא', g.since, (D.government || []).find(x => x.pid === g.pid)?.phone || ''])])),
};
function pressPage(pid) {
  $('#dlSub').textContent = `כל הנתונים עודכנו ב-${dt(D.generated)}. הקבצים בעברית ונפתחים ישירות באקסל.`;
  $('#dl').innerHTML = [['mks', 'CSV', 'חברי הכנסת המכהנים', 'סיעה, מושב, תפקיד, ציונים ופרטי קשר'], ['k25', 'CSV', 'הכנסת ה-25: כל המדדים', 'ציון, הצבעות, חקיקה ופיקוח לכל חבר כנסת'], ['exp', 'CSV', 'הוצאות לשכה', 'כל התקופות שהכנסת פרסמה'], ['gov', 'CSV', 'חברי הממשלה', 'תפקידים, סיעה וטלפון לשכה'], ['lob', 'CSV', 'שדלנים ולקוחות', 'מי רשום כשדלן, באיזו חברה ובשם מי'], ['lobs', 'CSV', 'שדלנים בוועדות', 'כל הופעה שזוהתה, ואיך זוהתה']].map(([k, ic, b, s]) => `<button type="button" data-dl="${k}"><span class="ic">${ic}</span><span><b>${b}</b><small>${s}</small></span></button>`).join('') + `<a href="data.json" download><span class="ic">JSON</span><span><b>כל הנתונים</b><small>הקובץ המלא שהאתר בנוי ממנו (${fmt(P.length, 0)} אנשים)</small></span></a>`;
  $$('#dl [data-dl]').forEach(b => b.onclick = async () => { b.classList.add('pend'); try { if (!MORE) await loadMore(); await DL[b.dataset.dl]() } catch (e) { toast('ההורדה לא הצליחה, נסו שוב') } b.classList.remove('pend') });
  $('#cite').innerHTML = `<b>${SITE.name}</b>, לפי נתוני הכנסת הרשמיים, עודכן ב-${dt(D.generated)}. <span class="sub">מומלץ לצרף קישור לדף של חבר הכנסת באתר, כדי שהקוראים יוכלו לבדוק בעצמם.</span>`;
  $('#partnerBox').innerHTML = `<ul style="margin:0;padding-inline-start:20px;display:grid;gap:6px"><li><b>שיתוף נתונים:</b> גישה לנתונים הגולמיים ולסקריפטים שבונים אותם.</li><li><b>תחקירים משותפים:</b> הצלבת הנתונים עם מאגרים של ארגונים וכלי תקשורת.</li><li><b>מדדים חדשים:</b> הצעות למדדים נוספים שכדאי למדוד.</li><li><b>תיקונים:</b> מצאתם טעות? נתקן ונפרסם את התיקון.</li></ul>${SITE.contact ? `<p style="margin:16px 0 0"><a class="btn dark" href="mailto:${esc(SITE.contact)}">${IC.email}${esc(SITE.contact)}</a></p>` : ''}`;
  const setEmb = id => { const p = BY[id]; if (!p) return; const u = pageUrl('#embed-' + id); $('#embCode').textContent = `<iframe src="${u}" title="${p.name} – ${SITE.name}" width="420" height="330" style="border:0;max-width:100%" loading="lazy"></iframe>`; $('#embPrev').src = location.pathname + '#embed-' + id; $('#embPick').placeholder = p.name };
  if (!$('#embPick').dataset.done) { $('#embPick').dataset.done = 1; suggest($('#embPick'), $('#embSugg'), q => P.filter(p => p.name.includes(q)).slice(0, 7).map(p => ({ html: `${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))}</small></span>`, act: () => setEmb(p.id) }))); $('#embCopy').onclick = async () => { try { await navigator.clipboard.writeText($('#embCode').textContent); toast('הקוד הועתק') } catch (e) { } } }
  const first = pid && BY[pid] ? pid : (bestScore(BY[GOV[0]?.pid] || {}) ? GOV[0].pid : P.find(p => NM[p.id])?.id); setEmb(first);
  if (pid) setTimeout(() => $('#embPick').scrollIntoView({ behavior: 'smooth', block: 'center' }), 100);
}
function embed(id) {
  document.body.classList.add('embed'); const p = BY[id]; if (!p) { $('#embBody').textContent = 'לא נמצא'; return }
  const b = bestScore(p), x = b ? p.k[b.k] : p.k[latestK(p)], c = pcol(p), pt = portrait(p.id);
  $('#embBody').innerHTML = `<div class="ecard"><div class="eh" style="--c:${esc(c)}"><div class="im">${pt ? `<img src="${pt}" alt="">` : ''}</div><div class="tx"><h2>${esc(p.name)}</h2><small>${esc(curFaction(p))}</small><small style="color:#e9cf94;font-weight:600">${esc(roleLine(p).split(' · ')[0] || '')}</small><div style="margin-top:10px;display:flex;align-items:center;gap:10px;color:#fff">${ring(b?.s ?? null)}<small>${b ? `ציון פעילות · הכנסת ה-${b.k}<br><b style="color:#fff">מקום ${x.rank} מתוך ${x.of}</b>` : 'חדש/ה בכנסת'}</small></div></div></div>
  <div class="es"><div><b class="num">${x?.voteRate != null ? fmt(x.voteRate, 0) + '%' : '—'}</b><span>השתתפות בהצבעות</span></div><div><b class="num">${fmt(x?.bills.init, 0)}</b><span>הצעות חוק</span></div><div><b class="num">${fmt(x?.bills.law, 0)}</b><span>חוקים</span></div></div>
  <div class="ef"><span>לפי נתוני הכנסת · ${dt(D.generated)}</span><a href="${esc(pageUrl('#mk-' + p.id))}" target="_blank" rel="noopener">${SITE.name} ←</a></div></div>`;
  $('.ring', $('#embBody')).style.color = '#fff';
}

// ======================================================================================
// METHOD, PALETTE, ANIMATION, ROUTER
// ======================================================================================
function method() { const wt = W => Object.entries(W).map(([pn, pl]) => `<div class="pm"><div class="pmh"><b>${PILL[pn][0]}</b><span class="num">${pl.w}%</span></div><div class="pmb"><i style="width:${pl.w}%"></i></div><ul>${Object.entries(pl.parts).map(([m, w]) => `<li><span>${esc(ML[m])}</span><small>${w}% מהתחום</small></li>`).join('')}</ul></div>`).join(''); $('#wMk').innerHTML = wt(D.weights.mk); $('#wMin').innerHTML = wt(D.weights.minister); $('#mAtt').textContent = D.attendance.sessions ? `עד היום נסרקו ${fmt(D.attendance.sessions, 0)} פרוטוקולים.` : ''; $('#mPres').textContent = D.presence.days ? `עד היום נמדדו ${D.presence.days} ימים מלאים, מ-${dt(D.presence.since)} עד ${dt(D.presence.to)}.` : 'עדיין אין ימים שנמדדו במלואם, ולכן הרכיב אינו בציון.' }

function palette() {
  if ($('.palette')) return; const md = document.createElement('div'); md.className = 'modal palette';
  md.innerHTML = `<div class="mb" role="dialog" aria-modal="true" aria-label="חיפוש"><input type="search" placeholder="חפשו חבר כנסת, שר, מפלגה או ועדה…" aria-label="חיפוש" autocomplete="off"><div class="res"></div><div class="hint">↑↓ לבחירה · Enter לפתיחה · Esc לסגירה</div></div>`;
  document.body.append(md); const inp = $('input', md), res = $('.res', md); let items = [], idx = 0;
  const pages = [['דף הבית', '#home'], ['הכנסת: המליאה', '#plenum'], ['הממשלה', '#government'], ['חברי הכנסת', '#mks'], ['הסיעות', '#parties'], ['דירוגים', '#rankings'], ['השוואה', '#compare'], ['תובנות', '#insights'], ['שדלנות: מי מייצג את מי', '#lobbyists'], ['ועדות', '#committees'], ['לו"ז הכנסת: היום והשבוע', '#schedule'], ['לעיתונאים', '#press'], ['איך מודדים', '#method']];
  const draw = () => { const q = inp.value.trim(); items = [];
    if (!q) items = pages.map(([l, h]) => ({ h, html: `<span class="av sm" style="--c:var(--n6)">↵</span><span><b>${l}</b></span>` }));
    else { P.filter(p => p.name.includes(q)).slice(0, 8).forEach(p => items.push({ h: '#mk-' + p.id, html: `${av(p, 'sm')}<span><b>${esc(p.name)}</b><small>${esc(curFaction(p))}${NM[p.id] ? ' · מכהן/ת' : ''}${roleLine(p) ? ' · ' + esc(roleLine(p).split(' · ')[0]) : ''}</small></span>` }));
      [...P26(), ...PARTY.filter(p => p.k !== NOW.knesset)].filter(p => p.name.includes(q)).slice(0, 4).forEach(p => items.push({ h: '#party-' + encodeURIComponent(p.k + '-' + p.name), html: `${plogo(p.name, 'sm')}<span><b>${esc(p.name)}</b><small>מפלגה · הכנסת ה-${p.k}</small></span>` }));
      (NOW.committees || []).filter(c => c.name.includes(q)).slice(0, 4).forEach(c => items.push({ h: '#committee-' + c.id, html: `<span class="av sm" style="--c:var(--gold3)">ו</span><span><b>${esc(c.name)}</b><small>ועדה</small></span>` }));
      pages.filter(([l]) => l.includes(q)).forEach(([l, h]) => items.push({ h, html: `<span class="av sm" style="--c:var(--n6)">↵</span><span><b>${l}</b></span>` })) }
    idx = Math.min(idx, Math.max(0, items.length - 1)); res.innerHTML = items.map((it, i) => `<a href="${it.h}" class="${i === idx ? 'on' : ''}">${it.html}</a>`).join('') || '<p class="hint">לא נמצא</p>' };
  const close = () => md.remove();
  inp.addEventListener('input', () => { idx = 0; draw() }); inp.addEventListener('keydown', e => { if (e.key === 'ArrowDown') { idx = Math.min(items.length - 1, idx + 1); draw(); e.preventDefault() } else if (e.key === 'ArrowUp') { idx = Math.max(0, idx - 1); draw(); e.preventDefault() } else if (e.key === 'Enter' && items[idx]) { close(); go(items[idx].h) } else if (e.key === 'Escape') close() });
  md.addEventListener('click', e => { if (e.target === md) close(); if (e.target.closest('a')) close() }); draw(); inp.focus();
}
document.addEventListener('keydown', e => { if ((e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) { e.preventDefault(); palette() } });
$('#openPalette').addEventListener('click', palette);

// reveal-on-scroll, count-ups and bar growth
const io = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(en => { if (!en.isIntersecting) return; const el = en.target; io.unobserve(el); el.classList.add('vis'); grow(el) }), { rootMargin: '0px 0px -8% 0px' }) : null;
const grow1 = el => {
  if (el.dataset.w != null) { requestAnimationFrame(() => requestAnimationFrame(() => el.style.width = el.dataset.w + '%')); return }
  if (el.dataset.count == null || el.dataset.done) return; el.dataset.done = 1;
  const to = +el.dataset.count, t0 = performance.now(), d = 1400; const step = t => { const k = Math.min(1, (t - t0) / d), e = 1 - Math.pow(1 - k, 3); el.textContent = nf(0).format(Math.round(to * e)); if (k < 1) requestAnimationFrame(step) }; requestAnimationFrame(step);
};
function grow(root) { $$('[data-w],[data-count]', root).forEach(grow1) }
// .rv blocks fade in (and fill their bars) when scrolled into view; everything else fills at once
function animate(root) { if (!root) return; $$('.rv:not(.vis)', root).forEach(el => io ? io.observe(el) : (el.classList.add('vis'), grow(el))); $$('[data-w],[data-count]', root).forEach(el => { if (!el.closest('.rv:not(.vis)')) grow1(el) }) }

let homeDone = false, plenDone = false;
function menuSheet() {
  if ($('.menusheet')) return; const md = document.createElement('div'); md.className = 'modal menusheet';
  md.innerHTML = `<div class="mb" role="dialog" aria-modal="true" aria-label="תפריט"><button class="close" type="button" aria-label="סגירה">✕</button><h3>לאן?</h3><div class="mlinks">${[['#home', 'דף הבית'], ['#plenum', 'הכנסת'], ['#government', 'הממשלה'], ['#mks', 'חברי הכנסת'], ['#parties', 'הסיעות'], ['#rankings', 'דירוגים'], ['#committees', 'ועדות'], ['#schedule', 'לו"ז'], ['#insights', 'תובנות'], ['#lobbyists', 'שדלנות'], ['#compare', 'השוואה'], ['#press', 'לעיתונאים ולארגונים'], ['#method', 'איך מודדים']].map(([h, l]) => `<a href="${h}">${l}</a>`).join('')}</div><button class="btn dark" type="button" data-s>חיפוש</button></div>`;
  document.body.append(md); const close = () => md.remove();
  md.addEventListener('click', e => { if (e.target === md || e.target.closest('.close') || e.target.closest('a')) close(); if (e.target.closest('[data-s]')) { close(); palette() } });
}
const parseHash = SHELL.parse;   // assets/shell.js, which runs before this file
// what a page needs beyond d/core.json: the rest of the data, or the details of the people on it
function needs({ era, v, arg }) {
  if (v === 'compare') return String(arg ?? '').split('-').map(Number).filter(id => BY[id] && !FULL.has(id)).map(id => () => loadPerson(id)).concat(MORE || !D || (era || KN()) === NOW.knesset ? [] : [loadMore]);
  if (MORE) return [];
  const k = era || (D ? KN() : null);
  if (D && k !== NOW.knesset && KS().includes(k)) return [loadMore];
  if (v === 'party' && D && !String(arg).startsWith(NOW.knesset + '-')) return [loadMore];
  if (v === 'mk' || v === 'embed') return BY[+arg] && !FULL.has(+arg) ? [() => loadPerson(+arg)] : [];
  return [];
}
let ASK = 0;
const waiting = SHELL.waiting;
function route() {
  const R = parseHash(), n = ++ASK, need = D ? needs(R) : [1];
  // another part of the page that is open
  if (D && !need.length && R.v === 'mk' && LASTV === 'mk' && MKP?.p.id === +R.arg && $('#mkTabs') && (!R.era || R.era === KN())) {
    if (ARCH() && !R.era) window.history.replaceState(null, '', `#k${KN()}/${location.hash.slice(1)}`);
    mkTab(R.tab, R.item); animate($('#mkBody')); return;
  }
  if (!need.length) {
    waiting(false);
    // the first page, and a change inside the page that is open, are drawn at once
    const swap = !!R.era && R.era !== KN();   // another Knesset: what the page still holds is the other one's
    if (LASTV !== R.v) STAY = null;
    if (LASTV == null || STAY != null || LASTV === R.v && !swap && !['mk', 'party', 'committee'].includes(R.v)) { draw(R); return }
    // another page: go there first and fill it a moment later. Building a page can take a second on a weak
    // phone, and until then the old one stayed on the screen as if the press had not been noticed
    document.body.classList.toggle('swap', swap); document.body.classList.add('drawing'); SHELL.clear(R.v); SHELL.show(R.v); if (!GOTO) window.scrollTo(0, 0);
    afterPaint(() => { if (n === ASK) draw(R) }); return;
  }
  SHELL.show(R.v); waiting(true, R.v); if (LASTV !== R.v || R.v === 'mk') window.scrollTo(0, 0);
  if (!D) return;   // load() comes back here
  Promise.all(need.map(f => f())).then(() => { if (n === ASK) route() }, e => { console.error(e); if (n === ASK) { waiting(false); loadFailed($('#v-' + R.v)) } });
}
// runs once the browser has shown what was changed until now (a hidden tab shows nothing, so there: right away)
function afterPaint(f) {
  if (document.hidden) { f(); return }
  let done = false; const run = () => { if (!done) { done = true; f() } };
  requestAnimationFrame(() => setTimeout(run)); setTimeout(run, 250);
}
function loadFailed(box) {
  $$('.loaderr').forEach(e => e.remove());
  const m = document.createElement('p'); m.className = 'loaderr'; m.innerHTML = 'לא הצלחנו לטעון את הנתונים. <a href="">לנסות שוב</a>'; $('a', m).addEventListener('click', e => { e.preventDefault(); location.reload() }); box.prepend(m);
}
function draw({ era, v, arg, tab, item }) {
  $$('.loaderr').forEach(e => e.remove()); document.body.classList.remove('drawing', 'swap');
  // #k25/rankings views the 25th Knesset; the era sticks until changed, and the address keeps showing it so links can be shared
  if (era) setEra(era); else if (ARCH()) window.history.replaceState(null, '', `#k${KN()}/${location.hash.slice(1) || 'home'}`);
  document.body.classList.toggle('embed', v === 'embed');
  SHELL.show(v);
  document.title = SITE.name + ' | מעקב עצמאי אחרי נבחרי ציבור';
  if (v === 'home' && !homeDone) { homeDone = true; gates(); homeSections(); fetchLive(); if (!ARCH()) extra().then(X => X.next()).then(t => { const e = $('#homeNext'); if (e && t) { e.innerHTML = t; e.parentElement.hidden = false } }).catch(() => { }) }
  if (v === 'plenum' && !plenDone) { plenDone = true; plenum(); if (!PLEN) initPlenumUI(); fetchLive() }
  if (v === 'plenum') extra().then(X => { X.day($('#sec-day'), 'pl'); X.next().then(t => { const e = $('#plenNext'); e.innerHTML = ARCH() ? '' : t; e.hidden = ARCH() || !t }) }).catch(() => { });
  if (v === 'plenum') { document.title = `${tab === 'parties' ? 'הסיעות' : tab === 'mks' ? 'חברי הכנסת' : 'הכנסת'} · ${SITE.name}`; if (!tab && LASTV !== 'plenum') { KTAB = 'parties'; $('#mq').value = '' } knessetBelow(tab) }
  if (v === 'government') governmentPage(); else if (ARCH() && GPH != null && GPH !== phasesOf().length - 1) useGovPhase();
  if (v === 'mk') { MKK = null; mkPage(+arg, tab, item) }
  if (v === 'party') partyPage(arg);
  if (v === 'rankings') rankings(arg || RK);
  if (v === 'compare') compare(arg ?? '');
  if (v === 'committees') { committeesView(); $('#cmtArch').hidden = !ARCH(); $('#cmtArch').innerHTML = ARCH() ? `הוועדות של הכנסת ה-${KN()}: כל מי שהיה חבר בהן לאורך הכנסת, ובכמה ישיבות נכח. <a href="#k${NOW.knesset}/committees">לוועדות של היום ←</a>` : '' }
  if (v === 'committee') { committeePage(arg);
    // the sessions as they are now, over the ones of this morning's data
    const c = !ARCH() && (NOW.committees || []).find(x => String(x.id) === String(arg)), was = c && JSON.stringify(c.sessions);
    if (c) extra().then(X => X.sessions(c)).then(s => { c.sessions = s; if (JSON.stringify(s) !== was) putSched(c); return extra() }).then(X => X.deco($('#cmtBody'))).catch(() => { }) }
  if (v === 'committee') { const n = ASK, k = KN(); lobby().then(X => X.committee(arg, k)).then(h => { if (h && n === ASK) $('#cmtBody').insertAdjacentHTML('beforeend', h) }).catch(() => { }) }
  if (v === 'schedule') { document.title = `הלו"ז של הכנסת · ${SITE.name}`; const n = ASK; extra().then(X => n === ASK && X.schedule($('#schBox'), arg)).catch(() => loadFailed($('#v-schedule .wrap'))) }
  if (v === 'insights') { $('#insH').textContent = `תובנות על הכנסת ה-${KN()}`; const n = ASK; extra().then(X => n === ASK && X.insights($('#insBody'), arg)).catch(() => loadFailed($('#v-insights .wrap'))) }
  if (v === 'lobbyists') { document.title = `שדלנות בכנסת · ${SITE.name}`; const n = ASK; lobby().then(X => n === ASK && X.page($('#lbBody'), arg)).then(t => { if (t && n === ASK) document.title = `${t} · ${SITE.name}` }).catch(() => loadFailed($('#v-lobbyists .wrap'))) }
  if (v === 'press') pressPage(+arg || null);
  if (v === 'method') method();
  if (v === 'embed') embed(+arg);
  if (GOTO && $('#' + GOTO) && !$('#' + GOTO).hidden) { const g = GOTO; requestAnimationFrame(() => $('#' + g).scrollIntoView({ block: 'start' })) }
  else if (v === 'plenum' && tab) requestAnimationFrame(() => $('#sec-list').scrollIntoView({ block: 'start' }));
  else if (v === 'mk' && tab) { if (!item) requestAnimationFrame(() => $('#mkTabs')?.scrollIntoView({ block: 'start' })) }
  else if (v !== 'plenum' || !PULSE) window.scrollTo(0, STAY ? scrollY + STAY.el.getBoundingClientRect().top - STAY.top : 0);
  animate($('#v-' + v)); LASTV = v; GOTO = null; STAY = null;
}
let GOTO = null;
document.addEventListener('click', e => { const a = e.target.closest('a[data-goto]'); if (a) GOTO = a.dataset.goto });
let LASTV = null;

// the data comes in parts (pipeline/split_data.py). Each address carries the version of its content
const FULL = new Set(); let MORE = false, MOREP = null; const PERS = {};
const getData = async (u, tries = 2, opt = {}) => {
  for (let i = 0; ; i++) try {
    // a copy a cache kept may be broken (a bad deploy once left one behind): the second time, past every cache
    const r = await fetch(i ? u + (u.includes('?') ? '&' : '?') + 'r=' + Date.now() : u, i ? { cache: 'reload' } : opt); if (!r.ok) throw new Error(u + ' ' + r.status); return await r.json();
  } catch (e) { if (i + 1 >= tries) throw e; console.warn('trying a fresh copy', e) }
};
const fill = (p, x) => { if (!p || !x) return; if (x.expenses) p.expenses = x.expenses; if (x.govRole) p.govRole = x.govRole; if (x.ins) p.ins = x.ins; if (x.ord) p.ord = x.ord; for (const [k, o] of Object.entries(x.k || {})) if (p.k[k]) Object.assign(p.k[k], o) };
const loadPerson = id => PERS[id] ||= getData(`d/p/${id}.json?v=${encodeURIComponent(D.generated)}`).then(x => { fill(BY[id], x); FULL.add(id) }).catch(e => { delete PERS[id]; throw e });
const loadSpent = () => getData(`d/expenses.json?v=${encodeURIComponent(D.generated)}`).then(m => P.forEach(p => { if (m[p.id]) p.expenses = m[p.id] }));
const loadMore = quiet => MOREP ||= getData($('#dMore').content, 2, quiet === true ? { priority: 'low' } : {}).then(m => {
  D.govs = m.govs; D.pastCommittees = m.pastCommittees; P.forEach(p => fill(p, m.people[p.id])); MORE = true;
  if (homeDone) homeSections(), animate($('#v-home'));
}).catch(e => { MOREP = null; throw e });
// the agendas and the insights are a script of their own (assets/extra.js), fetched when first needed
let XP = null, LP = null;
const part = (meta, name) => new Promise((ok, no) => {
  window.APP ||= { $, $$, esc, fmt, dt, av, plogo, gx, heat, clamp, now: nowIL, billUrl, httpsU, safeUrl, back: () => BACK, person: id => BY[id], people: () => P, fcol, getData, pager, paged, KN, ARCH, go, nowK: () => NOW.knesset };
  const s = document.createElement('script'); s.src = $(meta).content; s.onload = () => ok(window[name]); s.onerror = () => { s.remove(); no(new Error(name)) }; document.head.append(s);
});
const extra = () => XP ||= part('#dExtra', 'EXTRA').catch(e => { XP = null; throw e });
const lobby = () => LP ||= part('#dLobby', 'LOBBY').catch(e => { LP = null; throw e });   // the lobbyists' page
async function load() {
  D = await getData($('#dCore').getAttribute('href'));
  P = D.people; P.forEach(p => BY[p.id] = p); PARTY = D.parties; NOW = D.now;
  (NOW.members || []).forEach(m => NMNOW[m.pid] = m); LOGO = NOW.logos || {};
  PHOTO = new Set(D.photos || []); MK = PK = NOW.knesset;
  $('#upd').textContent = dt(D.generated);
  // a Knesset switcher wherever the data is per Knesset: the current one first, the earlier ones kept apart
  const ks = KS();
  const seg = (el, cur, on) => { el.innerHTML = ks.map(z => `<button type="button" data-k="${z}" aria-pressed="${z === cur}">הכנסת ה-${z}${z === NOW.knesset ? ' (נוכחית)' : ''}</button>`).join(''); $$('button', el).forEach(b => b.addEventListener('click', () => { $$('button', el).forEach(x => x.setAttribute('aria-pressed', x === b)); on(b.dataset.k) })) };

  setEra(NOW.knesset);
  $('#kMenu').addEventListener('click', () => { $('#kSwitch').open = false });
  document.addEventListener('click', e => { if (!e.target.closest('#kSwitch')) $('#kSwitch').open = false });
  $('#ms').addEventListener('input', renderMks);
  // typing a name always searches the members, whichever tab is open
  $('#mq').addEventListener('input', () => { if (KTAB !== 'mks') { window.history.replaceState(null, '', ARCH() ? `#k${KN()}/mks` : '#mks'); knessetBelow('mks') } else renderMks() });
  $('#mf').addEventListener('click', e => { const b = e.target.closest('[data-f]'); if (!b) return; MF = b.dataset.f; $$('#mf button').forEach(x => x.setAttribute('aria-pressed', x === b)); renderMks() });
  route(); setInterval(fetchLive, 120000); replay();
  // the rest comes quietly once the first page is up
  // and its pictures have arrived, so that it never competes with what is on the screen
  let on = false; const later = () => { if (on) return; on = true; loadMore(true).catch(e => console.warn('more.json', e)) };
  document.readyState === 'complete' ? setTimeout(later, 200) : addEventListener('load', later, { once: true }); setTimeout(later, 5000);
}
function replay() {
  SHELL.ready = true;
  $$('main input').forEach(i => { if (i.value && i.type === 'search') i.dispatchEvent(new Event('input', { bubbles: true })) }); $('.palette input')?.dispatchEvent(new Event('input'));
  SHELL.replay();
}
// the menu and the search work from here on, even before the data
$('#tabMore').addEventListener('click', menuSheet); SHELL.menus = true; SHELL.replay('#tabMore, #openPalette');
addEventListener('hashchange', () => { BACK = !VIA; VIA = false; const y = BACK && LEFT[location.hash]; route(); if (y > 200) returnTo(y) });
// whoever goes back finds the place they left, once the page is as long as it was; a touch of theirs comes first
function returnTo(y) {
  const at = location.hash, t0 = performance.now(), E = ['wheel', 'touchstart', 'keydown', 'pointerdown']; let on = true; const stop = () => { on = false; E.forEach(e => removeEventListener(e, stop)) };
  E.forEach(e => addEventListener(e, stop, { passive: true }));
  const look = () => { if (!on || location.hash !== at) return stop(); const late = performance.now() - t0 > 5000;
    if (late || !document.body.matches('.drawing,.waiting') && document.documentElement.scrollHeight - innerHeight >= y) { scrollTo({ top: y, behavior: 'instant' }); return stop() } setTimeout(look, 40) };
  setTimeout(look, 60);
}
addEventListener('claude:export', e => { if (!P.length) return; e.detail.setRows('#mgrid', P.map(p => { const k = latestK(p), x = p.k[k]; return { 'שם': p.name, 'כנסת': k, 'מפלגה': x.faction, 'ציון': x.score ?? '', 'השתתפות בהצבעות %': x.voteRate ?? '', 'הצעות חוק': x.bills.init, 'חוקים': x.bills.law, 'דוא"ל': p.contact?.email || '' } })) });
load().catch(e => { console.error(e); waiting(false); loadFailed($('.view:not([hidden])') || $('main')) });
})();

