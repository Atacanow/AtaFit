"""Seviye, hedef ve zayıf bölgelere göre haftalık program üretici.

İlkeler (gerçek antrenman programlarından derlendi):
- Düşük hacim, yüksek yoğunluk: her harekette 2 çalışma seti (ısınma setleri hariç),
  baldır ve karında 3 set. Bir antrenman toplam 12-18 çalışma setini geçmez.
- Tekrar aralığı hareketin rolüne göre değişir: ağır çok eklemli hareketler düşük tekrar,
  izole ve küçük kas hareketleri daha yüksek tekrar.
- Sıra: önce ağır temel hareket, sonra yardımcı, en son izole hareketler.
- Bölünme: İtiş / Çekiş / Bacak, haftada 6 güne kadar; başlangıç seviyesinde tüm vücut.
"""
import pandas as pd

BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"]

# anahtar: (ad, bölge, rol, başlangıç seviyesinde kullanılacak daha güvenli alternatif)
# roller: ana = ağır çok eklemli, yardimci = çok eklemli, izole = tek eklemli, kucuk = küçük kas / dayanıklılık
HAREKETLER = {
    "bench":        ("Bench press", "göğüs", "ana", "Makinede göğüs press"),
    "incline":      ("Incline bench press", "göğüs", "yardimci", "Incline dumbbell press"),
    "fly":          ("Fly (makine veya kablo)", "göğüs", "izole", None),
    "omuz_press":   ("Smith machine shoulder press", "omuz", "yardimci", "Makinede omuz press"),
    "lateral":      ("Lateral raise", "omuz", "kucuk", None),
    "delt_fly":     ("Arka omuz fly (reverse fly)", "omuz", "izole", None),
    "skull":        ("Skull crusher", "kol", "izole", "Kablo overhead triceps extension"),
    "pushdown":     ("Triceps pushdown", "kol", "izole", None),
    "deadlift":     ("Deadlift", "sırt", "ana", "Back extension"),
    "lat":          ("Lat pulldown", "sırt", "yardimci", None),
    "lat_dar":      ("Close grip lat pulldown", "sırt", "yardimci", None),
    "row":          ("Row", "sırt", "yardimci", "Oturarak kablo row"),
    "preacher":     ("Preacher curl", "kol", "izole", None),
    "barbell_curl": ("Barbell curl", "kol", "izole", "Dumbbell curl"),
    "hammer":       ("Hammer curl", "kol", "kucuk", None),
    "wrist":        ("Wrist curl", "kol", "kucuk", None),
    "squat":        ("Squat", "bacak", "ana", "Leg press"),
    "leg_press":    ("Leg press", "bacak", "yardimci", None),
    "leg_ext":      ("Leg extension", "bacak", "izole", None),
    "leg_curl":     ("Leg curl", "bacak", "izole", None),
    "adductor":     ("Hip adductor", "kalça", "izole", None),
    "hip_thrust":   ("Hip thrust", "kalça", "yardimci", "Glute bridge"),
    "calf":         ("Calf raise", "baldır", "kucuk", None),
    "karin":        ("Sehpada karın (crunch)", "karın", "kucuk", None),
    "boyun":        ("Boyun egzersizi", "boyun", "kucuk", None),
    "kardiyo":      ("Kardiyo (orta tempo)", "kardiyo", "kardiyo", None),
}

# Rolüne ve hedefe göre tekrar aralığı
TEKRAR = {
    "kas_kazanimi": {"ana": "4-6", "yardimci": "6-8", "izole": "8-10", "kucuk": "10-14"},
    "kuvvet":       {"ana": "3-5", "yardimci": "5-7", "izole": "8-10", "kucuk": "10-12"},
    "yag_yakma":    {"ana": "6-8", "yardimci": "8-10", "izole": "10-12", "kucuk": "12-15"},
    "genel_saglik": {"ana": "8-10", "yardimci": "8-12", "izole": "10-12", "kucuk": "12-15"},
}
DINLENME = {
    "kas_kazanimi": {"ana": "2-3 dk", "yardimci": "2 dk", "izole": "90 sn", "kucuk": "60 sn"},
    "kuvvet":       {"ana": "3-5 dk", "yardimci": "2-3 dk", "izole": "90 sn", "kucuk": "60 sn"},
    "yag_yakma":    {"ana": "2 dk", "yardimci": "90 sn", "izole": "60 sn", "kucuk": "45 sn"},
    "genel_saglik": {"ana": "2 dk", "yardimci": "90 sn", "izole": "60 sn", "kucuk": "60 sn"},
}
UC_SETLIK = {"calf", "karin"}          # baldır ve karın daha fazla set kaldırır
TUKENISE_KADAR = {"lateral"}           # orta ve ileri seviyede son set tükenişe kadar

GUNLER = {
    "Çekiş A": ["lat", "lat_dar", "row", "preacher", "barbell_curl", "hammer", "wrist"],
    "Çekiş B": ["deadlift", "lat", "row", "lat_dar", "preacher", "hammer", "leg_ext", "calf"],
    "İtiş A": ["bench", "incline", "fly", "omuz_press", "lateral", "delt_fly", "skull", "pushdown"],
    "İtiş B": ["bench", "incline", "fly", "omuz_press", "lateral", "delt_fly", "skull", "pushdown", "preacher"],
    "Bacak": ["squat", "leg_ext", "leg_curl", "adductor", "calf", "boyun"],
    "Kardiyo, karın, boyun": ["kardiyo", "karin", "boyun"],
    "Tüm vücut A": ["squat", "bench", "row", "omuz_press", "leg_curl", "pushdown", "karin"],
    "Tüm vücut B": ["deadlift", "lat", "incline", "leg_press", "lateral", "barbell_curl", "calf"],
    "Tüm vücut C": ["leg_press", "incline", "lat_dar", "leg_ext", "lateral", "hammer", "karin"],
}
SPLITLER = {
    1: {2: ["Tüm vücut A", "Tüm vücut B"], 3: ["Tüm vücut A", "Tüm vücut B", "Tüm vücut C"]},
    2: {2: ["Tüm vücut A", "Tüm vücut B"],
        3: ["Çekiş A", "İtiş A", "Bacak"],
        4: ["Çekiş A", "İtiş A", "Bacak", "Kardiyo, karın, boyun"],
        5: ["Çekiş A", "İtiş A", "Bacak", "Çekiş B", "İtiş B"],
        6: ["Çekiş A", "İtiş A", "Çekiş B", "Kardiyo, karın, boyun", "İtiş B", "Bacak"]},
}
# Zayıf bölge haftada hiç çalışmıyorsa eklenecek hareket
ZAYIF_EK = {"göğüs": "incline", "sırt": "row", "omuz": "lateral", "kol": "hammer",
            "bacak": "leg_press", "kalça": "hip_thrust", "karın": "karin", "baldır": "calf"}

HEDEF_AYAR = {
    "yag_yakma": dict(ad="Yağ yakma",
                      kardiyo="Haftada 3-4 kez 30-40 dk orta tempo (konuşabileceğin hızda) + günlük 8-10 bin adım"),
    "kas_kazanimi": dict(ad="Kas kazanımı", kardiyo="Haftada 2 kez 20-30 dk hafif kardiyo (kalp sağlığı için)"),
    "kuvvet": dict(ad="Kuvvet", kardiyo="Haftada 2 kez 20 dk hafif kardiyo"),
    "genel_saglik": dict(ad="Genel sağlık", kardiyo="Haftada 150 dk orta yoğunlukta aktivite (WHO önerisi)"),
}


def _satir(anahtar, seviye, hedef, zayif):
    ad, bolge, rol, kolay = HAREKETLER[anahtar]
    if rol == "kardiyo":
        return {"Bölge": "kardiyo", "Hareket": ad, "Set": 1, "Tekrar": "30 dk", "Dinlenme": "–"}
    if seviye == 1 and kolay:
        ad = kolay
    setler = (3 if anahtar in UC_SETLIK else 2) + (1 if bolge in zayif else 0)
    tekrar = "tükenişe kadar" if anahtar in TUKENISE_KADAR and seviye >= 2 else TEKRAR[hedef][rol]
    return {"Bölge": bolge + (" ⭐" if bolge in zayif else ""), "Hareket": ad, "Set": setler,
            "Tekrar": tekrar, "Dinlenme": DINLENME[hedef][rol]}


def program_olustur(seviye, hedef, haftalik_gun, zayif_bolgeler=()):
    gun = int(min(max(haftalik_gun, 2), 6))
    bolunme = SPLITLER[1 if seviye == 1 else 2]
    gun = min(gun, max(bolunme))
    zayif = [b for b in zayif_bolgeler if b in BOLGELER]

    gunler = [(ad, list(GUNLER[ad])) for ad in bolunme[gun]]
    # Zayıf bölge hafta içinde hiç çalışmıyorsa, en az setli antrenman gününe ekle
    for b in zayif:
        if not any(HAREKETLER[k][1] == b for _, liste in gunler for k in liste):
            kaldirma_gunleri = [g for g in gunler if g[0] != "Kardiyo, karın, boyun"]
            hedef_gun = min(kaldirma_gunleri, key=lambda g: len(g[1]))
            hedef_gun[1].append(ZAYIF_EK[b])

    program = [(ad, pd.DataFrame([_satir(k, seviye, hedef, zayif) for k in liste])) for ad, liste in gunler]
    return program, HEDEF_AYAR[hedef]


def toplam_set(tablo):
    return int(tablo.loc[tablo["Bölge"] != "kardiyo", "Set"].sum())
