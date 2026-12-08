import csv
import json
import os
import shutil

from efatura_okuyucu.__main__ import main

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def test_ozet(capsys):
    assert main([os.path.join(FIX, "temel_satis.xml")]) == 0
    cikti = capsys.readouterr().out
    assert "ABC2026000000042" in cikti and "10.430,00 TRY" in cikti and "KDV %10" in cikti


def test_json_stdout(capsys):
    assert main([os.path.join(FIX, "tevkifat.xml"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["no"] == "GVN2026000000019"


def test_klasor_json_liste_dosyaya(tmp_path):
    hedef = tmp_path / "cikti" / "hepsi.json"
    assert main([FIX, "--json", str(hedef)]) == 0
    assert len(json.loads(hedef.read_text(encoding="utf-8"))) == 4


def test_klasor_csv_tek_dosya_excel_icin_bom(tmp_path):
    hedef = tmp_path / "f.csv"
    assert main([FIX, "--csv", str(hedef), "--ayirac", ";", "--virgul"]) == 0
    ham = hedef.read_bytes()
    assert ham.startswith(b"\xef\xbb\xbf")
    satirlar = list(csv.DictReader(ham.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert len(satirlar) == 4 and "10430,00" in [s["odenecek"] for s in satirlar]


def test_html_tek_dosya_ve_klasor(tmp_path):
    tek = tmp_path / "f.html"
    assert main([os.path.join(FIX, "earsiv_internet.xml"), "--html", str(tek)]) == 0
    assert "e-Arşiv Fatura" in tek.read_text(encoding="utf-8")
    klasor = tmp_path / "html"
    assert main([FIX, "--html", str(klasor)]) == 0
    assert sorted(os.listdir(klasor)) == [
        "earsiv_internet.html", "ihracat_usd.html", "temel_satis.html", "tevkifat.html"
    ]


def test_bozuk_dosya_digerlerini_durdurmaz(tmp_path, capsys):
    shutil.copy(os.path.join(FIX, "tevkifat.xml"), tmp_path)
    (tmp_path / "bozuk.xml").write_text("<x>", encoding="utf-8")
    hedef = tmp_path / "o.csv"
    assert main([str(tmp_path), "--csv", str(hedef)]) == 1
    assert "HATA" in capsys.readouterr().err
    assert len(hedef.read_text(encoding="utf-8-sig").strip().splitlines()) == 2  # başlık + 1


def test_olmayan_dosya_ve_bos_klasor(tmp_path, capsys):
    assert main([str(tmp_path / "yok.xml")]) == 1
    assert main([str(tmp_path)]) == 1
    assert "HATA" in capsys.readouterr().err
