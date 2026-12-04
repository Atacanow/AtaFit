"""Lojistik regresyon eğitimi, değerlendirme ve sürümlü model kayıt defteri."""
import json
from datetime import datetime, timezone

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, classification_report,
                             confusion_matrix, f1_score, log_loss, roc_auc_score)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import ayarlar
from .veri import HEDEF, KATEGORIK

PARAM_GRID = {"clf__C": [0.001, 0.01, 0.1, 1, 10, 100], "clf__class_weight": [None, "balanced"]}
KAYIT = ayarlar.MODEL_DIZINI / "kayit.json"


def pipeline_kur(ozellikler):
    kat = [c for c in ozellikler if c in KATEGORIK]
    say = [c for c in ozellikler if c not in kat]
    on = ColumnTransformer([("sayisal", StandardScaler(), say),
                            ("kategorik", OneHotEncoder(drop="if_binary", handle_unknown="ignore"), kat)])
    return Pipeline([("on_isleme", on), ("clf", LogisticRegression(max_iter=5000))])


def ayir(df, ozellikler):
    return train_test_split(df[ozellikler], df[HEDEF], test_size=0.2, stratify=df[HEDEF],
                            random_state=ayarlar.RANDOM_STATE)


def egit(X_train, y_train, ozellikler):
    """Sadece eğitim verisinde 5 katlı stratified CV ile C ve class_weight seçer."""
    cv = StratifiedKFold(5, shuffle=True, random_state=ayarlar.RANDOM_STATE)
    gs = GridSearchCV(pipeline_kur(ozellikler), PARAM_GRID, cv=cv, scoring="f1_macro", n_jobs=-1)
    gs.fit(X_train, y_train)
    return gs.best_estimator_, {"en_iyi_parametre": gs.best_params_, "cv_macro_f1": round(float(gs.best_score_), 4)}


def degerlendir(model, X_test, y_test, X_tum=None, y_tum=None):
    tahmin, olas = model.predict(X_test), model.predict_proba(X_test)
    siniflar = list(model.classes_)
    m = {
        "accuracy": accuracy_score(y_test, tahmin),
        "balanced_accuracy": balanced_accuracy_score(y_test, tahmin),
        "macro_f1": f1_score(y_test, tahmin, average="macro"),
        "log_loss": log_loss(y_test, olas, labels=siniflar),
        "roc_auc_ovr": roc_auc_score(y_test, olas, multi_class="ovr", labels=siniflar),
        "karisiklik_matrisi": confusion_matrix(y_test, tahmin, labels=siniflar).tolist(),
        "sinif_raporu": classification_report(y_test, tahmin, output_dict=True, zero_division=0),
    }
    taban = DummyClassifier(strategy="most_frequent").fit(X_test, y_test)
    m["baseline_macro_f1"] = f1_score(y_test, taban.predict(X_test), average="macro")
    if X_tum is not None:
        cv = StratifiedKFold(5, shuffle=True, random_state=ayarlar.RANDOM_STATE)
        s = cross_val_score(model, X_tum, y_tum, cv=cv, scoring="f1_macro")
        m["cv5_macro_f1_ort"], m["cv5_macro_f1_std"] = s.mean(), s.std()
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}


def metrik_yorumu(m):
    """Metrikleri düz Türkçe cümlelere çevirir (rapora ve API'ye konur)."""
    rapor = m["sinif_raporu"]
    yorum = [f"Macro F1 {m['macro_f1']:.2f}; her zaman en sık sınıfı tahmin eden baseline {m['baseline_macro_f1']:.2f}."]
    zayif = min((k for k in rapor if k in ("1", "2", "3")), key=lambda k: rapor[k]["recall"])
    yorum.append(f"En zor yakalanan sınıf {ayarlar.SEVIYE_ADLARI[int(zayif)]} (recall {rapor[zayif]['recall']:.2f}).")
    cm = np.array(m["karisiklik_matrisi"]); np.fill_diagonal(cm, 0)
    if cm.sum():
        i, j = np.unravel_index(cm.argmax(), cm.shape)
        yorum.append(f"En sık karışıklık: gerçek {ayarlar.SEVIYE_ADLARI[i + 1]} → tahmin {ayarlar.SEVIYE_ADLARI[j + 1]} ({cm[i, j]} kişi).")
    if "cv5_macro_f1_std" in m:
        yorum.append(f"5 katlı CV: {m['cv5_macro_f1_ort']:.3f} ± {m['cv5_macro_f1_std']:.3f}"
                     + (" (kararlı)." if m["cv5_macro_f1_std"] < 0.03 else " (değişken, daha fazla veri gerekli)."))
    return yorum


def katsayilar(model):
    on, clf = model.named_steps["on_isleme"], model.named_steps["clf"]
    adlar = [a.split("__")[1] for a in on.get_feature_names_out()]
    return {ayarlar.SEVIYE_ADLARI[int(s)]: dict(zip(adlar, np.round(clf.coef_[i], 4).tolist()))
            for i, s in enumerate(clf.classes_)}


# ---------------------------------------------------------------- kayıt defteri
def kayit_oku():
    if KAYIT.exists():
        return json.loads(KAYIT.read_text())
    return {"yayinda": None, "surumler": []}


def kaydet(model, tur, ozellikler, metrikler, eda_ozeti, on_isleme_raporu):
    ayarlar.MODEL_DIZINI.mkdir(parents=True, exist_ok=True)
    kayit = kayit_oku()
    surum = f"v{len(kayit['surumler']) + 1}"
    joblib.dump({"model": model, "ozellikler": ozellikler}, ayarlar.MODEL_DIZINI / f"{surum}.joblib")
    kayit["surumler"].append({
        "surum": surum, "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tur": tur,
        "ozellikler": ozellikler, "metrikler": metrikler, "yorum": metrik_yorumu(metrikler),
        "katsayilar": katsayilar(model), "eda": {k: eda_ozeti[k] for k in ("ornek_sayisi", "sinif_dagilimi", "kaynaklar")},
        "on_isleme": on_isleme_raporu, "yayinlandi": False,
    })
    KAYIT.write_text(json.dumps(kayit, ensure_ascii=False, indent=2))
    return surum


def yayina_al(surum):
    kayit = kayit_oku()
    for s in kayit["surumler"]:
        if s["surum"] == surum:
            s["yayinlandi"] = True
    kayit["yayinda"] = surum
    KAYIT.write_text(json.dumps(kayit, ensure_ascii=False, indent=2))


def yukle(surum=None):
    surum = surum or kayit_oku()["yayinda"]
    if surum is None:
        return None, None, None
    paket = joblib.load(ayarlar.MODEL_DIZINI / f"{surum}.joblib")
    return paket["model"], paket["ozellikler"], surum
