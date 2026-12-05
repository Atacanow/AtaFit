import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    """Her test için ayrı veritabanı, model ve rapor klasörü."""
    (tmp_path / "data").mkdir()
    csv = KOK / "data" / "gym_members_exercise_tracking.csv"
    if csv.exists():
        (tmp_path / "data" / csv.name).write_bytes(csv.read_bytes())
    monkeypatch.setenv("ATAFIT_KOK", str(tmp_path))
    monkeypatch.setenv("ATAFIT_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("ATAFIT_CANLI_MIN", "150")
    import atafit.ayarlar, atafit.model, atafit.db, atafit.egitim, atafit.asistan
    for m in (atafit.ayarlar, atafit.model, atafit.db, atafit.egitim, atafit.asistan):
        importlib.reload(m)
    return tmp_path


def test_etiket():
    from atafit.etiket import bir_tekrar_max, seviye_etiketi
    assert bir_tekrar_max(100, 1) == 100
    assert round(bir_tekrar_max(100, 5), 1) == 116.7
    assert bir_tekrar_max(100, 15) is None
    assert seviye_etiketi("Erkek", 80, {"bench": (50, 1)}) == 1          # 0.63 × vücut ağırlığı
    assert seviye_etiketi("Erkek", 80, {"bench": (80, 1), "squat": (100, 1)}) == 2
    assert seviye_etiketi("Erkek", 80, {"bench": (110, 1), "squat": (150, 1), "deadlift": (180, 1)}) == 3
    assert seviye_etiketi("Kadın", 60, {"squat": (80, 1)}) == 3          # kadın eşikleri farklı
    assert seviye_etiketi("Erkek", 80, {}) is None


def test_kan_okuma_ve_degerlendirme():
    from atafit.kan import kan_degerlendir, kan_metninden_oku
    metin = "Vitamin D (25-OH)   14.2  ng/mL  30 - 100\nVitamin B12 410 pg/mL\nAST (SGOT) 52 U/L 0 - 40\nHbA1c 5,9 %"
    d = kan_metninden_oku(metin)
    assert d["vitamin_d"] == {"deger": 14.2, "lab_ref": (30.0, 100.0)}     # "25" yanlışlıkla okunmamalı
    assert d["b12"]["deger"] == 410
    assert d["hba1c"]["deger"] == 5.9                                     # virgüllü ondalık
    tablo, eksik = kan_degerlendir(d, "Erkek")
    durum = dict(zip(tablo["Test"], tablo["Durum"]))
    assert "Düşük" in durum["D Vitamini (25-OH)"] and "Yüksek" in durum["AST"] and "Yüksek" in durum["HbA1c"]
    assert "Ferritin" in eksik
    # Türkçe büyük harf, birim çevirme, benzer adlı testler
    d = kan_metninden_oku("KREATİNİN 88 µmol/L\nHemoglobin A1c 41 mmol/mol\nHemoglobin (HGB) 14,1 g/dL 13,5 - 17,5\n"
                          "Serbest Testosteron 12 pg/mL\nTestosteron, Total: 5,2\nNon-HDL Kolesterol 150\n"
                          "Kolesterol (Total) 210 mg/dL\nCK-MB 18 U/L\nVitamin D3 (25-OH) 48 nmol/L", "Erkek")
    assert d["kreatinin"]["deger"] == 0.995 and d["hba1c"]["deger"] == 5.9 and d["hemoglobin"]["deger"] == 14.1
    assert d["testosteron"]["deger"] == 520 and d["total_kol"]["deger"] == 210 and d["vitamin_d"]["deger"] == 19.2
    assert "hdl" not in d and "ck" not in d
    tablo, _ = kan_degerlendir({"vitamin_d": {"deger": 25, "lab_ref": (30, 100)}}, "Erkek")
    assert "Normal" in tablo["Durum"][0]                                   # D vitamininde kanıta dayalı eşik: 20


def test_yag_orani():
    from atafit.yag import yag_kategorisi, yag_orani_navy
    assert abs(yag_orani_navy("Erkek", 178, 39, 88) - 18.0) < 0.2
    with pytest.raises(ValueError):
        yag_orani_navy("Kadın", 165, 32, 70)
    assert yag_kategorisi("Erkek", 12) == "Atletik" and yag_kategorisi("Kadın", 12) == "Esansiyel yağ"


def test_program_kurallari():
    from atafit.program import program_olustur, toplam_set
    program, _ = program_olustur(1, "kas_kazanimi", 6, ["omuz"])
    assert len(program) == 3 and program[0][0].startswith("Tüm vücut")  # başlangıç: 3 gün tüm vücut
    assert "Deadlift" not in str(program) and "Squat" not in str(program)  # başlangıçta güvenli alternatifler
    assert set(program[0][1]["Tekrar"]) <= {"8-10", "8-12", "10-12", "12-15"}  # ACSM: yeni başlayana 8-12 tekrar
    program, ayar = program_olustur(3, "kas_kazanimi", 6, ["kalça"])
    adlar = [g for g, _ in program]
    assert adlar == ["Çekiş A", "İtiş A", "Bacak A", "Çekiş B", "İtiş B", "Bacak B"]   # her kas haftada 2 gün
    itis = dict(program)["İtiş A"].set_index("Hareket")
    assert itis.loc["Bench press", "Tekrar"] == "4-6" and itis.loc["Bench press", "Set"] >= 2    # ağır temel hareket
    assert itis.loc["Lateral raise", "Tekrar"] == "tükenişe kadar"
    tum = str(program)
    for hareket in ("Squat", "Deadlift", "Military press", "Barbell row", "Romanian deadlift"):   # old school çekirdek
        assert hareket in tum
    for hareket in ("Overhead triceps extension", "Oturarak leg curl", "Ayakta calf raise"):    # uzun pozisyon
        assert hareket in tum
    assert any("⭐" in b for _, t in program for b in t["Bölge"])        # zayıf bölge işaretli
    assert any((t["Süperset"] != "").any() for _, t in program)        # süperset var
    # 2-3 günde aynı anda tek öncelikli bölge
    _, ayar = program_olustur(2, "kas_kazanimi", 3, ["kol", "omuz"])
    assert ayar["oncelik"] == ["kol"] and ayar["ertelenen"] == ["omuz"]


def test_denetim_ve_simulasyon_olcutleri():
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for seviye, gun in ((1, 3), (2, 4), (2, 6), (3, 5)):
        program, ayar = program_olustur(seviye, "kas_kazanimi", gun, [])
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "mezosiklus": mezosiklus(seviye)}, seviye, ayar["oncelik"])
        assert d["tamam"], (seviye, gun, [o for o in d["olcutler"] if not o["gecti"]])
        assert not d["bilinmeyen"] and max(d["sure_dk"]) <= denetim.SURE_UST
    # bilerek kötü program: denetim yakalamalı
    kotu = {"gunler": [{"gun": "Gün", "hareketler": [
        {"Bölge": "kol", "Hareket": "Barbell curl", "Set": 3, "Tekrar": "8-10", "Dinlenme": "45 sn"},
        {"Bölge": "göğüs", "Hareket": "Bench press", "Set": 3, "Tekrar": "4-6", "Dinlenme": "90 sn"}]}]}
    d = denetim.denetle(kotu, 2, [])
    kalan = {o["id"] for o in d["olcutler"] if not o["gecti"]}
    assert {"hacim_alt", "frekans", "siralama", "dinlenme", "deload", "temel", "uzun_pozisyon"} <= kalan
    # süperset seansı kısaltur
    a = [{"Bölge": "kol", "Hareket": "Barbell curl", "Set": 2, "Dinlenme": "90 sn", "Süperset": ""},
         {"Bölge": "kol", "Hareket": "Triceps pushdown", "Set": 2, "Dinlenme": "90 sn", "Süperset": ""}]
    b = [dict(h, **{"Süperset": "S1"}) for h in a]
    assert denetim.seans_suresi(b) < denetim.seans_suresi(a)
