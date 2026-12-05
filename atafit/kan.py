"""Kan değerleri: PDF/metin okuma, referans kontrolü, branş yönlendirmesi.

Teşhis koymaz, takviye veya doz önermez."""
import math
import re

import pandas as pd

# (alt, üst) None = o yönde sınır yok
KAN_REFERANS = {
    "hemoglobin":  dict(ad="Hemoglobin", birim="g/dL", alias=["hemoglobin", "hgb"],
                        erkek=(13.5, 17.5), kadin=(12.0, 15.5),
                        dusuk=("Hematoloji / Dahiliye", "Kansızlık açısından değerlendirilmeli; ferritin, B12 ve folat ile birlikte yorumlanır."),
                        yuksek=("Dahiliye", "Sıvı kaybı veya başka nedenler açısından değerlendirilmeli.")),
    "ferritin":    dict(ad="Ferritin", birim="ng/mL", alias=["ferritin"],
                        erkek=(30, 400), kadin=(15, 150),
                        dusuk=("Dahiliye", "Demir depoları düşük olabilir. Demir takviyesine doktora danışmadan başlama."),
                        yuksek=("Dahiliye", "Enflamasyon veya demir yüklenmesi açısından değerlendirilmeli.")),
    "vitamin_d":   dict(ad="D Vitamini (25-OH)", birim="ng/mL", alias=["vitamin d", "d vitamini", "25-oh", "25 oh", "25-hidroksi"],
                        erkek=(30, 100), kadin=(30, 100),
                        dusuk=("Dahiliye / Endokrinoloji", "Eksiklik kas fonksiyonu ve kemik sağlığını etkileyebilir. Takviye ve dozu doktor belirlemeli."),
                        yuksek=("Dahiliye", "Fazla takviye kullanımı açısından kontrol edilmeli.")),
    "b12":         dict(ad="B12 Vitamini", birim="pg/mL", alias=["b12", "kobalamin", "cobalamin"],
                        erkek=(200, 900), kadin=(200, 900),
                        dusuk=("Dahiliye", "Yorgunluk ve uyuşma yapabilir. Emilim sorunu açısından değerlendirilmeli."),
                        yuksek=("Dahiliye", "Genellikle takviyeye bağlıdır, doktora bilgi ver.")),
    "folat":       dict(ad="Folat", birim="ng/mL", alias=["folat", "folik asit", "folate"],
                        erkek=(3.0, None), kadin=(3.0, None),
                        dusuk=("Dahiliye", "Beslenme ve kansızlık açısından değerlendirilmeli."), yuksek=None),
    "tsh":         dict(ad="TSH", birim="mIU/L", alias=["tsh"],
                        erkek=(0.4, 4.0), kadin=(0.4, 4.0),
                        dusuk=("Endokrinoloji", "Tiroid fazla çalışıyor olabilir (kilo kaybı, çarpıntı)."),
                        yuksek=("Endokrinoloji", "Tiroid az çalışıyor olabilir (yorgunluk, kilo alma).")),
    "glukoz":      dict(ad="Açlık Glukozu", birim="mg/dL", alias=["aclik glukoz", "açlık glukoz", "aclik kan sekeri", "glukoz", "glucose"],
                        erkek=(70, 99), kadin=(70, 99),
                        dusuk=("Dahiliye", "Antrenman öncesi beslenmeni gözden geçir. Tekrarlıyorsa doktora git."),
                        yuksek=("Endokrinoloji / Dahiliye", "İnsülin direnci veya diyabet açısından HbA1c ile değerlendirilmeli.")),
    "hba1c":       dict(ad="HbA1c", birim="%", alias=["hba1c", "a1c"],
                        erkek=(None, 5.6), kadin=(None, 5.6), dusuk=None,
                        yuksek=("Endokrinoloji", "Son 3 ayın kan şekeri ortalaması yüksek: prediyabet/diyabet değerlendirmesi.")),
    "ldl":         dict(ad="LDL Kolesterol", birim="mg/dL", alias=["ldl"],
                        erkek=(None, 129), kadin=(None, 129), dusuk=None,
                        yuksek=("Kardiyoloji / Dahiliye", "Kardiyovasküler risk açısından değerlendirilmeli.")),
    "hdl":         dict(ad="HDL Kolesterol", birim="mg/dL", alias=["hdl"],
                        erkek=(40, None), kadin=(50, None),
                        dusuk=("Kardiyoloji / Dahiliye", "Düzenli aerobik egzersiz HDL'yi destekler. Risk değerlendirmesi önerilir."), yuksek=None),
    "trigliserid": dict(ad="Trigliserid", birim="mg/dL", alias=["trigliserid", "triglycerid"],
                        erkek=(None, 149), kadin=(None, 149), dusuk=None,
                        yuksek=("Dahiliye / Kardiyoloji", "Beslenme (şeker, alkol) ve metabolik risk açısından değerlendirilmeli.")),
    "total_kol":   dict(ad="Total Kolesterol", birim="mg/dL", alias=["total kolesterol", "kolesterol total", "total cholesterol"],
                        erkek=(None, 199), kadin=(None, 199), dusuk=None,
                        yuksek=("Dahiliye", "LDL/HDL dağılımı ile birlikte yorumlanmalı.")),
    "alt":         dict(ad="ALT", birim="U/L", alias=["alt", "sgpt"],
                        erkek=(None, 50), kadin=(None, 35), dusuk=None,
                        yuksek=("Gastroenteroloji / Dahiliye", "Karaciğer değeri. Ağır antrenman ve bazı takviyeler yükseltebilir.")),
    "ast":         dict(ad="AST", birim="U/L", alias=["ast", "sgot"],
                        erkek=(None, 40), kadin=(None, 35), dusuk=None,
                        yuksek=("Dahiliye", "Kas hasarıyla da yükselir. Testten önceki 48 saatte ağır antrenman yaptıysan tekrar ölçtür.")),
    "kreatinin":   dict(ad="Kreatinin", birim="mg/dL", alias=["kreatinin", "creatinine"],
                        erkek=(0.7, 1.3), kadin=(0.6, 1.1),
                        dusuk=("Dahiliye", "Kas kütlesi düşükse görülebilir."),
                        yuksek=("Nefroloji / Dahiliye", "Kreatin takviyesi ve yüksek kas kütlesi yükseltebilir. Böbrek fonksiyonu (eGFR) ile değerlendirilmeli.")),
    "ck":          dict(ad="CK (Kreatin Kinaz)", birim="U/L", alias=["kreatin kinaz", "creatine kinase", "cpk", "ck"],
                        erkek=(None, 200), kadin=(None, 170), dusuk=None,
                        yuksek=("Dahiliye", "Antrenman sonrası yükselmesi normaldir. 48-72 saat dinlenip tekrar ölçtür. Koyu renkli idrar veya şiddetli kas ağrısı varsa acile git.")),
    "testosteron": dict(ad="Total Testosteron", birim="ng/dL", alias=["testosteron", "testosterone"],
                        erkek=(300, 1000), kadin=(15, 70),
                        dusuk=("Endokrinoloji / Üroloji", "Uyku, aşırı antrenman ve düşük kalori etkileyebilir. Sabah tekrar ölçümü önerilir."),
                        yuksek=("Endokrinoloji", "Değerlendirme gerekir.")),
    "magnezyum":   dict(ad="Magnezyum", birim="mg/dL", alias=["magnezyum", "magnesium"],
                        erkek=(1.7, 2.2), kadin=(1.7, 2.2),
                        dusuk=("Dahiliye", "Kramp ve yorgunlukla ilişkili olabilir."), yuksek=("Dahiliye", "Değerlendirme gerekir.")),
}


# Okuyucu için ek bilgiler: haric = satırda bu ifade varsa o test değildir (ör. "serbest testosteron"),
# birimler = farklı birimden kanonik birime çarpan, kaynak = notun dayandığı araştırma/kılavuz (bilim.KAYNAKLAR)
EK = {
    "hemoglobin": dict(alias=["hemoglobin", "hgb", "hb"],
                       haric=["a1c", "glikolize", "glikozile", "ortalama eritrosit", "mch"]),
    "ferritin": dict(alias=["ferritin"]),
    "vitamin_d": dict(alias=["vitamin d", "vitamin d3", "d vitamini", "25-oh vitamin d", "25(oh) vitamin d",
                             "25-hidroksi vitamin d", "25 oh vitamin d", "25-oh", "25 oh"],
                      birimler={"nmol/l": 0.4}, kaynak=["iom2011", "endo2024"], kanit_esik=True),
    "b12": dict(alias=["b12", "vitamin b12", "b12 vitamini", "vit. b12", "kobalamin", "cobalamin"]),
    "folat": dict(alias=["folat", "folik asit", "folate"]),
    "tsh": dict(alias=["tsh", "tiroid stimulan hormon", "tirotropin"]),
    "glukoz": dict(alias=["aclik glukozu", "aclik glukoz", "glukoz", "aclik kan sekeri", "glucose", "aclik plazma glukozu"],
                   haric=["ortalama glukoz", "eag", "tokluk", "ogtt"], birimler={"mmol/l": 18.0}, kaynak=["ada2025"]),
    "hba1c": dict(alias=["hba1c", "a1c", "hemoglobin a1c", "glikolize hemoglobin", "glikozile hemoglobin"],
                  birimler={"mmol/mol": "ifcc"}, kaynak=["ada2025"]),
    "ldl": dict(alias=["ldl", "ldl kolesterol", "ldl-kolesterol", "kolesterol ldl", "ldl-c"], haric=["vldl"]),
    "hdl": dict(alias=["hdl", "hdl kolesterol", "hdl-kolesterol", "kolesterol hdl", "hdl-c"], haric=["non-hdl", "non hdl"]),
    "trigliserid": dict(alias=["trigliserid", "trigliserit", "trigliseridler", "triglycerid", "triglyceride", "triglycerides"]),
    "total_kol": dict(alias=["total kolesterol", "kolesterol total", "kolesterol, total", "kolesterol (total)",
                             "total cholesterol", "kolesterol"],
                      haric=["ldl", "hdl", "vldl", "non-hdl"]),
    "alt": dict(alias=["alt", "sgpt", "alanin aminotransferaz"], kaynak=["pettersson2008"]),
    "ast": dict(alias=["ast", "sgot", "aspartat aminotransferaz"], kaynak=["pettersson2008"]),
    "kreatinin": dict(alias=["kreatinin", "creatinine"], birimler={"µmol/l": 1 / 88.4, "umol/l": 1 / 88.4},
                      kaynak=["kreider2017"]),
    "ck": dict(alias=["kreatin kinaz", "creatine kinase", "kreatin fosfokinaz", "cpk", "ck"],
               haric=["ck-mb", "ckmb", "ck mb"], kaynak=["pettersson2008"]),
    "testosteron": dict(alias=["testosteron", "total testosteron", "testosteron, total", "testosterone"],
                        haric=["serbest", "free", "biyoyararlanilabilir"], birimler={"ng/ml": 100, "nmol/l": 28.84},
                        kaynak=["leproult2011"]),
    "magnezyum": dict(alias=["magnezyum", "magnesium"]),
}
# Birim yazılmamışsa değerin büyüklüğünden birimi çıkar: (yön, eşik, çarpan)
EK["testosteron"]["birimsiz"] = ("<", {"erkek": 30, "kadin": 1.5, None: 12}, 100)   # ng/mL -> ng/dL
EK["kreatinin"]["birimsiz"] = (">", 20, 1 / 88.4)       # 50-120 µmol/L -> mg/dL
EK["hba1c"]["birimsiz"] = (">", 20, "ifcc")             # 20-80 mmol/mol -> %
EK["vitamin_d"]["birimsiz"] = (">", 150, 0.4)           # 150 ng/mL üstü neredeyse görülmez -> nmol/L
for _k, _e in EK.items():
    KAN_REFERANS[_k].update({"haric": [], "birimler": {}, "kaynak": [], "kanit_esik": False, "birimsiz": None, **_e})

# D vitamini: kanıta dayalı eşik (IOM 2011: 20 ng/mL nüfusun %97,5'inin ihtiyacını karşılar). Laboratuvarın
# 30 ng/mL alt sınırı kullanılmaz; Endokrin Derneği 2024 sağlıklı yetişkinde 20-30 arası için hedef tanımlamıyor.
KAN_REFERANS["vitamin_d"].update(erkek=(20, 100), kadin=(20, 100), dusuk=(
    "Dahiliye / Endokrinoloji",
    "20 ng/mL altı düşük kabul ediliyor. Sağlıklı yetişkinde rutin ölçüm ve 30 hedefi önerilmiyor; takviye kararını hekim verir."))
KAN_REFERANS["glukoz"]["yuksek"] = ("Endokrinoloji / Dahiliye",
    "100-125 mg/dL prediyabet aralığı, 126 ve üstü diyabet eşiği; tanı için tekrar ölçüm ve HbA1c gerekir.")
KAN_REFERANS["hba1c"]["yuksek"] = ("Endokrinoloji",
    "%5,7-6,4 prediyabet aralığı, %6,5 ve üstü diyabet eşiği; tanıyı hekim tekrar testle koyar.")
KAN_REFERANS["alt"]["yuksek"] = ("Gastroenteroloji / Dahiliye",
    "Ağır ağırlık antrenmanı ALT'yi 7 gün kadar yüksek tutabilir. Antrenmana 1 hafta ara verip tekrar ölçtür.")
KAN_REFERANS["ast"]["yuksek"] = ("Dahiliye",
    "Kas hasarıyla da yükselir; ağır antrenmandan sonra 7 gün kadar yüksek kalabilir. 1 hafta ara verip tekrar ölçtür.")
KAN_REFERANS["ck"]["yuksek"] = ("Dahiliye",
    "Ağır antrenmandan sonra günlerce yüksek kalabilir. 1 hafta ara verip tekrar ölçtür. Koyu renkli idrar veya "
    "şiddetli kas ağrısı varsa acile git.")
KAN_REFERANS["kreatinin"]["yuksek"] = ("Nefroloji / Dahiliye",
    "Kreatin takviyesi ve yüksek kas kütlesi kreatinini yükseltir; böbrek fonksiyonu eGFR ve hekim değerlendirmesiyle yorumlanır.")
KAN_REFERANS["testosteron"]["dusuk"] = ("Endokrinoloji / Üroloji",
    "Bir hafta 5 saat uyumak bile testosteronu düşürebiliyor. Uyku ve kaloriyi düzeltip sabah tekrar ölçtür.")

# Sporcuya rutin önerilen kontrol paneli. D vitamini, Endokrin Derneği 2024 kılavuzu sağlıklı yetişkinde rutin
# ölçüm önermediği için panelde yok; elle girilirse değerlendirilir.
ONERILEN_PANEL = ["hemoglobin", "ferritin", "b12", "tsh", "glukoz", "hba1c",
                  "ldl", "hdl", "trigliserid", "alt", "ast", "kreatinin"]

_SAYI = r"(\d+(?:[.,]\d+)?)"
_KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def katla(metin):
    """Türkçe büyük/küçük harf ve aksanları sadeleştirir: 'KREATİNİN' -> 'kreatinin', 'AÇLIK' -> 'aclik'."""
    return metin.replace("İ", "i").replace("I", "ı").lower().translate(_KATLA).replace("μ", "µ")


def ondalik(x, basamak):
    """Python ve JS'te aynı sonucu veren yarım yukarı yuvarlama."""
    return math.floor(x * 10 ** basamak + 0.5) / 10 ** basamak


def _sayi(s):
    return float(s.replace(",", "."))


def _desen(ifade):
    return r"(?<![a-z0-9])" + re.escape(katla(ifade)) + r"(?![a-z0-9])"


_KANONIK = {k: {r["birim"].lower(), "%"} for k, r in KAN_REFERANS.items()}


def satir_testi(satir):
    """Satırdaki test adını bulur: en uzun eşleşen ad kazanır, 'hariç' ifadesi olan test elenir.
    Dönüş: (anahtar, adın bittiği konum) ya da None."""
    k = katla(satir)
    en_iyi = None
    for anahtar, ref in KAN_REFERANS.items():
        if any(re.search(_desen(h), k) for h in ref["haric"]):
            continue
        for ifade in ref["alias"]:
            for m in re.finditer(_desen(ifade), k):
                aday = (len(ifade), -m.start(), anahtar, m.end())
                if en_iyi is None or aday[:2] > en_iyi[:2]:
                    en_iyi = aday
    return (en_iyi[2], en_iyi[3]) if en_iyi else None


def kan_metninden_oku(metin, cinsiyet=None):
    """Serbest metinden (PDF çıktısı) test değerlerini ve varsa laboratuvar referansını okur.
    Değer, test adından sonraki ilk sayıdır (parantez içleri atlanır); birim farklıysa kanonik birime çevrilir."""
    bulunan = {}
    for satir in metin.splitlines():
        bulgu = satir_testi(satir)
        if not bulgu or bulgu[0] in bulunan:
            continue
        anahtar, son = bulgu
        ref = KAN_REFERANS[anahtar]
        kalan = katla(satir)[son:]
        # sonraki test adlarını ve parantez içlerini at; ':' ve noktalı doldurmaları boşluk yap
        kalan = re.sub(r"\([^)]*\)", " ", kalan)
        d = re.search(_SAYI, kalan)
        if not d:
            continue
        deger = _sayi(d.group(1))
        sonrasi = kalan[d.end():]
        birim = re.match(r"\s*[*hl]?\s*([a-zµ%/0-9^.]+)", sonrasi)
        carpan = ref["birimler"].get(birim.group(1).rstrip(".")) if birim else None
        if carpan is None and ref["birimsiz"] and not (birim and birim.group(1).rstrip(".") in _KANONIK[anahtar]):
            yon, esik, c = ref["birimsiz"]
            if isinstance(esik, dict):
                esik = esik[None if cinsiyet is None else ("erkek" if katla(cinsiyet).startswith(("e", "m")) else "kadin")]
            if (deger < esik) if yon == "<" else (deger > esik):
                carpan = c
        if carpan == "ifcc":
            deger = ondalik(deger / 10.929 + 2.15, 1)
        elif carpan:
            deger = ondalik(deger * carpan, 3)
        kayit = {"deger": deger}
        r = re.search(_SAYI + r"\s*-\s*" + _SAYI, sonrasi)
        if r and not carpan:
            kayit["lab_ref"] = (_sayi(r.group(1)), _sayi(r.group(2)))
        bulunan[anahtar] = kayit
    return bulunan


def kan_degerlendir(degerler, cinsiyet="Erkek"):
    # degerler: {"vitamin_d": 14} veya {"vitamin_d": {"deger": 14, "lab_ref": (30, 100)}}
    cins = "erkek" if cinsiyet.lower().startswith("e") else "kadin"
    satirlar = []
    for anahtar, v in degerler.items():
        if anahtar not in KAN_REFERANS: continue
        ref = KAN_REFERANS[anahtar]
        v = v if isinstance(v, dict) else {"deger": v}
        alt, ust = ref[cins] if ref["kanit_esik"] else v.get("lab_ref", ref[cins])
        deger = v["deger"]
        if alt is not None and deger < alt:   durum, bilgi = "⬇ Düşük", ref["dusuk"]
        elif ust is not None and deger > ust: durum, bilgi = "⬆ Yüksek", ref["yuksek"]
        else:                                 durum, bilgi = "✔ Normal", None
        ref_yazi = f"{'' if alt is None else alt} – {'' if ust is None else ust}".strip()
        satirlar.append({"Test": ref["ad"], "Değer": f"{deger:g} {ref['birim']}", "Referans": ref_yazi,
                         "Durum": durum, "Branş": bilgi[0] if bilgi else "–", "Not": bilgi[1] if bilgi else "",
                         "Kaynak": ref["kaynak"] if bilgi else []})
    tablo = pd.DataFrame(satirlar)
    eksik = [KAN_REFERANS[k]["ad"] for k in ONERILEN_PANEL if k not in degerler]
    return tablo, eksik
