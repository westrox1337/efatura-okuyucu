"""Fatura veri modeli. Tutarlar `Decimal`, tarihler ISO metin (YYYY-MM-DD)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional


@dataclass
class Adres:
    sokak: str = ""
    bina_adi: str = ""
    bina_no: str = ""
    kapi_no: str = ""
    mahalle: str = ""  # UBL: CitySubdivisionName (ilçe)
    il: str = ""
    posta_kodu: str = ""
    ulke: str = ""

    def metin(self) -> str:
        """Tek satırlık okunur adres."""
        sokak = " ".join(p for p in (self.sokak, self.bina_adi) if p)
        if self.bina_no:
            sokak = f"{sokak} No:{self.bina_no}".strip()
        if self.kapi_no:
            sokak = f"{sokak} Kapı:{self.kapi_no}".strip()
        yer = "/".join(p for p in (self.mahalle, self.il) if p)
        parcalar = [sokak, self.posta_kodu, yer, self.ulke]
        return " ".join(p for p in parcalar if p)


@dataclass
class Taraf:
    kimlik: str = ""  # VKN (10 hane) veya TCKN (11 hane)
    kimlik_tipi: str = ""  # "VKN" | "TCKN" | ""
    unvan: str = ""
    ad: str = ""
    soyad: str = ""
    vergi_dairesi: str = ""
    adres: Adres = field(default_factory=Adres)
    telefon: str = ""
    eposta: str = ""
    web: str = ""
    diger_kimlikler: Dict[str, str] = field(default_factory=dict)  # MERSISNO, TICARETSICILNO...

    @property
    def gorunen_ad(self) -> str:
        return self.unvan or " ".join(p for p in (self.ad, self.soyad) if p)


@dataclass
class Vergi:
    kod: str = ""  # TaxTypeCode, KDV için 0015
    ad: str = ""  # "KDV", "ÖTV"...
    oran: Optional[Decimal] = None  # yüzde
    matrah: Optional[Decimal] = None
    tutar: Optional[Decimal] = None
    muafiyet_kodu: str = ""
    muafiyet_nedeni: str = ""


@dataclass
class Kalem:
    sira: str = ""
    kod: str = ""  # satıcı ürün kodu
    ad: str = ""
    aciklama: str = ""
    miktar: Optional[Decimal] = None
    birim_kodu: str = ""  # UN/ECE kodu: C62, KGM...
    birim: str = ""  # okunur: Adet, Kg...
    birim_fiyat: Optional[Decimal] = None
    iskonto_orani: Optional[Decimal] = None  # yüzde
    iskonto_tutari: Optional[Decimal] = None
    artirim_tutari: Optional[Decimal] = None
    tutar: Optional[Decimal] = None  # KDV hariç satır tutarı (iskonto düşülmüş)
    vergiler: List[Vergi] = field(default_factory=list)
    tevkifatlar: List[Vergi] = field(default_factory=list)

    @property
    def kdv(self) -> Optional[Vergi]:
        for v in self.vergiler:
            if v.kod == "0015" or v.ad.upper() == "KDV":
                return v
        return None


@dataclass
class Toplamlar:
    kalem_toplami: Optional[Decimal] = None  # LineExtensionAmount
    iskonto_toplami: Optional[Decimal] = None
    artirim_toplami: Optional[Decimal] = None
    vergisiz_toplam: Optional[Decimal] = None  # TaxExclusiveAmount
    vergili_toplam: Optional[Decimal] = None  # TaxInclusiveAmount
    odenecek: Optional[Decimal] = None  # PayableAmount
    vergi_toplami: Optional[Decimal] = None  # tüm vergiler (KDV + ÖTV...)
    kdv_toplami: Optional[Decimal] = None
    tevkifat_toplami: Optional[Decimal] = None


@dataclass
class Fatura:
    no: str = ""
    ettn: str = ""  # UUID
    tarih: str = ""
    saat: str = ""
    vade_tarihi: str = ""
    profil: str = ""  # TEMELFATURA, TICARIFATURA, EARSIVFATURA, IHRACAT...
    tip: str = ""  # SATIS, IADE, TEVKIFAT, ISTISNA...
    para_birimi: str = "TRY"
    kur: Optional[Decimal] = None  # döviz faturasında 1 birim = ? TRY
    ubl_surumu: str = ""
    ozellestirme: str = ""  # TR1.2
    satici: Taraf = field(default_factory=Taraf)
    alici: Taraf = field(default_factory=Taraf)
    kalemler: List[Kalem] = field(default_factory=list)
    vergiler: List[Vergi] = field(default_factory=list)  # belge düzeyi vergi dökümü
    tevkifatlar: List[Vergi] = field(default_factory=list)
    toplamlar: Toplamlar = field(default_factory=Toplamlar)
    notlar: List[str] = field(default_factory=list)
    gonderim_sekli: str = ""  # e-Arşiv: ELEKTRONIK | KAGIT
    internet_satisi: bool = False  # e-Arşiv internet satışı
    siparis_no: str = ""
    irsaliyeler: List[str] = field(default_factory=list)
    odeme_yontemi: str = ""  # PaymentMeansCode
    iban: str = ""
    uyarilar: List[str] = field(default_factory=list)

    @property
    def kdv_orani_dokumu(self) -> Dict[str, Decimal]:
        """KDV oranına göre vergi tutarları: {"20": Decimal("240.00")}."""
        sonuc: Dict[str, Decimal] = {}
        for v in self.vergiler:
            if v.kod == "0015" or v.ad.upper() == "KDV":
                anahtar = _oran_metni(v.oran)
                sonuc[anahtar] = sonuc.get(anahtar, Decimal(0)) + (v.tutar if v.tutar is not None else Decimal(0))
        return sonuc


def _oran_metni(oran: Optional[Decimal]) -> str:
    if oran is None:
        return ""
    metin = format(oran.normalize(), "f")
    return metin
