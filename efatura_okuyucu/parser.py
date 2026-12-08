"""UBL-TR 1.2 Invoice (e-Fatura / e-Arşiv) okuyucu. Sadece standart kütüphane."""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from typing import Iterator, List, Optional, Tuple, Union

from .models import Adres, Fatura, Kalem, Taraf, Toplamlar, Vergi

NS = {
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
}
_KOK = "{%s}Invoice" % NS["inv"]
_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

# UN/ECE Rec. 20 birim kodları (e-Faturada en sık görülenler)
BIRIMLER = {
    "C62": "Adet", "NIU": "Adet", "KGM": "Kg", "GRM": "Gr", "LTR": "Lt", "MTR": "m",
    "MTK": "m²", "MTQ": "m³", "CMT": "cm", "MMT": "mm", "KTM": "km", "DAY": "Gün",
    "MON": "Ay", "ANN": "Yıl", "HUR": "Saat", "MIN": "Dk", "SET": "Set", "PA": "Paket",
    "BX": "Kutu", "PR": "Çift", "KWH": "kWh", "MWH": "MWh", "TNE": "Ton", "DZN": "Düzine",
    "CT": "Koli", "BG": "Torba", "RM": "Top", "LM": "Metre (doğrusal)", "NMP": "Bin Adet",
}


class FaturaHatasi(ValueError):
    """XML geçerli bir UBL-TR faturası değil."""


# ---------------------------------------------------------------- yardımcılar
def _el(el, yol: str):
    return el.find(yol, NS) if el is not None else None


def _metin(el, yol: str) -> str:
    bulunan = _el(el, yol)
    if bulunan is None or bulunan.text is None:
        return ""
    return bulunan.text.strip()


def _sayi(el, yol: str) -> Optional[Decimal]:
    return _dec(_metin(el, yol))


def _dec(metin: str) -> Optional[Decimal]:
    if not metin:
        return None
    try:
        return Decimal(metin.strip())
    except InvalidOperation:
        raise FaturaHatasi(f"Sayı okunamadı: {metin!r}")


def _topla(*degerler: Optional[Decimal]) -> Decimal:
    return sum((d for d in degerler if d is not None), Decimal(0))


# ---------------------------------------------------------------- bölümler
def _adres(adres_el) -> Adres:
    if adres_el is None:
        return Adres()
    return Adres(
        sokak=_metin(adres_el, "cbc:StreetName"),
        bina_adi=_metin(adres_el, "cbc:BuildingName"),
        bina_no=_metin(adres_el, "cbc:BuildingNumber"),
        kapi_no=_metin(adres_el, "cbc:Room"),
        mahalle=_metin(adres_el, "cbc:CitySubdivisionName"),
        il=_metin(adres_el, "cbc:CityName"),
        posta_kodu=_metin(adres_el, "cbc:PostalZone"),
        ulke=_metin(adres_el, "cac:Country/cbc:Name"),
    )


def _taraf(parti_sarmal) -> Taraf:
    """`AccountingSupplierParty` / `AccountingCustomerParty` öğesinden Taraf."""
    parti = _el(parti_sarmal, "cac:Party")
    t = Taraf()
    if parti is None:
        return t
    for kimlik in parti.findall("cac:PartyIdentification/cbc:ID", NS):
        sema = (kimlik.get("schemeID") or "").upper()
        deger = (kimlik.text or "").strip()
        if not deger:
            continue
        if sema in ("VKN", "TCKN") and not t.kimlik:
            t.kimlik, t.kimlik_tipi = deger, sema
        elif sema:
            t.diger_kimlikler[sema] = deger
    t.unvan = _metin(parti, "cac:PartyName/cbc:Name")
    t.ad = _metin(parti, "cac:Person/cbc:FirstName")
    t.soyad = _metin(parti, "cac:Person/cbc:FamilyName")
    t.vergi_dairesi = _metin(parti, "cac:PartyTaxScheme/cac:TaxScheme/cbc:Name")
    t.adres = _adres(_el(parti, "cac:PostalAddress"))
    t.telefon = _metin(parti, "cac:Contact/cbc:Telephone")
    t.eposta = _metin(parti, "cac:Contact/cbc:ElectronicMail")
    t.web = _metin(parti, "cbc:WebsiteURI")
    if not t.kimlik_tipi and t.kimlik:
        t.kimlik_tipi = "VKN" if len(t.kimlik) == 10 else "TCKN" if len(t.kimlik) == 11 else ""
    return t


def _vergi_altlari(toplam_el) -> List[Vergi]:
    """`TaxTotal` / `WithholdingTaxTotal` altındaki TaxSubtotal kayıtları."""
    sonuc: List[Vergi] = []
    if toplam_el is None:
        return sonuc
    for alt in toplam_el.findall("cac:TaxSubtotal", NS):
        sonuc.append(
            Vergi(
                kod=_metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode"),
                ad=_metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:Name"),
                oran=_sayi(alt, "cbc:Percent"),
                matrah=_sayi(alt, "cbc:TaxableAmount"),
                tutar=_sayi(alt, "cbc:TaxAmount"),
                muafiyet_kodu=_metin(alt, "cac:TaxCategory/cbc:TaxExemptionReasonCode"),
                muafiyet_nedeni=_metin(alt, "cac:TaxCategory/cbc:TaxExemptionReason"),
            )
        )
    return sonuc


def _kalem(satir) -> Kalem:
    k = Kalem(
        sira=_metin(satir, "cbc:ID"),
        kod=_metin(satir, "cac:Item/cac:SellersItemIdentification/cbc:ID"),
        ad=_metin(satir, "cac:Item/cbc:Name"),
        aciklama=_metin(satir, "cac:Item/cbc:Description") or _metin(satir, "cbc:Note"),
        birim_fiyat=_sayi(satir, "cac:Price/cbc:PriceAmount"),
        tutar=_sayi(satir, "cbc:LineExtensionAmount"),
    )
    miktar = _el(satir, "cbc:InvoicedQuantity")
    if miktar is not None:
        k.miktar = _dec((miktar.text or "").strip())
        k.birim_kodu = (miktar.get("unitCode") or "").strip()
        k.birim = BIRIMLER.get(k.birim_kodu, k.birim_kodu)
    for ic in satir.findall("cac:AllowanceCharge", NS):
        tutar = _sayi(ic, "cbc:Amount")
        yuzde = _sayi(ic, "cbc:MultiplierFactorNumeric")
        if _metin(ic, "cbc:ChargeIndicator").lower() == "true":
            k.artirim_tutari = _topla(k.artirim_tutari, tutar)
        else:
            k.iskonto_tutari = _topla(k.iskonto_tutari, tutar)
            if yuzde is not None:
                k.iskonto_orani = yuzde * 100
    k.vergiler = _vergi_altlari(_el(satir, "cac:TaxTotal"))
    k.tevkifatlar = _vergi_altlari(_el(satir, "cac:WithholdingTaxTotal"))
    return k


def _toplamlar(kok, vergiler: List[Vergi], tevkifatlar: List[Vergi]) -> Toplamlar:
    t = Toplamlar(
        kalem_toplami=_sayi(kok, "cac:LegalMonetaryTotal/cbc:LineExtensionAmount"),
        iskonto_toplami=_sayi(kok, "cac:LegalMonetaryTotal/cbc:AllowanceTotalAmount"),
        artirim_toplami=_sayi(kok, "cac:LegalMonetaryTotal/cbc:ChargeTotalAmount"),
        vergisiz_toplam=_sayi(kok, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount"),
        vergili_toplam=_sayi(kok, "cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount"),
        odenecek=_sayi(kok, "cac:LegalMonetaryTotal/cbc:PayableAmount"),
    )
    # Belge düzeyi toplam vergi: TaxTotal/TaxAmount (birden çok TaxTotal olabilir)
    tutarlar = [_dec(e.text.strip()) for e in kok.findall("cac:TaxTotal/cbc:TaxAmount", NS) if e.text]
    if tutarlar:
        t.vergi_toplami = _topla(*tutarlar)
    elif vergiler:
        t.vergi_toplami = _topla(*(v.tutar for v in vergiler))
    kdv = [v.tutar for v in vergiler if v.kod == "0015" or v.ad.upper() == "KDV"]
    t.kdv_toplami = _topla(*kdv) if kdv else None
    if tevkifatlar:
        t.tevkifat_toplami = _topla(*(v.tutar for v in tevkifatlar))
    return t


def _kontrol(f: Fatura) -> None:
    """Tutarlılık uyarıları (hata değil; faturayı değiştirmez)."""
    tol = Decimal("0.05")
    if not _UUID_RE.match(f.ettn or ""):
        f.uyarilar.append(f"ETTN/UUID biçimi geçersiz: {f.ettn!r}")
    if not f.no:
        f.uyarilar.append("Fatura numarası (cbc:ID) boş")
    t = f.toplamlar
    net = [k.tutar for k in f.kalemler if k.tutar is not None]
    if net and t.kalem_toplami is not None:
        # Yazılımlar belge düzeyi LineExtensionAmount'a ya satır net tutarlarını ya da
        # iskonto/artırım öncesi brüt tutarları yazar; ikisi de kabul edilir.
        iskonto = _topla(*(k.iskonto_tutari for k in f.kalemler))
        artirim = _topla(*(k.artirim_tutari for k in f.kalemler))
        adaylar = (_topla(*net), _topla(*net) + iskonto - artirim)
        if all(abs(a - t.kalem_toplami) > tol for a in adaylar):
            f.uyarilar.append(
                f"Kalem tutarları toplamı ({adaylar[0]}) LineExtensionAmount ({t.kalem_toplami}) ile uyuşmuyor"
            )
    if None not in (t.vergisiz_toplam, t.vergili_toplam, t.vergi_toplami):
        if abs(t.vergisiz_toplam + t.vergi_toplami - t.vergili_toplam) > tol:
            f.uyarilar.append("Vergisiz toplam + vergi toplamı, vergili toplamla uyuşmuyor")


# ---------------------------------------------------------------- ana işlev
def _tarih_saat(kok) -> Tuple[str, str]:
    return _metin(kok, "cbc:IssueDate"), _metin(kok, "cbc:IssueTime")


def _fatura(kok) -> Fatura:
    f = Fatura()
    f.ubl_surumu = _metin(kok, "cbc:UBLVersionID")
    f.ozellestirme = _metin(kok, "cbc:CustomizationID")
    f.profil = _metin(kok, "cbc:ProfileID")
    f.no = _metin(kok, "cbc:ID")
    f.ettn = _metin(kok, "cbc:UUID")
    f.tarih, f.saat = _tarih_saat(kok)
    f.vade_tarihi = _metin(kok, "cbc:DueDate") or _metin(kok, "cac:PaymentMeans/cbc:PaymentDueDate")
    f.tip = _metin(kok, "cbc:InvoiceTypeCode")
    f.para_birimi = _metin(kok, "cbc:DocumentCurrencyCode") or "TRY"
    f.notlar = [n.text.strip() for n in kok.findall("cbc:Note", NS) if n.text and n.text.strip()]

    f.satici = _taraf(_el(kok, "cac:AccountingSupplierParty"))
    f.alici = _taraf(_el(kok, "cac:AccountingCustomerParty"))

    f.kalemler = [_kalem(s) for s in kok.findall("cac:InvoiceLine", NS)]
    f.vergiler = [v for tt in kok.findall("cac:TaxTotal", NS) for v in _vergi_altlari(tt)]
    f.tevkifatlar = [v for tt in kok.findall("cac:WithholdingTaxTotal", NS) for v in _vergi_altlari(tt)]
    f.toplamlar = _toplamlar(kok, f.vergiler, f.tevkifatlar)

    # Kur: 1 birim belge para birimi = ? TRY
    for yol in ("cac:PricingExchangeRate", "cac:PaymentExchangeRate"):
        hedef = _metin(kok, yol + "/cbc:TargetCurrencyCode")
        if _el(kok, yol) is not None and hedef in ("", "TRY"):
            f.kur = _sayi(kok, yol + "/cbc:CalculationRate")
            if f.kur is not None:
                break

    f.siparis_no = _metin(kok, "cac:OrderReference/cbc:ID")
    f.irsaliyeler = [
        _metin(d, "cbc:ID") for d in kok.findall("cac:DespatchDocumentReference", NS) if _metin(d, "cbc:ID")
    ]
    f.odeme_yontemi = _metin(kok, "cac:PaymentMeans/cbc:PaymentMeansCode")
    f.iban = _metin(kok, "cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID")

    # e-Arşiv ek referansları (gömülü XSLT gibi diğerleri yok sayılır)
    for ref in kok.findall("cac:AdditionalDocumentReference", NS):
        kod = _metin(ref, "cbc:DocumentTypeCode")
        ref_id = _metin(ref, "cbc:ID")
        deger = _metin(ref, "cbc:DocumentType")
        if kod == "SendingType" or ref_id == "SendType":
            f.gonderim_sekli = deger.upper()
        elif kod == "EArchiveType" and deger.upper() == "INTERNET":
            f.internet_satisi = True
        elif ref_id == "IsInternetSale":
            f.internet_satisi = deger.lower() == "true"

    _kontrol(f)
    return f


def oku_bytes(veri: Union[bytes, bytearray]) -> Fatura:
    """XML baytlarından fatura okur."""
    veri = bytes(veri)
    if b"<!DOCTYPE" in veri[:4096].upper() or b"<!ENTITY" in veri[:4096].upper():
        raise FaturaHatasi("DOCTYPE/ENTITY içeren XML güvenlik nedeniyle reddedildi")
    try:
        kok = ET.fromstring(veri)
    except ET.ParseError as e:
        raise FaturaHatasi(f"XML ayrıştırılamadı: {e}")
    if kok.tag != _KOK:
        etiket = kok.tag.split("}")[-1]
        raise FaturaHatasi(
            f"UBL-TR Invoice bekleniyordu, kök öğe: {kok.tag!r}"
            + (" (ad alanı yok ya da farklı)" if etiket == "Invoice" else "")
        )
    return _fatura(kok)


def oku_metin(xml: str) -> Fatura:
    """XML metninden fatura okur."""
    return oku_bytes(xml.encode("utf-8"))


def oku(yol: Union[str, "os.PathLike[str]"]) -> Fatura:
    """Bir .xml dosyasından fatura okur."""
    with open(yol, "rb") as f:
        return oku_bytes(f.read())


def oku_klasor(
    klasor: Union[str, "os.PathLike[str]"], alt_klasorler: bool = False
) -> Iterator[Tuple[str, Union[Fatura, FaturaHatasi]]]:
    """Klasördeki tüm .xml dosyalarını sırayla okur.

    Her dosya için `(yol, Fatura)` ya da okunamadıysa `(yol, FaturaHatasi)` verir;
    tek bir bozuk dosya toplu işlemi durdurmaz.
    """
    yollar: List[str] = []
    if alt_klasorler:
        for dizin, _, dosyalar in os.walk(klasor):
            yollar += [os.path.join(dizin, d) for d in dosyalar if d.lower().endswith(".xml")]
    else:
        yollar = [
            os.path.join(klasor, d) for d in os.listdir(klasor) if d.lower().endswith(".xml")
        ]
    for yol in sorted(yollar):
        try:
            yield yol, oku(yol)
        except (FaturaHatasi, OSError) as e:
            yield yol, e if isinstance(e, FaturaHatasi) else FaturaHatasi(str(e))
