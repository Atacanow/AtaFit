"""Kendi programı: kişinin girdiği programı sitenin program biçimine çevirir, 13 ölçütle denetler ve hareketlerini
koruyarak düzeltir.

Düzeltme küçük birimlerle yapılır; bir birim, önce geçen bir ölçütü düşürüyorsa uygulanmaz. Hacim düzeltmesi kişinin
haftalık hacmini korur: bir seansta kasa 11 setten fazlası gelmez (Remmert 2026), fazlası başka bir güne geçer.
Haftada en çok 3 antrenmanda seanslar arasında dinlenme günü olduğu varsayılır; aynı kalıbın 48 saat toparlanması
(Morán-Navarro 2017) o zaman komşu günlerde de sağlanır. Aynı kurallar docs/yerel.js'te (kendi* işlevleri).
"""
import copy
import itertools
import re

from atafit import denetim, program

# Sık yazılan adlar → KAS_KATKI'daki hareket (küçük harf, tek boşluk)
ES_AD = {
    "pull-up": "Barfiks (chin-up)", "pull up": "Barfiks (chin-up)", "pullup": "Barfiks (chin-up)",
    "chin-up": "Barfiks (chin-up)", "chin up": "Barfiks (chin-up)", "barfiks": "Barfiks (chin-up)",
    "cable crossover": "Fly (makine veya kablo)", "kablo crossover": "Fly (makine veya kablo)",
    "ez curl": "Barbell curl", "ez bar curl": "Barbell curl",
    "rope pushdown": "Triceps pushdown", "halat pushdown": "Triceps pushdown",
    "cable lateral raise": "Lateral raise", "kablo lateral raise": "Lateral raise",
    "front squat": "Squat", "back squat": "Squat",
    "t-bar row": "Row", "t bar row": "Row", "machine row": "Row", "makinede row": "Row",
    "seated cable row": "Oturarak kablo row", "cable row": "Oturarak kablo row",
    "chest press": "Makinede göğüs press", "machine chest press": "Makinede göğüs press",
    "lying leg curl": "Yatarak leg curl", "seated leg curl": "Oturarak leg curl",
    "standing calf raise": "Ayakta calf raise", "seated calf raise": "Oturarak calf raise",
    "rdl": "Romanian deadlift", "overhead press": "Military press (ayakta barbell)",
    "ohp": "Military press (ayakta barbell)", "crunch": "Sehpada karın (crunch)",
}
DINLENME_SECENEKLERI = ["30 sn", "45 sn", "60 sn", "90 sn", "2 dk", "2-3 dk", "3-5 dk"]
SEANS_ARALIGI = (2, 6)      # denetim tabloları (GUN_KISITI, KARIN_ALT, ZAYIF_EK) 2-6 antrenman için
SURE_SINIR = (20, 180)      # seans dakikası
SET_SINIR = (6, 40)         # seansta en fazla set
DENEYIM_SINIR = (0, 60)
GUN_UST = 7
HAREKET_UST = 20
SET_ARALIGI = (1, 10)
AD_UST = 60
# Eklenen hareketin günü: önce kası doğrudan çalıştıran gün, sonra komşu kasın günü, sonra en kısa seans
KOMSU_KAS = {"göğüs": ["omuz", "arka kol"], "sırt": ["pazu", "omuz"], "omuz": ["göğüs", "sırt"], "pazu": ["sırt"],
             "arka kol": ["göğüs", "omuz"], "ön bacak": ["kalça", "arka bacak"], "arka bacak": ["kalça", "ön bacak"],
             "kalça": ["ön bacak", "arka bacak"], "baldır": [], "karın": []}
# Toparlanma: komşu günlerde aynı ağır kalıp varsa hafif sürüm (önce makine)
_GOGUS_HAFIF = ["Makinede göğüs press", "Pec deck (makinede fly)"]
AGIR_HAFIF = {
    "Squat": ["Hack squat", "Leg press"],
    "Bench press": _GOGUS_HAFIF, "Incline bench press": _GOGUS_HAFIF, "Incline dumbbell press": _GOGUS_HAFIF,
    "Dumbbell bench press": _GOGUS_HAFIF, "Dar tutuş bench press": _GOGUS_HAFIF,
    "Paralel bar dips": ["Destekli dips (makine)", "Makinede göğüs press"],
    "Deadlift": ["Back extension"], "Romanian deadlift": ["Back extension"],
    "Dumbbell romanian deadlift": ["Back extension"],
}
# Eksik temel kalıba eklenecek hareket (katalog anahtarı) ve kalıbın kası (gün seçimi için)
TEMEL_EK = {"squat": "leg_press", "itis_yatay": "bench", "itis_dikey": "omuz_press", "cekis": "lat",
            "kalca_mentese": "rdl"}
TEMEL_KAS = {"squat": "ön bacak", "itis_yatay": "göğüs", "itis_dikey": "omuz", "cekis": "sırt",
             "kalca_mentese": "arka bacak"}
# Uzun pozisyon: önce kısa pozisyon hareketi uzun pozisyondakine çevrilir, yoksa eklenir (rdl orta seviyede)
UZUN_EK = {
    "arka bacak": {"kaynak": ["Leg curl", "Yatarak leg curl"], "hedef": "leg_curl", "ek": ["leg_curl", "rdl"]},
    "baldır": {"kaynak": ["Calf raise", "Oturarak calf raise"], "hedef": "calf", "ek": ["calf"]},
}
_EK_KAS_BOLGE = {"ön kol": "kol", "iç bacak": "bacak", "boyun": "boyun"}
_KAS_BOLGE = {k: b for b, kaslar in denetim.BOLGE_KAS.items() for k in kaslar}
_KUCUK = {ad.casefold(): ad for ad in denetim.KAS_KATKI}
_TEKRAR = re.compile(r"(\d{1,2})(?:-(\d{1,2}))?")


def _ad(metin):
    return " ".join(str(metin or "").split())


def hareket_tani(ad):
    """Yazılan adı KAS_KATKI'daki harekete çevirir (büyük-küçük harf ve boşluk önemsiz, sonra eş adlar); yoksa None."""
    a = _ad(ad).casefold()
    return _KUCUK.get(a) or ES_AD.get(a)


def seviye_bul(deneyim_yil):
    """Deneyimden seviye (sihirbazdaki tavan): 1 yıldan az 1, 3 yıldan az 2, sonra 3."""
    return 1 if deneyim_yil < 1 else 2 if deneyim_yil < 3 else 3


def bolge_bul(hareket):
    """Hareketin bölgesi: katalogdaki hareketse sitenin bölgesi, değilse doğrudan çalışan ilk kasın bölgesi."""
    for i in (0, 3):
        for v in program.HAREKETLER.values():
            if v[i] == hareket and v[1] != "kardiyo":
                return v[1]
    katki = denetim.KAS_KATKI[hareket][1]
    ana = [k for k in katki if k in _KAS_BOLGE]
    if not ana:
        return next((_EK_KAS_BOLGE[k] for k in katki if k in _EK_KAS_BOLGE), "")
    kas = next((k for k in ana if katki[k] >= 1), None) or max(ana, key=lambda k: katki[k])
    return _KAS_BOLGE[kas]


def _tam(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and float(x).is_integer()


def _sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def bilgi_duzenle(bilgi):
    """Kişinin bilgilerini doğrular: seviye (yoksa deneyimden), hedef, haftalık antrenman (2-6), öncelikli bölgeler,
    seans sınırları (varsayılana eşitse None) ve yapamadığı hareketler (katalog anahtarları)."""
    b = bilgi or {}
    seans = b.get("seans")
    if not _tam(seans) or not SEANS_ARALIGI[0] <= seans <= SEANS_ARALIGI[1]:
        raise ValueError("Site haftada 2-6 antrenmanlık programları denetleyebiliyor.")
    seans = int(seans)
    deneyim = b.get("deneyim")
    deneyim = float(deneyim) if _sayi(deneyim) and DENEYIM_SINIR[0] <= deneyim <= DENEYIM_SINIR[1] else None
    seviye = b.get("seviye")
    seviye = int(seviye) if _tam(seviye) and 1 <= seviye <= 3 else seviye_bul(deneyim or 0)
    hedef = b.get("hedef") if b.get("hedef") in program.HEDEF_AYAR else "kas_kazanimi"
    oncelik = []
    for x in b.get("oncelik") or []:
        if x in program.BOLGELER and x not in oncelik:
            oncelik.append(x)
    oncelik = oncelik[:program.ONCELIK_SINIRI[seans]]
    dk, ss = b.get("seans_dk"), b.get("seans_set")
    dk = int(dk) if _tam(dk) and SURE_SINIR[0] <= dk <= SURE_SINIR[1] and dk != denetim.SURE_UST else None
    ss = int(ss) if _tam(ss) and SET_SINIR[0] <= ss <= SET_SINIR[1] and ss != denetim.seans_set_ust(None, seviye) \
        else None
    kacinilan = sorted({a for a in b.get("kacinilan") or [] if a in program.HAREKETLER and a != "kardiyo"})
    return {"seviye": seviye, "deneyim": deneyim, "hedef": hedef, "seans": seans, "oncelik": oncelik,
            "seans_dk": dk, "seans_set": ss, "kacinilan": kacinilan}


def _tekrar(metin):
    t = re.sub(r"\s*-\s*", "-", str(metin or "").strip())
    if t == "tükenişe kadar":
        return t
    m = _TEKRAR.fullmatch(t)
    if not m or int(m.group(1)) == 0 or (m.group(2) and int(m.group(2)) < int(m.group(1))):
        return None
    return t


def cozumle(ham, bilgi):
    """Girilen programı sitenin program biçimine çevirir (denetim.denetle'nin okuduğu biçim).

    ham: {"gunler": [{"gun", "hareketler": [{"ad", "set", "tekrar", "dinlenme", "benzer"?}]}]}. Tanınan satır
    KAS_KATKI'daki adla sayılır; eş adla ya da "benzer" seçilerek tanınan satırın adı kişinin yazdığı gibi kalır
    (_kilit: hareketi değiştirilmez). Tanınmayan satır sayılmaz, dokunulmaz (_bilinmeyen)."""
    gunler_ham = (ham or {}).get("gunler") or []
    if not gunler_ham:
        raise ValueError("En az bir gün gir.")
    if len(gunler_ham) > GUN_UST:
        raise ValueError("En çok 7 gün girebilirsin.")
    oncelikli = set(bilgi["oncelik"])
    gunler, bilinmeyen = [], set()
    for gi, g in enumerate(gunler_ham):
        gun = _ad(g.get("gun"))[:AD_UST] or f"{gi + 1}. gün"
        hareketler = g.get("hareketler") or []
        if not hareketler:
            raise ValueError(f"{gun} gününe en az bir hareket ekle.")
        if len(hareketler) > HAREKET_UST:
            raise ValueError(f"{gun}: bir günde en çok 20 hareket.")
        satirlar = []
        for hi, h in enumerate(hareketler):
            yazilan = _ad(h.get("ad"))[:AD_UST]
            if not yazilan:
                raise ValueError(f"{gun}: hareket adı boş.")
            s = h.get("set")
            if not _tam(s) or not SET_ARALIGI[0] <= s <= SET_ARALIGI[1]:
                raise ValueError(f"{gun} · {yazilan}: set 1-10 arası olmalı.")
            tekrar = _tekrar(h.get("tekrar"))
            if tekrar is None:
                raise ValueError(f"{gun} · {yazilan}: tekrarı 8-12 gibi yaz.")
            dinlenme = h.get("dinlenme")
            if dinlenme not in DINLENME_SECENEKLERI:
                raise ValueError(f"{gun} · {yazilan}: dinlenmeyi listeden seç.")
            tani = hareket_tani(yazilan)
            benzer = h.get("benzer") if not tani and h.get("benzer") in denetim.KAS_KATKI else None
            kanonik = tani or benzer
            satir = {"Bölge": "", "Hareket": kanonik or yazilan, "Set": int(s), "Tekrar": tekrar, "Dinlenme": dinlenme,
                     "Süperset": "", "Ad": yazilan, "_id": f"{gi}.{hi}"}
            if kanonik:
                bolge = bolge_bul(kanonik)
                satir["Bölge"] = bolge + (" ⭐" if bolge in oncelikli else "")
                if _KUCUK.get(yazilan.casefold()) == kanonik:
                    satir["Ad"] = kanonik
                else:
                    satir["_kilit"] = True
                if benzer:
                    satir["benzer"] = benzer
            else:
                satir["_bilinmeyen"] = True
                bilinmeyen.add(yazilan)
            satirlar.append(satir)
        gunler.append({"gun": gun, "hareketler": satirlar, "_gun": gi})
    return {"gunler": gunler, "gun_sayisi": bilgi["seans"],
            "kisisel": {"seans_dk": bilgi["seans_dk"], "seans_set": bilgi["seans_set"],
                        "kacinilan": list(bilgi["kacinilan"])},
            "koruma": False, "mezosiklus": program.mezosiklus(bilgi["seviye"]), "art_arda": bilgi["seans"] >= 4,
            "bilinmeyen": sorted(bilinmeyen)}


def _ondalik(x):
    return f"{denetim.yuvarla(x, .5):g}".replace(".", ",")


def denetle(prog, bilgi):
    """13 ölçütlük denetim (denetim.denetle) ve kişiye notlar."""
    d = denetim.denetle(prog, bilgi["seviye"], bilgi["oncelik"])
    d["bilinmeyen"] = sorted(set(d["bilinmeyen"]))
    notlar = ["Hafif hafta Takip'in 5 haftalık döngüsünden gelir: 5. hafta setler yarıya iner."]
    gunler = prog["gunler"]
    dl = sum(any(h["Hareket"] == "Deadlift" for h in g["hareketler"]) for g in gunler)
    haftada = dl * bilgi["seans"] / max(len(gunler), 1)
    if dl == 1 and haftada > 1 + 1e-9:
        notlar.append(f"Deadlift tek günde ama döngü yüzünden haftada {_ondalik(haftada)} kez geliyor; iki haftada "
                      f"bir yap.")
    if bilgi["seviye"] == 1 and bilgi["seans"] > 3:
        notlar.append("Yeni başlayana haftada en çok 3 antrenman öneriliyor.")
    d["notlar"] = notlar
    return d


def disari(prog):
    """Takip'e giden gün listesi: kişinin yazdığı adlarla."""
    cikti = []
    for g in prog["gunler"]:
        satirlar = []
        for h in g["hareketler"]:
            s = {"ad": h["Ad"], "set": h["Set"], "tekrar": h["Tekrar"], "dinlenme": h["Dinlenme"], "superset": ""}
            if h.get("benzer"):
                s["benzer"] = h["benzer"]
            satirlar.append(s)
        cikti.append({"gun": g["gun"], "hareketler": satirlar})
    return cikti
