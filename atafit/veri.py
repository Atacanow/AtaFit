"""Veri yükleme ve ön işleme: Kaggle tabanı + canlı kullanıcı verisi."""
import pandas as pd

from . import ayarlar

SUTUN_ADLARI = {
    "Age": "yas", "Gender": "cinsiyet", "Weight (kg)": "kilo", "Height (m)": "boy",
    "Max_BPM": "max_nabiz", "Avg_BPM": "ort_nabiz", "Resting_BPM": "dinlenik_nabiz",
    "Session_Duration (hours)": "seans_suresi", "Calories_Burned": "kalori",
    "Workout_Type": "antrenman_turu", "Fat_Percentage": "yag_orani",
    "Water_Intake (liters)": "su", "Workout_Frequency (days/week)": "haftalik_gun",
    "Experience_Level": "seviye", "BMI": "bmi",
}
HEDEF = "seviye"
KATEGORIK = ["cinsiyet"]

# Kaggle modeli: kullanıcının cihazsız bilebileceği bilgiler.
# Seans süresi kullanıcıya sorulmuyor (bkz. notebook: sızıntı testi), bu yüzden modelde de yok.
OZ_TEMEL = ["yas", "cinsiyet", "kilo", "boy", "bmi", "yag_orani", "dinlenik_nabiz",
            "haftalik_gun", "su"]
# Canlı model: + kaç yıldır spor yaptığı ve setler arası dinlenme süresi (Kaggle verisinde yok).
# Kaldırış ağırlıkları etiketi ürettiği için özellik olarak KULLANILMAZ (yoksa hedef sızıntısı olur).
OZ_CANLI = OZ_TEMEL + ["spor_yili", "dinlenme_sn"]

# Fizyolojik olarak makul aralıklar (dışındaki satırlar hatalı giriş kabul edilir)
GECERLI_ARALIK = {
    "yas": (14, 90), "kilo": (30, 250), "boy": (1.30, 2.30), "yag_orani": (3, 60),
    "dinlenik_nabiz": (30, 120), "haftalik_gun": (0, 7), "seans_suresi": (0.1, 5),
    "su": (0.3, 8), "spor_yili": (0, 60), "dinlenme_sn": (15, 600),
}


def kaggle_yukle() -> pd.DataFrame:
    kaynak = ayarlar.KAGGLE_CSV if ayarlar.KAGGLE_CSV.exists() else ayarlar.KAGGLE_YEDEK_URL
    df = pd.read_csv(kaynak).rename(columns=SUTUN_ADLARI)
    df["kaynak"] = "kaggle"
    return df


def cinsiyet_normalle(seri: pd.Series) -> pd.Series:
    s = seri.astype(str).str.strip().str.lower()
    return s.map(lambda v: "Male" if v.startswith(("m", "e")) else "Female")


def on_isle(df: pd.DataFrame, ozellikler=OZ_TEMEL):
    """Temizlik + doğrulama. (temiz_df, rapor) döndürür; rapor kaç satırın neden atıldığını içerir."""
    rapor = {"giris": len(df)}
    df = df.copy()
    df["cinsiyet"] = cinsiyet_normalle(df["cinsiyet"])
    df["bmi"] = df["kilo"] / df["boy"] ** 2          # kullanıcının BMI girişine güvenme, yeniden hesapla

    gerekli = [c for c in ozellikler if c != "bmi"] + ([HEDEF] if HEDEF in df else [])
    once = len(df); df = df.dropna(subset=gerekli); rapor["eksik_deger"] = once - len(df)

    once = len(df)
    for sutun, (alt, ust) in GECERLI_ARALIK.items():
        if sutun in df and sutun in ozellikler:
            df = df[df[sutun].between(alt, ust)]
    rapor["aralik_disi"] = once - len(df)

    once = len(df); df = df.drop_duplicates(subset=gerekli); rapor["tekrar"] = once - len(df)
    if HEDEF in df:
        df = df[df[HEDEF].isin([1, 2, 3])]
        df[HEDEF] = df[HEDEF].astype(int)
    rapor["cikis"] = len(df)
    return df.reset_index(drop=True), rapor
