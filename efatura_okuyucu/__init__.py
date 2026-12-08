"""efatura-okuyucu: GİB e-Fatura / e-Arşiv UBL-TR XML okuyucu."""

from .export import csv_metni, json_metni, sozluge
from .gorunum import html_metni, tr_sayi
from .models import Adres, Fatura, Kalem, Taraf, Toplamlar, Vergi
from .parser import FaturaHatasi, oku, oku_bytes, oku_klasor, oku_metin

__version__ = "0.1.0"

__all__ = [
    "Adres", "Fatura", "FaturaHatasi", "Kalem", "Taraf", "Toplamlar", "Vergi",
    "csv_metni", "html_metni", "json_metni", "oku", "oku_bytes", "oku_klasor",
    "oku_metin", "sozluge", "tr_sayi",
]
