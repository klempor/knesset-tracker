/* Copies the Knesset's list of lobbyists, with the clients of each, into a file.
   The website turns scripts away, so this runs in a person's own browser, about once a month:
     1. open https://main.knesset.gov.il/About/Lobbyist/Pages/Lobbyist.aspx
     2. F12, Console, paste all of this, Enter. It reads one page at a time and takes about two minutes
     3. python pipeline/lobby_registry.py <the file that was downloaded> */
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), clean = s => s.replace(/\s+/g, ' ').trim();
  const rows = () => [...document.querySelectorAll('table.rgMasterTable tr')].filter(t => /l_id/i.test(t.innerHTML)).map(t => {
    const c = [...t.cells].map(x => clean(x.innerText)), i = c.findIndex(x => x);
    return [(t.innerHTML.match(/l_id(?:=|%3d)(\d+)/i) || [])[1], ...c.slice(i)] });
  const all = {}, total = +(document.body.innerText.match(/מתוך (\d+) תוצאות/) || [])[1];
  for (;;) {
    rows().forEach(r => { all[r[0]] = r });
    const next = [...document.querySelectorAll('a')].find(a => /השדלנים הבאים/.test(a.innerText)), first = rows()[0][0];
    if (!next || Object.keys(all).length >= total) break;
    next.click(); for (let i = 0; i < 40 && (!rows()[0] || rows()[0][0] === first); i++) await wait(400);
    if (rows()[0][0] === first) break;
    await wait(800);
  }
  const out = [];
  for (const [id, name, firm, no, party] of Object.values(all)) {
    const r = await fetch('/About/Lobbyist/Pages/LobbyistDetails.aspx?l_id=' + id), d = new DOMParser().parseFromString(await r.text(), 'text/html');
    const clients = [...d.querySelectorAll('.LobbyistClientsList')].map(e => clean(e.textContent)).filter(Boolean);
    if (r.status !== 200 || !/אודות השדלנים/.test(d.body.textContent)) { console.error('stopped at', id, r.status); return }
    // the number of a company; of someone who works alone it may be their identity number, which is not kept
    out.push({ id: +id, name, firm, corp: /^5\d{8}$/.test(no) ? no : null, party, permit: (d.body.textContent.match(/שדלן (קבוע|זמני)/) || [])[1] || null, clients });
    console.log(out.length, 'of', total); await wait(700);
  }
  if (out.length !== total) console.warn('expected', total, 'and found', out.length);
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], { type: 'application/json' }));
  a.download = `lobbyists-${new Date().toISOString().slice(0, 10)}.json`; a.click();
})();
