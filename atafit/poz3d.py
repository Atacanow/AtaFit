"""Hareketlerin 3B pozları: gerçek oranlı insan modeli (docs/3d/insan.glb, CC0) için başlangıç ve bitiş pozları.

Tarayıcı (docs/hareket3d.js) iki poz arasında oynatır; iskeleti docs/poz3d.js kurar. tests/poz3d_kontrol.mjs aynı
çözücüyle her pozu kurar ve test_atafit.py fiziksel kuralları denetler: ayak tabanı yerde, eklemler doğal sınırda,
deadlift ve squat'ta bar orta ayağın üstünde, eller barda.

Birimler metre ve derecedir. Figür +z'ye (ileri) bakar, y yukarıdır, +x figürün solu. Model ayakta dururken
ayak bileği y=0,098, kalça eklemi 0,94, omuz 1,45; uyluk 0,407 m, kaval 0,433 m, üst kol 0,297 m, ön kol 0,28 m.
Açılar (θ) aşağıdan ileriye ölçülür: 0 aşağı, 90 ileri, 180 yukarı, -90 geri. Alan adları docs/poz3d.js başında.
"""


def _birles(a, b):
    """b'deki değerler a'nın üstüne yazılır; iç içe sözlükler alan alan birleşir."""
    o = dict(a)
    for k, v in b.items():
        o[k] = _birles(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return o


def _p(bas, bit, ekipman=(), kok=None, gorunus="capraz", uzaklik=3.6, ara=()):
    """ara: [(u, poz alanları)] ara duraklar; her biri başlangıç pozunun üstüne yazılır."""
    d = dict(baslangic=bas, bitis=_birles(bas, bit), ekipman=[dict(e) for e in ekipman], gorunus=gorunus, uzaklik=uzaklik)
    if ara:
        d["ara"] = [dict(u=u, poz=_birles(bas, p)) for u, p in ara]
    if kok:
        d["kok"] = kok
    return d


def _pelvis(x, y, z):
    return dict(tur="kemik", kemik="pelvis", hedef=[x, y, z])


HALTER = dict(tur="halter")
EZ = dict(tur="ez")
DAMBIL = dict(tur="dambil")

# Mobilya parçaları: kutu (merkez k, boyut b [x, y, z], ax: x ekseni etrafında eğim), boru (a'dan b'ye)
def _kutu(k, b, ax=0, m="minder"):
    return dict(tur="kutu", k=list(k), b=list(b), ax=ax, m=m)


def _boru(a, b, r=0.022, m="iskelet"):
    return dict(tur="boru", a=list(a), b=list(b), r=r, m=m)


def _duz_bank(z0=-0.9, z1=0.3, ust=0.44):
    orta, boy = (z0 + z1) / 2, z1 - z0
    return [_kutu([0, ust - 0.05, orta], [0.28, 0.1, boy]),
            _kutu([0, (ust - 0.1) / 2, z0 + 0.12], [0.06, ust - 0.1, 0.06], m="iskelet"),
            _kutu([0, (ust - 0.1) / 2, z1 - 0.12], [0.06, ust - 0.1, 0.06], m="iskelet"),
            _kutu([0, 0.02, z0 + 0.12], [0.4, 0.04, 0.06], m="iskelet"),
            _kutu([0, 0.02, z1 - 0.12], [0.4, 0.04, 0.06], m="iskelet")]


def _koltuk(ust=0.46, z=0.05, sirt=None, derinlik=0.42):
    """Oturak (üst yüzü ust) ve isteğe bağlı sırtlık: sirt=(eğim derecesi, uzunluk). Eğim dikten geriye doğru."""
    parcalar = [_kutu([0, ust - 0.04, z], [0.36, 0.08, derinlik]),
                _kutu([0, (ust - 0.08) / 2, z], [0.07, ust - 0.08, 0.07], m="iskelet"),
                _kutu([0, 0.02, z], [0.45, 0.04, 0.45], m="iskelet")]
    if sirt:
        import math
        aci, boy = sirt
        r = math.radians(aci)
        # Sırtlık, oturağın arka kenarından yukarı ve geriye uzanır; ön yüzü sırta değer
        z0 = z - derinlik / 2
        orta_y = ust + math.cos(r) * boy / 2
        orta_z = z0 - math.sin(r) * boy / 2 - 0.04 * math.cos(r)
        parcalar.append(_kutu([0, orta_y, orta_z], [0.36, boy, 0.08], ax=-aci))
    return parcalar


POZ3D = {}

# ------------------------------------------------------------------ göğüs
# Düz bank: sırt üstü, baş -z yönünde; pelvis bankın üst yüzünden 0,115 m yukarıda (sırt kalınlığı)
SIRTUSTU = dict(t=-90, bacak=dict(ik=[0.27, 0.098, 0.46], diz=[150, 8]))
POZ3D["bench"] = _p(
    dict(SIRTUSTU, kol=dict(ikg=[0.07, 0.645, 0.3], dirsek=[20, 60])),
    dict(kol=dict(ikg=[-0.07, 0.22, 0.3])),
    ekipman=[HALTER] + _duz_bank(), kok=_pelvis(0, 0.555, 0))

EGIK = dict(t=-130, bacak=dict(ik=[0.25, 0.098, 0.5], diz=[120, 8]))
POZ3D["incline"] = _p(
    dict(EGIK, kol=dict(ikg=[0.48, 0.46, 0.27], dirsek=[10, 65])),
    dict(kol=dict(ikg=[0.03, 0.15, 0.27])),
    ekipman=[HALTER] + _koltuk(0.45, 0.08, sirt=(50, 0.85)), kok=_pelvis(0, 0.55, 0))

POZ3D["incline_db"] = _p(
    dict(EGIK, kol=dict(ikg=[0.48, 0.46, 0.12], dirsek=[10, 70])),
    dict(kol=dict(ikg=[0.06, 0.1, 0.32])),
    ekipman=[DAMBIL] + _koltuk(0.45, 0.08, sirt=(50, 0.85)), kok=_pelvis(0, 0.55, 0))

POZ3D["fly"] = _p(
    dict(SIRTUSTU, kol=dict(ikg=[0.07, 0.6, 0.1], dirsek=[0, 90])),
    dict(kol=dict(ikg=[0.0, 0.1, 0.76], dirsek=[10, 25])),
    ekipman=[DAMBIL] + _duz_bank(), kok=_pelvis(0, 0.555, 0))

PARALEL = [_boru([s * 0.26, 1.15, -0.35], [s * 0.26, 1.15, 0.45], r=0.02) for s in (-1, 1)] + \
          [_boru([s * 0.26, 0, z], [s * 0.26, 1.15, z]) for s in (-1, 1) for z in (-0.3, 0.4)]
POZ3D["dips"] = _p(
    dict(t=168, bacak=dict(h=15, s=-75), kol=dict(ikg=[-0.58, 0.06, 0.26], dirsek=[-90, 15])),
    dict(t=152, kol=dict(ikg=[-0.22, 0.2, 0.26])),
    ekipman=PARALEL, kok=dict(tur="eller", hedef=[0, 1.15, 0]))

# ------------------------------------------------------------------ omuz
AYAKTA = dict(t=180, bacak=dict(hy=3))
POZ3D["military"] = _p(
    dict(AYAKTA, kol=dict(ikg=[0.12, 0.18, 0.25], dirsek=[60, 15])),
    dict(kol=dict(ikg=[0.75, 0.02, 0.25])),
    ekipman=[HALTER])

POZ3D["omuz_press"] = _p(
    dict(t=188, bacak=dict(ik=[0.2, 0.098, 0.42], diz=[90, 5]), kol=dict(ikg=[0.12, 0.1, 0.28], dirsek=[20, 60])),
    dict(kol=dict(ikg=[0.7, 0.06, 0.25])),
    ekipman=[dict(tur="dambil", tutamak=True)] + _koltuk(0.46, 0.05, sirt=(8, 0.75)), kok=_pelvis(0, 0.55, 0.02))

POZ3D["lateral"] = _p(
    dict(AYAKTA, kol=dict(a=8, ab=10, f=12, fab=12)),
    dict(kol=dict(a=15, ab=82, f=20, fab=86)),
    ekipman=[DAMBIL], gorunus="on")

POZ3D["delt_fly"] = _p(
    dict(t=108, hd=15, bacak=dict(h=22, s=-8, hy=3), kol=dict(a=0, ab=4, f=4, fab=6)),
    dict(kol=dict(a=0, ab=80, f=4, fab=86)),
    ekipman=[DAMBIL], gorunus="on")

# ------------------------------------------------------------------ sırt
# Deadlift: bar orta ayağın üstünde (z=0,06: topuk -0,09 ile parmak ucu 0,205 arası) ve yerde (plaka yarıçapı 0,225);
# kollar düz, omuzlar barın biraz önünde, kalça dizden yüksek, kaval bara yakın. Kalkışta önce dizler açılır (kaval dikleşir),
# bar dizi geçince kalça öne gelir; bar baştan sona aynı dikey çizgide yükselir. Ara duraklar sayısal olarak çözüldü.
BAR_Z = 0.06
KILIT = dict(t=178.5, hd=0, bacak=dict(h=0, s=0), kol=dict(ik=[0.24, 0.805, BAR_Z]))
POZ3D["deadlift"] = _p(
    dict(t=108, hd=20, bacak=dict(h=71, s=-4, hy=3), kol=dict(ik=[0.24, 0.225, BAR_Z], dirsek=[-90, 0])),
    KILIT,
    ara=[(0.25, dict(t=115, hd=15, bacak=dict(h=57, s=-1), kol=dict(ik=[0.24, 0.37, BAR_Z]))),
         (0.5, dict(t=126, hd=10, bacak=dict(h=44, s=0), kol=dict(ik=[0.24, 0.52, BAR_Z]))),
         (0.75, dict(t=143, hd=5, bacak=dict(h=28, s=-1), kol=dict(ik=[0.24, 0.68, BAR_Z]))),
         (0.875, dict(t=152.5, hd=2, bacak=dict(h=18, s=0), kol=dict(ik=[0.24, 0.745, BAR_Z])))],
    ekipman=[HALTER], gorunus="yan")

# Romanya deadlift: dizler hafif bükülü sabit, kalça geriye; bar bacağa yakın ve aynı dikey çizgide iner
POZ3D["rdl"] = _p(
    _birles(KILIT, dict(bacak=dict(hy=3), kol=dict(dirsek=[-90, 0]))),
    dict(t=115, hd=15, bacak=dict(h=40, s=12), kol=dict(ik=[0.24, 0.45, BAR_Z])),
    ara=[(0.25, dict(t=145.5, hd=8, bacak=dict(h=17, s=5), kol=dict(ik=[0.24, 0.72, BAR_Z]))),
         (0.5, dict(t=134, hd=11, bacak=dict(h=28, s=8), kol=dict(ik=[0.24, 0.63, BAR_Z]))),
         (0.75, dict(t=124.5, hd=13, bacak=dict(h=36, s=9), kol=dict(ik=[0.24, 0.54, BAR_Z])))],
    ekipman=[HALTER], gorunus="yan")

BARFIKS = [_boru([-0.6, 2.3, 0], [0.6, 2.3, 0], r=0.016)] + [_boru([s * 0.6, 0, 0], [s * 0.6, 2.3, 0]) for s in (-1, 1)]
POZ3D["barfiks"] = _p(
    dict(t=182, bacak=dict(h=8, s=-25), kol=dict(ikg=[0.72, 0.03, 0.2], dirsek=[20, 25], pr=0)),
    dict(t=192, kol=dict(ikg=[0.12, 0.17, 0.2])),
    ekipman=BARFIKS, kok=dict(tur="eller", hedef=[0, 2.3, 0]), uzaklik=4.4)

OTUR_DIZ = dict(ik=[0.15, 0.098, 0.44], diz=[100, 5])
LAT = _koltuk(0.45, 0.05) + [_kutu([0, 0.66, 0.36], [0.4, 0.07, 0.12]), _boru([0, 0, 0.62], [0, 2.4, 0.62], r=0.035)]
POZ3D["lat"] = _p(
    dict(t=192, bacak=OTUR_DIZ, kol=dict(ikg=[0.66, 0.05, 0.42], dirsek=[-40, 45])),
    dict(kol=dict(ikg=[0.1, 0.16, 0.36])),
    ekipman=[dict(tur="tutamak", kablo=[0, 2.35, 0.05], boy=1.2)] + LAT, kok=_pelvis(0, 0.53, 0), uzaklik=4.2)

POZ3D["lat_dar"] = _p(
    dict(t=192, bacak=OTUR_DIZ, kol=dict(ikg=[0.68, 0.08, 0.06], dirsek=[-60, 10])),
    dict(kol=dict(ikg=[0.05, 0.18, 0.07])),
    ekipman=[dict(tur="tutamak", kablo=[0, 2.35, 0.05], boy=0.24, dar=True)] + LAT, kok=_pelvis(0, 0.53, 0), uzaklik=4.2)

POZ3D["row"] = _p(
    dict(t=126, hd=15, bacak=dict(h=39, s=8, hy=3), kol=dict(ik=[0.23, 0.537, BAR_Z], dirsek=[-150, 15])),
    dict(kol=dict(ik=[0.23, 0.936, -0.027])),
    ekipman=[HALTER], gorunus="yan")

POZ3D["kablo_row"] = _p(
    dict(t=166, bacak=dict(ik=[0.12, 0.4, 0.74], diz=[150, 5], tb=165), kol=dict(ikg=[-0.12, 0.6, 0.06], dirsek=[-90, 10])),
    dict(t=180, kol=dict(ikg=[-0.2, 0.15, 0.06])),
    ekipman=[dict(tur="tutamak", kablo=[0, 0.55, 1.25], boy=0.24, dar=True), _kutu([0, 0.36, 0.86], [0.5, 0.4, 0.04], m="iskelet"),
             _kutu([0, 0.55, 1.25], [0.25, 1.1, 0.12], m="iskelet")] + _koltuk(0.42, 0.0),
    kok=_pelvis(0, 0.5, 0), gorunus="yan")

# ------------------------------------------------------------------ kol
POZ3D["barbell_curl"] = _p(
    dict(AYAKTA, kol=dict(a=2, ab=6, f=4, fab=6, pr=90)),
    dict(kol=dict(a=10, f=145)),
    ekipman=[EZ])

POZ3D["hammer"] = _p(
    dict(AYAKTA, kol=dict(a=2, ab=6, f=4, fab=6)),
    dict(kol=dict(a=10, f=145)),
    ekipman=[DAMBIL])

POZ3D["incline_curl"] = _p(
    dict(EGIK, t=-125, kol=dict(a=0, ab=8, f=0, fab=8, pr=90)),
    dict(kol=dict(a=-5, f=140)),
    ekipman=[DAMBIL] + _koltuk(0.45, 0.08, sirt=(55, 0.85)), kok=_pelvis(0, 0.55, 0))

POZ3D["preacher"] = _p(
    dict(t=172, bacak=dict(ik=[0.16, 0.098, 0.36], diz=[90, 5]), kol=dict(a=45, ab=6, f=60, fab=6, pr=90)),
    dict(kol=dict(f=165)),
    ekipman=[EZ, _kutu([0, 0.93, 0.33], [0.45, 0.05, 0.36], ax=45), _kutu([0, 0.45, 0.4], [0.07, 0.9, 0.07], m="iskelet")]
    + _koltuk(0.5, -0.02), kok=_pelvis(0, 0.59, -0.02))

POZ3D["wrist"] = _p(
    dict(t=140, bacak=dict(h=90, s=0, hy=4), kol=dict(ik=[0.12, 0.63, 0.55], dirsek=[-30, 10], pr=90, el=-45)),
    dict(kol=dict(el=50)),
    ekipman=[DAMBIL] + _koltuk(0.46, -0.02), kok=_pelvis(0, 0.55, 0))

POZ3D["skull"] = _p(
    dict(SIRTUSTU, kol=dict(a=185, ab=4, f=185, fab=4, pr=90)),
    dict(kol=dict(f=295)),
    ekipman=[EZ] + _duz_bank(), kok=_pelvis(0, 0.555, 0))

POZ3D["overhead"] = _p(
    dict(AYAKTA, kol=dict(a=176, ab=-4, f=176, fab=-14)),
    dict(kol=dict(f=330)),
    ekipman=[dict(tur="dambil_tek")])

POZ3D["pushdown"] = _p(
    dict(AYAKTA, t=174, kol=dict(a=0, ab=4, f=125, fab=4)),
    dict(kol=dict(f=2)),
    ekipman=[dict(tur="tutamak", kablo=[0, 2.2, 0.4], boy=0.42), _kutu([0, 1.1, 0.48], [0.3, 2.2, 0.12], m="iskelet")],
    gorunus="yan")

# ------------------------------------------------------------------ bacak
# Squat: bar sırtta, orta ayağın üstünde kalır; kalça dizin altına iner, dizler ayak ucu yönünde
POZ3D["squat"] = _p(
    dict(t=158, hd=12, bacak=dict(h=8, s=8, hy=7, sy=7, ayy=18), kol=dict(ikg=[0.12, -0.12, 0.4], dirsek=[-20, 30])),
    dict(t=144.5, hd=25, bacak=dict(h=100, s=-36, hy=14, sy=12)),
    ara=[(0.25, dict(t=146.5, hd=16, bacak=dict(h=31, s=-3, hy=8.8, sy=8.3))),
         (0.5, dict(t=135.5, hd=20, bacak=dict(h=54, s=-14, hy=10.5, sy=9.5))),
         (0.75, dict(t=137, hd=23, bacak=dict(h=77, s=-25, hy=12.3, sy=10.8)))],
    ekipman=[dict(tur="halter", yer="sirt")], gorunus="yan")

POZ3D["hack"] = _p(
    dict(t=212, bacak=dict(h=28, s=18, hy=6, sy=6, ayy=12), kol=dict(ikg=[0.0, 0.12, 0.3], dirsek=[-30, 30])),
    dict(bacak=dict(h=112, s=-18, hy=12, sy=10)),
    ekipman=[dict(tur="sirtped"), _kutu([0, 0.02, 0.1], [0.8, 0.04, 0.6], m="iskelet")], gorunus="yan")

POZ3D["leg_press"] = _p(
    dict(t=232, bacak=dict(ik=[0.15, 0.6, 0.42], diz=[160, 8], tb=225), kol=dict(ik=[0.3, 0.42, 0.1], dirsek=[-60, 20])),
    dict(bacak=dict(ik=[0.15, 0.9, 0.73])),
    ekipman=[dict(tur="ayaklik")] + _koltuk(0.38, 0.06, sirt=(50, 0.9))
    + [_boru([s * 0.4, 0.3, 0.2], [s * 0.4, 1.5, 1.4], r=0.03) for s in (-1, 1)],
    kok=_pelvis(0, 0.47, 0), gorunus="yan", uzaklik=4.0)

POZ3D["bulgarian"] = _p(
    dict(t=176, bacak_sol=dict(ik=[0.12, 0.098, 0.32], diz=[90, 5]), bacak_sag=dict(ik=[0.12, 0.5, -0.62], diz=[30, 0], tb=-60),
         kol=dict(a=0, ab=8, f=0, fab=8), kok=_pelvis(0, 0.82, -0.06)),
    dict(t=172, kok=_pelvis(0, 0.52, -0.12)),
    ekipman=[DAMBIL, _kutu([0, 0.42, -0.68], [0.4, 0.08, 0.32]), _kutu([0, 0.19, -0.68], [0.07, 0.38, 0.07], m="iskelet")],
    gorunus="yan")

MAKINE_KOLTUK = _koltuk(0.5, 0.0, sirt=(8, 0.7))
POZ3D["leg_ext"] = _p(
    dict(t=186, bacak=dict(h=90, s=-5, hy=4, sy=4), kol=dict(ik=[0.25, 0.55, 0.05], dirsek=[-90, 20])),
    dict(bacak=dict(s=85)),
    ekipman=[dict(tur="ped", taraf=1)] + MAKINE_KOLTUK, kok=_pelvis(0, 0.59, -0.04), gorunus="yan")

POZ3D["leg_curl"] = _p(
    dict(t=186, bacak=dict(h=90, s=85, hy=4, sy=4), kol=dict(ik=[0.25, 0.55, 0.05], dirsek=[-90, 20])),
    dict(bacak=dict(s=-12)),
    ekipman=[dict(tur="ped", taraf=-1), dict(tur="ped", yer="diz")] + MAKINE_KOLTUK, kok=_pelvis(0, 0.59, -0.04), gorunus="yan")

POZ3D["leg_curl_yat"] = _p(
    dict(t=90, hd=20, bacak=dict(h=-90, s=-90, hy=3, sy=3, tb=0), kol=dict(ik=[0.2, 0.5, 0.62], dirsek=[0, 40])),
    dict(bacak=dict(s=-200)),
    ekipman=[dict(tur="ped", taraf=-1), _kutu([0, 0.45, -0.1], [0.32, 0.1, 1.5]),
             _kutu([0, 0.2, -0.1], [0.07, 0.4, 0.07], m="iskelet")],
    kok=_pelvis(0, 0.65, 0), gorunus="yan")

POZ3D["hip_thrust"] = _p(
    dict(t=236, hd=-20, bacak=dict(ik=[0.15, 0.098, 0.72], diz=[150, 8]), kol=dict(ikg=[-0.3, 0.22, 0.32], dirsek=[0, 40])),
    dict(t=268, hd=-35),
    ekipman=[dict(tur="halter", yer="kalca"), _kutu([0, 0.21, -0.28], [1.0, 0.42, 0.4])],
    kok=dict(tur="kemik", kemik="spine_03", hedef=[0, 0.5, -0.12]), gorunus="yan")

POZ3D["calf"] = _p(
    dict(AYAKTA, kol=dict(a=0, ab=8, f=0, fab=8)),
    dict(bacak=dict(tb=135)),
    ekipman=[DAMBIL], kok=dict(tur="zemin", nokta="parmak", hedef=[0, 0, 0.16]), gorunus="yan")

POZ3D["calf_otur"] = _p(
    dict(t=180, bacak=dict(h=90, s=0, hy=3, tb=105), kol=dict(ik=[0.2, 0.7, 0.42], dirsek=[-60, 20])),
    dict(bacak=dict(h=106, s=15, tb=50)),
    ekipman=[dict(tur="ped", yer="diz", boy=0.5), _kutu([0, 0.042, 0.64], [0.5, 0.085, 0.14], m="iskelet")] + _koltuk(0.46, -0.02), kok=_pelvis(0, 0.55, 0), gorunus="yan")

# ------------------------------------------------------------------ karın
POZ3D["karin"] = _p(
    dict(t=-90, hd=0, bacak=dict(ik=[0.13, 0.098, 0.5], diz=[170, 5]), kol=dict(ikg=[0.26, 0.06, 0.14], dirsek=[0, 90])),
    dict(ta=-95, tu=-128, hd=-12),
    ekipman=[_kutu([0, 0.01, -0.3], [0.7, 0.02, 1.9], m="minder")], kok=_pelvis(0, 0.12, 0), gorunus="yan")

POZ3D["bacak_kaldir"] = _p(
    dict(t=180, bacak=dict(h=2, s=2), kol=dict(ikg=[0.72, 0.04, 0.22], dirsek=[20, 25])),
    dict(ta=162, bacak=dict(h=95, s=95)),
    ekipman=BARFIKS, kok=dict(tur="eller", hedef=[0, 2.3, 0]), gorunus="yan", uzaklik=4.6)
