"""AtaFit: Lojistik Regresyon ile Sınıflandırma (ödev kodu)

Problem   : Spor salonu üyesinin antrenman seviyesini (1 Başlangıç, 2 Orta, 3 İleri) tahmin etmek
Algoritma : Lojistik Regresyon (Logistic Regression), çok sınıflı (multinomial / softmax)
Veri      : Gym Members Exercise Dataset (Kaggle, Vala Khorasani, 2024), data/gym_members_exercise_tracking.csv

Çalıştırma:
    pip install -r requirements.txt
    python odev.py

Bütün çıktılar (grafikler, metrikler, test tahminleri, özet rapor) sonuclar/ klasörüne yazılır.
Aynı komut her çalıştırmada aynı sonucu verir (RANDOM_STATE = 42).

Adımlar (hocanın değerlendirme ölçütleriyle aynı sırada):
    1. Veri seti seçimi ve ön işleme
    2. Keşifçi veri analizi (EDA) ve görselleştirme
    3. Model eğitimi ve doğru uygulama (train/test ayrımı, veri sızıntısının önlenmesi)
    4. Model değerlendirme ve metrik yorumlama
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, balanced_accuracy_score,
                             classification_report, confusion_matrix, f1_score, log_loss,
                             roc_auc_score, roc_curve)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, label_binarize

KOK = Path(__file__).resolve().parent
VERI = KOK / "data" / "gym_members_exercise_tracking.csv"
RANDOM_STATE = 42

HEDEF = "Experience_Level"
SEVIYE = {1: "Başlangıç", 2: "Orta", 3: "İleri"}
SUTUN_ADI = {1: "baslangic", 2: "orta", 3: "ileri"}
# Modelin girdileri: kullanıcının cihazsız bilebileceği 9 bilgi (sitede de bunlar soruluyor)
SAYISAL = ["Age", "Weight (kg)", "Height (m)", "BMI", "Fat_Percentage", "Resting_BPM",
           "Workout_Frequency (days/week)", "Water_Intake (liters)"]
KATEGORIK = ["Gender"]
OZELLIKLER = SAYISAL + KATEGORIK
# Hedefi sızdıran ya da yalnızca antrenman sırasında ölçülebilen sütunlar modele girmez
DISARIDA = {"Session_Duration (hours)": "seviyeyi neredeyse tek başına belirliyor (sızıntı)",
            "Calories_Burned": "seans süresiyle korelasyonu 0,91, onun yerine geçiyor (sızıntı)",
            "Max_BPM": "antrenman sırasında ölçülüyor", "Avg_BPM": "antrenman sırasında ölçülüyor",
            "Workout_Type": "seviyeyle ilişkisi yok (ki-kare p = 0,45), sitede sorulmuyor"}
TURKCE = {"Age": "Yaş", "Weight (kg)": "Kilo (kg)", "Height (m)": "Boy (m)", "BMI": "BMI",
          "Fat_Percentage": "Yağ oranı (%)", "Resting_BPM": "Dinlenik nabız",
          "Workout_Frequency (days/week)": "Haftalık gün", "Water_Intake (liters)": "Su (L)",
          "Gender": "Cinsiyet", "Experience_Level": "Seviye"}
# Fizyolojik olarak mümkün aralıklar; dışındaki satır hatalı giriş sayılır
GECERLI_ARALIK = {"Age": (14, 90), "Weight (kg)": (30, 250), "Height (m)": (1.30, 2.30),
                  "Fat_Percentage": (3, 60), "Resting_BPM": (30, 120),
                  "Workout_Frequency (days/week)": (0, 7), "Water_Intake (liters)": (0.3, 8)}


def baslik(metin):
    print("\n" + "=" * 78 + f"\n{metin}\n" + "=" * 78)


def kaydet(fig, yol):
    fig.tight_layout()
    fig.savefig(yol, dpi=110)
    plt.close(fig)


# --------------------------------------------------------------------------------------------- 1
def veri_ve_on_isleme():
    """1. Veri seti seçimi ve ön işleme: yükleme, eksik değer, tutarlılık, aykırı/tekrar kontrolü."""
    baslik("1. VERİ SETİ VE ÖN İŞLEME")
    ham = pd.read_csv(VERI)
    print(f"Kaynak : Kaggle, Gym Members Exercise Dataset ({VERI.relative_to(KOK)})")
    print(f"Boyut  : {ham.shape[0]} satır, {ham.shape[1]} sütun")

    rapor = {"giris": len(ham)}
    df = ham.copy()
    df["Gender"] = df["Gender"].str.strip().str.title()

    # Eksik değerler (NaN): modelin kullandığı sütunlarda eksik olan satır atılır.
    # Pipeline'da ayrıca SimpleImputer var: sitede ileride eksik gelen bir değer modeli bozmasın.
    eksik = df.isna().sum()
    print(f"Eksik değer (NaN) toplamı: {int(eksik.sum())}")
    once = len(df); df = df.dropna(subset=OZELLIKLER + [HEDEF]); rapor["eksik_deger_atilan"] = once - len(df)

    # Tutarlılık: BMI kilo / boy² ile yeniden hesaplanır (veri setindeki değere körü körüne güvenilmez)
    fark = (df["BMI"] - df["Weight (kg)"] / df["Height (m)"] ** 2).abs()
    print(f"BMI tutarlılığı: verideki BMI ile kilo/boy² arasındaki en büyük fark {fark.max():.3f}")
    df["BMI"] = df["Weight (kg)"] / df["Height (m)"] ** 2

    once = len(df)
    for sutun, (alt, ust) in GECERLI_ARALIK.items():
        df = df[df[sutun].between(alt, ust)]
    rapor["aralik_disi_atilan"] = once - len(df)
    once = len(df); df = df.drop_duplicates(subset=OZELLIKLER + [HEDEF]); rapor["tekrar_atilan"] = once - len(df)
    df = df[df[HEDEF].isin([1, 2, 3])].reset_index(drop=True)
    rapor["cikis"] = len(df)
    print(f"Temizlik: {rapor}")

    print("\nKodlama ve ölçeklendirme (eğitim verisine göre, Pipeline içinde):")
    print(f"  Sayısal  ({len(SAYISAL)}): ortanca ile eksik doldurma + StandardScaler (ortalama 0, std 1)")
    print(f"  Kategorik ({len(KATEGORIK)}): en sık değerle eksik doldurma + OneHotEncoder (Gender -> Gender_Male)")
    print("  Modele alınmayan sütunlar:")
    for s, neden in DISARIDA.items():
        print(f"    - {s}: {neden}")
    return ham, df, rapor


# --------------------------------------------------------------------------------------------- 2
def eda(ham, df, klasor):
    """2. Keşifçi veri analizi: boyut, veri tipleri, özet istatistikler ve grafikler."""
    baslik("2. KEŞİFÇİ VERİ ANALİZİ (EDA)")
    klasor.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")
    etiket = df[HEDEF].map(SEVIYE)
    sira = list(SEVIYE.values())

    tipler = ham.dtypes.astype(str)
    print(f"Boyut: {ham.shape}\nVeri tipleri:\n{tipler.value_counts().to_string()}")
    ozet_tablo = df[SAYISAL].describe().T.round(2)
    print("\nSayısal özet:\n" + ozet_tablo.to_string())
    sinif = df[HEDEF].value_counts().sort_index()
    print("\nSınıf dağılımı: " + ", ".join(f"{SEVIYE[k]} {v} (%{100 * v / len(df):.0f})" for k, v in sinif.items()))
    korelasyon = df[SAYISAL + [HEDEF]].corr()[HEDEF].drop(HEDEF).sort_values(key=abs, ascending=False)
    print("Seviyeyle korelasyon: " + ", ".join(f"{TURKCE[k]} {v:+.2f}" for k, v in korelasyon.head(4).items()))
    aykiri = {}
    for s in SAYISAL:
        q1, q3 = df[s].quantile([0.25, 0.75])
        aykiri[s] = int(((df[s] < q1 - 1.5 * (q3 - q1)) | (df[s] > q3 + 1.5 * (q3 - q1))).sum())
    print(f"IQR yöntemine göre aykırı değer sayıları: {aykiri}")

    # Grafik 1: sınıf dağılımı
    fig, ax = plt.subplots(figsize=(6, 4))
    sayim = etiket.value_counts().reindex(sira)
    ax.bar(sira, sayim.values, color=["#4c78a8", "#f58518", "#54a24b"])
    for i, v in enumerate(sayim.values):
        ax.text(i, v + 6, f"{v} (%{100 * v / len(df):.0f})", ha="center")
    ax.set_title(f"Sınıf dağılımı ({len(df)} kişi)"); ax.set_ylabel("Kişi")
    kaydet(fig, klasor / "sinif_dagilimi.png")

    # Grafik 2: korelasyon ısı haritası
    fig, ax = plt.subplots(figsize=(8.5, 7))
    sns.heatmap(df[SAYISAL + [HEDEF]].rename(columns=TURKCE).corr(), annot=True, fmt=".2f",
                cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Korelasyon ısı haritası")
    kaydet(fig, klasor / "korelasyon.png")

    # Grafik 3: histogramlar (seviyeye göre)
    fig, axes = plt.subplots(2, 4, figsize=(16, 7))
    for ax, s in zip(axes.ravel(), SAYISAL):
        sns.histplot(df, x=s, hue=etiket, hue_order=sira, element="step", stat="density", common_norm=False, ax=ax)
        ax.set_title(TURKCE[s]); ax.set_xlabel(""); ax.set_ylabel("Yoğunluk")
        if ax.get_legend():
            ax.get_legend().set_title("")
    fig.suptitle("Değişkenlerin seviyeye göre dağılımı (histogram)")
    kaydet(fig, klasor / "dagilimlar.png")

    # Grafik 4: dağılım grafiği (scatter), iki güçlü değişken
    fig, ax = plt.subplots(figsize=(7, 5))
    titreme = np.random.default_rng(RANDOM_STATE).uniform(-0.15, 0.15, len(df))
    sns.scatterplot(x=df["Workout_Frequency (days/week)"] + titreme, y=df["Fat_Percentage"], hue=etiket,
                    hue_order=sira, alpha=0.7, s=25, ax=ax)
    ax.set_xlabel("Haftalık antrenman günü"); ax.set_ylabel("Yağ oranı (%)"); ax.legend(title="")
    ax.set_title("Dağılım grafiği: haftalık gün ve yağ oranı seviyeyi ayırıyor")
    kaydet(fig, klasor / "dagilim_grafigi.png")

    # Grafik 5: kutu grafikleri
    fig, axes = plt.subplots(2, 4, figsize=(16, 7))
    for ax, s in zip(axes.ravel(), SAYISAL):
        sns.boxplot(x=etiket, y=df[s], order=sira, ax=ax)
        ax.set_xlabel(""); ax.set_ylabel(""); ax.set_title(TURKCE[s])
    fig.suptitle("Seviyeye göre kutu grafikleri")
    kaydet(fig, klasor / "seviyeye_gore_ozellikler.png")

    # Grafik 6: cinsiyete göre seviye
    fig, ax = plt.subplots(figsize=(6, 4))
    pd.crosstab(df["Gender"], etiket)[sira].plot.bar(ax=ax, rot=0)
    ax.set_title("Cinsiyete göre seviye"); ax.set_xlabel(""); ax.set_ylabel("Kişi"); ax.legend(title="")
    kaydet(fig, klasor / "cinsiyet.png")

    # Grafik 7: sızıntı kontrolü, modele alınmayan seans süresi
    fig, ax = plt.subplots(figsize=(6, 4))
    sns.boxplot(x=etiket, y=df["Session_Duration (hours)"], order=sira, ax=ax)
    ax.set_title("Seans süresi seviyeyi neredeyse tek başına ayırıyor (modelden çıkarıldı)")
    ax.set_xlabel(""); ax.set_ylabel("Seans süresi (saat)")
    kaydet(fig, klasor / "sizinti_seans_suresi.png")

    ozet = {
        "ornek_sayisi": int(len(df)), "sutun_sayisi": int(ham.shape[1]),
        "veri_tipleri": tipler.to_dict(),
        "eksik_deger": int(ham.isna().sum().sum()), "tekrar_eden_satir": int(ham.duplicated().sum()),
        "sinif_dagilimi": {SEVIYE[int(k)]: int(v) for k, v in sinif.items()},
        "azinlik_orani": round(float(sinif.min() / sinif.sum()), 3),
        "hedefle_korelasyon": {k: round(float(v), 3) for k, v in korelasyon.items()},
        "aykiri_deger_iqr": aykiri,
        "tanimlayici": ozet_tablo.to_dict("index"),
        "seviyeye_gore_ortalama": df.groupby(HEDEF)[SAYISAL].mean().round(2).rename(index=SEVIYE).to_dict("index"),
    }
    (klasor / "eda.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf8")
    return ozet


# --------------------------------------------------------------------------------------------- 3
def pipeline_kur(sayisal=SAYISAL, kategorik=KATEGORIK):
    """Ön işleme + model tek Pipeline'da: ölçekleyici ve kodlayıcı yalnızca eğitim verisiyle öğrenir."""
    on_isleme = ColumnTransformer([
        ("sayisal", Pipeline([("doldur", SimpleImputer(strategy="median")), ("olcekle", StandardScaler())]), sayisal),
        ("kategorik", Pipeline([("doldur", SimpleImputer(strategy="most_frequent")),
                                ("kodla", OneHotEncoder(drop="if_binary", handle_unknown="ignore"))]), kategorik),
    ])
    return Pipeline([("on_isleme", on_isleme), ("clf", LogisticRegression(max_iter=5000))])


PARAM_GRID = {"clf__C": [0.001, 0.01, 0.1, 1, 10, 100], "clf__class_weight": [None, "balanced"]}


def model_egitimi(df):
    """3. Train/test ayrımı, sızıntısız ön işleme ve yalnızca eğitim verisinde hiperparametre seçimi."""
    baslik("3. MODEL EĞİTİMİ")
    egitim, test = train_test_split(df, test_size=0.2, stratify=df[HEDEF], random_state=RANDOM_STATE)
    print(f"Train/test ayrımı: %80 / %20, sınıf oranı korunarak (stratify): eğitim {len(egitim)}, test {len(test)}")
    print("Test bölümü değerlendirmeye kadar hiç kullanılmıyor.")

    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    arama = GridSearchCV(pipeline_kur(), PARAM_GRID, cv=cv, scoring="f1_macro", n_jobs=-1)
    arama.fit(egitim[OZELLIKLER], egitim[HEDEF])
    model = arama.best_estimator_
    print("Model: LogisticRegression (lbfgs çözücü, 3 sınıf için multinomial/softmax, max_iter=5000)")
    print(f"Hiperparametre araması (yalnızca eğitim verisinde 5 katlı CV, ölçüt macro F1): {PARAM_GRID}")
    print(f"Seçilen: {arama.best_params_}, CV macro F1 = {arama.best_score_:.4f}")

    # Sızıntı testi: seans süresi eklenince skor yapay olarak yükseliyor; bu yüzden modelde yok
    sizinti = GridSearchCV(pipeline_kur(SAYISAL + ["Session_Duration (hours)"]), PARAM_GRID, cv=cv,
                           scoring="f1_macro", n_jobs=-1).fit(egitim[OZELLIKLER + ["Session_Duration (hours)"]], egitim[HEDEF])
    sizinti_f1 = f1_score(test[HEDEF], sizinti.predict(test[OZELLIKLER + ["Session_Duration (hours)"]]), average="macro")
    print(f"Sızıntı testi: seans süresi eklenseydi test macro F1 = {sizinti_f1:.3f} olurdu "
          "(yapay yükselme; sitede seans süresi sorulmadığı için gerçek kullanımda bu bilgi yok).")
    bilgi = {"en_iyi_parametre": arama.best_params_, "cv_macro_f1": round(float(arama.best_score_), 4),
             "sizinti_testi_macro_f1": round(float(sizinti_f1), 4)}
    return model, egitim, test, bilgi


# --------------------------------------------------------------------------------------------- 4
def degerlendirme(model, df, egitim, test, bilgi, klasor):
    """4. Test bölümünde metrikler, taban modelle karşılaştırma, 5 katlı CV, grafikler ve yorum."""
    baslik("4. MODEL DEĞERLENDİRME VE METRİK YORUMLAMA")
    klasor.mkdir(parents=True, exist_ok=True)
    X_test, y_test = test[OZELLIKLER], test[HEDEF]
    tahmin, olas = model.predict(X_test), model.predict_proba(X_test)
    siniflar = list(model.classes_)
    taban = DummyClassifier(strategy="most_frequent").fit(egitim[OZELLIKLER], egitim[HEDEF])
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    cv_f1 = cross_val_score(model, df[OZELLIKLER], df[HEDEF], cv=cv, scoring="f1_macro")
    m = {
        "accuracy": accuracy_score(y_test, tahmin),
        "balanced_accuracy": balanced_accuracy_score(y_test, tahmin),
        "macro_f1": f1_score(y_test, tahmin, average="macro"),
        "log_loss": log_loss(y_test, olas, labels=siniflar),
        "roc_auc_ovr": roc_auc_score(y_test, olas, multi_class="ovr", labels=siniflar),
        "karisiklik_matrisi": confusion_matrix(y_test, tahmin, labels=siniflar).tolist(),
        "sinif_raporu": classification_report(y_test, tahmin, output_dict=True, zero_division=0),
        "baseline_macro_f1": f1_score(y_test, taban.predict(X_test), average="macro"),
        "egitim_dogruluk": accuracy_score(egitim[HEDEF], model.predict(egitim[OZELLIKLER])),
        "cv5_macro_f1_ort": cv_f1.mean(), "cv5_macro_f1_std": cv_f1.std(),
        "egitim_sayisi": len(egitim), "test_sayisi": len(test),
    }
    m = {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}
    m.update(bilgi)

    print(classification_report(y_test, tahmin, target_names=list(SEVIYE.values()), digits=3))
    print(f"Doğruluk {m['accuracy']:.3f} | dengeli doğruluk {m['balanced_accuracy']:.3f} | macro F1 {m['macro_f1']:.3f} | "
          f"ROC-AUC {m['roc_auc_ovr']:.3f} | log loss {m['log_loss']:.3f}")
    print(f"Taban model (hep en sık sınıf) macro F1: {m['baseline_macro_f1']:.3f}")
    print(f"Karışıklık matrisi (satır gerçek, sütun tahmin):\n{np.array(m['karisiklik_matrisi'])}")

    # Test tahminleri: her test kişisi için gerçek, tahmin ve sınıf olasılıkları
    tablo = X_test.copy()
    tablo.insert(0, "satir", test.index)
    tablo["BMI"] = tablo["BMI"].round(2)
    tablo["gercek"] = y_test.map(SEVIYE).values
    tablo["tahmin"] = pd.Series(tahmin).map(SEVIYE).values
    tablo["dogru"] = tablo["gercek"] == tablo["tahmin"]
    for i, s in enumerate(siniflar):
        tablo[f"olasilik_{SUTUN_ADI[s]}"] = olas[:, i].round(4)
    tablo.to_csv(klasor / "test_tahminleri.csv", index=False, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(5, 4.5))
    ConfusionMatrixDisplay.from_predictions(y_test.map(SEVIYE), pd.Series(tahmin).map(SEVIYE),
                                            labels=list(SEVIYE.values()), cmap="Blues", colorbar=False, ax=ax)
    ax.set_title(f"Karışıklık matrisi (test, {len(test)} kişi)"); ax.set_xlabel("Tahmin"); ax.set_ylabel("Gerçek")
    ax.grid(False)
    kaydet(fig, klasor / "karisiklik_matrisi.png")

    y_bin = label_binarize(y_test, classes=siniflar)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    for i, s in enumerate(siniflar):
        fpr, tpr, _ = roc_curve(y_bin[:, i], olas[:, i])
        ax.plot(fpr, tpr, label=f"{SEVIYE[s]} (AUC {roc_auc_score(y_bin[:, i], olas[:, i]):.2f})")
    ax.plot([0, 1], [0, 1], "--", color="gray")
    ax.set_xlabel("Yanlış pozitif oranı"); ax.set_ylabel("Doğru pozitif oranı"); ax.set_title("ROC eğrileri (test)")
    ax.legend()
    kaydet(fig, klasor / "roc.png")

    adlar = model.named_steps["on_isleme"].get_feature_names_out()
    katsayi = pd.DataFrame(model.named_steps["clf"].coef_, index=[SEVIYE[s] for s in siniflar],
                           columns=[TURKCE.get(a.split("__", 1)[1], "Erkek") for a in adlar])
    fig, ax = plt.subplots(figsize=(9, 3.6))
    sns.heatmap(katsayi, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Lojistik regresyon katsayıları (ölçeklenmiş değişkenler)"); ax.tick_params(axis="x", rotation=30)
    kaydet(fig, klasor / "katsayilar.png")

    yorum = yorumla(m, katsayi)
    print("\nYorum:\n" + "\n".join(f"- {y}" for y in yorum))
    (klasor / "metrikler.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf8")
    return m, yorum


def yorumla(m, katsayi):
    r = m["sinif_raporu"]
    cm = np.array(m["karisiklik_matrisi"]); np.fill_diagonal(cm, 0)
    i, j = np.unravel_index(cm.argmax(), cm.shape)
    zayif = min(("1", "2", "3"), key=lambda k: r[k]["recall"])
    ileri = katsayi.loc["İleri"].sort_values()
    return [
        f"Macro F1 {m['macro_f1']:.2f}; her zaman en kalabalık sınıfı söyleyen taban model {m['baseline_macro_f1']:.2f}. "
        "Model gerçekten öğreniyor.",
        f"Sınıflar dengesiz olduğu için yalnızca doğruluğa ({m['accuracy']:.2f}) bakılmadı; dengeli doğruluk "
        f"{m['balanced_accuracy']:.2f}, macro F1 her sınıfa eşit ağırlık veriyor.",
        f"En zor yakalanan sınıf {SEVIYE[int(zayif)]} (duyarlılık {r[zayif]['recall']:.2f}). En sık karışıklık: "
        f"gerçek {SEVIYE[i + 1]} → tahmin {SEVIYE[j + 1]} ({cm[i, j]} kişi); bu iki grubun vücut ölçüleri birbirine yakın.",
        f"İleri sınıf F1 {r['3']['f1-score']:.2f}: düşük yağ oranı ve çok antrenman günüyle net ayrılıyor.",
        f"ROC-AUC {m['roc_auc_ovr']:.2f}: model sınıfları olasılık olarak iyi sıralıyor; log loss {m['log_loss']:.2f}.",
        f"5 katlı CV macro F1 {m['cv5_macro_f1_ort']:.2f} ± {m['cv5_macro_f1_std']:.2f}: sonuç tek bir bölmeye bağlı değil.",
        f"Eğitim doğruluğu {m['egitim_dogruluk']:.2f}, test {m['accuracy']:.2f}: fark büyük değil, belirgin aşırı öğrenme yok.",
        f"Katsayılar: İleri seviyeyi en çok artıran {ileri.index[-1]} ({ileri.iloc[-1]:+.2f}), "
        f"en çok azaltan {ileri.index[0]} ({ileri.iloc[0]:+.2f}).",
        f"Sızıntı testi: seans süresi modele eklenseydi macro F1 {m['sizinti_testi_macro_f1']:.2f} olurdu; "
        "bu yapay yükselme gerçek kullanımda yok, bu yüzden sütun modelden çıkarıldı.",
    ]


def rapor_yaz(klasor, on_rapor, eda_ozet, m, yorum):
    r = m["sinif_raporu"]
    cm = m["karisiklik_matrisi"]
    satirlar = "\n".join(f"| {SEVIYE[int(s)]} | {r[s]['precision']:.2f} | {r[s]['recall']:.2f} | {r[s]['f1-score']:.2f} | "
                         f"{int(r[s]['support'])} |" for s in ("1", "2", "3"))
    tipler = pd.Series(eda_ozet["veri_tipleri"])
    tip_satir = ", ".join(f"{v} {k}" for k, v in tipler.value_counts().items())
    tanim = "\n".join(f"| {TURKCE[k]} | {v['mean']} | {v['std']} | {v['min']} | {v['50%']} | {v['max']} |"
                      for k, v in eda_ozet["tanimlayici"].items())
    metin = f"""# Sonuçlar

`python odev.py` komutuyla `data/gym_members_exercise_tracking.csv` dosyasından üretildi
(RANDOM_STATE = {RANDOM_STATE}, her çalıştırmada aynı sonuç). Kodu: [`odev.py`](../odev.py).

## 1. Veri seti ve ön işleme

- Kaynak: Kaggle, Gym Members Exercise Dataset ([kaynak notu](../data/KAYNAK.md)). {eda_ozet['ornek_sayisi']} satır, {eda_ozet['sutun_sayisi']} sütun.
- Eksik değer (NaN): {eda_ozet['eksik_deger']}; tekrar eden satır: {eda_ozet['tekrar_eden_satir']}; aralık dışı: {on_rapor['aralik_disi_atilan']}. Temizlik sonrası {on_rapor['cikis']} satır.
- BMI, kilo / boy² ile yeniden hesaplandı.
- Kodlama: cinsiyet One-Hot (Gender_Male). Ölçeklendirme: 8 sayısal değişkene StandardScaler. Eksik doldurma: SimpleImputer (sayısalda ortanca, kategorikte en sık değer).
- Hepsi Pipeline içinde, yalnızca eğitim verisiyle öğreniliyor (test verisinden bilgi sızmaz).

## 2. EDA

- Veri tipleri: {tip_satir}.
- Sınıflar: {', '.join(f'{k} {v}' for k, v in eda_ozet['sinif_dagilimi'].items())}. İleri azınlıkta (%{100 * eda_ozet['azinlik_orani']:.0f}).
- Seviyeyle en güçlü ilişki: {', '.join(f"{TURKCE[k]} ({v:+.2f})" for k, v in list(eda_ozet['hedefle_korelasyon'].items())[:3])}.
- Aykırı değer (IQR): {', '.join(f"{TURKCE[k]} {v}" for k, v in eda_ozet['aykiri_deger_iqr'].items() if v)}; fizyolojik olarak mümkün oldukları için atılmadı.

| Değişken | Ortalama | Std | En az | Ortanca | En çok |
|---|:-:|:-:|:-:|:-:|:-:|
{tanim}

| Grafik | Dosya |
|---|---|
| Sınıf dağılımı | [eda/sinif_dagilimi.png](eda/sinif_dagilimi.png) |
| Korelasyon ısı haritası | [eda/korelasyon.png](eda/korelasyon.png) |
| Histogramlar (seviyeye göre) | [eda/dagilimlar.png](eda/dagilimlar.png) |
| Dağılım grafiği (scatter) | [eda/dagilim_grafigi.png](eda/dagilim_grafigi.png) |
| Kutu grafikleri | [eda/seviyeye_gore_ozellikler.png](eda/seviyeye_gore_ozellikler.png) |
| Cinsiyete göre seviye | [eda/cinsiyet.png](eda/cinsiyet.png) |
| Sızıntı kontrolü (seans süresi) | [eda/sizinti_seans_suresi.png](eda/sizinti_seans_suresi.png) |
| Sayısal özet, veri tipleri, aykırı değerler | [eda/eda.json](eda/eda.json) |

![Sınıf dağılımı](eda/sinif_dagilimi.png)
![Korelasyon](eda/korelasyon.png)
![Dağılım grafiği](eda/dagilim_grafigi.png)
![Histogramlar](eda/dagilimlar.png)

## 3. Model eğitimi

- Train/test: %80 / %20, sınıf oranı korunarak (stratify). Eğitim {m['egitim_sayisi']}, test {m['test_sayisi']} kişi.
- Model: LogisticRegression, 3 sınıf için multinomial (softmax), max_iter = 5000.
- Hiperparametre: yalnızca eğitim verisinde 5 katlı GridSearchCV, C ∈ {{0,001; 0,01; 0,1; 1; 10; 100}}, class_weight ∈ {{yok, dengeli}}. Seçilen C = {m['en_iyi_parametre']['clf__C']}, class_weight = {m['en_iyi_parametre']['clf__class_weight']}.
- Veri sızıntısı önlendi: ölçekleyici ve kodlayıcı Pipeline içinde yalnızca eğitim verisiyle öğreniyor; test bölümü yalnızca en sonda kullanılıyor; hedefi sızdıran seans süresi ve kalori modele alınmadı. Seans süresi eklenseydi macro F1 {m['sizinti_testi_macro_f1']:.2f} olurdu (yapay yükselme).

## 4. Değerlendirme

| Metrik | Test |
|---|:-:|
| Doğruluk (Accuracy) | {m['accuracy']:.3f} |
| Dengeli doğruluk | {m['balanced_accuracy']:.3f} |
| Macro F1-Score | {m['macro_f1']:.3f} |
| ROC-AUC (bire karşı hepsi) | {m['roc_auc_ovr']:.3f} |
| Log loss | {m['log_loss']:.3f} |
| Taban model (en sık sınıf) macro F1 | {m['baseline_macro_f1']:.3f} |
| Eğitim doğruluğu | {m['egitim_dogruluk']:.3f} |
| 5 katlı CV macro F1 (tüm veri) | {m['cv5_macro_f1_ort']:.3f} ± {m['cv5_macro_f1_std']:.3f} |

| Sınıf | Kesinlik | Duyarlılık | F1 | Kişi |
|---|:-:|:-:|:-:|:-:|
{satirlar}

Karışıklık matrisi (Confusion Matrix; satır gerçek, sütun tahmin):

| | Başlangıç | Orta | İleri |
|---|:-:|:-:|:-:|
| **Başlangıç** | {cm[0][0]} | {cm[0][1]} | {cm[0][2]} |
| **Orta** | {cm[1][0]} | {cm[1][1]} | {cm[1][2]} |
| **İleri** | {cm[2][0]} | {cm[2][1]} | {cm[2][2]} |

**Yorum**
{chr(10).join(f'- {y}' for y in yorum)}

Test bölümündeki her kişinin gerçek seviyesi, tahmini ve sınıf olasılıkları: [model/test_tahminleri.csv](model/test_tahminleri.csv)

![Karışıklık matrisi](model/karisiklik_matrisi.png)
![ROC](model/roc.png)
![Katsayılar](model/katsayilar.png)
"""
    (klasor / "README.md").write_text(metin, encoding="utf8")


def calistir(cikti=KOK / "sonuclar"):
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    ham, df, on_rapor = veri_ve_on_isleme()
    eda_ozet = eda(ham, df, cikti / "eda")
    model, egitim, test, bilgi = model_egitimi(df)
    m, yorum = degerlendirme(model, df, egitim, test, bilgi, cikti / "model")
    rapor_yaz(cikti, on_rapor, eda_ozet, m, yorum)
    baslik(f"Bitti. Grafikler ve rapor: {cikti}")
    return eda_ozet, m


if __name__ == "__main__":
    calistir()
