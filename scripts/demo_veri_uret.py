"""SİMÜLASYON: Canlı veri hattını gerçek kullanıcı gelmeden test etmek için sahte kullanıcı üretir.

Bu veriler GERÇEK DEĞİLDİR; sunumda ve raporda "simülasyon" olarak belirtilmelidir.
Kullanım:  python scripts/demo_veri_uret.py --adet 400
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atafit import db  # noqa: E402


def sahte_kullanici(rng):
    erkek = rng.random() < 0.6
    yil = float(np.clip(rng.exponential(2.5), 0, 20).round(1))
    deneyim = np.log1p(yil)                                   # 0 → ~3
    boy = rng.normal(1.77 if erkek else 1.64, 0.07)
    yag = float(np.clip(rng.normal((24 if erkek else 31) - 3.5 * deneyim, 4), 6, 45))
    kilo = float(np.clip(rng.normal(22.5 + 1.2 * deneyim, 3) * boy ** 2, 45, 140))
    gun = int(np.clip(round(rng.normal(2.5 + 0.8 * deneyim, 1)), 1, 7))
    carpan = 1.0 if erkek else 0.65
    oran = lambda taban, artis: max(0.2, carpan * (taban + artis * deneyim + rng.normal(0, 0.18)))
    olcum = {
        "yas": int(np.clip(rng.normal(29, 8), 16, 65)), "cinsiyet": "Erkek" if erkek else "Kadın",
        "kilo": round(kilo, 1), "boy": round(boy, 2), "yag_orani": round(yag, 1),
        "dinlenik_nabiz": round(float(np.clip(rng.normal(72 - 4 * deneyim, 7), 45, 100))),
        "haftalik_gun": gun,
        # deneyimli sporcular ağır setler arasında daha uzun dinlenir
        "dinlenme_sn": int(np.clip(rng.normal(55 + 25 * deneyim, 25), 20, 300) // 15 * 15),
        "su": round(float(np.clip(rng.normal(2.2 + 0.2 * deneyim, 0.5), 0.8, 5)), 1), "spor_yili": yil,
        "bench_kg": round(oran(0.55, 0.30) * kilo / 2.5) * 2.5, "bench_tekrar": int(rng.integers(1, 9)),
        "squat_kg": round(oran(0.75, 0.40) * kilo / 2.5) * 2.5, "squat_tekrar": int(rng.integers(1, 9)),
    }
    if rng.random() < 0.7:
        olcum.update(deadlift_kg=round(oran(0.95, 0.45) * kilo / 2.5) * 2.5, deadlift_tekrar=int(rng.integers(1, 6)))
    return olcum


def uret(adet, con=None, tohum=0):
    con = con or db.baglan()
    rng = np.random.default_rng(tohum)
    for _ in range(adet):
        kid = db.kullanici_olustur(con, riza_saglik=rng.random() < 0.5, riza_egitim=rng.random() < 0.85)
        db.olcum_ekle(con, kid, sahte_kullanici(rng))
    return con


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--adet", type=int, default=400)
    ap.add_argument("--tohum", type=int, default=0)
    a = ap.parse_args()
    uret(a.adet, tohum=a.tohum)
    print(f"{a.adet} SİMÜLASYON kullanıcısı eklendi.")
