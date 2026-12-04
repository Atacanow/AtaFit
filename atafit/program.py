"""Seviye, hedef ve zayıf bölgelere göre haftalık program üretici."""
import pandas as pd

BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"]

HAREKETLER = {  # seviye 1 → makine/temel, seviye 2-3 → serbest ağırlık
    "göğüs":  {1: ["Makinede göğüs press", "Şınav (diz destekli olabilir)", "Pec-deck"],
               2: ["Bench press", "Eğimli dumbbell press", "Kablo crossover"]},
    "sırt":   {1: ["Lat pulldown", "Oturarak kablo row", "Back extension"],
               2: ["Barfiks / ağırlıklı barfiks", "Barbell row", "Tek kol dumbbell row"]},
    "omuz":   {1: ["Makinede omuz press", "Dumbbell yana açış", "Face pull"],
               2: ["Ayakta overhead press", "Kablo yana açış", "Reverse pec-deck"]},
    "kol":    {1: ["Dumbbell curl", "Kablo triceps pushdown"],
               2: ["Barbell curl", "Hammer curl", "Close-grip bench", "Overhead triceps extension"]},
    "bacak":  {1: ["Leg press", "Goblet squat", "Leg curl", "Leg extension"],
               2: ["Back squat", "Romanian deadlift", "Bulgarian split squat", "Leg curl"]},
    "kalça":  {1: ["Glute bridge", "Kablo kickback"],
               2: ["Hip thrust", "Sumo deadlift"]},
    "karın":  {1: ["Plank", "Dead bug"],
               2: ["Hanging leg raise", "Ab wheel", "Pallof press"]},
    "baldır": {1: ["Makinede calf raise"],
               2: ["Ayakta calf raise", "Oturarak calf raise"]},
}

SPLITLER = {
    2: [("Full Body A", ["bacak", "göğüs", "sırt", "omuz", "karın"]),
        ("Full Body B", ["bacak", "kalça", "sırt", "göğüs", "kol"])],
    3: [("Full Body A", ["bacak", "göğüs", "sırt", "karın"]),
        ("Full Body B", ["kalça", "omuz", "sırt", "kol"]),
        ("Full Body C", ["bacak", "göğüs", "omuz", "baldır"])],
    4: [("Üst Vücut A", ["göğüs", "sırt", "omuz", "kol"]),
        ("Alt Vücut A", ["bacak", "kalça", "baldır", "karın"]),
        ("Üst Vücut B", ["sırt", "göğüs", "omuz", "kol"]),
        ("Alt Vücut B", ["kalça", "bacak", "baldır", "karın"])],
    5: [("İtiş (Push)", ["göğüs", "omuz", "kol"]),
        ("Çekiş (Pull)", ["sırt", "kol", "karın"]),
        ("Bacak", ["bacak", "kalça", "baldır"]),
        ("Üst Vücut", ["göğüs", "sırt", "omuz"]),
        ("Alt Vücut", ["kalça", "bacak", "karın"])],
    6: [("İtiş A", ["göğüs", "omuz", "kol"]), ("Çekiş A", ["sırt", "kol", "karın"]), ("Bacak A", ["bacak", "kalça", "baldır"]),
        ("İtiş B", ["omuz", "göğüs", "kol"]), ("Çekiş B", ["sırt", "kol", "karın"]), ("Bacak B", ["kalça", "bacak", "baldır"])],
}

HEDEF_AYAR = {
    "yag_yakma":   dict(ad="Yağ yakma",    tekrar="12-15", dinlenme="45-60 sn",
                        kardiyo="Haftada 3-4 kez 30-40 dk orta tempo (konuşabileceğin hızda) + günlük 8-10 bin adım"),
    "kas_kazanimi":dict(ad="Kas kazanımı", tekrar="8-12",  dinlenme="60-90 sn",
                        kardiyo="Haftada 2 kez 20 dk hafif kardiyo (kalp sağlığı için)"),
    "kuvvet":      dict(ad="Kuvvet",       tekrar="3-6 (ana hareket), 8-10 (yardımcı)", dinlenme="2-3 dk",
                        kardiyo="Haftada 2 kez 20 dk hafif kardiyo"),
    "genel_saglik":dict(ad="Genel sağlık", tekrar="10-12", dinlenme="60 sn",
                        kardiyo="Haftada 150 dk orta yoğunlukta aktivite (WHO önerisi)"),
}
SET_SAYISI = {1: 2, 2: 3, 3: 4}

def program_olustur(seviye, hedef, haftalik_gun, zayif_bolgeler=()):
    gun = int(min(max(haftalik_gun, 2), 6))
    if seviye == 1: gun = min(gun, 3)                 # başlangıçta en fazla 3 gün full body
    ayar, setler, kademe = HEDEF_AYAR[hedef], SET_SAYISI[seviye], 1 if seviye == 1 else 2
    zayif = [b for b in zayif_bolgeler if b in BOLGELER]
    program, kullanim = [], {b: 0 for b in BOLGELER}
    taban = 2 if gun >= 5 else 1                         # 5-6 günlük split'te bölge başına daha fazla hareket
    for gun_adi, bolgeler in SPLITLER[gun]:
        bolgeler = sorted(bolgeler, key=lambda b: b not in zayif)   # zayıf bölgeler güne önce başlar
        hareketler = []
        for b in bolgeler:
            liste = HAREKETLER[b][kademe]
            adet = taban + (1 if b in zayif else 0)
            for j in range(adet):
                if len(hareketler) >= 7: break           # günde en fazla 7 hareket
                h = liste[(kullanim[b] + j) % len(liste)] # A/B günlerinde farklı hareketler
                if any(x["Hareket"] == h for x in hareketler): continue
                hareketler.append({"Bölge": b + (" ⭐" if b in zayif else ""), "Hareket": h,
                                   "Set": setler + (1 if b in zayif else 0), "Tekrar": ayar["tekrar"],
                                   "Dinlenme": ayar["dinlenme"]})
            kullanim[b] += adet
        program.append((gun_adi, pd.DataFrame(hareketler)))
    return program, ayar
