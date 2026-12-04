"""Yağ oranı tahmini (US Navy) ve ACE kategorileri."""
import math


def yag_orani_navy(cinsiyet, boy_cm, boyun_cm, bel_cm, kalca_cm=None):
    if cinsiyet.lower().startswith("e"):
        return 495 / (1.0324 - 0.19077 * math.log10(bel_cm - boyun_cm) + 0.15456 * math.log10(boy_cm)) - 450
    if kalca_cm is None:
        raise ValueError("Kadınlar için kalça ölçüsü gerekli.")
    return 495 / (1.29579 - 0.35004 * math.log10(bel_cm + kalca_cm - boyun_cm) + 0.22100 * math.log10(boy_cm)) - 450

def yag_kategorisi(cinsiyet, yag):
    # ACE (American Council on Exercise) sınıflaması
    sinirlar = [(5, "Esansiyel yağ"), (13, "Atletik"), (17, "Fitness"), (24, "Ortalama"), (999, "Yüksek")] \
        if cinsiyet.lower().startswith("e") else \
        [(13, "Esansiyel yağ"), (20, "Atletik"), (24, "Fitness"), (31, "Ortalama"), (999, "Yüksek")]
    return next(ad for sinir, ad in sinirlar if yag <= sinir)
