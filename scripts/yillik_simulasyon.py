"""1 YILLIK SİMÜLASYON: 900 kullanıcılık veri setiyle AtaFit'in programını 52 hafta boyunca sınar.

Veri: sihirbazın sorduğu bütün alanlar + bench press ve barbell row setleri (scripts/veri/atafit_900_kullanici.csv).
Bu kişiler gerçek değildir; veri seti test için hazırlanmıştır.

Her kullanıcı için:
  1. Sihirbaz girdileri siteye verildiği gibi çevrilir; sitenin sunmadığı seçenekler (ör. 14 set tavanı,
     30 dakikalık seans) sayılır ve kullanıcının seçebileceği en yakın seçeneğe yuvarlanır.
  2. Rapor üretilir, program atafit/denetim.py ölçütleriyle sınanır (0. hafta).
  3. 52 hafta antrenman: 5 haftalık döngüler (5. hafta deload), haftada programın verdiği kadar seans,
     İtiş-Çekiş-Bacak sırayla. Göğüs ve sırt ana hareketinde her seans Takip sayfasının ilerleme kuralı
     (atafit/takip.py) bir sonraki ağırlığı önerir, sporcu önerilen ağırlıkla RIR hedefinde durur.
  4. İki senaryo karşılaştırılır:
       sabit:   0. haftanın programı bütün yıl kullanılır (sitenin bugünkü davranışı)
       yenile:  her 5 haftalık döngü sonunda program, geçen süre ve öncelik sırasıyla yeniden kurulur
Kuvvet artışı varsayımı: haftalık gerçek 1RM artışı kaldırışa göre ölçülen seviyeye bağlı (başlangıç %1,
orta %0,4, ileri %0,15; scripts/simulasyon_testi.py'deki takip testinden daha temkinli, çünkü bir yıl boyunca
uygulanıyor). Bu bir doğrulama simülasyonudur, kuvvet tahmini değildir.

Kullanım:
  python scripts/yillik_simulasyon.py [--csv yol] [--tur "Tur 1"] [--kaydet]
Rapor: reports/yillik_simulasyon/rapor.md ve ozet.json; --kaydet ile docs/veri/dogrulama.json'a "yillik" turu eklenir.
"""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from atafit import denetim, program as P, takip  # noqa: E402
from atafit.asistan import Asistan  # noqa: E402
from atafit.etiket import seviye_etiketi  # noqa: E402

def _dongu_profili(profil, gecen_hafta, verilen):
    """Takip yenilemesinden önceki sürümler için (Tur 0) aynı kural."""
    p = dict(profil, spor_yili=round(float(profil["spor_yili"]) + gecen_hafta / 52, 2))
    istenen = list(profil["zayif_bolgeler"])
    v = [b for b in istenen if b in verilen]
    if v and len(v) < len(istenen):
        p["zayif_bolgeler"] = [b for b in istenen if b not in v] + v
    return p


dongu_profili = getattr(P, "dongu_profili", _dongu_profili)

CSV = KOK / "scripts" / "veri" / "atafit_900_kullanici.csv"
CIKTI = KOK / "reports" / "yillik_simulasyon"
DOGRULAMA = KOK / "docs" / "veri" / "dogrulama.json"
HAFTA = 52
TOHUM = 2027
BUYUME = {1: .010, 2: .004, 3: .0015}

DINLENME = {"30 sn": 30, "45 sn": 45, "1 dk": 60, "1,5 dk": 90, "2 dk": 120, "3 dk": 180, "4 dk +": 240}
SURE = {"30 dk": 30, "45 dk": 45, "60 dk": 60, "75 dk": 75, "80 dk ve üstü": None}
HEDEF = {"Yağ yakmak": "yag_yakma", "Kas kazanmak": "kas_kazanimi", "Sağlıklı kalmak": "genel_saglik",
         "Güçlenmek": "kuvvet"}
BOLGE = {"Göğüs": "göğüs", "Sırt": "sırt", "Omuz": "omuz", "Kol": "kol", "Bacak": "bacak", "Kalça": "kalça",
         "Karın": "karın", "Baldır": "baldır"}
HAREKET = {"Bench Press": "bench", "Barbell Squat": "squat", "Deadlift": "deadlift", "Romanian Deadlift": "rdl",
           "Barfiks": "barfiks", "Dips": "dips", "Overhead Press": "military", "Bulgarian Split Squat": "bulgarian"}
KAN = {"hemoglobin_g_dL": "hemoglobin", "ferritin_ng_mL": "ferritin", "d_vitamini_25_oh_ng_mL": "vitamin_d",
       "b12_vitamini_pg_mL": "b12", "folat_ng_mL": "folat", "tsh_mIU_L": "tsh", "aclik_glukozu_mg_dL": "glukoz",
       "hba1c_yuzde": "hba1c", "ldl_kolesterol_mg_dL": "ldl", "hdl_kolesterol_mg_dL": "hdl",
       "trigliserid_mg_dL": "trigliserid", "total_kolesterol_mg_dL": "total_kol", "alt_U_L": "alt", "ast_U_L": "ast",
       "kreatinin_mg_dL": "kreatinin", "ck_kreatin_kinaz_U_L": "ck", "total_testosteron_ng_dL": "testosteron",
       "magnezyum_mg_dL": "magnezyum"}
# Takip edilen ana hareketler: programdaki adlarından biri (başlangıç alternatifi ve kaçınılan hareketin yerine
# geçen dahil) göğüs ve sırt için.
GOGUS = ["Bench press", "Makinede göğüs press", "Incline dumbbell press", "Paralel bar dips", "Incline bench press",
         "Destekli dips (makine)"]
SIRT = ["Barbell row", "Oturarak kablo row"]


def _bos(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def en_yakin_alt(deger, secenekler):
    """Sitede olmayan bir değeri kullanıcının seçebileceği seçeneğe çevirir: altındaki en büyük, yoksa en küçük."""
    alt = [s for s in secenekler if s <= deger]
    return max(alt) if alt else min(secenekler)


def profil_cevir(r, secenek_set=None, secenek_sure=None):
    """CSV satırı -> sihirbaz profili. Sitenin sunmadığı seçenekler listesi de döner."""
    secenek_set = secenek_set or P.SET_TAVANLARI
    secenek_sure = secenek_sure or P.SEANS_SURELERI
    desteksiz = []
    tavan = None
    if r["haftalik_maks_set_limiti"] != "Bilmiyorum":
        istenen = int(r["haftalik_maks_set_limiti"])
        tavan = istenen if istenen in secenek_set else en_yakin_alt(istenen, secenek_set)
        if tavan != istenen:
            desteksiz.append(f"set tavanı {istenen}")
    dk = SURE[r["antrenman_suresi_dk"]]
    if dk is not None and dk not in secenek_sure:
        desteksiz.append(f"seans {dk} dk")
        dk = en_yakin_alt(dk, secenek_sure)
    kacinilan = [HAREKET[h.strip()] for h in r["yapilamayan_istemeyen_hareketler"].split(",") if h.strip() != "Yok"]
    zayif = [BOLGE[b.strip()] for b in r["oncelikli_bolgeler"].split(",") if b.strip() != "Yok"]
    p = {"yas": int(r["yas"]), "cinsiyet": r["cinsiyet"], "kilo": float(r["kilo_kg"]), "boy_cm": float(r["boy_cm"]),
         "dinlenik_nabiz": int(r["dinlenik_nabiz_bpm"]), "haftalik_gun": int(r["haftalik_antrenman_gunu"]),
         "dinlenme_sn": DINLENME[r["set_arasi_dinlenme"]], "su": float(r["gunluk_su_litre"]),
         "spor_yili": float(r["antrenman_deneyimi_yil"]), "hedef": HEDEF[r["hedef"]], "zayif_bolgeler": zayif,
         "kisisel": {"set_tavani": tavan, "seans_dk": dk, "kacinilan": kacinilan}}
    if r["yag_orani_biliyor_mu"] == "Biliyorum":
        p["yag_orani"] = float(r["yag_orani_yuzde"])
    else:
        p["yag_orani"] = None
        o = {"boyun_cm": float(r["boyun_cm"]), "bel_cm": float(r["bel_cm"])}
        if not _bos(r["kalca_cm"]):
            o["kalca_cm"] = float(r["kalca_cm"])
        p["olculer"] = o
    kan = None
    if r["kan_tahlili_girildi_mi"] == "Evet":
        kan = {k: float(r[s]) for s, k in KAN.items() if not _bos(r[s])}
    return p, kan, desteksiz


def kaldiris(r, hareket, setler):
    """CSV'deki setlerden en iyi Epley 1RM (10 tekrar üstü yok sayılır)."""
    rm = []
    for i in range(1, setler + 1):
        kg, tekrar = r[f"{hareket}_{i}_set_kg"], r[f"{hareket}_{i}_set_tekrar"]
        if not _bos(kg) and not _bos(tekrar) and kg > 0 and 1 <= tekrar <= 10:
            rm.append(kg * (1 + tekrar / 30))
    return max(rm) if rm else None


def _ana_hareket(rapor, gun, adlar):
    for g in rapor["program"]["gunler"]:
        if g["gun"] != gun:
            continue
        for h in g["hareketler"]:
            if h["Hareket"] in adlar:
                return h
    return None


def ozet_kontrol(rapor):
    d = rapor["bilim"]["denetim"]
    return {o["id"]: o for o in d["olcutler"]}, d


# ---------------------------------------------------------------- yıllık döngü
def yil_simule(a, r, p, kan, rng, senaryo):
    """Bir kullanıcının 52 haftası. senaryo: 'sabit' ya da 'yenile'."""
    rm_gercek = {"gogus": kaldiris(r, "bench_press", 3), "sirt": kaldiris(r, "barbell_row", 2)}
    gunluk = rng.normal(1, .03, HAFTA * 7)
    dayaniklilik = rng.uniform(.8, 1.2)
    profil = dict(p)
    rapor = a.yardim_et(profil, kan)
    seviye_prog = rapor["seviye"]["seviye"]
    kayit = {"gogus": [], "sirt": []}
    hareket_adi = {}
    olcum = defaultdict(list)
    oncelik_gordu = set(rapor["program"]["zayif_bolgeler"])
    gecis = []
    seans_no = 0
    seviye_uyusmaz = 0
    denetim_gecen = [ozet_kontrol(rapor)[1]["tamam"]]
    for hafta in range(1, HAFTA + 1):
        dongu_hafta = (hafta - 1) % 5 + 1
        if dongu_hafta == 1 and hafta > 1 and senaryo == "yenile":
            # Döngü bitti: Takip sayfasının yaptığı gibi (program.dongu_profili) deneyimi artır, öncelikleri döndür
            profil = dongu_profili(profil, 5, rapor["program"]["zayif_bolgeler"])
            yeni = a.yardim_et(profil, kan)
            if yeni["seviye"]["seviye"] != seviye_prog:
                gecis.append((hafta, seviye_prog, yeni["seviye"]["seviye"]))
            rapor, seviye_prog = yeni, yeni["seviye"]["seviye"]
            oncelik_gordu |= set(rapor["program"]["zayif_bolgeler"])
            denetim_gecen.append(ozet_kontrol(rapor)[1]["tamam"])
        mezo = {m["hafta"]: m for m in rapor["program"]["mezosiklus"]}
        deload = bool(mezo[dongu_hafta].get("deload"))
        rir = mezo[dongu_hafta]["rir"]
        # kaldırışa göre ölçülen seviye (bench); büyüme hızı bunu izler
        rm_b = rm_gercek["gogus"]
        olculen = seviye_etiketi(p["cinsiyet"], p["kilo"], {"bench": (rm_b, 1)}) if rm_b else seviye_prog
        if olculen != seviye_prog:
            seviye_uyusmaz += 1
        for k in rm_gercek:
            if rm_gercek[k]:
                rm_gercek[k] *= 1 + BUYUME[olculen]
        seanslar = rapor["program"]["gun_sayisi"]
        gun_adlari = [g["gun"] for g in rapor["program"]["gunler"]]
        isler = []
        for _ in range(seanslar):
            gun = gun_adlari[seans_no % len(gun_adlari)]
            seans_no += 1
            hedefler = {"İtiş": [("gogus", GOGUS)], "Çekiş": [("sirt", SIRT)],
                        "Tüm vücut": [("gogus", GOGUS), ("sirt", SIRT)]}
            isler += [(gun, k, adlar) for k, adlar in hedefler.get(gun, [])]
        for gun, k, adlar in isler:
            h = _ana_hareket(rapor, gun, adlar)
            if not h or not rm_gercek[k]:
                continue
            if hareket_adi.get(k) != h["Hareket"]:          # hareket değişti: kayıt yeni başlar
                hareket_adi[k] = h["Hareket"]
                kayit[k] = []
            aralik = takip.aralik_coz(h["Tekrar"]) or (6, 12)
            o = takip.ilerleme_oner(h["Hareket"], h["Tekrar"], kayit[k], deload, rir)
            rm = rm_gercek[k] * gunluk[min(seans_no, len(gunluk) - 1)]
            if o["kg"] is None:                              # ilk kayıt: hedef RIR'de aralığın üstünü yapacağı ağırlık
                adim = 2.5 if rm > 40 else 1.0
                kg = max(adim, math.floor(rm / (1 + (aralik[1] + rir) / 30) / adim) * adim)
            else:
                kg = o["kg"]
            en_cok = max(0, int(30 * (rm / kg - 1) * dayaniklilik))
            setler = [{"kg": kg, "tekrar": max(0, min(en_cok - i - rir, aralik[1] + 3))}
                      for i in range(1 if deload else int(h["Set"]))]
            if deload:
                continue
            olcum[f"{k}_aralik"].append(all(aralik[0] <= s["tekrar"] <= aralik[1] for s in setler))
            olcum[f"{k}_alti"].append(any(s["tekrar"] < aralik[0] for s in setler))
            olcum[f"{k}_sifir"].append(any(s["tekrar"] == 0 for s in setler))
            kayit[k].insert(0, {"rir": rir, "setler": setler})
            olcum[f"{k}_kg"].append(kg)
    son = {}
    for k in ("gogus", "sirt"):
        if olcum[f"{k}_kg"]:
            son[k] = {"aralik": float(np.mean(olcum[f"{k}_aralik"])), "alti": float(np.mean(olcum[f"{k}_alti"])),
                      "sifir": float(np.mean(olcum[f"{k}_sifir"])),
                      "kg_ilk": olcum[f"{k}_kg"][0], "kg_son": olcum[f"{k}_kg"][-1],
                      "rm_son": rm_gercek[k]}
    return {"son": son, "oncelik_gordu": oncelik_gordu, "gecis": gecis, "seviye_uyusmaz_hafta": seviye_uyusmaz,
            "seviye_son_olculen": olculen, "seviye_prog_son": seviye_prog, "denetim_gecen": denetim_gecen,
            "seans": rapor["program"]["gun_sayisi"]}


# ---------------------------------------------------------------- ana akış
def calistir(csv, secenek_set=None, secenek_sure=None):
    df = pd.read_csv(csv)
    a = Asistan()
    rng = np.random.default_rng(TOHUM)
    s = {"n": len(df), "desteksiz": Counter(), "denetim": Counter(), "neden": Counter(), "tamam0": 0,
         "seviye_model": Counter(), "seviye_kaldiris": Counter(), "seviye_uyum": 0, "seviye_eksik_tahmin": 0,
         "seviye_fazla_tahmin": 0, "gun_istenen_verilen": Counter(), "oncelik_istenen": 0, "oncelik_ilk": 0,
         "ertelenen_kisi": 0, "kacinilan_kaldi": 0, "senaryo": {}}
    satirlar = []
    for _, r in df.iterrows():
        p, kan, desteksiz = profil_cevir(r, secenek_set, secenek_sure)
        s["desteksiz"].update(desteksiz)
        rapor = a.yardim_et(p, kan)
        olc, d = ozet_kontrol(rapor)
        s["tamam0"] += d["tamam"]
        for i, o in olc.items():
            s["denetim"][i] += o["gecti"]
            if not o["gecti"]:
                for parca in (o["detay"] or "").split(", "):
                    s["neden"][f"{i}: {parca.split(' ')[0] if i.startswith('hacim') else parca}"] += 1
        sev = rapor["seviye"]["seviye"]
        rm_b = kaldiris(r, "bench_press", 3)
        olculen = seviye_etiketi(p["cinsiyet"], p["kilo"], {"bench": (rm_b, 1)}) if rm_b else None
        s["seviye_model"][sev] += 1
        if olculen:
            s["seviye_kaldiris"][olculen] += 1
            s["seviye_uyum"] += olculen == sev
            s["seviye_eksik_tahmin"] += sev < olculen
            s["seviye_fazla_tahmin"] += sev > olculen
        s["gun_istenen_verilen"][(p["haftalik_gun"], rapor["program"]["gun_sayisi"])] += 1
        s["oncelik_istenen"] += len(p["zayif_bolgeler"])
        s["oncelik_ilk"] += len(rapor["program"]["zayif_bolgeler"])
        s["ertelenen_kisi"] += len(rapor["program"]["zayif_bolgeler"]) < len(p["zayif_bolgeler"])
        adlar = {h["Hareket"] for g in rapor["program"]["gunler"] for h in g["hareketler"]}
        s["kacinilan_kaldi"] += any(P.HAREKETLER[k][0] in adlar for k in p["kisisel"]["kacinilan"])
        satirlar.append((r, p, kan, sev))

    for senaryo in ("sabit", "yenile"):
        rng = np.random.default_rng(TOHUM)
        sonuc = defaultdict(list)
        for r, p, kan, sev in satirlar:
            y = yil_simule(a, r, p, kan, rng, senaryo)
            for k, v in y["son"].items():
                sonuc[f"{k}_aralik"].append(v["aralik"])
                sonuc[f"{k}_alti"].append(v["alti"])
                sonuc[f"{k}_sifir"].append(v["sifir"])
                sonuc[f"{k}_takip"].append((v["kg_son"] / v["kg_ilk"]))
                sonuc[f"{k}_rm"].append(v["rm_son"])
            if p["zayif_bolgeler"]:
                sonuc["oncelik_kapsam"].append(len(y["oncelik_gordu"]) / len(p["zayif_bolgeler"]))
            sonuc["seviye_uyusmaz"].append(y["seviye_uyusmaz_hafta"])
            sonuc["seviye_gecis"].append(len(y["gecis"]))
            sonuc["seviye_son_dogru"].append(y["seviye_son_olculen"] == y["seviye_prog_son"])
            sonuc["denetim_hep"].append(all(y["denetim_gecen"]))
            if sev == 1 and p["spor_yili"] + 1 >= 1 and p["haftalik_gun"] > 3:
                sonuc["baslangic_kisitli"].append(y["seans"] < min(p["haftalik_gun"], 6))
        oz = lambda v: round(float(np.mean(v)), 4) if v else None
        s["senaryo"][senaryo] = {
            "gogus_aralik": oz(sonuc["gogus_aralik"]), "gogus_alti": oz(sonuc["gogus_alti"]),
            "gogus_sifir": oz(sonuc["gogus_sifir"]),
            "sirt_aralik": oz(sonuc["sirt_aralik"]), "sirt_alti": oz(sonuc["sirt_alti"]),
            "sirt_sifir": oz(sonuc["sirt_sifir"]),
            "gogus_kg_artis_medyan": round(float(np.median(sonuc["gogus_takip"])) - 1, 4),
            "sirt_kg_artis_medyan": round(float(np.median(sonuc["sirt_takip"])) - 1, 4),
            "oncelik_kapsam": oz(sonuc["oncelik_kapsam"]),
            "seviye_uyusmaz_hafta_ort": oz(sonuc["seviye_uyusmaz"]),
            "seviye_son_dogru": oz(sonuc["seviye_son_dogru"]),
            "seviye_gecis_kisi": int(sum(1 for g in sonuc["seviye_gecis"] if g)),
            "denetim_yil_boyu": oz(sonuc["denetim_hep"]),
            "baslangic_4gun_ustu_kisitli": oz(sonuc["baslangic_kisitli"]),
        }
    return s


def json_ozet(s):
    n = s["n"]
    return {
        "n": n,
        "tamam0": round(s["tamam0"] / n, 4),
        "olcutler": {k: round(v / n, 4) for k, v in s["denetim"].items()},
        "nedenler": dict(s["neden"].most_common(12)),
        "desteksiz": dict(s["desteksiz"].most_common()),
        "seviye": {"model": {str(k): v for k, v in sorted(s["seviye_model"].items())},
                   "kaldiris": {str(k): v for k, v in sorted(s["seviye_kaldiris"].items())},
                   "uyum": round(s["seviye_uyum"] / n, 4), "eksik": round(s["seviye_eksik_tahmin"] / n, 4),
                   "fazla": round(s["seviye_fazla_tahmin"] / n, 4)},
        "gun": {f"{i}->{v}": c for (i, v), c in sorted(s["gun_istenen_verilen"].items())},
        "oncelik": {"istenen": s["oncelik_istenen"], "ilk_programda": s["oncelik_ilk"],
                    "ertelenen_kisi": s["ertelenen_kisi"]},
        "kacinilan_programda_kaldi": s["kacinilan_kaldi"],
        "senaryo": s["senaryo"],
    }


def rapor_yaz(oz, tur):
    CIKTI.mkdir(parents=True, exist_ok=True)
    (CIKTI / "ozet.json").write_text(json.dumps(oz, ensure_ascii=False, indent=1), encoding="utf8")
    y = lambda x: "–" if x is None else f"%{x * 100:.1f}".replace(".", ",")
    sa, ye = oz["senaryo"]["sabit"], oz["senaryo"]["yenile"]
    satir = [f"# AtaFit 1 yıllık simülasyon: {tur}", "",
             f"{oz['n']} kullanıcılık veri seti (test için hazırlanmış, gerçek kişiler değil), 52 hafta.", "",
             "## 0. hafta: ilk program", "",
             f"- Bütün ölçütleri geçen program: {y(oz['tamam0'])}",
             "- Ölçüt başına: " + ", ".join(f"{k} {y(v)}" for k, v in oz["olcutler"].items()),
             "- En sık nedenler: " + "; ".join(f"{k} ({v})" for k, v in oz["nedenler"].items()),
             "- Sitenin sunmadığı girdiler: " + (", ".join(f"{k} ({v})" for k, v in oz["desteksiz"].items()) or "yok"),
             f"- Kaçınılan hareket programda kaldı: {oz['kacinilan_programda_kaldi']} kişi",
             f"- Öncelik: {oz['oncelik']['istenen']} bölge istendi, ilk programda {oz['oncelik']['ilk_programda']}; "
             f"{oz['oncelik']['ertelenen_kisi']} kişinin bir kısmı ertelendi",
             "- Gün (istenen->verilen): " + ", ".join(f"{k}: {v}" for k, v in oz["gun"].items()),
             f"- Seviye: model {oz['seviye']['model']}, bench kaldırışına göre {oz['seviye']['kaldiris']}; uyum "
             f"{y(oz['seviye']['uyum'])}, modelin düşük tahmini {y(oz['seviye']['eksik'])}, yüksek tahmini "
             f"{y(oz['seviye']['fazla'])}", "",
             "## 52 hafta", "",
             "| | Sabit program (bugünkü site) | Her döngüde yenilenen |", "|---|---|---|"]
    adlar = [("gogus_aralik", "Göğüs: bütün setler tekrar aralığında"), ("gogus_alti", "Göğüs: bir set aralığın altında"),
             ("gogus_sifir", "Göğüs: 0 tekrarlı set"),
             ("sirt_aralik", "Sırt: bütün setler aralıkta"), ("sirt_alti", "Sırt: bir set aralığın altında"),
             ("sirt_sifir", "Sırt: 0 tekrarlı set"),
             ("gogus_kg_artis_medyan", "Göğüs çalışma ağırlığı artışı (medyan)"),
             ("sirt_kg_artis_medyan", "Sırt çalışma ağırlığı artışı (medyan)"),
             ("oncelik_kapsam", "İstenen öncelikli bölgelerin yıl içinde öncelik alma oranı"),
             ("seviye_son_dogru", "Yıl sonunda program seviyesi = kaldırışa göre seviye"),
             ("seviye_uyusmaz_hafta_ort", "Program seviyesinin kaldırışa uymadığı hafta (ort.)"),
             ("seviye_gecis_kisi", "Yıl içinde seviyesi değişen kişi"),
             ("denetim_yil_boyu", "Yıl boyunca bütün programlar denetimi geçti"),
             ("baslangic_4gun_ustu_kisitli", "4+ gün isteyen başlangıçlarda yıl sonunda hâlâ 3 seans")]
    for k, ad in adlar:
        a_, b_ = sa[k], ye[k]
        bicim = (lambda x: f"{x:g}") if k in ("seviye_gecis_kisi", "seviye_uyusmaz_hafta_ort") else y
        satir.append(f"| {ad} | {bicim(a_) if a_ is not None else '–'} | {bicim(b_) if b_ is not None else '–'} |")
    (CIKTI / "rapor.md").write_text("\n".join(satir) + "\n", encoding="utf8")
    print("\n".join(satir))


def kaydet(oz, tur, aciklama):
    veri = json.loads(DOGRULAMA.read_text(encoding="utf8"))
    turlar = veri["bolumler"].setdefault("yillik", [])
    turlar[:] = [t for t in turlar if t["tur"] != tur]
    turlar.append({"tur": tur, "aciklama": aciklama, **oz})
    veri["guncelleme"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    DOGRULAMA.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(CSV))
    ap.add_argument("--tur", default="Deneme")
    ap.add_argument("--aciklama", default="")
    ap.add_argument("--kaydet", action="store_true")
    a = ap.parse_args()
    oz = json_ozet(calistir(a.csv))
    rapor_yaz(oz, a.tur)
    if a.kaydet:
        kaydet(oz, a.tur, a.aciklama)
