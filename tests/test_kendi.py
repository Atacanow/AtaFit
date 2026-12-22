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

