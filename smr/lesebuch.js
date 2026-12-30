// Lesebuch: filter and full-text search on the overview. All words must occur in the piece; umlauts and case do not matter.
(() => {
  const q = document.getElementById("q");
  if (!q) return;
  const k = document.getElementById("k"), o = document.getElementById("o"), n = document.getElementById("n");
  const rows = [...document.querySelectorAll("tr[data-no]")];
  const fold = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ß/g, "ss").toLowerCase();
  // folded text with, for every letter, its place in the original
  const chart = s => { let f = ""; const at = []; for (let i = 0; i < s.length; i++) for (const c of fold(s[i])) { f += c; at.push(i); } return [f, at]; };
  let texts = null, loading = null, charts = {};
  const load = () => loading ||= fetch("texte.json").then(r => { if (!r.ok) throw r.status; return r.json(); }).then(t => { texts = t; }).catch(() => { loading = null; });
  const run = () => {
    const ws = fold(q.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const r of rows) {
      const no = r.dataset.no, title = fold(r.querySelector("a").textContent + " " + r.querySelector(".dt").textContent), box = r.querySelector(".rg");
      box.textContent = "";
      let ok = (!k.value || r.dataset.f.split(" ").includes(k.value)) && (!o.checked || "o" in r.dataset);
      if (ok && ws.length) {
        const [f, at] = texts ? charts[no] ||= chart(texts[no]) : ["", []];
        ok = ws.every(w => title.includes(w) || f.includes(w));
        const w = ws.find(w => f.includes(w));
        if (ok && w) {
          const i = f.indexOf(w), a = at[i], b = at[i + w.length - 1] + 1, t = texts[no], m = document.createElement("mark");
          m.textContent = t.slice(a, b);
          box.append("… " + t.slice(Math.max(0, a - 60), a), m, t.slice(b, b + 80) + " …");
        }
      }
      r.hidden = !ok;
      shown += ok;
    }
    document.querySelectorAll("section.part").forEach(s => { s.hidden = !s.querySelector("tr[data-no]:not([hidden])"); });
    n.textContent = shown === rows.length ? "" : shown ? `${shown} von ${rows.length} Stücken` : "Kein Stück gefunden.";
  };
  let timer;
  const go = async () => { if (q.value.trim() && !texts) { n.textContent = "Die Texte werden geladen …"; await load(); } run(); };
  q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(go, 150); });
  k.addEventListener("change", go); o.addEventListener("change", go);
  document.getElementById("f").addEventListener("submit", ev => { ev.preventDefault(); go(); });
  if (q.value || k.value || o.checked) go();
})();
