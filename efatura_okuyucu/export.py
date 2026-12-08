"""JSON ve CSV dışa aktarma."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict
from decimal import Decimal
from typing import Iterable, List, Optional, Sequence, Union

from .models import Fatura

OZET_SUTUNLARI = [
    "dosya", "fatura_no", "ettn", "tarih", "saat", "profil", "tip", "para_birimi", "kur",
    "satici_kimlik", "satici_unvan", "alici_kimlik", "alici_unvan",
    "kalem_sayisi", "kalem_toplami", "iskonto_toplami", "vergisiz_toplam",
    "kdv_toplami", "vergi_toplami", "tevkifat_toplami", "vergili_toplam", "odenecek",
    "kdv_dokumu", "uyarilar",
]
KALEM_SUTUNLARI = [
    "dosya", "fatura_no", "tarih", "satici_unvan", "alici_unvan", "para_birimi",
    "sira", "kod", "ad", "miktar", "birim", "birim_fiyat", "iskonto_orani", "iskonto_tutari",
    "tutar", "kdv_orani", "kdv_tutari",
]


# ---------------------------------------------------------------- JSON
def _varsayilan(o):
    if isinstance(o, Decimal):
        return str(o)  # kayıpsız: "1200.00"
    raise TypeError(f"JSON'a çevrilemez: {type(o).__name__}")


def sozluge(fatura: Fatura) -> dict:
    """Fatura -> düz sözlük (tutarlar `Decimal`, `kdv_dokumu` dahil)."""
    d = asdict(fatura)
    d["kdv_dokumu"] = fatura.kdv_orani_dokumu
    return d


def json_metni(
    faturalar: Union[Fatura, Sequence[Fatura]], girinti: Optional[int] = 2
) -> str:
    """Tek fatura için nesne, birden çok fatura için liste döndürür.

    Tutarlar JSON'da metin olarak yazılır (`"1200.00"`), böylece kuruş kaybı olmaz.
    """
    if isinstance(faturalar, Fatura):
        veri = sozluge(faturalar)
    else:
        veri = [sozluge(f) for f in faturalar]
    return json.dumps(veri, default=_varsayilan, ensure_ascii=False, indent=girinti)


# ---------------------------------------------------------------- CSV
# Excel'in formül sanmaması için bu sütunlarda =,+,-,@ ile başlayan metne ' eklenir.
_METIN_SUTUNLARI = {
    "dosya", "fatura_no", "satici_unvan", "alici_unvan", "kod", "ad", "uyarilar", "kdv_dokumu",
}


def _guvenli(deger: str) -> str:
    return "'" + deger if deger[:1] in ("=", "+", "-", "@", "\t", "\r") else deger


def _hucre(deger, virgul: bool) -> str:
    if deger is None:
        return ""
    if isinstance(deger, Decimal):
        metin = format(deger, "f")
        return metin.replace(".", ",") if virgul else metin
    return str(deger)


def _ozet_satiri(dosya: str, f: Fatura, virgul: bool) -> dict:
    t = f.toplamlar
    kdv = "; ".join(
        f"%{oran}: {_hucre(tutar, virgul)}" for oran, tutar in f.kdv_orani_dokumu.items()
    )
    return {
        "dosya": dosya, "fatura_no": f.no, "ettn": f.ettn, "tarih": f.tarih, "saat": f.saat,
        "profil": f.profil, "tip": f.tip, "para_birimi": f.para_birimi, "kur": _hucre(f.kur, virgul),
        "satici_kimlik": f.satici.kimlik, "satici_unvan": f.satici.gorunen_ad,
        "alici_kimlik": f.alici.kimlik, "alici_unvan": f.alici.gorunen_ad,
        "kalem_sayisi": len(f.kalemler),
        "kalem_toplami": _hucre(t.kalem_toplami, virgul),
        "iskonto_toplami": _hucre(t.iskonto_toplami, virgul),
        "vergisiz_toplam": _hucre(t.vergisiz_toplam, virgul),
        "kdv_toplami": _hucre(t.kdv_toplami, virgul),
        "vergi_toplami": _hucre(t.vergi_toplami, virgul),
        "tevkifat_toplami": _hucre(t.tevkifat_toplami, virgul),
        "vergili_toplam": _hucre(t.vergili_toplam, virgul),
        "odenecek": _hucre(t.odenecek, virgul),
        "kdv_dokumu": kdv,
        "uyarilar": " | ".join(f.uyarilar),
    }


def _kalem_satirlari(dosya: str, f: Fatura, virgul: bool) -> List[dict]:
    satirlar = []
    for k in f.kalemler:
        kdv = k.kdv
        satirlar.append({
            "dosya": dosya, "fatura_no": f.no, "tarih": f.tarih,
            "satici_unvan": f.satici.gorunen_ad, "alici_unvan": f.alici.gorunen_ad,
            "para_birimi": f.para_birimi, "sira": k.sira, "kod": k.kod, "ad": k.ad,
            "miktar": _hucre(k.miktar, virgul), "birim": k.birim,
            "birim_fiyat": _hucre(k.birim_fiyat, virgul),
            "iskonto_orani": _hucre(k.iskonto_orani, virgul),
            "iskonto_tutari": _hucre(k.iskonto_tutari, virgul),
            "tutar": _hucre(k.tutar, virgul),
            "kdv_orani": _hucre(kdv.oran.normalize() if kdv and kdv.oran is not None else None, virgul),
            "kdv_tutari": _hucre(kdv.tutar if kdv else None, virgul),
        })
    return satirlar


def _temizle(satir: dict) -> dict:
    return {k: (_guvenli(v) if k in _METIN_SUTUNLARI and isinstance(v, str) else v) for k, v in satir.items()}


def csv_metni(
    faturalar: Iterable,
    kalemler: bool = False,
    ayirac: str = ",",
    virgul: bool = False,
) -> str:
    """Birden çok faturayı tek CSV metnine yazar.

    `faturalar`: `Fatura` ya da `(dosya_adi, Fatura)` çiftleri.
    `kalemler=False`: fatura başına bir satır (özet). `True`: kalem başına bir satır.
    `virgul=True`: ondalık ayracı virgül (Türkçe Excel için; `ayirac=";"` ile birlikte kullanın).
    Tarihler ve ETTN metin olarak kalır.
    """
    sutunlar = KALEM_SUTUNLARI if kalemler else OZET_SUTUNLARI
    cikti = io.StringIO()
    yazici = csv.DictWriter(cikti, fieldnames=sutunlar, delimiter=ayirac, lineterminator="\n")
    yazici.writeheader()
    for oge in faturalar:
        dosya, f = oge if isinstance(oge, tuple) else ("", oge)
        if kalemler:
            yazici.writerows(_temizle(r) for r in _kalem_satirlari(dosya, f, virgul))
        else:
            yazici.writerow(_temizle(_ozet_satiri(dosya, f, virgul)))
    return cikti.getvalue()
