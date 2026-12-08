// efatura_okuyucu'nun JavaScript karşılığı (tarayıcı ve Node). Python sürümüyle aynı sonucu verir:
// aynı alanlar, aynı JSON/CSV/HTML metni. Tutarlar kayan noktayla değil, Python'un Decimal'i gibi çalışan Dec ile tutulur.
// XML tarayıcıda DOMParser ile okunur ve küçük bir ağaca çevrilir; ayrıştırma mantığı yalnızca bu ağaca bakar.
(function (kok) {
  "use strict";

  // ---------------------------------------------------------------- Decimal (Python decimal, 28 hane, bağlam varsayılanları)
  // Para hesabı kayan noktayla yapılmaz. Bu sınıf Python'un decimal modülünün bu pakette kullanılan işlemlerini
  // (toplama, çıkarma, çarpma, bölme, quantize, karşılaştırma, str) aynı yuvarlama ve üs kurallarıyla yapar.
  const HANE = 28;
  const P10 = (n) => 10n ** BigInt(n);
  const basamak = (c) => (c === 0n ? 1 : (c < 0n ? -c : c).toString().length);
  const mutlak = (c) => (c < 0n ? -c : c);

  // c / 10^k, `mod` yuvarlama kuralıyla (işaretli c; kural büyüklüğe uygulanır).
  function bolYuvarla(c, k, mod) {
    if (k <= 0) return c * P10(-k);
    const neg = c < 0n, m = mutlak(c), d = P10(k);
    let q = m / d;
    const r = m % d, iki = r * 2n;
    let yukari;
    if (mod === "yariYukari") yukari = iki >= d;
    else yukari = iki > d || (iki === d && q % 2n === 1n); // yariCift
    if (yukari) q += 1n;
    return neg ? -q : q;
  }

  class Dec {
    constructor(c, e) { this.c = c; this.e = e; }

    static duzelt(c, e) {
      const n = basamak(c);
      if (n > HANE) {
        const at = n - HANE;
        let y = bolYuvarla(c, at, "yariCift");
        let ye = e + at;
        if (basamak(y) > HANE) { y = y / 10n; ye += 1; }
        return new Dec(y, ye);
      }
      return new Dec(c, e);
    }

    static tam(n) { return new Dec(BigInt(n), 0); }

    // Python Decimal(metin) ile uyumlu (NaN/Infinity ve alt çizgi kabul edilmez).
    static dene(metin) {
      const m = /^([+-]?)(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/.exec(metin.trim());
      if (!m) return null;
      const [, isaret, tam, kesir = "", us = "0"] = m;
      if (tam === "" && kesir === "") return null;
      let c = BigInt((tam + kesir) || "0");
      if (isaret === "-") c = -c;
      return new Dec(c, parseInt(us, 10) - kesir.length);
    }

    ekle(o) {
      const e = Math.min(this.e, o.e);
      return Dec.duzelt(this.c * P10(this.e - e) + o.c * P10(o.e - e), e);
    }
    cikar(o) { return this.ekle(new Dec(-o.c, o.e)); }
    carp(o) { return Dec.duzelt(this.c * o.c, this.e + o.e); }
    // Python'un Decimal bölmesiyle aynı adımlar (_divide).
    bol(o) {
      if (o.c === 0n) throw new RangeError("sıfıra bölme");
      const neg = (this.c < 0n) !== (o.c < 0n);
      const a = mutlak(this.c), b = mutlak(o.c);
      if (a === 0n) return new Dec(0n, Math.max(this.e - o.e, -HANE * 4));
      const kayma = basamak(b) - basamak(a) + HANE + 1;
      let e = this.e - o.e - kayma;
      let q, r;
      if (kayma >= 0) { const s = a * P10(kayma); q = s / b; r = s % b; } else { const bb = b * P10(-kayma); q = a / bb; r = a % bb; }
      if (r !== 0n) { if (q % 5n === 0n) q += 1n; } else {
        const ideal = this.e - o.e;
        while (e < ideal && q % 10n === 0n) { q /= 10n; e += 1; }
      }
      return Dec.duzelt(neg ? -q : q, e);
    }
    // Kuruş gibi sabit ondalığa yuvarlar: yariYukari (ROUND_HALF_UP) ya da yariCift (ROUND_HALF_EVEN).
    nicele(us, mod) {
      if (this.e >= us) return new Dec(this.c * P10(this.e - us), us);
      return new Dec(bolYuvarla(this.c, us - this.e, mod), us);
    }
    kes() { // int(): sıfıra doğru
      if (this.e >= 0) return this.c * P10(this.e);
      const q = mutlak(this.c) / P10(-this.e);
      return this.c < 0n ? -q : q;
    }
    tamMi() { return this.e >= 0 || this.c % P10(-this.e) === 0n; }
    normalle() {
      if (this.c === 0n) return new Dec(0n, 0);
      const f = Dec.duzelt(this.c, this.e);
      let c = f.c, e = f.e;
      while (c % 10n === 0n) { c /= 10n; e += 1; }
      return new Dec(c, e);
    }
    karsilastir(o) {
      const e = Math.min(this.e, o.e);
      const a = this.c * P10(this.e - e), b = o.c * P10(o.e - e);
      return a < b ? -1 : a > b ? 1 : 0;
    }
    esit(o) { return this.karsilastir(o) === 0; }
    kucuk(o) { return this.karsilastir(o) < 0; }
    buyuk(o) { return this.karsilastir(o) > 0; }
    sifirMi() { return this.c === 0n; }
    mutlak() { return new Dec(mutlak(this.c), this.e); }
    // Python str(Decimal)
    toString() {
      const neg = this.c < 0n, coeff = mutlak(this.c).toString();
      const solBasamak = this.e + coeff.length;
      let nokta = (this.e <= 0 && solBasamak > -6) ? solBasamak : 1;
      let tam, kesir;
      if (nokta <= 0) { tam = "0"; kesir = "." + "0".repeat(-nokta) + coeff; }
      else if (nokta >= coeff.length) { tam = coeff + "0".repeat(nokta - coeff.length); kesir = ""; }
      else { tam = coeff.slice(0, nokta); kesir = "." + coeff.slice(nokta); }
      const us = solBasamak - nokta;
      const sonek = us !== 0 ? "E" + (us > 0 ? "+" : "-") + Math.abs(us) : "";
      return (neg ? "-" : "") + tam + kesir + sonek;
    }
    // Python format(d, "f"): üssüz, tüm basamaklar
    duz() {
      const neg = this.c < 0n, coeff = mutlak(this.c).toString();
      let s;
      if (this.e >= 0) s = coeff + "0".repeat(this.e);
      else if (-this.e >= coeff.length) s = "0." + "0".repeat(-this.e - coeff.length) + coeff;
      else s = coeff.slice(0, coeff.length + this.e) + "." + coeff.slice(coeff.length + this.e);
      return (neg ? "-" : "") + s;
    }
    // Python f"{d:,.{n}f}" (yarım değerde çifte yuvarlar)
    binlik(n) {
      const d = this.nicele(-n, "yariCift"), neg = d.c < 0n;
      let s = mutlak(d.c).toString().padStart(n + 1, "0");
      const tam = s.slice(0, s.length - n), kesir = s.slice(s.length - n);
      return (neg ? "-" : "") + tam.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (n > 0 ? "." + kesir : "");
    }
    toJSON() { return this.toString(); }
  }
  const D = (s) => { const d = Dec.dene(String(s)); if (d === null) throw new Error("Decimal: " + s); return d; };
  const topla = (liste, bas) => liste.reduce((t, x) => t.ekle(x), bas === undefined ? Dec.tam(0) : bas);

  // ---------------------------------------------------------------- Python benzeri yardımcılar
  const metinPy = (x) => (x === null || x === undefined ? "" : x);
  // Python repr(str)
  function repr(s) {
    const tirnak = s.includes("'") && !s.includes('"') ? '"' : "'";
    let o = "";
    for (const h of s) {
      const k = h.codePointAt(0);
      if (h === "\\") o += "\\\\";
      else if (h === tirnak) o += "\\" + h;
      else if (h === "\n") o += "\\n";
      else if (h === "\r") o += "\\r";
      else if (h === "\t") o += "\\t";
      else if (k < 0x20 || k === 0x7f) o += "\\x" + k.toString(16).padStart(2, "0");
      else o += h;
    }
    return tirnak + o + tirnak;
  }
  // html.escape(s, quote=True)
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
  const rstrip = (s, ch) => { let i = s.length; while (i > 0 && s[i - 1] === ch) i--; return s.slice(0, i); };

  class FaturaHatasi extends Error {}

  // ---------------------------------------------------------------- veri modeli (models.py; alan adları ve sırası aynı)
  const adres = () => ({ sokak: "", bina_adi: "", bina_no: "", kapi_no: "", mahalle: "", il: "", posta_kodu: "", ulke: "" });
  const taraf = () => ({ kimlik: "", kimlik_tipi: "", unvan: "", ad: "", soyad: "", vergi_dairesi: "", adres: adres(),
    telefon: "", eposta: "", web: "", diger_kimlikler: new Map() });
  const vergi = () => ({ kod: "", ad: "", oran: null, matrah: null, tutar: null, muafiyet_kodu: "", muafiyet_nedeni: "" });
  const kalem = () => ({ sira: "", kod: "", ad: "", aciklama: "", miktar: null, birim_kodu: "", birim: "", birim_fiyat: null,
    iskonto_orani: null, iskonto_tutari: null, artirim_tutari: null, tutar: null, vergiler: [], tevkifatlar: [] });
  const toplamlar = () => ({ kalem_toplami: null, iskonto_toplami: null, artirim_toplami: null, vergisiz_toplam: null,
    vergili_toplam: null, odenecek: null, vergi_toplami: null, kdv_toplami: null, tevkifat_toplami: null });
  const fatura = () => ({ no: "", ettn: "", tarih: "", saat: "", vade_tarihi: "", profil: "", tip: "", para_birimi: "TRY", kur: null,
    ubl_surumu: "", ozellestirme: "", satici: taraf(), alici: taraf(), kalemler: [], vergiler: [], tevkifatlar: [],
    toplamlar: toplamlar(), notlar: [], gonderim_sekli: "", internet_satisi: false, siparis_no: "", irsaliyeler: [],
    odeme_yontemi: "", iban: "", uyarilar: [] });

  const gorunenAd = (t) => t.unvan || [t.ad, t.soyad].filter(Boolean).join(" ");
  const kdvMi = (v) => v.kod === "0015" || v.ad.toUpperCase() === "KDV";
  const kalemKdv = (k) => k.vergiler.find(kdvMi) || null;
  const oranMetni = (oran) => (oran === null ? "" : oran.normalle().duz());
  const adresMetni = (a) => {
    let sokak = [a.sokak, a.bina_adi].filter(Boolean).join(" ");
    if (a.bina_no) sokak = (sokak + " No:" + a.bina_no).trim();
    if (a.kapi_no) sokak = (sokak + " Kapı:" + a.kapi_no).trim();
    const yer = [a.mahalle, a.il].filter(Boolean).join("/");
    return [sokak, a.posta_kodu, yer, a.ulke].filter(Boolean).join(" ");
  };
  // Python: {oran_metni: toplam_tutar}, ekleme sırası korunur
  function kdvDokumu(f) {
    const sonuc = new Map();
    for (const v of f.vergiler) {
      if (kdvMi(v)) {
        const anahtar = oranMetni(v.oran);
        sonuc.set(anahtar, (sonuc.get(anahtar) || Dec.tam(0)).ekle(v.tutar !== null ? v.tutar : Dec.tam(0)));
      }
    }
    return sonuc;
  }

  // ---------------------------------------------------------------- XML ağacı: { ns, ad, nitelik, metin, cocuklar }
  const NS = {
    inv: "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    cac: "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    cbc: "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    ext: "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
  };
  const KOK = "{" + NS.inv + "}Invoice";

  // DOM öğesini ağaca çevirir. Python'un ElementTree'si gibi: öğenin metni ilk alt öğeden öncekidir,
  // ad alanlı nitelikler (xmlns, xsi) atılır.
  function agacDomdan(el) {
    let metin = null;
    const cocuklar = [], nitelik = {};
    for (const n of Array.from(el.childNodes)) {
      if (n.nodeType === 1) cocuklar.push(agacDomdan(n));
      else if ((n.nodeType === 3 || n.nodeType === 4) && cocuklar.length === 0) metin = (metin === null ? "" : metin) + n.nodeValue;
    }
    for (const a of Array.from(el.attributes)) if (!a.namespaceURI) nitelik[a.name] = a.value;
    return { ns: el.namespaceURI || "", ad: el.localName, nitelik, metin, cocuklar };
  }

  function bulHepsi(el, yol) {
    let simdiki = [el];
    for (const adim of yol.split("/")) {
      const [on, ad] = adim.split(":");
      const ns = NS[on];
      const sonraki = [];
      for (const e of simdiki) for (const c of e.cocuklar) if (c.ns === ns && c.ad === ad) sonraki.push(c);
      simdiki = sonraki;
    }
    return simdiki;
  }
  const bul = (el, yol) => (el === null ? null : bulHepsi(el, yol)[0] || null);
  const metin = (el, yol) => {
    const b = bul(el, yol);
    return b === null || b.metin === null ? "" : b.metin.trim();
  };
  function dec(m) {
    if (!m) return null;
    const d = Dec.dene(m.trim());
    if (d === null) throw new FaturaHatasi("Sayı okunamadı: " + repr(m));
    return d;
  }
  const sayi = (el, yol) => dec(metin(el, yol));
  const topla_ = (...degerler) => degerler.filter((d) => d !== null && d !== undefined).reduce((t, d) => t.ekle(d), Dec.tam(0));

  // UN/ECE Rec. 20 birim kodları
  const BIRIMLER = {
    C62: "Adet", NIU: "Adet", KGM: "Kg", GRM: "Gr", LTR: "Lt", MTR: "m", MTK: "m²", MTQ: "m³", CMT: "cm", MMT: "mm", KTM: "km",
    DAY: "Gün", MON: "Ay", ANN: "Yıl", HUR: "Saat", MIN: "Dk", SET: "Set", PA: "Paket", BX: "Kutu", PR: "Çift", KWH: "kWh",
    MWH: "MWh", TNE: "Ton", DZN: "Düzine", CT: "Koli", BG: "Torba", RM: "Top", LM: "Metre (doğrusal)", NMP: "Bin Adet",
  };
  const UUID_RE = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

  // ---------------------------------------------------------------- bölümler (parser.py)
  function adresOku(el) {
    const a = adres();
    if (el === null) return a;
    a.sokak = metin(el, "cbc:StreetName"); a.bina_adi = metin(el, "cbc:BuildingName"); a.bina_no = metin(el, "cbc:BuildingNumber");
    a.kapi_no = metin(el, "cbc:Room"); a.mahalle = metin(el, "cbc:CitySubdivisionName"); a.il = metin(el, "cbc:CityName");
    a.posta_kodu = metin(el, "cbc:PostalZone"); a.ulke = metin(el, "cac:Country/cbc:Name");
    return a;
  }

  function tarafOku(sarmal) {
    const parti = bul(sarmal, "cac:Party");
    const t = taraf();
    if (parti === null) return t;
    for (const k of bulHepsi(parti, "cac:PartyIdentification/cbc:ID")) {
      const sema = (k.nitelik.schemeID || "").toUpperCase();
      const deger = (k.metin || "").trim();
      if (!deger) continue;
      if ((sema === "VKN" || sema === "TCKN") && !t.kimlik) { t.kimlik = deger; t.kimlik_tipi = sema; }
      else if (sema) t.diger_kimlikler.set(sema, deger);
    }
    t.unvan = metin(parti, "cac:PartyName/cbc:Name");
    t.ad = metin(parti, "cac:Person/cbc:FirstName");
    t.soyad = metin(parti, "cac:Person/cbc:FamilyName");
    t.vergi_dairesi = metin(parti, "cac:PartyTaxScheme/cac:TaxScheme/cbc:Name");
    t.adres = adresOku(bul(parti, "cac:PostalAddress"));
    t.telefon = metin(parti, "cac:Contact/cbc:Telephone");
    t.eposta = metin(parti, "cac:Contact/cbc:ElectronicMail");
    t.web = metin(parti, "cbc:WebsiteURI");
    if (!t.kimlik_tipi && t.kimlik) t.kimlik_tipi = t.kimlik.length === 10 ? "VKN" : t.kimlik.length === 11 ? "TCKN" : "";
    return t;
  }

  function vergiAltlari(toplamEl) {
    const sonuc = [];
    if (toplamEl === null) return sonuc;
    for (const alt of bulHepsi(toplamEl, "cac:TaxSubtotal")) {
      const v = vergi();
      v.kod = metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode");
      v.ad = metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:Name");
      v.oran = sayi(alt, "cbc:Percent");
      v.matrah = sayi(alt, "cbc:TaxableAmount");
      v.tutar = sayi(alt, "cbc:TaxAmount");
      v.muafiyet_kodu = metin(alt, "cac:TaxCategory/cbc:TaxExemptionReasonCode");
      v.muafiyet_nedeni = metin(alt, "cac:TaxCategory/cbc:TaxExemptionReason");
      sonuc.push(v);
    }
    return sonuc;
  }

  function kalemOku(satir) {
    const k = kalem();
    k.sira = metin(satir, "cbc:ID");
    k.kod = metin(satir, "cac:Item/cac:SellersItemIdentification/cbc:ID");
    k.ad = metin(satir, "cac:Item/cbc:Name");
    k.aciklama = metin(satir, "cac:Item/cbc:Description") || metin(satir, "cbc:Note");
    k.birim_fiyat = sayi(satir, "cac:Price/cbc:PriceAmount");
    k.tutar = sayi(satir, "cbc:LineExtensionAmount");
    const miktar = bul(satir, "cbc:InvoicedQuantity");
    if (miktar !== null) {
      k.miktar = dec((miktar.metin || "").trim());
      k.birim_kodu = (miktar.nitelik.unitCode || "").trim();
      k.birim = Object.prototype.hasOwnProperty.call(BIRIMLER, k.birim_kodu) ? BIRIMLER[k.birim_kodu] : k.birim_kodu;
    }
    for (const ic of bulHepsi(satir, "cac:AllowanceCharge")) {
      const tutar = sayi(ic, "cbc:Amount");
      const yuzde = sayi(ic, "cbc:MultiplierFactorNumeric");
      if (metin(ic, "cbc:ChargeIndicator").toLowerCase() === "true") k.artirim_tutari = topla_(k.artirim_tutari, tutar);
      else {
        k.iskonto_tutari = topla_(k.iskonto_tutari, tutar);
        if (yuzde !== null) k.iskonto_orani = yuzde.carp(Dec.tam(100));
      }
    }
    k.vergiler = vergiAltlari(bul(satir, "cac:TaxTotal"));
    k.tevkifatlar = vergiAltlari(bul(satir, "cac:WithholdingTaxTotal"));
    return k;
  }

  function toplamlarOku(kokEl, vergiler, tevkifatlar) {
    const t = toplamlar();
    t.kalem_toplami = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:LineExtensionAmount");
    t.iskonto_toplami = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:AllowanceTotalAmount");
    t.artirim_toplami = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:ChargeTotalAmount");
    t.vergisiz_toplam = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount");
    t.vergili_toplam = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount");
    t.odenecek = sayi(kokEl, "cac:LegalMonetaryTotal/cbc:PayableAmount");
    const tutarlar = bulHepsi(kokEl, "cac:TaxTotal/cbc:TaxAmount").filter((e) => e.metin).map((e) => dec(e.metin.trim()));
    if (tutarlar.length) t.vergi_toplami = topla_(...tutarlar);
    else if (vergiler.length) t.vergi_toplami = topla_(...vergiler.map((v) => v.tutar));
    const kdv = vergiler.filter(kdvMi).map((v) => v.tutar);
    t.kdv_toplami = kdv.length ? topla_(...kdv) : null;
    if (tevkifatlar.length) t.tevkifat_toplami = topla_(...tevkifatlar.map((v) => v.tutar));
    return t;
  }

  function kontrol(f) {
    const tol = D("0.05");
    if (!UUID_RE.test(f.ettn || "")) f.uyarilar.push("ETTN/UUID biçimi geçersiz: " + repr(f.ettn));
    if (!f.no) f.uyarilar.push("Fatura numarası (cbc:ID) boş");
    const t = f.toplamlar;
    const net = f.kalemler.map((k) => k.tutar).filter((x) => x !== null);
    if (net.length && t.kalem_toplami !== null) {
      const iskonto = topla_(...f.kalemler.map((k) => k.iskonto_tutari));
      const artirim = topla_(...f.kalemler.map((k) => k.artirim_tutari));
      const adaylar = [topla_(...net), topla_(...net).ekle(iskonto).cikar(artirim)];
      if (adaylar.every((a) => a.cikar(t.kalem_toplami).mutlak().buyuk(tol))) {
        f.uyarilar.push("Kalem tutarları toplamı (" + adaylar[0] + ") LineExtensionAmount (" + t.kalem_toplami + ") ile uyuşmuyor");
      }
    }
    if (t.vergisiz_toplam !== null && t.vergili_toplam !== null && t.vergi_toplami !== null) {
      if (t.vergisiz_toplam.ekle(t.vergi_toplami).cikar(t.vergili_toplam).mutlak().buyuk(tol)) {
        f.uyarilar.push("Vergisiz toplam + vergi toplamı, vergili toplamla uyuşmuyor");
      }
    }
  }

  function faturaOku(kokEl) {
    const f = fatura();
    f.ubl_surumu = metin(kokEl, "cbc:UBLVersionID");
    f.ozellestirme = metin(kokEl, "cbc:CustomizationID");
    f.profil = metin(kokEl, "cbc:ProfileID");
    f.no = metin(kokEl, "cbc:ID");
    f.ettn = metin(kokEl, "cbc:UUID");
    f.tarih = metin(kokEl, "cbc:IssueDate"); f.saat = metin(kokEl, "cbc:IssueTime");
    f.vade_tarihi = metin(kokEl, "cbc:DueDate") || metin(kokEl, "cac:PaymentMeans/cbc:PaymentDueDate");
    f.tip = metin(kokEl, "cbc:InvoiceTypeCode");
    f.para_birimi = metin(kokEl, "cbc:DocumentCurrencyCode") || "TRY";
    f.notlar = bulHepsi(kokEl, "cbc:Note").filter((n) => n.metin && n.metin.trim()).map((n) => n.metin.trim());

    f.satici = tarafOku(bul(kokEl, "cac:AccountingSupplierParty"));
    f.alici = tarafOku(bul(kokEl, "cac:AccountingCustomerParty"));
    f.kalemler = bulHepsi(kokEl, "cac:InvoiceLine").map(kalemOku);
    f.vergiler = bulHepsi(kokEl, "cac:TaxTotal").flatMap(vergiAltlari);
    f.tevkifatlar = bulHepsi(kokEl, "cac:WithholdingTaxTotal").flatMap(vergiAltlari);
    f.toplamlar = toplamlarOku(kokEl, f.vergiler, f.tevkifatlar);

    for (const yol of ["cac:PricingExchangeRate", "cac:PaymentExchangeRate"]) {
      const hedef = metin(kokEl, yol + "/cbc:TargetCurrencyCode");
      if (bul(kokEl, yol) !== null && (hedef === "" || hedef === "TRY")) {
        f.kur = sayi(kokEl, yol + "/cbc:CalculationRate");
        if (f.kur !== null) break;
      }
    }

    f.siparis_no = metin(kokEl, "cac:OrderReference/cbc:ID");
    f.irsaliyeler = bulHepsi(kokEl, "cac:DespatchDocumentReference").map((d) => metin(d, "cbc:ID")).filter(Boolean);
    f.odeme_yontemi = metin(kokEl, "cac:PaymentMeans/cbc:PaymentMeansCode");
    f.iban = metin(kokEl, "cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID");

    for (const ref of bulHepsi(kokEl, "cac:AdditionalDocumentReference")) {
      const kod = metin(ref, "cbc:DocumentTypeCode"), refId = metin(ref, "cbc:ID"), deger = metin(ref, "cbc:DocumentType");
      if (kod === "SendingType" || refId === "SendType") f.gonderim_sekli = deger.toUpperCase();
      else if (kod === "EArchiveType" && deger.toUpperCase() === "INTERNET") f.internet_satisi = true;
      else if (refId === "IsInternetSale") f.internet_satisi = deger.toLowerCase() === "true";
    }
    kontrol(f);
    return f;
  }

  // Ayrıştırılmış ağacın kökünden fatura okur (kök UBL-TR Invoice değilse FaturaHatasi).
  function okuAgac(agac) {
    const etiket = (agac.ns ? "{" + agac.ns + "}" : "") + agac.ad;
    if (etiket !== KOK) {
      throw new FaturaHatasi("UBL-TR Invoice bekleniyordu, kök öğe: " + repr(etiket) +
        (agac.ad === "Invoice" ? " (ad alanı yok ya da farklı)" : ""));
    }
    return faturaOku(agac);
  }

  // DOCTYPE/ENTITY içeren XML (XXE ve "billion laughs" saldırıları) okunmaz. `bayt`: Uint8Array.
  function guvenlikKontrol(bayt) {
    let bas = "";
    for (let i = 0; i < Math.min(bayt.length, 4096); i++) bas += String.fromCharCode(bayt[i]);
    bas = bas.toUpperCase();
    if (bas.includes("<!DOCTYPE") || bas.includes("<!ENTITY")) throw new FaturaHatasi("DOCTYPE/ENTITY içeren XML güvenlik nedeniyle reddedildi");
  }

  // Tarayıcı: XML metninden fatura okur (DOMParser).
  function okuMetin(xml) {
    const doc = new DOMParser().parseFromString(xml, "application/xml");
    const hata = doc.getElementsByTagName("parsererror");
    if (hata.length) {
      const ham = hata[0].textContent.replace(/\s+/g, " ").trim();
      const ayrinti = /(?:error on line|XML Parsing Error).*?(?=\s*Below is a rendering|\s*Location:|$)/i.exec(ham);
      throw new FaturaHatasi("XML ayrıştırılamadı: " + (ayrinti ? ayrinti[0] : ham));
    }
    return okuAgac(agacDomdan(doc.documentElement));
  }

  // Tarayıcı: dosya baytlarından fatura okur. XML bildirimindeki karakter kodlamasına uyar (varsayılan UTF-8).
  function okuBayt(bayt) {
    bayt = bayt instanceof Uint8Array ? bayt : new Uint8Array(bayt);
    guvenlikKontrol(bayt);
    let kodlama = "utf-8";
    const bas = new TextDecoder("latin1").decode(bayt.slice(0, 200));
    const m = /^\s*<\?xml[^>]*encoding\s*=\s*["']([A-Za-z0-9._-]+)["']/.exec(bas);
    if (m) { try { new TextDecoder(m[1]); kodlama = m[1]; } catch (e) { /* bilinmeyen kodlama: UTF-8 */ } }
    return okuMetin(new TextDecoder(kodlama).decode(bayt));
  }

  // ---------------------------------------------------------------- JSON (export.py)
  function jsonDeger(v, girinti, sev) {
    if (v === null || v === undefined) return "null";
    if (v instanceof Dec) return JSON.stringify(v.toString());
    if (typeof v === "boolean") return v ? "true" : "false";
    if (typeof v === "number") return String(v);
    if (typeof v === "string") return JSON.stringify(v);
    const ic = girinti === null ? "" : "\n" + " ".repeat(girinti * (sev + 1));
    const dis = girinti === null ? "" : "\n" + " ".repeat(girinti * sev);
    const ayrac = girinti === null ? ", " : ",";
    if (Array.isArray(v)) {
      if (!v.length) return "[]";
      return "[" + ic + v.map((x) => jsonDeger(x, girinti, sev + 1)).join(ayrac + ic) + dis + "]";
    }
    const girdiler = v instanceof Map ? Array.from(v.entries()) : Object.entries(v);
    if (!girdiler.length) return "{}";
    return "{" + ic + girdiler.map(([a, b]) => JSON.stringify(a) + ": " + jsonDeger(b, girinti, sev + 1)).join(ayrac + ic) + dis + "}";
  }
  const sozluge = (f) => Object.assign({}, f, { kdv_dokumu: kdvDokumu(f) });
  function jsonMetni(faturalar, girinti) {
    girinti = girinti === undefined ? 2 : girinti;
    const veri = Array.isArray(faturalar) ? faturalar.map(sozluge) : sozluge(faturalar);
    return jsonDeger(veri, girinti, 0);
  }

  // ---------------------------------------------------------------- CSV
  const OZET_SUTUNLARI = ["dosya", "fatura_no", "ettn", "tarih", "saat", "profil", "tip", "para_birimi", "kur",
    "satici_kimlik", "satici_unvan", "alici_kimlik", "alici_unvan", "kalem_sayisi", "kalem_toplami", "iskonto_toplami",
    "vergisiz_toplam", "kdv_toplami", "vergi_toplami", "tevkifat_toplami", "vergili_toplam", "odenecek", "kdv_dokumu", "uyarilar"];
  const KALEM_SUTUNLARI = ["dosya", "fatura_no", "tarih", "satici_unvan", "alici_unvan", "para_birimi", "sira", "kod", "ad",
    "miktar", "birim", "birim_fiyat", "iskonto_orani", "iskonto_tutari", "tutar", "kdv_orani", "kdv_tutari"];
  const METIN_SUTUNLARI = new Set(["dosya", "fatura_no", "satici_unvan", "alici_unvan", "kod", "ad", "uyarilar", "kdv_dokumu"]);

  const guvenli = (d) => (["=", "+", "-", "@", "\t", "\r"].includes(d.slice(0, 1)) ? "'" + d : d);
  function hucre(deger, virgul) {
    if (deger === null || deger === undefined) return "";
    if (deger instanceof Dec) { const m = deger.duz(); return virgul ? m.replace(".", ",") : m; }
    return String(deger);
  }
  function ozetSatiri(dosya, f, virgul) {
    const t = f.toplamlar;
    const kdv = Array.from(kdvDokumu(f).entries()).map(([oran, tutar]) => "%" + oran + ": " + hucre(tutar, virgul)).join("; ");
    return {
      dosya, fatura_no: f.no, ettn: f.ettn, tarih: f.tarih, saat: f.saat, profil: f.profil, tip: f.tip, para_birimi: f.para_birimi,
      kur: hucre(f.kur, virgul), satici_kimlik: f.satici.kimlik, satici_unvan: gorunenAd(f.satici), alici_kimlik: f.alici.kimlik,
      alici_unvan: gorunenAd(f.alici), kalem_sayisi: f.kalemler.length, kalem_toplami: hucre(t.kalem_toplami, virgul),
      iskonto_toplami: hucre(t.iskonto_toplami, virgul), vergisiz_toplam: hucre(t.vergisiz_toplam, virgul),
      kdv_toplami: hucre(t.kdv_toplami, virgul), vergi_toplami: hucre(t.vergi_toplami, virgul),
      tevkifat_toplami: hucre(t.tevkifat_toplami, virgul), vergili_toplam: hucre(t.vergili_toplam, virgul),
      odenecek: hucre(t.odenecek, virgul), kdv_dokumu: kdv, uyarilar: f.uyarilar.join(" | "),
    };
  }
  function kalemSatirlari(dosya, f, virgul) {
    return f.kalemler.map((k) => {
      const kdv = kalemKdv(k);
      return {
        dosya, fatura_no: f.no, tarih: f.tarih, satici_unvan: gorunenAd(f.satici), alici_unvan: gorunenAd(f.alici),
        para_birimi: f.para_birimi, sira: k.sira, kod: k.kod, ad: k.ad, miktar: hucre(k.miktar, virgul), birim: k.birim,
        birim_fiyat: hucre(k.birim_fiyat, virgul), iskonto_orani: hucre(k.iskonto_orani, virgul),
        iskonto_tutari: hucre(k.iskonto_tutari, virgul), tutar: hucre(k.tutar, virgul),
        kdv_orani: hucre(kdv && kdv.oran !== null ? kdv.oran.normalle() : null, virgul), kdv_tutari: hucre(kdv ? kdv.tutar : null, virgul),
      };
    });
  }
  function csvMetni(faturalar, o) {
    o = o || {};
    const ayirac = o.ayirac === undefined ? "," : o.ayirac;
    const sutunlar = o.kalemler ? KALEM_SUTUNLARI : OZET_SUTUNLARI;
    const alan = (d) => {
      const m = String(d);
      return m.includes(ayirac) || m.includes('"') || m.includes("\n") || m.includes("\r") ? '"' + m.replace(/"/g, '""') + '"' : m;
    };
    const satir = (r) => sutunlar.map((s) => alan(METIN_SUTUNLARI.has(s) && typeof r[s] === "string" ? guvenli(r[s]) : r[s])).join(ayirac);
    const cikti = [sutunlar.map(alan).join(ayirac)];
    for (const oge of faturalar) {
      const [dosya, f] = Array.isArray(oge) ? oge : ["", oge];
      const satirlar = o.kalemler ? kalemSatirlari(dosya, f, o.virgul) : [ozetSatiri(dosya, f, o.virgul)];
      for (const r of satirlar) cikti.push(satir(r));
    }
    return cikti.join("\n") + "\n";
  }

  // ---------------------------------------------------------------- HTML görünümü (gorunum.py)
  const PARA_SEMBOLLERI = { TRY: "TL", TL: "TL", EUR: "EUR", USD: "USD", GBP: "GBP" };
  const PROFIL_ADLARI = {
    TEMELFATURA: "e-Fatura (Temel)", TICARIFATURA: "e-Fatura (Ticari)", EARSIVFATURA: "e-Arşiv Fatura", IHRACAT: "e-Fatura (İhracat)",
    YOLCUBERABERFATURA: "e-Fatura (Yolcu Beraber)", KAMU: "e-Fatura (Kamu)", HKS: "e-Fatura (HKS)",
  };
  const TIP_ADLARI = { SATIS: "Satış", IADE: "İade", TEVKIFAT: "Tevkifat", ISTISNA: "İstisna", OZELMATRAH: "Özel Matrah", IHRACKAYITLI: "İhraç Kayıtlı", SGK: "SGK" };
  const al = (o, k, varsayilan) => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : varsayilan);

  function trSayi(deger, ondalik) {
    if (deger === null) return "";
    const m = deger.binlik(ondalik === undefined ? 2 : ondalik);
    return m.replace(/,/g, "\0").replace(/\./g, ",").replace(/\0/g, ".");
  }
  function miktarMetni(deger) {
    if (deger === null) return "";
    if (deger.tamMi()) return trSayi(deger, 0);
    return rstrip(rstrip(trSayi(deger, 4), "0"), ",");
  }
  const tarihMetni = (iso) => { const p = iso.split("-"); return p.length === 3 ? p.reverse().join(".") : iso; };
  const paraMetni = (deger, pb) => (deger === null ? "" : trSayi(deger) + " " + al(PARA_SEMBOLLERI, pb, pb));
  const yuzdeMetni = (oran) => oran.normalle().duz().replace(".", ",");
  const vergiAdi = (v) => { const ad = v.ad || v.kod || "Vergi"; return v.oran !== null ? ad + " %" + yuzdeMetni(v.oran) : ad; };

  function tarafKutusu(baslik, t) {
    const satirlar = ["<strong>" + esc(gorunenAd(t)) + "</strong>"];
    const a = adresMetni(t.adres);
    if (a) satirlar.push(esc(a));
    if (t.vergi_dairesi) satirlar.push("Vergi Dairesi: " + esc(t.vergi_dairesi));
    if (t.kimlik) satirlar.push(esc(t.kimlik_tipi || "VKN/TCKN") + ": " + esc(t.kimlik));
    for (const [ad, deger] of t.diger_kimlikler) satirlar.push(esc(ad) + ": " + esc(deger));
    if (t.telefon) satirlar.push("Tel: " + esc(t.telefon));
    if (t.eposta) satirlar.push("E-posta: " + esc(t.eposta));
    if (t.web) satirlar.push("Web: " + esc(t.web));
    return '<div class="kutu"><h3>' + esc(baslik) + "</h3><p>" + satirlar.join("<br>") + "</p></div>";
  }

  const CSS = `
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
`;

  function htmlMetni(f) {
    const pb = f.para_birimi;
    const baslik = al(PROFIL_ADLARI, f.profil, "Fatura");
    const tip = al(TIP_ADLARI, f.tip, f.tip);

    const bilgi = [["Fatura No", f.no], ["Tarih", tarihMetni(f.tarih) + (f.saat ? " " + f.saat : "")]];
    if (f.vade_tarihi) bilgi.push(["Vade", tarihMetni(f.vade_tarihi)]);
    if (tip) bilgi.push(["Fatura Tipi", tip]);
    if (f.siparis_no) bilgi.push(["Sipariş No", f.siparis_no]);
    if (f.irsaliyeler.length) bilgi.push(["İrsaliye", f.irsaliyeler.join(", ")]);
    if (f.kur !== null && pb !== "TRY") bilgi.push(["Döviz Kuru", trSayi(f.kur, 4)]);
    const bilgiHtml = bilgi.map(([a, b]) => "<tr><td>" + esc(a) + "</td><td>" + esc(b) + "</td></tr>").join("");

    const satirlar = [];
    f.kalemler.forEach((k, idx) => {
      const kdv = kalemKdv(k);
      let iskonto = "";
      if (k.iskonto_tutari !== null && !k.iskonto_tutari.sifirMi()) {
        const oran = k.iskonto_orani !== null && !k.iskonto_orani.sifirMi() ? " (%" + yuzdeMetni(k.iskonto_orani) + ")" : "";
        iskonto = trSayi(k.iskonto_tutari) + oran;
      }
      let ad = esc(k.ad);
      if (k.aciklama) ad += '<div class="kucuk">' + esc(k.aciklama) + "</div>";
      if (k.kod) ad += '<div class="kucuk">Kod: ' + esc(k.kod) + "</div>";
      satirlar.push(
        "<tr>" +
        "<td>" + esc(k.sira || String(idx + 1)) + "</td><td>" + ad + "</td>" +
        '<td class="sag">' + miktarMetni(k.miktar) + " " + esc(k.birim) + "</td>" +
        '<td class="sag">' + trSayi(k.birim_fiyat) + "</td>" +
        '<td class="sag">' + iskonto + "</td>" +
        '<td class="sag">' + (kdv ? esc(vergiAdi(kdv)) : "") + "</td>" +
        '<td class="sag">' + (kdv ? trSayi(kdv.tutar) : "") + "</td>" +
        '<td class="sag">' + trSayi(k.tutar) + "</td>" +
        "</tr>");
    });

    const vergiSatirlari = f.vergiler.map((v) =>
      "<tr>" +
      "<td>" + esc(vergiAdi(v)) + "</td><td>" + trSayi(v.matrah) + "</td><td>" + trSayi(v.tutar) + "</td>" +
      "<td style='text-align:left'>" + esc(v.muafiyet_nedeni || v.muafiyet_kodu) + "</td></tr>").join("");
    const tevkifatSatirlari = f.tevkifatlar.map((v) =>
      "<tr><td>" + esc(vergiAdi(v)) + "</td><td>" + trSayi(v.matrah) + "</td><td>" + trSayi(v.tutar) + "</td><td></td></tr>").join("");
    let vergiTablosu = "";
    if (vergiSatirlari || tevkifatSatirlari) {
      const ek = tevkifatSatirlari ? "<tr><th colspan='4' style='text-align:left'>Tevkifat</th></tr>" + tevkifatSatirlari : "";
      vergiTablosu = "<table class='vergi'><tr><th>Vergi</th><th>Matrah</th><th>Tutar</th><th></th></tr>" + vergiSatirlari + ek + "</table>";
    }

    const t = f.toplamlar;
    const toplamSatirlari = [];
    const ekle = (etiket, deger, sinif) => {
      if (deger !== null) toplamSatirlari.push("<tr class='" + (sinif || "") + "'><td>" + etiket + "</td><td class='sag'>" + paraMetni(deger, pb) + "</td></tr>");
    };
    const doluysa = (d) => (d !== null && !d.sifirMi() ? d : null);
    ekle("Mal/Hizmet Toplamı", t.kalem_toplami);
    ekle("Toplam İskonto", doluysa(t.iskonto_toplami));
    ekle("Toplam Artırım", doluysa(t.artirim_toplami));
    ekle("Vergiler Hariç Tutar", t.vergisiz_toplam);
    ekle("Hesaplanan KDV", t.kdv_toplami);
    if (t.vergi_toplami !== null && (t.kdv_toplami === null || !t.vergi_toplami.esit(t.kdv_toplami))) ekle("Toplam Vergi", t.vergi_toplami);
    ekle("Vergiler Dahil Tutar", t.vergili_toplam);
    ekle("Tevkifat", t.tevkifat_toplami);
    ekle("Ödenecek Tutar", t.odenecek, "genel");

    const notlar = f.notlar.map((n) => "<p>" + esc(n) + "</p>");
    if (f.iban) notlar.push("<p>IBAN: " + esc(f.iban) + "</p>");
    if (f.profil === "EARSIVFATURA") {
      if (f.gonderim_sekli === "ELEKTRONIK") notlar.push("<p>e-Arşiv izni kapsamında elektronik ortamda iletilmiştir.</p>");
      if (f.internet_satisi) notlar.push("<p>Bu satış internet üzerinden yapılmıştır.</p>");
    }
    const notlarHtml = notlar.length ? "<div class='notlar'>" + notlar.join("") + "</div>" : "";

    let uyariHtml = "";
    if (f.uyarilar.length) uyariHtml = "<div class='uyari'><strong>Uyarı:</strong> " + f.uyarilar.map(esc).join("; ") + "</div>";

    return `<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(baslik)} ${esc(f.no)}</title>
<style>${CSS}</style>
</head>
<body>
<div class="sayfa">
  <div class="ust">
    <div><h1>${esc(baslik)}</h1><div class="alt">ETTN: ${esc(f.ettn)}</div></div>
    <table class="bilgi">${bilgiHtml}</table>
  </div>
  <div class="taraflar">
    ${tarafKutusu("Satıcı", f.satici)}
    ${tarafKutusu("Alıcı", f.alici)}
  </div>
  <table class="kalemler">
    <thead><tr><th>#</th><th>Mal / Hizmet</th><th class="sag">Miktar</th><th class="sag">Birim Fiyat</th><th class="sag">İskonto</th><th class="sag">KDV</th><th class="sag">KDV Tutarı</th><th class="sag">Tutar</th></tr></thead>
    <tbody>${satirlar.join("")}</tbody>
  </table>
  <div class="alt-blok">
    <div>${vergiTablosu}</div>
    <table class="toplam">${toplamSatirlari.join("")}</table>
  </div>
  ${notlarHtml}
  ${uyariHtml}
  <div class="alt-yazi">Para birimi: ${esc(pb)}. Bu görünüm efatura-okuyucu ile XML'den üretilmiştir; GİB'in resmi şablonu değildir, hukuki belge XML dosyasıdır. PDF için tarayıcıda Yazdır &rarr; PDF olarak kaydet.</div>
</div>
</body>
</html>
`;
  }

  const api = {
    Dec, FaturaHatasi, okuAgac, okuMetin, okuBayt, agacDomdan, guvenlikKontrol, jsonMetni, csvMetni, htmlMetni, trSayi,
    kdvDokumu, gorunenAd, kalemKdv, adresMetni, OZET_SUTUNLARI, KALEM_SUTUNLARI,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else kok.EfaturaOkuyucu = api;
})(this);
