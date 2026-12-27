"""Build a standalone, verified SQLite snapshot. Never changes source databases."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from build_site_data import ROOT, KR, AD, years, norm

GOR = ROOT / "vehicle-makes-models/data/vehicles.sqlite"
SCHEMA = Path(__file__).with_name("otoarsiv.sql")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sources(db):
    for name, path in (("kr", KR), ("ad", AD), ("gor", GOR)):
        db.execute(f"ATTACH DATABASE ? AS {name}", (path.as_uri() + "?mode=ro",))
        check(db.execute(f"PRAGMA {name}.integrity_check").fetchall() == [("ok",)], name)
        check(not db.execute(f"PRAGMA {name}.foreign_key_check").fetchone(), name)
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        db.execute("INSERT INTO source_hashes VALUES(?,?)", (name + "_sha256", digest))
    for name in ("makes", "models", "generations", "engines", "engine_specs"):
        check(db.execute(f"SELECT (SELECT count(*) FROM gor.{name})=(SELECT count(*) FROM kr.{name})").fetchone()[0]
              and not db.execute(f"SELECT * FROM gor.{name} EXCEPT SELECT * FROM kr.{name} LIMIT 1").fetchone(), name)
    check(not db.execute("""SELECT 1 FROM ad.pages c LEFT JOIN ad.pages p ON p.url=c.parent
        WHERE c.ok<>1 OR json_valid(c.data)=0 OR json_valid(c.meta)=0 OR
        (c.kind<>'brand' AND p.kind IS NOT CASE c.kind WHEN 'mod' THEN 'generation'
        WHEN 'generation' THEN 'model' WHEN 'model' THEN 'brand' END) LIMIT 1""").fetchone(), "source pages")


def archive(db):
    for name in ("source_videos", "engine_transmission_profiles", "engine_transmission_notes"):
        # Copy values into explicit tables with their original foreign keys.
        db.execute(db.execute("SELECT sql FROM kr.sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()[0])
        db.execute(f"INSERT INTO main.{name} SELECT * FROM kr.{name}")
    db.executescript(SCHEMA.read_text())
    db.executescript("""
      INSERT INTO chronic_issues SELECT id,raw_make,raw_model,raw_generation_or_years,raw_engine_or_transmission,
          category,title,description,severity,typical_mileage,estimated_cost_note,prevention_or_fix,
          first_source_video_id,first_timestamp_seconds,first_timestamp_url FROM kr.chronic_issues;
      CREATE TEMP TABLE mentions AS SELECT *, min(id) OVER (PARTITION BY chronic_issue_id,source_video_id,
        timestamp_seconds,timestamp_url,quote_summary) canonical FROM kr.chronic_issue_mentions;
      INSERT INTO issue_mentions SELECT id,chronic_issue_id,source_video_id,timestamp_seconds,timestamp_url,quote_summary
          FROM mentions WHERE id=canonical;
      INSERT INTO mention_aliases SELECT id,canonical FROM mentions WHERE id<>canonical;
      DROP TABLE mentions;
      INSERT INTO review SELECT 'issue',i.id,'engine_without_generation','kr.engines.id='||i.engine_id
          FROM kr.chronic_issues i WHERE i.engine_id IS NOT NULL AND i.generation_id IS NULL;
    """)


class Dictionary:
    def __init__(self, db, table, size):
        self.db = db
        self.cache = {}
        self.sql = f"INSERT INTO {table} VALUES(?{',?' * size})"

    def key(self, *values):
        if values not in self.cache:
            idx = len(self.cache) + 1
            self.db.execute(self.sql, (idx, *values))
            self.cache[values] = idx
        return self.cache[values]


def grouped(data):
    code = """
    const {groupGenerations}=require('./site/families.js');
    const catalog=JSON.parse(require('fs').readFileSync(process.argv[1],'utf8'));
    process.stdout.write(JSON.stringify(catalog.brands.flatMap(b=>b.models.map(m=>
      [b.id,b.n,m.id,m.n,groupGenerations(b,m)]))));
    """
    return json.loads(subprocess.check_output(["node","-e",code,str(data/"catalog.json")],cwd=ROOT))


MEASURES = [
    ("Motor hacmi","cm3"), ("Tork","Nm"), ("Azami hız","km/s(?:, Electronically limited)?"), ("0-100 km/s hızlanma","sn|s"),
    ("Boş ağırlık","kg"), ("Uzunluk","mm"), ("Genişlik","mm"), ("Yükseklik","mm"), ("Dingil mesafesi","mm"),
]
# Do not silently turn an interval, a limit or an imperial value into a point estimate.
RX = [(k,re.compile(r"^(\d+(?:\.\d+)?)\s*(?:"+unit+r")(?:\s*@.*)?$",re.I)) for k,unit in MEASURES]


def catalog(db, data):
    field, value = Dictionary(db,"field_names",2), Dictionary(db,"field_values",1)
    ids = {}
    for source_id, title, make in db.execute("""SELECT e.id,e.label,a.name FROM gor.engines e
         JOIN gor.generations g ON e.generation_id=g.id JOIN gor.models m ON g.model_id=m.id
         JOIN gor.makes a ON m.make_id=a.id"""):
        ids["gor3a",source_id] = (title,make)
    for source_id,title in db.execute("SELECT json_extract(meta,'$.id'),json_extract(meta,'$.title') FROM ad.pages WHERE kind='mod'"):
        ids["autodata",source_id] = (title,None)
    for aid,brand,mid,model,groups in grouped(data):
        db.execute("INSERT OR IGNORE INTO makes VALUES(?,?)",(aid,brand))
        db.execute("INSERT INTO models VALUES(?,?,?)",(mid,aid,model))
        for family in groups:
            fid = family["id"]
            db.execute("INSERT INTO generations VALUES(?,?,?,?,?)",(fid,mid,family["n"],*years(family["y"])))
            for g in family["variants"]:
                bid = g["id"]
                r = json.loads((data / f"gen/{bid}.json").read_text())
                db.execute("INSERT INTO bodies VALUES(?,?,?,?,?,?,?,?,?)",
                           (bid,fid,g["n"],g["c"],g.get("body"),g.get("doors"),*years(g["y"]),r["src"]))
                for ordinal,e in enumerate(r["engines"]):
                    eid = db.execute("INSERT INTO engines VALUES(NULL,?,?,?,?,?)",
                                     (bid,ordinal,e["n"],e["code"],e["fuel"])).lastrowid
                    for t in e["t"]:
                        vid = t["id"]
                        sid = t.get("source_id",vid)
                        title,maker = ids[r["src"],sid]
                        check(title == t["title"] and (not maker or norm(maker)==norm(brand)),(vid,title,maker,brand))
                        db.executemany("INSERT INTO review VALUES('version',?,?,?)",
                                       [(vid,k,v) for k,v in t.get("review",{}).items()])
                        spec_rows, vals = [], {}
                        for section,pairs in r["specs"][str(vid)]:
                            for k,v in pairs:
                                if not v.strip() or v.strip() in ("—","N/A","Log in to see.","Kaynak değeri doğrulanamadı","Kaynak tarihleri çelişkili"):
                                    continue
                                vals.setdefault(k,v)
                                spec_rows.append((vid,len(spec_rows),field.key(section,k),value.key(v)))
                        nums = []
                        for name,rx in RX:
                            match = rx.fullmatch(vals.get(name,""))
                            num = float(match[1]) if match else None
                            if num is not None and (num<=0 or (name in ("Motor hacmi","Uzunluk","Genişlik","Yükseklik","Dingil mesafesi") and not num.is_integer())):
                                db.execute("INSERT INTO review VALUES('version',?,?,?)",(vid,name,vals[name]))
                                num = None
                            nums.append(num)
                        hp = e["hp"] or None
                        named = re.search(r"\((\d+) (?:Hp|HP|bg)\)",title)
                        if named and hp and int(named[1])!=hp:
                            db.execute("INSERT INTO review VALUES('version',?,'power_conflict',?)",(vid,f"{title} / {hp}"))
                            hp = None
                        period = years(t["y"])
                        if t.get("year_conflict") or (period[1] and period[0]>period[1]):
                            db.execute("INSERT INTO review VALUES('version',?,'reversed_years',?)",
                                       (vid,t.get("year_conflict") or t["y"]))
                            period = (None,None)
                        db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (vid,eid,sid,title,None if t["n"]=="Belirtilmemiş" else t["n"],t["d"],*period,hp,*nums))
                        db.executemany("INSERT INTO specs VALUES(?,?,?,?)",spec_rows)
                        old = t.get("aliases",[])
                        for alias, original in zip(old, t.get("alias_sources",old),strict=True):
                            check(ids[r["src"],original][0]==title,("alias",alias,original))
                            db.execute("INSERT INTO version_aliases VALUES(?,?,?)",(alias,vid,original))
                for key in ("issues","notes"):
                    for rec in r[key]:
                        for vid in rec["mods"] or map(int,r["specs"]):
                            check(str(vid) in r["specs"],vid)
                            if key=="issues":
                                db.execute("INSERT INTO issue_candidates VALUES(?,?,?)",(vid,rec["id"],rec["scope"]))
                            else:
                                db.execute("INSERT INTO profile_candidates VALUES(?,?)",(vid,rec["id"]))


def build(path,data):
    db=sqlite3.connect(path,uri=True)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA cache_size=-131072")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA journal_mode=MEMORY")
        # Attach sources read-only before copying their independent archive tables.
        db.execute("CREATE TEMP TABLE source_hashes(key TEXT PRIMARY KEY,value TEXT)")
        sources(db)
        archive(db)
        db.execute("INSERT INTO main.audit SELECT * FROM temp.source_hashes")
        db.execute("DROP TABLE temp.source_hashes")
        catalog(db,data)
        db.execute("INSERT INTO review SELECT 'issue',id,'no_catalog_candidate',raw_make FROM v_unmatched_issues")
        for index in ["version_search","issue_search"]:
            db.execute(f"INSERT INTO {index}({index}) VALUES('rebuild')")
            db.execute(f"INSERT INTO {index}({index},rank) VALUES('integrity-check',1)")
        counts={name:db.execute(f"SELECT count(*) FROM main.{name}").fetchone()[0] for name in
          "makes models generations bodies engines versions version_aliases specs chronic_issues issue_mentions mention_aliases issue_candidates profile_candidates v_unmatched_issues".split()}
        check(counts["versions"]==json.loads((data/"catalog.json").read_text())["versions"],"version count")
        check(counts["bodies"]==len(json.loads((data/"engines.json").read_text())),"body count")
        check(counts["issue_mentions"]+counts["mention_aliases"]==db.execute("SELECT count(*) FROM kr.chronic_issue_mentions").fetchone()[0],"mentions")
        check(not db.execute("SELECT 1 FROM version_aliases a JOIN versions v ON a.old_id=v.id").fetchone(),"alias collision")
        check(not db.execute("SELECT 1 FROM versions WHERE id NOT IN (SELECT version_id FROM specs)").fetchone(),"missing specs")
        db.executemany("INSERT INTO audit VALUES(?,?)",counts.items())
        db.execute("ANALYZE main")
        db.commit()
        check(db.execute("PRAGMA main.integrity_check").fetchall()==[("ok",)],"integrity")
        check(not db.execute("PRAGMA main.foreign_key_check").fetchone(),"foreign keys")
        print(json.dumps(counts,indent=2))
    finally:
        db.close()


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--data",type=Path,default=ROOT/"site/data")
    args.add_argument("--output",type=Path,default=ROOT/"otoarsiv.sqlite")
    opt=args.parse_args()
    check(opt.output.resolve() not in (AD.resolve(),KR.resolve(),GOR.resolve()),"source database")
    with TemporaryDirectory(dir=opt.output.parent) as work:
        new=Path(work)/"catalog.sqlite"
        build(new,opt.data)
        new.replace(opt.output)
