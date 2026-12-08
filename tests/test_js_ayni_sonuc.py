"""docs/efatura-okuyucu.js (web demosu) Python sürümüyle aynı JSON, CSV ve HTML'i üretmeli.

XML'i Python'da ElementTree ile bir ağaca çeviririz, aynı ağacı JS ayrıştırıcısına veririz (tarayıcıda bu ağacı
DOMParser'dan `agacDomdan` çıkarır) ve çıktıları karakter karakter karşılaştırırız.
"""
import json
import random
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from efatura_okuyucu import csv_metni, html_metni, json_metni
from efatura_okuyucu.parser import FaturaHatasi, oku_bytes

KOK = Path(__file__).resolve().parent.parent
JS = KOK / "docs" / "efatura-okuyucu.js"
FIX = Path(__file__).resolve().parent / "fixtures"

KOPRU = """
const E = require(process.argv[1]);
const g = JSON.parse(require("fs").readFileSync(0, "utf8"));
const cikti = g.map((d) => {
  try {
    const f = E.okuAgac(d.agac);
    return { json: E.jsonMetni(f), json_kompakt: E.jsonMetni(f, null), csv: E.csvMetni([f]), csv_dosya: E.csvMetni([["a.xml", f]], { ayirac: ";", virgul: true }),
      csv_kalem: E.csvMetni([["a.xml", f]], { kalemler: true }), csv_kalem_virgul: E.csvMetni([f], { kalemler: true, ayirac: ";", virgul: true }),
      html: E.htmlMetni(f), liste: E.jsonMetni([f, f]) };
  } catch (e) { return { hata: e.constructor.name, mesaj: e.message }; }
});
const bayt = (s) => Uint8Array.from(Buffer.from(s, "latin1"));
const guvenlik = g.length ? ["<?xml?><!DOCTYPE x>", "<!doctype x>", "<!ENTITY a 'b'>", "<a/>", " ".repeat(5000) + "<!DOCTYPE x>"].map((s) => {
  try { E.guvenlikKontrol(bayt(s)); return "ok"; } catch (e) { return e.constructor.name; } }) : [];
process.stdout.write(JSON.stringify({ cikti, guvenlik }));
"""


def agac(el):
    ns, _, ad = el.tag[1:].partition("}") if el.tag.startswith("{") else ("", "", el.tag)
    return {"ns": ns, "ad": ad, "nitelik": {k: v for k, v in el.attrib.items() if not k.startswith("{")},
            "metin": el.text, "cocuklar": [agac(c) for c in el]}


def _varyasyonlar():
    r = random.Random(42)
    sonuc = []
    yaprak = re.compile(r"<(cbc:[A-Za-z]+)((?: [^>]*)?)>([^<>]*)</\1>")
    for yol in sorted(FIX.glob("*.xml")):
        asil = yol.read_text(encoding="utf-8")
        sonuc.append((yol.name, asil))
        sonuc.append((yol.name + "/uuid-yok", re.sub(r"<cbc:UUID>[^<]*</cbc:UUID>", "", asil)))
        sonuc.append((yol.name + "/uuid-bozuk", re.sub(r"(<cbc:UUID>)[^<]*", r"\1ABC'\"x", asil)))
        sonuc.append((yol.name + "/no-yok", re.sub(r"(<cbc:ID>)[^<]*(</cbc:ID>)", r"\1\2", asil, count=1)))
        sonuc.append((yol.name + "/toplam-bozuk", re.sub(r"(<cbc:LineExtensionAmount[^>]*>)[^<]*", r"\g<1>1.5", asil, count=1)))
        sonuc.append((yol.name + "/vergili-bozuk", re.sub(r"(<cbc:TaxInclusiveAmount[^>]*>)[^<]*", r"\g<1>7", asil)))
        sonuc.append((yol.name + "/sayi-bozuk", re.sub(r"(<cbc:PriceAmount[^>]*>)[^<]*", r"\1abc", asil, count=1)))
        sonuc.append((yol.name + "/kok-yanlis", asil.replace('xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"', "", 1)))
        sonuc.append((yol.name + "/not-yok", re.sub(r"<cbc:Note>[^<]*</cbc:Note>", "", asil)))
        sonuc.append((yol.name + "/ozel-karakter", asil.replace("<cbc:Note>", "<cbc:Note>=A & <b> \"q\" 'tek' =", 1)))
        for i in range(25):
            yap = asil
            bulunan = list(yaprak.finditer(yap))
            sec = r.sample(bulunan, k=min(len(bulunan), r.randint(1, 5)))
            for m in sorted(sec, key=lambda m: -m.start()):
                eylem = r.choice(["sil", "sil", "sayi", "metin", "bos", "bosluk"])
                govde = m.group(3)
                if eylem == "sil":
                    yeni = ""
                elif eylem == "sayi":
                    try:
                        float(govde)
                    except ValueError:
                        continue
                    yeni = m.group(0).replace(govde, r.choice(["0", "0.00", "-1.50", "1E+3", "12.3456", "100", "0.001", "999999999.99",
                                                                 "1.10", "7", "123456789012345678901234567890.12345", " 5 "]), 1)
                elif eylem == "metin":
                    yeni = m.group(0).replace(govde, r.choice(["=1+1", "+x", "-y", "@z", "a,b", "a;b", 'say "x"', "satır\nsonu", "ş,ğ"]), 1) if govde else m.group(0)
                elif eylem == "bos":
                    yeni = f"<{m.group(1)}{m.group(2)}></{m.group(1)}>"
                else:
                    yeni = m.group(0).replace(govde, f"  {govde}\n ", 1)
                yap = yap[:m.start()] + yeni + yap[m.end():]
            sonuc.append((f"{yol.name}/rastgele-{i}", yap))
    return sonuc


@pytest.mark.skipif(shutil.which("node") is None, reason="node kurulu değil")
def test_js_python_ile_ayni():
    durumlar, girdi = [], []
    for ad, xml in _varyasyonlar():
        try:
            kok = ET.fromstring(xml.encode("utf-8"))
        except ET.ParseError:
            continue
        durumlar.append((ad, xml))
        girdi.append({"agac": agac(kok)})
    cikti = subprocess.run(["node", "-e", KOPRU, str(JS)], input=json.dumps(girdi), capture_output=True,
                           text=True, encoding="utf-8", check=True).stdout
    js = json.loads(cikti)
    basarili = hatali = 0
    for (ad, xml), j in zip(durumlar, js["cikti"]):
        try:
            f = oku_bytes(xml.encode("utf-8"))
        except FaturaHatasi as e:
            assert j.get("hata") == "FaturaHatasi", (ad, j)
            assert j["mesaj"] == str(e), (ad, j["mesaj"], str(e))
            hatali += 1
            continue
        assert "hata" not in j, (ad, j)
        beklenen = {
            "json": json_metni(f), "json_kompakt": json_metni(f, None), "csv": csv_metni([f]),
            "csv_dosya": csv_metni([("a.xml", f)], ayirac=";", virgul=True),
            "csv_kalem": csv_metni([("a.xml", f)], kalemler=True),
            "csv_kalem_virgul": csv_metni([f], kalemler=True, ayirac=";", virgul=True),
            "html": html_metni(f), "liste": json_metni([f, f]),
        }
        for anahtar, deger in beklenen.items():
            assert j[anahtar] == deger, (ad, anahtar)
        basarili += 1
    assert basarili > 60 and hatali > 5, (basarili, hatali)
    assert js["guvenlik"] == ["FaturaHatasi", "FaturaHatasi", "FaturaHatasi", "ok", "ok"]


def test_web_ornekleri_test_dosyalariyla_ayni():
    for yol in FIX.glob("*.xml"):
        assert (KOK / "docs" / "ornek" / yol.name).read_bytes() == yol.read_bytes(), yol.name
