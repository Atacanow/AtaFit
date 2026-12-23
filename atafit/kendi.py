"""Kendi programı: kişinin girdiği programı sitenin program biçimine çevirir, 13 ölçütle denetler ve hareketlerini
koruyarak düzeltir.

Düzeltme küçük birimlerle yapılır; bir birim, önce geçen bir ölçütü düşürüyorsa uygulanmaz. Hacim düzeltmesi kişinin
haftalık hacmini korur: bir seansta kasa 11 setten fazlası gelmez (Remmert 2026), fazlası başka bir güne geçer.
Haftada en çok 3 antrenmanda seanslar arasında dinlenme günü olduğu varsayılır; aynı kalıbın 48 saat toparlanması
(Morán-Navarro 2017) o zaman komşu günlerde de sağlanır. Aynı kurallar docs/yerel.js'te (kendi* işlevleri).
"""
import copy
import itertools
import math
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
DALGA = ("4-6", "8-12")      # tekrarı değiştirme: ağır gün, orta gün (Moesgaard 2022)
EK_KAS_BOLGE = {"ön kol": "kol", "iç bacak": "bacak", "boyun": "boyun"}
_KAS_BOLGE = {k: b for b, kaslar in denetim.BOLGE_KAS.items() for k in kaslar}
def _katla(metin):
    # Türkçe İ küçülünce i + birleşen nokta (U+0307) olur ("İncline"): nokta atılır
    return metin.casefold().replace("\u0307", "")


_KUCUK = {_katla(ad): ad for ad in denetim.KAS_KATKI}
_TEKRAR = re.compile(r"(\d{1,2})(?:-(\d{1,2}))?")


def _ad(metin):
    return " ".join(str(metin or "").split())


def hareket_tani(ad):
    """Yazılan adı KAS_KATKI'daki harekete çevirir (büyük-küçük harf ve boşluk önemsiz, sonra eş adlar); yoksa None."""
    a = _katla(_ad(ad))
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
        return next((EK_KAS_BOLGE[k] for k in katki if k in EK_KAS_BOLGE), "")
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


def cozumle(ham, bilgi, superset=False):
    """Girilen programı sitenin program biçimine çevirir (denetim.denetle'nin okuduğu biçim).

    ham: {"gunler": [{"gun", "hareketler": [{"ad", "set", "tekrar", "dinlenme", "benzer"?}]}]}. Tanınan satır
    KAS_KATKI'daki adla sayılır; eş adla ya da "benzer" seçilerek tanınan satırın adı kişinin yazdığı gibi kalır
    (_kilit: hareketi değiştirilmez). Tanınmayan satır sayılmaz, dokunulmaz (_bilinmeyen).
    superset=True: satırın süperset etiketi kalır (sitenin kurduğu program teşhiste; süre hesabına girer)."""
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
                     "Süperset": str(h.get("superset") or "")[:10] if superset else "", "Ad": yazilan, "_id": f"{gi}.{hi}"}
            if kanonik:
                bolge = bolge_bul(kanonik)
                satir["Bölge"] = bolge + (" ⭐" if bolge in oncelikli else "")
                if _KUCUK.get(_katla(yazilan)) == kanonik:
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
    """Takip'e giden gün listesi: kişinin yazdığı adlarla. Çifti kalmayan süperset etiketi düşer."""
    cikti = []
    for g in prog["gunler"]:
        satirlar = []
        etiketler = [h["Süperset"] for h in g["hareketler"]]
        for h in g["hareketler"]:
            s = {"ad": h["Ad"], "set": h["Set"], "tekrar": h["Tekrar"], "dinlenme": h["Dinlenme"],
                 "superset": h["Süperset"] if etiketler.count(h["Süperset"]) == 2 else ""}
            if h.get("benzer"):
                s["benzer"] = h["benzer"]
            satirlar.append(s)
        cikti.append({"gun": g["gun"], "hareketler": satirlar})
    return cikti


# --- Düzeltme ----------------------------------------------------------------------------------------------------
_ALANLAR = (("Set", "set"), ("Tekrar", "tekrar"), ("Dinlenme", "dinlenme"))
_OLCUT = {i: (ad, kaynak) for i, ad, kaynak in denetim.OLCUTLER}
_OLCUT_SIRA = ["teshis"] + [i for i, _, _ in denetim.OLCUTLER] + ["hacim_koru"]
HACIM_KORU = ("Haftalık hacmin korunuyor", ["remmert2026"])


def _gecen_olcutler(d):
    return {o["id"] for o in d["olcutler"] if o["gecti"]}


def _imza(p):
    return [(g["_gun"], [(h["_id"], h["Hareket"], h["Set"], h["Tekrar"], h["Dinlenme"]) for h in g["hareketler"]])
            for g in p["gunler"]]


def _kayit(h):
    """Satırın KAS_KATKI kaydı; tanınmayan satırda None."""
    return None if h.get("_bilinmeyen") else denetim.KAS_KATKI.get(h["Hareket"])


def _agir(h, kalip):
    k = _kayit(h)
    return bool(k) and k[0] == "cok" and k[2] == kalip and h["Hareket"] not in denetim.AGIR_DISI


def _listeler(q):
    return [(g["gun"], g["hareketler"]) for g in q["gunler"]]


class _Duzeltici:
    """Programın kopyası üzerinde birimleri sırayla dener; her birimden sonra 13 ölçüte bakar.
    ekleme=False: set ya da hareket ekleyen adım yok (kişi yorgun, az uyuyor, stresli ya da diyette: teshis.py).
    teshis: hedefli değişikliğin gerekçesi ("teshis" etiketli satırlarda)."""

    def __init__(self, prog, bilgi, ekleme=True, teshis=None):
        self.b = bilgi
        self.ekleme = ekleme
        self.teshis = teshis
        self.p = copy.deepcopy(prog)
        self.kisisel = prog["kisisel"]
        self.art_arda = prog.get("art_arda") is not False
        site = denetim.dongu_araligi(bilgi["seviye"], bilgi["seans"], len(prog["gunler"]), bilgi["oncelik"],
                                     self.kisisel, False)
        self.site = site
        hacim, _, seans_en, _ = denetim._dongu_hacmi(prog["gunler"])
        # bir seansta 11 seti aşan kasın döngü hacmi alt hedef olur (üst sınırı aşmadan): seanstan kesilen set başka
        # günde geri gelir (Remmert 2026)
        self.aralik = {k: (max(a, min(hacim[k], u)) if seans_en[k] > denetim.SEANS_UST else a, u)
                       for k, (a, u) in site.items()}
        self.koru = any(self.aralik[k][0] > site[k][0] + 1e-9 for k in denetim.KASLAR)
        self.d = self._denetle(self.p)
        self.dokunan = {}
        self.no = 0
        k = bilgi["kacinilan"]
        self.kac_ad = {program.HAREKETLER[a][0] for a in k} | {
            program.gorunen_ad(a, bilgi["seviye"]) for a in program.gorunen_kacinilan(k, bilgi["seviye"])}

    def _denetle(self, q):
        return denetim.denetle(q, self.b["seviye"], self.b["oncelik"])

    def gecti(self, olcut):
        return olcut in _gecen_olcutler(self.d)

    # birim: q'yu değiştirir; False dönerse uygulanamaz. basari(q) verilirse birim ancak hedefine ulaşınca kalır.
    # satir_etiketi(alan, eski, yeni, gerekce): satır değişikliğinin gerekçesi satıra ve alana göre (eski/yeni satır,
    # eklemede eski, çıkarmada yeni None)
    def dene(self, islem, etiketler, basari=None, satir_etiketi=None):
        q = copy.deepcopy(self.p)
        if islem(q) is False:
            return False
        no = self.no
        for g in q["gunler"]:
            for h in g["hareketler"]:
                if "_id" not in h:
                    no += 1
                    h["_id"] = f"y{no}"
        if _imza(q) == _imza(self.p):
            return False
        d = self._denetle(q)
        onceki = _gecen_olcutler(self.d)
        if not onceki <= _gecen_olcutler(d) or (basari and not basari(q)):
            return False
        gerekce = [e for e in etiketler if e != "hacim_koru" and e not in onceki]
        if "hacim_koru" in etiketler and self.koru:
            gerekce.append("hacim_koru")
        gerekce = gerekce or [e for e in etiketler if e != "hacim_koru"][:1]
        self._isaretle(self.p, q, gerekce, satir_etiketi and (lambda *a: satir_etiketi(*a, gerekce)))
        self.p, self.d, self.no = q, d, no
        return True

    def _dene_telafili(self, islem, etiketler, basari=None, ana_etiketi=None):
        """Birimi dener; olmazsa (çoğunlukla kesilen set haftalık hedefi düşürdüğü için) aynı birimde sitenin alt
        hedeflerine hacim dengesiyle bir daha dener. Dengenin yaptığı değişiklik, kas önceden eksikse hacim_alt ya da
        frekans, değilse hacim_koru gerekçesi alır; birimin kendi değişiklikleri ana_etiketi (yoksa birimin gerekçesi)."""
        if self.dene(islem, etiketler, basari, ana_etiketi):
            return True
        if not self.ekleme:
            return False
        ana = {}

        def telafi(q):
            if islem(q) is False:
                return False
            ana["id"] = {h["_id"]: dict(h) for g in q["gunler"] for h in g["hareketler"] if "_id" in h}
            ana["yeni"] = {id(h) for g in q["gunler"] for h in g["hareketler"] if "_id" not in h}
            self._denge(q, self.site)
        eksik = self._eksik_etiketi()
        acik = [x for x in ("hacim_alt", "frekans") if not self.gecti(x)]

        def etiket(alan, e, h, gerekce):
            if alan == "ekle":
                bu = id(h) in ana["yeni"]
            elif alan == "cikar":
                bu = e["_id"] not in ana["id"]
            else:
                bu = ana["id"].get(h["_id"], e)[alan] != e[alan]
            if bu:
                return ana_etiketi(alan, e, h, gerekce) if ana_etiketi else gerekce
            return eksik(h or e, acik) or ["hacim_koru"]
        return self.dene(telafi, etiketler, basari, etiket)

    def _isaretle(self, eski, yeni, etiket, satir_etiketi=None):
        def ekle(anahtar, e=None, h=None):
            r = satir_etiketi(anahtar[1], e, h) if satir_etiketi and (e or h) else etiket
            self.dokunan.setdefault(anahtar, []).extend(r)

        if [g["_gun"] for g in eski["gunler"]] != [g["_gun"] for g in yeni["gunler"]]:
            ekle("gun_sirasi")
        eg = {g["_gun"]: g for g in eski["gunler"]}
        for g in yeni["gunler"]:
            er = {h["_id"]: h for h in eg[g["_gun"]]["hareketler"]}
            yr = {h["_id"]: h for h in g["hareketler"]}
            for h in g["hareketler"]:
                e = er.get(h["_id"])
                if e is None:
                    ekle((h["_id"], "ekle"), None, h)
                    continue
                for alan in ("Hareket", "Set", "Tekrar", "Dinlenme"):
                    if e[alan] != h[alan]:
                        ekle((h["_id"], alan), e, h)
            for i, e in er.items():
                if i not in yr:
                    ekle((i, "cikar"), e, None)
            if [i for i in er if i in yr] != [h["_id"] for h in g["hareketler"] if h["_id"] in er]:
                ekle((g["_gun"], "sira"))

    # yardımcılar
    def _satir(self, anahtar, set_sayisi=None):
        r = program._satir(anahtar, self.b["seviye"], self.b["hedef"], self.b["oncelik"], set_sayisi)
        r["Ad"] = r["Hareket"]
        r["_anahtar"] = anahtar
        return r

    @staticmethod
    def _yer_sirasi(liste, kas):
        seans = denetim.seans_hacmi(liste)
        if kas in program.HER_GUNE or seans[kas] >= 1:
            return 0
        return 1 if any(seans[k] >= 1 for k in KOMSU_KAS[kas]) else 2

    @classmethod
    def _yer(cls, listeler, gi, kas, siki=False):
        """Eklenecek hareket için günün sırası (küçük önce): kası doğrudan çalıştıran gün (baldır ve karın her gün),
        sonra komşu kasın günü, sonra diğerleri; aynı sırada az hareketli gün önce (eklemeler günlere dağılsın).
        Programda kası ya da komşu kasını çalıştıran gün varken diğer günler en sona kalır; siki=True'da hiç
        eklenmez (None): Üst gününe bacak hareketi, kasın kendi günlerinde yer varken girmesin."""
        sira = [cls._yer_sirasi(liste, kas) for liste in listeler]
        if sira[gi] == 2 and min(sira) < 2:
            if siki:
                return None
            return 300 + len(listeler[gi])
        return sira[gi] * 100 + len(listeler[gi])

    def _bolge(self, ad):
        b = bolge_bul(ad)
        return b + (" ⭐" if b in self.b["oncelik"] else "")

    def _ekle(self, q, anahtar, kas, sinirsiz=False):
        """Yeni hareketi kasın gününe (yoksa komşu kasın, yoksa en kısa seansa) ekler; seansta kas başına 11 seti ve
        haftalık üst sınırı aşmaz, süreye sonra tasma bakar. sinirsiz: eksik temel kalıp ya da uzun pozisyon hareketi
        tam setle girer, sınırları aynı birimdeki tasma diğer hareketlerden keserek sağlar."""
        yeni = self._satir(anahtar)
        if yeni["Hareket"] in self.kac_ad:
            return False
        gunler = q["gunler"]
        katki = {m: c for m, c in denetim.KAS_KATKI[yeni["Hareket"]][1].items() if m in denetim.KASLAR}
        hacim = denetim._dongu_hacmi(gunler)[0]
        adlar = [[h["Hareket"] for h in g["hareketler"]] for g in gunler]
        listeler = [g["hareketler"] for g in gunler]
        adaylar = []
        for gi, g in enumerate(gunler):
            liste = g["hareketler"]
            yer = self._yer(listeler, gi, kas)
            if yer is None or any(h["Hareket"] == yeni["Hareket"] for h in liste) \
                    or program._komsu_agir(adlar, gi, yeni["Hareket"], self.art_arda):
                continue
            seans = denetim.seans_hacmi(liste)
            for n in range(yeni["Set"], 0, -1):
                if not sinirsiz and any(seans[m] + c * n > denetim.SEANS_UST or hacim[m] + c * n > self.aralik[m][1]
                       for m, c in katki.items()):
                    continue
                adaylar.append((yer, denetim.seans_suresi(liste + [dict(yeni, Set=n)]), gi, n))
                break
        if not adaylar:
            return False
        _, _, gi, n = min(adaylar)
        yeni["Set"] = n
        liste = gunler[gi]["hareketler"]
        liste.insert(program._ekleme_yeri(liste, anahtar), yeni)
        return True

    def _tasma(self, q):
        b = self.b
        program.tasma_duzelt(_listeler(q), b["seviye"], b["oncelik"], self.kisisel, b["seans"], False, b["hedef"],
                             aralik=self.aralik, supersetler=False)

    def _denge(self, q, aralik, yeni_set=None, kendi_gunu=False):
        b = self.b
        listeler = _listeler(q)

        def satir(a, s=None):
            r = self._satir(a, s)
            return dict(r, Set=min(r["Set"], yeni_set)) if yeni_set else r

        def dengele(siki):
            program.hacim_dengele(listeler, b["seviye"], b["oncelik"], satir, False,
                                  self.kisisel, b["seans"], False, aralik=aralik,
                                  yer_sirasi=lambda gi, kas: self._yer([l for _, l in listeler], gi, kas, siki),
                                  art_arda=self.art_arda)
        # önce kasın kendi günleri (yeni hareket, sonra kası yarım çalıştıran harekete set), açık kalırsa diğer günler
        dengele(True)
        self._yarim(listeler, aralik)
        if not kendi_gunu:
            dengele(False)

    def _yarim(self, listeler, aralik):
        """Kasın kendi günlerinde hacim dengesi açığı kapatamadıysa (günler dolu ya da hareket zaten orada) kası yarım
        çalıştıran harekete set eklenir (ör. hip thrust yapamayana kalça için Bulgarian split squat):
        açığı en büyük kas önce, en az setli hareket önce; haftalık üst sınır, seansta kas başına 11 set, seans süresi
        ve set tavanı aşılmaz."""
        b = self.b
        sinir = denetim.sure_ust(self.kisisel)
        set_ust = denetim.seans_set_ust(self.kisisel, b["seviye"])
        while True:
            seanslar = [denetim.seans_hacmi(liste) for _, liste in listeler]
            haftalik = {k: sum(x[k] for x in seanslar) for k in denetim.KASLAR}
            eksikler = sorted((k for k in denetim.KASLAR if haftalik[k] < aralik[k][0] - 1e-9),
                              key=lambda k: (-(aralik[k][0] - haftalik[k]), denetim.KASLAR.index(k)))
            aday = None
            for kas in eksikler:
                for gi, (_, liste) in enumerate(listeler):
                    sure = denetim.seans_suresi(liste)
                    for hi, h in enumerate(liste):
                        kayit = denetim.KAS_KATKI.get(h["Hareket"])
                        if not kayit or not 0 < kayit[1].get(kas, 0) < 1 or h["Set"] >= program.EN_FAZLA_SET \
                                or h.get("_bilinmeyen"):
                            continue
                        katki = {m: c for m, c in kayit[1].items() if m in haftalik}
                        if any(haftalik[m] + c > aralik[m][1] + 1e-9 or seanslar[gi][m] + c > denetim.SEANS_UST + 1e-9
                               for m, c in katki.items()):
                            continue
                        if sure + denetim.set_suresi(h) > sinir + 1e-9 or denetim.seans_seti(liste) + 1 > set_ust:
                            continue
                        anahtar = (h["Set"], sure, gi, hi)
                        if aday is None or anahtar < aday:
                            aday = anahtar
                if aday:
                    break
            if not aday:
                return
            listeler[aday[2]][1][aday[3]]["Set"] += 1

    def _eksik_etiketi(self):
        """Hacim dengesi satırının gerekçeleri (izinli olanlardan): çalıştırdığı kas haftalık hedefin altındaysa
        hacim_alt, döngüde hiç çalışmıyorsa frekans (şimdiki programa göre, denetimin hesabıyla)."""
        b, gunler = self.b, self.p["gunler"]
        haftalik = denetim.hacim_hesapla(gunler, b["seans"])[0]
        hedef = denetim.hedef_araligi(b["seviye"], b["seans"], b["oncelik"], self.kisisel, len(gunler), False)
        eksik = {k for k in denetim.KASLAR if haftalik[k] < hedef[k][0] - 1e-9}
        seyrek = {k for k in denetim.KASLAR if denetim._dongu_hacmi(gunler)[1][k] < 1}

        def etiket(h, izinli):
            kaslar = {m for m, c in (_kayit(h) or ("", {}, None))[1].items() if c > 0}
            return [x for x, kume in (("hacim_alt", eksik), ("frekans", seyrek)) if x in izinli and kaslar & kume]
        return etiket

    @staticmethod
    def _dinlenme_etiketi(alan, e, h, gerekce):
        # dinlenme birimi: uzayan dinlenme seansı sınırın üstüne taşırınca kesilen set süre yüzünden
        return ["dinlenme"] if alan == "Dinlenme" else ["sure"] if alan in ("Set", "cikar") else gerekce

    @staticmethod
    def _ekleme_etiketi(alan, e, h, gerekce):
        # uzun pozisyon / temel kalıp eklemesi: eklenen satır birimin ölçütü, ona yer açmak için kesilen set ya da
        # çıkarılan satır seans sınırı yüzünden (eklenen hareketin kaynağı kesintiye yazılmasın)
        return ["sure"] if alan in ("Set", "cikar") else gerekce

    def _degistir(self, h, ad):
        h["Hareket"] = h["Ad"] = ad
        h["Bölge"] = self._bolge(ad)

    # birimler
    def calistir(self):
        b = self.b
        hedef = b["hedef"]
        if not self.gecti("dinlenme"):
            for gi in range(len(self.p["gunler"])):
                def dinlenme(q, gi=gi):
                    degisti = False
                    for h in q["gunler"][gi]["hareketler"]:
                        k, sn = _kayit(h), denetim._sn(h["Dinlenme"])
                        if not k or sn is None:
                            continue
                        if k[0] == "cok" and sn < 120:
                            h["Dinlenme"], degisti = program.DINLENME[hedef]["yardimci"], True
                        elif sn < 60:
                            h["Dinlenme"], degisti = program.DINLENME[hedef]["izole"], True
                    if not degisti:
                        return False
                    self._tasma(q)          # uzayan dinlenme seansı sınırın üstüne taşırsa set kesilir
                self._dene_telafili(dinlenme, ["dinlenme"], ana_etiketi=self._dinlenme_etiketi)
        if b["seviye"] == 1 and not self.gecti("baslangic"):
            def tukenis(q):
                for g in q["gunler"]:
                    for h in g["hareketler"]:
                        k = _kayit(h)
                        if k and h["Tekrar"] == "tükenişe kadar":
                            h["Tekrar"] = program.TEKRAR_BASLANGIC["yardimci" if k[0] == "cok" else "izole"]
            self.dene(tukenis, ["baslangic"])
        if not self.gecti("toparlanma"):
            self._toparlanma()
        if not all(self.gecti(o) for o in ("hacim_ust", "seans_hacmi", "sure")):
            self._dene_telafili(self._tasma, ["hacim_ust", "seans_hacmi", "sure"])
        for kas in denetim.UZUN_ZORUNLU:
            if not any(h["Hareket"] in denetim.UZUN_POZISYON[kas] for g in self.p["gunler"] for h in g["hareketler"]):
                self._uzun(kas)
        if self.ekleme and not self.gecti("temel"):
            self._temel()
        # önce sitenin alt hedefleri, sonra kişinin kendi haftalık hacmi
        if self.ekleme and not all(self.gecti(o) for o in ("hacim_alt", "frekans")):
            eksik = self._eksik_etiketi()
            self.dene(lambda q: self._denge(q, self.site), ["hacim_alt", "frekans"],
                      satir_etiketi=lambda alan, e, h, g: eksik(h or e, g) or [x for x in g if x == "hacim_alt"] or g[:1])
        self._hacim_koru()
        if not self.gecti("oncelik"):
            for bolge in b["oncelik"]:
                self._oncelik(bolge)
        if not self.gecti("siralama"):
            for gi in range(len(self.p["gunler"])):
                self.dene(lambda q, gi=gi: self._sirala(q["gunler"][gi]["hareketler"]), ["siralama"])

    def _hacim_koru(self):
        hacim = denetim._dongu_hacmi(self.p["gunler"])[0]
        if self.ekleme and self.koru and any(hacim[k] < self.aralik[k][0] - 1e-9 for k in denetim.KASLAR):
            self.dene(lambda q: self._denge(q, self.aralik), ["hacim_koru"])

    # teşhisin hedefli birimleri (teshis.py): yalnız nedeni gideren değişiklik
    def set_ekle(self, kas, hedefler=()):
        """Kasa haftada yaklaşık 2 set (döngüde en az 1): önce mevcut hareketlere, sonra yeni hareketle; süre doluysa
        hedefinin üstündeki kastan aktarılır. Başka bir kas sitenin alt hedefinin (zaten altındaysa bugünkü hacminin)
        altına inmez. Kasın (ya da komşu kasın) günü doluysa alakasız güne eklenmez (İtiş'e kalça hareketi girmez).
        hedefler: aynı teşhisin bütün kasları; biri için set eklenirken diğerinin seti alınmaz."""
        n = len(self.p["gunler"])
        hacim = denetim._dongu_hacmi(self.p["gunler"])[0]
        ek = max(1, math.floor(2 * n / self.b["seans"] + 1e-9))
        aralik = {k: (hacim[k] if k in hedefler else min(a, hacim[k]), u) for k, (a, u) in self.site.items()}
        aralik[kas] = (min(hacim[kas] + ek, self.site[kas][1]), self.site[kas][1])

        def basari(q):
            sonra = denetim._dongu_hacmi(q["gunler"])[0]
            return sonra[kas] > hacim[kas] + 1e-9 and all(
                sonra[k] >= aralik[k][0] - 1e-9 for k in denetim.KASLAR if k != kas)

        def etiket(alan, e, h, gerekce):
            return ["teshis"] if alan == "ekle" or alan == "Set" and h["Set"] > e["Set"] else ["sure"]
        self.dene(lambda q: self._denge(q, aralik, ek, kendi_gunu=True), ["teshis"], basari, etiket)

    def yigilma(self, kaslar):
        """Yalnız bu kasların haftalık üst sınırı ya da seansta 11 seti aşan setleri kesilir; kesilenler yer varsa başka
        güne geçer (kasın bugünkü hacminin %90'ı, en çok üst sınır kadar). Seans süresine bakılmaz; başka bir kasın
        hedefi bozuluyorsa o da tamamlanır, bozulmuyorsa diğer kaslara hareket eklenmez."""
        b = self.b
        hacim = denetim._dongu_hacmi(self.p["gunler"])[0]
        sinirsiz = {"seans_dk": 10 ** 6, "seans_set": 10 ** 6}
        ust = {k: (0, self.site[k][1] if k in kaslar else 10 ** 6) for k in denetim.KASLAR}
        koru = {k: (math.floor(.9 * min(hacim[k], u)) if k in kaslar else min(hacim[k], a), u)
                for k, (a, u) in self.site.items()}
        yalniz = {k: (a if k in kaslar else 0, u) for k, (a, u) in koru.items()}

        def fazla(q):
            h, _, en, _ = denetim._dongu_hacmi(q["gunler"])
            return sum(max(0, h[k] - self.site[k][1]) + max(0, en[k] - denetim.SEANS_UST) for k in kaslar)

        def kes(q, tasi):
            program.tasma_duzelt(_listeler(q), b["seviye"], b["oncelik"], sinirsiz, b["seans"], False, b["hedef"],
                                 aralik=ust, supersetler=False)
            if tasi:
                self._denge(q, tasi)

        def etiket(alan, e, h, gerekce):
            return ["hacim_koru"] if alan == "ekle" or alan == "Set" and h["Set"] > e["Set"] else ["teshis"]
        once = fazla(self.p)
        for tasi in (yalniz, koru, None) if self.ekleme else (None,):
            if self.dene(lambda q: kes(q, tasi), ["teshis"], lambda q: fazla(q) < once - 1e-9, etiket):
                return

    def tekrar_dalgala(self, hareket):
        """Hareketin tekrar aralığı değişir: döngüde iki günde yapılıyorsa bir gün 4-6, bir gün 8-12; tek günde
        yapılıyorsa ağır olmayan aralık 4-6'ya, ağır olan 8-12'ye (birkaç haftalık blok)."""
        def degistir(q):
            satirlar = [h for g in q["gunler"] for h in g["hareketler"]
                        if h["Hareket"] == hareket and not h.get("_bilinmeyen")]
            if not satirlar:
                return False
            if len(satirlar) == 1:
                m = _TEKRAR.fullmatch(satirlar[0]["Tekrar"])
                agir = bool(m) and int(m.group(2) or m.group(1)) <= 6
                satirlar[0]["Tekrar"] = DALGA[1] if agir else DALGA[0]
            else:
                satirlar[0]["Tekrar"], satirlar[1]["Tekrar"] = DALGA
        self.dene(degistir, ["teshis"])

    def _cakismalar(self, q):
        n = len(q["gunler"])
        if n < 2 or not self.art_arda:
            return []
        agir = [denetim._agir_kaliplar(g["hareketler"]) for g in q["gunler"]]
        return [(i, (i + 1) % n, k) for i in range(n if n > 2 else 1) for k in sorted(agir[i] & agir[(i + 1) % n])]

    def _toparlanma(self):
        n = len(self.p["gunler"])
        if self.art_arda and n > 2 and self._cakismalar(self.p):
            agir = [denetim._agir_kaliplar(g["hareketler"]) for g in self.p["gunler"]]
            en = None
            for perm in itertools.permutations(range(1, n)):
                s = (0,) + perm
                if any(agir[s[i]] & agir[s[(i + 1) % n]] for i in range(n)):
                    continue
                ters = sum(s[i] > s[j] for i in range(n) for j in range(i + 1, n))
                if en is None or ters < en[0]:
                    en = (ters, s)
            if en:
                def sirala(q, s=en[1]):
                    q["gunler"] = [q["gunler"][i] for i in s]
                self.dene(sirala, ["toparlanma"])
        denenen = set()
        while True:
            kalan = [c for c in self._cakismalar(self.p)
                     if (self.p["gunler"][c[0]]["_gun"], self.p["gunler"][c[1]]["_gun"], c[2]) not in denenen]
            if not kalan:
                break
            i, j, k = kalan[0]
            ai, aj = (self.p["gunler"][i]["_gun"], self.p["gunler"][j]["_gun"])
            denenen.add((ai, aj, k))
            setler = [sum(h["Set"] for h in self.p["gunler"][x]["hareketler"] if _agir(h, k)) for x in (i, j)]
            gi = i if setler[0] < setler[1] else j

            def basari(q, ai=ai, aj=aj, k=k):
                yer = {g["_gun"]: g for g in q["gunler"]}
                return k not in denetim._agir_kaliplar(yer[ai]["hareketler"]) & denetim._agir_kaliplar(
                    yer[aj]["hareketler"])
            for c in (0, 1):
                if self.dene(lambda q, c=c: self._hafif(q["gunler"][gi]["hareketler"], k, c), ["toparlanma"], basari):
                    break
        # deadlift birden çok günde: ilki kalır, diğerleri RDL (komşuda ağır menteşe varsa back extension)
        gunler_dl = [gi for gi, g in enumerate(self.p["gunler"]) if any(h["Hareket"] == "Deadlift" for h in g["hareketler"])]
        if len(gunler_dl) > 1 and len(gunler_dl) * self.b["seans"] / n > 1 + 1e-9:
            for gi in gunler_dl[1:]:
                self.dene(lambda q, gi=gi: self._deadlift(q, gi), ["toparlanma"])

    def _hafif(self, liste, kalip, c):
        degisti = False
        for h in liste:
            if not _agir(h, kalip) or h.get("_kilit"):
                continue
            adlar = {x["Hareket"] for x in liste}
            secenek = [a for a in AGIR_HAFIF.get(h["Hareket"], []) if a not in self.kac_ad and a not in adlar]
            if secenek:
                self._degistir(h, secenek[min(c, len(secenek) - 1)])
                degisti = True
        return None if degisti else False

    def _deadlift(self, q, gi):
        liste = q["gunler"][gi]["hareketler"]
        adlar = [[h["Hareket"] for h in g["hareketler"]] for g in q["gunler"]]
        degisti = False
        for h in liste:
            if h["Hareket"] != "Deadlift" or h.get("_kilit"):
                continue
            mevcut = {x["Hareket"] for x in liste}
            for ad in ("Romanian deadlift", "Back extension"):
                if ad in self.kac_ad or ad in mevcut or (
                        ad == "Romanian deadlift" and program._komsu_agir(adlar, gi, ad, self.art_arda)):
                    continue
                self._degistir(h, ad)
                degisti = True
                break
        return None if degisti else False

    def _uzun(self, kas):
        kural, seviye = UZUN_EK[kas], self.b["seviye"]

        def basari(q):
            return any(h["Hareket"] in denetim.UZUN_POZISYON[kas] for g in q["gunler"] for h in g["hareketler"])
        hedef = program.gorunen_ad(kural["hedef"], seviye)
        if hedef not in self.kac_ad:
            for gi, g in enumerate(self.p["gunler"]):
                if any(h["Hareket"] == hedef for h in g["hareketler"]):
                    continue
                hi = next((hi for hi, h in enumerate(g["hareketler"])
                           if h["Hareket"] in kural["kaynak"] and not h.get("_kilit") and not h.get("_bilinmeyen")), None)
                if hi is not None:
                    def cevir(q, gi=gi, hi=hi):
                        self._degistir(q["gunler"][gi]["hareketler"][hi], hedef)
                    if self.dene(cevir, ["uzun_pozisyon"], basari):
                        return
                    break
        for a in kural["ek"] if self.ekleme else []:
            if a in self.b["kacinilan"] or (a == "rdl" and seviye == 1):
                continue

            def ekle(q, a=a):
                if not self._ekle(q, a, kas, sinirsiz=True):
                    return False
                self._tasma(q)
            if self._dene_telafili(ekle, ["uzun_pozisyon"], basari, self._ekleme_etiketi):
                return

    def _temel(self):
        seviye = self.b["seviye"]
        for k in denetim.KALIPLAR:
            if k == "kalca_mentese" and seviye == 1:
                continue

            def var(q, k=k):
                return any((_kayit(h) or ("", {}, None))[2] == k for g in q["gunler"] for h in g["hareketler"])
            if var(self.p):
                continue
            a = program._yerine(TEMEL_EK[k], set(self.b["kacinilan"]), [])
            if not a or denetim.KAS_KATKI.get(program.gorunen_ad(a, seviye), ("", {}, None))[2] != k:
                continue

            def ekle(q, a=a, k=k):
                if not self._ekle(q, a, TEMEL_KAS[k], sinirsiz=True):
                    return False
                self._tasma(q)
            self._dene_telafili(ekle, ["temel"], var, self._ekleme_etiketi)

    @staticmethod
    def _dogrudan(h, bolge):
        k = _kayit(h)
        return bool(k) and any(k[1].get(m, 0) >= 1 for m in denetim.BOLGE_KAS.get(bolge, []))

    def _basta(self, q, bolge):
        return any(self._dogrudan(h, bolge) for g in q["gunler"] for h in g["hareketler"][:2])

    def _oncelik(self, bolge):
        if self._basta(self.p, bolge):
            return
        adaylar = [(sum("⭐" in h["Bölge"] for h in g["hareketler"][:2]), gi) for gi, g in enumerate(self.p["gunler"])
                   if any(self._dogrudan(h, bolge) for h in g["hareketler"])]
        if not adaylar:
            return
        _, gi = min(adaylar)

        def tasi(q):
            liste = q["gunler"][gi]["hareketler"]
            hi = next(i for i, h in enumerate(liste) if self._dogrudan(h, bolge))
            h = liste.pop(hi)
            ilk = _kayit(liste[0]) if liste else None
            liste.insert(0 if _kayit(h)[0] == "cok" or not ilk or ilk[0] != "cok" else 1, h)
        self.dene(tasi, ["oncelik"], lambda q: self._basta(q, bolge))

    @staticmethod
    def _sirala(liste):
        j = next((i for i, h in enumerate(liste) if (_kayit(h) or ("",))[0] == "tek" and "⭐" not in h["Bölge"]), None)
        if j is None:
            return False
        kuyruk = liste[j:]
        cok = [h for h in kuyruk if (_kayit(h) or ("",))[0] == "cok"]
        liste[j:] = cok + [h for h in kuyruk if (_kayit(h) or ("",))[0] != "cok"]

    # değişiklik listesi
    def _gerekce(self, anahtarlar, once):
        etiket = []
        for a in anahtarlar:
            for e in self.dokunan.get(a, []):
                if e not in etiket:
                    etiket.append(e)
        detay = {o["id"]: o["detay"] for o in once["olcutler"]}
        sonuc = []
        for e in sorted(etiket, key=_OLCUT_SIRA.index):
            if e == "teshis":
                sonuc.append(copy.deepcopy(self.teshis))
            elif e == "hacim_koru":
                sonuc.append({"olcut": e, "ad": HACIM_KORU[0], "detay": "", "kaynak": list(HACIM_KORU[1])})
            elif e == "sure":
                sonuc.append({"olcut": e, "ad": _OLCUT[e][0], "kaynak": [],
                              "detay": f"senin seans sınırın: {denetim.sure_ust(self.kisisel):g} dk, "
                                       f"{denetim.seans_set_ust(self.kisisel, self.b['seviye'])} set"})
            else:
                sonuc.append({"olcut": e, "ad": _OLCUT[e][0], "detay": detay[e], "kaynak": list(_OLCUT[e][1])})
        return sonuc

    def degisiklikler(self, prog, once):
        ds = []

        def yeni(**k):
            d = dict(id=None, tur=None, gun=None, gun_ad=None, satir=None, hareket=None, eski=None, yeni=None,
                     bolge=None, anahtar=None, onceki=None, sira=None, gerekce=None)
            d.update(k)
            ds.append(d)
        og = {g["_gun"]: g for g in prog["gunler"]}
        sira = [g["_gun"] for g in self.p["gunler"]]
        if sira != [g["_gun"] for g in prog["gunler"]]:
            yeni(tur="gun_sirasi", eski=[g["gun"] for g in prog["gunler"]], yeni=[og[i]["gun"] for i in sira],
                 sira=sira, gerekce=self._gerekce(["gun_sirasi"], once))
        son = {g["_gun"]: g for g in self.p["gunler"]}
        for g in prog["gunler"]:
            d, ad = g["_gun"], g["gun"]
            orj = {h["_id"]: h for h in g["hareketler"]}
            f = son[d]["hareketler"]
            fid = [h["_id"] for h in f]
            for i, h in enumerate(f):
                e = orj.get(h["_id"])
                if e is None:
                    yeni(tur="ekle", gun=d, gun_ad=ad, satir=h["_id"], hareket=h["Ad"], yeni=copy.deepcopy(h),
                         anahtar=h.get("_anahtar"), onceki=fid[i - 1] if i else None,
                         gerekce=self._gerekce([(h["_id"], a) for a in ("ekle", "Hareket", "Set", "Tekrar", "Dinlenme")],
                                               once))
                    continue
                if e["Hareket"] != h["Hareket"]:
                    yeni(tur="degistir", gun=d, gun_ad=ad, satir=h["_id"], hareket=e["Ad"], eski=e["Ad"], yeni=h["Ad"],
                         bolge=h["Bölge"], gerekce=self._gerekce([(h["_id"], "Hareket")], once))
                for alan, tur in _ALANLAR:
                    if e[alan] != h[alan]:
                        yeni(tur=tur, gun=d, gun_ad=ad, satir=h["_id"], hareket=e["Ad"], eski=e[alan], yeni=h[alan],
                             gerekce=self._gerekce([(h["_id"], alan)], once))
            for h in g["hareketler"]:
                if h["_id"] not in fid:
                    yeni(tur="cikar", gun=d, gun_ad=ad, satir=h["_id"], hareket=h["Ad"], eski=h["Set"],
                         gerekce=self._gerekce([(h["_id"], "cikar")], once))
            dogal = [h["_id"] for h in g["hareketler"] if h["_id"] in fid]
            for i, h in enumerate(f):
                if h["_id"] not in orj:
                    dogal.insert(dogal.index(fid[i - 1]) + 1 if i else 0, h["_id"])
            if dogal != fid:
                adi = {h["_id"]: h["Ad"] for h in f}
                yeni(tur="sira", gun=d, gun_ad=ad, eski=[adi[i] for i in dogal], yeni=[h["Ad"] for h in f], sira=fid,
                     gerekce=self._gerekce([(d, "sira")], once))
        for n, d in enumerate(ds, 1):
            d["id"] = f"d{n}"
        return ds


def _taninan(prog):
    return any(not h.get("_bilinmeyen") for g in prog["gunler"] for h in g["hareketler"])


def hedefli(prog, bilgi, tur, gerekce, kaslar=(), satirlar=(), set_ekleme=True):
    """Teşhisin bulduğu nedene yönelik değişiklikler (teshis.py). tur: "az" (kaslara haftada +2 set), "cok" (üst sınırı
    aşan ya da tek seansa yığılan setler azalır, başka güne geçer), "tekrar" (satirlar: tekrar aralığı değişecek hareketler).
    Önce geçen bir ölçüt düşecekse değişiklik çıkmaz. Dönüş: degisiklikler, program."""
    once = denetle(prog, bilgi)
    z = _Duzeltici(prog, bilgi, set_ekleme, gerekce)
    if _taninan(prog):
        if tur == "az" and set_ekleme:
            for kas in kaslar:
                z.set_ekle(kas, kaslar)
        elif tur == "cok":
            z.yigilma(kaslar)
        elif tur == "tekrar":
            for ad in satirlar:
                z.tekrar_dalgala(ad)
    return {"degisiklikler": z.degisiklikler(prog, once), "program": z.p}


def duzelt(prog, bilgi, set_ekleme=True):
    """Programı hareketlerini koruyarak düzeltir. Dönüş: once / sonra (denetim), degisiklikler (her biri gerekçesiyle;
    hepsi uygulanınca "program" çıkar), program, duzeltilemedi (sonra da geçmeyen ölçütler). Girdi değişmez.
    set_ekleme=False: yalnız azaltan, değiştiren ve sıralayan adımlar (kişi set kaldıracak durumda değilse)."""
    once = denetle(prog, bilgi)
    z = _Duzeltici(prog, bilgi, set_ekleme)
    if _taninan(prog):
        z.calistir()
    sonra = denetle(z.p, bilgi)
    return {"once": once, "sonra": sonra, "degisiklikler": z.degisiklikler(prog, once), "program": z.p,
            "duzeltilemedi": [o["id"] for o in sonra["olcutler"] if not o["gecti"]]}


_ALAN = {"set": "Set", "tekrar": "Tekrar", "dinlenme": "Dinlenme"}


def uygula(prog, degisiklikler, secilen):
    """Seçilen değişiklikleri özgün programa uygular. Çıkarılması reddedilen satır, seçilen sıralamada özgün
    öncülünün arkasına; eklenen satır önündeki satırın arkasına (o da yoksa onun önündekinin, sonunda günün başına)."""
    sec = set(secilen)
    p = copy.deepcopy(prog)
    gunler = {g["_gun"]: g for g in p["gunler"]}
    ozgun = {g["_gun"]: [h["_id"] for h in g["hareketler"]] for g in prog["gunler"]}
    satirlar = {h["_id"]: h for g in p["gunler"] for h in g["hareketler"]}
    ekle_onceki = {d.get("satir"): d.get("onceki") for d in degisiklikler if d.get("tur") == "ekle"}
    gun_sirasi = None
    for d in degisiklikler:
        if d.get("id") not in sec:
            continue
        tur = d.get("tur")
        if tur == "gun_sirasi":
            gun_sirasi = d.get("sira")
            continue
        g = gunler.get(d.get("gun"))
        if g is None:
            continue
        liste = g["hareketler"]
        if tur in _ALAN:
            if d.get("satir") in satirlar:
                satirlar[d["satir"]][_ALAN[tur]] = d["yeni"]
        elif tur == "degistir":
            h = satirlar.get(d.get("satir"))
            if h is not None:
                h["Hareket"] = h["Ad"] = d["yeni"]
                if d.get("bolge") is not None:
                    h["Bölge"] = d["bolge"]
        elif tur == "ekle":
            yeni = copy.deepcopy(d["yeni"])
            ids = [x["_id"] for x in liste]
            onceki = d.get("onceki")
            while onceki is not None and onceki not in ids:
                onceki = ekle_onceki.get(onceki)
            liste.insert(ids.index(onceki) + 1 if onceki is not None else 0, yeni)
            satirlar[yeni["_id"]] = yeni
        elif tur == "cikar":
            g["hareketler"] = [x for x in liste if x["_id"] != d.get("satir")]
        elif tur == "sira":
            istenen = d.get("sira") or []
            mevcut = {x["_id"]: x for x in liste}
            yeni_liste = [mevcut[i] for i in istenen if i in mevcut]
            oz = ozgun.get(d.get("gun"), [])
            for x in liste:
                if x["_id"] in istenen:
                    continue
                yer = 0
                k = oz.index(x["_id"]) if x["_id"] in oz else 0
                for j in range(k - 1, -1, -1):
                    ids = [y["_id"] for y in yeni_liste]
                    if oz[j] in ids:
                        yer = ids.index(oz[j]) + 1
                        break
                yeni_liste.insert(yer, x)
            g["hareketler"] = yeni_liste
    if gun_sirasi:
        p["gunler"] = [gunler[i] for i in gun_sirasi if i in gunler] + \
                      [g for i, g in gunler.items() if i not in gun_sirasi]
    return p
