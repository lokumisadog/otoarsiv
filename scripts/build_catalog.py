"""Gezgin ve genel arama için site/data altındaki SQLite çıktısını dizinle."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "site/data"


def read(name):
    return json.loads((DATA / f"{name}.json").read_text())


def write(name, data):
    (DATA / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def build_catalog():
    brands = {}
    aliases = {}
    engines = {}
    versions = 0
    for item in read("brands"):
        source = read(f"brand/{item['id']}")
        # İki kaynaktaki Audi / AUDI kayıtları için tek bir gezinme ağacı.
        brand = brands.setdefault(item["n"].casefold(), {**item, "models": {}})
        if brand["id"] != item["id"]:
            aliases[item["id"]] = brand["id"]
        for m in source["models"]:
            model = brand["models"].setdefault(m["n"].casefold(), m)
            if model is not m:
                aliases[f"{item['id']}/m/{m['id']}"] = f"{brand['id']}/m/{model['id']}"
                model["g"].extend(m["g"])
                model["g"].sort(key=lambda g: g["y"] or "", reverse=True)
                model["gens"] = len(model["g"])
                model["total"] += m["total"]
                model["img"] = model["img"] or m["img"]
            for gen in m["g"]:
                gid = gen["id"]
                record = read(f"gen/{gid}")
                assert record["brand"]["id"] == item["id"] and record["model"]["id"] == m["id"]
                # Aynı kasa için birden fazla gövde veya kapı düzeni kaydedilmiş olabilir.
                for field, label in (("body", "Kasa tipi"), ("doors", "Kapı")):
                    options = {v.strip() for specs in record["specs"].values()
                               for section, pairs in specs if section == "Genel bilgiler"
                               for k, v in pairs if k == label and v.strip() not in {"", "—", "N/A"}}
                    if options:
                        gen[field] = ", ".join(sorted(options))
                rows = []
                for e in record["engines"]:
                    gears = [[t["id"], t["n"], t["d"], t["y"], t["title"]] for t in e["t"]]
                    versions += len(gears)
                    rows.append([e["n"], e["code"], e["fuel"], gears])
                engines[gid] = rows
    for brand in brands.values():
        brand["models"] = list(brand["models"].values())
    write("catalog", dict(brands=list(brands.values()), versions=versions, aliases=aliases))
    write("engines", engines)
    print(len(brands), "marka,", sum(len(b["models"]) for b in brands.values()), "model,",
          len(engines), "nesil,", versions, "versiyon")


if __name__ == "__main__":
    build_catalog()
