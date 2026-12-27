"use strict";
// Build the text index off the UI thread. Matching a folder includes its contents
// implicitly, so a brand search doesn't list thousands of identical descendants.
const normalize = (s) =>
  String(s || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("ı", "i")
    .replace(/(\d),(\d)/g, "$1.$2")
    .replace(/[-/()_]+/g, " ")
    .replace(/\b([2-5])\s*(?:doors?|kapi(?:li)?)\b/g, "$1kapi")
    .replace(/\b(\d)\s+(serisi|series)\b/g, "$1series")
    .replace(/\b([a-z])\s+(sinifi|class)\b/g, "$1class")
    .trim();

let index;
async function prepare() {
  const [catalog, engines] = await Promise.all(
    ["catalog", "engines"].map(async (name) => {
      const response = await fetch("data/" + name + ".json");
      if (!response.ok) throw new Error(name);
      return response.json();
    }),
  );
  const groups = [];
  for (const b of catalog.brands) {
    const brand = normalize(b.n) + (b.n === "Volkswagen" ? " vw" : "");
    const models = [];
    for (const m of b.models) {
      const model = normalize(m.n);
      const gens = m.g.map((g) => {
        const years = g.y.match(/(?:19|20)\d{2}/g) || [];
        const rows = engines[g.id].map(([name, code, fuel, gears], i) => ({
          i,
          text: normalize([name, code, fuel].join(" ")).replace(/\bhp\b/g, "hp bg"),
          gears: gears.map((t) => normalize(t.slice(1).join(" "))),
        }));
        return {
          id: g.id,
          text: normalize(
            [g.n, g.body, g.doors && g.doors + " kapı", /facelift/i.test(g.n) && "makyajlı"]
              .filter(Boolean)
              .join(" "),
          ),
          start: +years[0],
          end: +years[1] || (g.y.includes("-") ? Infinity : +years[0]),
          rows,
        };
      });
      models.push({ id: m.id, text: model, gens });
    }
    groups.push({ id: b.id, text: brand, models });
  }
  return { groups, engines };
}

function find({ groups, engines }, query, limit, scope) {
  const words = normalize(scope?.rest || query)
    .split(/\s+/)
    .filter(Boolean);
  const allowed = scope && new Set(scope.ids);
  const rest = (terms, text) => terms.filter((t) => !text.includes(t));
  const results = [[], [], [], [], [], []];
  let count = 0;
  function add(rank, data) {
    count++;
    if (results[rank].length < limit) results[rank].push(data);
  }
  for (const b of groups) {
    const bm = allowed ? words : rest(words, b.text);
    if (!bm.length) {
      add(b.text.split(" ")[0] === words.join(" ") ? 0 : 1, ["#/b/" + b.id]);
      continue;
    }
    for (const m of b.models) {
      const mm = allowed ? bm : rest(bm, m.text);
      if (!mm.length) {
        add(m.text === bm.join(" ") ? 0 : 2, [`#/b/${b.id}/m/${m.id}`]);
        continue;
      }
      if (query.length < 2) continue;
      for (const g of m.gens) {
        if (allowed && !allowed.has(g.id)) continue;
        const gm = mm.filter(
          (t) => !g.text.includes(t) && !(+t >= g.start && +t <= g.end && /^(19|20)\d\d$/.test(t)),
        );
        const path = "#/g/" + g.id;
        if (!gm.length) {
          add(3, [path]);
          continue;
        }
        for (const row of g.rows) {
          const em = rest(gm, row.text);
          if (!em.length) add(4, [path, row.i, engines[g.id][row.i]]);
          else
            row.gears.forEach((text, j) => {
              if (em.every((t) => text.includes(t))) add(5, [path, row.i, engines[g.id][row.i], j]);
            });
        }
      }
    }
  }
  return { count, matches: results.flat().slice(0, limit) };
}

let latest;
onmessage = async ({ data }) => {
  if (data.query) latest = data;
  try {
    index ||= prepare();
    const ready = await index;
    if (latest === data && data.query)
      postMessage({ ...data, ...find(ready, data.query, data.limit, data.scope) });
  } catch {
    index = null;
    if (latest === data && data.query) postMessage({ ...data, error: true });
  }
};
