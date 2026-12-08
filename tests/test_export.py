import csv
import io
import json
import os
import re
from decimal import Decimal as D

from efatura_okuyucu import csv_metni, html_metni, json_metni, oku, oku_klasor, tr_sayi

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def fatura(ad):
    return oku(os.path.join(FIX, ad))


def test_json_tek_fatura_nesne_ve_kayipsiz_tutar():
    veri = json.loads(json_metni(fatura("temel_satis.xml")))
    assert veri["no"] == "ABC2026000000042"
    assert veri["toplamlar"]["odenecek"] == "10430.00"
    assert veri["satici"]["adres"]["il"] == "İstanbul"
    assert veri["kalemler"][0]["iskonto_tutari"] == "600.00"
    assert veri["kdv_dokumu"] == {"20": "1280.00", "10": "250.00"}
    assert veri["kalemler"][2]["miktar"] == "2.5"


def test_json_birden_cok_fatura_liste_ve_turkce_karakter():
    metin = json_metni([fatura("temel_satis.xml"), fatura("tevkifat.xml")])
    assert "ÖRNEK" in metin  # ensure_ascii kapalı
    veri = json.loads(metin)
    assert [v["no"] for v in veri] == ["ABC2026000000042", "GVN2026000000019"]


def test_csv_ozet_her_fatura_bir_satir():
    liste = [(os.path.basename(y), f) for y, f in oku_klasor(FIX)]
    satirlar = list(csv.DictReader(io.StringIO(csv_metni(liste))))
    assert len(satirlar) == 4
    s = {r["fatura_no"]: r for r in satirlar}
    t = s["ABC2026000000042"]
    assert t["dosya"] == "temel_satis.xml"
    assert t["odenecek"] == "10430.00" and t["kalem_sayisi"] == "3"
    assert t["kdv_dokumu"] == "%20: 1280.00; %10: 250.00"
    assert t["satici_kimlik"] == "1234567801"
    assert s["XYZ2026000000007"]["para_birimi"] == "USD" and s["XYZ2026000000007"]["kur"] == "41.5000"
    assert s["GVN2026000000019"]["tevkifat_toplami"] == "3600.00"
    assert s["EAR2026000000187"]["alici_unvan"] == "Ayşe Örnek"


def test_csv_kalem_modu_ve_turkce_excel_bicimi():
    metin = csv_metni([fatura("temel_satis.xml")], kalemler=True, ayirac=";", virgul=True)
    satirlar = list(csv.DictReader(io.StringIO(metin), delimiter=";"))
    assert len(satirlar) == 3
    assert satirlar[0]["birim_fiyat"] == "1500,00" and satirlar[0]["kdv_orani"] == "20"
    assert satirlar[0]["iskonto_orani"] == "10,0" or satirlar[0]["iskonto_orani"].startswith("10")
    assert satirlar[2]["miktar"] == "2,5" and satirlar[2]["birim"] == "Saat"


def test_csv_formul_enjeksiyonu_etkisizlestirilir():
    f = fatura("tevkifat.xml")
    f.satici.unvan = '=HYPERLINK("http://kotu.example")'
    f.kalemler[0].ad = "+cmd"
    ozet = list(csv.DictReader(io.StringIO(csv_metni([f]))))[0]
    assert ozet["satici_unvan"].startswith("'=")
    kalem = list(csv.DictReader(io.StringIO(csv_metni([f], kalemler=True))))[0]
    assert kalem["ad"] == "'+cmd"


def test_tr_sayi():
    assert tr_sayi(D("1234567.5")) == "1.234.567,50"
    assert tr_sayi(D("0")) == "0,00"
    assert tr_sayi(D("-45.678"), 1) == "-45,7"
    assert tr_sayi(None) == ""


def test_html_icerik_ve_bagimsizlik():
    h = html_metni(fatura("temel_satis.xml"))
    assert h.startswith("<!DOCTYPE html>") and '<html lang="tr">' in h
    for beklenen in ("ABC2026000000042", "f47ac10b-58cc-4372-a567-0e02b2c3d479", "24.11.2026",
                     "10.430,00 TL", "Ofis Sandalyesi Ergonomik", "KDV %20", "6.400,00",
                     "ÖRNEK MOBİLYA", "VKN: 1234567801", "e-Fatura (Temel)", "@page"):
        assert beklenen in h, beklenen
    assert "<script" not in h and "http://" not in h.replace("https://ornek-mobilya.example", "")
    assert "<link" not in h


def test_html_profil_basliklari_ve_earsiv_ibareleri():
    h = html_metni(fatura("earsiv_internet.xml"))
    assert "e-Arşiv Fatura" in h
    assert "elektronik ortamda iletilmiştir" in h and "internet üzerinden" in h
    assert "Ayşe Örnek" in h and "TCKN: 10000000146" in h
    assert "1.019,52 TL" in h


def test_html_doviz_ve_tevkifat():
    h = html_metni(fatura("ihracat_usd.xml"))
    assert "8.900,00 USD" in h and "41,5000" in h and "Mal ihracatı" in h
    h2 = html_metni(fatura("tevkifat.xml"))
    assert "Tevkifat" in h2 and "3.600,00" in h2 and "20.400,00 TL" in h2


def test_html_kullanici_verisini_kacirir():
    f = fatura("tevkifat.xml")
    f.satici.unvan = '<script>alert("x")</script>'
    f.notlar.append("<img src=x onerror=alert(1)>")
    h = html_metni(f)
    assert "<script>alert" not in h and "<img src=x" not in h
    assert "&lt;script&gt;" in h
