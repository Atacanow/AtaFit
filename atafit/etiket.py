"""Canlı veri için objektif seviye etiketi.

Kullanıcıya "seviyen ne?" diye sormak yanlı etiket üretir. Bunun yerine temel
kaldırışlardaki tahmini 1 tekrar maksimumu (1RM) vücut ağırlığına bölünür ve
yaygın kuvvet standartlarına göre seviye belirlenir. Eşikler yaklaşıktır,
gerçek veri biriktikçe gözden geçirilmelidir.
"""
import math

# (orta seviye alt sınırı, ileri seviye alt sınırı)  — 1RM / vücut ağırlığı
ESIKLER = {
    "Male":   {"bench": (0.75, 1.25), "squat": (1.00, 1.75), "deadlift": (1.25, 2.00)},
    "Female": {"bench": (0.50, 0.85), "squat": (0.75, 1.25), "deadlift": (1.00, 1.50)},
}


def bir_tekrar_max(agirlik, tekrar=1):
    """Epley formülü. 10 tekrardan fazlası güvenilir değil, None döner."""
    if agirlik is None or tekrar is None or agirlik <= 0 or not 1 <= tekrar <= 10:
        return None
    return agirlik if tekrar == 1 else agirlik * (1 + tekrar / 30)


def seviye_etiketi(cinsiyet, kilo, kaldirislar):
    """kaldirislar: {"bench": (agirlik, tekrar), ...}. En az 1 geçerli kaldırış gerekir."""
    cins = "Male" if str(cinsiyet).lower().startswith(("m", "e")) else "Female"
    puanlar = []
    for hareket, (orta, ileri) in ESIKLER[cins].items():
        deger = kaldirislar.get(hareket)
        if not deger:
            continue
        rm = bir_tekrar_max(*deger)
        if rm is None:
            continue
        oran = rm / kilo
        puanlar.append(1 if oran < orta else 2 if oran < ileri else 3)
    if not puanlar:
        return None
    return int(math.floor(sum(puanlar) / len(puanlar) + 0.5))
