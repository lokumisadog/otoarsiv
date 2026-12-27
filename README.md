# OtoArşiv

[**Araç kataloğunu aç**](https://lokumisadog.github.io/otoarsiv/)

OtoArşiv, marka ve modeller arasında klasörlerle gezebileceğiniz Türkçe bir araç kataloğudur. 390 marka, 4.667 model, 12.873 kasa ve makyaj kaydı ile 63.546 versiyon kaydı içerir.

![OtoArşiv](site/img/catalog.png)

## Kullanım

Marka → model → nesil → kasa → motor → şanzıman yolunu izleyerek teknik özelliklere ve varsa kronik sorun notlarına ulaşabilirsiniz. `Ctrl K`, `⌘ K` veya `/` ile genel aramayı açın. Örnek aramalar arasında [BMW F30](https://lokumisadog.github.io/otoarsiv/#/search/BMW%20F30), [Golf 1.6 TDI](https://lokumisadog.github.io/otoarsiv/#/search/Golf%201.6%20TDI) ve [B48A20H](https://lokumisadog.github.io/otoarsiv/#/search/B48A20H) var.

[Golf VII klasöründe](https://lokumisadog.github.io/otoarsiv/#/b/80/m/896/f/3936) üç ve beş kapılı hatchback, Variant, Alltrack ve Sportsvan seçeneklerini makyaj öncesi ve sonrası ayrı ayrı görebilirsiniz. “Golf 7” ve “Golf Mk7” aramaları da bu klasörü bulur. Tek bir kasaya sahip veya nesli ayırt edilemeyen kayıtlar doğrudan açılır.

Açık klasör içinde filtreleme yapabilir, favorilerinize kayıt ekleyebilir ve üç versiyonu yan yana karşılaştırabilirsiniz. Favoriler, son gezilenler ve görünüm tercihleri tarayıcınızda saklanır.

## Kaynaklar ve teşekkürler

OtoArşiv’deki kronik sorunlar ile motor ve şanzıman notlarını derlerken yararlandığım **#sahibinden** yayınları için [And Çetin’e](https://www.youtube.com/@andmcetin) teşekkür ederim. Araç araştırırken [And Çetin’in kendi sitesini de kullanmanızı öneririm](https://andcetin.com/#home).

Her kronik sorun için **kaynak yayın kaydına bağlantı ve sorunun konuşulduğu anın zaman damgası** yer alır. **Yayında izle** bağlantısına tıklayarak doğrudan o ana gidebilirsiniz.

Bu notlar yayınlarda paylaşılan değerlendirmeleri yansıtır. Bir araç için kayıt bulunmaması, o aracın sorunsuz olduğu anlamına gelmez.

- [Auto-Data.net](https://www.auto-data.net/tr/) araç kataloğunun, teknik özelliklerin, marka logolarının ve araç fotoğraflarının ana kaynağıdır.
- [gor3a/vehicle-makes-models](https://github.com/gor3a/vehicle-makes-models) ek marka, model, nesil ve motor kayıtlarını sağladı. Projenin ana veri kaynağı [autoevolution.com](https://www.autoevolution.com/). OtoArşiv’de bu kayıtlar filtrelendi, alanlar Türkçeye uyarlandı ve diğer katalog kayıtlarıyla eşleştirildi.
- [Inter](site/fonts/LICENSE) yazı tipi SIL Open Font License 1.1 kapsamındadır. Başlık görseli ImageGen ile üretildi.

[vehicle-makes-models veri lisansı](licenses/vehicle-makes-models-LICENSE-DATA) uyarınca bu kaynaktan uyarlanan veriler [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) ile sunulmaktadır. Bu kayıtlar [katalog verileri](site/data) içinde yer alır. Nesil dosyalarında `src` alanı `gor3a` olan kayıtlar bu kaynaktan gelir. [Kullanılan veri sürümüne](https://github.com/gor3a/vehicle-makes-models/tree/ad1d97654d7ac50b393bfeafad3b8b21f5f15657) ve [dönüştürme koduna](scripts/build_site_data.py) erişebilirsiniz. Diğer kaynakların verileri, logolar ve fotoğraflar kendi hak sahiplerine aittir.

## Yerel çalıştırma

Depoyu indirdikten sonra kök dizinde çalıştırın.

```sh
python3 -m http.server 8040 --bind 127.0.0.1 --directory site
```

Tarayıcıda [yerel kataloğu](http://127.0.0.1:8040/) açın. Site hazır JSON verilerini kullanır. Ham SQLite dosyaları depoya dahil edilmemiştir.

## SQLite

[Veri hazırlama ve örnek sorgular](SQLITE.md) dosyası yerel SQLite kataloğunu anlatır. Site ve SQLite üreticisi aynı nesil gruplama kurallarını kullanır. Kayıtları birleştirirken eski versiyon kimlikleri korunur.

## Güncelleme ve test

- `python3 scripts/build_catalog.py` mevcut marka ve nesil dosyalarından katalog ve arama dizinlerini yeniler.
- `node --test scripts/catalog.test.mjs` kayıt sayılarını ve örnek aramaları doğrular.
- `scripts/build_site_data.py` yalnızca özgün SQLite dosyaları ve ek kaynak verileri bulunan geliştirme ortamında tam veri üretimi içindir. Çalıştırıldığında mevcut `site/data/` klasörünü silip yeniden oluşturur.

`main` dalına gönderilen değişiklikler [GitHub Actions](https://github.com/lokumisadog/otoarsiv/actions/workflows/pages.yml) ile test edilir. Testler geçtiğinde yalnızca `site/` dizini GitHub Pages’te yayımlanır.
