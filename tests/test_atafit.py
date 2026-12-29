import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    """Her test için ayrı model ve rapor klasörü."""
    (tmp_path / "data").mkdir()
    csv = KOK / "data" / "gym_members_exercise_tracking.csv"
    if csv.exists():
        (tmp_path / "data" / csv.name).write_bytes(csv.read_bytes())
    monkeypatch.setenv("ATAFIT_KOK", str(tmp_path))
    import atafit.ayarlar, atafit.model, atafit.egitim, atafit.asistan
    for m in (atafit.ayarlar, atafit.model, atafit.egitim, atafit.asistan):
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
    program, ayar = program_olustur(1, "kas_kazanimi", 6, ["omuz"])
    # yeni başlayan: tek bir tüm vücut antrenmanı, en fazla 3 seans (ACSM 2009)
    assert [g for g, _ in program] == ["Tüm vücut"] and ayar["seans"] == 3
    from atafit import denetim as _d
    tam = program[0][1].to_dict("records")
    assert all(_d.seans_hacmi(tam)[k] >= 1 for k in _d.KASLAR), "tüm vücutta her kas her seansta çalışmalı"
    assert [g for g, _ in program_olustur(2, "kas_kazanimi", 4)[0]] == ["İtiş", "Çekiş", "Bacak"]   # orta: PPL
    assert "Deadlift" not in str(program) and "Squat" not in str(program)  # başlangıçta güvenli alternatifler
    assert set(program[0][1]["Tekrar"]) <= {"8-10", "8-12", "10-12", "12-15"}  # ACSM: yeni başlayana 8-12 tekrar
    program, ayar = program_olustur(3, "kas_kazanimi", 6, ["kalça"])
    adlar = [g for g, _ in program]
    assert adlar == ["İtiş", "Çekiş", "Bacak"] and ayar["seans"] == 6     # tek PPL döngüsü, haftada iki tur
    # her gün yalnızca kendi kaslarını çalıştırır (baldır ve karın her güne eklenebilir)
    from atafit import denetim
    from atafit.program import GUN_KASLARI, HER_GUNE
    for g, t in program:
        for ad in t["Hareket"]:
            ana = [k for k, c in denetim.KAS_KATKI[ad][1].items() if c >= 1]
            assert all(k in GUN_KASLARI[g] + HER_GUNE for k in ana), (g, ad)
    itis = dict(program)["İtiş"].set_index("Hareket")
    assert itis.loc["Bench press", "Tekrar"] == "4-6" and itis.loc["Bench press", "Set"] >= 2    # ağır temel hareket
    assert itis.loc["Lateral raise", "Tekrar"] == "tükenişe kadar"
    tum = str(program)
    for hareket in ("Squat", "Bench press", "Barbell row", "Romanian deadlift"):   # temel serbest ağırlık hareketleri
        assert hareket in tum
    for hareket in ("Oturarak leg curl", "Ayakta calf raise"):    # uzun pozisyon (arka kolda not olarak önerilir)
        assert hareket in tum
    assert any("⭐" in b for _, t in program for b in t["Bölge"])        # zayıf bölge işaretli
    assert any((t["Süperset"] != "").any() for _, t in program)        # süperset var
    # 2-3 günde aynı anda tek öncelikli bölge
    _, ayar = program_olustur(2, "kas_kazanimi", 3, ["kol", "omuz"])
    assert ayar["oncelik"] == ["kol"] and ayar["ertelenen"] == ["omuz"]
    # döngü bitince ertelenen bölge öne geçer, deneyim geçen süre kadar artar (1 yıllık simülasyon)
    from atafit.program import dongu_profili
    y = dongu_profili({"spor_yili": 0.9, "zayif_bolgeler": ["kol", "omuz"]}, 5, ["kol"])
    assert y["zayif_bolgeler"] == ["omuz", "kol"] and y["spor_yili"] == 1.0
    # yalnızca düzenli antrenman deneyime eklenir: 5 haftada 15 seanstan 9'u yapıldıysa 3 hafta
    from atafit.program import duzenli_hafta
    assert duzenli_hafta(9, 3, 5) == 3 and duzenli_hafta(20, 3, 5) == 5 and duzenli_hafta(0, 3, 5) == 0
    # başlangıç adlarıyla barfiks ve lat pulldown aynı ada (Lat pulldown) düşmesin
    from atafit.program import GUNLER, tekrarsiz, gorunen_ad
    cekis = [gorunen_ad(o if isinstance(o, str) else o[0], 1) for o in tekrarsiz([("Çekiş", GUNLER["Çekiş"])], 1)[0][1]]
    assert len(cekis) == len(set(cekis)), cekis
    # eksik kasa eklenen hareket, haftalık tavana sığacak kadar setle eklenir (simülasyonda baldır/karın açığı)
    program, ayar = program_olustur(2, "kas_kazanimi", 5, ["kalça"], {"set_tavani": 10})
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
    d = denetim.denetle({"gunler": gunler, "gun_sayisi": 5, "mezosiklus": [{"deload": True}],
                         "kisisel": {"set_tavani": 10}, "koruma": ayar["koruma"]}, 2, ["kalça"])
    assert all(o["gecti"] for o in d["olcutler"] if o["id"] in ("hacim_alt", "hacim_ust")), d["olcutler"]


def test_program_hareket_secimi():
    """Makine öncelikli seçim: dips, ayakta military press, dumbbell fly ve barfiks yok; göğüs bench + incline bench,
    arka kol skull crusher + pushdown. Deadlift Çekiş gününde değil (ertesi gün RDL ile aynı kalıp art arda iki gün);
    yalnızca Bacak günü haftada en çok bir kez geliyorsa (haftada 3 seans) RDL'nin yerine girer."""
    from atafit.program import program_olustur

    def adlar(program, gun=None):
        return {a for g, t in program if gun in (None, g) for a in t["Hareket"]}

    program, _ = program_olustur(2, "kas_kazanimi", 4)
    itis, cekis = adlar(program, "İtiş"), adlar(program, "Çekiş")
    assert not itis & {"Paralel bar dips", "Military press (ayakta barbell)", "Dumbbell fly"}, itis
    assert {"Pec deck (makinede fly)", "Smith machine shoulder press", "Skull crusher", "Incline bench press",
            "Triceps pushdown", "Bench press"} <= itis, itis
    assert not cekis & {"Deadlift", "Barfiks (chin-up)"}, cekis
    assert {"Close grip lat pulldown", "Lat pulldown", "Ters pec deck (arka omuz)", "Preacher curl"} <= cekis, cekis
    assert "Deadlift" not in adlar(program)
    # kuvvet: Bacak günü haftada bir kez geliyorsa deadlift RDL'nin yerinde; daha sık geliyorsa hiç yok
    program, _ = program_olustur(2, "kuvvet", 3)
    assert "Deadlift" in adlar(program, "Bacak") and "Romanian deadlift" not in adlar(program)
    program, _ = program_olustur(2, "kuvvet", 4)
    assert "Deadlift" not in adlar(program)
    # RDL yapılamıyorsa kalça menteşesi deadlift ile korunur, ama yalnızca haftada en çok bir kez
    program, _ = program_olustur(2, "kas_kazanimi", 3, kisisel={"kacinilan": ["rdl"]})
    assert "Deadlift" in adlar(program, "Bacak"), adlar(program, "Bacak")
    program, _ = program_olustur(2, "kas_kazanimi", 5, kisisel={"kacinilan": ["rdl"]})
    assert "Deadlift" not in adlar(program)
    # pec deck yapılamıyorsa dumbbell fly, ters pec deck yapılamıyorsa reverse fly
    program, _ = program_olustur(3, "kas_kazanimi", 6, kisisel={"kacinilan": ["pec_deck", "ters_pec_deck"]})
    assert {"Dumbbell fly", "Arka omuz fly (reverse fly)"} <= adlar(program), adlar(program)


def test_baslangic_uc_set():
    """Yeni başlayan makinede başlar (önce formu koruyarak set yapmayı öğrenir) ve kol, baldır, karın dışındaki her
    bölgenin hareketinde 3 set yapar (Krieger 2009: 2-3 set tek setten daha çok kuvvet). Kişi sınır seçmediyse seans
    sınırı 22 set. Sınır dolarsa önce kol, baldır ve karın hareketleri 1 sete iner; ana hareketler en son ve hep
    birlikte kesilir (biri 1 sete inerken diğeri 3 sette kalmaz)."""
    from atafit import denetim
    from atafit.program import program_olustur
    ana = ("Leg press", "Makinede göğüs press", "Oturarak kablo row", "Makinede omuz press", "Oturarak leg curl")
    for gun in (2, 3):
        program, _ = program_olustur(1, "kas_kazanimi", gun)
        tablo = dict(program)["Tüm vücut"].set_index("Hareket")
        assert all(tablo.loc[ad, "Set"] >= 3 for ad in ana), tablo["Set"].to_dict()
        assert not {"Goblet squat", "Dumbbell romanian deadlift", "Romanian deadlift"} & set(tablo.index)
        assert denetim.seans_seti(dict(program)["Tüm vücut"].to_dict("records")) <= denetim.BASLANGIC_SEANS_SET_UST
    for kisisel in ({"seans_dk": 45}, {"seans_set": 14}, {"seans_dk": 60}):
        program, _ = program_olustur(1, "kas_kazanimi", 3, kisisel=kisisel)
        tablo = dict(program)["Tüm vücut"].set_index("Hareket")["Set"]
        ana_set = [tablo[ad] for ad in ana]
        assert max(ana_set) - min(ana_set) <= 1, (kisisel, tablo.to_dict())
        if min(ana_set) < 3:
            assert all(v == 1 for ad, v in tablo.items() if ad not in ana), (kisisel, tablo.to_dict())
    # kişi set tavanı ya da öncelikli bölge seçtiyse haftalık en az hacim (baldır, karın, kalça) 3. setten önce gelir
    from atafit.program import mezosiklus
    for gun, kisisel, zayif in ((3, {"seans_set": 18}, []), (3, {"seans_set": 14}, []), (3, None, ["kol"]),
                                (2, None, ["bacak"])):
        program, ayar = program_olustur(1, "kas_kazanimi", gun, zayif, kisisel)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(1),
                             "kisisel": ayar["kisisel"]}, 1, ayar["oncelik"])
        assert d["tamam"], (gun, kisisel, zayif, [(o["id"], o["detay"]) for o in d["olcutler"] if not o["gecti"]])


def test_dar_seans_tavani_ve_oncelik_sirasi():
    """Deadlift Çekiş gününden çıkınca kalça yalnız yarım setler alıyor: dar seans set tavanında açığı yarım setle
    çalıştıran hareketler (squat, RDL, leg press) adım adım kapatır. Öncelikli (⭐) Smith omuz press, öncelikli
    olmayan pec deck'in arkasında kalmaz (sıralama ölçütü)."""
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for gun, zayif, kisisel in ((4, [], {"seans_set": 14}), (5, [], {"seans_set": 14}), (6, ["kol", "omuz"], {"seans_set": 20})):
        program, ayar = program_olustur(2, "kas_kazanimi", gun, zayif, kisisel)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(2),
                             "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, 2, ayar["oncelik"])
        assert d["tamam"], (gun, zayif, kisisel, [(o["id"], o["detay"]) for o in d["olcutler"] if not o["gecti"]])


def test_dogrulama_olcut_sayisi_veriden():
    """Ölçüt seti değişince (Toparlanma eklendi) Doğrulama sayfası eski sayıyı yazmasın: sayı turun kendi verisinden."""
    import re
    app = (KOK / "docs" / "app.js").read_text(encoding="utf8")
    assert not re.search(r"\b1[0-9] ölçüt", app), "ölçüt sayısı app.js'te sabit yazılmış"


def test_simulasyon_sure_ve_hedef_cesitliligi():
    """Doğrulama simülasyonu sihirbazın bütün süre ve hedef seçeneklerini dener. Bunlar ayrı üreteçten gelir: temel
    profiller ve set tavanları önceki turlarla aynı kalır, turlar karşılaştırılabilir."""
    import numpy as np
    sys.path.insert(0, str(KOK / "scripts"))
    import simulasyon_testi as S
    from atafit import program as P
    assert S.UI_SURE == [None] + [d for d in P.SEANS_SURELERI if d < 80]     # 80, arayüzde "80 dk ve üstü" (seçilmemiş)
    assert set(S.HEDEFLER) == set(P.HEDEF_AYAR)
    akis = lambda: [np.random.default_rng(S.TOHUM + i) for i in range(3)]
    (r1, k1, _), (r2, k2, c2) = akis(), akis()
    eski = [S.profil_uret(r1, k1) for _ in range(S.N)]
    yeni = [S.profil_uret(r2, k2, c2) for _ in range(S.N)]
    assert [S.ayar_cikar(p) for p in yeni] == eski
    assert {(p.get("kisisel") or {}).get("seans_dk") for p in yeni} == set(S.UI_SURE)
    assert {p["hedef"] for p in yeni} == set(S.HEDEFLER)
    assert all(p["hedef"] == "kas_kazanimi" for p in eski) and not any("seans_dk" in (p.get("kisisel") or {}) for p in eski)
    p = next(p for p in yeni if p["hedef"] == "kuvvet" and (p.get("kisisel") or {}).get("seans_dk") == 30)
    assert S.ayar_cikar(p, sure=False)["kisisel"]["seans_dk"] == 30 and S.ayar_cikar(p, sure=False)["hedef"] == "kas_kazanimi"
    assert S.ayar_cikar(p, hedef=False)["hedef"] == "kuvvet" and p["kisisel"]["seans_dk"] == 30      # girdi değişmez


def test_simulasyon_secilen_sure_asilmaz(ortam):
    """Simülasyondaki profillerde hiçbir seans programın süresini aşmaz. Program, seçilen süreyi yalnız yeni başlayan
    30 dakika seçince uzatır (45 dk) ve bunu notta söyler; simülasyon bu kişileri ayrıca sayar."""
    import numpy as np
    sys.path.insert(0, str(KOK / "scripts"))
    import simulasyon_testi as S
    from atafit import egitim
    from atafit.asistan import Asistan
    egitim.calistir()
    a = Asistan()
    ur = [np.random.default_rng(S.TOHUM + i) for i in range(3)]
    profiller = [p for p in (S.profil_uret(*ur) for _ in range(300)) if (p.get("kisisel") or {}).get("seans_dk")]
    uzatilan = 0
    for p in profiller:
        k, istenen = S.programi_dene(p, a), p["kisisel"]["seans_dk"]
        assert next(o for o in k["d"]["olcutler"] if o["id"] == "sure")["gecti"], (p, k["d"]["sure_dk"])
        assert k["dk"] == istenen and k["uzatildi"] == (k["seviye"] == 1 and istenen == 30)
        assert k["uzatildi"] or max(k["d"]["sure_dk"]) <= istenen
        uzatilan += k["uzatildi"]
    assert uzatilan


def test_overhead_yalniz_skull_crusher_yapamayana(ortam):
    """Arka kol skull crusher + pushdown. Overhead extension yalnız skull crusher yapamayanın programına girer;
    rapor, Bilim ve SSS herkese overhead önermez, herkesin programında varmış gibi anlatmaz."""
    from atafit import bilim, egitim, sss
    from atafit.asistan import Asistan
    egitim.calistir()
    a = Asistan()
    p = dict(yas=28, cinsiyet="Erkek", kilo=80, boy_cm=178, yag_orani=15, dinlenik_nabiz=60, haftalik_gun=3,
             dinlenme_sn=120, su=3, spor_yili=8, hedef="kas_kazanimi", zayif_bolgeler=[])
    adlar = lambda r: {h["Hareket"] for g in r["program"]["gunler"] for h in g["hareketler"]}
    notlar = lambda r: " ".join(n["metin"] for n in r["bilim"]["kanitlar"]).lower()
    r = a.yardim_et(p)
    assert {"Skull crusher", "Triceps pushdown"} <= adlar(r) and "Overhead triceps extension" not in adlar(r)
    assert "overhead" not in notlar(r)
    r = a.yardim_et(dict(p, kisisel={"kacinilan": ["skull"]}))
    assert "Overhead triceps extension" in adlar(r) and "Skull crusher" not in adlar(r)
    assert "overhead" in notlar(r)
    uzun = next(b for b in bilim.BULGULAR if b["id"] == "uzun")
    assert "skull crusher" in uzun["programda"].lower()
    soru = next(x for x in sss.SSS if x["id"] == "uzun_pozisyon")
    assert "skull crusher" in soru["cevap"].lower()


def test_eklenen_hareket_komsu_gunde_ayni_agir_kalip_olmaz():
    """Yedek yollar (leg curl ya da hip thrust yapılamayınca RDL) ağır kalıbı Bacak gününün komşusu Çekiş'e koymaz:
    Toparlanma ölçütü (aynı ağır kalıp art arda iki günde yok)."""
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for sv, hedef, gun, zayif, kisisel in (
            (2, "kas_kazanimi", 4, [], {"kacinilan": ["leg_curl", "leg_curl_yat"]}),
            (2, "kas_kazanimi", 3, ["kalça"], {"kacinilan": ["hip_thrust", "bulgarian"]}),
            (3, "kas_kazanimi", 6, ["kalça", "bacak"], {"kacinilan": ["hip_thrust", "bulgarian", "leg_curl_yat"]})):
        program, ayar = program_olustur(sv, hedef, gun, zayif, kisisel)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(sv),
                             "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, sv, ayar["oncelik"])
        top = next(o for o in d["olcutler"] if o["id"] == "toparlanma")
        assert top["gecti"], (sv, gun, zayif, kisisel, top["detay"])


def test_gogus_yedekleri_bitince_pec_deck():
    """Bench ve incline dumbbell press'i yapamayan yeni başlayan göğüssüz kalmaz: son yedek pec deck (makine; dips yok)."""
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for sv, gun, kac in ((1, 3, ["bench", "incline_db"]), (2, 3, ["bench", "incline", "incline_db"])):
        program, ayar = program_olustur(sv, "kas_kazanimi", gun, [], {"kacinilan": kac})
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        adlar = {h["Hareket"] for g in gunler for h in g["hareketler"]}
        assert "Pec deck (makinede fly)" in adlar and not adlar & {"Paralel bar dips", "Destekli dips (makine)"}, adlar
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(sv),
                             "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, sv, ayar["oncelik"])
        kalan = {o["id"]: o["detay"] for o in d["olcutler"] if not o["gecti"]}
        if sv == 1:          # ileri seviyede bütün göğüs presleri işaretlenince yalnız pec deck kalır, hacim açığı beklenen
            assert "göğüs" not in kalan.get("hacim_alt", "") and "frekans" not in kalan, (sv, kalan)


def test_site_metinleri_yeni_kurallarla_ayni():
    """İnceleme bulguları: kaynak abartılmasın (Haugen 2023'te kas büyümesi 5 çalışma), SSS yeni başlayanın 22 set
    sınırını ve 3 setini anlatsın, Güncellemeler deadlift koşulunu ve leg press setini doğru yazsın."""
    import json as _json
    from atafit import bilim, sss
    assert "5 çalışma" in bilim.KAYNAKLAR["haugen2023"]["ozet"]
    p = dict(hedef="kas_kazanimi")
    program = {"gunler": [{"gun": "Tüm vücut", "hareketler": [{"Hareket": "Leg press", "Bölge": "bacak", "Set": 3}]}]}
    notlar = " ".join(n["metin"] for n in bilim.kanitlar(p, 1, [], "US Navy formülü", [], program))
    assert "aynı ölçüde büyüt" not in notlar and "fark bulunmadı" in notlar
    cevap = {x["id"]: x["cevap"] for x in sss.SSS}
    assert "yeni başlayanda 22" in cevap["set_sayisi"] and "3 set" in cevap["iki_set"]
    kayitlar = _json.loads((KOK / "docs" / "veri" / "guncellemeler.json").read_text(encoding="utf8"))["guncellemeler"]
    g = next(k for k in kayitlar if k["baslik"] == "Daha iyi antrenman programları")   # sonraki kayıtlar üste eklenir
    metin = " ".join(g["maddeler"])
    assert "en çok 3 gün" in metin and "leg press 4" in metin


def test_back_extension_kalca_mentesesinin_yedegi():
    """RDL yapamayan ve deadlift'i de gelemeyen (haftada 4+ gün ya da deadlift yapamıyor) orta/ileri kişide kalça
    menteşesi kalmıyordu (yıllık simülasyonda 21 kişi). Back extension yedek olarak gelir; yeni başlayan iki leg curl'ü
    de yapamıyorsa dumbbell RDL değil back extension alır (kalça menteşesi orta seviyede)."""
    from atafit import denetim, form, program
    from atafit.poz3d import POZ3D
    from atafit.program import mezosiklus, program_olustur

    def kur(sv, gun, kacinilan):
        program, ayar = program_olustur(sv, "kas_kazanimi", gun, [], {"kacinilan": kacinilan}, yas=30)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(sv),
                             "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, sv, ayar["oncelik"])
        adlar = [h["Hareket"] for g in gunler for h in g["hareketler"]]
        return adlar, {o["id"]: o for o in d["olcutler"]}

    for sv, gun, kac in ((2, 4, ["rdl"]), (3, 6, ["rdl"]), (2, 3, ["rdl", "deadlift"])):
        adlar, o = kur(sv, gun, kac)
        assert "Back extension" in adlar and "Romanian deadlift" not in adlar and "Deadlift" not in adlar, (sv, gun, adlar)
        assert o["temel"]["gecti"] and o["toparlanma"]["gecti"], (sv, gun, o["temel"]["detay"])
    adlar, _ = kur(2, 3, ["rdl"])                                   # haftada 3 gün: deadlift önce gelir
    assert "Deadlift" in adlar and "Back extension" not in adlar
    adlar, _ = kur(1, 3, ["leg_curl", "leg_curl_yat"])
    assert "Back extension" in adlar and not {"Dumbbell romanian deadlift", "Romanian deadlift"} & set(adlar), adlar
    # nasıl yapılır ve 3B gösterim
    assert "back_ext" in form.FORM and "back_ext" in POZ3D and form.ad_anahtar()["Back extension"] == "back_ext"


def test_her_oncelikli_bolge_bir_seansin_basinda():
    """Kol, baldır ve göğüs öncelikli: baldır İtiş gününde olduğundan kol ve baldır İtiş'in ilk iki yerini alınca
    yalnız İtiş'te çalışan göğüs açıkta kalıyordu. Paylaştırma, bütün bölgeleri yerleştiren sırayı bulur."""
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for zayif in (["kol", "baldır", "göğüs"], ["baldır", "kol", "göğüs"], ["kol", "göğüs", "baldır"]):
        program, ayar = program_olustur(3, "kas_kazanimi", 6, zayif, {"seans_set": 16}, yas=30)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(3),
                             "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, 3, ayar["oncelik"])
        o = next(x for x in d["olcutler"] if x["id"] == "oncelik")
        assert "başında" not in o["detay"], (zayif, o["detay"])


def test_cekis_gununde_bacak_hareketi_yok():
    """Çekiş günü sırt, arka omuz ve pazu (kullanıcının kararı, 2026-12-17): kalça ve arka bacak açığı Çekiş'e
    hareket eklenerek kapatılmaz (hip thrust, leg curl yok). Baldır ve karın her güne girebilir."""
    import itertools
    from atafit import denetim
    from atafit.program import program_olustur
    for sv, hedef, gun, zayif, kis in itertools.product((2, 3), ("kas_kazanimi", "kuvvet", "yag_yakma"), (3, 4, 5, 6),
                                                       ([], ["kalça"], ["bacak"]), (None, {"seans_set": 14})):
        program, _ = program_olustur(sv, hedef, gun, zayif, kis)
        for g, t in program:
            if g == "Çekiş":
                for h in t.to_dict("records"):
                    katki = denetim.KAS_KATKI.get(h["Hareket"], (None, {}))[1]
                    assert not {"kalça", "arka bacak", "ön bacak"} & set(katki), (sv, hedef, gun, zayif, kis, h["Hareket"])


def test_toparlanma_olcutu():
    """Aynı ağır kalıp (squat, kalça menteşesi, yatay itiş) art arda iki günde yüklenmez (Morán-Navarro 2017, Belcher
    2019); ağır deadlift haftada en fazla bir kez gelir."""
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur

    def h(bolge, ad, set_=2):
        return {"Bölge": bolge, "Hareket": ad, "Set": set_, "Tekrar": "6-8", "Dinlenme": "2 dk", "Süperset": ""}

    def toparlanma(gunler, seans, seviye=2):
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": seans, "mezosiklus": mezosiklus(seviye)}, seviye, [])
        return next(o for o in d["olcutler"] if o["id"] == "toparlanma")

    eski = [{"gun": "İtiş", "hareketler": [h("göğüs", "Bench press")]},
            {"gun": "Çekiş", "hareketler": [h("sırt", "Deadlift")]},
            {"gun": "Bacak", "hareketler": [h("bacak", "Squat"), h("bacak", "Romanian deadlift")]}]
    o = toparlanma(eski, 3)
    assert not o["gecti"] and "kalça menteşesi" in o["detay"], o
    sik = [{"gun": "İtiş", "hareketler": [h("göğüs", "Bench press")]},
           {"gun": "Çekiş", "hareketler": [h("sırt", "Lat pulldown")]},
           {"gun": "Bacak", "hareketler": [h("bacak", "Squat"), h("kalça", "Deadlift")]}]
    assert toparlanma(sik, 3)["gecti"]
    o = toparlanma(sik, 6)
    assert not o["gecti"] and "deadlift" in o["detay"].lower(), o
    for seviye, hedef, gun in ((2, "kas_kazanimi", 3), (2, "kas_kazanimi", 4), (3, "kas_kazanimi", 6),
                               (2, "kuvvet", 3), (1, "kas_kazanimi", 3)):
        program, ayar = program_olustur(seviye, hedef, gun)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        assert toparlanma(gunler, ayar["seans"], seviye)["gecti"], (seviye, hedef, gun)


def test_mezosiklus_tukenis_ve_deload():
    """Zirve haftasında çok eklemli hareketler tükenişe 1 tekrar kala biter, tükeniş yalnızca izole hareketlerin son
    setinde (Refalo 2024, Morán-Navarro 2017). Deload'da setler yarıya iner, ağırlık korunur (Bell 2023, Rogerson 2024)."""
    from atafit.program import MEZOSIKLUS
    zirve = next(h for h in MEZOSIKLUS if h["hafta"] == 4)
    assert zirve["rir"] == 1 and "izole" in zirve["aciklama"]
    deload = next(h for h in MEZOSIKLUS if h.get("deload"))
    assert "yarıya" in deload["aciklama"] and "ağırlığı koru" in deload["aciklama"]
    assert "%10" not in deload["aciklama"]
    # Takip ekranı ve SSS cevabı program metniyle aynı deload'u anlatır
    from atafit import sss
    app = (KOK / "docs" / "app.js").read_text(encoding="utf8")
    assert "ağırlık %10 düşük" not in app and "tek set" not in app
    cevap = next(x for x in sss.SSS if x["id"] == "deload")["cevap"]
    assert "%10" not in cevap and "yarıya" in cevap and "ağırlık aynı" in cevap


def test_denetim_ve_simulasyon_olcutleri():
    from atafit import denetim
    from atafit.program import mezosiklus, program_olustur
    for seviye, gun in ((1, 2), (1, 3), (2, 3), (2, 4), (2, 6), (3, 5)):
        program, ayar = program_olustur(seviye, "kas_kazanimi", gun, [])
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = denetim.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(seviye)},
                            seviye, ayar["oncelik"])
        assert d["tamam"], (seviye, gun, [o for o in d["olcutler"] if not o["gecti"]])
        assert not d["bilinmeyen"] and max(d["sure_dk"]) <= denetim.SURE_UST
    # bilerek kötü program: denetim yakalamalı
    kotu = {"gunler": [{"gun": "Gün", "hareketler": [
        {"Bölge": "kol", "Hareket": "Barbell curl", "Set": 3, "Tekrar": "8-10", "Dinlenme": "45 sn"},
        {"Bölge": "göğüs", "Hareket": "Bench press", "Set": 3, "Tekrar": "4-6", "Dinlenme": "90 sn"}]}]}
    d = denetim.denetle(kotu, 2, [])
    kalan = {o["id"] for o in d["olcutler"] if not o["gecti"]}
    assert {"hacim_alt", "frekans", "siralama", "dinlenme", "deload", "temel", "uzun_pozisyon"} <= kalan
    # süperset seansı kısaltır
    a = [{"Bölge": "kol", "Hareket": "Barbell curl", "Set": 2, "Dinlenme": "90 sn", "Süperset": ""},
         {"Bölge": "kol", "Hareket": "Triceps pushdown", "Set": 2, "Dinlenme": "90 sn", "Süperset": ""}]
    b = [dict(h, **{"Süperset": "S1"}) for h in a]
    assert denetim.seans_suresi(b) < denetim.seans_suresi(a)


def test_egitim_hatti(ortam):
    from atafit import egitim
    from atafit import model as M
    s1 = egitim.calistir()                                               # Kaggle verisiyle
    assert s1["tur"] == "kaggle" and s1["metrikler"]["macro_f1"] > 0.7
    assert (ortam / "reports" / "v1" / "eda.json").exists()
    assert "seans_suresi" not in M.kayit_oku()["surumler"][0]["ozellikler"]   # sızıntılı sütun modele girmez
    assert M.kayit_oku()["yayinda"] == s1["surum"]
    s2 = egitim.calistir()                                               # aynı veriyle ikinci eğitim: terfi kuralı çalışır
    assert "sonuc" in s2["terfi"]
    json.loads((ortam / "reports" / "v2" / "metrikler.json").read_text())

def test_asistan_raporu_uctan_uca(ortam):
    from atafit import bilim, egitim
    from atafit.asistan import Asistan
    egitim.calistir()
    profil = {"yas": 24, "cinsiyet": "Erkek", "kilo": 82, "boy_cm": 178, "olculer": {"boyun_cm": 39, "bel_cm": 88},
              "dinlenik_nabiz": 64, "haftalik_gun": 4, "dinlenme_sn": 180, "su": 2.8, "spor_yili": 2,
              "hedef": "kas_kazanimi", "zayif_bolgeler": ["omuz"]}
    rapor = Asistan().yardim_et(profil, kan={"vitamin_d": 14, "ferritin": 22})
    assert rapor["yag"]["oran"] == 18.0
    assert rapor["seviye"]["seviye"] <= 2 and rapor["program"]["gun_sayisi"] == 4
    assert rapor["bilim"]["beslenme"]["kalori"][0] > rapor["bilim"]["beslenme"]["idame"]       # kas kazanımı: fazla
    assert any("ais_demir" in k["kaynak"] for k in rapor["bilim"]["kanitlar"])                  # ferritin 22 < 35
    assert len(bilim.kaynak_listesi()) == len(bilim.KAYNAKLAR)
    assert "D Vitamini (25-OH)" in sum(rapor["kan"]["gidilecek_branslar"].values(), [])
    assert "uygun" in rapor["program"]["dinlenme"]["yorum"]               # kas için 3 dk uygun
    assert all("toplam_set" in g for g in rapor["program"]["gunler"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_tarayici_motoru_python_ile_ayni(ortam):
    """docs/yerel.js, Python asistanıyla aynı raporu üretmeli (GitHub Pages'te sunucusuz çalışma)."""
    from atafit import egitim
    from atafit.asistan import Asistan
    egitim.calistir()
    paket = ortam / "docs" / "veri" / "atafit.json"
    assert paket.exists()
    # öncelik ve koruma: kullanıcının durumu, 60 yaş üstü, dar seans set tavanı
    kullanici = dict(yas=30, cinsiyet="Erkek", kilo=85, boy_cm=180, yag_orani=14, dinlenik_nabiz=58, haftalik_gun=6,
                     dinlenme_sn=120, su=3, spor_yili=8, hedef="kas_kazanimi", zayif_bolgeler=["omuz", "kol"],
                     kisisel={"seans_set": 16})
    profiller = [
        dict(yas=24, cinsiyet="Erkek", kilo=82, boy_cm=178, boyun_cm=39, bel_cm=88, dinlenik_nabiz=64, haftalik_gun=4,
             dinlenme_sn=180, su=2.8, spor_yili=2, hedef="kas_kazanimi", zayif_bolgeler=["omuz", "sırt"],
             kan={"vitamin_d": 14, "ferritin": 22, "ldl": 142}),
        dict(yas=41, cinsiyet="Kadın", kilo=63, boy_cm=164, yag_orani=27.5, dinlenik_nabiz=70, haftalik_gun=6,
             dinlenme_sn=45, su=2.0, spor_yili=6, hedef="kuvvet", zayif_bolgeler=["kalça"]),
        dict(yas=28, cinsiyet="Erkek", kilo=80, boy_cm=178, yag_orani=15, dinlenik_nabiz=60, haftalik_gun=3,
             dinlenme_sn=120, su=3, spor_yili=8, hedef="kas_kazanimi", zayif_bolgeler=[], kisisel={"kacinilan": ["skull"]}),
        # kişisel ayarlar: set tavanı, kısa seans, yapılamayan hareketler
        dict(yas=29, cinsiyet="Erkek", kilo=90, boy_cm=183, yag_orani=17, dinlenik_nabiz=58, haftalik_gun=5,
             dinlenme_sn=120, su=3, spor_yili=5, hedef="kas_kazanimi", zayif_bolgeler=["kalça", "kol"],
             kisisel={"set_tavani": 10, "seans_dk": 60, "kacinilan": ["hip_thrust", "rdl", "overhead", "dips"]}),
        dict(yas=19, cinsiyet="Kadın", kilo=58, boy_cm=166, yag_orani=24, dinlenik_nabiz=72, haftalik_gun=3,
             dinlenme_sn=90, su=2, spor_yili=0.5, hedef="genel_saglik", zayif_bolgeler=["sırt"],
             kisisel={"set_tavani": 16, "seans_dk": 45, "kacinilan": ["squat", "deadlift"]}),
        kullanici,
        dict(kullanici, yas=65),
        dict(kullanici, haftalik_gun=4, zayif_bolgeler=["bacak", "baldır"], kisisel={"seans_set": 12}),
        # aynı aşamada kesme sırası (öncelikli kası 3 doğrudan setin altına düşürmeyen önce) ve haftalık set tavanı
        dict(yas=26, cinsiyet="Kadın", kilo=61, boy_cm=167, yag_orani=23, dinlenik_nabiz=66, haftalik_gun=4,
             dinlenme_sn=120, su=2.4, spor_yili=3, hedef="kas_kazanimi", zayif_bolgeler=["bacak", "baldır"],
             kisisel={"seans_set": 16}),
        dict(yas=34, cinsiyet="Erkek", kilo=78, boy_cm=176, yag_orani=16, dinlenik_nabiz=62, haftalik_gun=4,
             dinlenme_sn=150, su=2.8, spor_yili=2, hedef="kas_kazanimi", zayif_bolgeler=["omuz"],
             kisisel={"set_tavani": 8}),
        # öncelikli kasa yer açma (orta seviye, 5 gün, kol + baldır) ve yetmedi notunun nedeni (göğüs + omuz, 6 gün)
        dict(kullanici, haftalik_gun=5, spor_yili=2, zayif_bolgeler=["kol", "baldır"], kisisel=None),
        dict(kullanici, zayif_bolgeler=["göğüs", "omuz"], kisisel=None),
        dict(kullanici, zayif_bolgeler=["göğüs", "omuz"], kisisel={"seans_set": 20}),
    ]
    a = Asistan()
    beklenen = []
    for p in profiller:
        pp = dict(p)
        if "boyun_cm" in pp:
            pp["olculer"] = {"boyun_cm": pp["boyun_cm"], "bel_cm": pp["bel_cm"]}
        beklenen.append(a.yardim_et(pp, kan=p.get("kan")))
    betik = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
             "console.log(JSON.stringify(JSON.parse(process.argv[3]).map(p=>m.yardimEt(p))))")
    cikti = subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(paket), json.dumps(profiller)],
                           capture_output=True, text=True, check=True).stdout
    for py, js in zip(beklenen, json.loads(cikti)):
        py = json.loads(json.dumps(py, ensure_ascii=False))
        for k, v in py["seviye"]["olasiliklar"].items():
            assert abs(v - js["seviye"]["olasiliklar"][k]) < 1e-4
        assert py["seviye"]["seviye"] == js["seviye"]["seviye"]
        assert py["yag"] == js["yag"] and py["program"] == js["program"]
        assert py["kan"].get("gidilecek_branslar") == js["kan"].get("gidilecek_branslar")
        assert py["bilim"] == js["bilim"]

    # 300 rastgele profil: program, denetim, hacim ve beslenme birebir aynı
    import numpy as np
    sys.path.insert(0, str(KOK / "scripts"))
    import simulasyon_testi as S
    rng = np.random.default_rng(11)
    krng = np.random.default_rng(12)        # seans set tavanı ayrı akıştan: profiller eskisiyle aynı kalır
    profiller = []
    for _ in range(300):
        p = S.profil_uret(rng)
        p["hedef"] = str(rng.choice(["kas_kazanimi", "yag_yakma", "kuvvet", "genel_saglik"]))
        t = krng.choice([0, 12, 14, 16, 18, 20])
        if t:
            p["kisisel"] = {"seans_set": int(t)}
        profiller.append(p)
    girdi = ortam / "profiller.json"
    girdi.write_text(json.dumps(profiller, ensure_ascii=False))
    betik3 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3])).map(p=>m.yardimEt(p))))")
    js3 = json.loads(subprocess.run(["node", "-e", betik3, str(KOK / "docs" / "yerel.js"), str(paket), str(girdi)],
                                    capture_output=True, text=True, check=True).stdout)
    for p, js in zip(profiller, js3):
        py = json.loads(json.dumps(a.yardim_et(p), ensure_ascii=False))
        assert py["program"] == js["program"] and py["bilim"] == js["bilim"]

    # süre sınırının en zor tuttuğu profiller: program motoru doğrudan, koruma açık ve kapalı
    from atafit.program import program_olustur
    sure_profilleri = [list(p) + [yas] for p in SURE_SINIRI_PROFILLERI for yas in (25, 65)]
    betik8 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(process.argv[3]).map(p=>m._program(...p).program)))")
    js8 = json.loads(subprocess.run(["node", "-e", betik8, str(KOK / "docs" / "yerel.js"), str(paket),
                                     json.dumps(sure_profilleri)], capture_output=True, text=True, check=True).stdout)
    for (sv, hedef, gun, oncelik, kisisel, yas), js in zip(sure_profilleri, js8):
        py, _ = program_olustur(sv, hedef, gun, oncelik, kisisel, yas=yas)
        assert [(g, t.to_dict("records")) for g, t in py] == [(g["gun"], g["hareketler"]) for g in js]
    # son çarenin kuvvette ana kaldırışı koruması (tasma_duzelt doğrudan)
    from atafit.program import tasma_duzelt
    durumlar = [(z, k, h) for z, k in (([], False), (["sırt"], True)) for h in ("kuvvet", "kas_kazanimi")]
    betik9 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([g,z,k,h])=>m._tasma(g,2,z,{seans_dk:30},3,k,h))))")
    girdi9 = [[[list(x) for x in _son_care_gunleri(z, k)], z, k, h] for z, k, h in durumlar]
    js9 = json.loads(subprocess.run(["node", "-e", betik9, str(KOK / "docs" / "yerel.js"), str(paket),
                                     json.dumps(girdi9, ensure_ascii=False)], capture_output=True, text=True,
                                    check=True).stdout)
    for (z, k, h), js in zip(durumlar, js9):
        py = tasma_duzelt(_son_care_gunleri(z, k), 2, z, {"seans_dk": 30}, 3, k, h)
        assert [list(x) for x in py] == js, (z, k, h)

    # 900 kullanıcılık veri seti (kişisel sınırlar, kaçınılan hareketler, öncelikler) ve döngü yenilemesi:
    # program birebir aynı, bir günde aynı hareket iki kez yok
    import pandas as pd
    import yillik_simulasyon as Y
    from atafit.program import dongu_profili
    veri = []
    for _, r in pd.read_csv(Y.CSV).iterrows():
        p, _, _ = Y.profil_cevir(r)
        js_p = {k: v for k, v in p.items() if k != "olculer"}
        js_p.update(p.get("olculer") or {})
        veri.append((p, js_p))
    (ortam / "veri900.json").write_text(json.dumps([j for _, j in veri], ensure_ascii=False))
    betik6 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3])).map(p=>{const r=m.yardimEt(p);"
              "const y=m.donguProfili(p,10,r.program.zayif_bolgeler);return [r.program,y,m.yardimEt(y).program];})))")
    js6 = json.loads(subprocess.run(["node", "-e", betik6, str(KOK / "docs" / "yerel.js"), str(paket),
                                     str(ortam / "veri900.json")], capture_output=True, text=True, check=True).stdout)
    for (p, _), (js_prog, js_y, js_prog2) in zip(veri, js6):
        py = json.loads(json.dumps(a.yardim_et(p), ensure_ascii=False))["program"]
        assert py == js_prog
        for g in py["gunler"]:
            adlar = [h["Hareket"] for h in g["hareketler"]]
            assert len(adlar) == len(set(adlar)), (g["gun"], adlar)
        y = dongu_profili(p, 10, py["zayif_bolgeler"])
        assert y["spor_yili"] == js_y["spor_yili"] and y["zayif_bolgeler"] == js_y["zayif_bolgeler"]
        assert json.loads(json.dumps(a.yardim_et(y), ensure_ascii=False))["program"] == js_prog2

    # Tahlil okuyucu: 300 sahte raporda aynı sonuç
    from atafit.kan import kan_metninden_oku
    metinler = [list(S.rapor_uret(rng)[::2]) for _ in range(300)]
    (ortam / "metin.json").write_text(json.dumps(metinler, ensure_ascii=False))
    betik4 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3])).map(([t,c])=>m.kanMetnindenOku(t,c))))")
    js4 = json.loads(subprocess.run(["node", "-e", betik4, str(KOK / "docs" / "yerel.js"), str(paket),
                                     str(ortam / "metin.json")], capture_output=True, text=True, check=True).stdout)
    assert [json.loads(json.dumps(kan_metninden_oku(t, c))) for t, c in metinler] == js4

    # Kanıt katmanı: her hedef ve seviyede Python ile tarayıcı birebir aynı
    import itertools
    from atafit import bilim, program as P
    paket_js = json.loads(paket.read_text())
    girdiler = []
    for hedef, seviye, gun in itertools.product(P.TEKRAR, (1, 2, 3), (2, 3, 4, 5, 6)):
        prog, _ = P.program_olustur(seviye, hedef, gun, ["omuz"])
        gunler = [{"gun": g, "toplam_set": P.toplam_set(t), "hareketler": t.to_dict("records")} for g, t in prog]
        girdiler.append(dict(hedef=hedef, seviye=seviye, gun=gun, gunler=gunler))
    betik2 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3])).map(g=>[m._hacim(g.gunler,g.seviye,['omuz']),"
              "m._beslenme('Kadın',33,71.4,167,31.2,g.hedef,g.gun,g.seviye)])))")
    girdi_dosya = ortam / "girdiler.json"
    girdi_dosya.write_text(json.dumps(girdiler, ensure_ascii=False))
    js2 = json.loads(subprocess.run(["node", "-e", betik2, str(KOK / "docs" / "yerel.js"), str(paket), str(girdi_dosya)],
                                    capture_output=True, text=True, check=True).stdout)
    for g, (h_js, b_js) in zip(girdiler, js2):
        assert bilim.haftalik_hacim(g["gunler"], g["seviye"], ["omuz"]) == h_js
        assert bilim.beslenme("Kadın", 33, 71.4, 167, 31.2, g["hedef"], g["gun"], g["seviye"]) == b_js
    assert set(paket_js["kurallar"]["bilim"]["kaynaklar"]) == set(bilim.KAYNAKLAR)

    # Soru motoru (raporlu ve raporsuz) ve ilerleme kuralı: 400 rastgele geçmişte birebir aynı
    import random
    from atafit import denetim, sss, takip
    r_rng = random.Random(5)
    rapor = json.loads(json.dumps(a.yardim_et(profiller[0]), ensure_ascii=False))
    sorular = [q for q, _ in sss.TEST_SORULARI] + ["merhaba", "İLAÇ DOZU", "Iğdır'da salon", ""]
    girdiler = []
    for _ in range(400):
        gecmis = []
        for _ in range(r_rng.randint(0, 3)):
            kg = r_rng.choice([0, 7.5, 9, 12.5, 22, 40, 60, 81.3, 100, 140])
            gecmis.append({"rir": r_rng.choice([0, 1, 2, 3]), "setler": [
                {"kg": kg + r_rng.choice([0, 0, 2.5]), "tekrar": r_rng.randint(0, 16)} for _ in range(r_rng.randint(1, 3))]})
        girdiler.append([r_rng.choice(list(denetim.KAS_KATKI)), r_rng.choice(["4-6", "6-8", "8-10", "10-14", "tükenişe kadar"]),
                         gecmis, r_rng.random() < .15, r_rng.choice([0, 1, 2, 3]), r_rng.choice([1, 2, 3, 4])])
    (ortam / "sss.json").write_text(json.dumps({"sorular": sorular, "rapor": rapor, "takip": girdiler}, ensure_ascii=False))
    betik5 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));const g=JSON.parse(fs.readFileSync(process.argv[3]));"
              "const s=[];g.sorular.forEach(q=>[null,g.rapor].forEach(r=>s.push(m.soruCevapla(q,r))));"
              "console.log(JSON.stringify({sss:s,takip:g.takip.map(x=>m.ilerlemeOner(...x))}))")
    js5 = json.loads(subprocess.run(["node", "-e", betik5, str(KOK / "docs" / "yerel.js"), str(paket), str(ortam / "sss.json")],
                                    capture_output=True, text=True, check=True).stdout)
    assert json.loads(json.dumps([sss.cevapla(q, r) for q in sorular for r in (None, rapor)], ensure_ascii=False)) == js5["sss"]
    assert json.loads(json.dumps([takip.ilerleme_oner(*g) for g in girdiler], ensure_ascii=False)) == js5["takip"]

    # Takip döngü yenilemesi seans set tavanını ve yaşı korur (koruma açık kalır, 65 yaşta kapalı kalır);
    # sihirbazın seans set seçenekleri
    betik7 = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
              "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
              "const [r,y]=JSON.parse(process.argv[3]).map(p=>m.yardimEt(m.donguProfili(p,5,['omuz'])));"
              "console.log(JSON.stringify({koruma:r.program.koruma,seans_set:r.program.kisisel.seans_set,"
              "yasli_koruma:y.program.koruma,secenek:m.kisiselSecenekler().seans_set_secenekleri}))")
    o = json.loads(subprocess.run(["node", "-e", betik7, str(KOK / "docs" / "yerel.js"), str(paket),
                                   json.dumps([kullanici, dict(kullanici, yas=65)])],
                                  capture_output=True, text=True, check=True).stdout)
    assert o == {"koruma": True, "seans_set": 16, "yasli_koruma": False, "secenek": [12, 14, 16, 18, 20]}


def test_bilim_katmani():
    from atafit import bilim, program as P
    from atafit.denetim import hedef_araligi as denetim_araligi
    # Her kanıt notunun kaynağı listede olmalı
    p = dict(hedef="yag_yakma", dinlenme_sn=45, su=1.2, cinsiyet="Erkek")
    hacim = bilim.haftalik_hacim([{"gun": "x", "hareketler": [
        {"Bölge": "göğüs ⭐", "Hareket": "Bench press", "Set": 3},
        {"Bölge": "kardiyo", "Hareket": "Kardiyo (orta tempo)", "Set": 1}]}], 2, ["göğüs"])
    gogus = next(h for h in hacim if h["kas"] == "göğüs")
    arka_kol = next(h for h in hacim if h["kas"] == "arka kol")
    # tek günlük döngü haftada 1 kez: öncelikli göğüs 10+4, seansta 11 set sınırıyla 11
    assert gogus["set"] == 3 and gogus["durum"] == "dusuk" and gogus["siklik"] == 1 and gogus["alt"] == 11
    # öncelik eki seans sayısına göre (6 gün +3, 3 gün +2); alt hedef 17 setlik seanslara sığacak kadar
    assert denetim_araligi(2, 6, ["göğüs"])["göğüs"][0] == 13 and denetim_araligi(2, 3, ["göğüs"])["göğüs"][0] == 7
    assert arka_kol["set"] == 1.5                                       # fraksiyonel sayım: bench kola 0,5 set
    notlar = bilim.kanitlar(p, 2, hacim, "US Navy formülü", [{"Test": "Ferritin", "Değer": "22 ng/mL"}])
    for n in notlar:
        assert n["kaynak"] and all(k in bilim.KAYNAKLAR for k in n["kaynak"])
    kaynaklar = {k for n in notlar for k in n["kaynak"]}
    assert {"singer2024", "potter2022", "ais_demir", "wilson2012", "bell2023", "efsa2010_su"} <= kaynaklar
    # 6 gün: PPL döngüsü haftada iki kez döner; her kas hedef aralığında ve haftada en az 2 kez
    prog, ayar = P.program_olustur(2, "kas_kazanimi", 6, [])
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in prog]
    assert all(h["durum"] == "uygun" and h["siklik"] >= 2 for h in bilim.haftalik_hacim(gunler, 2, (), None, ayar["seans"]))
    # Beslenme: yağ yakmada kalori idamenin altında, protein yağsız kütleye göre; kas kazanımında üstünde
    yy = bilim.beslenme("Erkek", 25, 80, 180, 20, "yag_yakma", 4, 2)
    assert yy["kalori"][1] < yy["idame"] and yy["protein_g"] == [147, 198]   # 64 kg yağsız x 2,3-3,1
    kk = bilim.beslenme("Erkek", 25, 80, 180, 20, "kas_kazanimi", 4, 2)
    assert kk["kalori"][0] > kk["idame"] and kk["protein_g"] == [128, 176]
    # ten Haaf: 80 kg, 1,80 m, 25 yaş erkek ≈ 2030 kcal
    assert bilim.beslenme("Erkek", 25, 80, 180, 20, "kuvvet", 4, 2)["dinlenik"] == 2030


def test_makale_bulgulari():
    """Bilim sayfasındaki grafiklerin her değeri sayı, her kaynağı listede olmalı."""
    from atafit import bilim
    ids = [b["id"] for b in bilim.BULGULAR]
    assert len(ids) == len(set(ids)) >= 7
    for b in bilim.BULGULAR:
        assert b["kaynak"] and all(k in bilim.KAYNAKLAR for k in b["kaynak"])
        assert b["tur"] in ("cubuk", "cift", "esik", "sayi", "zaman") and b["sonuc"] and b["programda"]
        if b["tur"] in ("cubuk", "cift", "esik"):
            assert all(isinstance(x, (int, float)) for v in b["veri"] for x in v[1:])
    uzun = next(b for b in bilim.BULGULAR if b["id"] == "uzun")
    assert all(a > k for _, a, k in uzun["veri"])          # her çalışmada uzun pozisyon kazandı
    hacim = next(b for b in bilim.BULGULAR if b["id"] == "hacim")
    assert [v for _, v in hacim["veri"]] == [5.4, 6.6, 9.8]   # Schoenfeld 2017


def test_soru_motoru():
    from atafit import bilim, sss
    from atafit.asistan import Asistan
    # Deneme setlerinin tamamı doğru cevaba gitmeli; kaynaklar listede olmalı
    r = sss.isabet()
    assert r["n"] == 174 and r["oran"] >= 0.97, r["yanlis"]
    assert all(k in bilim.KAYNAKLAR for g in sss.SSS for k in g["kaynak"])
    assert len({g["id"] for g in sss.SSS}) == len(sss.SSS)
    # Güvenlik: doz ve teşhis soruları her zaman güvenlik cevabına gider
    for soru in ("Kreatin kaç mg?", "STEROİD kullansam", "testosteron iğnesi dozu", "Bu tahlil sonucu kanser mi"):
        assert sss.cevapla(soru)["sonuclar"][0]["id"] in ("doz", "teshis")
    assert sss.cevapla("merhaba")["guven"] == "yok" and sss.cevapla("")["sonuclar"] == []
    assert sss.cevapla("İLERLEME nasıl")["sonuclar"][0]["id"] == "ilerleme"     # Türkçe büyük İ
    # Raporu olan kullanıcıya kişisel satır
    rapor = json.loads(json.dumps(Asistan().yardim_et(dict(
        yas=30, cinsiyet="Kadın", kilo=60, boy_cm=165, yag_orani=24, dinlenik_nabiz=66, haftalik_gun=4,
        dinlenme_sn=90, su=2, spor_yili=2, hedef="kas_kazanimi", zayif_bolgeler=[])), ensure_ascii=False))
    p = sss.cevapla("günde kaç gram protein", rapor)["sonuclar"][0]
    assert p["id"] == "protein" and p["kisisel"].startswith("Senin hedefin günde")
    assert sss.cevapla("bir kası haftada kaç kez", rapor)["sonuclar"][0]["kisisel"].startswith("Senin programın haftada 4 gün")
    assert sss.cevapla("günde kaç gram protein")["sonuclar"][0]["kisisel"] == ""


def test_ilerleme_kurali():
    from atafit.takip import aralik_coz, e1rm, ilerleme_oner
    S = lambda *x: [{"kg": k, "tekrar": t} for k, t in x]
    assert aralik_coz("4-6") == (4, 6) and aralik_coz("tükenişe kadar") is None
    assert e1rm(100, 5) == 116.7 and e1rm(0, 5) == 0
    assert ilerleme_oner("Squat", "4-6", [])["durum"] == "ilk"
    # bütün setler üst sınırda: alt vücut çok eklemli 60 kg üstünde 5 kg artış
    o = ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": S((100, 6), (100, 6))}], rir=2)
    assert o["durum"] == "artir" and o["kg"] == 105
    assert ilerleme_oner("Bench press", "4-6", [{"rir": 2, "setler": S((80, 6), (80, 6))}])["kg"] == 82.5
    assert ilerleme_oner("Lateral raise", "10-14", [{"rir": 2, "setler": S((15, 14), (15, 14))}])["kg"] == 16
    # aralığın içinde: aynı ağırlık, tekrar ekle
    assert ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": S((100, 5), (100, 4))}])["durum"] == "tekrar"
    # haftanın tükenişe kalan tekrar hedefi 1 azaldı: 5 tekrar bu hafta 6 sayılır -> artır
    assert ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": S((100, 5), (100, 5))}], rir=1)["durum"] == "artir"
    # yeni döngünün ilk haftası (RIR 0 -> 3): beklenti 3 tekrar düşer, ağırlık alt sınıra yetecek kadar azalır
    o = ilerleme_oner("Squat", "4-6", [{"rir": 0, "setler": S((100, 5), (100, 4))}], rir=3)
    assert o["durum"] == "azalt" and o["kg"] < 100 and o["kg"] % 5 == 0
    # alt sınırın 1 altında: önce aynı ağırlıkta kal, ikinci seansta azalt
    tek = [{"rir": 2, "setler": S((100, 4), (100, 3))}]
    assert ilerleme_oner("Squat", "4-6", tek)["durum"] == "koru"
    assert ilerleme_oner("Squat", "4-6", tek + tek)["durum"] == "azalt"
    # ağırlık sıçraması çok büyükse (Epley) önce tekrarı artır
    o = ilerleme_oner("Lateral raise", "8-10", [{"rir": 2, "setler": S((22, 10), (22, 10))}])
    assert o["durum"] == "tekrar" and "sıçrama" in o["mesaj"]
    # deload: setler yarıya iner (2 set → 1, 3 set → 2), ağırlık aynı kalır (program metniyle aynı)
    d = ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": S((100, 5))}], deload=True, rir=4, set_sayisi=3)
    assert d["durum"] == "deload" and d["kg"] == 100 and d["set"] == 2 and "100 kg" in d["mesaj"]
    assert ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": S((100, 5))}], True, 4, 2)["set"] == 1
    assert ilerleme_oner("Lateral raise", "tükenişe kadar", [{"rir": 0, "setler": S((10, 15))}], True, 4, 2)["kg"] == 10
    assert ilerleme_oner("Lateral raise", "tükenişe kadar", [{"setler": S((10, 15))}])["durum"] == "tukenis"


def test_soru_ve_takip():
    from atafit.sss import cevapla
    from atafit.takip import ilerleme_oner
    assert cevapla("setler arası kaç dakika dinlenmeliyim")["sonuclar"][0]["id"] == "dinlenme"
    o = ilerleme_oner("Squat", "4-6", [{"rir": 2, "setler": [{"kg": 100, "tekrar": 6}, {"kg": 100, "tekrar": 6}]}], False, 2)
    assert o["durum"] == "artir" and o["kg"] == 105


# ---------------------------------------------------------------- hareket gösterimi
GOSTERIMSIZ = {"adductor", "boyun", "kardiyo"}     # yandan ya da önden anlamlı çizilemeyen hareketler


def test_hareket_gosterimi_verisi():
    from atafit import bilim, form, program
    # programdaki her hareketin gösterimi var; yalnızca bilinen üç istisna yok
    eksik = {k for k in program.HAREKETLER if k not in form.FORM} - GOSTERIMSIZ
    assert not eksik, f"gösterimi olmayan hareket: {eksik}"
    assert not (set(form.FORM) - set(program.HAREKETLER)), "programda olmayan hareket için gösterim yazılmış"
    from atafit.poz3d import POZ3D
    assert set(POZ3D) == set(form.FORM), "her gösterimin 3B pozu olmalı"
    for k, h in form.FORM.items():
        assert len(h["ipucu"]) >= 3 and len(h["hata"]) >= 2, k
        for metin, kaynaklar in h["ipucu"]:
            assert len(metin) > 20
            assert all(i in bilim.KAYNAKLAR for i in kaynaklar), (k, kaynaklar)
        assert POZ3D[k]["baslangic"] != POZ3D[k]["bitis"], f"{k}: iki poz aynı"
    # görünen ad eşlemesi: eşlenen her ad bir gösterime gidiyor, takipteki hareket adları bulunuyor
    harita = form.ad_anahtar()
    assert all(a in form.FORM for a in harita.values())
    for ad in ("Bench press", "Squat", "Dumbbell curl", "Destekli dips (makine)", "Makinede omuz press"):
        assert ad in harita, ad
    # uyarı: öğretici gösterim, değerlendirme değil
    assert "değerlendirmez" in form.UYARI and "tıbbi" not in form.UYARI.lower()


def test_gosterim_bilim_kaynaklari_dogru():
    """Yeni kaynakların bilgisi makalelere uygun biçimde, bağlantılı yazılmış olmalı."""
    from atafit import bilim
    for i in ("schoenfeld_grgic2020", "green2007", "escamilla2001_diz", "hartmann2013", "edington2018",
              "fry2003", "noteboom2024", "kubo2019", "plotkin2023_kalca"):
        k = bilim.KAYNAKLAR[i]
        assert k["url"].startswith("https://doi.org/") and k["yil"] >= 2000 and len(k["ozet"]) > 60


# Ayak tabanı yere basan hareketler (oturarak ya da yatarak yapılanlar dahil); diğerlerinde ayak askıda ya da platformda
AYAK_YERDE = {"bench", "incline", "incline_db", "fly", "military", "omuz_press", "lateral", "delt_fly", "deadlift", "rdl",
              "lat", "lat_dar", "row", "barbell_curl", "hammer", "incline_curl", "preacher", "wrist", "skull", "overhead",
              "pushdown", "squat", "hack", "bulgarian", "hip_thrust", "calf", "karin", "pec_deck", "ters_pec_deck"}


def _poz3d_olc(tmp_path):
    """3B pozları gerçek iskeletle (docs/3d/insan.glb, docs/poz3d.js) her evrede kurar ve ölçüleri döndürür."""
    from atafit.poz3d import POZ3D
    dosya = tmp_path / "poz.json"
    dosya.write_text(json.dumps(POZ3D), encoding="utf8")
    cikti = subprocess.run(["node", str(KOK / "tests" / "poz3d_kontrol.mjs")], capture_output=True, text=True,
                           encoding="utf8", check=True, env={**os.environ, "AF_POZ": str(dosya)})
    return json.loads(cikti.stdout)["sonuc"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_3b_pozlar_fiziksel_olarak_mumkun(tmp_path):
    """Her hareketin her evresinde: eller ve ayaklar hedefe yetişiyor, eklemler doğal sınırda, vücut zeminin üstünde,
    yere basan ayak tabanı zeminde."""
    sonuc = _poz3d_olc(tmp_path)
    for k, kareler in sonuc.items():
        for o in kareler:
            yer = f"{k} u={o['u']}"
            assert all(v < 0.03 for v in o["fark"].values()), (yer, o["fark"])          # hedefe 3 cm'den yakın
            a = o["acilar"]
            assert all(-2 <= a[f"diz_{y}"] <= 150 for y in "lr"), (yer, a)
            assert all(-2 <= a[f"dirsek_{y}"] <= 155 for y in "lr"), (yer, a)
            assert o["en_alt"] > -0.03, (yer, o["en_alt"])                                # zeminin altına girmiyor
            if k in AYAK_YERDE:
                assert -0.01 <= o["taban_alt"] <= 0.02, (yer, o["taban_alt"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_3b_deadlift_squat_formu(tmp_path):
    """Deadlift ve RDL'de bar orta ayağın üstünde dikey yükselir, kollar düz kalır, kaval bara takılmaz; deadlift
    başlangıcında kalça dizden yüksek ve omuzlar barın biraz önünde. Squat'ın altında bar orta ayağın üstünde ve kalça
    diz hizasının altında; üstte bar ayak tabanının üstünde (denge)."""
    s = _poz3d_olc(tmp_path)

    def kaval_z(o, y):                     # kaval kemiği çizgisinin verilen yükseklikteki z'si
        b, d = o["bilek_l"], o["diz_l"]
        return b[2] + (d[2] - b[2]) * (y - b[1]) / (d[1] - b[1])

    for k in ("deadlift", "rdl"):
        for o in s[k]:
            bar = o["eller"]
            assert abs(bar[2] - o["orta_ayak"]) < 0.03, (k, o["u"], bar, o["orta_ayak"])
            assert o["acilar"]["dirsek_l"] < 10, (k, o["u"])
            if bar[1] < o["diz_l"][1]:
                assert bar[2] - kaval_z(o, bar[1]) > 0.03, (k, o["u"], "bar kavalın içinden geçiyor")
    bas = s["deadlift"][0]
    assert abs(bas["eller"][1] - 0.225) < 0.01                    # plakalar yerde (45 cm çap)
    assert bas["kalca_l"][1] > bas["diz_l"][1] + 0.08              # kalça dizden yüksek
    assert 0 < bas["omuz_l"][2] - bas["eller"][2] < 0.1            # omuzlar barın biraz önünde
    assert s["deadlift"][-1]["acilar"]["kalca_l"] > 170            # tepede kalça tam açık
    assert max(o["acilar"]["diz_l"] for o in s["rdl"]) < 35       # RDL'de diz hafif bükülü kalır

    alt, ust = s["squat"][-1], s["squat"][0]
    assert abs(alt["sirt"][2] - alt["orta_ayak"]) < 0.03
    assert alt["kalca_l"][1] < alt["diz_l"][1]                     # kalça diz hizasının altında
    for o in s["squat"]:
        assert o["topuk_z"] < o["sirt"][2] < o["parmak_ucu_z"], (o["u"], "bar ayak tabanının dışında")
    assert abs(s["row"][0]["eller"][2] - s["row"][0]["orta_ayak"]) < 0.03


def test_3b_duraklar_ayni_alanlari_tasiyor():
    """Oynatıcı yalnızca iki durakta da yazılan sayıları ara değerle geçirir; bir durakta eksik kalan alan hareket boyunca
    son değerinde donar (calf raise'te topuk hiç kalkmıyordu). Bütün duraklar aynı alanları taşımalı."""
    from atafit.poz3d import POZ3D

    def alanlar(poz):
        return {(k, a) for k, v in poz.items() for a in (v if isinstance(v, dict) else [None])}

    for k, h in POZ3D.items():
        duraklar = [h["baslangic"], *(a["poz"] for a in h.get("ara", [])), h["bitis"]]
        ilk = alanlar(duraklar[0])
        assert all(alanlar(d) == ilk for d in duraklar), k
        assert all(0 < a["u"] < 1 for a in h.get("ara", [])), k


# Hareketin tam yapıldığını gösteren en küçük açıklıklar (eklem açısı derece, yol metre); ölçüler poz3d_kontrol.mjs'ten
ROM_DIRSEK = {"bench": 110, "incline": 110, "incline_db": 90, "dips": 90, "military": 120, "omuz_press": 120,
              "barfiks": 120, "lat": 110, "lat_dar": 100, "row": 100, "kablo_row": 90, "barbell_curl": 110, "hammer": 110,
              "incline_curl": 110, "preacher": 90, "skull": 90, "overhead": 80, "pushdown": 90}
ROM_DIZ = {"deadlift": 60, "squat": 110, "hack": 100, "leg_press": 80, "bulgarian": 55, "leg_ext": 80, "leg_curl": 85,
           "leg_curl_yat": 95}
ROM_KALCA = {"deadlift": 120, "rdl": 80, "squat": 90, "hip_thrust": 38, "bacak_kaldir": 85, "back_ext": 95}
EL_YOLU = {"fly": 0.6, "lateral": 0.6, "delt_fly": 0.6, "wrist": 0.09, "pec_deck": 0.6, "ters_pec_deck": 0.6}       # elin baştan sona yer değiştirmesi
TOPUK = {"calf": 0.12, "calf_otur": 0.15}                                      # topuğun kalkışı
OMUZ = {"karin": 0.12, "dips": 0.22, "barfiks": 0.45}                         # omzun inişi ya da kalkışı


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_3b_hareketler_tam_yapiliyor(tmp_path):
    """Her gösterim hareketi tam açıklıkta yapar (yarım tekrar ya da donmuş eklem yok)."""
    s = _poz3d_olc(tmp_path)

    def aralik(k, f):
        v = [f(o) for o in s[k]]
        return max(v) - min(v)

    for tablo, olc in ((ROM_DIRSEK, lambda o: o["acilar"]["dirsek_l"]), (ROM_DIZ, lambda o: o["acilar"]["diz_l"]),
                       (ROM_KALCA, lambda o: o["acilar"]["kalca_l"]), (TOPUK, lambda o: o["taban"][0][1]),
                       (OMUZ, lambda o: o["omuz_l"][1])):
        for k, en_az in tablo.items():
            assert aralik(k, olc) >= en_az, (k, round(aralik(k, olc), 3), en_az)
    for k, en_az in EL_YOLU.items():
        a, b = s[k][0]["el_l"], s[k][-1]["el_l"]
        assert sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5 >= en_az, k
    # presler kilitte, çekişler en üstte kol düz
    for k in ("bench", "incline", "military", "omuz_press", "barfiks", "lat", "pushdown", "skull"):
        assert min(o["acilar"]["dirsek_l"] for o in s[k]) < 15, k


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_3b_cisimler_birbirine_girmiyor(tmp_path):
    """Derinin her köşesi her evrede ekipmanın içine en çok 1,5 cm girer (ped ve minder temasında yumuşama payı);
    ön kol ve el gövdeye, başa ya da bacağa girmez; eller tuttuğu ekipmanın üstündedir (avuç ortası en çok 3 cm)."""
    from atafit.poz3d import POZ3D
    dosya = tmp_path / "poz.json"
    dosya.write_text(json.dumps(POZ3D), encoding="utf8")
    cikti = subprocess.run(["node", str(KOK / "tests" / "poz3d_carpisma.mjs")], capture_output=True, text=True,
                           encoding="utf8", check=True, env={**os.environ, "AF_POZ": str(dosya), "AF_EVRE": "9"})
    sonuc = json.loads(cikti.stdout)
    assert set(sonuc) == set(POZ3D)
    for k, kareler in sonuc.items():
        for o in kareler:
            yer = f"{k} u={o['u']}"
            assert all(v <= 0.015 for v in o["ekipman"].values()), (yer, o["ekipman"])
            assert all(v <= 0.015 for v in o["kendi"].values()), (yer, o["kendi"])
            if k not in ("karin", "back_ext"):                  # mekik, back extension: eller başın yanında, tutulan yok
                assert max(o["tutus"]) <= 0.03, (yer, o["tutus"])


def test_gosterim_paketi_tarayiciya_gidiyor():
    from atafit import web_paketi
    paket = web_paketi.kurallar()["form"]
    assert paket["hareketler"] and paket["ad_anahtar"] and paket["uyari"]
    assert all("poz3d" in h and h["poz3d"]["ekipman"] is not None for h in paket["hareketler"].values())
    assert paket["model"]["lisans"].startswith("CC BY 4.0") and "BodyParts3D" in paket["model"]["ad"]
    assert json.loads(json.dumps(paket, ensure_ascii=False))["hareketler"].keys() == paket["hareketler"].keys()
    # 3B dosyaları ve lisansları yerinde
    for d in ("docs/3d/insan.glb", "docs/3d/LISANS.txt", "docs/vendor/three-paket.js", "docs/vendor/THREE-LICENSE.txt",
              "docs/poz3d.js", "docs/hareket3d.js"):
        assert (KOK / d).exists(), d


def test_kas_semasi_hacim_tablosuyla_ayni():
    """Figürde boyanan kaslar program hacmini sayan tabloyla (denetim.KAS_KATKI) çelişmez; adlar modelde vardır."""
    import struct

    from atafit import denetim, form, program
    ham = (KOK / "docs" / "3d" / "insan.glb").read_bytes()
    glb = json.loads(ham[20:20 + struct.unpack("<I", ham[12:16])[0]])
    assert set(form.KAS_BOLGE) <= set(glb["meshes"][0]["extras"]["bolgeler"])
    assert set(form.KASLAR) == set(form.FORM)
    for k, (ana, yardimci) in form.KASLAR.items():
        assert ana and not set(ana) & set(yardimci), k
        gorunen = {}
        for oran, bolgeler in ((0.5, yardimci), (1, ana)):
            for b in bolgeler:
                if form.KAS_BOLGE[b][1]:
                    gorunen[form.KAS_BOLGE[b][1]] = oran
        assert gorunen == denetim.KAS_KATKI[program.HAREKETLER[k][0]][1], k


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yapay_zeka_program_onerileri_dogrulaniyor():
    """Yapay zekânın program önerileri kaynaksızsa, yasak hareketse ya da sınırları bozuyorsa uygulanmamalı."""
    betik = r"""
const {motor}=require(process.argv[1]);require(process.argv[2]);const fs=require('fs');
const m=motor(JSON.parse(fs.readFileSync(process.argv[3])));const Y=globalThis.AtaFitYZ;
const p={yas:28,cinsiyet:'Erkek',kilo:84,boy_cm:180,yag_orani:16,dinlenik_nabiz:60,haftalik_gun:4,dinlenme_sn:120,su:3,
 spor_yili:4,hedef:'kas_kazanimi',zayif_bolgeler:['sırt'],kisisel:{set_tavani:16,kacinilan:['deadlift']}};
const r=m.yardimEt(p),g=r.program.gunler.map(x=>x.gun),once=JSON.stringify(r);
const s=Y._uygula(m,r,[
 {tur:'degistir',gun:g[0],hareket:'pushdown',yeni:'overhead',kaynak:['pelland2026']},
 {tur:'ekle',gun:g[0],yeni:'lateral',set:2,kaynak:['uydurma2099']},
 {tur:'ekle',gun:g[0],yeni:'deadlift',set:2,kaynak:['pelland2026']},
 {tur:'set',gun:g[0],hareket:'bench',set:9,kaynak:['pelland2026']},
 {tur:'cikar',gun:g[2],hareket:'karin',kaynak:['pelland2026']},
 {tur:'degistir',gun:'Yok gün',hareket:'bench',yeni:'fly',kaynak:['pelland2026']}]);
console.log(JSON.stringify({u:s.uygulanan.length,red:s.reddedilen.map(d=>d.red),
 den:s.rapor.bilim.denetim.olcutler.filter(o=>!o.gecti).map(o=>o.id),
 once:r.bilim.denetim.olcutler.filter(o=>!o.gecti).map(o=>o.id),ayni:JSON.stringify(r)===once,
 koruma:r.program.koruma,hedef:[r.bilim.hacim,s.rapor.bilim.hacim].map(h=>h.find(x=>x.kas==='göğüs')).map(x=>[x.alt,x.ust]),
 baglam:Y._programBaglam(m,r,p,'test'),talimat:Y._programTalimat,
 baglam16:Y._programBaglam(m,m.yardimEt({...p,kisisel:{...p.kisisel,seans_set:16}}),p,'test')}));
"""
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "yz.js"),
                                   str(KOK / "docs" / "veri" / "atafit.json")], capture_output=True, text=True, check=True).stdout)
    assert o["u"] == 1 and len(o["red"]) == 5                 # yalnızca geçerli değişiklik uygulandı
    assert "Geçerli bir kaynak gösterilmedi." in o["red"] and "Yapamadığını söylediğin bir hareket önerildi." in o["red"]
    assert "Set sayısı 1-4 arasında olmalı." in o["red"] and "Programda böyle bir gün yok." in o["red"]
    # uygulanan değişiklik denetimde yeni bir hata açmadı
    assert not ({"hacim_alt", "hacim_ust", "seans_hacmi", "sure"} & set(o["den"])) - set(o["once"])
    assert o["ayni"]                                          # kurallı rapor değişmeden kalır (geri alınabilir)
    # sırt öncelikli 28 yaş: koruma açık; düzenlemeden sonra hacim tablosu aynı (koruma) hedefleriyle hesaplanır
    assert o["koruma"] is True and o["hedef"][0] == o["hedef"][1], o["hedef"]
    from atafit import bilim
    assert all(f"[{k}]" in o["baglam"] for k in bilim.KAYNAKLAR) and "deadlift" in o["baglam"]
    assert "seansta en fazla 16 set" in o["baglam16"] and "seansta en fazla" not in o["baglam"]   # seans set tavanı
    assert "doz" in o["talimat"] and "teşhis" in o["talimat"] and "uydurma" in o["talimat"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yapay_zeka_toparlanmayi_bozamaz():
    """Yapay zekâ düzenlemesi bu sürümün kaldırdığını geri getiremez: Çekiş gününde (Bacak'ın komşusu) bir hareketi
    deadlift ya da RDL ile değiştirmek Toparlanma ölçütünü bozar, reddedilir."""
    betik = r"""
const {motor}=require(process.argv[1]);require(process.argv[2]);const fs=require('fs');
const m=motor(JSON.parse(fs.readFileSync(process.argv[3])));const Y=globalThis.AtaFitYZ;
const p={yas:28,cinsiyet:'Erkek',kilo:84,boy_cm:180,yag_orani:16,dinlenik_nabiz:60,haftalik_gun:3,dinlenme_sn:120,su:3,
 spor_yili:4,hedef:'kas_kazanimi',zayif_bolgeler:[]};
const r=m.yardimEt(p);
const s=Y._uygula(m,r,[{tur:'degistir',gun:'Çekiş',hareket:'hammer',yeni:'deadlift',kaynak:['pelland2026']},
                       {tur:'degistir',gun:'Çekiş',hareket:'preacher',yeni:'rdl',kaynak:['pelland2026']}]);
console.log(JSON.stringify({u:s.uygulanan.length,red:s.reddedilen.map(d=>d.red),
 den:s.rapor.bilim.denetim.olcutler.filter(o=>!o.gecti).map(o=>o.id),gunler:r.program.gunler.map(g=>g.gun)}));
"""
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "yz.js"),
                                   str(KOK / "docs" / "veri" / "atafit.json")], capture_output=True, text=True, check=True).stdout)
    assert o["gunler"] == ["İtiş", "Çekiş", "Bacak"]
    assert o["u"] == 0 and len(o["red"]) == 2 and "toparlanma" not in o["den"], o
    assert "Aynı ağır hareket kalıbı art arda iki güne düşüyordu ya da deadlift haftada birden fazla geliyordu." in o["red"], o["red"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yapay_zeka_baglami():
    """Yapay zekâya giden bilgi sitedeki kaynakları ve sorunun hareket notlarını içermeli; talimat doz ve teşhisi yasaklamalı."""
    betik = ("const {motor}=require(process.argv[1]);require(process.argv[2]);const fs=require('fs');"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[3])));const Y=globalThis.AtaFitYZ;"
             "const b=Y._baglam('Bench press yaparken tutuş ne kadar geniş olmalı?',m,null);"
             "console.log(JSON.stringify({metin:b.metin,talimat:Y._talimat,guv:m.sss().filter(g=>g.guvenlik).map(g=>g.id)}))")
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "yz.js"),
                                   str(KOK / "docs" / "veri" / "atafit.json")], capture_output=True, text=True, check=True).stdout)
    from atafit import bilim
    assert all(f"[{k}]" in o["metin"] for k in bilim.KAYNAKLAR)          # bütün kaynak özetleri gidiyor
    assert "== Bench press formu ==" in o["metin"] and "[noteboom2024]" in o["metin"]
    assert "doz" in o["talimat"] and "teşhis" in o["talimat"].lower() and "uydurma" in o["talimat"]
    assert {"doz", "teshis"} <= set(o["guv"])                              # bu sorular yapay zekâya hiç gitmez


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yapay_zeka_aracisi():
    """Aracı anahtarı gizli tutar: yalnızca siteden gelen, izinli modele giden istekleri Google'a iletir; site aracı
    tanımlıysa kullanıcıdan anahtar istemez ve isteği aracıya yollar."""
    betik = r"""
const yol=require('path'),{pathToFileURL}=require('url');
(async()=>{
 const isci=(await import(pathToFileURL(process.argv[1]).href)).default;
 const giden=[];globalThis.fetch=async(url,ayar)=>{giden.push({url,ayar});
  return new Response(JSON.stringify({candidates:[{content:{parts:[{text:'Cevap [pelland2026]'}]}}]}),{status:200});};
 const env={GEMINI_API_KEY:'TEST-ANAHTAR',SAYAC:{idFromName:x=>x,get:()=>({fetch:async()=>new Response('izin')})}};
 const istek=(koken,govde)=>new Request('https://vekil.test/',{method:'POST',headers:{Origin:koken,'Content-Type':'application/json'},body:JSON.stringify(govde)});
 const g={contents:[{role:'user',parts:[{text:'soru'}]}],generationConfig:{maxOutputTokens:999999},tools:[{x:1}]};
 const iyi=await isci.fetch(istek('https://atacanow.github.io',{model:'gemini-2.5-flash',govde:g}),env);
 const kotuKoken=await isci.fetch(istek('https://baska.site',{model:'gemini-2.5-flash',govde:g}),env);
 const kotuModel=await isci.fetch(istek('https://atacanow.github.io',{model:'gemini-ultra',govde:g}),env);
 const onceki=giden.length;
 const doldu=await isci.fetch(istek('https://atacanow.github.io',{model:'gemini-2.5-flash',govde:g}),{...env,SAYAC:{idFromName:x=>x,get:()=>({fetch:async()=>new Response('dur')})}});
 const sinirsiz=await isci.fetch(istek('https://atacanow.github.io',{model:'gemini-2.5-flash',govde:g}),{GEMINI_API_KEY:'TEST-ANAHTAR'});
 const dolduBilgi={durum:doldu.status,bekle:doldu.headers.get('Retry-After'),googleaGitti:giden.length>onceki,sinirsiz:sinirsiz.status};
 const iletilen=JSON.parse(giden[0].ayar.body),ilkUrl=giden[0].url,anahtarBaslik=giden[0].ayar.headers['x-goog-api-key'];
 // site tarafı: aracı tanımlı, kullanıcı anahtarı yok
 globalThis.localStorage={getItem:()=>null,setItem(){},removeItem(){}};
 globalThis.ATAFIT_YZ='https://vekil.test/';
 const {motor}=require(process.argv[2]);require(process.argv[3]);const fs=require('fs');
 const m=motor(JSON.parse(fs.readFileSync(process.argv[4])));const Y=globalThis.AtaFitYZ;
 giden.length=0;
 const c=await Y.sor('Haftada kaç set yapmalıyım?',m,null);
 console.log(JSON.stringify({iyi:iyi.status,kotuKoken:kotuKoken.status,kotuModel:kotuModel.status,dolduBilgi,
  url:'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent',
  ilkUrl,anahtarBaslik,iletilen,gidenSayi:0,
  hazir:Y.anahtarVar(),vekil:Y.vekilVar(),kendi:Y.kendiAnahtar(),
  siteUrl:giden[0].url,siteBaslik:giden[0].ayar.headers,siteGovde:Object.keys(JSON.parse(giden[0].ayar.body)),
  cevap:typeof c==='object'}));
})().catch(e=>{console.error(e);process.exit(1);});
"""
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "yz-vekil" / "worker.js"), str(KOK / "docs" / "yerel.js"),
                                   str(KOK / "docs" / "yz.js"), str(KOK / "docs" / "veri" / "atafit.json")],
                                  capture_output=True, text=True, check=True).stdout)
    assert o["iyi"] == 200 and o["kotuKoken"] == 403 and o["kotuModel"] == 400
    # IP başına sınır dolunca 429 döner ve istek Google'a gitmez; sınır bağlaması yoksa aracı çalışmaz
    assert o["dolduBilgi"] == {"durum": 429, "bekle": "60", "googleaGitti": False, "sinirsiz": 500}
    assert o["ilkUrl"] == o["url"] and o["anahtarBaslik"] == "TEST-ANAHTAR"       # anahtarı yalnızca aracı ekler
    assert o["iletilen"]["generationConfig"]["maxOutputTokens"] == 4096 and "tools" not in o["iletilen"]
    assert o["hazir"] and o["vekil"] and not o["kendi"]
    assert o["siteUrl"] == "https://vekil.test" and "x-goog-api-key" not in o["siteBaslik"]
    assert o["siteGovde"] == ["model", "govde"] and o["cevap"]


def test_yz_vekil_genel_sinir_ve_suzgec():
    """Çok IP'li saldırıda Google'a günde en fazla GUNLUK_SINIR istek gider (geçersiz istekler sayılmaz); Google'a
    yalnızca metin parçaları ve sitenin kullandığı üç ayar gider; büyük gövde sonuna kadar okunmadan reddedilir."""
    betik = r"""
const {pathToFileURL}=require('url');
(async()=>{
 const {default:isci,Sayac}=await import(pathToFileURL(process.argv[1]).href);
 let saat=1e12;Date.now=()=>saat;
 const giden=[];globalThis.fetch=async(url,ayar)=>{giden.push(JSON.parse(ayar.body));return new Response('{}',{status:200});};
 const ortam=()=>{const n=new Map();return {GEMINI_API_KEY:'TEST',SAYAC:{idFromName:x=>x,get:id=>{
   if(!n.has(id)){const d=new Map();n.set(id,new Sayac({storage:{get:async k=>d.get(k),put:async(k,v)=>{d.set(k,v)},
     setAlarm:async()=>{},deleteAll:async()=>d.clear()}}));}
   return {fetch:u=>n.get(id).fetch(new Request(u))};}}};};
 const istek=(ip,govde,ek={})=>new Request('https://vekil.test/',{method:'POST',body:JSON.stringify(govde),
   headers:{Origin:'https://atacanow.github.io','CF-Connecting-IP':ip,...ek}});
 const g={contents:[{role:'user',parts:[{text:'soru'}]}]};
 // 1) çok IP'li saldırı
 let env=ortam();const durum={};let son;
 for(let i=0;i<50;i++) await isci.fetch(istek('1.1.1.'+i,{model:'yok',govde:g}),env);   // geçersizler bütçe yemez
 for(let i=0;i<2010;i++){son=await isci.fetch(istek('10.'+(i>>16)+'.'+((i>>8)&255)+'.'+(i&255),{model:'gemini-2.5-flash',govde:g}),env);durum[son.status]=(durum[son.status]||0)+1;}
 const sonDurum=(await son.json()).error.status,bekle=Number(son.headers.get('Retry-After'));
 saat+=86400000;const ertesiGun=(await isci.fetch(istek('9.9.9.9',{model:'gemini-2.5-flash',govde:g}),env)).status;
 const saldiriGiden=giden.length;
 // 2) süzgeç
 giden.length=0;env=ortam();
 await isci.fetch(istek('2.2.2.2',{model:'gemini-2.5-flash',govde:{
   system_instruction:{parts:[{text:'talimat'},{inlineData:{data:'x'}}]},
   contents:[{role:'system',parts:[{text:'a'},{fileData:{fileUri:'gs://x'}}]},{role:'user',parts:[{inlineData:{mimeType:'image/png',data:'x'}}]}],
   generationConfig:{temperature:5,maxOutputTokens:'9e9',responseMimeType:'text/x',thinkingConfig:{thinkingBudget:99999},candidateCount:8},
   tools:[{googleSearch:{}}],safetySettings:[{category:'x',threshold:'BLOCK_NONE'}],cachedContent:'x'}}),env);
 const sadeceDosya=(await isci.fetch(istek('2.2.2.3',{model:'gemini-2.5-flash',govde:{contents:[{parts:[{inlineData:{data:'x'}}]}]}}),env)).status;
 // 3) büyük gövde: bildirilen boyut ve akış
 const bildirilen=(await isci.fetch(new Request('https://vekil.test/',{method:'POST',body:'{}',
   headers:{Origin:'https://atacanow.github.io','CF-Connecting-IP':'3.3.3.3','Content-Length':'900000'}}),env)).status;
 let parca=0;const akis=new ReadableStream({pull(c){parca++;if(parca>100)c.close();else c.enqueue(new Uint8Array(65536));}});
 const akan=(await isci.fetch(new Request('https://vekil.test/',{method:'POST',body:akis,duplex:'half',
   headers:{Origin:'https://atacanow.github.io','CF-Connecting-IP':'3.3.3.4'}}),env)).status;
 console.log(JSON.stringify({durum,sonDurum,bekle,ertesiGun,saldiriGiden,iletilen:giden[0],sadeceDosya,bildirilen,akan,okunanParca:parca}));
})().catch(e=>{console.error(e);process.exit(1);});
"""
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "yz-vekil" / "worker.js")],
                                  capture_output=True, text=True, check=True).stdout)
    assert o["durum"] == {"200": 2000, "429": 10} and o["sonDurum"] == "DAILY_LIMIT" and 0 < o["bekle"] <= 86400
    assert o["ertesiGun"] == 200 and o["saldiriGiden"] == 2001
    assert o["iletilen"] == {"contents": [{"role": "user", "parts": [{"text": "a"}]}],
                             "generationConfig": {"maxOutputTokens": 4096, "temperature": 1},
                             "system_instruction": {"parts": [{"text": "talimat"}]}}
    assert o["sadeceDosya"] == 400 and o["bildirilen"] == 413 and o["akan"] == 413
    assert o["okunanParca"] < 20                     # 6,5 MB'lik akışın yalnızca ilk ~800 KB'ı okundu
    # site, günlük sınır dolunca hazır cevaplara döner ve bunu söyler
    assert '"DAILY_LIMIT"' in (KOK / "docs" / "yz.js").read_text(encoding="utf-8")


def test_veri_seti_ve_model_sonuclari(tmp_path):
    """Repodaki CSV gerçek Kaggle verisi; odev.py'nin sonuçları yeniden üretilebiliyor ve sitedeki modelle aynı."""
    import numpy as np
    import pandas as pd
    import odev

    ham = pd.read_csv(KOK / "data" / "gym_members_exercise_tracking.csv")
    assert ham.shape == (973, 15) and ham.isna().sum().sum() == 0 and ham.duplicated().sum() == 0
    assert ham["Experience_Level"].value_counts().sort_index().tolist() == [376, 406, 191]

    eda, m = odev.calistir(tmp_path)
    assert eda["ornek_sayisi"] == 973 and eda["eksik_deger"] == 0 and len(eda["veri_tipleri"]) == 15
    for ad in ("sinif_dagilimi.png", "korelasyon.png", "dagilimlar.png", "dagilim_grafigi.png",
               "sizinti_seans_suresi.png", "eda.json"):
        assert (tmp_path / "eda" / ad).exists(), ad
    assert (tmp_path / "README.md").exists()

    # Raporlanan sonuçlar: sitedeki modelin bilgisiyle ve repodaki sonuç dosyasıyla birebir aynı
    paket = json.loads((KOK / "docs" / "veri" / "atafit.json").read_text(encoding="utf8"))["model"]
    yayin = paket["bilgi"]["metrikler"]
    repodaki = json.loads((KOK / "sonuclar" / "model" / "metrikler.json").read_text(encoding="utf8"))
    for k in ("accuracy", "balanced_accuracy", "macro_f1", "roc_auc_ovr", "log_loss", "karisiklik_matrisi"):
        assert m[k] == yayin[k] == repodaki[k], k
    assert m["en_iyi_parametre"] == yayin["en_iyi_parametre"]
    assert m["test_sayisi"] == 195 and m["egitim_sayisi"] == 778
    assert m["macro_f1"] > m["baseline_macro_f1"] + 0.4                 # taban modelin çok üstünde
    assert abs(m["egitim_dogruluk"] - m["accuracy"]) < 0.1             # belirgin ezber yok
    assert m["cv5_macro_f1_std"] < 0.03                                 # bölmeye bağlı değil
    assert m["sizinti_testi_macro_f1"] > m["macro_f1"]                  # seans süresi skoru yapay yükseltiyor

    # Test bölümü eğitimde kullanılmadı; tahmin dosyası metriklerle tutarlı
    t = pd.read_csv(tmp_path / "model" / "test_tahminleri.csv")
    _, df, _ = odev.veri_ve_on_isleme()
    egitim, test = odev.train_test_split(df, test_size=0.2, stratify=df[odev.HEDEF], random_state=42)
    assert len(t) == 195 and set(t["satir"]) == set(test.index) and not set(t["satir"]) & set(egitim.index)
    assert round(t["dogru"].mean(), 4) == m["accuracy"]
    olas = t[["olasilik_baslangic", "olasilik_orta", "olasilik_ileri"]].to_numpy()
    assert np.allclose(olas.sum(axis=1), 1, atol=1e-3)

    # Sitedeki model (katsayılar atafit.json'da) test kişilerine aynı olasılıkları veriyor
    ad = {"yas": "Age", "kilo": "Weight (kg)", "boy": "Height (m)", "bmi": "BMI", "yag_orani": "Fat_Percentage",
          "dinlenik_nabiz": "Resting_BPM", "haftalik_gun": "Workout_Frequency (days/week)",
          "su": "Water_Intake (liters)", "cinsiyet": "Gender"}
    X = test[[ad[s] for s in paket["sayisal"]]].to_numpy(float)
    z = (X - np.array(paket["ortalama"])) / np.array(paket["olcek"])
    for kat in paket["kategorik"]:
        z = np.hstack([z, np.column_stack([(test[ad[kat["ad"]]] == k).astype(float) for k in kat["kategoriler"]])])
    skor = z @ np.array(paket["katsayi"]).T + np.array(paket["sabit"])
    p = np.exp(skor - skor.max(axis=1, keepdims=True)); p /= p.sum(axis=1, keepdims=True)
    sira = t.set_index("satir").loc[test.index]
    assert np.allclose(p, sira[["olasilik_baslangic", "olasilik_orta", "olasilik_ileri"]].to_numpy(), atol=2e-4)


def test_koruma_hedefi_ve_denetim():
    from atafit import denetim as D
    assert D.seans_set_ust(None) == 17 and D.seans_set_ust({"seans_set": 16}) == 16
    acik = D.hedef_araligi(3, 6, ["omuz", "kol"], None, 3, koruma=True)
    kapali = D.hedef_araligi(3, 6, ["omuz", "kol"], None, 3)
    assert kapali["göğüs"] == (10, 20) and acik["göğüs"] == (3, 20) and acik["karın"] == (3, 20)
    assert acik["omuz"] == kapali["omuz"] and acik["pazu"] == kapali["pazu"]      # öncelikli kas değişmez
    assert D.hedef_araligi(2, 2, ["kol"], None, 3, koruma=True)["göğüs"][0] == 3    # min(büyüme_alt, 3)
    assert D.hedef_araligi(3, 6, [], {"seans_set": 12}, 3)["göğüs"][0] == 7         # int(10 * 12 / 17)

    def seans(*h):
        return [{"Bölge": b, "Hareket": ad, "Set": s, "Tekrar": "8-10", "Dinlenme": "2-3 dk", "Süperset": ""}
                for b, ad, s in h]
    iyi = {"gunler": [{"gun": "İtiş", "hareketler": seans(("omuz ⭐", "Military press (ayakta barbell)", 3),
                                                          ("göğüs", "Bench press", 2))}], "koruma": True}
    kotu = {"gunler": [{"gun": "İtiş", "hareketler": seans(("omuz ⭐", "Military press (ayakta barbell)", 2),
                                                           ("göğüs", "Bench press", 3))}], "koruma": True}
    oncelik = lambda d: next(o for o in d["olcutler"] if o["id"] == "oncelik")
    assert oncelik(D.denetle(iyi, 3, ["omuz"]))["gecti"]
    o = oncelik(D.denetle(kotu, 3, ["omuz"]))
    assert not o["gecti"] and "Military press" in o["detay"]
    assert oncelik(D.denetle(dict(kotu, koruma=False), 3, ["omuz"]))["gecti"]          # koruma kapalı: eski kural
    uzun = {"gunler": [{"gun": "G", "hareketler": seans(*[("göğüs", "Bench press", 4)] * 4)}],
            "kisisel": {"seans_set": 14}}
    assert "G 16 set" in next(o for o in D.denetle(uzun, 3, [])["olcutler"] if o["id"] == "sure")["detay"]
    assert "set tavanını" in dict((i, ad) for i, ad, _ in D.OLCUTLER)["sure"]
    alt = next(o for o in D.denetle(kotu, 3, ["omuz"])["olcutler"] if o["id"] == "hacim_alt")["detay"]
    assert "(koruma)" in next(x for x in alt.split(", ") if x.startswith("sırt"))       # sırt 0/3
    assert "(koruma)" not in next(x for x in alt.split(", ") if x.startswith("omuz"))     # öncelikli kas


# Süre sınırının en zor tuttuğu profiller (seviye, hedef, gün, öncelik, kişisel): kesmeden sonraki yük sıralaması
# süperset eşini bozuyordu (ilk ikisi); her hareket 1 sette ve tek eklemlisi vazgeçilmezken uzun dinlenmeli kuvvet
# seansı 30 dakikaya sığmıyordu (son ikisi, sonuncusunda Çekiş'teki bütün çok eklemliler öncelikli).
SURE_SINIRI_PROFILLERI = [
    (2, "kas_kazanimi", 4, ["bacak"], {"seans_dk": 30}),
    (2, "kas_kazanimi", 4, ["bacak"], {"seans_dk": 45, "set_tavani": 10}),
    (2, "kuvvet", 2, ["kalça"], {"seans_dk": 30}),
    (3, "kuvvet", 4, ["sırt", "kalça"], {"seans_dk": 30}),
]


def _son_care_gunleri(zayif, koruma):
    """Her hareketi 1 sette, Çekiş'i 30 dakikayı aşan kuvvet döngüsü: kesilecek tek eklemli yok (curl pazunun tek
    hareketi), sırada çok eklemli çıkarmak var ve listede sonuncu deadlift."""
    from atafit.program import _satir
    s = lambda a: dict(_satir(a, 2, "kuvvet", zayif, None, koruma), Set=1)
    return [("Çekiş", [s(a) for a in ("incline_curl", "barfiks", "row", "lat", "kablo_row", "deadlift")]),
            ("Bacak", [s(a) for a in ("squat", "rdl", "hip_thrust")]), ("İtiş", [s("bench")])]


def test_son_care_kuvvette_ana_kaldiris():
    """Süre son çareyle (1 setlik çok eklemli çıkarma) tutturulurken kuvvet hedefinde ana kaldırış yerine yardımcı çok
    eklemli hareket çıkar; öncelikli bir kasın en iyi seansı 3 doğrudan setin altına inecekse seçim değişmez."""
    from atafit.program import program_olustur, tasma_duzelt
    for zayif, koruma in (([], False), (["sırt"], True)):
        for hedef, cikan in (("kuvvet", "Oturarak kablo row"), ("kas_kazanimi", "Deadlift")):
            gunler = _son_care_gunleri(zayif, koruma)
            tasma_duzelt(gunler, 2, zayif, {"seans_dk": 30}, 3, koruma, hedef)
            cekis = [h["Hareket"] for h in gunler[0][1]]
            assert cikan not in cekis and len(cekis) == 5, (zayif, hedef, cekis)
    # sırt ve kalça öncelikli 30 dakikalık kuvvet, haftada 3 seans: deadlift Bacak gününde kalır (ana kaldırış), sırtın
    # üç çok eklemli hareketi Çekiş gününde
    program, _ = program_olustur(3, "kuvvet", 3, ["sırt", "kalça"], {"seans_dk": 30}, yas=25)
    assert "Deadlift" in set(dict(program)["Bacak"]["Hareket"])
    assert {"Lat pulldown", "Close grip lat pulldown", "Barbell row"} <= set(dict(program)["Çekiş"]["Hareket"])


def test_oncelik_koruma_programi():
    from atafit import denetim as D
    import pandas as pd
    from atafit.program import HAREKETLER, _yuk, koruma_acik, mezosiklus, program_olustur
    set_ = lambda t: D.seans_seti(t.to_dict("records"))
    assert koruma_acik(3, "kas_kazanimi", ["omuz"], 30) and koruma_acik(2, "kuvvet", ["kol"], None)
    assert not koruma_acik(3, "kas_kazanimi", ["omuz"], 60) and not koruma_acik(3, "yag_yakma", ["omuz"], 30)
    assert not koruma_acik(1, "kas_kazanimi", ["omuz"], 30) and not koruma_acik(3, "kas_kazanimi", [], 30)

    def kontrol(program, tavan):
        for gun, t in program:
            assert set_(t) <= tavan, gun
            t = t[t["Bölge"] != "kardiyo"]
            yildiz, diger = t[t["Bölge"].str.contains("⭐")], t[~t["Bölge"].str.contains("⭐")]
            if len(yildiz) and len(diger):
                assert yildiz["Set"].min() >= diger["Set"].max(), gun

    # kullanıcının kendi durumu
    program, ayar = program_olustur(3, "kas_kazanimi", 6, ["omuz", "kol"], {"seans_set": 16}, yas=30)
    assert ayar["koruma"] and ayar["kisisel"]["seans_set"] == 16
    kontrol(program, 16)
    for _, t in program:
        assert (t[t["Bölge"].str.contains("⭐")]["Set"] >= 3).all()
        assert (t[~t["Bölge"].str.contains("⭐") & (t["Bölge"] != "kardiyo")]["Set"] <= 2).all()
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
    d = D.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(3),
                   "kisisel": ayar["kisisel"], "koruma": True}, 3, ayar["oncelik"])
    assert d["tamam"], [o for o in d["olcutler"] if not o["gecti"]]
    # 60 yaş üstü: koruma kapalı, tavan yine geçerli
    program, ayar = program_olustur(3, "kas_kazanimi", 6, ["omuz", "kol"], {"seans_set": 16}, yas=65)
    assert not ayar["koruma"] and all(set_(t) <= 16 for _, t in program)
    # dar sınırlar: tavan ve süre hiç aşılmaz
    program, _ = program_olustur(2, "kas_kazanimi", 4, ["bacak", "baldır"], {"seans_set": 12}, yas=25)
    assert all(set_(t) <= 12 for _, t in program)
    program, _ = program_olustur(2, "kas_kazanimi", 4, ["bacak"], {"seans_dk": 30}, yas=25)
    sure = lambda t: D.seans_suresi(t.to_dict("records"))
    assert all(sure(t) <= 30 + 1e-9 for _, t in program)       # kurucu gibi kayan nokta payı
    # süre sınırı koruma açıkken de kapalıyken de tutar: yük sıralaması süperset eşini bozunca seans uzamaz, her şey
    # 1 sete inmiş kısa kuvvet seansında son çare olarak çok eklemli hareket çıkar (kalıbın haftadaki son hareketi değil)
    for profil in SURE_SINIRI_PROFILLERI:
        for yas in (25, 65):
            program, ayar = program_olustur(*profil, yas=yas)
            assert all(sure(t) <= profil[4]["seans_dk"] + 1e-9 for _, t in program), (profil, yas)
            for _, t in program:
                sirali = [_yuk(h) for h in t.to_dict("records") if "⭐" not in h["Bölge"] and not h["Süperset"]]
                assert sirali == sorted(sirali, reverse=True), (profil, yas)
            gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
            d = D.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(profil[0]),
                           "kisisel": ayar["kisisel"], "koruma": ayar["koruma"]}, profil[0], ayar["oncelik"])
            o = {x["id"]: x["gecti"] for x in d["olcutler"]}
            assert o["sure"] and o["temel"], (profil, yas)
    # kaçınılan öncelikli hareketin yerine gelen ⭐ ve 3 set
    program, _ = program_olustur(3, "kas_kazanimi", 6, ["omuz"], {"kacinilan": ["military"], "seans_set": 16}, yas=30)
    yerine = pd.concat(t for _, t in program).query("Hareket == @HAREKETLER['omuz_press'][0]")
    assert len(yerine) and yerine["Bölge"].str.contains("⭐").all() and (yerine["Set"] >= 3).all()
    # seviye 1: tavan uygulanır, her kas her seansta en az 1 doğrudan set
    program, ayar = program_olustur(1, "kas_kazanimi", 3, ["omuz"], {"seans_set": 12}, yas=25)
    assert not ayar["koruma"] and set_(program[0][1]) <= 12
    assert all(v >= 1 for v in D.seans_hacmi(program[0][1].to_dict("records")).values())
    # ertelenen bölge koruma hacminde
    program, ayar = program_olustur(2, "kas_kazanimi", 3, ["kol", "omuz"], yas=25)
    assert ayar["oncelik"] == ["kol"] and ayar["ertelenen"] == ["omuz"] and ayar["koruma"]
    hepsi = pd.concat(t for _, t in program)
    omuz = hepsi[hepsi["Bölge"].str.startswith("omuz")]
    assert not omuz["Bölge"].str.contains("⭐").any() and (omuz["Set"] <= 2).all()
    # 3 günde koruma tabanı için baldır ve karın hareketi 2 seti geçmez (gerekirse yeni hareket eklenir)
    program, ayar = program_olustur(3, "kas_kazanimi", 3, ["kol"], yas=25)
    hepsi = pd.concat(t for _, t in program)
    assert (hepsi[~hepsi["Bölge"].str.contains("⭐") & (hepsi["Bölge"] != "kardiyo")]["Set"] <= 2).all()
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
    d = D.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(3),
                   "kisisel": ayar["kisisel"], "koruma": True}, 3, ayar["oncelik"])
    assert next(o for o in d["olcutler"] if o["id"] == "oncelik")["gecti"]
    # iki alt vücut önceliği, kişisel sınır yok: öncelik ölçütü geçer, eksik kalan yalnızca koruma hacmi
    for gun in (4, 6):
        program, ayar = program_olustur(2, "kas_kazanimi", gun, ["bacak", "baldır"], yas=25)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
        d = D.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(2),
                       "kisisel": ayar["kisisel"], "koruma": True}, 2, ayar["oncelik"])
        o = {x["id"]: x for x in d["olcutler"]}
        assert o["oncelik"]["gecti"], (gun, o["oncelik"]["detay"])
        assert all("(koruma)" in x for x in o["hacim_alt"]["detay"].split(", ") if x), (gun, o["hacim_alt"]["detay"])
    # sınır yokken öncelikli kas büyüme alt hedefinin altında kalmaz: öncelikli olmayan 2 setlik hareket 1 sete iner,
    # açılan yere öncelikli hareket girer (baldır 5 günde)
    program, ayar = program_olustur(2, "kas_kazanimi", 5, ["kol", "baldır"], yas=30)
    assert ayar["koruma"]
    kontrol(program, 17)
    for _, t in program:
        assert (t[~t["Bölge"].str.contains("⭐") & (t["Bölge"] != "kardiyo")]["Set"] <= 2).all()
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program]
    d = D.denetle({"gunler": gunler, "gun_sayisi": ayar["seans"], "mezosiklus": mezosiklus(2),
                   "kisisel": ayar["kisisel"], "koruma": True}, 2, ayar["oncelik"])
    alt = next(o for o in d["olcutler"] if o["id"] == "hacim_alt")["detay"]
    oncelikli = {k for b in ayar["oncelik"] for k in D.BOLGE_KAS[b]}
    assert not [x for x in alt.split(", ") if x and x.rsplit(" ", 1)[0] in oncelikli], alt


def test_koruma_raporu(ortam):
    from atafit import bilim, egitim
    from atafit.asistan import Asistan
    egitim.calistir()
    for k in ("krieger2010", "schoenfeld2019_hacim", "bickel2011", "spiering2021"):
        assert bilim.KAYNAKLAR[k]["url"].startswith("https://pubmed.ncbi.nlm.nih.gov/")
    p = dict(yas=30, cinsiyet="Erkek", kilo=85, boy_cm=180, yag_orani=14, dinlenik_nabiz=58, haftalik_gun=6,
             dinlenme_sn=120, su=3, spor_yili=8, hedef="kas_kazanimi", zayif_bolgeler=["omuz", "kol"],
             kisisel={"seans_set": 16})
    a = Asistan()
    r = a.yardim_et(p)
    kaynak = lambda r: {k for n in r["bilim"]["kanitlar"] for k in n["kaynak"]}
    assert r["program"]["koruma"] is True and {"bickel2011", "spiering2021", "krieger2010"} <= kaynak(r)
    assert any("Bir seans en fazla 16 çalışma seti" in n["metin"] for n in r["bilim"]["kanitlar"])
    assert any("en fazla 16 set" in n for n in r["program"]["notlar"])
    yasli = a.yardim_et(dict(p, yas=65))
    assert yasli["program"]["koruma"] is False and "bickel2011" not in kaynak(yasli)
    dar = a.yardim_et(dict(p, haftalik_gun=4, zayif_bolgeler=["bacak", "baldır"], kisisel={"seans_set": 12}))
    sinirli = ("Seçtiğin sınırlar (seans set tavanı, haftalık set tavanı ya da seans süresi) öncelikli bölgelerin her "
               "hareketine 3 set vermeye yetmedi. Daha az bölge seç ya da sınırı yükselt.")
    assert sinirli in dar["program"]["notlar"]
    assert not any("yetmedi" in n for n in r["program"]["notlar"])
    # sınır seçmeyen kullanıcıda notu 17 setlik varsayılan seans sınırı tetikler: "seçtiğin sınırlar" denmez
    sinirsiz = a.yardim_et(dict(p, haftalik_gun=4, spor_yili=2, zayif_bolgeler=["bacak", "kalça"], kisisel=None))
    assert sinirsiz["seviye"]["seviye"] == 2 and sinirsiz["program"]["koruma"] is True
    assert ("Bir antrenman en fazla 17 çalışma setiyle sınırlı; bu sınır öncelikli bölgelerin her hareketine 3 set "
            "vermeye yetmedi. Daha az bölge seçmeyi dene.") in sinirsiz["program"]["notlar"]
    assert not any("Seçtiğin sınırlar" in n for n in sinirsiz["program"]["notlar"])
    # göğüs + omuz, 6 gün: ⭐ hareketleri omzun haftalık üst sınırı (24) kesiyor; ne 17 set ne kullanıcının sınırı
    kas_siniri = ("Öncelikli bir kas, programın haftalık ya da seans başına set üst sınırına ulaştığı için bazı "
                  "öncelikli hareketler 3 yerine 2 set aldı.")
    # makine öncelikli günlerle hiçbir hazır profil bu sınıra takılmıyor: not, elle kurulan seansla sınanır (⭐ hareket
    # 2 sette, seans 17 setin altında, kullanıcı sınırı yok)
    from atafit.asistan import yetmedi_notu
    from atafit.program import _satir
    seans = [dict(_satir(k, 3, "kas_kazanimi", ["omuz"], None, True), Set=2) for k in ("omuz_press", "lateral", "bench", "skull")]
    for kisisel in ({}, {"seans_set": 20}):
        assert yetmedi_notu([seans], kisisel, 6) == kas_siniri, kisisel


def test_yapilamayan_hareket_programda_gorunmuyor():
    """İşaretlenen hareket, işaretlendiği adla programda hiç görünmemeli: yeni başlayana bazı hareketler kolay adıyla
    gösterilir ve bu ad başka bir hareketin adı olabilir (barbell row başlangıçta "Oturarak kablo row"). Bir kasın
    bütün hareketleri işaretlenmedikçe o kas döngüde çalışmalı (RDL ve leg curl yoksa yüzüstü leg curl, row'lar yoksa
    lat pulldown, squat/hack/leg press yoksa lunge). Tarayıcı motoru aynı programı vermeli."""
    from atafit import denetim
    from atafit.program import HAREKETLER, program_olustur
    secimler = (["kablo_row"], ["lat"], ["pushdown"], ["leg_press"], ["incline_db"], ["rdl", "leg_curl"],
                ["squat", "hack", "leg_press"], ["row", "kablo_row"], ["row", "kablo_row", "lat_dar", "barfiks"])
    profiller = [[sv, hedef, gun, zayif, {"kacinilan": k}, 30] for k in secimler
                 for sv, hedef, gun, zayif in ((1, "kas_kazanimi", 3, []), (1, "kuvvet", 3, ["sırt"]),
                                               (2, "kas_kazanimi", 4, []), (3, "yag_yakma", 6, ["bacak"]))]
    beklenen = []
    for sv, hedef, gun, zayif, kisisel, yas in profiller:
        prog, ayar = program_olustur(sv, hedef, gun, zayif, kisisel, yas=yas)
        gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in prog]
        adlar = {h["Hareket"] for g in gunler for h in g["hareketler"]}
        assert not adlar & {HAREKETLER[a][0] for a in kisisel["kacinilan"]}, (sv, kisisel, adlar)
        sonuc = denetim.denetle({"gunler": gunler, "kisisel": ayar["kisisel"], "koruma": ayar["koruma"],
                                 "gun_sayisi": ayar["seans"]}, sv, ayar["oncelik"])
        frekans = next(o for o in sonuc["olcutler"] if o["id"] == "frekans")
        assert frekans["gecti"], (sv, kisisel, frekans["detay"])
        beklenen.append(gunler)
    paket = KOK / "docs" / "veri" / "atafit.json"
    betik = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
             "console.log(JSON.stringify(JSON.parse(process.argv[3]).map(p=>m._program(...p).program)))")
    js = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(paket),
                                    json.dumps(profiller, ensure_ascii=False)],
                                   capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    for py, j in zip(beklenen, js):
        assert py == [{"gun": g["gun"], "hareketler": g["hareketler"]} for g in j]

    # süre sınırına tam oturan seans (30 dk = 30,000000000000004 hesaplanıyordu) sınırı aşmış sayılmaz
    kisisel = {"seans_dk": 30, "kacinilan": ["bacak_kaldir", "calf", "fly", "hip_thrust", "lat_dar", "lateral",
                                             "leg_press", "pec_deck", "preacher"]}
    prog, ayar = program_olustur(3, "genel_saglik", 6, [], kisisel, yas=22)
    gunler = [{"gun": g, "hareketler": t.to_dict("records")} for g, t in prog]
    assert max(denetim.seans_suresi(g["hareketler"]) for g in gunler) > 30      # kayan nokta payı
    sonuc = denetim.denetle({"gunler": gunler, "kisisel": ayar["kisisel"], "koruma": ayar["koruma"],
                             "gun_sayisi": ayar["seans"]}, 3, [])
    assert next(o for o in sonuc["olcutler"] if o["id"] == "sure")["gecti"]


def test_404_sayfasi():
    """GitHub Pages olmayan her adreste docs/404.html'i gösterir: bağlantılar sitenin kökünden olmalı."""
    html = (KOK / "docs" / "404.html").read_text(encoding="utf-8")
    assert '<html lang="tr">' in html and "Content-Security-Policy" in html and 'content="noindex"' in html
    import re
    yerel = [a for a in re.findall(r'(?:href|src)="([^"]+)"', html) if not a.startswith("https://")]
    assert yerel and all(a.startswith("/AtaFit/") for a in yerel), yerel
    assert "<script" not in html


def test_yazi_tipleri_sitenin_kendi_sunucusunda():
    """Yazı tipleri siteden gelir (ziyaretçinin IP'si Google Fonts'a gitmez); CSP yazı tipine yalnızca siteyi açar,
    tanımlardaki her dosya gerçek bir WOFF2 ve OFL lisansı yanında."""
    import re
    dizin = KOK / "docs" / "yazitipi"
    for sayfa in ("index.html", "404.html"):
        html = (KOK / "docs" / sayfa).read_text(encoding="utf-8")
        assert "fonts.googleapis" not in html and "fonts.gstatic" not in html, sayfa
        assert "font-src 'self';" in html and "yazitipi/yazitipi.css" in html, sayfa
    assert "fonts.googleapis" not in (KOK / "docs" / "style.css").read_text(encoding="utf-8")
    css = (dizin / "yazitipi.css").read_text(encoding="utf-8")
    dosyalar = re.findall(r"url\(\./([^)]+)\)", css)
    assert len(dosyalar) == 16 and {"Barlow", "Barlow Condensed"} == set(re.findall(r"font-family: '([^']+)'", css))
    for d in dosyalar:
        assert (dizin / d).read_bytes()[:4] == b"wOF2", d
    assert "latin-ext" in css                      # ğ, ş, ı, İ
    for lisans in ("OFL-Barlow.txt", "OFL-Barlow-Condensed.txt"):
        assert "SIL Open Font License" in (dizin / lisans).read_text(encoding="utf-8")


def test_sihirbaz_yardim_dugmeleri():
    """Sihirbazda açıklamalar ekranı doldurmaz: her ipucu bir "?" düğmesinde kısa bir baloncuk; ölçü alanlarının
    etiketi giriş kutusuna bağlı kalır (düğme etiketin denetimi olmasın); hareket listesi 3B "nasıl yapılır"a götürür."""
    import re
    html = (KOK / "docs" / "index.html").read_text(encoding="utf-8")
    sihirbaz = html[html.index('id="sihirbaz"'):html.index('data-adim="7"')]
    assert 'class="ipucu"' not in sihirbaz
    assert re.findall(r'<p class="aciklama">([^<]*)</p>', sihirbaz) == ["İsteğe bağlı, atlayabilirsin."]
    dugmeler = re.findall(r'<button type="button" class="yardim" aria-label="[^"]+" data-yardim="([^"]+)">\?</button>', sihirbaz)
    assert len(dugmeler) == sihirbaz.count('class="yardim"') >= 13
    assert all(len(m) <= 200 for m in dugmeler), max(dugmeler, key=len)
    for ad in ("nabiz", "boyun", "bel", "kalca"):
        assert f'for="f-{ad}"' in sihirbaz and f'id="f-{ad}"' in sihirbaz, ad
    app = (KOK / "docs" / "app.js").read_text(encoding="utf-8")
    assert 'class="hap-bak" data-form=' in app and "function balonGoster" in app
    assert sihirbaz.count('class="soru-satir"') == 2 and 'class="soru-ust"' not in sihirbaz   # pencere başlığıyla çakışmasın


def test_guncellemeler_sekmesi():
    import datetime
    veri = json.loads((KOK / "docs" / "veri" / "guncellemeler.json").read_text(encoding="utf-8"))
    kayitlar = veri["guncellemeler"]
    assert kayitlar
    tarihler = []
    for k in kayitlar:
        tarihler.append(datetime.date.fromisoformat(k["tarih"]))
        assert isinstance(k["baslik"], str) and k["baslik"].strip()
        assert isinstance(k["maddeler"], list) and k["maddeler"]
        assert all(isinstance(m, str) and m.strip() for m in k["maddeler"])
    assert all(a >= b for a, b in zip(tarihler, tarihler[1:]))
    assert any(k["baslik"] == "Öncelikli bölgeler ve koruma hacmi" and k.get("etiket") == "Süper güncelleme" for k in kayitlar)
    html = (KOK / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'data-sayfa="guncellemeler"' in html and 'id="guncellemeler"' in html
    assert '"veri/guncellemeler.json"' in (KOK / "docs" / "sw.js").read_text(encoding="utf-8")
    app = (KOK / "docs" / "app.js").read_text(encoding="utf-8")
    assert any(s.startswith("const SAYFALAR") and '"guncellemeler"' in s for s in app.splitlines())
