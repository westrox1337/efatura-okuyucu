import os
from decimal import Decimal as D

import pytest

from efatura_okuyucu import FaturaHatasi, oku, oku_bytes, oku_klasor, oku_metin

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def yukle(ad):
    return oku(os.path.join(FIX, ad))


def test_temel_fatura_ust_bilgiler():
    f = yukle("temel_satis.xml")
    assert f.no == "ABC2026000000042"
    assert f.ettn == "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    assert (f.tarih, f.saat) == ("2026-11-24", "10:15:30")
    assert (f.profil, f.tip, f.para_birimi) == ("TEMELFATURA", "SATIS", "TRY")
    assert f.ozellestirme == "TR1.2" and f.ubl_surumu == "2.1"
    assert f.siparis_no == "SP-2026-0815"
    assert f.irsaliyeler == ["IRS2026000000311"]
    assert f.iban == "TR330006100519786457841326"
    assert f.vade_tarihi == "2026-12-24"
    assert len(f.notlar) == 2
    assert f.uyarilar == []


def test_taraflar():
    f = yukle("temel_satis.xml")
    assert f.satici.kimlik == "1234567801" and f.satici.kimlik_tipi == "VKN"
    assert f.satici.unvan.startswith("ÖRNEK MOBİLYA")
    assert f.satici.vergi_dairesi == "Avcılar VD"
    assert f.satici.diger_kimlikler == {"MERSISNO": "0123456789012345", "TICARETSICILNO": "123456"}
    assert f.satici.eposta == "muhasebe@ornek-mobilya.example"
    assert f.satici.web == "https://ornek-mobilya.example"
    a = f.satici.adres
    assert (a.sokak, a.bina_no, a.mahalle, a.il, a.posta_kodu, a.ulke) == (
        "Atatürk Caddesi", "12", "Avcılar", "İstanbul", "34320", "Türkiye",
    )
    assert "Atatürk Caddesi No:12" in a.metin()
    assert f.alici.kimlik == "9876543210"


def test_kalemler_ve_iskonto():
    f = yukle("temel_satis.xml")
    assert len(f.kalemler) == 3
    k = f.kalemler[0]
    assert (k.ad, k.kod, k.birim_kodu, k.birim) == ("Ofis Sandalyesi Ergonomik", "MOB-001", "C62", "Adet")
    assert k.miktar == D("4") and k.birim_fiyat == D("1500.00") and k.tutar == D("5400.00")
    assert k.iskonto_tutari == D("600.00") and k.iskonto_orani == D("10.0")
    assert k.aciklama == "Siyah, file sırtlıklı"
    assert k.kdv.oran == D("20") and k.kdv.tutar == D("1080.00")
    assert f.kalemler[2].miktar == D("2.5") and f.kalemler[2].birim == "Saat"
    assert f.kalemler[1].kdv.oran == D("10")


def test_kdv_dokumu_ve_toplamlar():
    f = yukle("temel_satis.xml")
    assert f.kdv_orani_dokumu == {"20": D("1280.00"), "10": D("250.00")}
    t = f.toplamlar
    assert t.kalem_toplami == D("9500.00") and t.iskonto_toplami == D("600.00")
    assert t.vergisiz_toplam == D("8900.00") and t.kdv_toplami == D("1530.00")
    assert t.vergi_toplami == D("1530.00")
    assert t.vergili_toplam == D("10430.00") and t.odenecek == D("10430.00")
    assert t.tevkifat_toplami is None


def test_earsiv_internet_ve_tckn_alici():
    f = yukle("earsiv_internet.xml")
    assert f.profil == "EARSIVFATURA"
    assert f.gonderim_sekli == "ELEKTRONIK"
    assert f.internet_satisi is True
    assert f.alici.kimlik == "10000000146" and f.alici.kimlik_tipi == "TCKN"
    assert (f.alici.ad, f.alici.soyad, f.alici.gorunen_ad) == ("Ayşe", "Örnek", "Ayşe Örnek")
    assert f.alici.adres.il == "Ankara"
    assert f.odeme_yontemi == "48"
    assert f.toplamlar.odenecek == D("1019.52")
    assert f.uyarilar == []  # gömülü XSLT referansı yok sayılır, net toplam da kabul edilir


def test_ihracat_doviz_ve_istisna():
    f = yukle("ihracat_usd.xml")
    assert f.profil == "IHRACAT" and f.tip == "ISTISNA" and f.para_birimi == "USD"
    assert f.kur == D("41.5000")
    assert f.alici.unvan == "BERLIN HANDELS GMBH" and f.alici.adres.ulke == "Almanya"
    assert f.alici.diger_kimlikler == {"PARTYTYPE": "EXPORT"}
    v = f.vergiler[0]
    assert v.oran == D("0") and v.tutar == D("0.00")
    assert v.muafiyet_kodu == "301" and "ihracat" in v.muafiyet_nedeni
    assert f.kdv_orani_dokumu == {"0": D("0.00")}
    assert f.kalemler[1].birim == "Kg" and f.kalemler[1].miktar == D("1000")
    assert f.uyarilar == []


def test_tevkifat():
    f = yukle("tevkifat.xml")
    assert f.tip == "TEVKIFAT"
    assert f.tevkifatlar[0].tutar == D("3600.00") and f.tevkifatlar[0].oran == D("90")
    assert f.tevkifatlar[0].kod == "650"
    assert f.kalemler[0].tevkifatlar[0].tutar == D("3600.00")
    t = f.toplamlar
    assert t.tevkifat_toplami == D("3600.00")
    assert t.vergili_toplam == D("24000.00") and t.odenecek == D("20400.00")
    assert f.uyarilar == []


def test_onek_bagimsiz_ad_alani():
    """Ad alanı URI'si önemlidir, önek (prefix) değil."""
    xml = open(os.path.join(FIX, "temel_satis.xml"), encoding="utf-8").read()
    xml = xml.replace("cbc:", "b:").replace("xmlns:cbc", "xmlns:b")
    xml = xml.replace("cac:", "a:").replace("xmlns:cac", "xmlns:a")
    xml = xml.replace('xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"', "")
    xml = xml.replace("<Invoice", '<z:Invoice xmlns:z="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"').replace(
        "</Invoice>", "</z:Invoice>"
    )
    f = oku_metin(xml)
    assert f.no == "ABC2026000000042" and f.toplamlar.odenecek == D("10430.00")
    assert f.kalemler[0].kdv.tutar == D("1080.00")


def test_bom_ile_baslayan_dosya():
    veri = open(os.path.join(FIX, "tevkifat.xml"), "rb").read()
    assert oku_bytes(b"\xef\xbb\xbf" + veri).no == "GVN2026000000019"


def test_tutarsiz_toplam_uyari_verir():
    xml = open(os.path.join(FIX, "tevkifat.xml"), encoding="utf-8").read()
    xml = xml.replace(
        '<cbc:PayableAmount currencyID="TRY">20400.00', '<cbc:PayableAmount currencyID="TRY">1.00'
    ).replace(
        '<cbc:LineExtensionAmount currencyID="TRY">20000.00</cbc:LineExtensionAmount>\n    <cbc:TaxExclusive',
        '<cbc:LineExtensionAmount currencyID="TRY">19000.00</cbc:LineExtensionAmount>\n    <cbc:TaxExclusive',
    )
    f = oku_metin(xml)
    assert any("LineExtensionAmount" in u for u in f.uyarilar)


def test_gecersiz_ettn_uyari_verir():
    xml = open(os.path.join(FIX, "tevkifat.xml"), encoding="utf-8").read()
    f = oku_metin(xml.replace("7d2e9a31-4b6f-4c85-a1d3-8e0f2b5c6a79", "yanlis"))
    assert any("ETTN" in u for u in f.uyarilar)


@pytest.mark.parametrize(
    "xml",
    [
        "bu xml değil",
        "<Invoice><ID>1</ID></Invoice>",  # ad alanı yok
        '<CreditNote xmlns="urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"/>',
        '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"/>',
    ],
)
def test_gecersiz_girdi_hata_verir(xml):
    with pytest.raises(FaturaHatasi):
        oku_metin(xml)


def test_bozuk_sayi_hata_verir():
    xml = open(os.path.join(FIX, "tevkifat.xml"), encoding="utf-8").read()
    with pytest.raises(FaturaHatasi):
        oku_metin(xml.replace("20400.00", "20.400,00"))


def test_klasor_toplu_okuma_bozuk_dosyayi_atlamaz(tmp_path):
    for ad in ("temel_satis.xml", "tevkifat.xml"):
        (tmp_path / ad).write_bytes(open(os.path.join(FIX, ad), "rb").read())
    (tmp_path / "bozuk.xml").write_text("<x>", encoding="utf-8")
    (tmp_path / "not.txt").write_text("xml değil", encoding="utf-8")
    sonuc = list(oku_klasor(str(tmp_path)))
    assert [os.path.basename(y) for y, _ in sonuc] == ["bozuk.xml", "temel_satis.xml", "tevkifat.xml"]
    assert isinstance(sonuc[0][1], FaturaHatasi)
    assert sonuc[1][1].no == "ABC2026000000042"


def test_klasor_alt_klasorler(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "f.xml").write_bytes(open(os.path.join(FIX, "tevkifat.xml"), "rb").read())
    assert list(oku_klasor(str(tmp_path))) == []
    assert len(list(oku_klasor(str(tmp_path), alt_klasorler=True))) == 1
