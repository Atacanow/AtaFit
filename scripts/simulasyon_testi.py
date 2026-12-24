"""SİMÜLASYON TESTİ: AtaFit'i 900 sahte kullanıcı ve 900 sahte tahlil raporuyla sınar.

Beş bölüm:
  program  900 profil (Tur 16'dan beri dört hedef ve seans süresiyle) -> asistan programı üretir ->
           atafit.denetim ölçütleriyle sınanır
  kan      900 sahte laboratuvar raporu (farklı yazımlar, birimler, gürültü satırları) -> PDF okuyucu
  seviye   900 sahte sporcu (kaldırışlardan nesnel seviye) -> lojistik regresyon tahmini
  takip    900 simüle sporcu 10 hafta set kaydeder -> ilerleme kuralı (atafit/takip.py) iki basit stratejiyle kıyaslanır
  soru     soru-cevap motorunun deneme setlerindeki isabeti (atafit/sss.py)

Bu veriler GERÇEK DEĞİLDİR. Sonuçlar docs/veri/dogrulama.json'a "tur" olarak eklenir; her düzeltmeden
sonra yeni bir tur kaydedilir, grafikler reports/simulasyon/ altına çizilir.

Kullanım:
  python scripts/simulasyon_testi.py --tur "Tur 1" --aciklama "..." [--bolum program kan seviye takip soru]
  python scripts/simulasyon_testi.py --sadece-grafik
"""
import argparse
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "scripts"))

from atafit import denetim  # noqa: E402
from atafit.kan import KAN_REFERANS, kan_metninden_oku  # noqa: E402

N = 900
TOHUM = 2026
SONUC = KOK / "docs" / "veri" / "dogrulama.json"
GRAFIK = KOK / "reports" / "simulasyon"

UI_DINLENME = [30, 45, 60, 90, 120, 180, 240]
BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"]
UI_SURE = [None, 30, 45, 60, 75]        # None: sihirbazdaki "80 dk ve üstü" (seçim yapılmamış hali)
HEDEFLER = ["kas_kazanimi", "yag_yakma", "kuvvet", "genel_saglik"]


# ---------------------------------------------------------------- program
def profil_uret(rng, kisisel_rng=None, cesit_rng=None):
    erkek = rng.random() < 0.6
    yil = float(np.clip(rng.exponential(2.5), 0, 20).round(1))
    boy = float(np.clip(rng.normal(177 if erkek else 164, 7), 150, 205))
    yag = float(np.clip(rng.normal((22 if erkek else 29) - 2.5 * np.log1p(yil), 5), 6, 45))
    kilo = float(np.clip(rng.normal(23.5 + np.log1p(yil), 3) * (boy / 100) ** 2, 45, 140))
    gun = int(rng.choice([1, 2, 3, 4, 5, 6, 7], p=[.03, .12, .25, .25, .18, .13, .04]))
    zayif_adet = int(rng.choice([0, 1, 2, 3], p=[.35, .35, .2, .1]))
    p = {
        "yas": int(np.clip(rng.normal(28, 8), 16, 60)), "cinsiyet": "Erkek" if erkek else "Kadın",
        "kilo": round(kilo, 1), "boy_cm": round(boy), "yag_orani": round(yag, 1),
        "dinlenik_nabiz": int(np.clip(rng.normal(68, 8), 45, 100)), "haftalik_gun": gun,
        "dinlenme_sn": int(rng.choice(UI_DINLENME)), "su": round(float(np.clip(rng.normal(2.3, .6), .5, 5)), 1),
        "spor_yili": yil, "hedef": "kas_kazanimi",
        "zayif_bolgeler": [str(b) for b in rng.choice(BOLGELER, zayif_adet, replace=False)],
    }
    if kisisel_rng is not None:  # kişisel seans set tavanı ayrı üreteçten gelir: temel profiller değişmez
        v = [None, 12, 14, 16, 18, 20][int(kisisel_rng.integers(6))]
        if v is not None:
            p["kisisel"] = {"seans_set": v}
    if cesit_rng is not None:    # seans süresi ve hedef de ayrı üreteçten: profil ve set tavanı önceki turlarla aynı
        dk, p["hedef"] = UI_SURE[int(cesit_rng.integers(len(UI_SURE)))], HEDEFLER[int(cesit_rng.integers(len(HEDEFLER)))]
        if dk is not None:
            p["kisisel"] = dict(p.get("kisisel") or {}, seans_dk=dk)
    return p


def ayar_cikar(p, sure=True, hedef=True):
    """Profilin, seçilen süre ve/ya da hedef olmadan (kas kazanımı) hali: Tur 16'dan önceki profil."""
    p = dict(p)
    if hedef:
        p["hedef"] = "kas_kazanimi"
    if sure and "kisisel" in p:
        p["kisisel"] = {k: v for k, v in p["kisisel"].items() if k != "seans_dk"}
        if not p["kisisel"]:
            del p["kisisel"]
    return p


_asistan = None


def programi_dene(p, a=None):
    """Tek profil: programı kurar ve denetler. Paralel işçiler modeli bir kez yükler."""
    global _asistan
    if a is None:
        if _asistan is None:
            from atafit.asistan import Asistan
            _asistan = Asistan()
        a = _asistan
    r = a.yardim_et(p)
    seviye, program, k = r["seviye"]["seviye"], r["program"], p.get("kisisel") or {}
    dk = k.get("seans_dk")
    # Program, sığmayan süreyi kendisi uzatabilir (yeni başlayanda 30 -> 45 dk, notta yazar); "sure" ölçütü
    # uzatılmış süreye bakar, bu yüzden uzatılanlar ayrıca sayılır
    return {"seviye": seviye, "gun": p["haftalik_gun"], "d": denetim.denetle(program, seviye, program["zayif_bolgeler"]),
            "ss": k.get("seans_set"), "oncelik": bool(p["zayif_bolgeler"]), "dk": dk, "hedef": p["hedef"],
            "uzatildi": dk is not None and program["kisisel"]["seans_dk"] != dk}


def program_testi():
    rng, kisisel_rng, cesit_rng = (np.random.default_rng(TOHUM + i) for i in range(3))
    profiller = [profil_uret(rng, kisisel_rng, cesit_rng) for _ in range(N)]
    # Aynı kişiler yeni ayarlar olmadan ve tek tek: oran değişince üretici mi değişti, profiller mi zorlaştı görünsün
    kumeler = {"tam": profiller, "onceki_ayarlar": [ayar_cikar(p) for p in profiller],
               "yalniz_sure": [ayar_cikar(p, sure=False) for p in profiller],
               "yalniz_hedef": [ayar_cikar(p, hedef=False) for p in profiller]}
    with ProcessPoolExecutor(max(1, min(6, (os.cpu_count() or 2) // 2))) as havuz:
        sonuclar = list(havuz.map(programi_dene, [p for k in kumeler.values() for p in k], chunksize=50))
    parcalar = {ad: sonuclar[i * N:(i + 1) * N] for i, ad in enumerate(kumeler)}
    kayitlar = parcalar.pop("tam")
    oran = lambda liste: round(float(np.mean(liste)), 4) if liste else None
    olcut = {o["id"]: oran([k["d"]["olcutler"][i]["gecti"] for k in kayitlar])
             for i, o in enumerate(kayitlar[0]["d"]["olcutler"])}
    seviye = {str(s): {"n": sum(k["seviye"] == s for k in kayitlar),
                       "tamam": oran([k["d"]["tamam"] for k in kayitlar if k["seviye"] == s])} for s in (1, 2, 3)}
    gun = {str(g): {"n": sum(k["gun"] == g for k in kayitlar),
                    "tamam": oran([k["d"]["tamam"] for k in kayitlar if k["gun"] == g])} for g in range(1, 8)}
    ss_kirilim = {}
    for ad, v in (("yok", None), ("12", 12), ("14", 14), ("16", 16), ("18", 18), ("20", 20)):
        ss_kirilim[ad] = {"n": sum(k["ss"] == v for k in kayitlar),
                          "tamam": oran([k["d"]["tamam"] for k in kayitlar if k["ss"] == v])}
    dk_kirilim = {}
    for v in UI_SURE:
        grup = [k for k in kayitlar if k["dk"] == v]
        dk_kirilim["yok" if v is None else str(v)] = {"n": len(grup), "tamam": oran([k["d"]["tamam"] for k in grup]),
                                                      "uzatilan": sum(k["uzatildi"] for k in grup),
                                                      "uzatilmayan_tamam": oran([k["d"]["tamam"] for k in grup
                                                                                 if not k["uzatildi"]])}
    hedef_kirilim = {h: {"n": sum(k["hedef"] == h for k in kayitlar),
                         "tamam": oran([k["d"]["tamam"] for k in kayitlar if k["hedef"] == h])} for h in HEDEFLER}
    hacim = {}
    for kas in denetim.KASLAR:
        v = np.array([k["d"]["hacim"][kas] for k in kayitlar if k["seviye"] >= 2])
        if len(v):
            hacim[kas] = [float(np.percentile(v, q)) for q in (10, 50, 90)]
    # en sık başarısızlık nedenleri
    nedenler = {}
    for k in kayitlar:
        for o in k["d"]["olcutler"]:
            if not o["gecti"]:
                for parca in o["detay"].split(", ") if o["detay"] else [""]:
                    anahtar = f"{o['id']}: {re.sub(r' [0-9].*$', '', parca)}"
                    nedenler[anahtar] = nedenler.get(anahtar, 0) + 1
    bilinmeyen = sorted({b for k in kayitlar for b in k["d"]["bilinmeyen"]})
    sure = [dk for k in kayitlar for dk in k["d"]["sure_dk"]]
    return {
        "genel": oran([k["d"]["tamam"] for k in kayitlar]),
        "ortalama_olcut": round(float(np.mean([k["d"]["gecen"] / k["d"]["toplam"] for k in kayitlar])), 4),
        "olcutler": olcut, "seviye": seviye, "gun": gun, "seans_set": ss_kirilim, "seans_dk": dk_kirilim,
        "hedef": hedef_kirilim, "etki": {ad: oran([k["d"]["tamam"] for k in v]) for ad, v in parcalar.items()},
        "hacim_p10_p50_p90": hacim,
        "sure_dk_p50_p90": [float(np.percentile(sure, 50)), float(np.percentile(sure, 90))],
        "nedenler": dict(sorted(nedenler.items(), key=lambda x: -x[1])[:12]),
        "bilinmeyen_hareket": bilinmeyen,
    }


# ---------------------------------------------------------------- kan
ADLAR = {
    "hemoglobin": ["Hemoglobin", "Hemoglobin (HGB)", "HGB", "HEMOGLOBİN"],
    "ferritin": ["Ferritin", "Ferritin (Serum)", "FERRİTİN"],
    "vitamin_d": ["Vitamin D (25-OH)", "25-OH Vitamin D", "D Vitamini", "25-Hidroksi Vitamin D",
                  "Vitamin D3 (25-OH)", "Total 25(OH) Vitamin D", "VİTAMİN D (25 OH)"],
    "b12": ["Vitamin B12", "B12 Vitamini", "Vit. B12", "Kobalamin (B12)", "VİTAMİN B12"],
    "folat": ["Folat", "Folik Asit", "Folat (Serum)"],
    "tsh": ["TSH", "Tiroid Stimülan Hormon (TSH)", "TSH (Tirotropin)"],
    "glukoz": ["Açlık Glukozu", "Glukoz (Açlık)", "Glukoz", "Açlık Kan Şekeri", "AÇLIK GLUKOZ"],
    "hba1c": ["HbA1c", "Hemoglobin A1c", "HbA1c (NGSP)", "Glikolize Hemoglobin (HbA1c)"],
    "ldl": ["LDL Kolesterol", "LDL-Kolesterol", "Kolesterol LDL", "LDL-C", "LDL Kolesterol (Hesaplanan)"],
    "hdl": ["HDL Kolesterol", "HDL-Kolesterol", "HDL-C", "Kolesterol HDL"],
    "trigliserid": ["Trigliserid", "Trigliserit", "Trigliseridler"],
    "total_kol": ["Total Kolesterol", "Kolesterol (Total)", "Kolesterol, Total", "Kolesterol"],
    "alt": ["ALT", "ALT (SGPT)", "Alanin Aminotransferaz (ALT)", "SGPT"],
    "ast": ["AST", "AST (SGOT)", "Aspartat Aminotransferaz (AST)", "SGOT"],
    "kreatinin": ["Kreatinin", "Kreatinin (Serum)", "KREATİNİN"],
    "ck": ["CK", "CK (Kreatin Kinaz)", "Kreatin Kinaz", "CPK", "Kreatin Fosfokinaz (CPK)"],
    "testosteron": ["Total Testosteron", "Testosteron", "Testosteron, Total"],
    "magnezyum": ["Magnezyum", "Magnezyum (Mg)", "MAGNEZYUM"],
}
# test: [(birim, kanonik birime çarpan, olasılık)] ilk satır kanonik birim
BIRIMLER = {
    "vitamin_d": [("ng/mL", 1, .8), ("nmol/L", .4, .2)],
    "hba1c": [("%", 1, .85), ("mmol/mol", None, .15)],
    "kreatinin": [("mg/dL", 1, .85), ("µmol/L", 1 / 88.4, .15)],
    "testosteron": [("ng/dL", 1, .75), ("ng/mL", 100, .25)],
    "ferritin": [("ng/mL", 1, .7), ("µg/L", 1, .3)],
    "tsh": [("mIU/L", 1, .5), ("µIU/mL", 1, .5)],
}
ONDALIK = {"hemoglobin": 1, "ferritin": 1, "vitamin_d": 1, "b12": 0, "folat": 1, "tsh": 2, "glukoz": 0,
           "hba1c": 1, "ldl": 0, "hdl": 0, "trigliserid": 0, "total_kol": 0, "alt": 0, "ast": 0,
           "kreatinin": 2, "ck": 0, "testosteron": 0, "magnezyum": 1}
# gerçekçi değer aralıkları (kanonik birim)
ARALIK = {"hemoglobin": (9, 19), "ferritin": (6, 450), "vitamin_d": (6, 90), "b12": (120, 1100), "folat": (1.5, 22),
          "tsh": (0.1, 7), "glukoz": (60, 160), "hba1c": (4.2, 9.5), "ldl": (50, 220), "hdl": (25, 90),
          "trigliserid": (40, 400), "total_kol": (120, 300), "alt": (8, 120), "ast": (10, 120),
          "kreatinin": (0.4, 1.8), "ck": (40, 1500), "testosteron": (150, 1100), "magnezyum": (1.4, 2.6)}
GURULTU = [
    "Lökosit (WBC) {a} 10^3/uL 4,0 - 10,0", "Trombosit (PLT) {b} 10^3/uL 150 - 400", "Hematokrit (HCT) {c} % 40 - 52",
    "MCH (Ortalama Eritrosit Hemoglobini) {d} pg 27 - 33", "MCHC {e} g/dL 32 - 36", "Sodyum {f} mmol/L 136 - 145",
    "CK-MB {g} U/L 0 - 25", "Serbest T4 {h} ng/dL 0,9 - 1,7", "Serbest Testosteron {i} pg/mL 9 - 30",
    "VLDL Kolesterol {j} mg/dL 5 - 40", "Non-HDL Kolesterol {k} mg/dL < 160", "Ortalama Glukoz (eAG) {l} mg/dL",
    "GGT {m} U/L 0 - 55", "Demir (Serum) {n} µg/dL 60 - 170", "Ürik Asit {o} mg/dL 3,5 - 7,2",
]
BASLIK = ["AtaLab Tıbbi Laboratuvarı", "Hasta: ***** *****   Protokol No: {p}", "Numune Tarihi: 0{q}.11.2026 08:{r}",
          "Test Adı            Sonuç     Birim      Referans Aralığı", "BİYOKİMYA", "HEMOGRAM"]


def _yaz(x, ondalik, virgul):
    s = f"{x:.{ondalik}f}"
    return s.replace(".", ",") if virgul else s


def rapor_uret(rng):
    secilen = [str(k) for k in rng.choice(list(ADLAR), int(rng.integers(4, 15)), replace=False)]
    erkek = rng.random() < .6
    virgul = rng.random() < .6
    bicim = int(rng.integers(0, 5))
    satirlar, dogru = [], {}
    for b in BASLIK:
        if rng.random() < .7:
            satirlar.append(b.format(p=rng.integers(10**5, 10**6), q=rng.integers(1, 9), r=rng.integers(10, 59)))
    for k in secilen:
        ref = KAN_REFERANS[k]
        alt, ust = ref["erkek" if erkek else "kadin"]
        lo, hi = ARALIK[k]
        if k == "testosteron" and not erkek:
            lo, hi = 8, 90
        kanonik = round(float(rng.uniform(lo, hi)), ONDALIK[k])
        birim, carpan = ref["birim"], 1
        if k in BIRIMLER:
            secenek = BIRIMLER[k]
            i = int(rng.choice(len(secenek), p=[s[2] for s in secenek]))
            birim, carpan = secenek[i][0], secenek[i][1]
        if k == "hba1c" and birim == "mmol/mol":
            yazilan = round((kanonik - 2.15) * 10.929)
            kanonik = round(yazilan / 10.929 + 2.15, 1)
            deger_s = str(yazilan)
        elif carpan != 1:
            od = 0 if birim in ("nmol/L", "µmol/L") else 2
            yazilan = round(kanonik / carpan, od)
            kanonik = round(yazilan * carpan, 3)
            deger_s = _yaz(yazilan, od, virgul)
        else:
            deger_s = _yaz(kanonik, ONDALIK[k], virgul)
        dogru[k] = kanonik
        ad = str(rng.choice(ADLAR[k]))
        if alt is not None and ust is not None:
            ref_s = f"{_yaz(alt, 1 if alt % 1 else 0, virgul)} - {_yaz(ust, 1 if ust % 1 else 0, virgul)}"
        elif ust is not None:
            ref_s = f"< {_yaz(ust, 1 if ust % 1 else 0, virgul)}"
        else:
            ref_s = f"> {_yaz(alt, 1 if alt % 1 else 0, virgul)}"
        if carpan != 1 or birim == "mmol/mol":
            ref_s = ""                                   # birim farklıysa referansı yazma
        birimli = rng.random() < .5
        bayrak = ""
        if (alt is not None and kanonik < alt) or (ust is not None and kanonik > ust):
            bayrak = str(rng.choice(["", " *", " H" if (ust is not None and kanonik > ust) else " L"]))
        satir = [f"{ad} {deger_s}{bayrak} {birim} {ref_s}",
                 f"{ad}\t{deger_s}\t{birim}\t{ref_s}",
                 f"{ad} ....... : {deger_s} {birim} ({ref_s})",
                 # PDF'ten metin çıkarırken birim sütunu bazen kaybolur: farklı birimli değerlerin yarısında birim yok
                 f"{ad}: {deger_s}" + (f" {birim}" if (carpan != 1 or birim == "mmol/mol") and birimli else ""),
                 f"{ad.upper()}  {deger_s} {birim}  {ref_s}"][bicim]
        satirlar.append(satir)
    for g in rng.choice(GURULTU, int(rng.integers(2, 7)), replace=False):
        satirlar.insert(int(rng.integers(0, len(satirlar) + 1)),
                        g.format(**{c: _yaz(float(rng.uniform(1, 300)), 1, virgul) for c in "abcdefghijklmno"}))
    return "\n".join(satirlar), dogru, ("Erkek" if erkek else "Kadın")


def kan_testi(oku=kan_metninden_oku):
    rng = np.random.default_rng(TOHUM + 1)
    tam = 0
    test_dogru = {k: [0, 0] for k in ADLAR}       # [doğru, toplam]
    yanlis_pozitif = 0
    hatalar = {}
    for _ in range(N):
        metin, dogru, cinsiyet = rapor_uret(rng)
        okunan = {k: v["deger"] for k, v in oku(metin, cinsiyet).items()}
        rapor_ok = True
        for k, v in dogru.items():
            test_dogru[k][1] += 1
            if k in okunan and abs(okunan[k] - v) <= max(.011, abs(v) * .01):
                test_dogru[k][0] += 1
            else:
                rapor_ok = False
                neden = "okunamadı" if k not in okunan else "yanlış değer"
                hatalar[f"{k}: {neden}"] = hatalar.get(f"{k}: {neden}", 0) + 1
        for k in okunan:
            if k not in dogru:
                yanlis_pozitif += 1
                rapor_ok = False
                hatalar[f"{k}: olmayan test okundu"] = hatalar.get(f"{k}: olmayan test okundu", 0) + 1
        tam += rapor_ok
    toplam = sum(t for _, t in test_dogru.values())
    return {
        "rapor_tam": round(tam / N, 4),
        "test_dogruluk": round(sum(d for d, _ in test_dogru.values()) / toplam, 4),
        "yanlis_pozitif_rapor_basi": round(yanlis_pozitif / N, 3),
        "test_kirilim": {k: round(d / t, 4) for k, (d, t) in test_dogru.items() if t},
        "hatalar": dict(sorted(hatalar.items(), key=lambda x: -x[1])[:12]),
    }


# ---------------------------------------------------------------- seviye
def seviye_testi():
    import pandas as pd
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
    from atafit import model as M
    from atafit.asistan import Asistan
    from atafit.etiket import seviye_etiketi
    from atafit.veri import OZ_CANLI
    from demo_veri_uret import sahte_kullanici

    def veri(tohum, adet):
        rng = np.random.default_rng(tohum)
        satir = []
        while len(satir) < adet:
            o = sahte_kullanici(rng)
            kald = {h: (o[f"{h}_kg"], o[f"{h}_tekrar"]) for h in ("bench", "squat", "deadlift") if f"{h}_kg" in o}
            etiket = seviye_etiketi(o["cinsiyet"], o["kilo"], kald)
            if etiket is None:
                continue
            satir.append({**o, "seviye": etiket, "boy_cm": o["boy"] * 100,
                          "bmi": o["kilo"] / o["boy"] ** 2})
        return pd.DataFrame(satir)

    test = veri(TOHUM + 2, N)
    a = Asistan()
    tahmin_ham, tahmin_tavan = [], []
    for _, r in test.iterrows():
        s = a.seviye_tahmin(r.to_dict())
        tahmin_ham.append(s["model_seviye"])
        tahmin_tavan.append(s["seviye"])
    y = test["seviye"].to_numpy()

    # Deney: aynı türden ayrı 900 simüle kullanıcıyla eğitilen "canlı" model (yayına alınmaz)
    egitim = veri(TOHUM + 3, N)
    X = lambda df: df.assign(cinsiyet=df["cinsiyet"].map({"Erkek": "Male", "Kadın": "Female"}))[OZ_CANLI]
    canli, _ = M.egit(X(egitim), egitim["seviye"], OZ_CANLI)
    tahmin_canli = canli.predict(X(test))

    def ozet(t):
        return {"dogruluk": round(float(accuracy_score(y, t)), 4),
                "macro_f1": round(float(f1_score(y, t, average="macro")), 4),
                "karisiklik": confusion_matrix(y, t, labels=[1, 2, 3]).tolist()}
    return {"n": int(len(y)), "sinif": {str(s): int((y == s).sum()) for s in (1, 2, 3)},
            "kaggle_model": ozet(tahmin_ham), "kaggle_model_deneyim_tavani": ozet(tahmin_tavan),
            "simule_canli_model": ozet(tahmin_canli)}


# ---------------------------------------------------------------- idman takibi (ilerleme kuralı)
TAKIP_HAFTA = 10          # iki 5 haftalık döngü, 5. ve 10. hafta deload
BUYUME = {1: .015, 2: .006, 3: .0025}   # haftalık gerçek kuvvet artışı (varsayım, simülasyon)


def takip_testi(oner=None):
    """900 simüle sporcu, her biri programdan bir hareketi 10 hafta, haftada 2 kez kaydeder.

    Sporcunun gerçek 1RM'si her hafta seviyesine göre artar, günlük form %3 oynar. Yapabildiği tekrar Epley
    denkleminin tersiyle, kişiye göre ±%20 sapmayla bulunur (kural Epley'i kullandığı için bu sapma testin
    kendini doğrulamasını önler); sporcu haftanın RIR hedefinde durur, her sonraki sette 1 tekrar düşer.
    Üç strateji karşılaştırılır: AtaFit çift ilerleme kuralı, ağırlığı hiç değiştirmemek, her seans ağırlık eklemek.
    """
    from atafit import program as P, takip
    oner = oner or takip.ilerleme_oner
    rng = np.random.default_rng(TOHUM + 7)
    adaylar = [k for k, v in P.HAREKETLER.items() if v[2] != "kardiyo" and k != "boyun"]
    sonuc = {s: {"aralik": [], "alt_alti": [], "takip": [], "artis": []} for s in ("atafit", "sabit", "dogrusal")}
    durumlar = {}
    for _ in range(N):
        seviye = int(rng.choice([1, 2, 3], p=[.35, .4, .25]))
        anahtar = str(rng.choice(adaylar))
        ad, bolge, rol, kolay = P.HAREKETLER[anahtar]
        ad = kolay if seviye == 1 and kolay else ad
        tekrar = (P.TEKRAR_BASLANGIC if seviye == 1 else P.TEKRAR["kas_kazanimi"])[rol]
        if anahtar in P.TUKENISE_KADAR and seviye >= 2:
            tekrar = "tükenişe kadar"
        aralik = takip.aralik_coz(tekrar) or (12, 20)
        set_sayisi = 3 if anahtar in P.UC_SETLIK else 2
        kayit = denetim.KAS_KATKI.get(ad, ("tek", {}, None))
        alt_vucut = kayit[0] == "cok" and any(kayit[1].get(k, 0) >= 1 for k in takip.ALT_VUCUT)
        bir_rm = float(rng.uniform(70, 180) if alt_vucut else rng.uniform(40, 120) if kayit[0] == "cok"
                       else rng.uniform(12, 60))
        rirler = {h["hafta"]: h["rir"] for h in P.mezosiklus(seviye)}
        gunluk = rng.normal(1, .03, TAKIP_HAFTA * 2)
        dayaniklilik = rng.uniform(.8, 1.2)      # kişiden kişiye tekrar-yük ilişkisi farkı (Epley tam uymaz)
        adim = 1.0 if bir_rm / 2 < 10 else 2.5
        w0 = max(adim, round(bir_rm / (1 + (aralik[1] + rirler[1]) / 30) * rng.uniform(.85, 1.1) / adim) * adim)
        for strateji in sonuc:
            gecmis, rm, kg_dogrusal, sayac = [], bir_rm, w0, 0
            aralikta, alti = [], []
            for seans in range(TAKIP_HAFTA * 2):
                hafta = seans // 2 + 1
                if seans % 2 == 0 and seans:
                    rm *= 1 + BUYUME[seviye]
                deload = hafta % 5 == 0
                rir = 4 if deload else rirler[(hafta - 1) % 5 + 1]
                if strateji == "atafit":
                    o = oner(ad, tekrar, gecmis, deload, rir)
                    durumlar[o["durum"]] = durumlar.get(o["durum"], 0) + 1
                    kg = o["kg"] if o["kg"] is not None else w0
                elif strateji == "sabit":
                    kg = w0
                else:
                    kg = round(kg_dogrusal * .9 / .5) * .5 if deload else kg_dogrusal
                gun_rm = rm * gunluk[seans]
                en_cok = max(0, int(30 * (gun_rm / kg - 1) * dayaniklilik))
                setler = [{"kg": kg, "tekrar": max(0, min(en_cok - k - rir, aralik[1] + 3))}
                          for k in range(1 if deload else set_sayisi)]
                if not deload:
                    if strateji == "dogrusal":
                        sayac += 1
                        kg_dogrusal = w0 + sayac * takip.artis(ad, w0)
                    if seans >= 2:
                        aralikta.append(all(aralik[0] <= s["tekrar"] <= aralik[1] for s in setler))
                        alti.append(any(s["tekrar"] < aralik[0] for s in setler))
                if not deload:                     # deload seansı ilerleme kararına girmez
                    gecmis.insert(0, {"rir": rir, "setler": setler})
            son_kg = gecmis[0]["setler"][0]["kg"]
            sonuc[strateji]["aralik"].append(np.mean(aralikta))
            sonuc[strateji]["alt_alti"].append(np.mean(alti))
            sonuc[strateji]["takip"].append((son_kg / w0) / (rm / bir_rm))
            sonuc[strateji]["artis"].append(son_kg / w0 - 1)
    oz = lambda v: round(float(np.mean(v)), 4)
    return {
        "stratejiler": {s: {"aralik": oz(v["aralik"]), "alt_alti": oz(v["alt_alti"]),
                            "takip_medyan": round(float(np.median(v["takip"])), 4),
                            "artis_medyan": round(float(np.median(v["artis"])), 4)} for s, v in sonuc.items()},
        "durumlar": durumlar, "genel": oz(sonuc["atafit"]["aralik"]),
    }


def soru_testi():
    """Soru motoru: geliştirme turları (SORU_TURLARI) ve şimdiki isabet."""
    from atafit import sss
    r = sss.isabet()
    return {"turlar": sss.SORU_TURLARI, "simdi": round(r["oran"], 4), "n": r["n"], "cevap_sayisi": len(sss.SSS)}


# ---------------------------------------------------------------- kayıt ve grafik
def kaydet(tur, aciklama, bolumler):
    veri = json.loads(SONUC.read_text()) if SONUC.exists() else {"n": N, "tohum": TOHUM, "bolumler": {}}
    veri["guncelleme"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for bolum in bolumler:
        sonuc = {"program": program_testi, "kan": kan_testi, "seviye": seviye_testi, "takip": takip_testi,
                 "soru": soru_testi}[bolum]()
        if bolum in ("seviye", "soru"):
            veri["bolumler"][bolum] = sonuc
            print(f"[{bolum}]", {k: v for k, v in sonuc.items() if k not in ("sinif", "turlar")})
            continue
        turlar = veri["bolumler"].setdefault(bolum, [])
        turlar[:] = [t for t in turlar if t["tur"] != tur]
        turlar.append({"tur": tur, "aciklama": aciklama, **sonuc})
        ozet = sonuc.get("genel", sonuc.get("rapor_tam"))
        if bolum == "takip":
            ozet = sonuc["stratejiler"]
        print(f"[{bolum}] {tur}: {ozet}")
        print(json.dumps({k: v for k, v in sonuc.items() if k in ("olcutler", "nedenler", "hatalar", "seviye",
                                                                  "gun", "seans_set", "seans_dk", "hedef", "etki",
                                                                  "test_kirilim", "bilinmeyen_hareket")},
                         ensure_ascii=False, indent=1))
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    SONUC.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")))


def grafik_ciz():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    veri = json.loads(SONUC.read_text())
    GRAFIK.mkdir(parents=True, exist_ok=True)
    MAVI, KIRMIZI, MUREKKEP, IKINCIL, CIZGI = "#1F5FBF", "#D7263D", "#1E2227", "#687079", "#DADDD7"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": CIZGI, "axes.labelcolor": IKINCIL, "xtick.color": IKINCIL,
                         "ytick.color": IKINCIL, "axes.spines.top": False, "axes.spines.right": False})
    adlar = {i: ad for i, ad, _ in denetim.OLCUTLER}

    fig, ax = plt.subplots(2, 2, figsize=(16, 10.5), gridspec_kw={"width_ratios": [1, 1.25]})
    fig.suptitle(f"AtaFit simülasyon testi: {veri['n']} simüle kullanıcı (gerçek veri değildir)",
                 fontsize=14, color=MUREKKEP, x=.01, ha="left")

    p = veri["bolumler"].get("program", [])
    if p:
        x = range(len(p))
        y = [t["genel"] * 100 for t in p]
        ax[0, 0].plot(x, y, color=MAVI, lw=2, marker="o", ms=8)
        for i, v in zip(x, y):
            ax[0, 0].annotate(f"%{v:.0f}", (i, v), textcoords="offset points", xytext=(0, 9), ha="center", color=MUREKKEP)
        ax[0, 0].set_xticks(list(x), [t["tur"] for t in p], rotation=20, ha="right")
        ax[0, 0].set_ylim(0, 108)
        ax[0, 0].set_ylabel("Tüm ölçütleri geçen program (%)")
        ax[0, 0].set_title("Program kalitesi: düzeltme turlarına göre", loc="left", color=MUREKKEP)
        ax[0, 0].grid(axis="y", color=CIZGI, lw=.6)

        ids = list(p[0]["olcutler"])
        m = np.array([[t["olcutler"][i] * 100 for t in p] for i in ids])
        im = ax[0, 1].imshow(m, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        for r in range(m.shape[0]):
            for c in range(m.shape[1]):
                ax[0, 1].text(c, r, f"{m[r, c]:.0f}", ha="center", va="center", fontsize=8,
                              color="white" if m[r, c] > 60 else MUREKKEP)
        ax[0, 1].set_yticks(range(len(ids)), [adlar[i] for i in ids], fontsize=8)
        ax[0, 1].set_xticks(range(len(p)), [t["tur"] for t in p], rotation=20, ha="right")
        ax[0, 1].set_title("Ölçüt başına geçme oranı (%)", loc="left", color=MUREKKEP)
        for s in ax[0, 1].spines.values():
            s.set_visible(False)

        son = p[-1]["hacim_p10_p50_p90"]
        kaslar = list(son)
        alt, ust = denetim.HEDEF_HACIM[2]
        ax[1, 0].axhspan(alt, ust, color="#E8EFFA", zorder=0)
        for i, k in enumerate(kaslar):
            p10, p50, p90 = son[k]
            ax[1, 0].plot([i, i], [p10, p90], color=MAVI, lw=2, solid_capstyle="round")
            ax[1, 0].plot(i, p50, "o", color=MAVI, ms=8, mec="white", mew=2)
        ax[1, 0].set_xticks(range(len(kaslar)), kaslar, rotation=20, ha="right")
        ax[1, 0].set_ylabel("Haftalık fraksiyonel set")
        ax[1, 0].set_title(f"{p[-1]['tur']}: kas başına haftalık set (orta/ileri seviye, %10-%50-%90)",
                           loc="left", color=MUREKKEP)
        ax[1, 0].text(len(kaslar) - .5, ust + .3, "araştırma aralığı 10-20 set (karında hedef 6)", ha="right",
                      va="bottom", color=IKINCIL, fontsize=9)
        ax[1, 0].grid(axis="y", color=CIZGI, lw=.6)

    k = veri["bolumler"].get("kan", [])
    if k:
        x = range(len(k))
        y = [t["rapor_tam"] * 100 for t in k]
        ax[1, 1].plot(x, y, color=MAVI, lw=2, marker="o", ms=8)
        for i, v in zip(x, y):
            ax[1, 1].annotate(f"%{v:.0f}", (i, v), textcoords="offset points", xytext=(0, 9), ha="center", color=MUREKKEP)
        ax[1, 1].set_xticks(list(x), [t["tur"] for t in k], rotation=20, ha="right")
        ax[1, 1].set_ylim(0, 108)
        ax[1, 1].set_ylabel("Hatasız okunan rapor (%)")
        ax[1, 1].set_title("Tahlil okuyucu: 900 farklı biçimli rapor", loc="left", color=MUREKKEP)
        ax[1, 1].grid(axis="y", color=CIZGI, lw=.6)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(GRAFIK / "basari_ozeti.png", dpi=130)
    plt.close(fig)

    t = veri["bolumler"].get("takip", [])
    q = veri["bolumler"].get("soru")
    if t or q:
        fig, ax = plt.subplots(1, 3, figsize=(17, 5), gridspec_kw={"width_ratios": [1.1, 1, 1]})
        if t:
            son = t[-1]["stratejiler"]
            adlar_s = {"atafit": "AtaFit kuralı", "sabit": "Ağırlığı hiç\ndeğiştirmemek", "dogrusal": "Her seans\nağırlık eklemek"}
            x = np.arange(3)
            for k, (anahtar, ad, renk) in enumerate([("aralik", "Bütün setler tekrar aralığında", MAVI),
                                                      ("alt_alti", "Bir set aralığın altında", KIRMIZI)]):
                v = [son[s_][anahtar] * 100 for s_ in adlar_s]
                cub = ax[0].bar(x + (k - .5) * .38, v, .36, color=renk, label=ad)
                ax[0].bar_label(cub, fmt="%%%.0f", padding=3, color=MUREKKEP, fontsize=9)
            ax[0].set_xticks(x, list(adlar_s.values()))
            ax[0].set_ylabel("Seansların yüzdesi")
            ax[0].set_ylim(0, 105)
            ax[0].legend(frameon=False, loc="upper center")
            ax[0].set_title(f"İlerleme kuralı ({t[-1]['tur']}): 900 simüle sporcu, 10 hafta", loc="left", color=MUREKKEP)
            ax[0].grid(axis="y", color=CIZGI, lw=.6)
            xs = range(len(t))
            for anahtar, ad, renk in [("aralik", "Bütün setler aralıkta", MAVI), ("alt_alti", "Bir set aralığın altında", KIRMIZI)]:
                y = [tt["stratejiler"]["atafit"][anahtar] * 100 for tt in t]
                ax[1].plot(xs, y, color=renk, lw=2, marker="o", ms=7, label=ad)
                for i, v in zip(xs, y):
                    ax[1].annotate(f"%{v:.0f}", (i, v), textcoords="offset points", xytext=(0, 8), ha="center",
                                   color=MUREKKEP, fontsize=9)
            ax[1].set_xticks(list(xs), [tt["tur"] for tt in t])
            ax[1].set_ylim(0, 70)
            ax[1].legend(frameon=False)
            ax[1].set_title("AtaFit kuralı: düzeltme turları", loc="left", color=MUREKKEP)
            ax[1].grid(axis="y", color=CIZGI, lw=.6)
        if q:
            tur = q["turlar"]
            xs = range(len(tur))
            ax[2].plot(xs, [tt["bilinen"] * 100 for tt in tur], color=IKINCIL, lw=2, marker="o", ms=7,
                       label="Geliştirmede kullanılan sorular")
            yeni = [(i, tt["yeni"] * 100) for i, tt in enumerate(tur) if tt["yeni"] is not None]
            ax[2].plot([i for i, _ in yeni], [v for _, v in yeni], color=MAVI, lw=2, marker="o", ms=7,
                       label="İlk kez görülen sorular")
            for i, v in yeni:
                ax[2].annotate(f"%{v:.0f}", (i, v), textcoords="offset points", xytext=(0, -16), ha="center", color=MAVI)
            ax[2].set_xticks(list(xs), [tt["tur"] for tt in tur])
            ax[2].set_ylim(50, 105)
            ax[2].legend(frameon=False, loc="lower right")
            ax[2].set_title(f"Soru motoru: {q['cevap_sayisi']} hazır cevap, {q['n']} deneme sorusu", loc="left",
                            color=MUREKKEP)
            ax[2].grid(axis="y", color=CIZGI, lw=.6)
        fig.suptitle("İdman takibi ve soru sor (simülasyon ve deneme setleri, gerçek kullanıcı değil)", x=.01,
                     ha="left", color=MUREKKEP, fontsize=13)
        fig.tight_layout(rect=(0, 0, 1, .93))
        fig.savefig(GRAFIK / "takip_ve_soru.png", dpi=130)
        plt.close(fig)

    s = veri["bolumler"].get("seviye")
    if s:
        fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
        basliklar = [("kaggle_model", "Kaggle modeli"), ("kaggle_model_deneyim_tavani", "Kaggle modeli + deneyim tavanı"),
                     ("simule_canli_model", "Simüle canlı veriyle eğitilen model")]
        for a_, (anahtar, ad) in zip(ax, basliklar):
            cm = np.array(s[anahtar]["karisiklik"])
            a_.imshow(cm, cmap="Blues")
            for r in range(3):
                for c in range(3):
                    a_.text(c, r, cm[r, c], ha="center", va="center", color="white" if cm[r, c] > cm.max() * .6 else MUREKKEP)
            a_.set_xticks(range(3), ["Başlangıç", "Orta", "İleri"])
            a_.set_yticks(range(3), ["Başlangıç", "Orta", "İleri"])
            a_.set_xlabel("Tahmin")
            a_.set_ylabel("Kaldırışlara göre gerçek seviye")
            a_.set_title(f"{ad}\nmacro F1 {s[anahtar]['macro_f1']:.2f}, doğruluk %{s[anahtar]['dogruluk'] * 100:.0f}",
                         loc="left", color=MUREKKEP, fontsize=10)
            for sp in a_.spines.values():
                sp.set_visible(False)
        fig.suptitle(f"Seviye tahmini: {s['n']} simüle sporcu", x=.01, ha="left", color=MUREKKEP)
        fig.tight_layout(rect=(0, 0, 1, .93))
        fig.savefig(GRAFIK / "seviye_testi.png", dpi=130)
        plt.close(fig)
    print("Grafikler:", GRAFIK)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tur", default="Deneme")
    ap.add_argument("--aciklama", default="")
    ap.add_argument("--bolum", nargs="+", default=["program", "kan", "seviye"])
    ap.add_argument("--sadece-grafik", action="store_true")
    a = ap.parse_args()
    if not a.sadece_grafik:
        kaydet(a.tur, a.aciklama, a.bolum)
    grafik_ciz()
