# efatura-okuyucu

GİB e-Fatura ve e-Arşiv (UBL-TR 1.2) XML faturalarını okur; satıcı, alıcı, kalemler, KDV dökümü ve toplamları çıkarır; **JSON**, **CSV** ve yazdırılabilir **HTML** (tarayıcıdan PDF) üretir.
Bağımlılık yok, sadece Python standart kütüphanesi (`xml.etree`). Python 3.9+.

**Tarayıcıda dene:** https://westrox1337.github.io/efatura-okuyucu/

```python
from efatura_okuyucu import oku, json_metni, csv_metni, html_metni

f = oku("fatura.xml")

f.no                      # 'ABC2026000000042'
f.ettn                    # 'f47ac10b-58cc-4372-a567-0e02b2c3d479'
f.tarih, f.profil, f.tip  # ('2026-11-24', 'TEMELFATURA', 'SATIS')
f.satici.kimlik           # '1234567801'   (VKN ya da TCKN)
f.satici.unvan            # 'ÖRNEK MOBİLYA SANAYİ VE TİCARET ANONİM ŞİRKETİ'
f.alici.adres.metin()     # 'İnönü Sokak No:7/3 34710 Kadıköy/İstanbul Türkiye'

for k in f.kalemler:
    print(k.ad, k.miktar, k.birim, k.birim_fiyat, k.tutar, k.kdv.oran)

f.kdv_orani_dokumu        # {'20': Decimal('1280.00'), '10': Decimal('250.00')}
f.toplamlar.odenecek      # Decimal('10430.00')
f.para_birimi, f.kur      # ('TRY', None)   döviz faturasında kur da gelir

json_metni(f)             # tek fatura -> JSON nesnesi
open("fatura.html", "w", encoding="utf-8").write(html_metni(f))
```

Tutarlar `Decimal` olarak gelir (float kayması yok). JSON'da tutarlar kayıpsız olsun diye **metin** yazılır: `"10430.00"`.

## Komut satırı

```
pip install .

efatura-okuyucu fatura.xml                        # terminalde özet
efatura-okuyucu fatura.xml --json                 # JSON ekrana
efatura-okuyucu fatura.xml --json fatura.json
efatura-okuyucu fatura.xml --html fatura.html     # yazdırılabilir görünüm

# klasör: içindeki tüm .xml dosyaları (alt klasörler için -r)
efatura-okuyucu faturalar/ --csv faturalar.csv                  # fatura başına 1 satır
efatura-okuyucu faturalar/ --csv kalemler.csv --kalemler        # kalem başına 1 satır
efatura-okuyucu faturalar/ --csv excel.csv --ayirac ";" --virgul  # Türkçe Excel için
efatura-okuyucu faturalar/ --html cikti/                        # her fatura için bir .html
efatura-okuyucu faturalar/ --json hepsi.json                    # fatura listesi
```

- Klasörde bozuk bir dosya olursa hata yazılır (`HATA dosya.xml: ...`), diğerleri işlenir, çıkış kodu `1` olur.
- CSV `utf-8-sig` yazılır, Excel Türkçe karakterleri doğru açar. `=`, `+`, `-`, `@` ile başlayan metin hücreleri formül sanılmasın diye başına `'` konur.
- CSV özet sütunları: dosya, fatura_no, ettn, tarih, profil, tip, para_birimi, kur, satıcı/alıcı kimlik ve ünvan, kalem sayısı, mal/hizmet toplamı, iskonto, vergisiz toplam, KDV, tevkifat, vergili toplam, ödenecek, KDV dökümü (`%20: 1280.00; %10: 250.00`), uyarılar.

## PDF

Kütüphane PDF üretmez; HTML çıktısı yazdırmaya göre hazırlandı (A4, renkli başlıklar korunur). PDF için HTML'i tarayıcıda açıp **Yazdır → PDF olarak kaydet** yapın. Komut satırından Chrome/Edge ile de olur:

```
chrome --headless --print-to-pdf=fatura.pdf --no-pdf-header-footer fatura.html
```

Örnek çıktılar: [`ornekler/temel_satis.html`](ornekler/temel_satis.html), [`ornekler/temel_satis.json`](ornekler/temel_satis.json).

## Ne okur

| Alan | UBL-TR |
|---|---|
| Fatura no, ETTN, tarih/saat, vade | `cbc:ID`, `cbc:UUID`, `cbc:IssueDate`, `cbc:IssueTime`, `cbc:DueDate` |
| Profil, tip | `cbc:ProfileID` (TEMELFATURA, TICARIFATURA, EARSIVFATURA, IHRACAT...), `cbc:InvoiceTypeCode` (SATIS, IADE, TEVKIFAT, ISTISNA...) |
| Satıcı / alıcı | `AccountingSupplierParty` / `AccountingCustomerParty`: VKN/TCKN, ünvan veya ad-soyad, adres, vergi dairesi, telefon, e-posta, MERSİS/ticaret sicil no |
| Kalemler | `InvoiceLine`: kod, ad, miktar, birim, birim fiyat, iskonto/artırım, tutar, kalem KDV'si, kalem tevkifatı |
| KDV dökümü | `TaxTotal/TaxSubtotal`: oran, matrah, tutar, muafiyet kodu ve nedeni (ÖTV gibi diğer vergiler `vergiler` listesinde) |
| Tevkifat | `WithholdingTaxTotal` |
| Toplamlar | `LegalMonetaryTotal` |
| Para birimi, kur | `cbc:DocumentCurrencyCode`, `cac:PricingExchangeRate` |
| e-Arşiv | `AdditionalDocumentReference`: gönderim şekli (ELEKTRONIK/KAGIT), internet satışı |
| Diğer | sipariş no, irsaliye no, ödeme yöntemi, IBAN, fatura notları |

Ad alanları URI'ye göre eşlenir, önek (`cbc:`, `b:`...) önemli değildir. XML içindeki gömülü XSLT görünümü ve imza yok sayılır. Okurken tutarlılık kontrolü yapılır; sorun varsa `fatura.uyarilar` listesine yazılır (geçersiz ETTN, kalem toplamı ≠ belge toplamı, vergisiz + vergi ≠ vergili toplam). Fatura reddedilmez.

## Sınırlar

- Sadece `Invoice` belgeleri okunur. e-İrsaliye, e-Müstahsil, `CreditNote` ve zarf (`StandardBusinessDocument`) desteklenmez; zarfın içinden `Invoice`'u çıkarıp verin.
- İmza (XAdES) doğrulanmaz, VKN/TCKN algoritması kontrol edilmez, GİB şemasına karşı doğrulama yapılmaz.
- HTML, GİB'in resmi XSLT şablonu değildir; yalnızca okunur bir görünümdür. Hukuki belge XML'dir.
- Test faturaları uydurmadır: şirketler, VKN'ler ve IBAN gerçek değildir (alıcı TCKN'si yaygın bilinen test numarasıdır).
- Güvenlik: `DOCTYPE`/`ENTITY` içeren XML reddedilir.

## Test

```
pip install pytest
python -m pytest
```

Lisans: MIT
