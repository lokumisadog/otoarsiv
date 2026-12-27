# OtoArşiv SQLite kataloğu

`otoarsiv.sqlite` yerel olarak üretilen, bağımsız bir SQLite görüntüsüdür. Site aynı verinin statik JSON dosyalarını okur. Ham arşivler ve birleşik SQLite dosyası GitHub Pages’e gönderilmez.

## Kapsam ve denetim

| Veri | Kayıt |
| --- | ---: |
| Marka | 390 |
| Model | 4.667 |
| Nesil klasörü veya bağımsız kasa | 10.439 |
| Kasa ve makyaj kaydı | 12.873 |
| Kasa bazında motor seçeneği | 47.505 |
| Versiyon | 63.546 |
| Teknik alan değeri | 3.328.305 |
| Kronik sorun | 3.905 |
| Tekilleştirilmiş sorun kaynağı | 4.203 |

Üç kaynağın bütünlük ve yabancı anahtar kontrolleri geçti. `vehicles_kronik.sqlite` içindeki beş temel araç tablosu, vehicle-makes-models SQLite kopyasıyla karşılaştırıldı. Kaynakların SHA-256 değerleri ve kayıt adetleri `audit` tablosundadır. Hazırlama işlemi kaynakları salt okunur açar. Sonuç veritabanı bütünlük, ilişki ve FTS5 kontrollerinden sonra yerini alır.

### Gruplama ve birleştirme

- `makes → models → generations → bodies → engines → versions` sırasını izleyin. Aynı modelin ortak nesil veya şasi kodu saptanan kasaları gruplanır. 623 farklı modelde birden fazla kayıt içeren 1.324 grup vardır. Kod bulunmadığında kayıt tek başına kalır. Üst grup sayısı resmî nesil sayısı değildir.
- Örneğin Golf VII altında 10 kasa ve makyaj seçeneği, 215 versiyon yer alır. Golf GTI / GTD / GTE (1976) kaydında nesil kodu olmadığından kayıt ayrı tutuldu.
- Teknik özellikleri, üretim dönemi, başlığı, çekişi ve şanzımanı aynı olan 153 mükerrer versiyon birleştirildi. Önceki adresler `version_aliases` üzerinden izlenebilir. Her versiyonda `source` ile `source_id` birlikte okunmalıdır. Auto-Data için modifikasyon kimliği, gor3a için kaynak motor kimliği kullanılır.
- Aynı açıklamayı taşıyan farklı sorun kategorileri korunur. Sorun, video, zaman, bağlantı ve alıntı özeti aynı olan bir kaynak tekrarı `mention_aliases` tablosuna taşındı.

### Ölçümler ve belirsizlikler

- Metrik değer kaynakta açıkça yazıyorsa doğrudan alınır. Örneğin `107 mph (172 km/h)` için 172 km/sa, `2381 lbs (1080 kg)` için 1080 kg saklanır. Görüntüleme katmanındaki hatalı birim kısaltmaları düzeltildi. Giriş yapma uyarıları teknik değer olarak kullanılmaz.
- Aralıklı veya eşitsizlik belirten ölçümlerin metni `v_specs` içinde kalır. Tek bir sayıya indirgenemeyen değerler `v_catalog` içinde NULL olabilir. Hibritlerde sistem gücüyle tek motorun gücü ayrı değerlendirilir.
- 100 versiyonda kontrol eşiklerini aşan 112 ölçüm, iki ters tarih aralığı ve 1.666 başlık/güç farkı `review` tablosundadır. Bu farklara küçük yuvarlama farkları da dahildir. Eşikler [hazırlama kodunda](scripts/build_site_data.py) tanımlanmıştır. Sayısal alanlarda tutarsız değerler boş bırakılır. Bu kontroller tek başına bütün verilerin doğruluğunu garanti etmez.
- 745 sorun kaydında eski kaynak belirli bir nesil vermeden motor atamıştı. Bu motor kimlikleri `engine_without_generation` olarak incelemeye ayrıldı. Katalog eşleşmeleri ham açıklamalardan yeniden hesaplandı. `issue_candidates` ve `profile_candidates` kapsamı tahmin edilen bağlantılardır. Bir sorun kaydı farklı araçları kapsayabilir. 1.106 sorun belirli bir versiyonla eşleşmeden `v_unmatched_issues` içinde korunur. İnceleme kategorileri çakışabilir.
- Sorgu örneklerinde `review.source_id` ilgili varlığın yerel kimliğidir. Versiyon için `versions.id`, sorun için `chronic_issues.id` kullanılır.

## Örnek sorgular

```sql
SELECT body, doors, count(*) AS versiyon
FROM v_catalog
WHERE make = 'Volkswagen' AND model = 'Golf' AND generation = 'Golf VII'
GROUP BY body, doors ORDER BY body;

SELECT c.make, c.body, c.title, c.transmission, c.engine_code, c.site_path
FROM version_search AS f JOIN v_catalog AS c ON c.version_id = f.rowid
WHERE version_search MATCH 'Golf AND "1.6" AND TDI';

SELECT section, name, value FROM v_specs
WHERE version_id = 90000209 ORDER BY position;

SELECT i.title, i.category, x.scope, i.first_timestamp_url
FROM issue_candidates x JOIN chronic_issues i ON i.id = x.issue_id
WHERE x.version_id = 27834;

SELECT entity, reason, count(*) FROM review GROUP BY entity, reason;
```

## Yeniden üretim

Python 3.11 veya daha yeni bir sürüm, SQLite FTS5 ve Node.js gerekir. Tam üretimde `autodata/autodata.sqlite`, `vehicles_kronik.sqlite`, `vehicle-makes-models/data/vehicles.sqlite` ve aynı sürümün `data/json/` dizini bulunmalıdır. İlk komut mevcut site verilerini yeniden yazar. Yalnız birleşik veritabanını yenilemek için ikinci komut yeterlidir.

```sh
python3 scripts/build_site_data.py
python3 scripts/build_otoarsiv.py
node --test scripts/catalog.test.mjs
sqlite3 -readonly otoarsiv.sqlite 'PRAGMA integrity_check; PRAGMA foreign_key_check;'
```

Özgün kaynaklar, lisanslar ve atıflar [README](README.md) dosyasında listelenmiştir.
