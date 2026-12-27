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
