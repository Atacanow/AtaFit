"""Her eğitim turunda otomatik keşifçi veri analizi (EDA) raporu üretir."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from .ayarlar import SEVIYE_ADLARI
from .veri import HEDEF


def eda_raporu(df, ozellikler, klasor):
    """Özet istatistik, sınıf dengesi, korelasyon ve grafikleri klasöre yazar; özet sözlüğü döndürür."""
    klasor.mkdir(parents=True, exist_ok=True)
    sayisal = [c for c in ozellikler if c != "cinsiyet"]
    sinif = df[HEDEF].value_counts().sort_index()
    korelasyon = df[sayisal + [HEDEF]].corr()[HEDEF].drop(HEDEF)

    ozet = {
        "ornek_sayisi": int(len(df)),
        "kaynaklar": df["kaynak"].value_counts().to_dict() if "kaynak" in df else {},
        "sinif_dagilimi": {SEVIYE_ADLARI[int(k)]: int(v) for k, v in sinif.items()},
        "azinlik_orani": round(float(sinif.min() / sinif.sum()), 3),
        "hedefle_korelasyon": korelasyon.round(3).sort_values(key=abs, ascending=False).to_dict(),
        "tanimlayici": df[sayisal].describe().round(2).to_dict(),
        "yuksek_korelasyonlu_ciftler": [
            (a, b, round(float(r), 3))
            for i, a in enumerate(sayisal) for b in sayisal[i + 1:]
            if abs(r := df[a].corr(df[b])) > 0.8
        ],
    }
    (klasor / "eda.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2))

    etiket = df[HEDEF].map(SEVIYE_ADLARI)
    sira = list(SEVIYE_ADLARI.values())

    fig, axes = plt.subplots(2, (len(sayisal) + 1) // 2, figsize=(4 * ((len(sayisal) + 1) // 2), 7))
    for ax, sutun in zip(axes.ravel(), sayisal):
        sns.boxplot(x=etiket, y=df[sutun], order=sira, ax=ax)
        ax.set_xlabel(""); ax.set_title(sutun)
    for ax in axes.ravel()[len(sayisal):]:
        ax.axis("off")
    fig.tight_layout(); fig.savefig(klasor / "seviyeye_gore_ozellikler.png", dpi=100); plt.close(fig)

    fig = plt.figure(figsize=(9, 7))
    sns.heatmap(df[sayisal + [HEDEF]].corr(), annot=True, fmt=".2f", cmap="RdBu_r", center=0)
    plt.title("Korelasyon matrisi"); fig.tight_layout(); fig.savefig(klasor / "korelasyon.png", dpi=100); plt.close(fig)
    return ozet
