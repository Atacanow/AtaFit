"""Kan değerleri: PDF/metin okuma, referans kontrolü, branş yönlendirmesi.

Teşhis koymaz, takviye veya doz önermez."""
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

# Sporcuya rutin önerilen kontrol paneli
ONERILEN_PANEL = ["hemoglobin", "ferritin", "vitamin_d", "b12", "tsh", "glukoz", "hba1c",
                  "ldl", "hdl", "trigliserid", "alt", "ast", "kreatinin"]

_SAYI = r"(\d+(?:[.,]\d+)?)"

def _sayi(s): return float(s.replace(",", "."))

def kan_metninden_oku(metin):
    # Serbest metinden (PDF çıktısı) test değerlerini ve varsa laboratuvar referansını okur.
    bulunan = {}
    for satir in metin.lower().splitlines():
        temiz = re.sub(r"\(.*?\)", " ", satir)          # parantez içleri: "(25-OH)" gibi
        for anahtar, ref in KAN_REFERANS.items():
            if anahtar in bulunan: continue
            desen = r"(?<![a-zçğıöşü0-9])(" + "|".join(map(re.escape, ref["alias"])) + r")(?![a-zçğıöşü0-9])"
            m = re.search(desen, temiz)
            if not m: continue
            kalan = re.sub(desen, " ", temiz[m.start():])  # test adını ve diğer alias'ları çıkar
            d = re.search(_SAYI, kalan)
            if not d: continue
            kayit = {"deger": _sayi(d.group(1))}
            r = re.search(_SAYI + r"\s*-\s*" + _SAYI, kalan[d.end():])
            if r: kayit["lab_ref"] = (_sayi(r.group(1)), _sayi(r.group(2)))
            bulunan[anahtar] = kayit
            break
    return bulunan

def kan_pdf_oku(pdf_yolu):
    import pdfplumber
    with pdfplumber.open(pdf_yolu) as pdf:
        metin = "\n".join((s.extract_text() or "") for s in pdf.pages)
    return kan_metninden_oku(metin)

def kan_degerlendir(degerler, cinsiyet="Erkek"):
    # degerler: {"vitamin_d": 14} veya {"vitamin_d": {"deger": 14, "lab_ref": (30, 100)}}
    cins = "erkek" if cinsiyet.lower().startswith("e") else "kadin"
    satirlar = []
    for anahtar, v in degerler.items():
        if anahtar not in KAN_REFERANS: continue
        ref = KAN_REFERANS[anahtar]
        v = v if isinstance(v, dict) else {"deger": v}
        alt, ust = v.get("lab_ref", ref[cins])
        deger = v["deger"]
        if alt is not None and deger < alt:   durum, bilgi = "⬇ Düşük", ref["dusuk"]
        elif ust is not None and deger > ust: durum, bilgi = "⬆ Yüksek", ref["yuksek"]
        else:                                 durum, bilgi = "✔ Normal", None
        ref_yazi = f"{'' if alt is None else alt} – {'' if ust is None else ust}".strip()
        satirlar.append({"Test": ref["ad"], "Değer": f"{deger:g} {ref['birim']}", "Referans": ref_yazi,
                         "Durum": durum, "Branş": bilgi[0] if bilgi else "–", "Not": bilgi[1] if bilgi else ""})
    tablo = pd.DataFrame(satirlar)
    eksik = [KAN_REFERANS[k]["ad"] for k in ONERILEN_PANEL if k not in degerler]
    return tablo, eksik
