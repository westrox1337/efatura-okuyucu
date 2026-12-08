"""Komut satırı: efatura-okuyucu fatura.xml | klasor/ [--json] [--csv] [--html]."""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import List, Optional, Tuple

from . import __version__
from .export import csv_metni, json_metni
from .gorunum import html_metni, tr_sayi
from .models import Fatura
from .parser import FaturaHatasi, oku, oku_klasor


def _taraf(t) -> str:
    kimlik = f"  [{t.kimlik_tipi} {t.kimlik}]" if t.kimlik else ""
    return f"{t.gorunen_ad}{kimlik}"


def _ozet(f: Fatura) -> str:
    pb = f.para_birimi
    t = f.toplamlar
    satirlar = [
        f"Fatura No : {f.no}   ({f.profil} / {f.tip})",
        f"Tarih     : {f.tarih} {f.saat}".rstrip(),
        f"ETTN      : {f.ettn}",
        f"Satıcı    : {_taraf(f.satici)}",
        f"Alıcı     : {_taraf(f.alici)}",
        f"Kalem     : {len(f.kalemler)}",
    ]
    for k in f.kalemler:
        satirlar.append(f"  - {k.ad}: {k.miktar} {k.birim} x {k.birim_fiyat} = {k.tutar}")
    for oran, tutar in f.kdv_orani_dokumu.items():
        satirlar.append(f"KDV %{oran}: {tr_sayi(tutar)} {pb}")
    if t.odenecek is not None:
        satirlar.append(f"Ödenecek  : {tr_sayi(t.odenecek)} {pb}")
    for u in f.uyarilar:
        satirlar.append(f"UYARI     : {u}")
    return "\n".join(satirlar)


def _dosya_adi(yol: str) -> str:
    ad = os.path.splitext(os.path.basename(yol))[0]
    return re.sub(r"[^\w.-]", "_", ad)


def _yaz(yol: str, metin: str, bom: bool = False) -> None:
    ust = os.path.dirname(os.path.abspath(yol))
    os.makedirs(ust, exist_ok=True)
    with open(yol, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(metin)


def _argumanlar(argv: Optional[List[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="efatura-okuyucu",
        description="GİB e-Fatura / e-Arşiv (UBL-TR 1.2) XML faturalarını okur.",
        epilog="Çıktı seçeneği verilmezse terminale özet yazar.",
    )
    p.add_argument("yol", help="XML dosyası ya da XML'lerin bulunduğu klasör")
    p.add_argument("-r", "--alt-klasorler", action="store_true", help="klasörde alt klasörlere de bak")
    p.add_argument("--json", nargs="?", const="-", metavar="DOSYA", help="JSON yaz (DOSYA verilmezse ekrana)")
    p.add_argument("--csv", metavar="DOSYA", help="tüm faturaları tek CSV dosyasına yaz")
    p.add_argument("--kalemler", action="store_true", help="CSV'de fatura yerine kalem başına bir satır")
    p.add_argument("--ayirac", default=",", help="CSV alan ayracı (Türkçe Excel için ';')")
    p.add_argument("--virgul", action="store_true", help="CSV'de ondalık ayracı virgül olsun")
    p.add_argument("--html", metavar="YOL", help="HTML yaz: tek faturada dosya, klasörde çıktı klasörü")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    for akim in (sys.stdout, sys.stderr):
        try:
            akim.reconfigure(encoding="utf-8")  # Windows konsolunda Türkçe karakterler
        except (AttributeError, ValueError):
            pass
    a = _argumanlar(argv)

    sonuclar: List[Tuple[str, Fatura]] = []
    hatalar = 0
    if os.path.isdir(a.yol):
        for yol, sonuc in oku_klasor(a.yol, a.alt_klasorler):
            if isinstance(sonuc, FaturaHatasi):
                print(f"HATA {yol}: {sonuc}", file=sys.stderr)
                hatalar += 1
            else:
                sonuclar.append((yol, sonuc))
        if not sonuclar and not hatalar:
            print(f"{a.yol} içinde .xml dosyası yok", file=sys.stderr)
            return 1
    else:
        try:
            sonuclar.append((a.yol, oku(a.yol)))
        except (FaturaHatasi, OSError) as e:
            print(f"HATA {a.yol}: {e}", file=sys.stderr)
            return 1

    tek = not os.path.isdir(a.yol)
    istendi = False

    if a.json is not None:
        istendi = True
        veri = sonuclar[0][1] if tek else [f for _, f in sonuclar]
        metin = json_metni(veri) + "\n"
        if a.json == "-":
            sys.stdout.write(metin)
        else:
            _yaz(a.json, metin)
    if a.csv:
        istendi = True
        adlandirilmis = [(os.path.basename(y), f) for y, f in sonuclar]
        # utf-8-sig: Excel Türkçe karakterleri doğru açsın
        _yaz(a.csv, csv_metni(adlandirilmis, a.kalemler, a.ayirac, a.virgul), bom=True)
        print(f"{len(sonuclar)} fatura -> {a.csv}", file=sys.stderr)
    if a.html:
        istendi = True
        if tek:
            _yaz(a.html, html_metni(sonuclar[0][1]))
            print(f"-> {a.html}", file=sys.stderr)
        else:
            os.makedirs(a.html, exist_ok=True)
            kullanilan = set()
            for yol, f in sonuclar:
                ad, n = _dosya_adi(yol), 1
                while ad in kullanilan:  # alt klasörlerde aynı ad olabilir
                    n += 1
                    ad = f"{_dosya_adi(yol)}-{n}"
                kullanilan.add(ad)
                _yaz(os.path.join(a.html, ad + ".html"), html_metni(f))
            print(f"{len(sonuclar)} fatura -> {a.html}/", file=sys.stderr)
    if not istendi:
        print("\n\n".join(_ozet(f) for _, f in sonuclar))

    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
