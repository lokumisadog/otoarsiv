import { groupGenerations } from "../site/families.js";
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = (file) => readFileSync(new URL("../site/" + file, import.meta.url), "utf8");
const catalog = JSON.parse(read("data/catalog.json"));
const engines = JSON.parse(read("data/engines.json"));

test("Tüm model, nesil ve versiyon sayıları dizinlerle tutarlı", () => {
  let total = 0;
  const ids = new Set();
  for (const b of catalog.brands)
    for (const m of b.models) {
      assert.equal(m.gens, m.g.length);
      let count = 0;
      for (const g of m.g) {
        assert(!ids.has(g.id));
        ids.add(g.id);
        assert.equal(engines[g.id].length, g.e);
        for (const row of engines[g.id]) count += row[3].length;
      }
      assert.equal(m.total, count);
      total += count;
    }
  assert.equal(ids.size, Object.keys(engines).length);
  assert.equal(catalog.versions, total);
});

test("Genel arama marka, model, nesil, motor ve şanzımanı bulur", async () => {
  let result;
  const context = {
    onmessage: null,
    fetch: async (name) => ({ ok: true, json: () => (name === "data/catalog.json" ? catalog : engines) }),
    postMessage: (data) => {
      result = data;
    },
  };
  runInNewContext(read("search.js"), context);
  const search = async (query) => {
    await context.onmessage({ data: { query, limit: 120 } });
    assert(!result.error);
    assert.equal(result.query, query);
    return result.matches;
  };
  assert.equal((await search("BMW"))[0][0], "#/b/86");
  assert.equal((await search("bmw 3 serisi"))[0][0], "#/b/86/m/953");
  assert.equal((await search("VW Golf"))[0][0], "#/b/80/m/896");
  assert.match((await search("BMW F30"))[0][0], /^#\/g\//);
  assert((await search("Golf 1,6 TDI")).length > 0);
  assert.equal((await search("B48A20H"))[0][2][1], "B48A20H");
  const [path, i, row, j] = (await search("Giulia 510 otomatik"))[0];
  const detail = JSON.parse(read("data/gen/" + path.split("/").at(-1) + ".json"));
  assert.equal(detail.engines[i].t[j].id, row[3][j][0]);
  assert.match(row[3][j][1], /otomatik/);
  assert.equal((await search("zzyyxxw99")).length, 0);
});

test("Nesil klasörleri her kasa kaydını bir kez içerir ve eski bağlantı kimliklerini korur", () => {
  const ids = new Set();
  for (const b of catalog.brands) {
    for (const m of b.models) {
      const grouped = groupGenerations(b, m);
      assert.deepEqual(
        grouped.flatMap((f) => f.variants.map((v) => v.id)).sort(),
        m.g.map((g) => g.id).sort(),
      );
      for (const f of grouped) {
        assert(!ids.has(f.id));
        ids.add(f.id);
        assert.equal(f.id, Math.min(...f.variants.map((g) => g.id)));
        assert(f.n);
      }
    }
  }
});

test("Golf VII ve Golf VIII farklı nesillerde listelenir", () => {
  const b = catalog.brands.find((b) => b.n === "Volkswagen");
  const m = b.models.find((m) => m.n === "Golf");
  const families = groupGenerations(b, m);
  const seven = families.find((f) => f.n === "Golf VII");
  assert.equal(seven.id, 3936);
  assert.equal(seven.y, "2012 - 2021");
  assert.equal(seven.variants.length, 10);
  for (const name of ["Variant", "Alltrack", "Sportsvan", "3-door", "5-door"]) {
    assert.equal(seven.variants.filter((g) => g.n.includes(name)).length, 2);
  }
  assert(seven.variants.every((g) => /^Golf VII\b/.test(g.n)));
  assert.equal(families.find((f) => f.n === "Golf VIII").variants.length, 5);
});

test("Araç özelliklerinde mph ve lbs kısaltmaları metre ve litreye dönüşmez", () => {
  const record = JSON.parse(read("data/gen/9000119.json"));
  const specs = Object.fromEntries(record.specs["90000209"].flatMap(([, rows]) => rows));
  assert.equal(specs["Azami hız"], "172 km/s");
  assert.equal(specs["Boş ağırlık"], "1080 kg");
  assert.equal(specs["Karma tüketim"], "10.4 L/100km");
  assert.equal(specs["Uzunluk"], "4623 mm");
});

test("Tekilleştirme, kaynak kontrolü ve hibrit güç alanı", () => {
  const gen = (id) => JSON.parse(read("data/gen/" + id + ".json"));
  assert(gen(3733).engines[4].t.find((t) => t.id === 16579).aliases.includes(16580));
  assert.equal(gen(5712).engines[0].hp, 600);
  assert.equal(gen(365).engines.flatMap((e) => e.t).find((t) => t.id === 1280).review.reversed_years, "2001 - 2000");
  assert(!JSON.stringify(gen(5712).specs).includes("Log in to see."));
});
