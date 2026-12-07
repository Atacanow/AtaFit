"""Ödevin EDA ve model testi çıktılarını repoda görünür `sonuclar/` klasörüne yazar.

Kullanım:
    python -m atafit.sonuclar

Veri `data/gym_members_exercise_tracking.csv` dosyasından okunur. Eğitim hattıyla (atafit.egitim) aynı
ön işleme, aynı %80 / %20 ayrım (random_state=42) ve aynı model kullanılır; böylece buradaki test sonuçları
sitedeki modelin sonuçlarıdır. Test bölümü yalnızca en sonda, değerlendirmede kullanılır.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import ConfusionMatrixDisplay, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import label_binarize

from . import ayarlar
from . import model as M
from .eda import eda_raporu
from .veri import HEDEF, OZ_TEMEL, kaggle_yukle, on_isle

KLASOR = ayarlar.KOK / "sonuclar"
ADLAR = {1: "Başlangıç", 2: "Orta", 3: "İleri"}
SUTUN_ADI = {1: "baslangic", 2: "orta", 3: "ileri"}
TURKCE = {"yas": "Yaş", "kilo": "Kilo (kg)", "boy": "Boy (m)", "bmi": "BMI", "yag_orani": "Yağ oranı (%)",
          "dinlenik_nabiz": "Dinlenik nabız", "haftalik_gun": "Haftalık gün", "su": "Su (L)",
          "seans_suresi": "Seans süresi (saat)", "max_nabiz": "En yüksek nabız", "ort_nabiz": "Ortalama nabız",
          "kalori": "Kalori"}


def eda_cikar(ham, df):
    """Ham veri üzerinde keşifsel analiz: sınıf dengesi, dağılımlar, korelasyon, sızıntı kontrolü."""
    k = KLASOR / "eda"
    ozet = eda_raporu(df, OZ_TEMEL, k)          # eda.json, seviyeye_gore_ozellikler.png, korelasyon.png
    sns.set_theme(style="whitegrid")
    etiket = df[HEDEF].map(ADLAR)
    sira = list(ADLAR.values())

    fig, ax = plt.subplots(figsize=(6, 4))
    sayim = etiket.value_counts().reindex(sira)
    ax.bar(sira, sayim.values, color=["#4c78a8", "#f58518", "#54a24b"])
    for i, v in enumerate(sayim.values):
        ax.text(i, v + 6, f"{v} (%{100 * v / len(df):.0f})", ha="center")
    ax.set_title("Sınıf dağılımı (973 kişi)"); ax.set_ylabel("Kişi")
    fig.tight_layout(); fig.savefig(k / "sinif_dagilimi.png", dpi=110); plt.close(fig)

    sayisal = [c for c in OZ_TEMEL if c != "cinsiyet"]
    fig, axes = plt.subplots(2, 4, figsize=(16, 7))
    for ax, s in zip(axes.ravel(), sayisal):
        sns.histplot(df, x=s, hue=etiket, hue_order=sira, element="step", stat="density", common_norm=False, ax=ax)
        ax.set_title(TURKCE.get(s, s)); ax.set_xlabel(""); ax.set_ylabel("Yoğunluk")
        if ax.get_legend():
            ax.get_legend().set_title("")
    fig.suptitle("Değişkenlerin seviyeye göre dağılımı")
    fig.tight_layout(); fig.savefig(k / "dagilimlar.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    pd.crosstab(df["cinsiyet"], etiket)[sira].plot.bar(ax=ax, rot=0)
    ax.set_title("Cinsiyete göre seviye"); ax.set_xlabel(""); ax.set_ylabel("Kişi"); ax.legend(title="")
    fig.tight_layout(); fig.savefig(k / "cinsiyet.png", dpi=110); plt.close(fig)

    # Sızıntı kontrolü: modelde olmayan seans süresi seviyeyi neredeyse tek başına ayırıyor
    fig, ax = plt.subplots(figsize=(6, 4))
    sns.boxplot(x=ham["Experience_Level"].map(ADLAR), y=ham["Session_Duration (hours)"], order=sira, ax=ax)
    ax.set_title("Seans süresi seviyeyi neredeyse tek başına ayırıyor (modelden çıkarıldı)")
    ax.set_xlabel(""); ax.set_ylabel("Seans süresi (saat)")
    fig.tight_layout(); fig.savefig(k / "sizinti_seans_suresi.png", dpi=110); plt.close(fig)

    aykiri = {}
    for s in sayisal:
        q1, q3 = df[s].quantile([0.25, 0.75])
        aykiri[s] = int(((df[s] < q1 - 1.5 * (q3 - q1)) | (df[s] > q3 + 1.5 * (q3 - q1))).sum())
    ozet["aykiri_deger_iqr"] = aykiri
    ozet["eksik_deger"] = int(ham.isna().sum().sum())
    ozet["tekrar_eden_satir"] = int(ham.duplicated().sum())
    ozet["seviyeye_gore_ortalama"] = df.groupby(HEDEF)[sayisal].mean().round(2).rename(index=ADLAR).to_dict("index")
    (k / "eda.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf8")
    return ozet


def model_test(df):
    """Eğitim bölümünde 5 katlı CV ile ayar seçer, ayrılmış test bölümünde bir kez ölçer."""
    egitim, test = train_test_split(df, test_size=0.2, stratify=df[HEDEF], random_state=ayarlar.RANDOM_STATE)
    model, bilgi = M.egit(egitim[OZ_TEMEL], egitim[HEDEF], OZ_TEMEL)
    m = M.degerlendir(model, test[OZ_TEMEL], test[HEDEF], df[OZ_TEMEL], df[HEDEF])
    m.update(bilgi)
    m["egitim_sayisi"], m["test_sayisi"] = len(egitim), len(test)
    m["egitim_dogruluk"] = round(float((model.predict(egitim[OZ_TEMEL]) == egitim[HEDEF]).mean()), 4)
    k = KLASOR / "model"
    k.mkdir(parents=True, exist_ok=True)

    olas = model.predict_proba(test[OZ_TEMEL])
    tahmin = model.predict(test[OZ_TEMEL])
    tablo = test[OZ_TEMEL].copy()
    tablo.insert(0, "satir", test.index)
    tablo["gercek"] = test[HEDEF].map(ADLAR).values
    tablo["tahmin"] = pd.Series(tahmin).map(ADLAR).values
    tablo["dogru"] = tablo["gercek"] == tablo["tahmin"]
    tablo["bmi"] = tablo["bmi"].round(2)
    for i, s in enumerate(model.classes_):
        tablo[f"olasilik_{SUTUN_ADI[s]}"] = olas[:, i].round(4)
    tablo.to_csv(k / "test_tahminleri.csv", index=False, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(5, 4.5))
    ConfusionMatrixDisplay.from_predictions(test[HEDEF].map(ADLAR), pd.Series(tahmin).map(ADLAR),
                                            labels=list(ADLAR.values()), cmap="Blues", colorbar=False, ax=ax)
    ax.set_title(f"Karışıklık matrisi (test, {len(test)} kişi)"); ax.set_xlabel("Tahmin"); ax.set_ylabel("Gerçek")
    ax.grid(False)
    fig.tight_layout(); fig.savefig(k / "karisiklik_matrisi.png", dpi=110); plt.close(fig)

    y_bin = label_binarize(test[HEDEF], classes=list(model.classes_))
    fig, ax = plt.subplots(figsize=(5, 4.5))
    for i, s in enumerate(model.classes_):
        fpr, tpr, _ = roc_curve(y_bin[:, i], olas[:, i])
        ax.plot(fpr, tpr, label=f"{ADLAR[s]} (AUC {roc_auc_score(y_bin[:, i], olas[:, i]):.2f})")
    ax.plot([0, 1], [0, 1], "--", color="gray")
    ax.set_xlabel("Yanlış pozitif oranı"); ax.set_ylabel("Doğru pozitif oranı"); ax.set_title("ROC eğrileri (test)")
    ax.legend(); fig.tight_layout(); fig.savefig(k / "roc.png", dpi=110); plt.close(fig)

    katsayi = pd.DataFrame(model.named_steps["clf"].coef_, index=[ADLAR[s] for s in model.classes_],
                           columns=model.named_steps["on_isleme"].get_feature_names_out())
    katsayi.columns = [{"cinsiyet_Male": "Erkek"}.get(c, TURKCE.get(c, c)) for c in (x.split("__", 1)[1] for x in katsayi.columns)]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    sns.heatmap(katsayi, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Lojistik regresyon katsayıları (ölçeklenmiş değişkenler)"); ax.tick_params(axis="x", rotation=30)
    fig.tight_layout(); fig.savefig(k / "katsayilar.png", dpi=110); plt.close(fig)

    (k / "metrikler.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf8")
    return m, M.metrik_yorumu(m)


def ozet_yaz(eda, m, yorum):
    r = m["sinif_raporu"]
    satirlar = [f"| {ADLAR[int(s)]} | {r[s]['precision']:.2f} | {r[s]['recall']:.2f} | {r[s]['f1-score']:.2f} | {int(r[s]['support'])} |"
                for s in ("1", "2", "3")]
    cm = m["karisiklik_matrisi"]
    metin = f"""# Sonuçlar

`python -m atafit.sonuclar` komutuyla `data/gym_members_exercise_tracking.csv` dosyasından üretildi.
Aynı komut her çalıştırmada aynı sonucu verir (random_state = {ayarlar.RANDOM_STATE}); `tests/test_atafit.py` bunu kontrol eder.

## 1. EDA

- {eda['ornek_sayisi']} kişi, eksik değer {eda['eksik_deger']}, tekrar eden satır {eda['tekrar_eden_satir']}.
- Sınıflar: {', '.join(f'{k} {v}' for k, v in eda['sinif_dagilimi'].items())}. İleri azınlıkta (%{100 * eda['azinlik_orani']:.0f}), bu yüzden ayrım sınıf oranı korunarak yapıldı ve `class_weight` denendi.
- Seviyeyle en güçlü ilişki: {', '.join(f"{TURKCE.get(k, k)} ({v:+.2f})" for k, v in list(eda['hedefle_korelasyon'].items())[:3])}.
- Seans süresi seviyeyi neredeyse tek başına ayırıyor; sitede sorulmadığı ve hedefi sızdırdığı için modele alınmadı ([grafik](eda/sizinti_seans_suresi.png)).

| Grafik | Dosya |
|---|---|
| Sınıf dağılımı | [eda/sinif_dagilimi.png](eda/sinif_dagilimi.png) |
| Seviyeye göre dağılımlar | [eda/dagilimlar.png](eda/dagilimlar.png) |
| Seviyeye göre kutu grafikleri | [eda/seviyeye_gore_ozellikler.png](eda/seviyeye_gore_ozellikler.png) |
| Korelasyon matrisi | [eda/korelasyon.png](eda/korelasyon.png) |
| Cinsiyete göre seviye | [eda/cinsiyet.png](eda/cinsiyet.png) |
| Sayısal özet, aykırı değer sayıları | [eda/eda.json](eda/eda.json) |

![Sınıf dağılımı](eda/sinif_dagilimi.png)
![Dağılımlar](eda/dagilimlar.png)
![Korelasyon](eda/korelasyon.png)

## 2. Model testi

Eğitim {m['egitim_sayisi']} kişi, test {m['test_sayisi']} kişi. Ayarlar yalnızca eğitim bölümünde 5 katlı CV ile seçildi
(C = {m['en_iyi_parametre']['clf__C']}, class_weight = {m['en_iyi_parametre']['clf__class_weight']}); test bölümü yalnızca bu ölçümde kullanıldı.

| Metrik | Test |
|---|:-:|
| Doğruluk | {m['accuracy']:.3f} |
| Dengeli doğruluk | {m['balanced_accuracy']:.3f} |
| Macro F1 | {m['macro_f1']:.3f} |
| ROC-AUC (bire karşı hepsi) | {m['roc_auc_ovr']:.3f} |
| Log loss | {m['log_loss']:.3f} |
| Taban model (en sık sınıf) macro F1 | {m['baseline_macro_f1']:.3f} |
| Eğitim doğruluğu | {m['egitim_dogruluk']:.3f} |
| 5 katlı CV macro F1 (tüm veri) | {m['cv5_macro_f1_ort']:.3f} ± {m['cv5_macro_f1_std']:.3f} |

| Sınıf | Kesinlik | Duyarlılık | F1 | Kişi |
|---|:-:|:-:|:-:|:-:|
{chr(10).join(satirlar)}

Karışıklık matrisi (satır gerçek, sütun tahmin; Başlangıç / Orta / İleri):

| | Başlangıç | Orta | İleri |
|---|:-:|:-:|:-:|
| **Başlangıç** | {cm[0][0]} | {cm[0][1]} | {cm[0][2]} |
| **Orta** | {cm[1][0]} | {cm[1][1]} | {cm[1][2]} |
| **İleri** | {cm[2][0]} | {cm[2][1]} | {cm[2][2]} |

**Yorum**
{chr(10).join(f'- {y}' for y in yorum)}
- Eğitim doğruluğu {m['egitim_dogruluk']:.2f}, test doğruluğu {m['accuracy']:.2f}. Fark büyük değil; 5 katlı CV'nin ({m['cv5_macro_f1_ort']:.2f}) test bölümündeki macro F1'den ({m['macro_f1']:.2f}) yüksek olması, bu test bölümünün ortalamadan biraz zor olduğunu gösteriyor. Belirgin bir aşırı öğrenme yok.

Test bölümündeki her kişinin gerçek seviyesi, tahmini ve sınıf olasılıkları: [model/test_tahminleri.csv](model/test_tahminleri.csv)

![Karışıklık matrisi](model/karisiklik_matrisi.png)
![ROC](model/roc.png)
![Katsayılar](model/katsayilar.png)
"""
    (KLASOR / "README.md").write_text(metin, encoding="utf8")


def calistir():
    KLASOR.mkdir(exist_ok=True)
    ham = pd.read_csv(ayarlar.KAGGLE_CSV)
    df, _ = on_isle(kaggle_yukle(), OZ_TEMEL)
    eda = eda_cikar(ham, df)
    m, yorum = model_test(df)
    ozet_yaz(eda, m, yorum)
    print(f"EDA: {eda['sinif_dagilimi']}")
    print(f"Test: doğruluk {m['accuracy']}, macro F1 {m['macro_f1']}, ROC-AUC {m['roc_auc_ovr']}")
    return eda, m


if __name__ == "__main__":
    calistir()
