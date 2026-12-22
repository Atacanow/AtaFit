"""Seviye, hedef ve zayıf bölgelere göre haftalık program üretici (old school temeller + güncel kanıt).

İlkeler:
- Old school çekirdek: squat, bench press, deadlift / romanian deadlift, barbell row / barfiks ve
  military press gibi serbest ağırlıklı temel hareketler; ardından yardımcı ve izole hareketler.
- Düşük set, yüksek efor: harekette 2 çalışma seti (ısınma hariç), baldır ve karında 3. Bir kas hedef haftalık
  setin altında kalırsa hacim dengeleyici set ya da hareket ekler; seans 80 dakikayı geçmez.
- Farklı kasları çalıştıran yan yana iki izole hareket süperset yapılır (Zhang ve ark. 2025).
- Tekrar aralığı hareketin rolüne göre: ağır çok eklemli düşük, izole ve küçük kaslar yüksek tekrar.
- Yeni başlayan tüm vücutla başlar: tek bir tüm vücut antrenmanı haftada 2-3 gün (ACSM 2009). Orta seviyeye
  geçince (ACSM: yaklaşık 6 ay düzenli antrenman) tek program İtiş / Çekiş / Bacak döngüsüdür. Haftalık gün sayısı
  döngünün sıklığını belirler; set hedefi haftalık tutulur ve döngüye bölünür (Ramos-Campo 2024, Pelland 2026).
  Bir seansta kas başına en fazla 11 set.
- Arka kol, arka bacak ve baldır için uzun kas boyunda yüklenen hareketler (Maeo 2021, 2023; Kinoshita 2023).
- Öncelikli (zayıf) bölge hareketleri +1 set alır ve seansın başına alınır (Weider öncelik ilkesi, Simão 2012).
  Orta ve ileri seviyede (60 yaş altı, yağ yakma dışı) diğer bölgeler koruma hacminde kalır: hareket başına
  2 set, haftada en az 3 set (Bickel 2011); seans sınırı aşılırsa öncelikli setler en son kesilir.
- Programın kalitesi atafit/denetim.py ile 900 simüle kullanıcıda ölçülür (scripts/simulasyon_testi.py).
"""
import itertools
import math

import pandas as pd

from . import denetim

BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"]

# anahtar: (ad, bölge, rol, başlangıç seviyesinde kullanılacak daha güvenli alternatif)
# roller: ana = ağır çok eklemli, yardimci = çok eklemli, izole = tek eklemli, kucuk = küçük kas / dayanıklılık
HAREKETLER = {
    "bench":        ("Bench press", "göğüs", "ana", "Makinede göğüs press"),
    "incline":      ("Incline bench press", "göğüs", "yardimci", "Incline dumbbell press"),
    "incline_db":   ("Incline dumbbell press", "göğüs", "yardimci", None),
    "dips":         ("Paralel bar dips", "göğüs", "yardimci", "Destekli dips (makine)"),
    "fly":          ("Dumbbell fly", "göğüs", "izole", "Makinede fly"),
    "pec_deck":     ("Pec deck (makinede fly)", "göğüs", "izole", None),
    "military":     ("Military press (ayakta barbell)", "omuz", "yardimci", "Makinede omuz press"),
    "omuz_press":   ("Smith machine shoulder press", "omuz", "yardimci", "Makinede omuz press"),
    "lateral":      ("Lateral raise", "omuz", "kucuk", None),
    "delt_fly":     ("Arka omuz fly (reverse fly)", "omuz", "izole", None),
    "ters_pec_deck": ("Ters pec deck (arka omuz)", "omuz", "izole", None),
    "deadlift":     ("Deadlift", "sırt", "ana", "Back extension"),
    "barfiks":      ("Barfiks (chin-up)", "sırt", "yardimci", "Lat pulldown"),
    "lat":          ("Lat pulldown", "sırt", "yardimci", None),
    "lat_dar":      ("Close grip lat pulldown", "sırt", "yardimci", None),
    "row":          ("Barbell row", "sırt", "yardimci", "Oturarak kablo row"),
    "kablo_row":    ("Oturarak kablo row", "sırt", "yardimci", None),
    "barbell_curl": ("Barbell curl", "kol", "izole", "Dumbbell curl"),
    "incline_curl": ("Incline dumbbell curl", "kol", "izole", None),
    "preacher":     ("Preacher curl", "kol", "izole", None),
    "hammer":       ("Hammer curl", "kol", "kucuk", None),
    "wrist":        ("Wrist curl", "kol", "kucuk", None),
    "skull":        ("Skull crusher", "kol", "izole", "Triceps pushdown"),
    "overhead":     ("Overhead triceps extension", "kol", "izole", None),
    "pushdown":     ("Triceps pushdown", "kol", "izole", None),
    "squat":        ("Squat", "bacak", "ana", "Goblet squat"),
    "hack":         ("Hack squat", "bacak", "yardimci", "Leg press"),
    "leg_press":    ("Leg press", "bacak", "yardimci", None),
    "bulgarian":    ("Bulgarian split squat", "bacak", "yardimci", "Walking lunge"),
    "leg_ext":      ("Leg extension", "bacak", "izole", None),
    "rdl":          ("Romanian deadlift", "bacak", "yardimci", "Dumbbell romanian deadlift"),
    "back_ext":     ("Back extension", "bacak", "yardimci", None),
    "leg_curl":     ("Oturarak leg curl", "bacak", "izole", None),
    "leg_curl_yat": ("Yatarak leg curl", "bacak", "izole", None),
    "hip_thrust":   ("Hip thrust", "kalça", "yardimci", "Glute bridge"),
    "calf":         ("Ayakta calf raise", "baldır", "kucuk", None),
    "calf_otur":    ("Oturarak calf raise", "baldır", "kucuk", None),
    "karin":        ("Sehpada karın (crunch)", "karın", "kucuk", None),
    "bacak_kaldir": ("Asılı bacak kaldırma", "karın", "kucuk", "Yerde bacak kaldırma"),
    "boyun":        ("Boyun egzersizi", "boyun", "kucuk", None),
    "kardiyo":      ("Kardiyo (orta tempo)", "kardiyo", "kardiyo", None),
}
COK_EKLEMLI = {"ana", "yardimci"}

# Rolüne ve hedefe göre tekrar aralığı
TEKRAR = {
    "kas_kazanimi": {"ana": "4-6", "yardimci": "6-8", "izole": "8-10", "kucuk": "10-14"},
    "kuvvet":       {"ana": "3-5", "yardimci": "5-7", "izole": "8-10", "kucuk": "10-12"},
    "yag_yakma":    {"ana": "6-8", "yardimci": "8-10", "izole": "10-12", "kucuk": "12-15"},
    "genel_saglik": {"ana": "8-10", "yardimci": "8-12", "izole": "10-12", "kucuk": "12-15"},
}
# Başlangıç seviyesi tüm hedeflerde orta yük, 8-12 tekrar (ACSM 2009: yeni başlayanlara %60-70 1RM, 8-12 tekrar)
TEKRAR_BASLANGIC = {"ana": "8-10", "yardimci": "8-12", "izole": "10-12", "kucuk": "12-15"}
DINLENME = {
    "kas_kazanimi": {"ana": "2-3 dk", "yardimci": "2 dk", "izole": "90 sn", "kucuk": "60 sn"},
    "kuvvet":       {"ana": "3-5 dk", "yardimci": "2-3 dk", "izole": "90 sn", "kucuk": "60 sn"},
    "yag_yakma":    {"ana": "2 dk", "yardimci": "2 dk", "izole": "60 sn", "kucuk": "60 sn"},
    "genel_saglik": {"ana": "2 dk", "yardimci": "2 dk", "izole": "60 sn", "kucuk": "60 sn"},
}
# Sinir sistemi yükü (5 en yüksek): seansta önce ağır, çok eklemli, omurgaya yük bindiren hareketler gelir,
# sinir sistemi tazeyken. Ağır squat sonrası istemli aktivasyon 48 saat düşük kalıyor (Thomas 2018); seansın
# başındaki hareket kuvvette daha çok gelişiyor (Simão 2012, Nunes 2021). Sonra makine ve tek eklemli hareketler,
# en son küçük kaslar (baldır, karın).
SINIR_YUKU = {
    "deadlift": 5, "squat": 5,
    "bench": 4, "military": 4, "row": 4, "rdl": 4, "barfiks": 4, "dips": 4,
    "incline": 3, "incline_db": 3, "omuz_press": 3, "hack": 3, "bulgarian": 3, "hip_thrust": 3, "lat": 3,
    "lat_dar": 3, "kablo_row": 3, "leg_press": 3,
    "fly": 2, "pec_deck": 2, "ters_pec_deck": 2, "skull": 2, "overhead": 2, "pushdown": 2, "barbell_curl": 2, "incline_curl": 2, "preacher": 2,
    "leg_curl": 2, "leg_curl_yat": 2, "leg_ext": 2, "delt_fly": 2, "back_ext": 2,
    "lateral": 1, "hammer": 1, "wrist": 1, "calf": 1, "calf_otur": 1, "karin": 1, "bacak_kaldir": 1, "boyun": 1,
    "kardiyo": 0,
}
UC_SETLIK = {"calf", "calf_otur", "karin", "bacak_kaldir"}   # baldır ve karın daha fazla set kaldırır
TUKENISE_KADAR = {"lateral"}           # orta ve ileri seviyede son set tükenişe kadar

# Tek program: İtiş / Çekiş / Bacak (PPL). Üç gün sırayla, döngü halinde yapılır; haftalık gün sayısı yalnızca
# döngünün ne sıklıkla döndüğünü belirler (3 gün: her kas haftada 1, 6 gün: 2 kez). Hacim eşitken bölünmüş
# program ile tüm vücut arasında büyüme ve kuvvet farkı yok (Ramos-Campo 2024); asıl belirleyici kas başına
# haftalık set (Pelland 2026). Öğe "anahtar" ya da ["anahtar", set] olabilir.
# Makine öncelikli: makine ve serbest ağırlık kası aynı ölçüde büyütüyor (Haugen 2023). Göğüste bench + incline
# bench + pec deck, omuzda Smith press, arka kolda skull crusher + pushdown, sırtta iki pulldown + row; dips ve
# barfiks yok. Deadlift Çekiş gününde değil: ertesi günkü RDL ile kalça menteşesi art arda iki gün yüklenirdi
# (aynı ağır kalıp için en az 48 saat, Morán-Navarro 2017; Belcher 2019).
# Baldır İtiş, karın Çekiş gününde: Bacak günü seans sınırına dolduğunda kalça ve arka bacağın doğrudan
# hareketlerine (hip thrust, leg curl) yer kalsın; kalça ve arka bacak Çekiş'e eklenmez (GUN_KASLARI).
GUNLER = {
    "İtiş": ["bench", "incline", "omuz_press", "pec_deck", "lateral", "skull", "pushdown", "calf"],
    "Çekiş": ["lat", "lat_dar", "row", "ters_pec_deck", "preacher", "hammer", "karin"],
    "Bacak": ["squat", "rdl", "leg_press", "leg_curl", "leg_ext"],
}
DONGU = ["İtiş", "Çekiş", "Bacak"]
# Yeni başlayan: her seans aynı tüm vücut antrenmanı. ACSM 2009: yeni başlayana haftada 2-3 gün tüm vücut; orta
# seviyede (yaklaşık 6 ay düzenli antrenman) bölünmüş programa geçilir. Her kas her seansta en az bir harekette,
# arka kol, arka bacak ve baldırda uzun pozisyon hareketiyle (Maeo 2021, 2023; Kinoshita 2023).
# Yeni başlayan önce makinede formu koruyarak set yapmayı öğrenir: bütün ana hareketler makine ya da kablo (ACSM 2009:
# yeni başlayana makine ve serbest ağırlık; makine kası serbest ağırlık kadar büyütüyor, Haugen 2023). Kalça menteşesi
# (RDL, deadlift) orta seviyede gelir; arka bacağı uzun pozisyonda oturarak leg curl çalıştırır (Maeo 2021).
GUNLER["Tüm vücut"] = ["leg_press", "bench", "row", "omuz_press", "leg_curl", "pushdown", "barbell_curl", "calf", "karin"]
# Yeni başlayanda 3 set alan bölgeler: kol, baldır ve karın dışındaki her bölgenin hareketi
BASLANGIC_KUCUK = {"kol", "baldır", "karın"}
TAM_VUCUT = ["Tüm vücut"]
# Tüm vücut gününde deadlift yok: RDL yapılamazsa kalça menteşesi önce deadlift ile (başlangıçta back extension)
# korunur; arka bacağın uzun pozisyon hareketi de gideceği için yanına oturarak leg curl gelir (Maeo 2021).
TAM_VUCUT_ALTERNATIF = {"rdl": ["deadlift", "leg_curl", "hip_thrust"]}
TAM_VUCUT_EK = {"rdl": "leg_curl"}
# Ağır deadlift haftada en fazla bir kez (Grgic 2018: hacim eşitken sıklığın kuvvete ek etkisi yok). Bacak günü haftada
# en çok bir kez geliyorsa (haftada 3 seans ya da daha az) deadlift RDL'nin yerine girebilir: kuvvet hedefinde
# varsayılan olarak, diğer hedeflerde RDL yapılamıyorsa kalça menteşesinin yedeği olarak.
DEADLIFT_SEANS_UST = 3
# Deadlift de gelemiyorsa (haftada 4+ gün ya da deadlift yapılamıyor) kalça menteşesini back extension korur: sinir
# sistemine yükü düşük, omurgaya bar yükü yok.
BACAK_ALTERNATIF = {"rdl": ["deadlift", "back_ext", "leg_curl", "hip_thrust"]}
# Genel ısınma, üç ağır kalıbın ısınma setleri ve dokuz hareket 30 dakikaya sığmıyor (denetim.seans_suresi)
TAM_VUCUT_EN_KISA = 45


def dongu(seviye):
    """Programın günleri: yeni başlayana tüm vücut, orta ve ileri seviyeye İtiş-Çekiş-Bacak."""
    return TAM_VUCUT if seviye == 1 else DONGU


def bacak_deadlift(seans):
    """Bacak günü haftada en çok bir kez geliyorsa (İtiş-Çekiş-Bacak, haftada en çok 3 seans) True."""
    return seans is not None and seans <= DEADLIFT_SEANS_UST
# Hacim açığını kapatmak için eklenen hareket, kasın ait olduğu güne gider. Çekiş günü sırt, arka omuz ve pazu:
# kalça ve arka bacak yalnız Bacak gününde (kullanıcının kararı; Bacak günü doluysa hacim açığı raporda görünür).
# Baldır ve karın, kendi günü dolarsa herhangi bir güne eklenebilir.
GUN_KASLARI = {"İtiş": ["göğüs", "omuz", "arka kol"], "Çekiş": ["sırt", "pazu", "omuz"],
               "Bacak": ["ön bacak", "arka bacak", "kalça", "baldır", "karın"], "Tüm vücut": list(denetim.KASLAR)}
HER_GUNE = ["baldır", "karın"]
# Haftalık seans sınırı: başlangıçta en fazla 3 (ACSM 2009: yeni başlayanlara haftada 2-3 gün)
SEANS_ARALIGI = {1: (2, 3), 2: (2, 6)}
# Zayıf bölge haftada hiç çalışmıyorsa eklenecek hareket
ZAYIF_EK = {"göğüs": "incline_db", "sırt": "row", "omuz": "lateral", "kol": "hammer",
            "bacak": "leg_press", "kalça": "hip_thrust", "karın": "karin", "baldır": "calf"}

# Kullanıcının yapamadığı ya da istemediği hareketin yerine geçecekler, öncelik sırasıyla: aynı kası aynı
# hareket kalıbıyla çalıştıran hareketler. Hiçbiri uygun değilse hareket programdan çıkar.
ALTERNATIF = {
    "bench": ["incline_db", "incline", "pec_deck"], "incline": ["incline_db", "bench", "pec_deck"],
    "incline_db": ["incline", "bench", "pec_deck"],
    "dips": ["incline_db", "bench"], "fly": ["pec_deck", "incline_db"], "pec_deck": ["fly", "incline_db"],
    "military": ["omuz_press"], "omuz_press": ["military"], "lateral": ["omuz_press"],
    "delt_fly": ["ters_pec_deck", "lateral"], "ters_pec_deck": ["delt_fly", "lateral"],
    "deadlift": ["rdl", "back_ext", "hip_thrust"], "barfiks": ["lat", "lat_dar"], "lat": ["lat_dar", "barfiks"],
    "lat_dar": ["lat", "barfiks"], "row": ["kablo_row", "lat_dar", "lat"], "kablo_row": ["row", "lat_dar"],
    "barbell_curl": ["incline_curl", "preacher", "hammer"], "incline_curl": ["barbell_curl", "preacher"],
    "preacher": ["incline_curl", "barbell_curl"], "hammer": ["barbell_curl", "incline_curl"], "wrist": [],
    "skull": ["overhead", "pushdown"], "overhead": ["skull", "pushdown"], "pushdown": ["skull", "overhead"],
    "squat": ["hack", "leg_press", "bulgarian", "leg_ext"], "hack": ["leg_press", "squat"],
    "leg_press": ["hack", "squat", "bulgarian", "leg_ext"],
    "bulgarian": ["leg_press", "hack"], "leg_ext": ["leg_press"], "rdl": ["back_ext", "leg_curl", "hip_thrust"],
    "back_ext": ["leg_curl", "hip_thrust"],
    # iki leg curl de yapılamıyorsa back extension: yeni başlayana RDL gelmesin (kalça menteşesi orta seviyede)
    "leg_curl": ["leg_curl_yat", "back_ext", "rdl"], "leg_curl_yat": ["leg_curl", "back_ext", "rdl"],
    "hip_thrust": ["bulgarian", "rdl"],
    "calf": ["calf_otur"], "calf_otur": ["calf"], "karin": ["bacak_kaldir"], "bacak_kaldir": ["karin"],
    "boyun": [], "kardiyo": [],
}
# Sihirbazın "Sana göre" adımındaki seçenekler
SET_TAVANLARI = (8, 10, 12, 14, 16, 18, 20, 22)
SEANS_SURELERI = (30, 45, 60, 75, 80)
SEANS_SET_SECENEKLERI = denetim.SEANS_SET_SECENEKLERI   # bir antrenmanda toplam en fazla çalışma seti


def kisisel_duzenle(kisisel=None):
    """Kullanıcının kişisel ayarlarını doğrular: geçersiz değerler yok sayılır."""
    k = kisisel or {}
    tavan, dk, ss = k.get("set_tavani"), k.get("seans_dk"), k.get("seans_set")
    return {"set_tavani": int(tavan) if tavan in SET_TAVANLARI else None,
            "seans_dk": int(dk) if dk in SEANS_SURELERI else None,
            "seans_set": int(ss) if ss in SEANS_SET_SECENEKLERI else None,
            "kacinilan": sorted({a for a in k.get("kacinilan") or [] if a in HAREKETLER and a != "kardiyo"})}


def _gun_alternatif(gun, seans=None):
    """Güne özgü yedekler: tüm vücutta RDL'nin yerine deadlift (başlangıçta back extension); Bacak gününde de, ama
    yalnızca Bacak günü haftada en çok bir kez geliyorsa (bacak_deadlift)."""
    if gun in TAM_VUCUT:
        return TAM_VUCUT_ALTERNATIF
    if gun == "Bacak" and bacak_deadlift(seans):
        return BACAK_ALTERNATIF
    return {}


def _yerine(anahtar, kacinilan, gunde, gun=None, seans=None):
    """Kaçınılan hareketin yerine o günde olmayan ilk uygun alternatif; yoksa None."""
    if anahtar not in kacinilan:
        return anahtar
    secenek = _gun_alternatif(gun, seans).get(anahtar) or ALTERNATIF.get(anahtar, [])
    return next((a for a in secenek if a not in kacinilan and a not in gunde), None)


def hareket_degistir(gunler, kacinilan, seans=None):
    """Gün listelerinde kaçınılan hareketleri alternatifleriyle değiştirir (öğe set bilgisini korur)."""
    yeni = []
    for ad, liste in gunler:
        anahtarlar = [_oge(o)[0] for o in liste]
        cikti = []
        for o in liste:
            a, s = _oge(o)
            b = _yerine(a, kacinilan, anahtarlar + [_oge(x)[0] for x in cikti], ad, seans)
            if b:
                cikti.append([b, s] if s else b)
            ek = TAM_VUCUT_EK.get(a) if ad in TAM_VUCUT and a in kacinilan else None
            mevcut = anahtarlar + [_oge(x)[0] for x in cikti]
            ek = _yerine(ek, kacinilan, mevcut) if ek else None    # ek de yapılamıyorsa onun alternatifi
            if ek and ek != b and ek not in mevcut:
                cikti.append(ek)
        if any(_oge(o)[0] in kacinilan for o in liste):
            # Alternatif farklı türde olabilir (ör. RDL yerine leg curl): çok eklemliler yine önce gelsin
            cikti.sort(key=lambda o: HAREKETLER[_oge(o)[0]][2] not in COK_EKLEMLI)
        yeni.append((ad, cikti))
    return yeni


def gorunen_ad(anahtar, seviye):
    ad, _, _, kolay = HAREKETLER[anahtar]
    return kolay if seviye == 1 and kolay else ad


def gorunen_kacinilan(kacinilan, seviye):
    """Programda kaçınılacak hareketler. Yeni başlayana bazı hareketler kolay adıyla gösterilir ve bu ad katalogdaki
    başka bir hareketin adı olabilir (barbell row başlangıçta "Oturarak kablo row"): kullanıcı o adı taşıyan
    hareketi işaretlediyse kolay adı aynı olan hareket de programa girmez."""
    k = set(kacinilan)
    if seviye == 1:
        adlar = {HAREKETLER[a][0] for a in k}
        k |= {a for a in HAREKETLER if gorunen_ad(a, 1) in adlar}
    return k


def tekrarsiz(gunler, seviye, kacinilan=()):
    """Aynı gün aynı hareket iki kez çıkmasın: başlangıç alternatifi başka bir hareketle aynı olabilir
    (barfiks yerine lat pulldown, günde zaten lat pulldown var). İkincisi, adı günde olmayan ilk alternatifiyle
    değişir; uygun alternatif yoksa çıkarılır (eksik kalan hacmi hacim_dengele tamamlar)."""
    yeni = []
    for ad, liste in gunler:
        cikti, adlar = [], []
        for o in liste:
            a, s = _oge(o)
            if gorunen_ad(a, seviye) not in adlar:
                cikti.append(o)
                adlar.append(gorunen_ad(a, seviye))
                continue
            b = next((x for x in ALTERNATIF.get(a, []) if x not in kacinilan and gorunen_ad(x, seviye) not in adlar), None)
            if b:
                cikti.append([b, s] if s else b)
                adlar.append(gorunen_ad(b, seviye))
        yeni.append((ad, cikti))
    return yeni


def duzenli_hafta(yapilan_seans, haftalik_seans, gecen_hafta):
    """Deneyime eklenecek hafta: yalnızca düzenli antrenman sayılır. Planlanan seansların yapılmayanı kadar hafta
    düşer (ör. 5 haftada 15 seans planlanıp 9'u yapıldıysa 3 hafta). ACSM 2009, orta seviyeyi yaklaşık 6 ay düzenli
    antrenman olarak tanımlar."""
    if not haftalik_seans or gecen_hafta <= 0:
        return 0
    return min(gecen_hafta, math.floor(yapilan_seans / haftalik_seans * 10 + 0.5) / 10)


def dongu_profili(profil, gecen_hafta, oncelik_verilen):
    """5 haftalık döngü bitince bir sonraki döngünün sihirbaz profili.

    - Deneyim geçen süre kadar artar: seviye tahmini ve başlangıçtaki 3 seans sınırı (ACSM 2009) buna göre değişir.
    - Öncelik sırası döner: bu döngüde öncelik alan bölgeler sona geçer, ertelenenler öne gelir. Aynı anda en fazla
      1-3 bölgeye öncelik verilebildiği için (ONCELIK_SINIRI) istenen bütün bölgeler sırayla öncelik alır.
    """
    p = dict(profil)
    p["spor_yili"] = math.floor((float(profil.get("spor_yili") or 0) + gecen_hafta / 52) * 100 + 0.5) / 100
    istenen = list(profil.get("zayif_bolgeler") or [])
    verilen = [b for b in istenen if b in oncelik_verilen]
    if verilen and len(verilen) < len(istenen):
        p["zayif_bolgeler"] = [b for b in istenen if b not in verilen] + verilen
    return p

HEDEF_AYAR = {
    "yag_yakma": dict(ad="Yağ yakma",
                      kardiyo="Haftada 3-4 kez 30-40 dk orta tempo (konuşabileceğin hızda) + günlük 8-10 bin adım. "
                              "Bisiklet, yürüyüş veya eliptik seç; bacak gününden ayrı yap."),
    "kas_kazanimi": dict(ad="Kas kazanımı",
                         kardiyo="Haftada 2 kez 20-30 dk hafif kardiyo (kalp sağlığı için), tercihen bisiklet ya da "
                                 "yürüyüş; ağırlıktan sonra ya da ayrı bir günde."),
    "kuvvet": dict(ad="Kuvvet", kardiyo="Haftada 2 kez 20 dk hafif kardiyo"),
    "genel_saglik": dict(ad="Genel sağlık", kardiyo="Haftada 150 dk orta yoğunlukta aktivite (WHO önerisi)"),
}

# 5 haftalık mezosiklus: tükenişe kalan tekrar (RIR) her hafta azalır, 5. hafta deload (Bell 2023, Rogerson 2024).
# Çok eklemli hareketler tükenişe gitmez: tükeniş toparlanmayı 24-48 saat uzatıyor (Morán-Navarro 2017) ve 1-2 tekrar
# kala bitirmekten daha çok büyütmüyor (Refalo 2023). Deload'da yük korunur, setler azalır (Bell 2023).
MEZOSIKLUS = [
    {"hafta": 1, "ad": "Alışma", "rir": 3, "aciklama": "Ağırlıkları tükenişe 3 tekrar kalacak şekilde seç; formu oturt."},
    {"hafta": 2, "ad": "Yükleme", "rir": 2, "aciklama": "Geçen haftaya göre ya tekrar ya ağırlık ekle."},
    {"hafta": 3, "ad": "Yükleme", "rir": 1, "aciklama": "Setleri tükenişe 1 tekrar kala bitir."},
    {"hafta": 4, "ad": "Zirve", "rir": 1,
     "aciklama": "Çok eklemli hareketlerde son seti tükenişe 1 tekrar kala bitir; tükenişe yalnızca izole hareketlerin son "
                 "setinde git."},
    {"hafta": 5, "ad": "Deload", "rir": 4, "deload": True,
     "aciklama": "Setleri yarıya indir (2 set → 1, 3 set → 2), ağırlığı koru, setleri tükenişe 3 ya da daha fazla tekrar "
                 "kala bitir. Antrenman günlerini koru; sonra yeni döngüye başla."},
]


def _oge(o):
    return (o[0], o[1]) if isinstance(o, (list, tuple)) else (o, None)


def _satir(anahtar, seviye, hedef, zayif, set_sayisi=None, koruma=False):
    ad, bolge, rol, kolay = HAREKETLER[anahtar]
    if rol == "kardiyo":
        return {"Bölge": "kardiyo", "Hareket": ad, "Set": 1, "Tekrar": "30 dk", "Dinlenme": "–", "Süperset": ""}
    if seviye == 1 and kolay:
        ad = kolay
    # koruma açıkken öncelikli olmayan baldır ve karın da 2 set. Yeni başlayan her bölgenin ana hareketinde 3 set
    # yapar: 2-3 set tek setten daha çok kuvvet kazandırıyor (Krieger 2009); kas başına haftalık hacim yeni başlayanda
    # da büyümeyi artırıyor (Pelland 2026)
    uc_set = anahtar in UC_SETLIK and (bolge in zayif or not koruma) or seviye == 1 and bolge not in BASLANGIC_KUCUK
    setler = set_sayisi or (3 if uc_set else 2)
    setler += 1 if bolge in zayif else 0
    tekrar = ("tükenişe kadar" if anahtar in TUKENISE_KADAR and seviye >= 2
              else (TEKRAR_BASLANGIC if seviye == 1 else TEKRAR[hedef])[rol])
    return {"Bölge": bolge + (" ⭐" if bolge in zayif else ""), "Hareket": ad, "Set": setler,
            "Tekrar": tekrar, "Dinlenme": DINLENME[hedef][rol], "Süperset": ""}


def _dogrudan(anahtar, bolge):
    kayit = denetim.KAS_KATKI.get(HAREKETLER[anahtar][0], ("", {}, None))
    return any(kayit[1].get(k, 0) >= 1 for k in denetim.BOLGE_KAS.get(bolge, []))


def _oncelik_sirasi(gunler, zayif):
    """Weider öncelik ilkesi: her öncelikli bölgenin ilk hareketi en az bir seansta ilk iki sıraya alınır.

    Seanslar sırayla paylaştırılır (bir seansta en fazla iki öncelikli hareket). Seçilme sırası bir bölgeyi açıkta
    bırakıyorsa (ör. kol ve baldır İtiş'i doldurunca yalnız İtiş'te çalışan göğüs), bütün bölgeleri yerleştiren ilk
    sıra kullanılır; seans içinde hareketler yine seçilme sırasıyla dizilir. Çok eklemli öncelikli hareket seansı
    açar; tek eklemli olan, seansın ilk ağır hareketinden hemen sonra gelir.
    """
    def paylastir(sira):
        tasinan, yerlesen = [[] for _ in gunler], 0
        for b in sira:
            adaylar = [i for i, (_, liste) in enumerate(gunler)
                       if any(HAREKETLER[_oge(o)[0]][1] == b for o in liste) and len(tasinan[i]) < 2]
            if not adaylar:
                continue
            i = min(adaylar, key=lambda j: (len(tasinan[j]), j))
            liste = gunler[i][1]
            bolgede = [o for o in liste if HAREKETLER[_oge(o)[0]][1] == b]
            # bölgenin kasını doğrudan çalıştıran ilk hareket (ör. sırt için deadlift değil barfiks)
            o = next((o for o in bolgede if _dogrudan(_oge(o)[0], b)), bolgede[0])
            yerlesen += 1
            if o not in tasinan[i]:
                tasinan[i].append(o)
        return yerlesen, tasinan

    en_iyi = None
    for sira in itertools.permutations(zayif):
        yerlesen, tasinan = paylastir(sira)
        if en_iyi is None or yerlesen > en_iyi[0]:
            en_iyi = (yerlesen, tasinan)
    tasinan = [sorted(t, key=lambda o: zayif.index(HAREKETLER[_oge(o)[0]][1])) for t in en_iyi[1]]
    yeni = []
    for (ad, liste), onde in zip(gunler, tasinan):
        if not onde:
            yeni.append((ad, liste))
            continue
        cok = [o for o in onde if HAREKETLER[_oge(o)[0]][2] in COK_EKLEMLI]
        tek = [o for o in onde if o not in cok]
        kalan = [o for o in liste if o not in onde]
        if not cok and len(tek) == 1 and kalan and HAREKETLER[_oge(kalan[0])[0]][2] in COK_EKLEMLI:
            yeni.append((ad, [kalan[0]] + tek + kalan[1:]))
        else:
            yeni.append((ad, cok + tek + kalan))
    return yeni


# Aynı anda öncelik verilebilecek bölge sayısı: az günde bir bölgeye uzmanlaş (Weider öncelik ilkesi),
# sıradakine 4-6 haftalık döngü bitince geç. Fazlası 17 setlik, 80 dakikalık seanslara sığmıyor (simülasyon testi).
ONCELIK_SINIRI = {2: 1, 3: 1, 4: 2, 5: 3, 6: 3}
# Koruma (öncelikli olmayan bölgelere az set) 60 yaş ve üstünde uygulanmaz: 60-75 yaşta koruma dozu kas lifi
# büyümesini korumadı (Bickel 2011). Yağ yakmada da uygulanmaz: koruma kanıtı kalori açığında toplanmadı.
KORUMA_YAS = 60
KORUMA_DISI_HEDEF = "yag_yakma"
ONCELIKLI_SET = 3   # öncelikli kasın kendi seansında en az doğrudan seti (koruma açıkken)


def koruma_acik(seviye, hedef, oncelik, yas):
    """Orta ve ileri seviyede öncelik verilen bölge varsa diğer bölgeler koruma hacminde kalır. Yaş bilinmiyorsa
    (sihirbaz yaşı zorunlu soruyor) koruma uygulanır."""
    return bool(seviye >= 2 and oncelik and hedef != KORUMA_DISI_HEDEF and (yas is None or yas < KORUMA_YAS))


def program_olustur(seviye, hedef, haftalik_gun, zayif_bolgeler=(), kisisel=None, yas=None):
    kisisel = kisisel_duzenle(kisisel)
    if seviye == 1 and kisisel["seans_dk"] and kisisel["seans_dk"] < TAM_VUCUT_EN_KISA:
        kisisel = dict(kisisel, seans_dk=TAM_VUCUT_EN_KISA)
    kacinilan = gorunen_kacinilan(kisisel["kacinilan"], seviye)
    ic = dict(kisisel, kacinilan=sorted(kacinilan))     # hacim dengelemenin ekleyeceği hareketler için
    gun = haftalik_seans(seviye, haftalik_gun)
    gecerli = [b for b in zayif_bolgeler if b in BOLGELER]
    zayif, ertelenen = gecerli[:ONCELIK_SINIRI[gun]], gecerli[ONCELIK_SINIRI[gun]:]
    koruma = koruma_acik(seviye, hedef, zayif, yas)

    gunler = [(ad, list(GUNLER[ad])) for ad in dongu(seviye)]
    if hedef == "kuvvet" and seviye >= 2 and bacak_deadlift(gun) and "deadlift" not in kacinilan:
        # kuvvet hedefinde deadlift programda kalır (haftada bir kez, Bacak gününde RDL'nin yerinde)
        gunler = [(ad, ["deadlift" if ad == "Bacak" and o == "rdl" else o for o in liste]) for ad, liste in gunler]
    gunler = hareket_degistir(gunler, kacinilan, gun)
    # Zayıf bölge hafta içinde hiç çalışmıyorsa, en az hareketli güne ekle
    for b in zayif:
        if not any(HAREKETLER[_oge(o)[0]][1] == b for _, liste in gunler for o in liste):
            uygun = [(i, g) for i, g in enumerate(gunler)
                     if set(denetim.BOLGE_KAS[b]) & set(GUN_KASLARI.get(g[0], denetim.KASLAR))] or list(enumerate(gunler))
            adlar = [[gorunen_ad(_oge(o)[0], seviye) for o in l] for _, l in gunler]
            # en az hareketli gün; eklenecek ağır kalıp komşu günde varsa sıradaki gün (Toparlanma)
            for i, (_, hedef_gun) in sorted(uygun, key=lambda x: len(x[1][1])):
                ek = _yerine(ZAYIF_EK[b], kacinilan, [_oge(o)[0] for o in hedef_gun])
                if not (ek and _komsu_agir(adlar, i, gorunen_ad(ek, seviye))):
                    break
            else:
                ek = None
            if ek and ek != ZAYIF_EK[b] and HAREKETLER[ek][2] in COK_EKLEMLI:
                yer = next((i for i, o in enumerate(hedef_gun) if HAREKETLER[_oge(o)[0]][2] not in COK_EKLEMLI),
                           len(hedef_gun))
                hedef_gun.insert(yer, ek)
            elif ek:
                hedef_gun.append(ek)
    gunler = _oncelik_sirasi(tekrarsiz(gunler, seviye, kacinilan), zayif)

    satir = lambda anahtar, set_sayisi=None: _satir(anahtar, seviye, hedef, zayif, set_sayisi, koruma)
    satirlar = [(ad, [satir(*_oge(o)) for o in liste]) for ad, liste in gunler]
    for _, liste in satirlar:
        superset_ata(liste)
    tasma_duzelt(satirlar, seviye, zayif, ic, gun, koruma, hedef)
    hacim_dengele(satirlar, seviye, zayif, satir, True, ic, gun, koruma)
    for _, liste in satirlar:
        sinir_sirala(liste, denetim.sure_ust(kisisel))
    program = [(ad, pd.DataFrame(liste)) for ad, liste in satirlar]
    return program, dict(HEDEF_AYAR[hedef], oncelik=zayif, ertelenen=ertelenen, kisisel=kisisel, seans=gun,
                         koruma=koruma)


def haftalik_seans(seviye, haftalik_gun):
    alt, ust = SEANS_ARALIGI[1 if seviye == 1 else 2]
    return int(min(max(haftalik_gun, alt), ust))


EN_FAZLA_SET = 4
KORUMA_SET = 2     # koruma açıkken öncelikli olmayan hareketin en fazla seti; fazlası için yeni hareket eklenir


def _set_siniri(h, koruma):
    """Hacim dengelemede harekete verilebilecek en fazla set."""
    return KORUMA_SET if koruma and "⭐" not in h["Bölge"] else EN_FAZLA_SET


# Mevcut hareketlere set eklemek yetmezse eklenecek hareket (kas -> anahtar)
EK_HAREKET = {"göğüs": "pec_deck", "sırt": "kablo_row", "omuz": "lateral", "pazu": "hammer", "arka kol": "pushdown",
              "ön bacak": "leg_ext", "arka bacak": "leg_curl_yat", "kalça": "hip_thrust", "baldır": "calf_otur",
              "karın": "bacak_kaldir"}


def _ana_kas(h):
    kayit = denetim.KAS_KATKI.get(h["Hareket"])
    if not kayit:
        return None
    return next((k for k, c in kayit[1].items() if c >= 1), None)


def superset_ata(liste):
    """Yan yana duran, farklı kasları çalıştıran iki tek eklemli hareketi süperset yapar (Zhang ve ark. 2025).

    Aynı kası çalıştıran hareketler eşlenmez (benzer biyomekanikli süperset hacmi düşürür);
    öncelikli (⭐) hareketler tek başına, dinlenerek yapılır.
    """
    for h in liste:
        h["Süperset"] = ""
    no, i = 0, 0
    while i < len(liste) - 1:
        a, b = liste[i], liste[i + 1]
        uygun = all(denetim.KAS_KATKI.get(h["Hareket"], ("cok",))[0] == "tek" and "⭐" not in h["Bölge"]
                    and h["Bölge"] != "kardiyo" for h in (a, b))
        if uygun and _ana_kas(a) != _ana_kas(b):
            no += 1
            a["Süperset"] = b["Süperset"] = f"S{no}"
            i += 2
        else:
            i += 1
    return liste


def _yuk(h):
    anahtar = next((a for a, v in HAREKETLER.items() if h["Hareket"] == v[0]), None) or         next((a for a, v in HAREKETLER.items() if h["Hareket"] == v[3]), None)
    return SINIR_YUKU.get(anahtar, 2)


def _yuke_gore(liste, sabit):
    """sabit olmayan hareketler kendi yerlerinde yükü yüksekten düşüğe dizilir (eşitlikte mevcut sıra)."""
    yerler = [i for i, h in enumerate(liste) if not sabit(h)]
    sirali = sorted((liste[i] for i in yerler), key=lambda h: -_yuk(h))
    for i, h in zip(yerler, sirali):
        liste[i] = h


def sinir_sirala(liste, sinir=None):
    """Seansı sinir sistemi yüküne göre sıralar: öncelikli (⭐) hareketler yerinde kalır, diğerleri kendi
    yerlerinde yükü yüksekten düşüğe dizilir (eşitlikte mevcut sıra). Süpersetler yeniden eşlenir.

    Yeniden eşleme bir süperseti bozup seansı süre sınırının (sinir, dakika) üstüne taşıyorsa sıralama süreyi
    uzatmaz: süperset çiftleri yerinde kalır, yalnızca süpersetsiz hareketler sıralanır, çiftin içinde yükü
    yüksek olan öne geçer. Seans süresi sıralamadan önceki süreyle aynı kalır."""
    once, etiket = list(liste), [h["Süperset"] for h in liste]
    once_sure = denetim.seans_suresi(liste) if sinir is not None else None
    _yuke_gore(liste, lambda h: "⭐" in h["Bölge"])
    superset_ata(liste)
    if sinir is None:
        return liste
    sure = denetim.seans_suresi(liste)
    if sure <= sinir + 1e-9 or sure <= once_sure + 1e-9:
        return liste
    liste[:] = once
    for h, e in zip(liste, etiket):
        h["Süperset"] = e
    _yuke_gore(liste, lambda h: "⭐" in h["Bölge"] or h["Süperset"])
    for i in range(len(liste) - 1):
        a, b = liste[i], liste[i + 1]
        if a["Süperset"] and a["Süperset"] == b["Süperset"] and _yuk(b) > _yuk(a):
            liste[i], liste[i + 1] = b, a
    return liste


def _vazgecilmez(gunler, h):
    """Hareket çıkarılırsa bir kas döngüde hiç doğrudan çalışmıyor ya da uzun pozisyon hareketi kalmıyorsa True."""
    kayit = denetim.KAS_KATKI.get(h["Hareket"])
    if not kayit:
        return False
    digerleri = [x for _, liste in gunler for x in liste if x is not h]
    for kas, c in kayit[1].items():
        if c >= 1 and not any(denetim.KAS_KATKI.get(x["Hareket"], ("", {}, None))[1].get(kas, 0) >= 1
                              for x in digerleri):
            return True
    for adlar in denetim.UZUN_POZISYON.values():
        if h["Hareket"] in adlar and not any(x["Hareket"] in adlar for x in digerleri):
            return True
    return False


def _durum(gunler):
    haftalik = {k: 0.0 for k in denetim.KASLAR}
    seanslar = [denetim.seans_hacmi(liste) for _, liste in gunler]
    for seans in seanslar:
        for k in denetim.KASLAR:
            haftalik[k] += seans[k]
    return haftalik, seanslar, [denetim.seans_suresi(liste) for _, liste in gunler]


def _koruma_asamasi(gunler, h, kayit, zorunlu):
    """Koruma açıkken hareketin set kesme aşaması (küçük olan önce kesilir); kesilemiyorsa None.

    Öncelikli olmayan: 0 = 2'nin üstü, 1 = 2 → 1, 2 = 1 setlik tek eklemli çıkar.
    Öncelikli (⭐): 3 = 3'ün üstü, 4 = 3 → 2, 5 = 2 → 1, 6 = 1 setlik tek eklemli çıkar.
    2, 5 ve 6 yalnızca zorunluyken (kişisel ayar var ya da seans set tavanı aşıldı), koruma kapalıyken olduğu gibi.
    Çıkarma aşamalarında kasın tek hareketi ya da uzun pozisyon hareketi (_vazgecilmez) korunur.
    """
    s = h["Set"]
    if "⭐" not in h["Bölge"]:
        asama = 0 if s > 2 else 1 if s == 2 else 2
    else:
        asama = 3 if s > 3 else 4 if s == 3 else 5 if s == 2 else 6
    if asama in (2, 5, 6) and not zorunlu:
        return None
    if asama in (2, 6) and (kayit[0] != "tek" or _vazgecilmez(gunler, h)):
        return None
    return asama


def _son_care(gunler, h, kayit):
    """tasma_duzelt'in son çaresi: kesilecek başka set kalmadığı halde seans kullanıcının süresini ya da seans set
    tavanını aşıyorsa 1 setlik çok eklemli hareket çıkar. Aşama: 7 = öncelikli olmayan, 8 = öncelikli (⭐);
    çıkarılamıyorsa None. Kasın tek hareketi ya da uzun pozisyon hareketi (_vazgecilmez) ve haftada hareket
    kalıbının tek hareketi korunur."""
    if h["Set"] != 1 or kayit[0] != "cok" or _vazgecilmez(gunler, h):
        return None
    if kayit[2] and not any(denetim.KAS_KATKI.get(x["Hareket"], ("", {}, None))[2] == kayit[2]
                            for _, liste in gunler for x in liste if x is not h):
        return None
    return 8 if "⭐" in h["Bölge"] else 7


def _baslangic_ana(h):
    """Yeni başlayanda 3 set alan hareket mi (kol, baldır ve karın dışındaki bölgeler)."""
    return h["Bölge"].split(" ")[0] not in BASLANGIC_KUCUK and h["Bölge"] != "kardiyo"


def _ana_kaldiris(h):
    """Programın ana kaldırışı mı (squat, deadlift, bench: HAREKETLER'de rolü "ana")."""
    return any(v[2] == "ana" and v[0] == h["Hareket"] for v in HAREKETLER.values())


def _en_iyi_seans(gunler, kas, haric=None):
    """Kasın en iyi seansındaki doğrudan seti (denetimin öncelik ölçütündeki gibi); haric hareketi sayılmaz."""
    return max((sum(x["Set"] for x in liste if x is not haric and x["Bölge"] != "kardiyo"
                    and denetim.KAS_KATKI.get(x["Hareket"], ("", {}, None))[1].get(kas, 0) >= 1)
                for _, liste in gunler), default=0)


def _oncelik_korunur(gunler, h, oncelikli):
    """h çıkarılınca hiçbir öncelikli kasın en iyi seanstaki doğrudan seti ONCELIKLI_SET'in altına inmiyorsa
    (zaten altındaysa azalmıyorsa) True."""
    return all(_en_iyi_seans(gunler, kas, h) >= min(ONCELIKLI_SET, _en_iyi_seans(gunler, kas)) for kas in oncelikli)


def _ucun_altina(liste, kayit, oncelikli):
    """Hareketten bir set alınırsa öncelikli bir kasın bu seanstaki doğrudan seti ONCELIKLI_SET'in altına
    iniyorsa True."""
    for kas in oncelikli:
        if kayit[1].get(kas, 0) >= 1:
            dogrudan = sum(x["Set"] for x in liste
                           if denetim.KAS_KATKI.get(x["Hareket"], ("", {}, None))[1].get(kas, 0) >= 1)
            if dogrudan - 1 < ONCELIKLI_SET <= dogrudan:
                return True
    return False


def tasma_duzelt(gunler, seviye, zayif, kisisel=None, seans=None, koruma=False, hedef=None, aralik=None,
                 supersetler=True):
    """Öncelikli bölgeye eklenen setler bir sınırı aşarsa (seans süresi, seans set tavanı: seçilmediyse 17,
    seansta kas başına 11 set, haftalık üst sınır) 2'den fazla setli hareketlerden set geri alınır: önce öncelikli
    olmayan, önce tek eklemli olan.

    Kullanıcı bir set tavanı, seans set tavanı ya da kısa seans seçtiyse bu yetmeyebilir: o zaman 2 setli hareketler
    1 sete iner, o da yetmezse 1 setli tek eklemli hareket çıkarılır. Tavan kullanıcının sınırı olduğu için hedefin
    önüne geçer.

    Koruma açıkken (koruma_acik) öncelikli setler en sona kalır: önce öncelikli olmayan hareketler 2'ye, 1'e iner
    ve çıkar; bunlar yetmezse öncelikli hareketler aynı sırayla (önce 3'ün üstü 3'e) kesilir (_koruma_asamasi).
    Öncelikli olmayan 2 → 1 adımı koruma açıkken her zaman açıktır. Aynı aşamada önce, öncelikli bir kası o
    seansta 3 doğrudan setin altına düşürmeyen hareket kesilir (_ucun_altina).

    Bütün bunlardan sonra seans hâlâ kullanıcının süresini ya da seans set tavanını aşıyorsa (kısa seansta uzun
    dinlenmeli kuvvet programı gibi) son çare olarak 1 setlik çok eklemli hareket çıkar, önce öncelikli olmayan
    (_son_care); başka bir set kesilebildiği sürece buna gelinmez. Kuvvet hedefinde sıra ana kaldırışa (squat,
    deadlift, bench) gelirse aynı aşamadaki yardımcı çok eklemli hareket çıkar; koruma açıkken bu, öncelikli bir
    kasın en iyi seanstaki doğrudan setini 3'ün altına indirmemeli (_oncelik_korunur), indiriyorsa seçim değişmez.

    aralik: verilirse döngü hedefi bu (kendi programında kişinin haftalık hacmi korunur); supersetler=False ise
    hareket çıkınca süperset atanmaz (kişinin kendi programı süpersetsiz).
    """
    kisisel = kisisel or {}
    aralik = aralik or denetim.dongu_araligi(seviye, seans or len(gunler), len(gunler), zayif, kisisel, koruma)
    sinir = denetim.sure_ust(kisisel)
    set_ust = denetim.seans_set_ust(kisisel, seviye)
    kisisel_var = bool(kisisel.get("set_tavani") or kisisel.get("seans_dk") or kisisel.get("seans_set"))
    oncelikli = {k for b in zayif for k in denetim.BOLGE_KAS.get(b, [])}
    while True:
        haftalik, seanslar, sureler = _durum(gunler)
        adaylar = []
        for gi, (_, liste) in enumerate(gunler):
            asan = {k for k in denetim.KASLAR if seanslar[gi][k] > denetim.SEANS_UST or haftalik[k] > aralik[k][1]}
            cok_set = denetim.seans_seti(liste) > set_ust
            uzun = sureler[gi] > sinir + 1e-9 or cok_set
            zorunlu = kisisel_var or cok_set
            if not asan and not uzun:
                continue
            for hi, h in enumerate(liste):
                kayit = denetim.KAS_KATKI.get(h["Hareket"])
                if not kayit or not (uzun or any(kayit[1].get(k, 0) > 0 for k in asan)):
                    continue
                if koruma:
                    asama = _koruma_asamasi(gunler, h, kayit, zorunlu)
                    if asama is None and uzun and zorunlu:
                        asama = _son_care(gunler, h, kayit)
                    if asama is not None:
                        adaylar.append((asama, _ucun_altina(liste, kayit, oncelikli), kayit[0] == "cok",
                                        -h["Set"], -hi, gi, hi))
                    continue
                if seviye == 1 and _baslangic_ana(h) and (h["Set"] > 2 or zorunlu and h["Set"] == 2):
                    # yeni başlayanda ana hareketler izole hareketler 1 sete indikten sonra kesilir: önce hepsinin
                    # 3. seti, sonra 2. seti (bir hareket 1 sete inerken diğeri 3 sette kalmasın)
                    asama = 1.5 if h["Set"] > 2 else 1.75
                elif h["Set"] > 2:
                    asama = 0
                elif zorunlu and h["Set"] == 2:
                    asama = 1
                elif zorunlu and kayit[0] == "tek" and not _vazgecilmez(gunler, h):
                    asama = 2
                else:
                    asama = _son_care(gunler, h, kayit) if uzun and zorunlu else None
                    if asama is None:
                        continue
                adaylar.append((asama, "⭐" in h["Bölge"], kayit[0] == "cok", -h["Set"], -hi, gi, hi))
        if not adaylar:
            return gunler
        secim = min(adaylar)
        if hedef == "kuvvet" and secim[0] in (7, 8) and _ana_kaldiris(gunler[secim[-2]][1][secim[-1]]):
            yedek = [a for a in adaylar if a[0] == secim[0] and not _ana_kaldiris(gunler[a[-2]][1][a[-1]])
                     and (not koruma or _oncelik_korunur(gunler, gunler[a[-2]][1][a[-1]], oncelikli))]
            secim = min(yedek, default=secim)
        asama, *_, gi, hi = secim
        if asama in (2, 6, 7, 8):   # çıkarma aşamaları (koruma kapalıyken 2, 7 ve 8)
            del gunler[gi][1][hi]
            if supersetler:
                superset_ata(gunler[gi][1])
        else:
            gunler[gi][1][hi]["Set"] -= 1


def hacim_dengele(gunler, seviye, zayif, satir=None, supersetler=False, kisisel=None, seans=None, koruma=False,
                  aralik=None, yer_sirasi=None, art_arda=True):
    """Hedefin altında kalan kaslara set ekler (yerinde değiştirir).

    Her adımda açığı en büyük kas seçilir; o kası doğrudan çalıştıran hareketlerden, eklenen set hiçbir kası
    haftalık üst sınırın ya da seans başına 11 setin üstüne çıkarmıyorsa ve seans süresini ve seans set tavanını
    aşmıyorsa, en az setli olana (eşitlikte en kısa seanstakine) bir set eklenir. Sığmıyorsa o kas olduğu gibi
    kalır. Koruma açıkken öncelikli olmayan kasların hedefi koruma hacmidir ve öncelikli olmayan hareket 2 seti
    geçmez (KORUMA_SET); açık kalırsa yeni hareket eklenir (_hareket_ekle). Koruma açıkken önce öncelikli kasların
    açığı kapatılır, sonra koruma hacmi; öncelikli kasa başka yoldan set eklenemiyorsa öncelikli olmayan setlerden
    yer açılır (_oncelik_takasi).

    aralik: verilirse döngü hedefi bu; yer_sirasi ve art_arda _hareket_ekle'ye gider (kendi programı).
    """
    kisisel = kisisel or {}
    aralik = aralik or denetim.dongu_araligi(seviye, seans or len(gunler), len(gunler), zayif, kisisel, koruma)
    sinir = denetim.sure_ust(kisisel)
    set_ust = denetim.seans_set_ust(kisisel, seviye)
    oncelikli = {k for b in zayif for k in denetim.BOLGE_KAS.get(b, [])} if koruma else set()
    while True:
        haftalik = {k: 0.0 for k in denetim.KASLAR}
        seanslar = [denetim.seans_hacmi(liste) for _, liste in gunler]
        for seans in seanslar:
            for k in denetim.KASLAR:
                haftalik[k] += seans[k]
        sureler = [denetim.seans_suresi(liste) for _, liste in gunler]
        eksikler = sorted((k for k in denetim.KASLAR if haftalik[k] < aralik[k][0]),
                          key=lambda k: (k not in oncelikli, -(aralik[k][0] - haftalik[k]), denetim.KASLAR.index(k)))
        eklendi = False
        for kas in eksikler:
            aday = None
            for gi, (_, liste) in enumerate(gunler):
                for hi, h in enumerate(liste):
                    kayit = denetim.KAS_KATKI.get(h["Hareket"])
                    if not kayit or kayit[1].get(kas, 0) < 1 or h["Set"] >= _set_siniri(h, koruma):
                        continue
                    katki = {m: c for m, c in kayit[1].items() if m in haftalik}
                    if any(haftalik[m] + c > aralik[m][1] or seanslar[gi][m] + c > denetim.SEANS_UST
                           for m, c in katki.items()):
                        continue
                    if sureler[gi] + denetim.set_suresi(h) > sinir + 1e-9 or denetim.seans_seti(liste) + 1 > set_ust:
                        continue
                    anahtar = (h["Set"], sureler[gi], gi, hi)
                    if aday is None or anahtar < aday:
                        aday = anahtar
            if aday:
                gunler[aday[2]][1][aday[3]]["Set"] += 1
                eklendi = True
                break
            if satir and _hareket_ekle(gunler, kas, satir, haftalik, aralik, seanslar, supersetler, kisisel,
                                       koruma, seviye, yer_sirasi, art_arda):
                eklendi = True
                break
            # yeni başlayanda ana hareketin 3. seti korunur; kişi seans süresini ya da set tavanını sınırladıysa ya
            # da öncelikli bölge seçtiyse önce haftalık hedefler (3. set baldır, karın ve kalçanın en az hacmine verilebilir)
            ana_koru = seviye == 1 and not (kisisel.get("seans_set") or kisisel.get("seans_dk") or zayif)
            if _set_aktar(gunler, kas, haftalik, aralik, seanslar, sinir, koruma, ana_koru, supersetler):
                eklendi = True
                break
            if kas in oncelikli and satir and _oncelik_takasi(gunler, kas, satir, haftalik, aralik, seanslar,
                                                               supersetler, kisisel, oncelikli):
                eklendi = True
                break
        if not eklendi:
            return gunler


def _set_aktar(gunler, kas, haftalik, aralik, seanslar, sinir, koruma=False, ana_koru=False, supersetler=True):
    """Seans süresi dolduğu için eksik kasa set eklenemiyorsa aynı seansta hedefinin üstünde kalan bir kastan set
    alınır: veren hareketin çalıştırdığı her kas set alındıktan sonra da hedefinde kalmalı, öncelikli (⭐) hareket
    yalnız öncelikli harekete verir, son setler verilmez; ana_koru açıkken (yeni başlayan, kişisel sınır yok) ana hareketin 3. seti de verilmez. Koruma açıkken alan öncelikli
    olmayan hareket 2 seti geçmez. Eksik kasların açığı her adımda küçüldüğü için döngü biter."""
    eps = 1e-9
    en = None
    acik = aralik[kas][0] - haftalik[kas]
    # önce kası doğrudan çalıştıran hareketler alır; bulunmazsa yarım setle çalıştıranlar açığı adım adım kapatır
    # (ör. kalçaya squat ya da leg press)
    for esik in [min(1, acik)] + ([0.5] if acik > 0.5 + eps else []):
        if en is not None:
            break
        for gi, (_, liste) in enumerate(gunler):
            for hi, h in enumerate(liste):
                kayit = denetim.KAS_KATKI.get(h["Hareket"])
                # yarım setlik açığı yardımcı olarak çalıştıran hareket de kapatabilir (ör. kalçaya squat)
                if not kayit or kayit[1].get(kas, 0) < esik - eps or kayit[1].get(kas, 0) == 0 \
                        or h["Set"] >= _set_siniri(h, koruma):
                    continue
                katki = {m: c for m, c in kayit[1].items() if m in haftalik}
                if any(haftalik[m] + c > aralik[m][1] or seanslar[gi][m] + c > denetim.SEANS_UST for m, c in katki.items()):
                    continue
                for di, d in enumerate(liste):
                    dk = denetim.KAS_KATKI.get(d["Hareket"])
                    # öncelikli (⭐) hareket yalnız öncelikli harekete verir ve öncelikli olmayanların altına inmez
                    yildiz = "⭐" in d["Bölge"]
                    if yildiz and ("⭐" not in h["Bölge"] or d["Set"] - 1 < max(
                            [x["Set"] for x in liste if "⭐" not in x["Bölge"] and x["Bölge"] != "kardiyo"] or [1])):
                        continue
                    if di == hi or not dk or dk[1].get(kas, 0) > 0:
                        continue
                    # tek setli tek eklemli hareket tamamen verilebilir (kasın tek hareketi değilse)
                    if d["Set"] < 2 and (dk[0] != "tek" or _vazgecilmez(gunler, d)):
                        continue
                    if ana_koru and _baslangic_ana(d) and d["Set"] <= 3:
                        continue
                    verir = {m: c for m, c in dk[1].items() if m in haftalik}
                    if any(haftalik[m] - c < aralik[m][0] - eps for m, c in verir.items()):
                        continue
                    deneme = [dict(x) for x in liste]
                    deneme[hi]["Set"] += 1
                    deneme[di]["Set"] -= 1
                    if deneme[di]["Set"] == 0:
                        del deneme[di]
                        if supersetler:
                            superset_ata(deneme)
                    if denetim.seans_suresi(deneme) > sinir + 1e-9:
                        continue
                    fazla = min(haftalik[m] - aralik[m][0] for m in verir) if verir else 0
                    anahtar = (-fazla, h["Set"], gi, hi, di)
                    if en is None or anahtar < en:
                        en = anahtar
    if en is None:
        return False
    *_, gi, hi, di = en
    liste = gunler[gi][1]
    liste[hi]["Set"] += 1
    liste[di]["Set"] -= 1
    if liste[di]["Set"] == 0:
        del liste[di]
        if supersetler:
            superset_ata(liste)
    return True


def _koruma_uygun(liste, yeni, n):
    """Koruma açıkken eklenen hareket seanstaki öncelik düzenini bozmasın: öncelikli (⭐) hareket öncelikli
    olmayanlardan az, öncelikli olmayan hareket öncelikli olanlardan çok set almaz."""
    diger = [h["Set"] for h in liste if h["Bölge"] != "kardiyo" and "⭐" not in h["Bölge"]]
    yildiz = [h["Set"] for h in liste if "⭐" in h["Bölge"]]
    if "⭐" in yeni["Bölge"]:
        return not diger or n >= max(diger)
    return not yildiz or n <= min(yildiz)


def _komsu_agir(gun_adlari, gi, ad, art_arda=True):
    """`ad` ağır bir kalıpsa (squat, kalça menteşesi, yatay itiş; makine ve hafif sürümler hariç) ve döngüde komşu
    günde (son gün ilk günle de komşu) aynı ağır kalıp varsa True. Yedek yollar (ör. leg curl yerine RDL) ağır kalıbı
    Bacak gününün komşusuna koyup Toparlanma ölçütünü bozmasın. gun_adlari: her günün hareket adları.
    art_arda=False: seanslar arasında dinlenme günü var, komşuluk sorun değil (kendi programı, haftada en çok 3)."""
    n = len(gun_adlari)
    kalip = denetim._agir_kaliplar([{"Hareket": ad, "Bölge": ""}])
    if n < 2 or not kalip or not art_arda:
        return False
    return any(kalip & denetim._agir_kaliplar([{"Hareket": a, "Bölge": ""} for a in gun_adlari[j]])
               for j in {(gi - 1) % n, (gi + 1) % n} - {gi})


def _hareket_ekle(gunler, kas, satir, haftalik, aralik, seanslar, supersetler, kisisel=None, koruma=False,
                  seviye=None, yer_sirasi=None, art_arda=True):
    """Kasa yeni bir hareket ekler: hareketin henüz olmadığı, eklenince seans süresini aşmayan en kısa seansa.
    Koruma açıkken seanstaki öncelik düzenini bozacak set sayısıyla eklenmez (_koruma_uygun); her güne eklenebilen
    kas (baldır, karın) için önce, açığı olan başka bir kasın gününe girmeyen seans denenir.

    yer_sirasi(gi, kas): günün sırası (küçük önce) ya da None (bu güne eklenmez); verilmezse kasın kendi günü
    (GUN_KASLARI) önce, baldır ve karın her güne, diğer kaslar başka güne eklenmez."""
    kisisel = kisisel or {}
    baska_eksik = {k for k in denetim.KASLAR if k != kas and k not in HER_GUNE and haftalik[k] < aralik[k][0]} \
        if koruma and kas in HER_GUNE else set()
    anahtar = _yerine(EK_HAREKET[kas], set(kisisel.get("kacinilan") or []), [])
    if not anahtar:
        return False
    yeni = satir(anahtar)
    katki = {m: c for m, c in denetim.KAS_KATKI[yeni["Hareket"]][1].items() if m in haftalik}
    adlar = [[h["Hareket"] for h in l] for _, l in gunler]
    adaylar = []
    for gi, (ad, liste) in enumerate(gunler):
        if ad.startswith("Kardiyo") or any(h["Hareket"] == yeni["Hareket"] for h in liste):
            continue
        if yer_sirasi is None:
            yabanci = kas not in GUN_KASLARI.get(ad, [kas])
            sira = None if yabanci and kas not in HER_GUNE else int(yabanci)
        else:
            sira = yer_sirasi(gi, kas)
        if sira is None or _komsu_agir(adlar, gi, yeni["Hareket"], art_arda):
            continue
        cakisma = bool(baska_eksik & set(GUN_KASLARI.get(ad, [])))
        # Varsayılan set sayısı haftalık ya da seans sınırını aşıyorsa daha az setle dene (en az 1)
        for n in range(yeni["Set"], 0, -1):
            if any(haftalik[m] + c * n > aralik[m][1] or seanslar[gi][m] + c * n > denetim.SEANS_UST
                   for m, c in katki.items()):
                continue
            if koruma and not _koruma_uygun(liste, yeni, n):
                continue
            deneme = [dict(h) for h in liste] + [dict(yeni, Set=n)]
            if denetim.seans_seti(deneme) > denetim.seans_set_ust(kisisel, seviye):
                continue
            if supersetler:
                superset_ata(deneme)
            sure = denetim.seans_suresi(deneme)
            if sure <= denetim.sure_ust(kisisel) + 1e-9:
                adaylar.append((sira, cakisma, sure, gi, n))
                break
    if not adaylar:
        return False
    *_, gi, n = min(adaylar)
    yeni["Set"] = n
    liste = gunler[gi][1]
    liste.insert(_ekleme_yeri(liste, anahtar), yeni)
    if supersetler:
        superset_ata(liste)
    return True


def _ekleme_yeri(liste, anahtar):
    """Eklenen hareketin yeri: çok eklemli hareket öncelikli olmayan ilk tek eklemli hareketten önce, tek eklemli
    hareket seansın sonuna."""
    if HAREKETLER[anahtar][2] in COK_EKLEMLI:
        return next((i for i, h in enumerate(liste)
                     if denetim.KAS_KATKI.get(h["Hareket"], ("cok",))[0] == "tek" and "⭐" not in h["Bölge"]),
                    len(liste))
    return len(liste)


def _oncelik_takasi(gunler, kas, satir, haftalik, aralik, seanslar, supersetler, kisisel, oncelikli):
    """Koruma açıkken büyüme alt hedefinin altında kalan öncelikli kasa yer açar (yerinde değiştirir).

    Yeni hareket seans set tavanı, seans süresi ya da öncelik düzeni (_koruma_uygun) yüzünden eklenemiyorsa o
    seansta öncelikli olmayan 2 setlik hareketler 1 sete iner (önce tek eklemli, sonra seansta sondaki) ve öncelikli
    hareket 3 setle (ONCELIKLI_SET) eklenir; 3 set sığmıyorsa seanstaki öncelikli olmayan en çok set kadar setle.
    Bu, tasma_duzelt'in kesme sırasıyla aynı: öncelikli olmayan 2 → 1, öncelikli 3 → 2'den önce gelir. Kesilen set
    sayısı eklenen seti geçmez. Kesilen hareket o kası çalıştırmaz, vazgeçilmez değildir (_vazgecilmez), hiçbir kası
    haftalık alt hedefinin altına indirmez, bir kası döngüde doğrudan çalışmaz hale getirmez ve öncelikli bir kasın
    seanstaki 3 doğrudan setini bozmaz (_ucun_altina). Seans set tavanı, seans süresi, haftalık üst sınır ve seans
    başına 11 set aşılmaz. Seans seçimi _hareket_ekle'deki gibi (kasın kendi günü önce), sonra çok set, az kesme.
    """
    eps = 1e-9
    anahtar = _yerine(EK_HAREKET[kas], set(kisisel.get("kacinilan") or []), [])
    if not anahtar:
        return False
    yeni = satir(anahtar)
    if "⭐" not in yeni["Bölge"]:
        return False
    katki = {m: c for m, c in denetim.KAS_KATKI[yeni["Hareket"]][1].items() if m in haftalik}
    baska_eksik = {k for k in denetim.KASLAR if k != kas and k not in HER_GUNE and haftalik[k] < aralik[k][0]} \
        if kas in HER_GUNE else set()
    sinir, set_ust = denetim.sure_ust(kisisel), denetim.seans_set_ust(kisisel)
    hedef_set = min(ONCELIKLI_SET, yeni["Set"])
    adlar = [[h["Hareket"] for h in l] for _, l in gunler]
    adaylar = []
    for gi, (ad, liste) in enumerate(gunler):
        if ad.startswith("Kardiyo") or any(h["Hareket"] == yeni["Hareket"] for h in liste):
            continue
        yabanci = kas not in GUN_KASLARI.get(ad, [kas])
        if yabanci and kas not in HER_GUNE or _komsu_agir(adlar, gi, yeni["Hareket"]):
            continue
        cakisma = bool(baska_eksik & set(GUN_KASLARI.get(ad, [])))
        deneme = [dict(h) for h in liste]
        hafta, seans, kesilen, yedek = dict(haftalik), dict(seanslar[gi]), [], None
        while len(kesilen) < hedef_set:
            en = None
            for hi, h in enumerate(deneme):
                kayit = denetim.KAS_KATKI.get(h["Hareket"])
                if not kayit or h["Bölge"] == "kardiyo" or "⭐" in h["Bölge"] or h["Set"] != KORUMA_SET \
                        or kayit[1].get(kas, 0) > 0 or _vazgecilmez(gunler, liste[hi]):
                    continue
                verir = {m: c for m, c in kayit[1].items() if m in hafta}
                if any(hafta[m] - c < aralik[m][0] - eps for m, c in verir.items()):
                    continue
                # kas bu seansta doğrudan çalışmaz hale geliyorsa döngüde başka bir seansta çalışmalı (frekans)
                if any(seans[m] >= 1 > seans[m] - c and not any(s[m] >= 1 for gj, s in enumerate(seanslar) if gj != gi)
                       for m, c in verir.items()):
                    continue
                if _ucun_altina(deneme, kayit, oncelikli):
                    continue
                sira = (kayit[0] == "cok", -hi)
                if en is None or sira < en[0]:
                    en = (sira, hi, verir)
            if en is None:
                break
            _, hi, verir = en
            deneme[hi]["Set"] -= 1
            for m, c in verir.items():
                hafta[m] -= c
                seans[m] -= c
            kesilen.append(hi)
            en_cok = max(h["Set"] for h in deneme if h["Bölge"] != "kardiyo" and "⭐" not in h["Bölge"])
            sigan = None
            for n in sorted({hedef_set, en_cok}, reverse=True):
                if n < en_cok or len(kesilen) > n or any(
                        hafta[m] + c * n > aralik[m][1] or seans[m] + c * n > denetim.SEANS_UST for m, c in katki.items()):
                    continue
                sonuc = [dict(h) for h in deneme]
                sonuc.insert(_ekleme_yeri(sonuc, anahtar), dict(yeni, Set=n))
                if supersetler:
                    superset_ata(sonuc)
                sure = denetim.seans_suresi(sonuc)
                if denetim.seans_seti(sonuc) <= set_ust and sure <= sinir + 1e-9:
                    sigan = (yabanci, cakisma, -n, len(kesilen), sure, gi, n, tuple(kesilen))
                    break
            if sigan and sigan[-2] == hedef_set:
                yedek = sigan
                break
            yedek = yedek or sigan
        if yedek:
            adaylar.append(yedek)
    if not adaylar:
        return False
    *_, gi, n, kesilen = min(adaylar)
    liste = gunler[gi][1]
    for hi in kesilen:
        liste[hi]["Set"] -= 1
    yeni["Set"] = n
    liste.insert(_ekleme_yeri(liste, anahtar), yeni)
    if supersetler:
        superset_ata(liste)
    return True


def mezosiklus(seviye):
    """Başlangıç seviyesinde tükenişe en fazla 2 tekrar kala yaklaşılır (form öncelikli)."""
    haftalar = []
    for h in MEZOSIKLUS:
        h = dict(h)
        if seviye == 1 and not h.get("deload"):
            h["rir"] = max(h["rir"], 2)
            if h["hafta"] >= 3:
                h["aciklama"] = "Setleri tükenişe 2 tekrar kala bitir; her hafta tekrar ya da ağırlık ekle."
        haftalar.append(h)
    return haftalar


def toplam_set(tablo):
    return int(tablo.loc[tablo["Bölge"] != "kardiyo", "Set"].sum())
