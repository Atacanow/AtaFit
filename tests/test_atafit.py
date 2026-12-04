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
    program, _ = program_olustur(3, "kas_kazanimi", 6, ["kalça"])
    adlar = [g for g, _ in program]
    assert adlar == ["Çekiş A", "İtiş A", "Çekiş B", "Kardiyo, karın, boyun", "İtiş B", "Bacak"]
    itis = dict(program)["İtiş A"].set_index("Hareket")
    assert itis.loc["Bench press", "Tekrar"] == "4-6" and itis.loc["Bench press", "Set"] == 2    # ağır temel hareket
    assert itis.loc["Fly (makine veya kablo)", "Tekrar"] == "8-10"                                # izole hareket
    assert itis.loc["Lateral raise", "Tekrar"] == "tükenişe kadar"
    assert all(12 <= toplam_set(t) <= 20 for g, t in program if g != "Kardiyo, karın, boyun")  # düşük hacim
    assert any("⭐" in b for _, t in program for b in t["Bölge"])        # zayıf bölge işaretli
    program, _ = program_olustur(2, "kuvvet", 3, ["karın"])
    assert "Sehpada karın" in str(program)                               # haftada hiç yoksa eklenir


def test_render_anahtari(ortam, monkeypatch):
    from atafit import db
    monkeypatch.setenv("ATAFIT_ANAHTAR", "render-uretti-rastgele-metin")
    f = db._fernet()
    assert f.decrypt(f.encrypt(b"x")) == b"x"


def test_kvkk_riza_sifreleme_silme(ortam):
    from atafit import db
    con = db.baglan()
    kid = db.kullanici_olustur(con, riza_saglik=False)
    with pytest.raises(PermissionError):
        db.kan_kaydet(con, kid, {"ferritin": 20})
    db.riza_guncelle(con, kid, riza_saglik=True)
    db.kan_kaydet(con, kid, {"ferritin": 20})
    ham = con.execute("SELECT veri FROM kan_sonuclari").fetchone()["veri"]
    assert b"ferritin" not in ham                                        # veritabanında şifreli
    assert db.kan_son(con, kid) == {"ferritin": 20}
    db.riza_guncelle(con, kid, riza_saglik=False)                        # rıza geri çekilince silinir
    assert db.kan_son(con, kid) is None
    db.sil(con, kid)
    assert db.kullanici(con, kid) is None


def test_egitim_hatti_kaggle_sonra_canli(ortam):
    from atafit import db, egitim
    from atafit import model as M
    sys.path.insert(0, str(KOK / "scripts"))
    from demo_veri_uret import uret

    con = db.baglan()
    s1 = egitim.calistir(con=con)                                        # canlı veri yok → Kaggle
    assert s1["tur"] == "kaggle" and s1["metrikler"]["macro_f1"] > 0.7
    assert (ortam / "reports" / "v1" / "eda.json").exists()

    uret(400, con)                                                       # simülasyon kullanıcıları
    egitim_df = db.egitim_verisi(con)
    assert "bench_kg" in egitim_df and set(egitim_df["seviye"].dropna()) <= {1, 2, 3}
    s2 = egitim.calistir(con=con)
    assert s2["tur"] == "canli"
    assert {"spor_yili", "dinlenme_sn"} <= set(M.kayit_oku()["surumler"][1]["ozellikler"])
    assert "seans_suresi" not in M.kayit_oku()["surumler"][0]["ozellikler"]
    assert "bench_kg" not in M.kayit_oku()["surumler"][1]["ozellikler"]  # etiket sızıntısı yok
    assert "sonuc" in s2["terfi"]
    json.loads((ortam / "reports" / "v2" / "metrikler.json").read_text())


def test_api_uctan_uca(ortam):
    from fastapi.testclient import TestClient
    from atafit import egitim
    egitim.calistir(zorla_kaggle=True)
    import api.main
    importlib.reload(api.main)
    c = TestClient(api.main.app)

    kid = c.post("/kullanicilar", json={"riza_saglik": True, "riza_egitim": True}).json()["kullanici_id"]
    olcum = {"yas": 24, "cinsiyet": "Erkek", "kilo": 82, "boy_cm": 178, "boyun_cm": 39, "bel_cm": 88,
             "dinlenik_nabiz": 64, "haftalik_gun": 4, "dinlenme_sn": 180, "su": 2.8, "spor_yili": 2,
             "bench_kg": 85, "bench_tekrar": 5, "squat_kg": 110, "squat_tekrar": 5}
    r = c.post(f"/kullanicilar/{kid}/olcumler", json=olcum)
    assert r.status_code == 200 and r.json()["objektif_seviye"] == 2

    rapor = c.post("/yardim-et", json={**olcum, "hedef": "kas_kazanimi", "zayif_bolgeler": ["omuz"],
                                         "kan": {"vitamin_d": 14, "ferritin": 22}}).json()
    assert rapor["yag"]["oran"] == 18.0
    assert rapor["seviye"]["seviye"] <= 2 and rapor["program"]["gun_sayisi"] == 4
    assert "D Vitamini (25-OH)" in sum(rapor["kan"]["gidilecek_branslar"].values(), [])
    assert "uygun" in rapor["program"]["dinlenme"]["yorum"]               # kas için 3 dk uygun
    assert all("toplam_set" in g for g in rapor["program"]["gunler"])

    assert c.post("/yardim-et", json={**olcum, "yas": 5, "hedef": "kuvvet"}).status_code == 422
    assert c.post("/admin/yeniden-egit", headers={"x-admin-anahtar": "yanlis"}).status_code == 401
    assert c.get("/model").json()["yayinda"]["surum"] == "v1"
    assert "AtaFit" in c.get("/").text and c.get("/app.js").status_code == 200       # arayüz
    assert c.get("/saglik").json()["durum"] == "ok"
    cors = c.get("/saglik", headers={"Origin": "https://atacanow.github.io"})
    assert cors.headers["access-control-allow-origin"] == "https://atacanow.github.io"
    assert c.get(f"/kullanicilar/{kid}/verilerim").json()["olcumler"]
    assert c.delete(f"/kullanicilar/{kid}").json()["silindi"]
    assert c.get(f"/kullanicilar/{kid}/verilerim").status_code == 404


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_tarayici_motoru_python_ile_ayni(ortam):
    """docs/yerel.js, Python asistanıyla aynı raporu üretmeli (GitHub Pages'te sunucusuz çalışma)."""
    from atafit import egitim
    from atafit.asistan import Asistan
    egitim.calistir(zorla_kaggle=True)
    paket = ortam / "docs" / "veri" / "atafit.json"
    assert paket.exists()
    profiller = [
        dict(yas=24, cinsiyet="Erkek", kilo=82, boy_cm=178, boyun_cm=39, bel_cm=88, dinlenik_nabiz=64, haftalik_gun=4,
             dinlenme_sn=180, su=2.8, spor_yili=2, hedef="kas_kazanimi", zayif_bolgeler=["omuz", "sırt"],
             kan={"vitamin_d": 14, "ferritin": 22, "ldl": 142}),
        dict(yas=41, cinsiyet="Kadın", kilo=63, boy_cm=164, yag_orani=27.5, dinlenik_nabiz=70, haftalik_gun=6,
             dinlenme_sn=45, su=2.0, spor_yili=6, hedef="kuvvet", zayif_bolgeler=["kalça"]),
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
        for k, v in py["seviye"]["olasiliklar"].items():
            assert abs(v - js["seviye"]["olasiliklar"][k]) < 1e-4
        assert py["seviye"]["seviye"] == js["seviye"]["seviye"]
        assert py["yag"] == js["yag"] and py["program"] == js["program"]
        assert py["kan"].get("gidilecek_branslar") == js["kan"].get("gidilecek_branslar")
