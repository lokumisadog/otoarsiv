-- The site id is a body/trim id, not a cross-body generation id.
CREATE TABLE makes(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE);
CREATE TABLE models(id INTEGER PRIMARY KEY, make_id INTEGER NOT NULL REFERENCES makes, name TEXT NOT NULL,
                    UNIQUE(make_id, name COLLATE NOCASE));
CREATE TABLE generations(id INTEGER PRIMARY KEY, model_id INTEGER NOT NULL REFERENCES models, name TEXT NOT NULL,
                         year_start INTEGER, year_end INTEGER, CHECK(year_start<=year_end));
CREATE TABLE bodies(id INTEGER PRIMARY KEY, generation_id INTEGER NOT NULL REFERENCES generations,
                    name TEXT NOT NULL, code TEXT, body_type TEXT, doors TEXT, year_start INTEGER, year_end INTEGER,
                    source TEXT NOT NULL CHECK(source IN ('autodata','gor3a')), CHECK(year_start<=year_end));
CREATE TABLE engines(id INTEGER PRIMARY KEY, body_id INTEGER NOT NULL REFERENCES bodies, ordinal INTEGER NOT NULL,
                     name TEXT NOT NULL, code TEXT, fuel TEXT, UNIQUE(body_id,ordinal));
CREATE TABLE versions(id INTEGER PRIMARY KEY, engine_id INTEGER NOT NULL REFERENCES engines, source_id INTEGER NOT NULL,
                      title TEXT NOT NULL, transmission TEXT, drive TEXT, year_start INTEGER, year_end INTEGER,
                      power_hp REAL, displacement_cc INTEGER, torque_nm REAL, top_speed_kmh REAL, acceleration_s REAL,
                      weight_kg REAL, length_mm INTEGER, width_mm INTEGER, height_mm INTEGER, wheelbase_mm INTEGER,
                      CHECK(year_start<=year_end), CHECK(power_hp>0), CHECK(top_speed_kmh>0));
CREATE TABLE version_aliases(old_id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL REFERENCES versions, source_id INTEGER NOT NULL);
CREATE TABLE field_names(id INTEGER PRIMARY KEY, section TEXT NOT NULL, name TEXT NOT NULL, UNIQUE(section,name));
CREATE TABLE field_values(id INTEGER PRIMARY KEY, value TEXT NOT NULL UNIQUE);
CREATE TABLE specs(version_id INTEGER NOT NULL REFERENCES versions, position INTEGER NOT NULL,
                   field_id INTEGER NOT NULL REFERENCES field_names, value_id INTEGER NOT NULL REFERENCES field_values,
                   PRIMARY KEY(version_id,position)) WITHOUT ROWID;

-- Raw labels are retained. Source vehicle IDs are in a different namespace.
CREATE TABLE chronic_issues(
  id INTEGER PRIMARY KEY, raw_make TEXT NOT NULL, raw_model TEXT, raw_generation_or_years TEXT,
  raw_engine_or_transmission TEXT, category TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
  severity TEXT, typical_mileage TEXT, estimated_cost_note TEXT, prevention_or_fix TEXT,
  first_source_video_id TEXT REFERENCES source_videos, first_timestamp_seconds INTEGER, first_timestamp_url TEXT
);
CREATE TABLE issue_mentions(id INTEGER PRIMARY KEY, issue_id INTEGER NOT NULL REFERENCES chronic_issues,
                           video_id TEXT NOT NULL REFERENCES source_videos, timestamp_seconds INTEGER,
                           timestamp_url TEXT, quote_summary TEXT);
CREATE TABLE mention_aliases(old_id INTEGER PRIMARY KEY, mention_id INTEGER NOT NULL REFERENCES issue_mentions);
CREATE TABLE issue_candidates(version_id INTEGER NOT NULL REFERENCES versions, issue_id INTEGER NOT NULL REFERENCES chronic_issues,
                              scope TEXT NOT NULL, PRIMARY KEY(version_id,issue_id)) WITHOUT ROWID;
CREATE TABLE profile_candidates(version_id INTEGER NOT NULL REFERENCES versions,
                                profile_id INTEGER NOT NULL REFERENCES engine_transmission_profiles,
                                PRIMARY KEY(version_id,profile_id)) WITHOUT ROWID;
CREATE TABLE review(entity TEXT NOT NULL, source_id INTEGER NOT NULL, reason TEXT NOT NULL, detail TEXT,
                    PRIMARY KEY(entity,source_id,reason)) WITHOUT ROWID;
CREATE TABLE audit(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX generations_by_model ON generations(model_id);
CREATE INDEX bodies_by_generation ON bodies(generation_id);
CREATE INDEX engines_by_code ON engines(code COLLATE NOCASE);
CREATE INDEX versions_by_engine ON versions(engine_id);
CREATE INDEX versions_by_power ON versions(power_hp);
CREATE INDEX mentions_by_issue ON issue_mentions(issue_id);
CREATE INDEX issues_by_id ON issue_candidates(issue_id);
CREATE INDEX profiles_by_id ON profile_candidates(profile_id);
CREATE INDEX notes_by_profile ON engine_transmission_notes(profile_id);
CREATE VIEW v_catalog AS
SELECT v.id AS version_id, a.name AS make, m.name AS model, g.name AS generation,
       b.name AS body, b.code AS body_code, b.body_type, b.doors, e.name AS engine, e.code AS engine_code,
       e.fuel, v.title, v.transmission, v.drive, v.year_start, v.year_end, v.power_hp, v.displacement_cc,
       v.torque_nm, v.top_speed_kmh, v.acceleration_s, v.weight_kg, v.length_mm, v.width_mm, v.height_mm, v.wheelbase_mm,
       b.source,v.source_id, '#/g/'||b.id||'/e/'||e.ordinal||'/t/'||v.id AS site_path
FROM versions v JOIN engines e ON v.engine_id=e.id JOIN bodies b ON e.body_id=b.id
JOIN generations g ON b.generation_id=g.id JOIN models m ON g.model_id=m.id JOIN makes a ON m.make_id=a.id;
CREATE VIEW v_specs AS SELECT s.version_id,s.position,n.section,n.name,d.value FROM specs s
 JOIN field_names n ON n.id=s.field_id JOIN field_values d ON d.id=s.value_id;
CREATE VIEW v_issues AS SELECT i.*, (SELECT count(*) FROM issue_mentions WHERE issue_id=i.id) AS mention_count,
  (SELECT count(*) FROM issue_candidates WHERE issue_id=i.id) AS candidate_count FROM chronic_issues i;
CREATE VIEW v_unmatched_issues AS SELECT * FROM v_issues WHERE candidate_count=0;
CREATE VIRTUAL TABLE version_search USING fts5(make,model,generation,body,engine,engine_code,fuel,transmission,drive,title,
                                             content='v_catalog',content_rowid='version_id',tokenize='unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE issue_search USING fts5(raw_make,raw_model,raw_generation_or_years,raw_engine_or_transmission,
                                            title,description,category,content='chronic_issues',content_rowid='id',
                                            tokenize='unicode61 remove_diacritics 2');
