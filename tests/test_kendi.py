"""Kendi programı: kişinin girdiği programın denetimi ve düzeltmesi (atafit/kendi.py, docs/yerel.js)."""
import copy
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from atafit import denetim, program, takip  # noqa: E402


def _satir(ad, set_, tekrar="8-12", dinlenme="2 dk", bolge="x"):
    return {"Bölge": bolge, "Hareket": ad, "Set": set_, "Tekrar": tekrar, "Dinlenme": dinlenme, "Süperset": ""}


def test_kurucu_kancalari():
    iki_squat = {"gunler": [{"gun": "A", "hareketler": [_satir("Squat", 3)]},
                            {"gun": "B", "hareketler": [_satir("Squat", 3)]}], "gun_sayisi": 3}

    def top(p):
        return next(o for o in denetim.denetle(p, 2)["olcutler"] if o["id"] == "toparlanma")

    assert not top(iki_squat)["gecti"] and "squat" in top(iki_squat)["detay"]
    assert top(dict(iki_squat, art_arda=False))["gecti"]
    assert program._komsu_agir([["Squat"], ["Squat"]], 0, "Squat") is True
    assert program._komsu_agir([["Squat"], ["Squat"]], 0, "Squat", art_arda=False) is False

    # aralik: sırtın alt hedefi yükselince mevcut harekete set eklenir
    gunler = [("A", [_satir("Lat pulldown", 2, bolge="sırt")]), ("B", [_satir("Leg press", 2, bolge="bacak")])]
    aralik = {k: (0, 20) for k in denetim.KASLAR}
    aralik["sırt"] = (4, 20)
    program.hacim_dengele(gunler, 2, [], None, False, {}, 2, False, aralik=aralik)
    assert gunler[0][1][0]["Set"] == 4

    # yer_sirasi: yeni hareket yalnız izin verilen güne
    def satir(a, s=None):
        return program._satir(a, 2, "kas_kazanimi", [], s)

    gunler = [("A", [satir("leg_press")]), ("B", [satir("lat")])]
    haftalik, seanslar, _ = program._durum(gunler)
    genis = {k: (0, 40) for k in denetim.KASLAR}
    genis["arka bacak"] = (2, 40)
    assert program._hareket_ekle(gunler, "arka bacak", satir, haftalik, genis, seanslar, False, {},
                                 yer_sirasi=lambda gi, kas: 0 if gi == 1 else None)
    assert [h["Hareket"] for h in gunler[1][1]][-1] == "Yatarak leg curl"
    assert len(gunler[0][1]) == 1

    # supersetler=False: kesmede satır silinse de süperset atanmaz (varsayılanda atanır)
    tek = [("A", [_satir(a, 4, dinlenme="60 sn", bolge="kol") for a in
                  ("Preacher curl", "Skull crusher", "Hammer curl", "Triceps pushdown", "Barbell curl")])]
    varsayilan = copy.deepcopy(tek)
    program.tasma_duzelt(varsayilan, 2, [], {"seans_set": 4}, 2, False, None)
    assert any(h["Süperset"] for h in varsayilan[0][1])
    program.tasma_duzelt(tek, 2, [], {"seans_set": 4}, 2, False, None, supersetler=False)
    assert all(h["Süperset"] == "" for h in tek[0][1]) and sum(h["Set"] for h in tek[0][1]) <= 4
    assert len(tek[0][1]) < 5

    assert takip.aralik_coz("5") == (5, 5) and takip.aralik_coz("8-12") == (8, 12)
    assert takip.aralik_coz("30 dk") is None
    assert "5 tekrar" in takip.ilerleme_oner("Squat", "5", [])["mesaj"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_kurucu_kancalari_tarayicida():
    betik = r"""
const {motor}=require(process.argv[1]);const fs=require('fs');
const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));
const s=(ad,set,b='x',d='2 dk')=>({"Bölge":b,Hareket:ad,Set:set,Tekrar:"8-12",Dinlenme:d,"Süperset":""});
const iki={gunler:[{gun:"A",hareketler:[s("Squat",3)]},{gun:"B",hareketler:[s("Squat",3)]}],gun_sayisi:3};
const top=p=>m._denetle(p,2,[]).olcutler.find(o=>o.id==="toparlanma").gecti;
const o={};
o.top=[top(iki),top({...iki,art_arda:false})];
o.aralik=[m.aralikCoz("5"),m.aralikCoz("8-12"),m.aralikCoz("30 dk")];
o.mesaj=m.ilerlemeOner("Squat","5",[]).mesaj;
console.log(JSON.stringify(o));
"""
    cikti = subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "veri" / "atafit.json")],
                           capture_output=True, text=True, check=True, encoding="utf-8").stdout
    o = json.loads(cikti)
    assert o["top"] == [False, True]
    assert o["aralik"] == [[5, 5], [8, 12], None]
    assert o["mesaj"] == takip.ilerleme_oner("Squat", "5", [])["mesaj"]


# --- Kendi programı: tanıma, bilgiler, çözümleme, denetim ---------------------------------------------------------
from atafit import kendi  # noqa: E402


def _h(ad, s=2, tekrar="8-12", dinlenme="2 dk", **ek):
    return {"ad": ad, "set": s, "tekrar": tekrar, "dinlenme": dinlenme, **ek}


def _ham(*gunler):
    return {"gunler": [{"gun": g, "hareketler": l} for g, l in gunler]}


def _bilgi(**k):
    return kendi.bilgi_duzenle({"seviye": 2, "hedef": "kas_kazanimi", "seans": 4, **k})


def _olcut(d, i):
    return next(o for o in d["olcutler"] if o["id"] == i)


BES = [_h("Squat", 5, "5", "3-5 dk"), _h("Bench press", 5, "5", "3-5 dk"), _h("Barbell row", 5, "5", "3-5 dk")]
AB = _ham(("A", [_h("Squat", 3, "5", "3-5 dk"), _h("Bench press", 3, "5", "3-5 dk"), _h("Barbell row", 3)]),
          ("B", [_h("Deadlift", 3, "5", "3-5 dk"), _h("Military press (ayakta barbell)", 3), _h("Lat pulldown", 3)]))


def test_kendi_tanima_ve_bilgi():
    assert kendi.hareket_tani("  lat   PULLDOWN ") == "Lat pulldown"
    assert kendi.hareket_tani("Pull-up") == "Barfiks (chin-up)"
    assert kendi.hareket_tani("Cable crossover") == "Fly (makine veya kablo)"
    assert kendi.hareket_tani("Shrug") is None
    assert all(v in denetim.KAS_KATKI for v in kendi.ES_AD.values())
    assert [kendi.seviye_bul(x) for x in (0.5, 2, 3)] == [1, 2, 3]
    assert kendi.bolge_bul("Deadlift") == "sırt" and kendi.bolge_bul("Fly (makine veya kablo)") == "göğüs"
    with pytest.raises(ValueError, match="2-6"):
        kendi.bilgi_duzenle({"deneyim": 2, "seans": 7})
    b = kendi.bilgi_duzenle({"deneyim": 2, "seans": 2, "seans_dk": 80, "oncelik": ["kol", "omuz"]})
    assert b["seviye"] == 2 and b["seans_dk"] is None and b["oncelik"] == ["kol"]


def test_kendi_cozumle_ve_denetim():
    ham = _ham(("Üst", [_h("Pull-up", 3), _h("Bench press", 3), _h("Shrug", 3)]),
               ("Alt", [_h("Squat", 3), _h("Yatarak leg curl", 3)]))
    p = kendi.cozumle(ham, _bilgi())
    assert p["bilinmeyen"] == ["Shrug"] and p["art_arda"] is True
    pu = p["gunler"][0]["hareketler"][0]
    assert (pu["Hareket"], pu["Ad"], pu["_kilit"], pu["Bölge"]) == ("Barfiks (chin-up)", "Pull-up", True, "sırt")
    sh = p["gunler"][0]["hareketler"][2]
    assert sh["_bilinmeyen"] and sh["Bölge"] == "" and denetim.seans_seti(p["gunler"][0]["hareketler"]) == 9
    assert kendi.disari(p)[0]["hareketler"][0]["ad"] == "Pull-up"
    # 3 gün 5x5 tüm vücut: haftada 3 antrenmanda art arda seans yok, toparlanma geçer; 4 günde geçmez
    uc = kendi.cozumle(_ham(*[(f"{i}. gün", BES) for i in (1, 2, 3)]), _bilgi(seans=3, hedef="kuvvet"))
    assert _olcut(kendi.denetle(uc, _bilgi(seans=3)), "toparlanma")["gecti"]
    dort = kendi.cozumle(_ham(*[(f"{i}. gün", BES) for i in (1, 2, 3, 4)]), _bilgi(seans=4))
    assert not _olcut(kendi.denetle(dort, _bilgi(seans=4)), "toparlanma")["gecti"]
    # A/B dönüşümü haftada 3: deadlift 1,5 kez, not çıkar
    d = kendi.denetle(kendi.cozumle(AB, _bilgi(seans=3)), _bilgi(seans=3))
    assert not _olcut(d, "toparlanma")["gecti"] and any("iki haftada bir" in n for n in d["notlar"])
    assert any("5 haftalık" in n for n in d["notlar"])
    # benzer seçilen tanınmayan hareket: adı kalır, o hareket gibi sayılır
    b = kendi.cozumle(_ham(("A", [_h("Kendi makinem", 3, benzer="Lat pulldown")])), _bilgi(seans=2))
    r = b["gunler"][0]["hareketler"][0]
    assert (r["Ad"], r["Hareket"], r["benzer"], r["_kilit"]) == ("Kendi makinem", "Lat pulldown", "Lat pulldown", True)
    assert b["bilinmeyen"] == [] and kendi.disari(b)[0]["hareketler"][0]["benzer"] == "Lat pulldown"
    for bozuk, metin in ((_ham(("A", [_h("Squat", 0)])), "set 1-10"), (_ham(*[(str(i), BES) for i in range(8)]), "7 gün"),
                         (_ham(("A", [_h("Squat", 3, "abc")])), "8-12"), (_ham(("A", [_h("Squat", 3, "8-12", "10 dk")])), "listeden"),
                         (_ham(("A", [])), "en az bir hareket"), ({"gunler": []}, "En az bir gün"),
                         (_ham(("A", [_h("", 3)])), "adı boş")):
        with pytest.raises(ValueError, match=metin):
            kendi.cozumle(bozuk, _bilgi())


# --- Kendi programı: düzeltme ve seçilenleri uygulama ---------------------------------------------------------------
BRO = _ham(("Göğüs", [_h(a, 4) for a in ("Bench press", "Incline bench press", "Incline dumbbell press",
                                          "Pec deck (makinede fly)", "Dumbbell fly")]),
           ("Sırt", [_h(a, 4) for a in ("Lat pulldown", "Barbell row", "Close grip lat pulldown", "Oturarak kablo row")]),
           ("Omuz", [_h(a, 4) for a in ("Smith machine shoulder press", "Lateral raise", "Ters pec deck (arka omuz)")]),
           ("Kol", [_h(a, 4, dinlenme="90 sn") for a in ("Preacher curl", "Hammer curl", "Skull crusher", "Triceps pushdown")]),
           ("Bacak", [_h("Squat", 4), _h("Leg press", 4), _h("Romanian deadlift", 3), _h("Oturarak leg curl", 3),
                      _h("Leg extension", 3, dinlenme="90 sn"), _h("Ayakta calf raise", 4, dinlenme="60 sn")]))


def _duzelt(ham, **b):
    bilgi = _bilgi(**b)
    return kendi.duzelt(kendi.cozumle(ham, bilgi), bilgi), bilgi


def _gecen(d):
    return {o["id"] for o in d["olcutler"] if o["gecti"]}


def _kaynakli(d):
    return all(g["kaynak"] for g in d["gerekce"] if g["olcut"] != "sure")


def test_kendi_duzeltme_ornekleri():
    # bro split: göğüs günü 20 set; seansta 11 kalır, fazlası başka güne geçer, haftalık hacim korunur
    s, _ = _duzelt(BRO, seviye=3, seans=5, seans_set=26)
    assert not _olcut(s["once"], "seans_hacmi")["gecti"] and _olcut(s["sonra"], "seans_hacmi")["gecti"]
    assert s["sonra"]["hacim"]["göğüs"] >= 15 and s["sonra"]["tamam"]
    assert any(d["tur"] == "ekle" and d["gun"] != 0
               and denetim.KAS_KATKI[kendi.hareket_tani(d["hareket"])][1].get("göğüs", 0) >= 1
               for d in s["degisiklikler"])
    assert all(d["gerekce"] for d in s["degisiklikler"]) and all(_kaynakli(d) for d in s["degisiklikler"])
    # 3 gün 5x5 tüm vücut: hareketler değişmez
    s, _ = _duzelt(_ham(*[(f"{i}. gün", BES) for i in (1, 2, 3)]), seans=3, hedef="kuvvet")
    assert not any(d["tur"] == "degistir" for d in s["degisiklikler"])
    # Üst/Alt 4 gün: uzun pozisyon hareketi yok, yatarak leg curl oturarağa döner
    ust_alt = _ham(("Üst 1", [_h("Bench press", 3), _h("Barbell row", 3)]),
                   ("Alt 1", [_h("Squat", 3), _h("Yatarak leg curl", 3)]),
                   ("Üst 2", [_h("Military press (ayakta barbell)", 3), _h("Lat pulldown", 3)]),
                   ("Alt 2", [_h("Hip thrust", 3), _h("Leg press", 3)]))
    s, _ = _duzelt(ust_alt, seans=4)
    d = next(d for d in s["degisiklikler"] if d["tur"] == "degistir")
    assert (d["eski"], d["yeni"]) == ("Yatarak leg curl", "Oturarak leg curl")
    assert [g["olcut"] for g in d["gerekce"]] == ["uzun_pozisyon"] and _kaynakli(d)
    # A/B haftada 3: tek günlük deadlift değişmez, toparlanma düzeltilemez (not)
    s, _ = _duzelt(AB, seans=3)
    assert not any(d["hareket"] == "Deadlift" for d in s["degisiklikler"]) and "toparlanma" in s["duzeltilemedi"]
    # 6 günlük PPL'de dips kalır
    s, _ = _duzelt(_ham(("İtiş", [_h("Bench press", 3), _h("Paralel bar dips", 3)]), ("Çekiş", [_h("Lat pulldown", 3)]),
                        ("Bacak", [_h("Leg press", 3)])), seans=6)
    assert not any(d["hareket"] == "Paralel bar dips" and d["tur"] in ("cikar", "degistir") for d in s["degisiklikler"])
    # yeni başlayan 5 gün: düzeltilemez, not
    s, _ = _duzelt(_ham(*[(f"{i}. gün", [_h("Leg press", 3), _h("Makinede göğüs press", 3)]) for i in range(1, 6)]),
                   seviye=1, seans=5)
    assert "baslangic" in s["duzeltilemedi"] and any("en çok 3" in n for n in s["sonra"]["notlar"])
    # dinlenme: çok eklemlide 60 sn → 2 dk
    s, _ = _duzelt(_ham(("A", [_h("Bench press", 3, dinlenme="60 sn")])), seans=2)
    d = next(d for d in s["degisiklikler"] if d["tur"] == "dinlenme")
    assert (d["eski"], d["yeni"]) == ("60 sn", "2 dk") and d["gerekce"][0]["olcut"] == "dinlenme"
    # komşu günlerde ağır squat: gün sırası değişir
    s, _ = _duzelt(_ham(("A", [_h("Squat", 3)]), ("B", [_h("Squat", 3)]), ("C", [_h("Bench press", 3)]),
                        ("D", [_h("Lat pulldown", 3)])), seans=4)
    g = next(d for d in s["degisiklikler"] if d["tur"] == "gun_sirasi")
    assert g["sira"][0] == 0 and g["gerekce"][0]["olcut"] == "toparlanma"
    assert not any(t == "toparlanma" for t in s["duzeltilemedi"])


def test_ayni_ad_iki_satir():
    bilgi = _bilgi(seans=2)
    p = kendi.cozumle(_ham(("A", [_h("Lat pulldown", 2), _h("Lat pulldown", 3)]), ("B", [_h("Leg press", 2)])), bilgi)
    kopya = copy.deepcopy(p)
    s = kendi.duzelt(p, bilgi)
    assert p == kopya                                   # girdi değişmez
    assert [h["_id"] for h in p["gunler"][0]["hareketler"]] == ["0.0", "0.1"]
    satirlar = [d["satir"] for d in s["degisiklikler"] if d["tur"] == "set"]
    assert len(satirlar) == len(set(satirlar))
    hepsi = kendi.uygula(p, s["degisiklikler"], [d["id"] for d in s["degisiklikler"]])
    assert kendi.disari(hepsi) == kendi.disari(s["program"])


def test_taninmayan_program():
    s, _ = _duzelt(_ham(("A", [_h("Shrug", 3), _h("Kendi makinem", 3)])), seans=2)
    assert s["degisiklikler"] == [] and s["once"]["bilinmeyen"] == ["Kendi makinem", "Shrug"]


def test_kismi_kabul_yerlesimi():
    p = kendi.cozumle(_ham(("A", [_h("Lat pulldown"), _h("Preacher curl"), _h("Barbell row")])), _bilgi(seans=2))
    yeni = dict(program._satir("hammer", 2, "kas_kazanimi", []), Ad="Hammer curl", _id="y1")
    ds = [{"id": "d1", "tur": "cikar", "gun": 0, "satir": "0.1"},
          {"id": "d2", "tur": "ekle", "gun": 0, "satir": "y1", "onceki": "0.2", "yeni": yeni, "anahtar": "hammer"},
          {"id": "d3", "tur": "sira", "gun": 0, "sira": ["0.2", "y1", "0.0"]}]

    def ad(q):
        return [h["_id"] for h in q["gunler"][0]["hareketler"]]

    assert ad(kendi.uygula(p, ds, ["d2", "d3"])) == ["0.2", "y1", "0.0", "0.1"]
    assert ad(kendi.uygula(p, ds, ["d2"])) == ["0.0", "0.1", "0.2", "y1"]
    assert ad(kendi.uygula(p, ds, ["d1", "d2", "d3"])) == ["0.2", "y1", "0.0"]
    assert ad(kendi.uygula(p, ds, [])) == ["0.0", "0.1", "0.2"]


def _rastgele(n=300, tohum=2026):
    r = random.Random(tohum)
    adlar = sorted(denetim.KAS_KATKI) + ["Pull-up", "Cable crossover", "Shrug", "Face pull"]
    for _ in range(n):
        gun = r.randint(1, 7)
        bilgi = {"seviye": r.randint(1, 3), "hedef": r.choice(["kas_kazanimi", "kuvvet", "yag_yakma", "genel_saglik"]),
                 "seans": r.randint(max(2, min(gun, 6) - 2), 6), "oncelik": r.sample(program.BOLGELER, r.randint(0, 2)),
                 "seans_dk": r.choice([None, 45, 60, 90, 120]), "seans_set": r.choice([None, 12, 20, 26]),
                 "kacinilan": r.sample(sorted(k for k in program.HAREKETLER if k != "kardiyo"), r.randint(0, 3))}
        ham = _ham(*[(f"{i + 1}. gün", [_h(r.choice(adlar), r.randint(1, 6),
                                           r.choice(["5", "8-12", "6-8", "12", "tükenişe kadar"]),
                                           r.choice(kendi.DINLENME_SECENEKLERI)) for _ in range(r.randint(1, 9))])
                     for i in range(gun)])
        yield ham, bilgi


def test_kendi_duzeltme_degismezleri():
    for ham, b in _rastgele():
        bilgi = kendi.bilgi_duzenle(b)
        p = kendi.cozumle(ham, bilgi)
        s = kendi.duzelt(p, bilgi)
        assert _gecen(s["once"]) <= _gecen(s["sonra"]), (ham, bilgi)
        hepsi = kendi.uygula(p, s["degisiklikler"], [d["id"] for d in s["degisiklikler"]])
        assert kendi.disari(hepsi) == kendi.disari(s["program"]), (ham, bilgi)

        def bilinmeyen(q):
            return sorted((h for g in q["gunler"] for h in g["hareketler"] if h.get("_bilinmeyen")),
                          key=lambda h: h["_id"])

        assert bilinmeyen(p) == bilinmeyen(s["program"])
        assert all(h["Süperset"] == "" for g in s["program"]["gunler"] for h in g["hareketler"])
        assert all(d["anahtar"] not in bilgi["kacinilan"] for d in s["degisiklikler"] if d["tur"] == "ekle")
        assert all(d["gerekce"] for d in s["degisiklikler"])
        kimlik = [h["_id"] for g in s["program"]["gunler"] for h in g["hareketler"]]
        assert len(kimlik) == len(set(kimlik))
        # hiçbir değişiklik seçilmezse program aynı kalır
        assert kendi.disari(kendi.uygula(p, s["degisiklikler"], [])) == kendi.disari(p)


def _node(betik, *yollar):
    return json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"),
                                      str(KOK / "docs" / "veri" / "atafit.json"), *map(str, yollar)],
                                     capture_output=True, text=True, check=True, encoding="utf-8").stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_kendi_tarayici_python_ile_ayni(tmp_path):
    vakalar = list(_rastgele(300)) + [(BRO, {"seviye": 3, "seans": 5}), (AB, {"seviye": 2, "seans": 3})]
    beklenen = []
    for ham, b in vakalar:
        bilgi = kendi.bilgi_duzenle(b)
        p = kendi.cozumle(ham, bilgi)
        s = kendi.duzelt(p, bilgi)
        beklenen.append({"bilgi": bilgi, "p": p, "d": kendi.denetle(p, bilgi), "s": s,
                         "u": kendi.uygula(p, s["degisiklikler"], [d["id"] for d in s["degisiklikler"]][::2])})
    girdi = tmp_path / "girdi.json"
    girdi.write_text(json.dumps([[h, b] for h, b in vakalar], ensure_ascii=False), encoding="utf-8")
    betik = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
             "const v=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));"
             "console.log(JSON.stringify(v.map(([h,b])=>{const bilgi=m.kendiBilgi(b),p=m.kendiCozumle(h,bilgi),"
             "s=m.kendiDuzelt(p,bilgi);return {bilgi,p,d:m.kendiDenetle(p,bilgi),s,"
             "u:m.kendiUygula(p,s.degisiklikler,s.degisiklikler.map(d=>d.id).filter((_,i)=>i%2===0))}})))")
    js = _node(betik, girdi)
    for (ham, b), py, j in zip(vakalar, beklenen, js):
        assert json.loads(json.dumps(py, ensure_ascii=False)) == j, (ham, b)
    # hata metinleri aynı
    bozuklar = [[{"gunler": []}, {"seans": 2}], [_ham(("A", [_h("Squat", 0)])), {"seans": 2}],
                [_ham(*[(str(i), BES) for i in range(8)]), {"seans": 2}], [_ham(("A", [_h("Squat", 3, "abc")])), {"seans": 2}],
                [_ham(("A", [_h("Squat", 3, "8-12", "10 dk")])), {"seans": 2}], [_ham(("A", [])), {"seans": 2}],
                [_ham(("A", [_h("", 3)])), {"seans": 2}], [_ham(("A", BES)), {"seans": 7}],
                [_ham(("A", [_h("Squat", 3)] * 21)), {"seans": 2}]]
    py_hata = []
    for ham, b in bozuklar:
        with pytest.raises(ValueError) as e:
            kendi.cozumle(ham, kendi.bilgi_duzenle(b))
        py_hata.append(str(e.value))
    girdi.write_text(json.dumps(bozuklar, ensure_ascii=False), encoding="utf-8")
    betik_hata = ("const {motor}=require(process.argv[1]);const fs=require('fs');"
                  "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
                  "console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3],'utf8')).map(([h,b])=>"
                  "{try{m.kendiCozumle(h,m.kendiBilgi(b));return null}catch(e){return e.message}})))")
    assert _node(betik_hata, girdi) == py_hata
    # seçenekler: arayüzün listeleri paketten
    sec = _node("const {motor}=require(process.argv[1]);const fs=require('fs');"
                "console.log(JSON.stringify(motor(JSON.parse(fs.readFileSync(process.argv[2]))).kendiSecenekler()))")
    assert sec["hareketler"] == sorted(denetim.KAS_KATKI) and sec["dinlenme"] == kendi.DINLENME_SECENEKLERI
    assert sec["seans"] == [2, 6] and sec["gun_ust"] == 7 and sec["hareket_ust"] == 20
    assert {h["anahtar"] for h in sec["hedefler"]} == set(program.HEDEF_AYAR)


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_yedek_kendi_programi(tmp_path):
    """app.js'teki yedekTemizle'yi node'da çalıştırır (DOM kullanmıyor)."""
    betik = ("const fs=require('fs');const {motor}=require(process.argv[1]);"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
             "const src=fs.readFileSync(process.argv[3],'utf8');"
             "eval(src.match(/function yedekTemizle\\(v\\) \\{[\\s\\S]*?\\r?\\n\\}\\r?\\n/)[0]);"
             "const bilgi=m.kendiBilgi({deneyim:2,seans:2}),p=m.kendiCozumle(JSON.parse(process.argv[4]),bilgi);"
             "const tp=m.kendiTakipProgrami(m.kendiDisari(p),bilgi,'2026-12-22');"
             "const v={program:tp,seanslar:[{tarih:'2026-12-01',gun:2,hareketler:[{ad:'Squat',setler:[{kg:80,tekrar:5}]}]}]};"
             "const sonuc={ok:yedekTemizle(JSON.parse(JSON.stringify(v))),esle:m.gunEsle(v.seanslar,{0:0}),hatalar:[]};"
             "for(const boz of [x=>{x.program.gunler[0].hareketler[0].set=0},x=>{x.program.gunler=Array(50).fill(x.program.gunler[0])},"
             "x=>{x.program.kaynak='baska'},x=>{x.program.bilgi.seans_dk='çok'}]){const k=JSON.parse(JSON.stringify(v));boz(k);"
             "try{yedekTemizle(k);sonuc.hatalar.push(false)}catch(e){sonuc.hatalar.push(true)}}"
             "console.log(JSON.stringify(sonuc))")
    ham = json.dumps(_ham(("Üst", [_h("Pull-up", 3, benzer=None)]), ("Alt", [_h("Squat", 3, "5")])), ensure_ascii=False)
    o = json.loads(subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "veri" / "atafit.json"),
                                   str(KOK / "docs" / "app.js"), ham], capture_output=True, text=True, check=True,
                                  encoding="utf-8").stdout)
    assert o["ok"]["program"]["kaynak"] == "kendi" and o["ok"]["program"]["profil"] is None
    assert o["ok"]["program"]["bilgi"]["deneyim"] == 2 and o["ok"]["program"]["hedef"] == "Kas kazanımı"
    assert [h["ad"] for g in o["ok"]["program"]["gunler"] for h in g["hareketler"]] == ["Pull-up", "Squat"]
    assert o["ok"]["seanslar"][0]["gun"] == 2          # program 2 günlük, eski seans 3. güne ait: yedek yine yüklenir
    assert o["esle"][0]["gun"] == 9 and o["hatalar"] == [True, True, True, True]
    app = (KOK / "docs" / "app.js").read_text(encoding="utf-8")
    assert 'p.kaynak === "kendi"' in app


def test_kendi_arayuz_metinleri():
    app = (KOK / "docs" / "app.js").read_text(encoding="utf-8")
    for metin in ("Kendi programımı gir", "Programımı düzenle", "Bunu yapamıyorum", "Bu programla takibe başla",
                  "Şuna benzer", "seçtiklerinle", "atafit_kendi_taslak_v1"):
        assert metin in app, metin
    assert app.count('class="yardim"') >= 4             # editörün dört "?" düğmesi (sihirbazınkiler index.html'de)
    # editörün seçim düğmeleri sihirbazın belge genelindeki seçicilerine karışmamalı (profilTopla .bolge ve [data-kacin] okur)
    assert 'class="kendi-bolge"' in app and "data-kacinma=" in app


def _iki_gun_17_set():
    return _ham(("A", [_h("Squat", 4), _h("Bench press", 4), _h("Barbell row", 3), _h("Military press (ayakta barbell)", 3),
                       _h("Lat pulldown", 3)]),
                ("B", [_h("Leg press", 4), _h("Incline bench press", 4), _h("Oturarak kablo row", 3),
                       _h("Lateral raise", 3, "12-15", "60 sn"), _h("Triceps pushdown", 3, "10-15", "60 sn")]))


def test_eklemeye_yer_acan_set_kesintisi_sure_gerekceli():
    """Uzun pozisyon / temel kalıp eklemesi seansı sınırın üstüne taşırınca kesilen setin gerekçesi seans sınırıdır;
    eklenen hareketin kaynağı (Maeo 2021 vb.) kesilen sete yazılmaz."""
    b = kendi.bilgi_duzenle({"deneyim": 2, "seans": 2})
    s = kendi.duzelt(kendi.cozumle(_iki_gun_17_set(), b), b)
    assert {"uzun_pozisyon", "temel"} <= {g["olcut"] for d in s["degisiklikler"] if d["tur"] == "ekle"
                                          for g in d["gerekce"]}
    for d in s["degisiklikler"]:
        if d["tur"] in ("set", "cikar"):
            olcutler = [g["olcut"] for g in d["gerekce"]]
            assert "uzun_pozisyon" not in olcutler and "temel" not in olcutler, (d["hareket"], olcutler)
    kesilen = {d["hareket"]: [g["olcut"] for g in d["gerekce"]] for d in s["degisiklikler"] if d["tur"] == "set"}
    assert kesilen["Bench press"] == ["sure"] and kesilen["Incline bench press"] == ["sure"]


def _app_fonksiyonlari(adlar, govde, *arg):
    """app.js'ten DOM kullanmayan fonksiyonları node'da çalıştırır; govde sonucu console.log'a JSON yazar."""
    al = "".join(f"eval(src.match(/function {a}\\([^)]*\\) \\{{[\\s\\S]*?\\r?\\n\\}}\\r?\\n/)[0]);" for a in adlar)
    betik = ("const fs=require('fs');const {motor}=require(process.argv[1]);"
             "const m=motor(JSON.parse(fs.readFileSync(process.argv[2])));"
             "const src=fs.readFileSync(process.argv[3],'utf8');" + al + govde)
    r = subprocess.run(["node", "-e", betik, str(KOK / "docs" / "yerel.js"), str(KOK / "docs" / "veri" / "atafit.json"),
                        str(KOK / "docs" / "app.js"), *arg], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_secim_anahtarlari_satir_satir_ve_yenilemede_kalir():
    """Aynı adlı iki satırın aynı değişikliği ayrı seçilir; uzun sıra anahtarı taslakta kesilmez; eklemenin seçimi
    set sayısı değişince de kalır (tür + gün + hareket)."""
    ham = json.dumps(_ham(("Sırt", [_h("Lat pulldown", 3, dinlenme="60 sn"), _h("Barbell row", 3), _h("Face pull", 3),
                                    _h("Lat pulldown", 3, dinlenme="60 sn"), _h("Squat", 3), _h("Leg press", 3)]),
                          ("Bacak", [_h("Leg extension", 3), _h("Squat", 4, "5"), _h("Hip thrust", 3)])), ensure_ascii=False)
    # İtiş gününde izole hareketler başta: sıra değişikliği (eski anahtarda bütün ad listesi, 200 karakteri aşıyordu)
    ham_sira = json.dumps(_ham(("İtiş", [_h("Lateral raise", 3, "12-15", "60 sn"), _h("Triceps pushdown", 3, "10-15", "60 sn"),
                                         _h("Bench press", 3), _h("Incline dumbbell press", 3),
                                         _h("Smith machine shoulder press", 3), _h("Pec deck (makinede fly)", 3, "12-15", "60 sn")]),
                               ("Çekiş", [_h("Lat pulldown", 3), _h("Oturarak kablo row", 3)]),
                               ("Bacak", [_h("Leg press", 3), _h("Romanian deadlift", 3), _h("Oturarak leg curl", 3),
                                          _h("Ayakta calf raise", 3, "12-15", "60 sn")])), ensure_ascii=False)
    govde = ("const bilgi=m.kendiBilgi({deneyim:2,seans:2}),p=m.kendiCozumle(JSON.parse(process.argv[4]),bilgi);"
             "const ds=m.kendiDuzelt(p,bilgi).degisiklikler,a=kendiAnahtarlar(ds);"
             "const lat=ds.map((d,i)=>[d,a[i]]).filter(([d])=>d.tur==='dinlenme'&&d.hareket==='Lat pulldown');"
             "const sec=kendiSecimleriKoru([lat[1][1]],ds);"
             "const b3=m.kendiBilgi({deneyim:2,seans:3}),ds3=m.kendiDuzelt(m.kendiCozumle(JSON.parse(process.argv[5]),b3),b3).degisiklikler;"
             "const a3=kendiAnahtarlar(ds3),sira=ds3.map((d,i)=>[d,a3[i]]).filter(([d])=>d.tur==='sira').map(x=>x[1]);"
             "const sec3=kendiSecimleriKoru(kendiDuzgun({gunler:[],bilgi:{},kapali:sira}).kapali,ds3);"
             "const t=kendiDuzgun({gunler:[],bilgi:{},kapali:sira});"
             "const ek=e=>kendiAnahtarlar([{id:'d1',tur:'ekle',gun:0,gun_ad:'A',hareket:'Lateral raise',eski:null,"
             "yeni:{Hareket:'Lateral raise',Set:e}}])[0];"
             "console.log(JSON.stringify({n:ds.length,tek:new Set(a).size,lat:lat.map(x=>x[0].id),"
             "sec:lat.map(x=>sec.has(x[0].id)),sira,kalan:t.kapali,sira_secili:ds3.filter(d=>d.tur==='sira').map(d=>sec3.has(d.id)),"
             "ek:[ek(3),ek(2)]}))")
    o = _app_fonksiyonlari(["kendiAnahtarlar", "kendiSecimleriKoru", "kendiDuzgun"], govde, ham, ham_sira)
    assert len(o["lat"]) == 2 and o["tek"] == o["n"]
    assert o["sec"] == [True, False]
    assert o["sira"] and o["kalan"] == o["sira"] and o["sira_secili"] == [False] * len(o["sira"])
    assert o["ek"][0] == o["ek"][1]


def test_tek_gunluk_program_haftada_4_ve_ustu_art_arda_sayilir():
    """Tek günlük döngü haftada 4+ kez yapılınca gün kendisiyle komşu (son gün ilk günle komşu kuralı): aynı ağır
    kalıplar art arda yüklenir. Haftada 3'te seanslar arasında dinlenme var. Site programı (art_arda verilmez) aynı kalır."""
    ham = _ham(("Tüm vücut", [_h("Squat", 5, "5"), _h("Bench press", 5, "5"), _h("Romanian deadlift", 3)]))
    sonuc = {}
    for seans in (3, 5):
        b = kendi.bilgi_duzenle({"deneyim": 2, "seans": seans})
        d = kendi.denetle(kendi.cozumle(ham, b), b)
        sonuc[seans] = next(o for o in d["olcutler"] if o["id"] == "toparlanma")
    assert sonuc[3]["gecti"] and not sonuc[5]["gecti"]
    assert "squat" in sonuc[5]["detay"] and "Tüm vücut" in sonuc[5]["detay"]
    assert denetim._toparlanma(kendi.cozumle(ham, kendi.bilgi_duzenle({"deneyim": 2, "seans": 5}))["gunler"], 5)[0]


def test_programimi_duzenle_takip_saatini_korur():
    """Programımı düzenle'de başlangıç tarihi ve döngü kalır (hafif hafta kaymaz); deneyim başlangıçtaki hâliyle
    saklanır, ilerleme yuvarlanıp kaybolmaz. Yeni girilen programda takip bugünden başlar."""
    ham = json.dumps(_ham(("Üst", [_h("Bench press", 3), _h("Lat pulldown", 3)]),
                          ("Alt", [_h("Squat", 3, "5"), _h("Oturarak leg curl", 3)])), ensure_ascii=False)
    govde = ("const ham=JSON.parse(process.argv[4]),b0=m.kendiBilgi({deneyim:0.5,seans:3});"
             "const eski=m.kendiTakipProgrami(m.kendiDisari(m.kendiCozumle(ham,b0)),b0,'2026-11-01');eski.dongu=2;"
             "const seanslar=[];for(let i=0;i<9;i++)seanslar.push({tarih:`2026-11-${String(2+i*2).padStart(2,'0')}`,gun:i%2,hareketler:[]});"
             "const v={program:eski,seanslar};"
             "const al=(dy,kaynak)=>{const b=m.kendiBilgi({deneyim:Number(dy),seans:3}),uyg=m.kendiCozumle(ham,b);"
             "const t={kaynak,bilgi:{deneyim:dy,seviye_yil:'0.6'},gunler:[{kaynak:0},{kaynak:1}]};"
             "const r=kendiTakipHazirla(m,JSON.parse(JSON.stringify(v)),t,b,uyg,'2026-11-22');"
             "return {baslangic:r.program.baslangic,dongu:r.program.dongu,deneyim:r.program.bilgi.deneyim,gun:r.seanslar.map(s=>s.gun)}};"
             "console.log(JSON.stringify({ilerleme:kendiIlerleme(m,v,'2026-11-22'),ayni:al('0.6','takip'),"
             "degisti:al('2','takip'),yeni:al('0.6',null)}))")
    o = _app_fonksiyonlari(["kendiIlerleme", "kendiTakipHazirla"], govde, ham)
    assert o["ilerleme"] == pytest.approx(3 / 52)
    assert o["ayni"] == {"baslangic": "2026-11-01", "dongu": 2, "deneyim": 0.5, "gun": [0, 1] * 4 + [0]}
    assert o["degisti"]["baslangic"] == "2026-11-01" and o["degisti"]["deneyim"] == pytest.approx(2 - 3 / 52)
    assert o["yeni"]["baslangic"] == "2026-11-22" and o["yeni"]["dongu"] == 1 and o["yeni"]["deneyim"] == 0.6
    assert set(o["yeni"]["gun"]) == {9}


def test_eklenen_hareket_kasin_gunune_ust_gunune_bacak_girmez():
    """Hip thrust yapamayan Üst/Alt programında kalça açığı Alt günlerinde kapanır; kası (ya da komşu kası) çalıştıran
    gün varken alakasız güne (Üst'e Bulgarian split squat) hareket eklenmez."""
    ham = _ham(("Üst 1", [_h("Bench press", 3), _h("Barbell row", 3)]), ("Alt 1", [_h("Squat", 3), _h("Yatarak leg curl", 3)]),
               ("Üst 2", [_h("Military press (ayakta barbell)", 3), _h("Lat pulldown", 3)]),
               ("Alt 2", [_h("Romanian deadlift", 3), _h("Leg press", 3)]))
    b = kendi.bilgi_duzenle({"deneyim": 2, "seans": 4, "kacinilan": ["hip_thrust"]})
    s = kendi.duzelt(kendi.cozumle(ham, b), b)
    bacak = {"ön bacak", "arka bacak", "kalça"}
    for g in s["program"]["gunler"]:
        if g["gun"].startswith("Üst"):
            eklenen = [h["Hareket"] for h in g["hareketler"] if not h["_id"][0].isdigit()]
            assert not [a for a in eklenen if set(denetim.KAS_KATKI[a][1]) & bacak], (g["gun"], eklenen)
    assert _gecen(s["once"]) <= _gecen(s["sonra"])


def test_turkce_buyuk_noktali_i_tanınır():
    """Türkçe klavye baştaki i'yi İ yapar ("İncline bench press"); büyük harfle "BARFİKS" de tanınır, iki motorda aynı."""
    adlar = ["İncline bench press", "BARFİKS", "İNCLİNE DUMBBELL PRESS", "incline bench press"]
    beklenen = ["Incline bench press", "Barfiks (chin-up)", "Incline dumbbell press", "Incline bench press"]
    assert [kendi.hareket_tani(a) for a in adlar] == beklenen
    o = _app_fonksiyonlari([], "console.log(JSON.stringify(JSON.parse(process.argv[4]).map(a=>m.kendiTani(a))))",
                           json.dumps(adlar, ensure_ascii=False))
    assert o == beklenen
