"""Program kalite denetimi: üretilen haftalık programı hakemli araştırmalardan türetilen ölçütlerle sınar.

Denetçi program üreticisinden bağımsızdır: hareketleri adlarıyla tanır ve her hareketin hangi kası
ne kadar çalıştırdığını kendi tablosundan okur. Böylece program kodu değişse de ölçüt değişmez.

Set sayımı "fraksiyonel" yöntemle yapılır (Pelland ve ark. 2026): bir hareket kası doğrudan
çalıştırıyorsa 1 set, yardımcı olarak çalıştırıyorsa 0,5 set sayılır.
"""
import math
import re

KASLAR = ["göğüs", "sırt", "omuz", "pazu", "arka kol", "ön bacak", "arka bacak", "kalça", "baldır", "karın"]
ANA_KASLAR = KASLAR[:8]
BOLGE_KAS = {"göğüs": ["göğüs"], "sırt": ["sırt"], "omuz": ["omuz"], "kol": ["pazu", "arka kol"],
             "bacak": ["ön bacak", "arka bacak"], "kalça": ["kalça"], "karın": ["karın"], "baldır": ["baldır"]}

# ad: (tür, {kas: katkı}, hareket kalıbı)   tür: cok = çok eklemli, tek = tek eklemli
# kalıp: squat / itis_yatay / itis_dikey / cekis / kalca_mentese  (yoksa None)
_K = lambda tur, kalip=None, **kas: (tur, {k.replace("_", " "): v for k, v in kas.items()}, kalip)
KAS_KATKI = {
    # göğüs
    "Bench press": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Makinede göğüs press": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Incline bench press": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Incline dumbbell press": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Dumbbell bench press": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Paralel bar dips": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Destekli dips (makine)": _K("cok", "itis_yatay", göğüs=1, arka_kol=.5, omuz=.5),
    "Fly (makine veya kablo)": _K("tek", göğüs=1),
    "Dumbbell fly": _K("tek", göğüs=1),
    "Makinede fly": _K("tek", göğüs=1),
    "Pec deck (makinede fly)": _K("tek", göğüs=1),
    "Dar tutuş bench press": _K("cok", "itis_yatay", arka_kol=1, göğüs=.5, omuz=.5),
    # omuz
    "Military press (ayakta barbell)": _K("cok", "itis_dikey", omuz=1, arka_kol=.5),
    "Smith machine shoulder press": _K("cok", "itis_dikey", omuz=1, arka_kol=.5),
    "Makinede omuz press": _K("cok", "itis_dikey", omuz=1, arka_kol=.5),
    "Oturarak dumbbell omuz press": _K("cok", "itis_dikey", omuz=1, arka_kol=.5),
    "Lateral raise": _K("tek", omuz=1),
    "Arka omuz fly (reverse fly)": _K("tek", omuz=1),
    "Ters pec deck (arka omuz)": _K("tek", omuz=1),
    # sırt
    "Deadlift": _K("cok", "kalca_mentese", kalça=1, arka_bacak=.5, sırt=.5),
    "Back extension": _K("cok", "kalca_mentese", kalça=.5, arka_bacak=.5),
    "Barfiks (chin-up)": _K("cok", "cekis", sırt=1, pazu=.5),
    "Lat pulldown": _K("cok", "cekis", sırt=1, pazu=.5),
    "Close grip lat pulldown": _K("cok", "cekis", sırt=1, pazu=.5),
    "Row": _K("cok", "cekis", sırt=1, pazu=.5),
    "Barbell row": _K("cok", "cekis", sırt=1, pazu=.5),
    "Oturarak kablo row": _K("cok", "cekis", sırt=1, pazu=.5),
    "Tek kol dumbbell row": _K("cok", "cekis", sırt=1, pazu=.5),
    "Dumbbell pullover": _K("tek", sırt=1, göğüs=.5),
    # kol
    "Barbell curl": _K("tek", pazu=1),
    "Dumbbell curl": _K("tek", pazu=1),
    "Incline dumbbell curl": _K("tek", pazu=1),
    "Preacher curl": _K("tek", pazu=1),
    "Hammer curl": _K("tek", pazu=1),
    "Wrist curl": _K("tek", ön_kol=1),
    "Skull crusher": _K("tek", arka_kol=1),
    "Kablo overhead triceps extension": _K("tek", arka_kol=1),
    "Overhead triceps extension": _K("tek", arka_kol=1),
    "Triceps pushdown": _K("tek", arka_kol=1),
    # bacak ve kalça
    "Squat": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Goblet squat": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Hack squat": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Leg press": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Bulgarian split squat": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Walking lunge": _K("cok", "squat", ön_bacak=1, kalça=.5),
    "Leg extension": _K("tek", ön_bacak=1),
    "Romanian deadlift": _K("cok", "kalca_mentese", arka_bacak=1, kalça=.5),
    "Dumbbell romanian deadlift": _K("cok", "kalca_mentese", arka_bacak=1, kalça=.5),
    "Leg curl": _K("tek", arka_bacak=1),
    "Oturarak leg curl": _K("tek", arka_bacak=1),
    "Yatarak leg curl": _K("tek", arka_bacak=1),
    "Hip thrust": _K("cok", kalça=1),
    "Glute bridge": _K("cok", kalça=1),
    "Hip adductor": _K("tek", iç_bacak=1),
    "Calf raise": _K("tek", baldır=1),
    "Ayakta calf raise": _K("tek", baldır=1),
    "Oturarak calf raise": _K("tek", baldır=1),
    # gövde
    "Sehpada karın (crunch)": _K("tek", karın=1),
    "Asılı bacak kaldırma": _K("tek", karın=1),
    "Yerde bacak kaldırma": _K("tek", karın=1),
    "Boyun egzersizi": _K("tek", boyun=1),
}

# Uzun kas boyunda yüklenen hareketler (Maeo 2021, Maeo 2023, Kinoshita 2023)
UZUN_POZISYON = {
    "arka kol": ["Overhead triceps extension", "Kablo overhead triceps extension"],
    "arka bacak": ["Oturarak leg curl", "Romanian deadlift", "Dumbbell romanian deadlift"],
    "baldır": ["Ayakta calf raise"],
}
# Uzun pozisyon ölçütüne giren kaslar. Arka kolda overhead extension önerilir ama zorunlu değil (rapor notu, Maeo 2023)
UZUN_ZORUNLU = ("arka bacak", "baldır")
# Ağır kalıplar ve bu kalıpta ağır sayılmayan makine ya da hafif sürümler (toparlanma ölçütü)
AGIR_KALIPLAR = ("squat", "kalca_mentese", "itis_yatay")
AGIR_DISI = {"Leg press", "Hack squat", "Makinede göğüs press", "Back extension", "Goblet squat", "Walking lunge",
             "Bulgarian split squat", "Destekli dips (makine)"}
KALIPLAR = {"squat": "squat kalıbı", "itis_yatay": "yatay itiş", "itis_dikey": "dikey itiş",
            "cekis": "çekiş", "kalca_mentese": "kalça menteşesi"}

HEDEF_HACIM = {1: (6, 16), 2: (10, 20), 3: (12, 20)}   # kas başına haftalık fraksiyonel set
# Seans kısıtı: seans başına en fazla 17 çalışma seti (SEANS_SET_UST) ve 80 dakikayla, haftalık seans sayısına
# göre bütün kasların aynı anda ulaşabileceği en yüksek alt hedef, öncelikli bölgenin ek seti ve karın hedefi.
# Değerler 900 kullanıcılık simülasyonda her seviye ve öncelik birleşimi denenerek bulundu. Haftada 5 setin altı
# da kas büyütüyor, yalnızca daha az (Schoenfeld 2017); gün eklendikçe hedef yükselir.
GUN_KISITI = {2: 3, 3: 5, 4: 7, 5: 8, 6: 10}
KARIN_ALT = {2: 3, 3: 4, 4: 3, 5: 4, 6: 5}
ZAYIF_EK = {2: 2, 3: 2, 4: 2, 5: 2, 6: 3}   # öncelikli bölgede seviye hedefinin üstüne en az bu kadar set
ZAYIF_UST = 24
SEANS_UST = 11          # Remmert ve ark. 2025: seans başına ~11 fraksiyonel set sonrası getiri azalıyor
SURE_UST = 80           # dakika (pratik sınır)
SEANS_SET_UST = 17      # bir seansta en fazla çalışma seti (pratik sınır: kaliteyi düşüren uzun seans olmasın)
# Yeni başlayanın tüm vücut antrenmanında beş bölgenin makine hareketi 3 set (Krieger 2009); kol, baldır ve karınla
# birlikte 17 sete sığmıyor. Kişi kendi sınırını seçmediyse yeni başlayanda sınır 22 (pratik sınır, yaklaşık 65 dk;
# 3 günde kalça yalnız leg press'ten yarım set aldığı için leg press 4. seti alabilsin).
BASLANGIC_SEANS_SET_UST = 22
KORUMA_ALT = 3          # öncelik seçilince öncelikli olmayan kasta haftalık koruma hacmi (en az bu kadar set)
SEANS_SET_SECENEKLERI = (12, 14, 16, 18, 20)   # kişinin seçebileceği "bir antrenmanda en fazla set"
DONGU_GUN = 3           # İtiş, Çekiş, Bacak (tüm vücut programında döngü tek gün)

OLCUTLER = [
    ("hacim_alt", "Her kas haftalık hedef sete ulaşıyor", ["schoenfeld2017_hacim", "pelland2026"]),
    ("hacim_ust", "Haftalık set üst sınırı aşılmıyor (20, öncelikli bölgede 24 ya da senin tavanın)",
     ["baz2022_hacim", "scarpelli2022"]),
    ("frekans", "Her kas her döngüde doğrudan çalışıyor (tüm vücutta her seans, İtiş-Çekiş-Bacak'ta üç günde bir)",
     ["acsm2009", "ramos_campo2024", "pelland2026"]),
    ("seans_hacmi", "Bir seansta bir kasa en fazla 11 set", ["remmert2026"]),
    ("uzun_pozisyon", "Arka bacak ve baldırda uzun pozisyon hareketi var", ["maeo2021", "kinoshita2023"]),
    ("siralama", "Ağır çok eklemli hareketler seansın başında, tek eklemliler ve küçük kaslar sonra",
     ["simao2012", "nunes2021"]),
    ("toparlanma", "Aynı ağır kalıp (squat, kalça menteşesi, yatay itiş) art arda iki günde yüklenmiyor; ağır deadlift "
                   "haftada en fazla bir kez", ["morannavarro2017", "belcher2019", "grgic2018"]),
    ("dinlenme", "Çok eklemlilerde en az 2 dk, tüm hareketlerde en az 60 sn dinlenme",
     ["schoenfeld2016_dinlenme", "singer2024"]),
    ("oncelik", "Öncelikli bölge fazladan set alıyor ve seansın başında; diğer bölgeler ondan fazla set almıyor", ["simao2012", "pelland2026"]),
    ("temel", "Beş temel hareket kalıbı haftada en az bir kez (yeni başlayanda kalça menteşesi orta seviyede gelir)",
     ["acsm2009"]),
    ("sure", "Seans seçtiğin süreyi (seçmediysen 80 dakika) ve set tavanını (seçmediysen 17, yeni başlayanda 22; pratik "
             "sınır) aşmıyor", []),
    ("deload", "Deload haftası olan bir mezosiklus planı var", ["bell2023", "rogerson2024"]),
    ("baslangic", "Başlangıçta haftada en fazla 3 seans, tükenişe gitme yok", ["acsm2009", "refalo2023"]),
]


def yuvarla(x, adim=1):
    return math.floor(x / adim + 0.5) * adim


def _sn(metin):
    """'2-3 dk' -> 120 (aralığın alt ucu, saniye); '90 sn' -> 90; '–' -> None"""
    sayilar = [float(s.replace(",", ".")) for s in re.findall(r"\d+(?:[.,]\d+)?", str(metin))]
    if not sayilar:
        return None
    return sayilar[0] * (60 if "dk" in str(metin) else 1)


def _orta_sn(metin):
    sayilar = [float(s.replace(",", ".")) for s in re.findall(r"\d+(?:[.,]\d+)?", str(metin))]
    if not sayilar:
        return 0
    return sum(sayilar) / len(sayilar) * (60 if "dk" in str(metin) else 1)


def sure_ust(kisisel=None):
    """Kullanıcının seçtiği seans süresi; seçmediyse 80 dakika."""
    return (kisisel or {}).get("seans_dk") or SURE_UST


def seans_set_ust(kisisel=None, seviye=None):
    """Kullanıcının seçtiği seans başına en fazla set; seçmediyse yeni başlayanda BASLANGIC_SEANS_SET_UST, diğer
    seviyelerde SEANS_SET_UST."""
    return (kisisel or {}).get("seans_set") or (BASLANGIC_SEANS_SET_UST if seviye == 1 else SEANS_SET_UST)


def hedef_araligi(seviye, gun_sayisi, zayif_bolgeler=(), kisisel=None, dongu_gun=DONGU_GUN, koruma=False):
    """Kas başına (alt, üst) haftalık fraksiyonel set hedefi.

    kisisel: {"set_tavani": kas başına haftalık en fazla set, "seans_dk": seans süresi}. Hacme verilen yanıt kişiden
    kişiye değişiyor ve kişinin kendi geçmiş hacmine göre ayarlanan program standart programdan daha çok büyütüyor
    (Hammarström 2020, Scarpelli 2022): kullanıcının söylediği tavan üst sınır olur. Kısa seansta alt hedef
    süreyle orantılı küçülür; kişinin seçtiği seans set tavanı (seans_set) seviyenin varsayılan tavanının altındaysa
    aynı biçimde.
    koruma: öncelikli olmayan kaslarda alt hedef en çok KORUMA_ALT olur.
    """
    alt, ust = HEDEF_HACIM[seviye]
    alt = min(alt, GUN_KISITI.get(gun_sayisi, alt))
    karin_alt, zayif_ek_alt = KARIN_ALT.get(gun_sayisi, 5), ZAYIF_EK.get(gun_sayisi, 2)
    karin, zayif_ek = karin_alt, zayif_ek_alt
    k = kisisel or {}
    dk, tavan = k.get("seans_dk"), k.get("set_tavani")
    if dk and dk < SURE_UST:
        alt = min(alt, int(alt * dk / SURE_UST))
        karin = int(karin_alt * dk / SURE_UST)
        zayif_ek = int(zayif_ek_alt * dk / SURE_UST)
    # seçilen seans set tavanı, seviyenin varsayılan tavanına (yeni başlayanda 22, sonra 17) oranla küçültür
    ss, taban = k.get("seans_set"), seans_set_ust(None, seviye)
    if ss and ss < taban:
        alt = min(alt, int(alt * ss / taban))
        karin = int(karin * ss / taban)
        zayif_ek = int(zayif_ek * ss / taban)
    zayif = _kas_listesi(zayif_bolgeler)
    # Her kas her döngüde bir seans çalışır; seansta 11 setten sonrası getiri sağlamadığı için (Remmert 2026)
    # alt hedef, haftalık seans sayısının izin verdiği kadar olabilir.
    sigan = math.floor(SEANS_UST * gun_sayisi / dongu_gun)
    sonuc = {}
    for kas in KASLAR:
        a, u = (karin if kas == "karın" else alt), ust
        if kas in zayif:
            a, u = min(a + zayif_ek, max(sigan, a)), ZAYIF_UST
        elif koruma:
            a = min(a, KORUMA_ALT)
        if tavan:
            u = min(u, tavan)
            a = min(a, max(tavan - 2, 2))
        sonuc[kas] = (a, u)
    return sonuc


def dongu_araligi(seviye, seans, dongu_gun, zayif_bolgeler=(), kisisel=None, koruma=False):
    """Haftalık hedefin bir döngüye (İtiş-Çekiş-Bacak) düşen kısmı: haftada `seans` gün çalışan kişi bir haftada
    seans / dongu_gun döngü tamamlar."""
    oran = dongu_gun / seans
    return {k: (a * oran, u * oran)
            for k, (a, u) in hedef_araligi(seviye, seans, zayif_bolgeler, kisisel, dongu_gun, koruma).items()}


def _kas_listesi(zayif_bolgeler):
    kaslar = []
    for b in zayif_bolgeler or []:
        kaslar += BOLGE_KAS.get(b, [])
    return kaslar


def seans_hacmi(hareketler):
    seans = {k: 0.0 for k in KASLAR}
    for h in hareketler:
        kayit = KAS_KATKI.get(h["Hareket"])
        if kayit is None or h["Bölge"] == "kardiyo":
            continue
        for kas, katki in kayit[1].items():
            if kas in seans:
                seans[kas] += katki * h["Set"]
    return seans


def hacim_hesapla(gunler, seans=None):
    """Kas başına haftalık fraksiyonel set, haftalık sıklık, seans başına en yüksek set ve tanınmayan hareketler.

    gunler bir döngüdür; haftada `seans` gün çalışılıyorsa haftalık değerler döngü değerinin seans / gün katıdır.
    """
    haftalik, gun_sayisi, seans_en, bilinmeyen = _dongu_hacmi(gunler)
    oran = (seans or len(gunler)) / max(len(gunler), 1)
    siklik = {k: round(v * oran, 2) for k, v in gun_sayisi.items()}
    return ({k: v * oran for k, v in haftalik.items()}, {k: int(v) if v == int(v) else v for k, v in siklik.items()},
            seans_en, bilinmeyen)


def _dongu_hacmi(gunler):
    haftalik = {k: 0.0 for k in KASLAR}
    gun_sayisi = {k: 0 for k in KASLAR}
    seans_en = {k: 0.0 for k in KASLAR}
    bilinmeyen = [h["Hareket"] for g in gunler for h in g["hareketler"]
                  if h["Bölge"] != "kardiyo" and h["Hareket"] not in KAS_KATKI]
    for g in gunler:
        seans = seans_hacmi(g["hareketler"])
        for k in KASLAR:
            haftalik[k] += seans[k]
            if seans[k] >= 1:            # en az bir doğrudan set: o gün o kas çalıştı
                gun_sayisi[k] += 1
            seans_en[k] = max(seans_en[k], seans[k])
    return haftalik, gun_sayisi, seans_en, bilinmeyen


def set_suresi(h):
    """Bir çalışma setinin dakikası: dinlenme aralığının ortası + 40 sn set."""
    return (_orta_sn(h["Dinlenme"]) + 40) / 60


def seans_seti(hareketler):
    """Seanstaki çalışma seti (kardiyo hariç)."""
    return sum(h["Set"] for h in hareketler if h["Bölge"] != "kardiyo")


def seans_suresi(hareketler):
    """Dakika: 8 dk genel ısınma + seanstaki her ağır kalıbın ilk hareketi için 3 dk ısınma seti + setler.

    Süperset çiftinde (aynı 'Süperset' değeri) iki hareket arasında dinlenilmez: ortak turlarda
    tur başına (uzun olan dinlenme + 2 x 40 sn), artan setlerde normal set süresi sayılır.
    """
    dk, isinan, gruplar = 8.0, set(), {}
    for h in hareketler:
        if h["Bölge"] == "kardiyo":
            continue
        kayit = KAS_KATKI.get(h["Hareket"])
        if kayit and kayit[0] == "cok" and kayit[2] in ("squat", "itis_yatay", "kalca_mentese") and kayit[2] not in isinan:
            isinan.add(kayit[2])
            dk += 3
        if h.get("Süperset"):
            gruplar.setdefault(h["Süperset"], []).append(h)
        else:
            dk += h["Set"] * set_suresi(h)
    for cift in gruplar.values():
        if len(cift) != 2:
            dk += sum(h["Set"] * set_suresi(h) for h in cift)
            continue
        a, b = cift
        ortak = min(a["Set"], b["Set"])
        dinlenme = max(_orta_sn(a["Dinlenme"]), _orta_sn(b["Dinlenme"]))
        dk += ortak * (dinlenme + 80) / 60
        artan = a if a["Set"] > b["Set"] else b
        dk += (artan["Set"] - ortak) * set_suresi(artan)
    return dk


def _agir_kaliplar(hareketler):
    return {KAS_KATKI[h["Hareket"]][2] for h in hareketler
            if h["Hareket"] in KAS_KATKI and h["Bölge"] != "kardiyo" and KAS_KATKI[h["Hareket"]][0] == "cok"
            and KAS_KATKI[h["Hareket"]][2] in AGIR_KALIPLAR and h["Hareket"] not in AGIR_DISI}


def _toparlanma(gunler, seans, art_arda=True, tek_gun=False):
    """Aynı ağır kalıp döngünün art arda iki gününde (son gün ilk günle de komşu) ve ağır deadlift haftada birden fazla.

    art_arda=False: seanslar arasında dinlenme günü var (haftada en çok 3 antrenmanlık kendi programı); komşu günler
    karşılaştırılmaz, 48 saat zaten geçiyor. tek_gun=True: tek günlük döngü art arda günlerde yapılıyor (haftada 4+
    antrenmanlık kendi programı), gün kendisiyle komşu; site programında verilmez."""
    hatalar = []
    n = len(gunler)
    if n == 1 and tek_gun:
        for k in sorted(_agir_kaliplar(gunler[0]["hareketler"])):
            hatalar.append(f"{gunler[0]['gun']} art arda iki günde: {KALIPLAR[k]}")
    if n > 1 and art_arda:
        for i in range(n if n > 2 else 1):
            a, b = gunler[i], gunler[(i + 1) % n]
            for k in sorted(_agir_kaliplar(a["hareketler"]) & _agir_kaliplar(b["hareketler"])):
                hatalar.append(f"{a['gun']} ve {b['gun']}: {KALIPLAR[k]}")
    deadlift = sum(any(h["Hareket"] == "Deadlift" for h in g["hareketler"]) for g in gunler) * seans / max(n, 1)
    if deadlift > 1 + 1e-9:
        hatalar.append(f"deadlift haftada {yuvarla(deadlift, .5):g} kez")
    return (not hatalar, "; ".join(hatalar))


def denetle(program, seviye, zayif_bolgeler=()):
    """program: raporun 'program' bölümü ({'gunler': [...], 'mezosiklus': ...}). Sonuç JSON uyumludur."""
    gunler = program["gunler"]
    kisisel = program.get("kisisel")
    koruma = bool(program.get("koruma"))
    seans = program.get("gun_sayisi") or len(gunler)
    haftalik, gun_sayisi, seans_en, bilinmeyen = hacim_hesapla(gunler, seans)
    aralik = hedef_araligi(seviye, seans, zayif_bolgeler, kisisel, len(gunler), koruma)
    sonuc = {}
    eps = 1e-9
    eksik = [k for k in KASLAR if haftalik[k] < aralik[k][0] - eps]
    zayif_kaslar = set(_kas_listesi(zayif_bolgeler))
    sonuc["hacim_alt"] = (not eksik, ", ".join(
        f"{k} {yuvarla(haftalik[k], .5):g}/{aralik[k][0]}" + (" (koruma)" if koruma and k not in zayif_kaslar else "")
        for k in eksik))
    fazla = [k for k in KASLAR if haftalik[k] > aralik[k][1] + eps]
    sonuc["hacim_ust"] = (not fazla, ", ".join(f"{k} {yuvarla(haftalik[k], .5):g}" for k in fazla))
    _, dongude, _, _ = _dongu_hacmi(gunler)
    seyrek = [k for k in KASLAR if dongude[k] < 1]
    sonuc["frekans"] = (not seyrek, ", ".join(f"{k} döngüde yok" for k in seyrek))
    yogun = [k for k in KASLAR if seans_en[k] > SEANS_UST]
    sonuc["seans_hacmi"] = (not yogun, ", ".join(f"{k} {yuvarla(seans_en[k], .5):g}" for k in yogun))

    adlar = {h["Hareket"] for g in gunler for h in g["hareketler"]}
    uzun_yok = [k for k in UZUN_ZORUNLU if not adlar & set(UZUN_POZISYON[k])]
    sonuc["uzun_pozisyon"] = (not uzun_yok, ", ".join(uzun_yok))
    sonuc["toparlanma"] = _toparlanma(gunler, seans, program.get("art_arda") is not False, program.get("art_arda") is True)

    sira_hata = []
    for g in gunler:
        tek_goruldu = False
        for h in g["hareketler"]:
            kayit = KAS_KATKI.get(h["Hareket"])
            if not kayit or h["Bölge"] == "kardiyo":
                continue
            oncelikli = "⭐" in h["Bölge"]
            if kayit[0] == "tek" and not oncelikli:
                tek_goruldu = True
            elif kayit[0] == "cok" and tek_goruldu:
                sira_hata.append(f"{g['gun']}: {h['Hareket']}")
    sonuc["siralama"] = (not sira_hata, "; ".join(sira_hata[:3]))

    dinlenme_hata = []
    for g in gunler:
        for h in g["hareketler"]:
            kayit = KAS_KATKI.get(h["Hareket"])
            sn = _sn(h["Dinlenme"])
            if not kayit or sn is None:
                continue
            if sn < 60 or (kayit[0] == "cok" and sn < 120):
                dinlenme_hata.append(f"{h['Hareket']} {h['Dinlenme']}")
    sonuc["dinlenme"] = (not dinlenme_hata, "; ".join(sorted(set(dinlenme_hata))[:3]))

    oncelik_hata = []
    for b in zayif_bolgeler or []:
        kaslar = BOLGE_KAS.get(b, [])
        basta = False
        for g in gunler:
            ilk_iki = [h for h in g["hareketler"] if h["Bölge"] != "kardiyo"][:2]
            if any(set(KAS_KATKI.get(h["Hareket"], ("", {}, None))[1]) & set(kaslar)
                   and max(KAS_KATKI[h["Hareket"]][1].get(k, 0) for k in kaslar) >= 1 for h in ilk_iki):
                basta = True
        if not basta:
            oncelik_hata.append(f"{b} seans başında değil")
    if koruma:
        for g in gunler:
            satirlar = [h for h in g["hareketler"] if h["Bölge"] != "kardiyo"]
            diger = [h["Set"] for h in satirlar if "⭐" not in h["Bölge"]]
            for h in satirlar:
                if "⭐" in h["Bölge"] and diger and h["Set"] < max(diger):
                    oncelik_hata.append(f"{g['gun']}: {h['Hareket']} {h['Set']} set")
        for b in zayif_bolgeler or []:
            for kas in BOLGE_KAS.get(b, []):
                en_iyi = max((sum(h["Set"] for h in g["hareketler"]
                                  if h["Bölge"] != "kardiyo" and h["Hareket"] in KAS_KATKI
                                  and KAS_KATKI[h["Hareket"]][1].get(kas, 0) >= 1) for g in gunler), default=0)
                if en_iyi < 3:
                    oncelik_hata.append(f"{kas} en iyi seansta {en_iyi} doğrudan set")
    sonuc["oncelik"] = (not oncelik_hata, "; ".join(oncelik_hata))

    kaliplar = {KAS_KATKI[a][2] for a in adlar if a in KAS_KATKI and KAS_KATKI[a][2]}
    # yeni başlayan makinede başlar; kalça menteşesi (RDL, deadlift) orta seviyede gelir
    eksik_kalip = [KALIPLAR[k] for k in KALIPLAR if k not in kaliplar and not (seviye == 1 and k == "kalca_mentese")]
    sonuc["temel"] = (not eksik_kalip, ", ".join(eksik_kalip))

    sureler = [(g["gun"], seans_suresi(g["hareketler"])) for g in gunler]
    uzun = [f"{ad} {yuvarla(dk):g} dk" for ad, dk in sureler if dk > sure_ust(kisisel) + 1e-9]
    uzun += [f"{g['gun']} {seans_seti(g['hareketler'])} set" for g in gunler
             if seans_seti(g["hareketler"]) > seans_set_ust(kisisel, seviye)]
    sonuc["sure"] = (not uzun, "; ".join(uzun))

    mezo = program.get("mezosiklus") or []
    sonuc["deload"] = (any(h.get("deload") for h in mezo), "" if mezo else "mezosiklus yok")

    if seviye == 1:
        hatalar = []
        if seans > 3:
            hatalar.append(f"{seans} gün")
        if any(gun_sayisi[k] == 0 for k in ANA_KASLAR):
            hatalar.append("eksik kas")
        if any(h["Tekrar"] == "tükenişe kadar" for g in gunler for h in g["hareketler"]):
            hatalar.append("tükenişe kadar set")
        sonuc["baslangic"] = (not hatalar, ", ".join(hatalar))
    else:
        sonuc["baslangic"] = (True, "")

    olcutler = [{"id": i, "ad": ad, "gecti": bool(sonuc[i][0]), "detay": sonuc[i][1], "kaynak": kaynak}
                for i, ad, kaynak in OLCUTLER]
    return {
        "olcutler": olcutler,
        "gecen": sum(o["gecti"] for o in olcutler), "toplam": len(olcutler),
        "tamam": all(o["gecti"] for o in olcutler),
        "hacim": {k: yuvarla(haftalik[k], .5) for k in KASLAR},
        "gun": gun_sayisi, "hedef": list(HEDEF_HACIM[seviye]),
        "sure_dk": [yuvarla(dk) for _, dk in sureler],
        "bilinmeyen": sorted(set(bilinmeyen)),
    }
