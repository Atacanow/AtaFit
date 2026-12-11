"""Proje genelindeki yollar ve sabitler."""
import os
from pathlib import Path

KOK = Path(os.environ.get("ATAFIT_KOK", Path(__file__).resolve().parent.parent))
VERI_DIZINI = KOK / "data"
MODEL_DIZINI = KOK / "models"
RAPOR_DIZINI = KOK / "reports"

KAGGLE_CSV = VERI_DIZINI / "gym_members_exercise_tracking.csv"
KAGGLE_YEDEK_URL = "https://raw.githubusercontent.com/zahid607/Tidyverse/main/gym_members_exercise_tracking.csv"

RANDOM_STATE = 42
SEVIYE_ADLARI = {1: "1-Başlangıç", 2: "2-Orta", 3: "3-İleri"}

# Yeni model, yayındaki modelden en fazla bu kadar kötü olabilir (macro F1)
TERFI_TOLERANS = 0.01
