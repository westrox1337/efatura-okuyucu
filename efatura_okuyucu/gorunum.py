"""Yazdırılabilir HTML fatura görünümü.

PDF için çıktıyı tarayıcıda açıp Yazdır -> "PDF olarak kaydet" deyin (kütüphane PDF üretmez).
Bu görünüm GİB'in resmi fatura şablonu değildir; hukuki belge XML'in kendisidir.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape as _e
from typing import Optional

from .models import Fatura, Taraf, Vergi

PARA_SEMBOLLERI = {"TRY": "TL", "TL": "TL", "EUR": "EUR", "USD": "USD", "GBP": "GBP"}

PROFIL_ADLARI = {
    "TEMELFATURA": "e-Fatura (Temel)",
    "TICARIFATURA": "e-Fatura (Ticari)",
    "EARSIVFATURA": "e-Arşiv Fatura",
    "IHRACAT": "e-Fatura (İhracat)",
    "YOLCUBERABERFATURA": "e-Fatura (Yolcu Beraber)",
    "KAMU": "e-Fatura (Kamu)",
    "HKS": "e-Fatura (HKS)",
}
TIP_ADLARI = {
    "SATIS": "Satış", "IADE": "İade", "TEVKIFAT": "Tevkifat", "ISTISNA": "İstisna",
    "OZELMATRAH": "Özel Matrah", "IHRACKAYITLI": "İhraç Kayıtlı", "SGK": "SGK",
}


def tr_sayi(deger: Optional[Decimal], ondalik: int = 2) -> str:
    """1234567.5 -> '1.234.567,50' (Türkçe sayı biçimi)."""
    if deger is None:
        return ""
    metin = f"{deger:,.{ondalik}f}"
    return metin.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _miktar(deger: Optional[Decimal]) -> str:
    if deger is None:
        return ""
    if deger == deger.to_integral_value():
        return tr_sayi(deger, 0)
    # en fazla 4 ondalık, sondaki sıfırlar atılır
    metin = tr_sayi(deger, 4).rstrip("0")
    return metin.rstrip(",")


def _tarih(iso: str) -> str:
    parca = iso.split("-")
    return ".".join(reversed(parca)) if len(parca) == 3 else iso


def _para(deger: Optional[Decimal], para_birimi: str) -> str:
    if deger is None:
        return ""
    return f"{tr_sayi(deger)} {PARA_SEMBOLLERI.get(para_birimi, para_birimi)}"


def _taraf_kutusu(baslik: str, t: Taraf) -> str:
    satirlar = [f"<strong>{_e(t.gorunen_ad)}</strong>"]
    adres = t.adres.metin()
    if adres:
        satirlar.append(_e(adres))
    if t.vergi_dairesi:
        satirlar.append(f"Vergi Dairesi: {_e(t.vergi_dairesi)}")
    if t.kimlik:
        satirlar.append(f"{_e(t.kimlik_tipi or 'VKN/TCKN')}: {_e(t.kimlik)}")
    for ad, deger in t.diger_kimlikler.items():
        satirlar.append(f"{_e(ad)}: {_e(deger)}")
    if t.telefon:
        satirlar.append(f"Tel: {_e(t.telefon)}")
    if t.eposta:
        satirlar.append(f"E-posta: {_e(t.eposta)}")
    if t.web:
        satirlar.append(f"Web: {_e(t.web)}")
    return f'<div class="kutu"><h3>{_e(baslik)}</h3><p>{"<br>".join(satirlar)}</p></div>'


def _yuzde(oran: Decimal) -> str:
    return format(oran.normalize(), "f").replace(".", ",")


def _vergi_adi(v: Vergi) -> str:
    ad = v.ad or v.kod or "Vergi"
    return f"{ad} %{_yuzde(v.oran)}" if v.oran is not None else ad


CSS = """
:root{--c:#1f2937;--m:#6b7280;--l:#e5e7eb;--a:#0f4c81}
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font:13px/1.45 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--c);margin:0;background:#f3f4f6}
.sayfa{max-width:210mm;margin:16px auto;background:#fff;padding:14mm;box-shadow:0 1px 6px rgba(0,0,0,.15)}
.ust{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;border-bottom:3px solid var(--a);padding-bottom:10px;margin-bottom:14px}
.ust h1{margin:0;font-size:22px;color:var(--a)}
.ust .alt{color:var(--m);margin-top:2px}
table.bilgi{border-collapse:collapse}
table.bilgi td{padding:1px 0 1px 12px;vertical-align:top}
table.bilgi td:first-child{color:var(--m);text-align:right}
.taraflar{display:flex;gap:12px;margin-bottom:14px}
.kutu{flex:1;border:1px solid var(--l);border-radius:4px;padding:8px 10px}
.kutu h3{margin:0 0 4px;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--m)}
.kutu p{margin:0}
table.kalemler{width:100%;border-collapse:collapse;margin-bottom:12px}
table.kalemler th{background:var(--a);color:#fff;text-align:left;padding:5px 6px;font-size:11.5px}
table.kalemler td{padding:5px 6px;border-bottom:1px solid var(--l);vertical-align:top}
.sag{text-align:right;white-space:nowrap}
.kucuk{color:var(--m);font-size:11.5px}
.alt-blok{display:flex;gap:16px;justify-content:space-between;align-items:flex-start}
table.toplam{border-collapse:collapse;min-width:70mm;margin-left:auto}
table.toplam td{padding:3px 6px}
table.toplam tr.genel td{border-top:2px solid var(--a);font-weight:700;font-size:15px}
table.vergi{border-collapse:collapse}
table.vergi th,table.vergi td{padding:3px 8px;border-bottom:1px solid var(--l);text-align:right}
table.vergi th:first-child,table.vergi td:first-child{text-align:left}
.notlar{margin-top:12px;border-top:1px solid var(--l);padding-top:8px;font-size:12px}
.notlar p{margin:2px 0}
.uyari{margin-top:10px;padding:6px 8px;background:#fef3c7;border:1px solid #f59e0b;border-radius:4px;font-size:12px}
.alt-yazi{margin-top:16px;color:var(--m);font-size:10.5px;border-top:1px solid var(--l);padding-top:6px}
@page{size:A4;margin:10mm}
@media print{body{background:#fff}.sayfa{box-shadow:none;margin:0;padding:0;max-width:none}.uyari{display:none}}
"""


def html_metni(f: Fatura) -> str:
    """Faturayı tek dosyalık, bağımsız (CSS gömülü) HTML sayfasına çevirir."""
    pb = f.para_birimi
    baslik = PROFIL_ADLARI.get(f.profil, "Fatura")
    tip = TIP_ADLARI.get(f.tip, f.tip)

    bilgi = [("Fatura No", f.no), ("Tarih", _tarih(f.tarih) + (f" {f.saat}" if f.saat else ""))]
    if f.vade_tarihi:
        bilgi.append(("Vade", _tarih(f.vade_tarihi)))
    if tip:
        bilgi.append(("Fatura Tipi", tip))
    if f.siparis_no:
        bilgi.append(("Sipariş No", f.siparis_no))
    if f.irsaliyeler:
        bilgi.append(("İrsaliye", ", ".join(f.irsaliyeler)))
    if f.kur is not None and pb != "TRY":
        bilgi.append(("Döviz Kuru", tr_sayi(f.kur, 4)))
    bilgi_html = "".join(f"<tr><td>{_e(a)}</td><td>{_e(b)}</td></tr>" for a, b in bilgi)

    satirlar = []
    for i, k in enumerate(f.kalemler, 1):
        kdv = k.kdv
        iskonto = ""
        if k.iskonto_tutari:
            oran = f" (%{_yuzde(k.iskonto_orani)})" if k.iskonto_orani else ""
            iskonto = f"{tr_sayi(k.iskonto_tutari)}{oran}"
        ad = _e(k.ad)
        if k.aciklama:
            ad += f'<div class="kucuk">{_e(k.aciklama)}</div>'
        if k.kod:
            ad += f'<div class="kucuk">Kod: {_e(k.kod)}</div>'
        satirlar.append(
            "<tr>"
            f"<td>{_e(k.sira or str(i))}</td><td>{ad}</td>"
            f'<td class="sag">{_miktar(k.miktar)} {_e(k.birim)}</td>'
            f'<td class="sag">{tr_sayi(k.birim_fiyat)}</td>'
            f'<td class="sag">{iskonto}</td>'
            f'<td class="sag">{_e(_vergi_adi(kdv)) if kdv else ""}</td>'
            f'<td class="sag">{tr_sayi(kdv.tutar) if kdv else ""}</td>'
            f'<td class="sag">{tr_sayi(k.tutar)}</td>'
            "</tr>"
        )

    vergi_satirlari = "".join(
        "<tr>"
        f"<td>{_e(_vergi_adi(v))}</td><td>{tr_sayi(v.matrah)}</td><td>{tr_sayi(v.tutar)}</td>"
        f"<td style='text-align:left'>{_e(v.muafiyet_nedeni or v.muafiyet_kodu)}</td></tr>"
        for v in f.vergiler
    )
    tevkifat_satirlari = "".join(
        f"<tr><td>{_e(_vergi_adi(v))}</td><td>{tr_sayi(v.matrah)}</td><td>{tr_sayi(v.tutar)}</td><td></td></tr>"
        for v in f.tevkifatlar
    )
    vergi_tablosu = ""
    if vergi_satirlari or tevkifat_satirlari:
        ek = f"<tr><th colspan='4' style='text-align:left'>Tevkifat</th></tr>{tevkifat_satirlari}" if tevkifat_satirlari else ""
        vergi_tablosu = (
            "<table class='vergi'><tr><th>Vergi</th><th>Matrah</th><th>Tutar</th><th></th></tr>"
            f"{vergi_satirlari}{ek}</table>"
        )

    t = f.toplamlar
    toplam_satirlari = []

    def ekle(etiket: str, deger: Optional[Decimal], sinif: str = "") -> None:
        if deger is not None:
            toplam_satirlari.append(
                f"<tr class='{sinif}'><td>{etiket}</td><td class='sag'>{_para(deger, pb)}</td></tr>"
            )

    ekle("Mal/Hizmet Toplamı", t.kalem_toplami)
    ekle("Toplam İskonto", t.iskonto_toplami if t.iskonto_toplami else None)
    ekle("Toplam Artırım", t.artirim_toplami if t.artirim_toplami else None)
    ekle("Vergiler Hariç Tutar", t.vergisiz_toplam)
    ekle("Hesaplanan KDV", t.kdv_toplami)
    if t.vergi_toplami is not None and t.vergi_toplami != t.kdv_toplami:
        ekle("Toplam Vergi", t.vergi_toplami)
    ekle("Vergiler Dahil Tutar", t.vergili_toplam)
    ekle("Tevkifat", t.tevkifat_toplami)
    ekle("Ödenecek Tutar", t.odenecek, "genel")

    notlar = [f"<p>{_e(n)}</p>" for n in f.notlar]
    if f.iban:
        notlar.append(f"<p>IBAN: {_e(f.iban)}</p>")
    if f.profil == "EARSIVFATURA":
        if f.gonderim_sekli == "ELEKTRONIK":
            notlar.append("<p>e-Arşiv izni kapsamında elektronik ortamda iletilmiştir.</p>")
        if f.internet_satisi:
            notlar.append("<p>Bu satış internet üzerinden yapılmıştır.</p>")
    notlar_html = f"<div class='notlar'>{''.join(notlar)}</div>" if notlar else ""

    uyari_html = ""
    if f.uyarilar:
        uyari_html = (
            "<div class='uyari'><strong>Uyarı:</strong> "
            + "; ".join(_e(u) for u in f.uyarilar)
            + "</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(baslik)} {_e(f.no)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="sayfa">
  <div class="ust">
    <div><h1>{_e(baslik)}</h1><div class="alt">ETTN: {_e(f.ettn)}</div></div>
    <table class="bilgi">{bilgi_html}</table>
  </div>
  <div class="taraflar">
    {_taraf_kutusu("Satıcı", f.satici)}
    {_taraf_kutusu("Alıcı", f.alici)}
  </div>
  <table class="kalemler">
    <thead><tr><th>#</th><th>Mal / Hizmet</th><th class="sag">Miktar</th><th class="sag">Birim Fiyat</th><th class="sag">İskonto</th><th class="sag">KDV</th><th class="sag">KDV Tutarı</th><th class="sag">Tutar</th></tr></thead>
    <tbody>{"".join(satirlar)}</tbody>
  </table>
  <div class="alt-blok">
    <div>{vergi_tablosu}</div>
    <table class="toplam">{"".join(toplam_satirlari)}</table>
  </div>
  {notlar_html}
  {uyari_html}
  <div class="alt-yazi">Para birimi: {_e(pb)}. Bu görünüm efatura-okuyucu ile XML'den üretilmiştir; GİB'in resmi şablonu değildir, hukuki belge XML dosyasıdır. PDF için tarayıcıda Yazdır &rarr; PDF olarak kaydet.</div>
</div>
</body>
</html>
"""
