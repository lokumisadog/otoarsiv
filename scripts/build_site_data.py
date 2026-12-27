#!/usr/bin/env python3
"""autodata/autodata.sqlite + vehicles_kronik.sqlite → site/data/*.json

Hiyerarşi: marka → model → nesil → motor (motor kodu + güç + yakıt) → şanzıman (modifikasyon).
Kronik sorunlar ve motor/şanzıman notları nesil dosyalarına eşleştirilerek yazılır.
Araç değerlendirmeleri ve alım tavsiyeleri bilerek dahil edilmez.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AD = ROOT / "autodata" / "autodata.sqlite"
KR = ROOT / "vehicles_kronik.sqlite"
SITE = ROOT / "site"
OUT = SITE / "data"
IMG = SITE / "img"

# binek dışı kasa tipleri
NON_PASSENGER = {"van", "minibus", "pick-up", "pickup", "cab & chassis", "chassis cab", "truck", "quadricycle", "bus"}


def is_passenger(body: str) -> bool:
    parts = [p.strip().lower() for p in body.split(",") if p.strip()]
    return not parts or any(p not in NON_PASSENGER for p in parts)

# ------------------------------------------------------------------ çeviri

SEC_TR = {
    "General information": "Genel bilgiler",
    "Performance specs": "Performans",
    "Engine specs": "Motor",
    "Internal combustion engine specs": "İçten yanmalı motor",
    "Electric and hybrid car specs": "Elektrik / hibrit",
    "Volume and weights": "Hacim ve ağırlık",
    "Dimensions": "Boyutlar",
    "Drivetrain, brakes and suspension specs": "Aktarma, fren ve süspansiyon",
    "Electric motor": "Elektrik motoru",
}
KEY_TR = {
    "Brand": "Marka", "Model": "Model", "Generation": "Nesil", "Modification (Engine)": "Versiyon (motor)",
    "Start of production": "Üretim başlangıcı", "End of production": "Üretim sonu",
    "Powertrain Architecture": "Güç aktarma mimarisi", "Body type": "Kasa tipi", "Seats": "Koltuk", "Doors": "Kapı",
    "Fuel Type": "Yakıt", "Fuel consumption (economy) - urban": "Yakıt tüketimi - şehir içi",
    "Fuel consumption (economy) - extra urban": "Yakıt tüketimi - şehir dışı",
    "Fuel consumption (economy) - combined": "Yakıt tüketimi - karma",
    "Combined fuel consumption (WLTP)": "Karma yakıt tüketimi (WLTP)",
    "CO2 emissions": "CO2 emisyonu", "Emission standard": "Emisyon standardı",
    "Acceleration 0 - 100 km/h": "0-100 km/s hızlanma", "Acceleration 0 - 62 mph": "0-62 mph hızlanma",
    "Acceleration 0 - 60 mph": "0-60 mph hızlanma",
    "Acceleration 0 - 60 mph (Calculated by Auto-Data.net)": "0-60 mph hızlanma (hesaplanan)",
    "Acceleration 0 - 200 km/h": "0-200 km/s hızlanma", "100 km/h - 0": "100-0 km/s fren mesafesi",
    "Maximum speed": "Azami hız", "Weight-to-power ratio": "Ağırlık / güç oranı", "Weight-to-torque ratio": "Ağırlık / tork oranı",
    "Power": "Güç", "Power per litre": "Litre başına güç", "Torque": "Tork", "Engine layout": "Motor yerleşimi",
    "Engine Model/Code": "Motor kodu", "Engine displacement": "Motor hacmi", "Number of cylinders": "Silindir sayısı",
    "Engine configuration": "Silindir dizilimi", "Cylinder Bore": "Silindir çapı", "Piston Stroke": "Piston stroku",
    "Compression ratio": "Sıkıştırma oranı", "Number of valves per cylinder": "Silindir başına supap",
    "Fuel injection system": "Yakıt enjeksiyon sistemi", "Engine aspiration": "Motor besleme",
    "Valvetrain": "Supap mekanizması", "Engine oil capacity": "Motor yağı kapasitesi",
    "Engine oil specification": "Motor yağı spesifikasyonu", "Coolant": "Soğutma sıvısı", "Engine systems": "Motor sistemleri",
    "Maximum engine speed": "Azami motor devri",
    "Kerb Weight": "Boş ağırlık", "Max. weight": "Azami ağırlık", "Max load": "Azami yük",
    "Trunk (boot) space - minimum": "Bagaj hacmi - en az", "Trunk (boot) space - maximum": "Bagaj hacmi - en çok",
    "Fuel tank capacity": "Yakıt deposu", "AdBlue tank": "AdBlue deposu", "Max. roof load": "Azami tavan yükü",
    "Permitted trailer load with brakes (12%)": "Frenli römork yükü (%12)",
    "Permitted trailer load with brakes (8%)": "Frenli römork yükü (%8)",
    "Permitted trailer load without brakes": "Frensiz römork yükü", "Permitted towbar download": "Çeki demiri yükü",
    "Front trunk volume (frunk)": "Ön bagaj hacmi",
    "Length": "Uzunluk", "Width": "Genişlik", "Width including mirrors": "Aynalar dahil genişlik",
    "Width with mirrors folded": "Aynalar katlıyken genişlik", "Height": "Yükseklik", "Wheelbase": "Dingil mesafesi",
    "Front track": "Ön iz genişliği", "Rear (Back) track": "Arka iz genişliği", "Front overhang": "Ön çıkıntı",
    "Rear overhang": "Arka çıkıntı", "Ride height (ground clearance)": "Yerden yükseklik",
    "Minimum turning circle (turning diameter)": "Dönüş çapı", "Drag coefficient (Cd)": "Sürtünme katsayısı (Cd)",
    "Approach angle": "Yaklaşma açısı", "Departure angle": "Uzaklaşma açısı", "Ramp-over (breakover) angle": "Rampa açısı",
    "Wading depth": "Su geçiş derinliği",
    "Drivetrain Architecture": "Aktarma mimarisi", "Drive wheel": "Çekiş", "Number of gears and type of gearbox": "Şanzıman",
    "Front suspension": "Ön süspansiyon", "Rear suspension": "Arka süspansiyon", "Front brakes": "Ön frenler",
    "Rear brakes": "Arka frenler", "Assisting systems": "Yardımcı sistemler", "Steering type": "Direksiyon tipi",
    "Power steering": "Direksiyon destek", "Tire size": "Lastik ölçüsü", "Wheel rim size": "Jant ölçüsü",
    "Battery technology": "Batarya teknolojisi", "Gross battery capacity": "Brüt batarya kapasitesi",
    "Net (usable) battery capacity": "Net batarya kapasitesi", "Battery voltage": "Batarya gerilimi",
    "Battery location": "Batarya konumu", "Battery weight": "Batarya ağırlığı", "Charging ports": "Şarj soketleri",
    "Charging times": "Şarj süreleri", "Electric range": "Elektrikli menzil", "System power": "Sistem gücü",
    "System torque": "Sistem torku", "Max speed (electric)": "Azami hız (elektrikli)",
}
VAL_TR = {
    "Petrol (Gasoline)": "Benzin", "Diesel": "Dizel", "Electricity": "Elektrik", "Petrol / electricity": "Benzin / elektrik",
    "Diesel / electricity": "Dizel / elektrik", "Petrol / LPG": "Benzin / LPG", "Petrol / CNG": "Benzin / CNG",
    "Hydrogen": "Hidrojen", "LPG": "LPG", "Ethanol - E85": "Etanol E85", "Petrol / Ethanol - E85": "Benzin / Etanol E85",
    "Front wheel drive": "Önden çekiş", "Rear wheel drive": "Arkadan itiş", "All wheel drive (4x4)": "Dört çeker (4x4)",
    "Internal Combustion engine": "İçten yanmalı motor", "BEV (Electric Vehicle)": "Tam elektrikli (BEV)",
    "Sedan": "Sedan", "Hatchback": "Hatchback", "Station wagon (estate)": "Station wagon", "Coupe": "Coupe",
    "Cabriolet": "Cabrio", "Roadster": "Roadster", "Minivan": "Minivan", "Liftback": "Liftback", "Fastback": "Fastback",
    "Inline": "Sıralı", "Front, Longitudinal": "Önde, boyuna", "Front, Transverse": "Önde, enine",
    "Naturally aspirated engine": "Atmosferik", "Turbocharger": "Turbo", "Hydraulic Steering": "Hidrolik",
    "Electric Steering": "Elektrikli", "Disc": "Disk", "Ventilated discs": "Havalandırmalı disk", "Drum": "Kampana",
    "Multi-point indirect injection": "Çok noktalı dolaylı enjeksiyon", "Direct injection": "Doğrudan enjeksiyon",
    "Commonrail Diesel": "Common rail dizel", "Diesel Commonrail": "Common rail dizel",
}
SUFFIX_TR = [(" sec", " sn"), ("km/h", "km/s"), (" rpm.", " d/dk"), (" rpm", " d/dk"), (" Hp", " bg"),
             (" l/100 km", " l/100 km"), (" mm", " mm"), (" kg", " kg"), (" l", " l"), ("gears, manual transmission", "ileri manuel"),
             ("gears, automatic transmission", "ileri otomatik"), ("automatic transmission", "otomatik"), ("manual transmission", "manuel")]


def tr_val(v: str) -> str:
    if v in VAL_TR:
        return VAL_TR[v]
    for a, b in SUFFIX_TR:
        v = v.replace(a, b)
    return v


def gearbox_label(g: str | None) -> str:
    if not g:
        return "Belirtilmemiş"
    m = re.match(r"(\d+)\s*gears?,\s*(manual|automatic) transmission\s*(.*)", g, re.I)
    if m:
        n, kind, extra = m.groups()
        kind = "manuel" if kind.lower() == "manual" else "otomatik"
        if n == "1" and kind == "otomatik":
            return ("Tek vitesli otomatik " + extra).strip()
        return f"{n} ileri {kind} {extra}".strip()
    return tr_val(g)


# ------------------------------------------------------------------ yardımcılar

def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", (s or "").replace("ı", "i").replace("İ", "i")).encode("ascii", "ignore").decode().lower()
    s = s.replace("serisi", "series").replace("sinifi", "class").replace("-class", "class").replace(" class", "class")
    return re.sub(r"[^a-z0-9]", "", s)


def years(s: str | None):
    ys = [int(y) for y in re.findall(r"(?:19|20)\d{2}", s or "")]
    if not ys:
        return None, None
    if len(ys) > 1:
        return ys[0], ys[-1]
    return ys[0], (None if "-" in (s or "") else ys[0])


def gen_code(label: str) -> str | None:
    m = re.search(r"\(([^()]*)\)\s*$", label)
    if not m:
        return None
    parts = [p.strip() for p in m.group(1).split(",")]
    keep = [p for p in parts if p and not re.match(r"(?i)^(facelift|restyling|\d{4}|pre-facelift|update|phase)", p)
            and not re.match(r"(?i)^\d+[- ]?doors?$", p)]
    return ", ".join(keep) or None


def num(s, pat=r"([\d.]+)"):
    m = re.search(pat, s or "")
    return float(m.group(1)) if m else None


def strip_brand(title: str, brand: str) -> str:
    return title[len(brand):].strip() if title.lower().startswith(brand.lower()) else title


GEARBOX_WORDS = re.compile(
    r"\s+(Automatic|Steptronic|Tiptronic|S tronic|S-tronic|DSG|PDK|CVT|Multitronic|Powershift|EDC|EAT\d?|DCT|DCS|AMT|MTA|"
    r"Xtronic|Lineartronic|e-CVT|eCVT|G-Tronic|\d?G-TRONIC|7G-DCT|8G-DCT|SPEEDSHIFT|Sportmatic|Selespeed|TCT|TCe EDC|Aisin|"
    r"Geartronic|Powershift|Duo Select|Easy-R|Easytronic|Sensodrive|ETG|Durashift|SMG|M DCT|CVT8|Dualogic|ASG|"
    r"MultiMode|AT|Auto|Manual|Hybrid Synergy Drive)\b.*$", re.I)


def engine_name(title: str) -> str:
    m = re.match(r"(.*?\(\d+[^)]*?(?:Hp|kW)[^)]*\))", title)
    return m.group(1).strip() if m else GEARBOX_WORDS.sub("", title).strip()


# ------------------------------------------------------------------ autodata okuma

def load_autodata():
    c = sqlite3.connect(AD.as_uri() + "?mode=ro", uri=True)
    pages = {}
    children = defaultdict(list)
    for url, kind, parent, ord_, meta, data, ok in c.execute("SELECT url, kind, parent, ord, meta, data, ok FROM pages"):
        pages[url] = {"kind": kind, "meta": json.loads(meta) if meta else {}, "data": json.loads(data) if data else None, "ok": ok, "ord": ord_}
        if parent:
            children[parent].append(url)
    c.close()
    for k in children:
        children[k].sort(key=lambda u: pages[u]["ord"] or 0)
    return pages, children


def pid(url: str) -> int:
    return int(re.search(r"-(\d+)$", url).group(1))


def spec_map(sections):
    d = {}
    for _, rows in sections:
        for k, v in rows:
            d.setdefault(k, v)
    return d


# ------------------------------------------------------------------ kronik eşleştirme

FUEL_WORDS = {
    "diesel": ["dizel", "diesel", "tdi", "cdi", "hdi", "bluehdi", "dci", "crdi", "cdti", "jtd", "multijet", "tdci", "d4d", "d-4d", "dtec", "idtec", "skyactivd", "bluetec", "ecoblue", "sdv", "tdv", "dti", "tid", "mjet"],
    "petrol": ["benzin", "benzinli", "tsi", "tfsi", "tce", "puretech", "thp", "vti", "ecoboost", "gdi", "tgdi", "fsi", "mpi", "tjet", "multiair", "vvt", "skyactivg", "tbi", "sidi", "turbo benzin"],
    "hybrid": ["hibrit", "hybrid", "hev", "phev", "e-tech", "etech"],
    "electric": ["elektrik", "elektrikli", "ev", "bev"],
}
GEARBOX_TOKENS = {
    "dsg": ["robotize", "etg", "bmp6", "mta", "amt", "dsg", "dq200", "dq250", "dq381", "dq500", "dl382", "dl501", "s tronic", "stronic", "dct", "edc", "powershift", "pdk", "çift kavrama", "cift kavrama", "dcs", "7dct", "tct", "dualogic"],
    "cvt": ["cvt", "multitronic", "xtronic", "lineartronic", "e-cvt", "ecvt"],
    "auto": ["otomatik", "tork konvertör", "tork konvertor", "zf", "8hp", "6hp", "eat6", "eat8", "aisin", "g-tronic", "gtronic", "steptronic", "tiptronic", "at6", "at8"],
    "manual": ["manuel", "düz vites", "duz vites"],
}


def fuel_class(fuel: str | None) -> str:
    f = (fuel or "").lower()
    if "electricity" in f and "/" in f:
        return "hybrid"
    if not f:
        return "unknown"
    if f.startswith("electric"):
        return "electric"
    if "diesel" in f:
        return "diesel"
    return "petrol"


def gearbox_class(g: str | None, title: str) -> str:
    s = f"{g or ''} {title}".lower()
    if re.search(r"dsg|s tronic|s-tronic|pdk|dct|powershift|edc|dual clutch|tct|dcs|dualogic|easy-r", s):
        return "dsg"
    if re.search(r"cvt|multitronic|xtronic|lineartronic", s):
        return "cvt"
    if "manual" in s:
        return "manual"
    if "automatic" in s or "otomatik" in s:
        return "auto"
    return ""


def parse_powertrain_text(t: str | None):
    """Kronik kayıttaki motor/şanzıman metninden ipuçları çıkarır."""
    s = (t or "").lower()
    info = {"disp": [], "fuel": set(), "codes": set(), "gear": set(), "hp": [], "awd": False, "raw": s}
    if not s.strip():
        return info
    for d in re.findall(r"(?<![\d.])([0-6][.,]\d)(?![\d])", s):
        info["disp"].append(float(d.replace(",", ".")))
    for hp in re.findall(r"(\d{2,3})\s*(?:bg|hp|ps|beygir)", s):
        info["hp"].append(int(hp))
    for k, words in FUEL_WORDS.items():
        if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", s) for w in words):
            info["fuel"].add(k)
    for k, words in GEARBOX_TOKENS.items():
        if any(w in s for w in words):
            info["gear"].add(k)
    if "dsg" in info["gear"]:
        info["gear"].discard("manual")
    if re.search(r"quattro|4x4|dört çeker|dort ceker|4motion|xdrive|4matic|awd|all ?grip|4wd|q4", s):
        info["awd"] = True
    for code in re.findall(r"\b([a-z]{1,3}\s?\d{2,3}[a-z]?\d{0,2})\b", s):
        c = code.replace(" ", "")
        if not re.match(r"^(dq|dl|at|eat|zf|hp)\d", c):
            info["codes"].add(c)
    return info



GEAR_FAMILY = [("eat", r"\beat\s?\d|aisin"), ("dsg", r"dsg|dq\d{3}|dl\d{3}|s.?tronic"), ("zf", r"\bzf"), ("al4", r"\bal4\b"),
               ("cvt", r"cvt|multitronic|xtronic|lineartronic"), ("edc", r"\bedc\b"), ("powershift", r"powershift"),
               ("etg", r"\betg|bmp|robotiz|\bmta\b|\bamt\b"), ("tronic", r"\d?g-?tronic"), ("pdk", r"\bpdk\b")]


def gear_family(s: str):
    s = (s or "").lower()
    return {f for f, pat in GEAR_FAMILY if re.search(pat, s)}


def gear_count(s: str):
    s = (s or "").lower()
    for k, v in GEAR_COUNT.items():
        if k in norm(s) and (not k.endswith("hp") or re.search(r"(?<!\d)" + k, s.replace(" ", ""))):
            return v
    m = re.search(r"(?:eat|zf|at|dct|al)\s?(\d)\b|(\d+)\s*(?:ileri|vites|speed|gears?|-speed)|(?<!\d)([689])\s?hp\b", s)
    if m:
        return int(next(x for x in m.groups() if x))
    if re.search(r"\bal4\b", s):
        return 4
    return None


def gearbox_compatible(text: str, mod) -> bool:
    fam_t, fam_m = gear_family(text), gear_family(mod.get("gtext", ""))
    if fam_t and fam_m and not (fam_t & fam_m):
        return False
    gt, gm = gear_count(text), mod.get("gears")
    if gt and gm and gt != gm:
        return False
    return True

def mod_matches(info, mod) -> str | None:
    """Kayıt bu modifikasyona uyuyorsa 'engine' / 'gearbox' / 'general', uymuyorsa None."""
    if info.get("awd") and mod["drive"] and "4x4" not in mod["drive"]:
        return None
    has_engine_hint = bool(info["disp"] or info["fuel"] or info["codes"] or info["hp"])
    eng_ok = None
    strong = False
    if has_engine_hint:
        code = norm(mod["code"])
        title = mod["title"].lower()
        hits, misses = 0, 0
        if info["codes"]:
            if any(c and (c in code or c in norm(title)) for c in info["codes"]):
                hits += 2
                strong = True
            elif code:
                misses += 1
        if info["disp"] and mod["disp"]:
            if any(abs(d - mod["disp"]) <= 0.06 for d in info["disp"]):
                hits += 1
                strong = True
            else:
                misses += 2
        if info["fuel"]:
            fc = mod["fclass"]
            if fc in info["fuel"] or (fc == "hybrid" and "petrol" in info["fuel"]):
                hits += 1
            else:
                misses += 2
        if info["hp"] and mod["hp"]:
            if any(abs(h - mod["hp"]) <= max(6, mod["hp"] * 0.04) for h in info["hp"]):
                hits += 1
                strong = True
            else:
                misses += 3
        eng_ok = hits > 0 and misses == 0 or hits >= 2 and misses == 1 and not info["hp"]
    gear_ok = None
    if info["gear"]:
        gc = mod["gclass"]
        gear_ok = gc in info["gear"] and gearbox_compatible(info["raw"], mod)
    if eng_ok is False or gear_ok is False:
        return None
    if eng_ok and strong:
        return "engine"
    if gear_ok:
        return "gearbox"
    return "general"


GEN_CODE_RE = re.compile(r"\b([A-Z]{1,3}\d{1,3}[A-Z]?|MK\s?\d|Mk\s?\d|[IVX]{1,4})\b")


def build_issue_index(brands_ad):
    """kronik DB'deki kayıtları autodata marka/model/nesil yapısına bağlar."""
    k = sqlite3.connect(KR.as_uri() + "?mode=ro", uri=True)
    k.row_factory = sqlite3.Row
    rows = k.execute("""
        SELECT ci.*, sv.episode_number AS ep FROM chronic_issues ci
        LEFT JOIN source_videos sv ON sv.id = ci.first_source_video_id""").fetchall()
    counts = dict(k.execute("""SELECT chronic_issue_id, count(*) FROM (
        SELECT DISTINCT chronic_issue_id,source_video_id,timestamp_seconds,timestamp_url,quote_summary
        FROM chronic_issue_mentions) GROUP BY chronic_issue_id"""))
    profiles = k.execute("SELECT * FROM engine_transmission_profiles").fetchall()
    links = defaultdict(list)
    for r in k.execute("""SELECT n.profile_id, n.timestamp_url, sv.episode_number FROM engine_transmission_notes n
                          JOIN source_videos sv ON sv.id = n.source_video_id ORDER BY sv.episode_number"""):
        if len(links[r[0]]) < 6:
            links[r[0]].append([r[1], r[2]])

    k.close()
    brand_by_norm = {}
    for b in brands_ad:
        brand_by_norm.setdefault(norm(b["n"]), {"models": []})["models"].extend(b["models"])
    alias = {"mercedes": "mercedesbenz", "vw": "volkswagen", "citroen": "citroen", "landrover": "landrover", "mini": "mini",
             "alfa": "alfaromeo", "chevy": "chevrolet", "rangerover": "landrover", "dsautomobiles": "ds", "skoda": "skoda"}

    per_gen = defaultdict(list)   # gen_id -> [(issue_dict, scope_hint, info)]
    stats = {"issue_total": len(rows), "issue_matched": 0}
    for r in rows:
        bn = norm(r["raw_make"])
        b = brand_by_norm.get(bn) or brand_by_norm.get(alias.get(bn, ""))
        if not b:
            continue
        raw_model = r["raw_model"] or ""
        parts = [p.strip() for p in re.split(r"[/,]| ve ", raw_model) if p.strip()]
        target_models = []
        code_gens = []
        for p in parts:
            pn = norm(p)
            if not pn or pn == "genel":
                continue
            variants = {pn, pn.replace("series", "class"), pn.replace("class", "series")}
            found = [m for m in b["models"] if m["_norm"] in variants or m["_norm2"] in variants]
            if not found:
                found = [m for m in b["models"] if len(m["_norm"]) >= 2 and (pn.startswith(m["_norm"]) and len(m["_norm"]) >= len(pn) - 3)]
            if not found:
                # model alanında doğrudan kasa kodu (ör. W212, E90)
                for m in b["models"]:
                    for g in m["g"]:
                        if g["c"] and pn in [norm(x) for x in g["c"].split(",")]:
                            code_gens.append((m, g, "gen"))
            target_models += found
        if not target_models and not code_gens:
            continue
        hint = f"{r['raw_generation_or_years'] or ''} {raw_model}"
        codes = {norm(c) for c in GEN_CODE_RE.findall(hint)}
        y0, _ = years(r["raw_generation_or_years"])
        ys = [int(y) for y in re.findall(r"(?:19|20)\d{2}", r["raw_generation_or_years"] or "")]
        current_hint = re.search(r"(?i)güncel|guncel|sıfır|sifir|yeni kasa", r["raw_generation_or_years"] or "")
        matched = list(code_gens)
        for m in target_models:
            gens = m["g"]
            mcodes = codes - {m["_norm"], m["_norm2"]}
            sel = [g for g in gens if g["c"] and mcodes & {norm(x) for x in re.split(r"[,/]", g["c"])}]
            # Golf VII gibi nesil adlarını ayrı bir sözcük olarak eşleştir.
            if not sel:
                numerals = {x for x in mcodes if re.fullmatch(r"[ivx]+", x)}
                if numerals:
                    sel = [g for g in gens if numerals.intersection(g["n"].split("(")[0].lower().split())]
            scope = "gen"
            if not sel and ys:
                lo, hi = min(ys), max(ys)
                sel = [g for g in gens if (g["_y0"] or 0) <= hi and (g["_y1"] or 9999) >= lo]
            if not sel and current_hint:
                sel = [g for g in gens if g["_y1"] is None]
            if not sel:
                if mcodes or ys or current_hint:
                    continue  # nesil/yıl belirtilmiş ama bu modelde karşılığı yok
                sel, scope = gens, "model"
            matched += [(m, g, scope) for g in sel]
        info = parse_powertrain_text(r["raw_engine_or_transmission"])
        issue = {
            "id": r["id"], "title": r["title"], "desc": r["description"], "cat": r["category"], "sev": r["severity"],
            "km": r["typical_mileage"], "cost": r["estimated_cost_note"], "fix": r["prevention_or_fix"],
            "cnt": counts.get(r["id"], 1), "url": r["first_timestamp_url"], "ep": r["ep"],
            "gy": r["raw_generation_or_years"], "et": r["raw_engine_or_transmission"],
        }
        stats["issue_matched"] += 1
        for t in matched:
            per_gen[t[1]["id"]].append((issue, t[2], info))
    return per_gen, profiles, links, stats


GEAR_PROFILE = [
    (r"robotiz|etg|bmp|\bmta\b|\bamt\b|dq200|dq250|dq381|dq500|dl382|dl501|dsg|s.?tronic|pdk|7dct|dct|edc|powershift|dualogic|tct|dcs", "dsg"),
    (r"cvt|multitronic|xtronic|lineartronic", "cvt"),
    (r"8hp|6hp|9hp|eat|aisin|tronic|steptronic|tiptronic|otomatik|tork|at\d", "auto"),
    (r"manuel|manual", "manual"),
]
GEAR_COUNT = {"dq200": 7, "dq250": 6, "dq381": 7, "dq500": 7, "dl382": 7, "dl501": 7, "8hp": 8, "6hp": 6, "9hp": 9,
              "eat6": 6, "eat8": 8, "7gtronic": 7, "9gtronic": 9, "5gtronic": 5, "7dct": 7, "7dct300": 7}


def profile_matcher(p):
    name = p["name"]
    nn = norm(name)
    makers = {norm(x.split("(")[0]) for x in re.split(r"[,()]", p["manufacturers"] or "") if x.strip()}
    makers.discard("")
    if p["component_type"] == "engine":
        info = parse_powertrain_text(name)
        tokens = [t for t in re.findall(r"[a-z]+", name.lower()) if len(t) >= 3 and t not in ("dizel", "benzin", "benzinli", "motor", "turbo", "hibrit", "bmw", "mercedes")]
        return {"type": "engine", "makers": makers, "info": info, "tokens": tokens, "name": name}
    gclass = next((c for pat, c in GEAR_PROFILE if re.search(pat, name.lower())), None)
    gears = next((v for k, v in GEAR_COUNT.items() if k in nn), None)
    if gears is None:
        m = re.search(r"(\d+)\s*(?:ileri|vites|speed|hp\b|g-)", name.lower())
        gears = int(m.group(1)) if m else None
    return {"type": "transmission", "makers": makers, "info": parse_powertrain_text(name), "gclass": gclass, "gears": gears, "name": name}


def maker_matches(pm, brand_norm):
    # Birkaç harflik marka adlarını başka üreticilerin adlarında arama (AC, DS vb.).
    return any(mk == brand_norm or (len(brand_norm) >= 4 and mk.startswith(brand_norm))
               or (mk == "mercedes" and brand_norm == "mercedesbenz") for mk in pm["makers"])


def profile_fits(pm, mod, brand_norm) -> bool:
    if not maker_matches(pm, brand_norm):
        return False
    if pm["type"] == "engine":
        info = pm["info"]
        if info["hp"] and mod["hp"] and not any(abs(h - mod["hp"]) <= max(6, mod["hp"] * 0.04) for h in info["hp"]):
            return False
        code = norm(mod["code"])
        if info["codes"]:
            return any(c in code or c in norm(mod["title"]) for c in info["codes"])
        if not info["disp"]:
            return False
        if not any(abs(d - (mod["disp"] or 0)) <= 0.06 for d in info["disp"]):
            return False
        title = mod["title"].lower()
        fam = [t for t in pm["tokens"] if not re.match(r"^\d", t)]
        if fam:
            return any(t in title.replace("-", "") or t in title for t in fam)
        return bool(info["fuel"]) and mod["fclass"] in info["fuel"]
    # Motor içeren aktarma profillerini her şanzımana genelleme.
    if (pm["info"]["disp"] or pm["info"]["fuel"]) and not mod_matches(pm["info"], mod):
        return False
    if not pm["gclass"] or pm["gclass"] != mod["gclass"]:
        return False
    return gearbox_compatible(pm["name"], mod)



# ------------------------------------------------------------------ gor3a/vehicle-makes-models ile tamamlama

GOR3A = ROOT / "vehicle-makes-models" / "data" / "json"
G_KEY_TR = {
    "Cylinders": "Silindir", "Displacement": "Motor hacmi", "Power": "Güç", "Torque": "Tork", "Fuel System": "Yakıt sistemi",
    "Fuel": "Yakıt", "Fuel capacity": "Yakıt deposu", "Top Speed": "Azami hız", "Acceleration 0-62 Mph (0-100 kph)": "0-100 km/s hızlanma",
    "Drive Type": "Çekiş", "Gearbox": "Şanzıman", "Front": "Ön", "Rear": "Arka", "Length": "Uzunluk", "Width": "Genişlik",
    "Height": "Yükseklik", "Wheelbase": "Dingil mesafesi", "Front/rear Track": "Ön/arka iz genişliği", "Ground Clearance": "Yerden yükseklik",
    "Cargo Volume": "Bagaj hacmi", "Aerodynamics (Cd)": "Sürtünme katsayısı (Cd)", "Turning circle": "Dönüş çapı",
    "Unladen Weight": "Boş ağırlık", "Gross Weight Limit": "Azami ağırlık", "Tire Size": "Lastik ölçüsü", "Combined": "Karma tüketim",
    "City": "Şehir içi tüketim", "Highway": "Şehir dışı tüketim", "CO2 Emissions": "CO2 emisyonu", "Range": "Menzil",
    "Electrical motor power": "Elektrik motoru gücü", "Total maximum power": "Toplam azami güç", "Nominal Capacity": "Batarya kapasitesi",
}
G_SEC_TR = {"ENGINE SPECS": "Motor", "PERFORMANCE SPECS": "Performans", "TRANSMISSION SPECS": "Aktarma", "BRAKES SPECS": "Frenler",
            "TIRES SPECS": "Lastikler", "DIMENSIONS": "Boyutlar", "WEIGHT SPECS": "Ağırlık", "FUEL ECONOMY (NEDC)": "Yakıt tüketimi (NEDC)",
            "FUEL ECONOMY (WLTP)": "Yakıt tüketimi (WLTP)", "POWER SYSTEM SPECS": "Elektrik sistemi"}
G_FUEL = {"gasoline": "Benzin", "diesel": "Dizel", "electric": "Elektrik", "hybrid gasoline": "Benzin / elektrik",
          "hybrid diesel": "Dizel / elektrik", "plug-in hybrid": "Benzin / elektrik", "lpg": "Benzin / LPG"}
G_FUEL.update({"petrol": "Benzin", "regular gasoline": "Benzin", "natural gas": "Doğal gaz",
               "hybrid": "Hibrit", "mild hybrid": "Hafif hibrit", "mild hybrid diesel": "Dizel / hafif hibrit",
               "plug-in hybrid": "Şarj edilebilir hibrit", "ethanol": "Etanol", "unknown": None})
G_DRIVE = {"front wheel drive": "Önden çekiş", "rear wheel drive": "Arkadan itiş", "all wheel drive": "Dört çeker (4x4)",
           "four wheel drive": "Dört çeker (4x4)", "4x4": "Dört çeker (4x4)"}
G_TRANS_TOKENS = re.compile(r"\s*\b(\d+\s?(?:AT|MT|DCT|AMT|DSG|A|M)|e-?CVT|CVT|AWD|FWD|RWD|4WD|4x4|xDrive|sDrive|4MOTION|quattro|4MATIC|ALL4|Automatic|Manual)\b", re.I)
NON_PASS_NAME = re.compile(r"\b(Van|Pickup|Pick-up|Pick up|Chassis|Cab|Truck|Bus|Minibus|Panel|Kombi Van|Crew Cab|Double Cab)\b", re.I)


def g_trans_label(t):
    if not t:
        return "Belirtilmemiş"
    m = re.match(r"(\d+)-speed\s+(manual|automatic)\s*(.*)", t, re.I)
    if m:
        return f"{m.group(1)} ileri {'manuel' if m.group(2).lower() == 'manual' else 'otomatik'} {m.group(3)}".strip()
    return t.replace("automatic", "otomatik").replace("manual", "manuel").replace("Single speed", "Tek vitesli")


# Birimi tam eşleştir. "mph" metreye, "lbs" litreye, "mpg" metreye dönüşmemeli.
METRIC = {
    "Top Speed": "km/h", "Unladen Weight": "kg", "Gross Weight Limit": "kg",
    "Length": "mm", "Width": "mm", "Height": "mm", "Wheelbase": "mm", "Ground Clearance": "mm",
    "Cargo Volume": "L", "Fuel capacity": "L", "Turning circle": "m", "Range": "km",
    "City": "L/100km", "Highway": "L/100km", "Combined": "L/100km", "Displacement": "cm3",
}


def g_clean_val(key, v):
    v = v.strip()
    if key == "Fuel":
        return G_FUEL.get(v.lower(), v) or "Belirtilmemiş"
    if key == "Drive Type":
        return G_DRIVE.get(v.lower(), v)
    if key == "Gearbox":
        return g_trans_label(v)
    if key == "Power":
        m = re.search(r"([\d.]+ HP @ [\d-]+ RPM)", v)
        return m.group(1).replace("HP", "bg").replace("RPM", "d/dk") if m else v
    if key == "Torque":
        m = re.search(r"([\d.]+ Nm(?: @ [\d-]+ RPM)?)", v)
        return m.group(1).replace("RPM", "d/dk") if m else v
    unit = METRIC.get(key)
    if unit:
        match = re.search(r"(?:^|\()([\d.,]+(?:\s*[-–]\s*[\d.,]+)?)\s*" + re.escape(unit) + r"(?=\s|\)|$)", v, re.I)
        if match:
            number = re.sub(r"(?<=\d),(?=\d{3}\b)", "", match[1])
            return number + " " + unit
    return v


def clean_sections(sections):
    result = []
    for sec, rows in sections:
        clean = [[KEY_TR.get(k, k), tr_val(v.strip())] for k, v in rows
                 if v.strip().casefold() not in {"", "log in to see.", "n/a"}]
        if clean:
            result.append([SEC_TR.get(sec, sec), clean])
    return result


# Bunlar veri kontrol eşikleri. Uç değerleri tahminle düzeltmek yerine incelemeye ayır.
CHECK_RANGES = {
    "Azami hız": (5, 550), "Uzunluk": (1500, 9000), "Genişlik": (750, 3500),
    "Yükseklik": (700, 4000), "Dingil mesafesi": (1000, 6500), "Boş ağırlık": (200, 8000),
    "Azami ağırlık": (200, 16000), "Motor hacmi": (40, 16000), "Tork": (1, 7000),
}


def check_specs(t, sections):
    review = {}
    start, end = years(t["y"])
    if end and start > end:
        review["reversed_years"] = t["y"]
        t["y"] = ""
    length = None
    for sec, pairs in sections:
        for pair in pairs:
            key, val = pair
            if "reversed_years" in review and key in ("Üretim başlangıcı", "Üretim sonu"):
                pair[1] = "Kaynak tarihleri çelişkili"
            if key not in CHECK_RANGES:
                continue
            number = re.match(r"^(\d+(?:\.\d+)?)\s", val)
            if not number:
                continue
            x = float(number[1])
            if key == "Uzunluk":
                length = x
            lo, hi = CHECK_RANGES[key]
            if not lo <= x <= hi or (key == "Dingil mesafesi" and length and length >= 1500 and x > length):
                review[key] = val
                pair[1] = "Kaynak değeri doğrulanamadı"
    if review:
        t["review"] = review


def remove_duplicates(payload, totals):
    # Yalnız aynı kasa ve motorda tüm görünen teknik alanları eşit kayıtlar.
    # Kaynak kimlikleri bırakılır, eski adresler geçerliliğini korur.
    for e in payload["engines"]:
        seen, ts, raw = {}, [], []
        for t, m in zip(e["t"], e["_raw"], strict=True):
            key = (t["n"], t["d"], t["y"], t["title"], str(payload["specs"][t["id"]]))
            if key in seen:
                seen[key].setdefault("aliases", []).append(t["id"])
                if "source_id" in t:
                    seen[key].setdefault("alias_sources", []).append(t["source_id"])
                del payload["specs"][t["id"]]
                totals["merged_versions"] += 1
                continue
            seen[key] = t
            check_specs(t, payload["specs"][t["id"]])
            ts.append(t)
            raw.append(m)
        e["t"], e["_raw"] = ts, raw


def merge_gor3a(brands_ad, gen_payload, totals):
    if not GOR3A.exists():
        return
    by_norm = {norm(b["n"]): b for b in brands_ad}
    next_id = {"b": 900000, "m": 900000, "g": 9000000, "mod": 90000000}

    def nid(k):
        next_id[k] += 1
        return next_id[k]

    # SQLite kimlikleri, tam kaynak dizisinden gelir. Filtreler kimlikleri kaydırmaz.
    source_id = 0
    for f in sorted(GOR3A.glob("*.json")):
        if f.name == "all.json":
            continue
        doc = json.loads(f.read_text())
        for mk in doc.get("makes", []):
            bname = mk["name"]
            b = by_norm.get(norm(bname))
            if b is None:
                b = {"id": nid("b"), "n": bname, "models": [], "_src": "gor3a"}
                brands_ad.append(b)
                by_norm[norm(bname)] = b
                totals["gor3a_brands"] += 1
            for mo in mk.get("models", []):
                mn = norm(mo["name"])
                variants = {mn, mn.replace("series", "class"), mn.replace("class", "series")}
                mout = next((m for m in b["models"] if m["_norm"] in variants or m["_norm2"] in variants), None)
                if mout is None:
                    # "3 Series Gran Turismo" gibi alt adlar: autodata bunları ana modelin nesilleri olarak tutar
                    pref = [m for m in b["models"] if m.get("src") != "gor3a" and len(m["_norm"]) >= 2
                            and mo["name"].lower().startswith(m["n"].lower() + " ")]
                    mout = max(pref, key=lambda m: len(m["_norm"]), default=None)
                new_model = mout is None
                if new_model:
                    mout = {"id": nid("m"), "n": mo["name"], "y": "", "g": [], "_norm": mn, "_norm2": mn, "src": "gor3a"}
                existing_y0 = [g["_y0"] for g in mout["g"] if g["_y0"]]
                added = 0
                for ge in mo.get("generations", []):
                    offset = source_id
                    source_id += len(ge.get("engines") or [])
                    gname = ge["name"]
                    if NON_PASS_NAME.search(gname) or NON_PASS_NAME.search(ge.get("bodyType") or ""):
                        continue
                    y0, y1 = ge.get("yearStart"), ge.get("yearEnd")
                    if not new_model and y0 and any(abs(y0 - x) <= 1 for x in existing_y0):
                        continue  # bu dönem autodata'da zaten var
                    if not ge.get("engines"):
                        continue
                    gid = nid("g")
                    engines, specs = {}, {}
                    for original_id, en in enumerate(ge["engines"], offset+1):
                        modid = nid("mod")
                        label = en["label"]
                        ename = re.sub(r"\s{2,}", " ", G_TRANS_TOKENS.sub("", label)).strip()
                        ename = ename.replace("HP)", "bg)")
                        fuel = G_FUEL.get((en.get("fuelType") or "").lower(), en.get("fuelType"))
                        e = engines.setdefault((ename.lower(), fuel), {"n": ename, "code": None, "fuel": fuel,
                                                                       "hp": int(en["powerHp"]) if en.get("powerHp") else None, "t": [], "_raw": []})
                        drive = G_DRIVE.get((en.get("drivetrain") or "").lower(), en.get("drivetrain"))
                        e["t"].append({"id": modid, "source_id": original_id, "n": g_trans_label(en.get("transmission")), "d": drive,
                                       "y": f"{y0 or ''} - {y1 or ''}".strip(), "title": label})
                        tr = (en.get("transmission") or "").lower()
                        e["_raw"].append({"id": modid, "title": label, "code": "", "hp": en.get("powerHp"),
                                          "disp": round(en["displacementCc"] / 1000, 1) if en.get("displacementCc") else None,
                                          "fclass": "diesel" if "diesel" in (en.get("fuelType") or "").lower() else
                                                    "electric" if (en.get("fuelType") or "").lower() == "electric" else
                                                    "hybrid" if "hybrid" in (en.get("fuelType") or "").lower() else "petrol",
                                          "gclass": gearbox_class(tr.replace("-speed", " gears,"), label), "gtext": f"{tr} {label}", "gears": int(num(tr, r"(\d+)-speed") or 0) or None,
                                          "drive": "All wheel drive (4x4)" if "all" in (en.get("drivetrain") or "").lower() or "four" in (en.get("drivetrain") or "").lower() else en.get("drivetrain")})
                        secs = defaultdict(list)
                        for k, v in (en.get("specs") or {}).items():
                            if k.startswith(("rdw/", "eea/")) or " / " not in k:
                                continue
                            sec, key = k.split(" / ", 1)
                            secs[G_SEC_TR.get(sec, sec.title())].append([G_KEY_TR.get(key, key), tr_val(g_clean_val(key, v))])
                        specs[modid] = [["Genel bilgiler", [["Marka", bname], ["Model", mo["name"]], ["Nesil", gname],
                                                            ["Versiyon", label], ["Üretim", f"{y0 or '?'} - {y1 or 'günümüz'}"],
                                                            ["Kasa tipi", ge.get("bodyType") or "—"]]]] + [[s_, r_] for s_, r_ in secs.items()]
                    g = {"id": gid, "n": strip_brand(gname, bname), "c": None, "y": f"{y0 or ''} - {y1 or ''}".strip(),
                         "img": False, "e": len(engines), "_y0": y0, "_y1": y1, "src": "gor3a"}
                    mout["g"].append(g)
                    gen_payload[gid] = {"g": g, "engines": list(engines.values()), "specs": specs,
                                        "brand": {"id": b["id"], "n": bname}, "model": {"id": mout["id"], "n": mout["n"]}}
                    added += 1
                if added:
                    totals["gor3a_gens"] += added
                    mout["g"].sort(key=lambda x: (x["_y0"] or 0, x["n"]), reverse=True)
                    mout["gens"] = len(mout["g"])
                    mout["total"] = sum(sum(len(e["t"]) for e in gen_payload[x["id"]]["engines"]) for x in mout["g"])
                    if not mout.get("img"):
                        imgs = [x["id"] for x in mout["g"] if x["img"]]
                        mout["img"] = imgs[0] if imgs else None
                    y0s = [x["_y0"] for x in mout["g"] if x["_y0"]]
                    if y0s:
                        open_end = any(x["_y1"] is None for x in mout["g"])
                        y1s = [x["_y1"] for x in mout["g"] if x["_y1"]]
                        mout["y"] = f"{min(y0s)} - {'' if open_end else max(y1s or y0s)}".strip()
                    if new_model:
                        b["models"].append(mout)
                        totals["gor3a_models"] += 1
    for b in brands_ad:
        b["models"].sort(key=lambda m: m["n"].lower())
    brands_ad[:] = [b for b in brands_ad if b["models"]]

# ------------------------------------------------------------------ ana akış

def main():
    pages, children = load_autodata()
    if not pages or not KR.is_file():
        raise RuntimeError("Kaynak veriler bulunamadı")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "brand").mkdir(parents=True)
    (OUT / "gen").mkdir(parents=True)

    brands_ad = []
    gen_payload = {}
    brand_urls = sorted([u for u, p in pages.items() if p["kind"] == "brand"], key=lambda u: pages[u]["ord"] or 0)
    totals = defaultdict(int)
    for burl in brand_urls:
        bp = pages[burl]
        bname = bp["meta"]["name"]
        bid = pid(burl)
        bout = {"id": bid, "n": bname, "models": []}
        for murl in children.get(burl, []):
            mp = pages[murl]
            mname = mp["meta"]["label"]
            mid = pid(murl)
            mout = {"id": mid, "n": mname, "y": mp["meta"].get("years", ""), "g": [], "_norm": norm(mname),
                    "_norm2": norm(mname.replace("Series", "Serisi").replace("Class", "Sınıfı"))}
            for gurl in children.get(murl, []):
                gp = pages[gurl]
                if not gp["ok"]:
                    continue
                gid = pid(gurl)
                gtitle = strip_brand(gp["meta"]["title"], bname)
                engines = {}
                specs = {}
                body_types = set()
                for modurl in children.get(gurl, []):
                    mdp = pages[modurl]
                    if not mdp["ok"] or not mdp["data"]:
                        continue
                    sm = spec_map(mdp["data"]["sections"])
                    body_types.add((sm.get("Body type") or "").lower())
                    modid = pid(modurl)
                    title = mdp["meta"]["title"]
                    code = (sm.get("Engine Model/Code") or "").strip()
                    hp = num(sm.get("System power"), r"(\d+)\s*Hp") or num(sm.get("Power"), r"(\d+)\s*Hp")
                    # Hibritte içten yanmalı motor gücünü toplam sistem gücü diye gösterme.
                    if not sm.get("System power") and re.search("Hybrid|Electric Vehicle", sm.get("Powertrain Architecture", ""), re.I):
                        hp = num(title, r"\((\d+)\s*Hp\)") or hp
                    fuel = sm.get("Fuel Type")
                    disp_cc = num(sm.get("Engine displacement"), r"(\d+)\s*cm")
                    gb = sm.get("Number of gears and type of gearbox")
                    ename = engine_name(title)
                    key = (code.lower(), ename.lower(), fuel)
                    e = engines.setdefault(key, {"n": ename, "code": code or None, "fuel": tr_val(fuel) if fuel else None,
                                                 "hp": int(hp) if hp else None, "t": [], "_raw": []})
                    gl = gearbox_label(gb)
                    drive = tr_val(sm.get("Drive wheel")) if sm.get("Drive wheel") else None
                    y = mdp["meta"].get("years", "")
                    e["t"].append({"id": modid, "n": gl, "d": drive, "y": y, "title": title})
                    e["_raw"].append({"id": modid, "title": title, "code": code, "hp": hp,
                                      "disp": round(disp_cc / 1000, 1) if disp_cc else None, "fclass": fuel_class(fuel),
                                      "gclass": gearbox_class(gb, title), "drive": sm.get("Drive wheel"), "gtext": f"{gb or ''} {title}", "gears": int(num(gb, r"(\d+)\s*gears") or 0) or None})
                    specs[modid] = clean_sections(mdp["data"]["sections"])
                if not engines:
                    continue
                if not any(is_passenger(bt) for bt in body_types):
                    totals["skipped_non_passenger"] += 1
                    continue
                y0, y1 = years(gp["meta"].get("years"))
                has_img = (IMG / "gen" / f"{gid}.jpg").exists()
                g = {"id": gid, "n": gtitle, "c": gen_code(gp["meta"]["title"]), "y": gp["meta"].get("years", ""),
                     "img": has_img, "e": len(engines), "_y0": y0, "_y1": y1}
                mout["g"].append(g)
                gen_payload[gid] = {"g": g, "engines": list(engines.values()), "specs": specs, "brand": {"id": bid, "n": bname},
                                    "model": {"id": mid, "n": mname}}
            if mout["g"]:
                mout["g"].sort(key=lambda x: (x["_y0"] or 0, x["n"]), reverse=True)
                mout["gens"] = len(mout["g"])
                mout["total"] = sum(sum(len(e["t"]) for e in gen_payload[x["id"]]["engines"]) for x in mout["g"])
                imgs = [x["id"] for x in mout["g"] if x["img"]]
                mout["img"] = imgs[0] if imgs else None
                if not mout["y"]:
                    y0s = [x["_y0"] for x in mout["g"] if x["_y0"]]
                    open_end = any(x["_y1"] is None for x in mout["g"])
                    y1s = [x["_y1"] for x in mout["g"] if x["_y1"]]
                    if y0s:
                        mout["y"] = f"{min(y0s)} - {'' if open_end else max(y1s or y0s)}".strip()
                bout["models"].append(mout)
        if bout["models"]:
            brands_ad.append(bout)

    merge_gor3a(brands_ad, gen_payload, totals)
    per_gen, profiles, plinks, stats = build_issue_index(brands_ad)
    pms = [(p, profile_matcher(p)) for p in profiles]

    by_maker = {}
    # nesil dosyaları
    for gid, P in gen_payload.items():
        bnorm = norm(P["brand"]["n"])
        remove_duplicates(P, totals)
        if bnorm not in by_maker:
            by_maker[bnorm] = [(p,pm) for p,pm in pms if maker_matches(pm,bnorm)]
        all_mods = [m for e in P["engines"] for m in e["_raw"]]
        issues_out = []
        seen = set()
        for issue, scope, info in per_gen.get(gid, []):
            k = issue["id"]
            if k in seen:
                continue
            seen.add(k)
            hits = {}
            for m in all_mods:
                res = mod_matches(info, m)
                if res:
                    hits[m["id"]] = res
            if not hits:
                continue
            kinds = set(hits.values())
            sc = "engine" if "engine" in kinds else "gearbox" if "gearbox" in kinds else scope
            mods = None if len(hits) == len(all_mods) else sorted(hits)
            issues_out.append({**issue, "scope": sc, "mods": mods})
        notes_out = []
        for p, pm in by_maker[bnorm]:
            ids = [m["id"] for m in all_mods if profile_fits(pm, m, bnorm)]
            if ids:
                notes_out.append({"id": p["id"], "name": p["name"], "type": p["component_type"], "rel": p["reliability_rating"],
                                  "summary": p["summary"], "issues": p["known_issues_summary"], "cnt": p["mention_count"],
                                  "links": plinks.get(p["id"], []), "mods": None if len(ids) == len(all_mods) else ids})
        notes_out.sort(key=lambda n: -n["cnt"])
        notes_out = notes_out[:40]
        g = P["g"]
        out = {"id": gid, "n": g["n"], "c": g["c"], "y": g["y"], "img": g["img"], "brand": P["brand"], "model": P["model"],
               "src": g.get("src", "autodata"),
               "engines": [{k: v for k, v in e.items() if not k.startswith("_")} for e in P["engines"]],
               "specs": P["specs"], "issues": issues_out, "notes": notes_out}
        (OUT / "gen" / f"{gid}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
        totals["gens"] += 1
        totals["mods"] += len(all_mods)
        totals["gens_with_issues"] += bool(issues_out)
        totals["issue_links"] += len(issues_out)

    brands_index = []
    for b in brands_ad:
        for m in b["models"]:
            m["total"] = sum(len(e["t"]) for g in m["g"] for e in gen_payload[g["id"]]["engines"])
            for k in ("_norm", "_norm2"):
                m.pop(k, None)
            for g in m["g"]:
                g.pop("_y0", None)
                g.pop("_y1", None)
        (OUT / "brand" / f"{b['id']}.json").write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")))
        brands_index.append({"id": b["id"], "n": b["n"], "models": len(b["models"]),
                             "logo": (IMG / "logo" / f"{b['id']}.png").exists()})
    brands_index.sort(key=lambda x: x["n"].lower())
    (OUT / "brands.json").write_text(json.dumps(brands_index, ensure_ascii=False, separators=(",", ":")))
    totals["brands"] = len(brands_index)
    totals["models"] = sum(x["models"] for x in brands_index)
    print(json.dumps({**totals, **stats}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    from build_catalog import build_catalog

    main()
    build_catalog()
