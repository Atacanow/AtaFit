"""Haftalık yoklama ve "Neden ilerlemiyorum?" teşhisi (atafit/teshis.py, docs/yerel.js, docs/app.js)."""
import copy
import json
import math
import random
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "tests"))

from atafit import bilim, denetim, kendi, program  # noqa: E402
from test_kendi import _app_fonksiyonlari, _gecen, _h, _ham, _node, _rastgele  # noqa: E402

GEREKCE = {"olcut": "teshis", "ad": "deneme", "detay": "", "kaynak": ["pelland2026"]}
# İtiş-Çekiş-Bacak: göğüs döngüde 4 set (haftada 3 antrenman)
PPL = [("İtiş", [_h("Bench press", 2, "6-8", "2-3 dk"), _h("Incline bench press", 2, "8-10"),
                 _h("Smith machine shoulder press", 3), _h("Lateral raise", 3, "12-15", "60 sn"),
                 _h("Triceps pushdown", 3, "10-12", "90 sn")]),
       ("Çekiş", [_h("Lat pulldown", 3), _h("Barbell row", 3), _h("Barbell curl", 3, "10-12", "90 sn"),
                  _h("Sehpada karın (crunch)", 3, "10-12", "60 sn")]),
       ("Bacak", [_h("Squat", 3, "6-8", "2-3 dk"), _h("Romanian deadlift", 3), _h("Leg extension", 2, "10-12", "90 sn"),
                  _h("Oturarak leg curl", 2, "10-12", "90 sn"), _h("Ayakta calf raise", 3, "10-12", "60 sn")])]


def _hacim(p, seans):
    return denetim.hacim_hesapla(p["gunler"], seans)[0]


# --- Düzeltme motorunun kancaları ----------------------------------------------------------------------------------
def test_set_eklemeden_duzeltme():
    """set_ekleme=False: hiçbir satırın seti artmaz, hareket eklenmez, önce geçen ölçüt düşmez; varsayılan aynı kalır."""
    for ham, b in _rastgele(120, 7):
        bilgi = kendi.bilgi_duzenle(b)
        p = kendi.cozumle(ham, bilgi)
        s = kendi.duzelt(p, bilgi, set_ekleme=False)
        assert _gecen(s["once"]) <= _gecen(s["sonra"])
        assert not [d for d in s["degisiklikler"] if d["tur"] == "ekle" or d["tur"] == "set" and d["yeni"] > d["eski"]]
        assert all(d["gerekce"] for d in s["degisiklikler"])


def test_hedefli_set_ekleme():
    bilgi = kendi.bilgi_duzenle({"seviye": 2, "seans": 3})
    p = kendi.cozumle(_ham(*PPL), bilgi)
    s = kendi.hedefli(p, bilgi, "az", GEREKCE, kaslar=["göğüs"])
    assert _hacim(p, 3)["göğüs"] == 4 and _hacim(s["program"], 3)["göğüs"] == 6
    assert s["degisiklikler"] and all(d["gerekce"] for d in s["degisiklikler"])
    assert any(d["gerekce"][0]["olcut"] == "teshis" for d in s["degisiklikler"])
    # bacak günü doluyken kalça hareketi İtiş ya da Çekiş'e eklenmez
    dolu = kendi.cozumle(_ham(*DENGELI), dict(bilgi, seans_set=17))
    k = kendi.hedefli(dolu, dict(bilgi, seans_set=17), "az", GEREKCE, kaslar=["kalça"])
    assert all("kalça" not in denetim.KAS_KATKI[d["yeni"]["Hareket"]][1]
               for d in k["degisiklikler"] if d["tur"] == "ekle" and d["gun_ad"] != "Bacak"), k["degisiklikler"]
    # iki kas birden eksikken birine set eklenirken diğerinin seti alınmaz (sitenin 3 günlük programı, bacak günü dolu)
    site = kendi.cozumle(_ham(*SITE), bilgi)
    ikisi = kendi.hedefli(site, bilgi, "az", GEREKCE, kaslar=["arka bacak", "kalça"])
    once, sonra = _hacim(site, 3), _hacim(ikisi["program"], 3)
    assert all(sonra[k] >= once[k] for k in ("arka bacak", "kalça")) and sonra["arka bacak"] + sonra["kalça"] > once["arka bacak"] + once["kalça"]
    # hiçbir şey seçilmezse program aynı, hepsi seçilirse önerilen program
    hepsi = kendi.uygula(p, s["degisiklikler"], [d["id"] for d in s["degisiklikler"]])
    assert kendi.disari(hepsi) == kendi.disari(s["program"])
    for ham, b in _rastgele(120, 11):
        bilgi = kendi.bilgi_duzenle(b)
        p = kendi.cozumle(ham, bilgi)
        once, n = _hacim(p, bilgi["seans"]), len(p["gunler"])
        hedef = denetim.hedef_araligi(bilgi["seviye"], bilgi["seans"], bilgi["oncelik"], p["kisisel"], n)
        ikili = _hacim(kendi.hedefli(p, bilgi, "az", GEREKCE, kaslar=["kalça", "arka bacak"])["program"], bilgi["seans"])
        assert ikili["kalça"] >= once["kalça"] - 1e-9 and ikili["arka bacak"] >= once["arka bacak"] - 1e-9
        for kas in ("göğüs", "sırt", "ön bacak"):
            s = kendi.hedefli(p, bilgi, "az", GEREKCE, kaslar=[kas])
            sonra = _hacim(s["program"], bilgi["seans"])
            # haftada yaklaşık 2 set (döngüde en az 1); yeni hareket eklenince ya da yarım katkıyla biraz taşabilir
            ek = max(1, math.floor(2 * n / bilgi["seans"] + 1e-9))
            ust = ek + max(ek - 1, .5)
            assert once[kas] - 1e-9 <= sonra[kas] <= once[kas] + ust * bilgi["seans"] / n + 1e-9
            for k in denetim.KASLAR:
                assert sonra[k] >= min(once[k], hedef[k][0]) - 1e-9
            if not s["degisiklikler"]:
                assert kendi.disari(s["program"]) == kendi.disari(p)
            assert _gecen(kendi.denetle(p, bilgi)) <= _gecen(kendi.denetle(s["program"], bilgi))


def test_hedefli_yer_yoksa_bos():
    """Seans sınırı dolu ve bütün kaslar hedefin altındaysa değişiklik çıkmaz (arayüz nedenini yazar)."""
    bilgi = kendi.bilgi_duzenle({"seviye": 2, "seans": 2, "seans_set": 6})
    p = kendi.cozumle(_ham(("A", [_h("Bench press", 1), _h("Lat pulldown", 1), _h("Leg press", 1), _h("Oturarak leg curl", 1),
                                  _h("Barbell curl", 1), _h("Triceps pushdown", 1)])), bilgi)
    s = kendi.hedefli(p, bilgi, "az", GEREKCE, kaslar=["göğüs"])
    assert s["degisiklikler"] == [] and kendi.disari(s["program"]) == kendi.disari(p)


def test_hedefli_cok_ve_tekrar():
    bilgi = kendi.bilgi_duzenle({"seviye": 3, "seans": 3})
    yogun = [("Göğüs", [_h("Bench press", 6), _h("Incline bench press", 5), _h("Fly (makine veya kablo)", 5, "10-12", "90 sn")]),
             PPL[1], PPL[2]]
    p = kendi.cozumle(_ham(*yogun), bilgi)
    s = kendi.hedefli(p, bilgi, "cok", GEREKCE, ["göğüs"])
    assert denetim._dongu_hacmi(p["gunler"])[2]["göğüs"] > 11 >= denetim._dongu_hacmi(s["program"]["gunler"])[2]["göğüs"]
    # azalan yalnız sorunlu kasın hareketleri; kesilen setler başka güne geçer, diğer kaslar önceki hacminden çok düşmez
    assert all("göğüs" in denetim.KAS_KATKI[d["hareket"]][1] for d in s["degisiklikler"] if d["tur"] in ("set", "cikar"))
    once, sonra = _hacim(p, 3), _hacim(s["program"], 3)
    assert 14 <= sonra["göğüs"] <= once["göğüs"] and all(sonra[k] >= once[k] - 1.5 for k in denetim.KASLAR if k != "göğüs")
    for ham, b in _rastgele(60, 13):
        q_bilgi = kendi.bilgi_duzenle(b)
        q = kendi.cozumle(ham, q_bilgi)
        r = kendi.hedefli(q, q_bilgi, "cok", GEREKCE, ["göğüs"], set_ekleme=False)
        assert all(d["tur"] == "cikar" or d["tur"] == "set" and d["yeni"] < d["eski"] for d in r["degisiklikler"])
    # tekrar: tek günde yapılan hareket 4-6'ya, iki günde yapılan bir gün 4-6 bir gün 8-12
    p = kendi.cozumle(_ham(*PPL), bilgi)
    s = kendi.hedefli(p, bilgi, "tekrar", GEREKCE, satirlar=["Bench press"])
    assert [(d["tur"], d["eski"], d["yeni"]) for d in s["degisiklikler"]] == [("tekrar", "6-8", "4-6")]
    iki = [("A", [_h("Bench press", 3), _h("Barbell row", 3)]), ("B", [_h("Squat", 3, "5", "3-5 dk")]), ("C", [_h("Bench press", 3)])]
    p = kendi.cozumle(_ham(*iki), bilgi)
    s = kendi.hedefli(p, bilgi, "tekrar", GEREKCE, satirlar=["Bench press"])
    assert [h["Tekrar"] for g in s["program"]["gunler"] for h in g["hareketler"] if h["Hareket"] == "Bench press"] == ["4-6", "8-12"]
    s = kendi.hedefli(p, bilgi, "tekrar", GEREKCE, satirlar=["Squat"])
    assert [(d["eski"], d["yeni"]) for d in s["degisiklikler"]] == [("5", "8-12")]
    assert s["degisiklikler"][0]["gerekce"] == [GEREKCE]


def test_cozumle_superset():
    """Sitenin programında süperset etiketi süre hesabına girer (superset=True); varsayılanda düşer."""
    bilgi = kendi.bilgi_duzenle({"seviye": 2, "seans": 3})
    ham = _ham(("A", [_h("Barbell curl", 3, "10-12", "90 sn", superset="S1"), _h("Triceps pushdown", 3, "10-12", "90 sn", superset="S1")]))
    p = kendi.cozumle(ham, bilgi, superset=True)
    assert [h["Süperset"] for h in p["gunler"][0]["hareketler"]] == ["S1", "S1"]
    assert [h["Süperset"] for h in kendi.cozumle(ham, bilgi)["gunler"][0]["hareketler"]] == ["", ""]
    assert denetim.seans_suresi(p["gunler"][0]["hareketler"]) < denetim.seans_suresi(
        kendi.cozumle(ham, bilgi)["gunler"][0]["hareketler"])
    assert [h["superset"] for h in kendi.disari(p)[0]["hareketler"]] == ["S1", "S1"]
    # çiftinden biri çıkınca kalanın etiketi düşer
    del p["gunler"][0]["hareketler"][1]
    assert [h["superset"] for h in kendi.disari(p)[0]["hareketler"]] == [""]


# --- Endeks, uyarılar, yoklama -------------------------------------------------------------------------------------
from atafit import teshis  # noqa: E402

# sitenin 2 yıl deneyimli, haftada 3 gün çalışan kişiye kurduğu program (2026-12-23)
SITE = [("İtiş", [_h("Bench press", 2, "6-8"), _h("Incline bench press", 2, "6-8"), _h("Smith machine shoulder press", 2, "6-8"),
                  _h("Pec deck (makinede fly)", 2), _h("Skull crusher", 2), _h("Triceps pushdown", 2), _h("Lateral raise", 2),
                  _h("Ayakta calf raise", 3)]),
        ("Çekiş", [_h("Barbell row", 2, "6-8"), _h("Lat pulldown", 2), _h("Close grip lat pulldown", 2), _h("Ters pec deck (arka omuz)", 2),
                   _h("Preacher curl", 2), _h("Hammer curl", 2), _h("Sehpada karın (crunch)", 4)]),
        ("Bacak", [_h("Squat", 2, "6-8"), _h("Romanian deadlift", 3, "6-8"), _h("Leg press", 2), _h("Hip thrust", 2),
                   _h("Oturarak leg curl", 2), _h("Leg extension", 2), _h("Oturarak calf raise", 3)])]
PAZARTESI = date(2026, 1, 5)
MEZO = program.mezosiklus(2)


def _program(gunler=PPL, seans=3, deneyim=2.0, seviye=2, baslangic=PAZARTESI, **ek):
    return {"kaynak": "kendi", "hedef": "Kas kazanımı", "seviye": seviye, "mezosiklus": MEZO, "baslangic": str(baslangic),
            "seans": seans, "profil": None, "dongu": 1, "oncelik": [],
            "bilgi": {"deneyim": deneyim, "hedef": "kas_kazanimi", "seans_dk": None, "seans_set": None, "kacinilan": []},
            "gunler": [{"gun": g, "hareketler": [dict(h, superset="") for h in l]} for g, l in gunler], **ek}


def _kayit(p, hafta_sayisi, oran, bas=PAZARTESI, atla=lambda h, g: False, kg=60.0, tekrar=None):
    """hafta_sayisi hafta boyunca haftada p["seans"] seans; tekrar sabit, kg = taban x oran(hafta). Hafif hafta 5'te bir."""
    seanslar, sira = [], 0
    for h in range(hafta_sayisi):
        for g in range(p["seans"]):
            gun = sira % len(p["gunler"])
            sira += 1
            if atla(h, g):
                continue
            m = MEZO[h % 5]
            hareketler = []
            for x in p["gunler"][gun]["hareketler"]:
                alt = (teshis.takip.aralik_coz(x["tekrar"]) or (10, 10))[0]
                hareketler.append({"ad": x["ad"], "tekrar": x["tekrar"],
                                   "setler": [{"kg": round(kg * oran(h), 4), "tekrar": tekrar or alt}] * x["set"]})
            seanslar.append({"id": len(seanslar) + 1, "tarih": str(bas + timedelta(days=7 * h + 7 * g // p["seans"])), "gun": gun,
                             "dongu": h // 5 + 1, "hafta": h % 5 + 1, "rir": m["rir"], "deload": bool(m.get("deload")),
                             "hareketler": hareketler})
    return seanslar


def _bugun(hafta_sayisi, bas=PAZARTESI):
    return str(bas + timedelta(days=7 * hafta_sayisi + 1))


def _yok(hafta, bas=PAZARTESI, **k):
    """hafta: kaçıncı hafta (0'dan)."""
    return {"hafta": str(bas + timedelta(days=7 * hafta)), "donem": 1, "atlandi": False, "haric": False, "uyku": 2,
            "stres": 2, "yorgunluk": 2, "kilo_yon": "koru", "rir": 1, "kilo": None, **k}


def test_hafta_ve_endeks():
    assert teshis.hafta_no("2026-01-05") == teshis.hafta_no("2026-01-11") == teshis.hafta_no("2026-01-12") - 1
    assert teshis.hafta_basi(teshis.hafta_no("2026-01-08")) == "2026-01-05"
    p = _program()
    s = _kayit(p, 12, lambda h: 1.01 ** h)
    n = teshis.endeks(s, [], _bugun(12))
    # hafif haftalar (5, 10) yok, yalnız biten haftalar; artış birebir
    assert [x["hafta"] - n[0]["hafta"] for x in n] == [0, 1, 2, 3, 5, 6, 7, 8, 10, 11]
    assert n[-1]["deger"] == pytest.approx(11 * math.log(1.01))
    # 12-15 tekrarlı hareketler sayılmaz; hastalık haftası girmez
    assert n[-1]["aktif"] == sum((teshis.takip.aralik_coz(h["tekrar"]) or (0, 99))[1] <= 12 for _, l in PPL for h in l)
    s2 = teshis.endeks(s, [_yok(8, haric=True)], _bugun(12))
    assert len(s2) == len(n) - 1 and s2[-1]["deger"] == pytest.approx(n[-1]["deger"])


def test_program_degisince_sahte_dusus_yok():
    """Hareketler ve tekrar aralıkları değişince (yeni hareketler çok daha hafif) endeks sıçramaz."""
    p = _program()
    yeni = _program([("A", [_h("Makinede göğüs press", 3, "10-12"), _h("Pec deck (makinede fly)", 3, "10-12"),
                            _h("Hack squat", 3, "10-12"), _h("Leg curl", 3, "10-12")]),
                     ("B", [_h("Oturarak kablo row", 3, "10-12"), _h("Preacher curl", 3, "10-12")])])
    s = _kayit(p, 12, lambda h: 1) + _kayit(yeni, 8, lambda h: 1, PAZARTESI + timedelta(weeks=12), kg=20)
    n = teshis.endeks(s, [], _bugun(20))
    assert max(abs(x["deger"]) for x in n) < 1e-9
    assert teshis.uyari(yeni, s, [], [], _bugun(20)) is None


def test_uyarilar():
    p = _program()
    dusen = _kayit(p, 16, lambda h: 1 if h < 9 else max(.92, 1 - .02 * (h - 8)))
    u = teshis.uyari(p, dusen, [], [], _bugun(16))
    assert u["tur"] == "dusus" and u["yuzde"] >= 5
    # %4 düşüş uyarı değil; tek kötü hafta da değil
    assert teshis.uyari(p, _kayit(p, 16, lambda h: 1 if h < 9 else .96), [], [], _bugun(16)) is None
    assert teshis.uyari(p, _kayit(p, 16, lambda h: .85 if h == 15 else 1), [], [], _bugun(16)) is None
    # uzun aradan dönen: endeks yeniden başlar, düşüş denmez
    ara = _kayit(p, 20, lambda h: 1 if h < 10 else .88, atla=lambda h, g: 10 <= h < 14)
    assert teshis.uyari(p, ara, [], [], _bugun(20)) is None
    # gizleme ve son 4 haftadaki müdahale uyarıyı susturur
    assert teshis.uyari(p, dusen, [], [], _bugun(16), gizle=_bugun(15)) is None
    assert teshis.uyari(p, dusen, [], [{"tarih": _bugun(15), "neden": "uyku", "hareket": None, "ozet": []}], _bugun(16)) is None
    # eski kayıt (3 haftadır antrenman yok) uyarı üretmez
    assert teshis.uyari(p, dusen, [], [], _bugun(20)) is None
    # durma: yalnız 1 yıldan az deneyimde
    duz = _kayit(p, 14, lambda h: 1)
    yeni = _program(deneyim=.3, seviye=1)
    assert teshis.uyari(yeni, duz, [], [], _bugun(14))["tur"] == "durma"
    assert teshis.uyari(p, duz, [], [], _bugun(14)) is None
    assert teshis.uyari(_program(deneyim=None), duz, [], [], _bugun(14)) is None
    assert teshis.uyari(yeni, _kayit(yeni, 14, lambda h: 1.005 ** h), [], [], _bugun(14)) is None
    assert teshis.uyari(yeni, [], [], [], _bugun(14)) is None


def test_yoklama_zamani():
    p = _program()
    s = _kayit(p, 6, lambda h: 1)
    assert teshis.yoklama_sor(s, [], _bugun(6)) == "2026-02-09"
    assert teshis.yoklama_sor(s, [_yok(5)], _bugun(6)) is None
    assert teshis.yoklama_sor(s, [_yok(5, atlandi=True)], _bugun(6)) is None
    assert teshis.yoklama_sor([], [], _bugun(6)) is None
    assert teshis.yoklama_sor(s, [], _bugun(9)) is None                      # antrenman bırakılmış
    assert teshis.yoklama_sor(_kayit(p, 1, lambda h: 1), [], str(PAZARTESI + timedelta(days=5))) is None   # ilk hafta
    assert not teshis.yoklama_yeter([_yok(5)], _bugun(6))
    assert not teshis.yoklama_yeter([_yok(5), _yok(4, atlandi=True)], _bugun(6))
    assert teshis.yoklama_yeter([_yok(5), _yok(4)], _bugun(6))
    assert teshis.yoklama_yeter([_yok(5, donem=4)], _bugun(6))
    assert not teshis.yoklama_yeter([_yok(1), _yok(0)], _bugun(6))


# --- Teşhis: her neden için bir senaryo ----------------------------------------------------------------------------
def _neden(p, s, y=(), hafta=12, m=(), hareket=None):
    return teshis.teshis(p, s, list(y), list(m), _bugun(hafta), hareket)


def _dusus(h):
    return 1 if h < 5 else max(.9, 1 - .02 * (h - 4))


DENGELI = [("İtiş", [_h("Bench press", 5, "6-8", "2-3 dk"), _h("Smith machine shoulder press", 4), _h("Triceps pushdown", 4, "10-12", "90 sn")]),
           ("Çekiş", [_h("Barbell row", 5), _h("Lat pulldown", 4), _h("Barbell curl", 4, "10-12", "90 sn"),
                      _h("Sehpada karın (crunch)", 3, "10-12", "60 sn")]),
           ("Bacak", [_h("Squat", 5, "6-8", "2-3 dk"), _h("Romanian deadlift", 5), _h("Leg extension", 2, "10-12", "90 sn"),
                      _h("Oturarak leg curl", 2, "10-12", "90 sn"), _h("Ayakta calf raise", 4, "10-12", "60 sn")])]


def _denge(**k):
    return _program(DENGELI, seans=6, **k)


def _secenekli(p, haftalar, oran):
    """Tekrar aralığı 6. haftada değişmiş kayıt (monoton nedeni çıkmasın)."""
    s = _kayit(p, haftalar, oran)
    for x in s[:p["seans"] * 6]:
        for h in x["hareketler"]:
            h["tekrar"] = {"6-8": "5", "8-12": "6-10"}.get(h["tekrar"], h["tekrar"])
    return s


def test_nedenler_toparlanma():
    p, s = _denge(), _kayit(_denge(), 12, _dusus)
    yorgun = [_yok(i, yorgunluk=4) for i in range(8, 12)]
    t = _neden(p, s, yorgun)
    assert t["neden"] == "yorgunluk" and t["eylem"] == "hafif_hafta" and not t["set_ekleme"] and t["duzeltme"] is None
    # hafif haftadan yeni çıkılmışsa aynı öneri tekrarlanmaz
    s11 = _kayit(p, 11, lambda h: 1 if h < 4 else max(.88, 1 - .03 * (h - 3)))
    t = _neden(p, s11, [_yok(i, yorgunluk=5) for i in range(8, 11)], 11)
    assert t["neden"] == "yorgunluk" and t["eylem"] is None and "hekime" in " ".join(t["yapilacak"])
    # yorgunluk var, düşüş yok: neden yorgunluk değil ama set ekleyen öneri kapalı
    t = _neden(_program(), _kayit(_program(), 12, lambda h: 1), yorgun)
    assert t["neden"] != "yorgunluk" and not t["set_ekleme"] and (t["duzeltme"] or {}).get("tur") != "az"
    # uzun diyet + düşüş + yorgunluk: yalnız yönlendirme
    t = _neden(p, s, [_yok(i, yorgunluk=4, kilo_yon="ver") for i in range(12)])
    assert t["neden"] == "guvenlik" and t["eylem"] is None and t["duzeltme"] is None
    # katılım
    az = _kayit(p, 12, lambda h: 1, atla=lambda h, g: h >= 8 and g >= 3)
    t = _neden(p, az, [_yok(i, uyku=0) for i in range(8, 12)])
    assert t["neden"] == "katilim" and "12 / 24" in " ".join(t["kanit"]) and t["diger"][0]["neden"] == "uyku"
    assert not t["set_ekleme"]
    # uyku, stres, hızlı kesim, kesimde beklenen duraklama
    duz = _kayit(p, 12, lambda h: 1)
    assert _neden(p, duz, [_yok(10, uyku=1), _yok(11, uyku=0)])["neden"] == "uyku"
    assert _neden(p, duz, [_yok(11, uyku=1), _yok(10)])["neden"] != "uyku"
    assert _neden(p, duz, [_yok(10, stres=4), _yok(11, stres=5)])["neden"] == "stres"
    assert _neden(p, duz, [_yok(11, uyku=0, donem=4)])["neden"] == "uyku"
    hizli = [_yok(8 + i, kilo=80 - 1.2 * i, kilo_yon="ver") for i in range(4)]
    assert _neden(p, duz, hizli)["neden"] == "hizli_kesim"
    yavas = [_yok(8 + i, kilo=80 - .4 * i, kilo_yon="ver") for i in range(4)]
    t = _neden(p, duz, yavas)
    assert t["neden"] == "kesim_normal" and not t["set_ekleme"]
    # hastalık haftaları hiçbir şeye sayılmaz
    assert _neden(p, duz, [_yok(10, uyku=0, haric=True), _yok(11, uyku=0, haric=True)])["neden"] != "uyku"


def test_nedenler_program():
    p = _denge()
    duz = _secenekli(p, 12, lambda h: 1)
    iyi = [_yok(i) for i in range(8, 12)]
    # hiçbir neden yok: hız normal, değişiklik yok
    t = _neden(p, duz, iyi)
    assert t["neden"] == "normal" and t["duzeltme"] is None and t["eylem"] is None and t["set_ekleme"]
    assert _neden(p, duz[:6 * 3], [_yok(i) for i in range(3)], 3)["neden"] == "kayit_az"
    # son değişikliğin üstünden 4 hafta geçmedi
    m = [{"tarih": _bugun(10), "neden": "hacim_az", "hareket": None, "ozet": ["göğüs: 6 → 8 set"]}]
    assert _neden(p, duz, iyi, m=m)["neden"] == "bekle"
    assert _neden(p, duz, iyi, m=[dict(m[0], ozet=[])])["neden"] == "normal"
    # setler kolay: hedefin 3+ olduğu hafta (döngünün 1. haftası, hafif hafta) sayılmaz
    t = _neden(p, duz, [_yok(8, rir=2), _yok(11, rir=2)])
    assert t["neden"] == "yuklenme"
    assert _neden(p, duz, [_yok(9, rir=2), _yok(10, rir=2), _yok(11, rir=1)])["neden"] == "normal"
    # ağırlık hiç artmamış: site artır dediği halde
    kolay = _kayit(p, 12, lambda h: 1, tekrar=12)
    t = _neden(p, kolay, iyi, hareket="Bench press")
    assert t["neden"] == "yuklenme" and "Bench press" in " ".join(t["kanit"])
    assert _neden(p, kolay, iyi)["neden"] == "yuklenme"
    # az set
    az = _program()
    s = _kayit(az, 12, lambda h: 1)
    t = _neden(az, s, iyi, hareket="Bench press")
    assert t["neden"] == "hacim_az" and t["duzeltme"] == {"tur": "az", "kaslar": ["göğüs"]}
    o = teshis.oneri(az, t)
    assert o["degisiklikler"] and o["sonuc"] == ["göğüs: haftada 4 → 6 set"]
    # çok set tek seansta
    yogun = _program([("Göğüs", [_h("Bench press", 6), _h("Incline bench press", 6), _h("Pec deck (makinede fly)", 3, "10-12", "90 sn")]),
                      DENGELI[1], DENGELI[2]])
    t = _neden(yogun, _kayit(yogun, 12, lambda h: 1), iyi, hareket="Bench press")
    assert t["neden"] == "yigilma" and teshis.oneri(yogun, t)["degisiklikler"]
    # aynı tekrar 8+ hafta, 1 yıl üstü
    s = _kayit(p, 12, lambda h: 1)
    t = _neden(p, s, iyi, hareket="Squat")
    assert t["neden"] == "monoton" and t["duzeltme"] == {"tur": "tekrar", "satirlar": ["Squat"]}
    assert [(d["eski"], d["yeni"]) for d in teshis.oneri(p, t)["degisiklikler"]] == [("6-8", "4-6")]
    assert _neden(_denge(deneyim=.5), s, iyi, hareket="Squat")["neden"] != "monoton"
    assert _neden(p, s, iyi, hareket="Barbell curl")["neden"] == "normal"     # tek eklemli harekette ağır blok yok
    # 12 haftada belirgin gerileme "normal hız" sayılmaz
    t = _neden(p, _secenekli(p, 12, lambda h: 1 - .004 * h), iyi)
    assert t["neden"] == "belirsiz" and t["eylem"] is None and "azaldı" in " ".join(t["kanit"])
    # düşüş var ama başka işaret yok: neden uydurulmaz
    t = _neden(p, _secenekli(p, 12, lambda h: 1 if h < 5 else max(.85, 1 - .03 * (h - 4))), iyi)
    assert t["neden"] == "belirsiz" and t["eylem"] == "hafif_hafta"


def test_nedenler_tutarli():
    """Her nedenin kaynağı kütüphanede; metinlerde sayı uydurma yok, yasak bağlantı yok; doz/ilaç geçmez."""
    for i, n in teshis.NEDENLER.items():
        assert n["baslik"] and (n["ozet"] or i == "normal") and n["yapilacak"], i
        assert n["kaynak"] and all(k in bilim.KAYNAKLAR for k in n["kaynak"]), i
    metin = json.dumps(teshis.paket(), ensure_ascii=False).lower()
    assert not any(x in metin for x in ("agirsaglam", "kreatin", "mg", "ilaç", "takviye"))


def test_taninmayan_ve_bozuk_program():
    """Hareketleri tanınmayan ya da denetlenemeyen programda teşhis çökmez, program önerisi çıkmaz."""
    p = _program([("A", [_h("Shrug", 3, "8-12"), _h("Zıplama", 3, "8-12")])], seans=2)
    s = _kayit(p, 12, lambda h: 1)
    for h in (None, "Shrug", "Listede yok"):
        t = _neden(p, s, [_yok(i) for i in range(8, 12)], hareket=h)
        assert t["duzeltme"] is None or teshis.oneri(p, t)["degisiklikler"] == []
    bozuk = _program(seans=1)
    assert _neden(bozuk, _kayit(bozuk, 12, lambda h: 1), [_yok(i) for i in range(8, 12)])["neden"]
    eski = {k: v for k, v in _program().items() if k not in ("bilgi", "kaynak", "seans", "oncelik")}
    assert _neden(eski, _kayit(_program(), 12, lambda h: 1))["neden"]
    assert _neden(_program(), [])["neden"] == "kayit_az"


def test_sitenin_programi():
    """Sitenin kurduğu programda teşhis profil bilgisiyle çalışır, süperset etiketi ve kişinin set tavanı korunur."""
    profil = {"spor_yili": 2, "hedef": "kas_kazanimi", "zayif_bolgeler": [], "kisisel": {"set_tavani": 8, "kacinilan": []}}
    p = _program(profil=profil)
    del p["bilgi"], p["kaynak"]
    p["gunler"][1]["hareketler"][2]["superset"] = p["gunler"][1]["hareketler"][3]["superset"] = "S1"
    s = _kayit(p, 12, lambda h: 1)
    t = _neden(p, s, [_yok(i) for i in range(8, 12)], hareket="Bench press")
    assert t["neden"] == "hacim_az"
    o = teshis.oneri(p, t)
    assert o["degisiklikler"]
    yeni = kendi.disari(kendi.uygula(o["prog"], o["degisiklikler"], [d["id"] for d in o["degisiklikler"]]))
    assert [h["superset"] for h in yeni[1]["hareketler"]].count("S1") in (0, 2)
    assert denetim.hacim_hesapla(o["prog"]["gunler"], 3)[0]["göğüs"] <= 8


def test_mudahale_sonucu():
    p = _denge()
    s = _kayit(p, 16, lambda h: 1 if h < 9 else 1.05)
    m = {"tarih": str(PAZARTESI + timedelta(weeks=8, days=2)), "neden": "hacim_az", "hareket": None, "ozet": ["x"]}
    assert teshis.mudahale_sonuc(m, s, [], str(PAZARTESI + timedelta(weeks=10)))["durum"] == "bekle"
    r = teshis.mudahale_sonuc(m, s, [], _bugun(13))
    assert r["durum"] == "sonuc" and r["yuzde"] == 5 and "üstünde" in r["metin"]
    assert teshis.mudahale_sonuc(m, _kayit(p, 16, lambda h: 1), [], _bugun(13))["durum"] == "sonuc"
    assert teshis.mudahale_sonuc(m, s[:12], [], _bugun(13))["durum"] == "kayit_az"
    assert teshis.mudahale_sonuc(m, s, [], _bugun(20)) is None


# --- Tarayıcı motoru Python'la aynı --------------------------------------------------------------------------------
_MOTOR = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
          "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
          "const v=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));")


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_hedefli_duzeltme_tarayicida_ayni(tmp_path):
    vakalar, beklenen = list(_rastgele(120, 5)), []
    for ham, b in vakalar:
        bilgi = kendi.bilgi_duzenle(b)
        p = kendi.cozumle(ham, bilgi, superset=True)
        ad = p["gunler"][0]["hareketler"][0]["Hareket"]
        beklenen.append([kendi.duzelt(p, bilgi, set_ekleme=False), kendi.hedefli(p, bilgi, "az", GEREKCE, ["göğüs", "sırt"]),
                         kendi.hedefli(p, bilgi, "cok", GEREKCE, ["göğüs", "sırt"]), kendi.hedefli(p, bilgi, "tekrar", GEREKCE, [], [ad])])
    girdi = tmp_path / "girdi.json"
    girdi.write_text(json.dumps([vakalar, GEREKCE], ensure_ascii=False), encoding="utf-8")
    js = _node(_MOTOR + "console.log(JSON.stringify(v[0].map(([h,b])=>{const bilgi=m.kendiBilgi(b),p=m.kendiCozumle(h,bilgi,true),"
               "ad=p.gunler[0].hareketler[0].Hareket;return [m.kendiDuzelt(p,bilgi,false),m.kendiHedefli(p,bilgi,'az',v[1],['göğüs','sırt']),"
               "m.kendiHedefli(p,bilgi,'cok',v[1],['göğüs','sırt']),m.kendiHedefli(p,bilgi,'tekrar',v[1],[],[ad])]})))", girdi)
    for (ham, b), py, j in zip(vakalar, beklenen, js):
        assert json.loads(json.dumps(py, ensure_ascii=False)) == j, (ham, b)


def _rastgele_kayit(n=220, tohum=41):
    """Gerçekçi ve bozuk karışık: farklı programlar, eksik seanslar, ara verme, tekrar değişimi, yoklamalar, müdahaleler."""
    r = random.Random(tohum)
    kaynak = [PPL, DENGELI, [("A", PPL[0][1][:3] + PPL[2][1][:3])], [(g, l) for g, l in reversed(PPL)] + PPL]
    programlar = _rastgele(n, tohum)
    for i in range(n):
        gunler = r.choice(kaynak) if i % 4 else [(g["gun"], g["hareketler"]) for g in next(programlar)[0]["gunler"]]
        gunler = copy.deepcopy(gunler)
        for _, l in gunler:
            for h in l:
                h.pop("benzer", None)
        yil = r.choice([None, 0, .4, .8, 1.5, 2.5, 6])
        p = _program(gunler, seans=r.randint(2, 6), deneyim=yil, seviye=r.randint(1, 3), oncelik=r.sample(program.BOLGELER, r.randint(0, 2)))
        if i % 3 == 0:
            p["profil"] = {"spor_yili": yil, "hedef": r.choice(["kuvvet", "kas_kazanimi"]), "kisisel": {
                "set_tavani": r.choice([None, 8, 14]), "seans_dk": r.choice([None, 45]), "seans_set": None, "kacinilan": ["hip_thrust"]}}
            del p["bilgi"], p["kaynak"]
        hafta = r.randint(0, 20)
        hiz, dusus, bas = r.choice([-.004, 0, .003, .01]), r.choice([0, 0, .01, .025]), r.randint(3, 12)
        katilim, ara = r.choice([1, .95, .6]), r.choice([None, None, r.randint(3, 12)])
        s = _kayit(p, hafta, lambda h: (1 + hiz) ** h * (1 - dusus) ** max(0, h - bas),
                   atla=lambda h, g: r.random() > katilim or ara is not None and ara <= h < ara + 4)
        for x in s:
            for h in x["hareketler"]:
                ek = r.choice([0, 0, 1, 3])
                h["setler"] = [{"kg": math.floor(k["kg"] * 2 + .5) / 2 if r.random() < .97 else 0, "tekrar": max(1, k["tekrar"] + ek + r.randint(-1, 1))}
                               for k in h["setler"]]
                if hafta > 8 and i % 5 == 0 and x["tarih"] < str(PAZARTESI + timedelta(weeks=6)):
                    h["tekrar"] = "5"
        egilim = {"uyku": r.choice([0, 2]), "stres": r.choice([1, 3]), "yorgunluk": r.choice([1, 3]), "rir": r.choice([0, 1])}
        yon, kilo, hizi = r.choice(["ver", "koru", "al"]), r.uniform(55, 110), r.choice([0, .3, 1.2])
        y = [_yok(h, atlandi=r.random() < .1, haric=r.random() < .07, uyku=egilim["uyku"] + r.randint(0, 1),
                  stres=egilim["stres"] + r.randint(0, 2), yorgunluk=egilim["yorgunluk"] + r.randint(0, 2),
                  rir=egilim["rir"] + r.randint(0, 1), kilo_yon=yon,
                  kilo=round(kilo - hizi * h, 1) if r.random() < .7 else None) for h in range(hafta) if r.random() < .6]
        if hafta and r.random() < .3:
            y.append(_yok(hafta - 1, donem=4, uyku=r.randint(0, 3), yorgunluk=r.randint(1, 5)))
        m = [{"tarih": str(PAZARTESI + timedelta(days=r.randint(0, 7 * hafta + 1))), "neden": "hacim_az", "hareket": None,
              "ozet": r.choice([[], ["x"]])}] if r.random() < .3 else []
        yield p, s, y, m, _bugun(hafta)


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_teshis_tarayicida_ayni(tmp_path):
    vakalar, beklenen, nedenler = list(_rastgele_kayit()), [], set()
    for p, s, y, m, bugun in vakalar:
        ad = p["gunler"][0]["hareketler"][0]["ad"]
        t = [teshis.teshis(p, s, y, m, bugun), teshis.teshis(p, s, y, m, bugun, ad)]
        nedenler |= {x["neden"] for x in t} | {"uyari_" + u["tur"] for u in [teshis.uyari(p, s, y, m, bugun)] if u}
        beklenen.append({"t": t, "o": [teshis.oneri(p, x) for x in t], "u": teshis.uyari(p, s, y, m, bugun),
                         "s": [teshis.yoklama_sor(s, y, bugun), teshis.yoklama_yeter(y, bugun)],
                         "m": [teshis.mudahale_sonuc(x, s, y, bugun) for x in m],
                         "e": [[x["hafta"], round(x["deger"], 9), x["aktif"]] for x in teshis.endeks(s, y, bugun)]})
    # rastgele kayıtlar bütün nedenleri ve iki uyarıyı da dolaşmalı
    assert set(teshis.NEDENLER) - nedenler <= {"kesim_normal", "belirsiz", "guvenlik"}, sorted(set(teshis.NEDENLER) - nedenler)
    assert {"uyari_dusus", "uyari_durma"} <= nedenler
    girdi = tmp_path / "girdi.json"
    girdi.write_text(json.dumps(vakalar, ensure_ascii=False), encoding="utf-8")
    js = _node(_MOTOR + "fs.writeFileSync(process.argv[4],JSON.stringify(v.map(([p,s,y,k,b])=>{const ad=p.gunler[0].hareketler[0].ad,"
               "t=[m.teshis(p,s,y,k,b),m.teshis(p,s,y,k,b,ad)];return {t,o:t.map(x=>m.teshisOneri(p,x)),u:m.teshisUyari(p,s,y,k,b),"
               "s:[m.yoklamaSor(s,y,b),m.yoklamaYeter(y,b)],m:k.map(x=>m.mudahaleSonuc(x,s,y,b)),"
               "e:m.kuvvetEndeksi(s,y,b).map(x=>[x.hafta,x.deger,x.aktif])}})));console.log('1')", girdi, tmp_path / "cikti.json")
    assert js == 1
    for vaka, py, j in zip(vakalar, beklenen, json.loads((tmp_path / "cikti.json").read_text(encoding="utf-8"))):
        e = j.pop("e")
        assert [[a, c] for a, _, c in py["e"]] == [[a, c] for a, _, c in e]
        assert all(abs(x[1] - z[1]) < 1e-8 for x, z in zip(py.pop("e"), e))
        assert json.loads(json.dumps(py, ensure_ascii=False)) == j, vaka


# --- Arayüz: yedek, hafif hafta, yoklama formu ---------------------------------------------------------------------
@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yedek_yoklama_alanlari():
    """Eski yedek (yeni alanlar yok) açılır; yeni alanlar alan alan doğrulanır, bilinmeyen alan atılır, bozuk olan reddedilir."""
    v = {"program": None, "seanslar": [],
         "yoklamalar": [dict(_yok(3, kilo=82.5), kod="<img>"), {"hafta": "2026-12-14", "atlandi": True}],
         "mudahaleler": [{"tarih": "2026-12-20", "neden": "hacim_az", "hareket": "Squat", "ozet": ["Bacak · Squat: 3 → 4 set"], "x": 1}],
         "uyari_gizle": "2026-12-20"}
    bozuk = [("yoklamalar", 0, "uyku", 4), ("yoklamalar", 0, "stres", 0), ("yoklamalar", 0, "kilo_yon", "<b>"), ("yoklamalar", 0, "kilo", "82"),
             ("yoklamalar", 0, "hafta", "dün"), ("yoklamalar", 0, "donem", 2), ("mudahaleler", 0, "neden", "<script>"),
             ("mudahaleler", 0, "ozet", [5]), ("mudahaleler", 0, "hareket", 7)]
    o = _app_fonksiyonlari(["yedekTemizle"], (
        "const [v,bozuk]=JSON.parse(process.argv[4]);const kopya=x=>JSON.parse(JSON.stringify(x));"
        "const dene=x=>{try{yedekTemizle(x);return false}catch(e){return true}};"
        "console.log(JSON.stringify({yeni:yedekTemizle(kopya(v)),eski:yedekTemizle({program:null,seanslar:[]}),"
        "red:bozuk.map(([l,i,a,d])=>{const k=kopya(v);k[l][i][a]=d;return dene(k)}),"
        "liste:dene({...kopya(v),yoklamalar:{}}),gizle:dene({...kopya(v),uyari_gizle:'x'})}))"), json.dumps([v, bozuk]))
    assert o["eski"] == {"program": None, "seanslar": [], "yoklamalar": [], "mudahaleler": []}
    y, m = o["yeni"]["yoklamalar"], o["yeni"]["mudahaleler"][0]
    assert y[0] == _yok(3, kilo=82.5) and y[1]["atlandi"] and y[1]["uyku"] is None and y[1]["donem"] == 1
    assert m == {"tarih": "2026-12-20", "neden": "hacim_az", "hareket": "Squat", "ozet": ["Bacak · Squat: 3 → 4 set"], "kapali": False}
    assert o["yeni"]["uyari_gizle"] == "2026-12-20"
    assert o["red"] == [True] * len(bozuk) and o["liste"] and o["gizle"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_hafif_hafta_ve_yoklama_formu():
    """Bu haftayı hafif hafta yap: hafta 5'e gelir, döngü numarası ve haftanın başladığı gün aynı kalır. Boş form kayıt üretmez."""
    o = _app_fonksiyonlari(["hafifHaftaBaslangic", "yoklamaKaydi"], (
        "const bugun=Date.parse('2026-12-23'),r=[];for(let n=0;n<20;n++){const b=new Date(bugun-(n*7+3)*864e5).toISOString().slice(0,10);"
        "const y=hafifHaftaBaslangic(b,n%5+1),g=(bugun-Date.parse(y))/864e5;r.push([Math.floor(n/5),Math.floor(g/7),g%7])}"
        "console.log(JSON.stringify({r,bos:yoklamaKaydi({},'2026-12-14',1),haric:yoklamaKaydi({haric:true},'2026-12-14',1),"
        "dolu:yoklamaKaydi({uyku:'0',stres:'5',kilo_yon:'ver',kilo:'82,46'},'2026-12-14',4),kilo:yoklamaKaydi({kilo:'5'},'2026-12-14',1)}))"))
    assert all(hafta == dongu * 5 + 4 and gun == 3 for dongu, hafta, gun in o["r"])
    assert o["bos"] is None and o["kilo"] is None and o["haric"]["haric"]
    assert o["dolu"] == {"hafta": "2026-12-14", "donem": 4, "atlandi": False, "haric": False, "uyku": 0, "stres": 5, "yorgunluk": None,
                         "kilo_yon": "ver", "rir": None, "kilo": 82.5}


def test_teshis_arayuz_metinleri():
    kok = Path(__file__).resolve().parent.parent / "docs"
    app, yz = (kok / "app.js").read_text(encoding="utf-8"), (kok / "yz.js").read_text(encoding="utf-8")
    for metin in ("Neden ilerlemiyorum?", "Haftalık yoklama", "Bu haftayı atla", "Şimdi değil", "Bu haftayı hafif hafta yap",
                  "Seçilenleri uygula", "AtaFit'in kararıdır", "tıbbi teşhis değildir"):
        assert metin in app, metin
    # yoklama cevapları yapay zekâya gitmez
    assert not any(a in yz for a in ("yoklama", "mudahale", "atafit_takip"))
    # yeni kaynakların hepsi Bilim sayfasında bir konuda
    gruplar = app[app.index("const BILIM_GRUPLAR"):app.index("const BULGU_KONU")]
    for n in teshis.NEDENLER.values():
        assert all(f'"{k}"' in gruplar for k in n["kaynak"]), n["kaynak"]
