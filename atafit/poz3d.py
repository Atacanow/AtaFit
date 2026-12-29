"""Hareketlerin 3B pozları: gerçek oranlı insan modeli (docs/3d/insan.glb, CC0) için başlangıç ve bitiş pozları.

Tarayıcı (docs/hareket3d.js) iki poz arasında oynatır; iskeleti docs/poz3d.js kurar. tests/poz3d_kontrol.mjs aynı
çözücüyle her pozu kurar ve test_atafit.py fiziksel kuralları denetler: ayak tabanı yerde, eklemler doğal sınırda,
deadlift ve squat'ta bar orta ayağın üstünde, eller barda.

Birimler metre ve derecedir. Figür +z'ye (ileri) bakar, y yukarıdır, +x figürün solu. Model ayakta dururken
ayak bileği y=0,098, kalça eklemi 0,94, omuz 1,45; uyluk 0,407 m, kaval 0,433 m, üst kol 0,297 m, ön kol 0,28 m.
Açılar (θ) aşağıdan ileriye ölçülür: 0 aşağı, 90 ileri, 180 yukarı, -90 geri. Alan adları docs/poz3d.js başında.
"""
import copy
import math


def _birles(a, b):
    """b'deki değerler a'nın üstüne yazılır; iç içe sözlükler alan alan birleşir."""
    o = dict(a)
    for k, v in b.items():
        o[k] = _birles(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return o


def _varsayilan(poz, yol):
    """Pozda yazılmamış bir alanın çözücüdeki (docs/poz3d.js) karşılığı. yol: ("kol", "f") gibi."""
    if len(yol) == 1:
        alan = yol[0]
        if alan in ("ta", "tu"):
            return poz.get("t", 180)
        return {"t": 180, "hd": 0}[alan]
    grup, alan = yol
    g = poz.get(grup, {})
    if grup.startswith("kol"):
        if alan in ("f", "fab"):
            return g.get({"f": "a", "fab": "ab"}[alan], 0)
        return {"a": 0, "ab": 0, "pr": 0, "el": 0, "kr": 0, "tut": 1}[alan]
    if alan in ("s", "sy"):
        return g.get({"s": "h", "sy": "hy"}[alan], 0)
    return {"h": 0, "hy": 0, "tb": 90, "pk": 0, "ayy": 0}[alan]


def _esitle(duraklar):
    """Bütün duraklar aynı alanları taşısın: oynatıcı (docs/hareket3d.js karistir) yalnızca iki durakta da yazılan sayıları
    ara değerle geçirir. Bir durakta eksik kalan alan, o durağın varsayılan değeriyle doldurulur; yoksa hareket o alanı
    baştan sona son değerinde tutar (calf raise'te ayak hiç kalkmıyordu)."""
    tum = {}
    for p in duraklar:
        for k, v in p.items():
            if isinstance(v, dict):
                tum.setdefault(k, set()).update(v)
            else:
                tum.setdefault(k, None)
    for p in duraklar:
        for k, alt in tum.items():
            if alt is None:
                if k not in p:
                    p[k] = _varsayilan(p, (k,))
            else:
                g = p.setdefault(k, {})
                for a in alt:
                    if a not in g:
                        g[a] = _varsayilan(p, (k, a))     # varsayılanı olmayan alan (ik, dirsek) KeyError verir


def _p(bas, bit, ekipman=(), kok=None, gorunus="capraz", ara=()):
    """ara: [(u, poz alanları)] ara duraklar; her biri başlangıç pozunun üstüne yazılır."""
    d = dict(baslangic=copy.deepcopy(bas), bitis=copy.deepcopy(_birles(bas, bit)), ekipman=[dict(e) for e in ekipman],
             gorunus=gorunus)
    if ara:
        d["ara"] = [dict(u=u, poz=copy.deepcopy(_birles(bas, p))) for u, p in ara]
    _esitle([d["baslangic"], *(a["poz"] for a in d.get("ara", [])), d["bitis"]])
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


def _boru(a, b, r=0.022, m="iskelet", **ek):
    # ek: ad (parça adı) ve tutulan (elle kavranan parça; çarpışma testinde elle temas sayılmaz)
    return dict(tur="boru", a=list(a), b=list(b), r=r, m=m, **ek)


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
        aci, boy = sirt
        r = math.radians(aci)
        # Sırtlık, oturağın arka kenarından yukarı ve geriye uzanır; ön yüzü sırta değer
        z0 = z - derinlik / 2
        orta_y = ust + math.cos(r) * boy / 2
        orta_z = z0 - math.sin(r) * boy / 2 - 0.04 * math.cos(r)
        # sırtlık oturaktan dar: kollar kenarından aşağı sarkabilsin (incline curl)
        parcalar.append(_kutu([0, orta_y, orta_z], [0.28, boy, 0.08], ax=-aci))
    return parcalar


def _kulp(el, kavrama, baglanti, boy=0.14):
    """Makine tutamağı iki yanda: avuç ortasından (el) kavrama ekseni boyunca, alt ucundan koltuğa (baglanti) bir boru.
    el ve kavrama sol eldeki değerler (çözücünün verdiği); sağ el x'te aynalanır."""
    parcalar = []
    for s in (1, -1):
        e = [s * el[0], el[1], el[2]]
        k = [s * kavrama[0], kavrama[1], kavrama[2]]
        a = [round(e[i] - k[i] * boy / 2, 3) for i in range(3)]
        b = [round(e[i] + k[i] * boy / 2, 3) for i in range(3)]
        parcalar.append(_boru(a, b, r=0.016, m="koyu", ad="tutamak", tutulan=True))
        parcalar.append(_boru(a, [s * baglanti[0], baglanti[1], baglanti[2]], r=0.014))
    return parcalar


POZ3D = {}

# ------------------------------------------------------------------ göğüs
# Düz bank: sırt üstü, baş -z yönünde; pelvis bankın üst yüzünden 0,115 m yukarıda (sırt kalınlığı)
SIRTUSTU = dict(t=-90, hd=-12, bacak=dict(ik=[0.27, 0.098, 0.46], diz=[150, 8]))
POZ3D["bench"] = _p(
    dict(SIRTUSTU, kol=dict(ikg=[0.07, 0.645, 0.3], dirsek=[20, 60])),
    dict(kol=dict(ikg=[-0.07, 0.187, 0.3])),
    ekipman=[HALTER] + _duz_bank(), kok=_pelvis(0, 0.566, 0), gorunus="ust")

EGIK = dict(t=-130, bacak=dict(ik=[0.25, 0.098, 0.5], diz=[120, 8]))
POZ3D["incline"] = _p(
    dict(EGIK, kol=dict(ikg=[0.505, 0.5, 0.27], dirsek=[10, 65])),
    dict(kol=dict(ikg=[-0.06, 0.19, 0.27])),
    ekipman=[HALTER] + _koltuk(0.45, 0.08, sirt=(50, 0.85)), kok=_pelvis(0, 0.55, 0), gorunus="ust")

POZ3D["incline_db"] = _p(
    dict(EGIK, kol=dict(ikg=[0.51, 0.5, 0.17], dirsek=[10, 70])),
    dict(kol=dict(ikg=[0.0, 0.19, 0.3])),
    ekipman=[DAMBIL] + _koltuk(0.45, 0.08, sirt=(50, 0.85)), kok=_pelvis(0, 0.55, 0), gorunus="ust")

POZ3D["fly"] = _p(
    dict(SIRTUSTU, kol=dict(a=176, ab=12, f=176, fab=-8, pr=-90)),
    dict(kol=dict(a=176, ab=82, f=176, fab=64)),
    ekipman=[DAMBIL] + _duz_bank(), kok=_pelvis(0, 0.566, 0), gorunus="ust")

PARALEL = [_boru([s * 0.26, 1.15, -0.35], [s * 0.26, 1.15, 0.45], r=0.02, ad="bar", tutulan=True) for s in (-1, 1)] + \
          [_boru([s * 0.26, 0, z], [s * 0.26, 1.15, z]) for s in (-1, 1) for z in (-0.3, 0.4)]
POZ3D["dips"] = _p(
    dict(t=168, bacak=dict(h=15, s=-75), kol=dict(ikg=[-0.58, 0.06, 0.26], dirsek=[-90, 15])),
    dict(t=152, kol=dict(ikg=[-0.22, 0.2, 0.26])),
    ekipman=PARALEL, kok=dict(tur="eller", hedef=[0, 1.15, 0]))

# ------------------------------------------------------------------ omuz
AYAKTA = dict(t=180, bacak=dict(hy=3))
POZ3D["military"] = _p(
    dict(AYAKTA, kol=dict(ikg=[0.14, 0.13, 0.25], dirsek=[55, 30], pr=90)),
    dict(kol=dict(ikg=[0.735, 0.02, 0.25])),
    # bar yüzün önünden geçerken baş hafif geri çekilir, tepede yeniden öne gelir
    ara=[(0.45, dict(hd=12, kol=dict(ikg=[0.41, 0.14, 0.25])))],
    ekipman=[HALTER])

# Smith makinesi: bar iki dikey rayda düz yukarı gider; yüz hizasında başlar, yüzün önünden geçer, tam kilitten önce durur
SMITH_Z = 0.075
POZ3D["omuz_press"] = _p(
    dict(t=188, bacak=dict(ik=[0.2, 0.098, 0.42], diz=[90, 5]), kol=dict(ik=[0.27, 1.3, SMITH_Z], dirsek=[20, 60])),
    dict(kol=dict(ik=[0.27, 1.715, SMITH_Z])),
    ekipman=[HALTER] + _koltuk(0.46, 0.05, sirt=(8, 0.75))
    + [_boru([s * 0.62, 0.02, SMITH_Z], [s * 0.62, 2.1, SMITH_Z], r=0.025) for s in (-1, 1)]
    + [_boru([-0.62, 2.1, SMITH_Z], [0.62, 2.1, SMITH_Z], r=0.025)],
    kok=_pelvis(0, 0.55, 0.02))

POZ3D["lateral"] = _p(
    dict(AYAKTA, kol=dict(a=8, ab=10, f=12, fab=12)),
    dict(kol=dict(a=15, ab=82, f=20, fab=86)),
    ekipman=[DAMBIL], gorunus="on")

POZ3D["delt_fly"] = _p(
    dict(t=108, hd=15, bacak=dict(h=22, s=-8, hy=3), kol=dict(a=0, ab=4, f=4, fab=6)),
    dict(kol=dict(a=0, ab=80, f=4, fab=86)),
    ekipman=[DAMBIL], gorunus="arka")

# Pec deck: dik oturuş; makine kolları omuzların üstündeki dikey milden döner, el omzun çevresinde yay çizer.
# Başlangıçta kollar yanda, omuz hizasında, dirsek hafif bükük; bitişte eller göğsün önünde birleşir.
PEC_OTUR = dict(t=184, bacak=dict(ik=[0.2, 0.098, 0.42], diz=[90, 5]))
POZ3D["pec_deck"] = _p(
    dict(PEC_OTUR, kol=dict(ik=[0.67, 1.02, 0.11], dirsek=[-90, 75], pr=-90)),
    dict(kol=dict(ik=[0.06, 1.02, 0.45])),
    ara=[(0.33, dict(kol=dict(ik=[0.55, 1.02, 0.33]))), (0.67, dict(kol=dict(ik=[0.32, 1.02, 0.455])))],
    # gövde: millerden geriye uzanan iki kiriş, başın arkasında birleşir, sırtlığın arkasındaki kolona iner
    ekipman=[dict(tur="kol_mil", mil=[0.2, 1.42, -0.02])] + _koltuk(0.46, 0.05, sirt=(4, 0.75))
    + [_boru([s * 0.2, 1.42, -0.02], [s * 0.2, 1.42, -0.3], r=0.03) for s in (-1, 1)]
    + [_boru([-0.2, 1.42, -0.3], [0.2, 1.42, -0.3], r=0.03), _boru([0, 0, -0.3], [0, 1.42, -0.3], r=0.035)],
    kok=_pelvis(0, 0.55, 0.02), gorunus="on")

# Ters pec deck: göğüs pede dayalı, makineye dönük oturuş; kollar önde omuz hizasından yana açılır, dirsek hafif bükük
POZ3D["ters_pec_deck"] = _p(
    dict(t=178, bacak=dict(ik=[0.2, 0.098, 0.42], diz=[90, 5]), kol=dict(ik=[0.15, 1.02, 0.6], dirsek=[-90, 80], pr=-90)),
    dict(kol=dict(ik=[0.8, 1.02, 0.0])),
    ara=[(0.33, dict(kol=dict(ik=[0.46, 1.02, 0.55]))), (0.67, dict(kol=dict(ik=[0.71, 1.02, 0.33])))],
    ekipman=[dict(tur="kol_mil", mil=[0.2, 1.42, 0.0]), _kutu([0, 0.95, 0.226], [0.3, 0.36, 0.08]),
             _boru([0, 0.95, 0.266], [0, 0.95, 0.8], r=0.03), _boru([0, 0, 0.8], [0, 1.42, 0.8], r=0.035),
             _boru([-0.2, 1.42, 0.8], [0.2, 1.42, 0.8], r=0.03)]
    + [_boru([s * 0.2, 1.42, 0.0], [s * 0.2, 1.42, 0.8], r=0.03) for s in (-1, 1)] + _koltuk(0.46, 0.0),
    kok=_pelvis(0, 0.55, 0.0), gorunus="arka")

# ------------------------------------------------------------------ sırt
# Deadlift: bar orta ayağın üstünde (z=0,06: topuk -0,09 ile parmak ucu 0,205 arası) ve yerde (plaka yarıçapı 0,225);
# kollar düz, omuzlar barın biraz önünde, kalça dizden yüksek, kaval bara yakın. Kalkışta önce dizler açılır (kaval dikleşir),
# bar dizi geçince kalça öne gelir; bar baştan sona aynı dikey çizgide yükselir. Ara duraklar sayısal olarak çözüldü.
BAR_Z = 0.06
# Kilitte bacaklar hafif geride, gövde dik: bar uyluğun önüne değer, içine girmez
KILIT = dict(t=179.5, hd=0, bacak=dict(h=4.2, s=4.2), kol=dict(ik=[0.24, 0.805, BAR_Z]))
POZ3D["deadlift"] = _p(
    dict(t=108, hd=20, bacak=dict(h=71, s=-4, hy=3), kol=dict(ik=[0.24, 0.225, BAR_Z], dirsek=[-90, 0])),
    KILIT,
    ara=[(0.25, dict(t=115, hd=15, bacak=dict(h=57, s=0.5), kol=dict(ik=[0.24, 0.37, BAR_Z]))),
         (0.5, dict(t=126, hd=10, bacak=dict(h=44, s=1), kol=dict(ik=[0.24, 0.52, BAR_Z]))),
         (0.75, dict(t=143, hd=5, bacak=dict(h=28, s=-1), kol=dict(ik=[0.24, 0.68, BAR_Z]))),
         (0.875, dict(t=152.5, hd=2, bacak=dict(h=18, s=0), kol=dict(ik=[0.24, 0.745, BAR_Z])))],
    ekipman=[HALTER], gorunus="arka")

# Romanya deadlift: dizler hafif bükülü sabit, kalça geriye; bar bacağa yakın ve aynı dikey çizgide iner
POZ3D["rdl"] = _p(
    _birles(KILIT, dict(bacak=dict(hy=3), kol=dict(dirsek=[-90, 0]))),
    dict(t=115, hd=15, bacak=dict(h=40, s=12), kol=dict(ik=[0.24, 0.45, BAR_Z])),
    # bar uyluk boyunca kayar: orta ayak çizgisinde kalırken (±3 cm) uyluğa yaklaşır
    ara=[(0.25, dict(t=145.5, hd=8, bacak=dict(h=17, s=5), kol=dict(ik=[0.24, 0.72, 0.035]))),
         (0.5, dict(t=134, hd=11, bacak=dict(h=28, s=10), kol=dict(ik=[0.24, 0.63, 0.034]))),
         (0.75, dict(t=124.5, hd=13, bacak=dict(h=36, s=10), kol=dict(ik=[0.24, 0.54, 0.035])))],
    ekipman=[HALTER], gorunus="arka")

BARFIKS = [_boru([-0.6, 2.3, 0], [0.6, 2.3, 0], r=0.016, ad="bar", tutulan=True)] + [_boru([s * 0.6, 0, 0], [s * 0.6, 2.3, 0]) for s in (-1, 1)]
POZ3D["barfiks"] = _p(
    dict(t=182, bacak=dict(h=8, s=-25), kol=dict(ikg=[0.741, 0.03, 0.2], dirsek=[20, 25], pr=0)),
    dict(t=192, kol=dict(ikg=[0.12, 0.17, 0.2])),
    # yarı yolda yüz barın arkasından geçer (gövde geriye yatar, baş hafif geride)
    ara=[(0.5, dict(t=189, hd=-6, kol=dict(ikg=[0.43, 0.14, 0.2])))],
    ekipman=BARFIKS, kok=dict(tur="eller", hedef=[0, 2.3, 0]), gorunus="arka")

OTUR_DIZ = dict(ik=[0.15, 0.098, 0.44], diz=[100, 5])
# Lat makinesi: oturak, diz pedi, kolon ve kolondan makaraya uzanan üst kiriş
LAT = _koltuk(0.45, 0.05) + [_kutu([0, 0.66, 0.36], [0.4, 0.07, 0.12]), _boru([0, 0, 0.62], [0, 2.45, 0.62], r=0.035),
                             _boru([0, 2.42, 0.62], [0, 2.42, 0.1], r=0.03)]
POZ3D["lat"] = _p(
    dict(t=192, bacak=OTUR_DIZ, kol=dict(ikg=[0.70, 0.05, 0.42], dirsek=[-40, 45])),
    dict(kol=dict(ikg=[-0.03, 0.194, 0.36])),
    ara=[(0.5, dict(kol=dict(ikg=[0.39, 0.2, 0.39])))],
    ekipman=[dict(tur="tutamak", kablo=[0, 2.35, 0.1], boy=1.2)] + LAT, kok=_pelvis(0, 0.53, 0), gorunus="arka")

POZ3D["lat_dar"] = _p(
    dict(t=192, bacak=OTUR_DIZ, kol=dict(ikg=[0.745, 0.1, 0.07], dirsek=[0, 30])),
    dict(kol=dict(ikg=[-0.05, 0.252, 0.07])),
    ara=[(0.5, dict(kol=dict(ikg=[0.36, 0.28, 0.07])))],
    ekipman=[dict(tur="tutamak", kablo=[0, 2.35, 0.1], boy=0.15, dar=True)] + LAT, kok=_pelvis(0, 0.53, 0), gorunus="arka")

POZ3D["row"] = _p(
    dict(t=126, hd=15, bacak=dict(h=39, s=8, hy=3), kol=dict(ik=[0.23, 0.537, BAR_Z], dirsek=[-150, 15])),
    dict(kol=dict(ik=[0.23, 0.908, -0.006])),
    ekipman=[HALTER], gorunus="arka")

POZ3D["kablo_row"] = _p(
    dict(t=166, bacak=dict(ik=[0.12, 0.4, 0.74], diz=[150, 5], tb=165), kol=dict(ikg=[-0.12, 0.6, 0.06], dirsek=[-90, 55])),
    dict(t=180, kol=dict(ikg=[-0.2, 0.228, 0.06])),
    ara=[(0.5, dict(t=173, kol=dict(ikg=[-0.13, 0.4, 0.06])))],
    # ayak platformu taban açısına (tb=165) uyacak kadar eğik; ayak tabanı yüzüne değer
    ekipman=[dict(tur="tutamak", kablo=[0, 0.55, 1.25], boy=0.15, dar=True),
             _kutu([0, 0.425, 0.874], [0.5, 0.4, 0.04], ax=15, m="iskelet"),
             _kutu([0, 0.55, 1.25], [0.25, 1.1, 0.12], m="iskelet")] + _koltuk(0.42, 0.0),
    kok=_pelvis(0, 0.5, 0), gorunus="arka")

# ------------------------------------------------------------------ kol
POZ3D["barbell_curl"] = _p(
    # bar uyluğun önünde başlar (kollar hafif önde), dirsekler yanda kalır
    dict(AYAKTA, kol=dict(a=16, ab=7, f=18, fab=7, pr=90)),
    dict(kol=dict(a=18, f=145)),
    ekipman=[EZ])

POZ3D["hammer"] = _p(
    dict(AYAKTA, kol=dict(a=3, ab=10, f=4, fab=10)),
    dict(kol=dict(a=12, f=145)),
    ekipman=[DAMBIL])

POZ3D["incline_curl"] = _p(
    dict(EGIK, t=-125, kol=dict(a=0, ab=14, f=0, fab=14, pr=90)),
    dict(kol=dict(a=-5, f=140)),
    ekipman=[DAMBIL] + _koltuk(0.45, 0.08, sirt=(55, 0.85)), kok=_pelvis(0, 0.563, 0.009))

POZ3D["preacher"] = _p(
    dict(t=172, bacak=dict(ik=[0.16, 0.098, 0.36], diz=[90, 5]), kol=dict(a=45, ab=6, f=60, fab=6, pr=90)),
    dict(kol=dict(f=165)),
    # ped kolun altında: üst yüzü kolun arkasına değer, arka ucu koltuk altının altında biter
    ekipman=[EZ, _kutu([0, 0.778, 0.27], [0.45, 0.05, 0.224], ax=45), _kutu([0, 0.374, 0.288], [0.07, 0.748, 0.07], m="iskelet")]
    + _koltuk(0.494, -0.02), kok=_pelvis(0, 0.59, -0.02))

POZ3D["wrist"] = _p(
    # avuç yukarı (ön kolun iç yüzü yukarıda); bilek aşağı sarkar, sonra yukarı bükülür
    dict(t=140, bacak=dict(h=90, s=0, hy=4), kol=dict(ik=[0.12, 0.612, 0.68], dirsek=[-30, 10], el=-40)),
    dict(kol=dict(el=50)),
    ekipman=[DAMBIL] + _koltuk(0.447, -0.02), kok=_pelvis(0, 0.55, 0))

POZ3D["skull"] = _p(
    dict(SIRTUSTU, kol=dict(a=185, ab=4, f=185, fab=4, pr=90)),
    dict(kol=dict(f=295)),
    ekipman=[EZ] + _duz_bank(), kok=_pelvis(0, 0.555, 0), gorunus="ust")

# dirsekler tavana bakar, üst kol başın yanında sabit; dambıl başın arkasına iner
POZ3D["overhead"] = _p(
    # eller önce başın arkasına, sonra aşağı iner: sarkan dambıl başın üstünden geçmesin
    dict(AYAKTA, kol=dict(ikg=[0.74, 0.03, 0.08], dirsek=[165, 60])),
    dict(kol=dict(ikg=[0.43, -0.215, 0.08])),
    ara=[(0.5, dict(kol=dict(ikg=[0.66, -0.225, 0.08])))],
    ekipman=[dict(tur="dambil_tek")], gorunus="arka")

# gövde hafif önde, dirsekler gövdenin yanında; kilitte eller uyluğun önünde
POZ3D["pushdown"] = _p(
    dict(AYAKTA, t=171, kol=dict(a=12, ab=4, f=130, fab=2)),
    dict(kol=dict(f=24)),
    ekipman=[dict(tur="tutamak", kablo=[0, 2.2, 0.47], boy=0.36), _kutu([0, 1.1, 0.56], [0.3, 2.2, 0.12], m="iskelet")],
    gorunus="arka")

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
    dict(t=212, bacak=dict(h=28, s=18, hy=6, sy=6, ayy=12), kol=dict(ikg=[0.04, 0.15, 0.34], dirsek=[70, 40])),
    dict(bacak=dict(h=112, s=-18, hy=12, sy=10)),
    ekipman=[dict(tur="sirtped"), _kutu([0, -0.015, 0.1], [0.8, 0.03, 0.6], m="iskelet")], gorunus="yan")

POZ3D["leg_press"] = _p(
    dict(t=232, hd=-14, bacak=dict(ik=[0.15, 0.6, 0.42], diz=[160, 8], tb=225), kol=dict(ik=[0.3, 0.42, 0.1], dirsek=[-60, 20])),
    dict(bacak=dict(ik=[0.15, 0.91, 0.74])),
    ekipman=[dict(tur="ayaklik")] + _koltuk(0.38, 0.06, sirt=(50, 0.9)) + _kulp([0.299, 0.423, 0.096], [-0.38, 0.549, 0.744], [0.17, 0.35, 0.045])
    + [_boru([s * 0.4, 0.3, 0.2], [s * 0.4, 1.5, 1.4], r=0.03) for s in (-1, 1)],
    kok=_pelvis(0, 0.474, 0.004), gorunus="yan")

POZ3D["bulgarian"] = _p(
    dict(t=176, bacak_sol=dict(ik=[0.12, 0.098, 0.32], diz=[90, 5]), bacak_sag=dict(ik=[0.12, 0.535, -0.62], diz=[30, 0], tb=-60),
         kol=dict(a=0, ab=8, f=0, fab=8), kok=_pelvis(0, 0.82, -0.06)),
    dict(t=172, kok=_pelvis(0, 0.52, -0.12)),
    ekipman=[DAMBIL, _kutu([0, 0.42, -0.8], [0.4, 0.08, 0.32]), _kutu([0, 0.19, -0.8], [0.07, 0.38, 0.07], m="iskelet")],
    gorunus="yan")

MAKINE_KOLTUK = _koltuk(0.5, 0.0, sirt=(8, 0.7)) + _kulp([0.25, 0.55, 0.05], [-0.394, 0.326, 0.859], [0.17, 0.47, -0.01])
POZ3D["leg_ext"] = _p(
    dict(t=186, bacak=dict(h=90, s=-5, hy=4, sy=4), kol=dict(ik=[0.25, 0.55, 0.05], dirsek=[-90, 20])),
    dict(bacak=dict(s=85)),
    ekipman=[dict(tur="ped", taraf=1)] + MAKINE_KOLTUK, kok=_pelvis(0, 0.59, -0.04), gorunus="yan")

POZ3D["leg_curl"] = _p(
    dict(t=186, bacak=dict(h=90, s=85, hy=4, sy=4), kol=dict(ik=[0.25, 0.55, 0.05], dirsek=[-90, 20])),
    dict(bacak=dict(s=-12)),
    ekipman=[dict(tur="ped", taraf=-1), dict(tur="ped", yer="diz")] + MAKINE_KOLTUK, kok=_pelvis(0, 0.59, -0.04), gorunus="yan")

# 45° back extension: bacaklar sehpada 45° eğik ve düz, ayaklar platformda, bilek rulosu baldırın arkasında, uyluğun
# önü kalça pedinde. Kalça ekleminin yeri sabit (kök sol kalça eklemi); gövde kalçadan menteşelenip iner ve bacaklarla
# bir çizgiye kadar çıkar. Eller başın yanında. Yerler: kalçadan bacak boyunca b, uyluğun önüne doğru o metre.
def _be(b, o, x=0.0):
    r = math.sqrt(0.5)
    return [x, round(0.95 - b * r - o * r, 3), round(-b * r + o * r, 3)]


BACK_EXT = ([dict(tur="ped", taraf=-1),
             _kutu(_be(0.288, 0.142), [0.36, 0.28, 0.1], ax=45),                        # kalça pedi
             _kutu(_be(0.953, 0.085), [0.42, 0.03, 0.43], ax=45, m="iskelet"),          # ayak platformu
             _boru(_be(0.28, 0.192), _be(0.28, 0.30), r=0.03),
             _boru(_be(0.36, 0.30), _be(0.953, 0.30), r=0.035),
             _boru([0, 0.02, _be(0.36, 0.30)[2]], [0, 0.02, _be(0.953, 0.30)[2]], r=0.03)]
            + [_boru([0, 0, _be(b, 0.30)[2]], _be(b, 0.30), r=0.035) for b in (0.36, 0.953)]
            + [_boru([s * 0.24, 0.489, -0.617], _be(0.953, 0.0, s * 0.24), r=0.018) for s in (1, -1)])
POZ3D["back_ext"] = _p(
    dict(t=135, hd=0, bacak=dict(h=-45, s=-45, tb=45), kol=dict(ikg=[0.26, 0.06, 0.14], dirsek=[0, 90])),
    dict(t=30),
    ekipman=BACK_EXT, kok=dict(tur="kemik", kemik="thigh_l", hedef=[0.09, 0.95, 0]), gorunus="arka")

POZ3D["leg_curl_yat"] = _p(
    # minder dizlerin hemen üstünde biter (diz boşta), eller bankın önündeki tutamaklarda
    dict(t=92.5, hd=20, bacak=dict(h=-90, s=-90, hy=3, sy=3, tb=0), kol=dict(ik=[0.25, 0.45, 0.6], dirsek=[180, 70])),
    dict(bacak=dict(s=-200)),
    ekipman=[dict(tur="ped", taraf=-1), _kutu([0, 0.45, 0.145], [0.32, 0.1, 0.95]),
             _kutu([0, 0.2, 0.1], [0.07, 0.4, 0.07], m="iskelet")]
    + [_boru([s * 0.16, 0.45, 0.6], [s * 0.32, 0.45, 0.6], r=0.016) for s in (-1, 1)],
    kok=_pelvis(0, 0.658, 0), gorunus="yan")

POZ3D["hip_thrust"] = _p(
    dict(t=236, hd=-20, bacak=dict(ik=[0.13, 0.098, 0.66], diz=[150, 8]), kol=dict(ikg=[-0.39, 0.155, 0.32], dirsek=[150, 60])),
    dict(t=268, hd=-35),
    ekipman=[dict(tur="halter", yer="kalca"), _kutu([0, 0.21, -0.28], [1.0, 0.42, 0.4])],
    kok=dict(tur="kemik", kemik="spine_03", hedef=[0, 0.545, -0.12]), gorunus="yan")

POZ3D["calf"] = _p(
    dict(AYAKTA, kol=dict(a=0, ab=8, f=0, fab=8)),
    dict(bacak=dict(tb=55, pk=35)),
    ekipman=[DAMBIL], kok=dict(tur="zemin", nokta="parmak", hedef=[0, 0, 0.16]), gorunus="arka")

POZ3D["calf_otur"] = _p(
    # eller diz pedinin üstünde (ped dizle birlikte kalktığı için eller de kalkar); topuk kalkınca parmaklar basamakta
    dict(t=180, bacak=dict(h=90, s=0, hy=3, tb=105), kol=dict(ik=[0.19, 0.768, 0.379], dirsek=[-60, 40], tut=0.4)),
    dict(bacak=dict(h=106, s=15, tb=50, pk=40), kol=dict(ik=[0.19, 0.856, 0.338])),
    # ara durak: düz ara değerde ayak topu yarı yolda 1,7 cm basamağa giriyordu; uyluk biraz daha kalkınca top basamakta kalır
    ara=[(0.5, dict(bacak=dict(h=100.2, s=7.5, tb=77.5, pk=20), kol=dict(ik=[0.19, 0.826, 0.358])))],
    ekipman=[dict(tur="ped", yer="diz", boy=0.5), _kutu([0, 0.042, 0.64], [0.5, 0.085, 0.14], m="iskelet")] + _koltuk(0.46, -0.02), kok=_pelvis(0, 0.55, 0), gorunus="yan")

# ------------------------------------------------------------------ karın
POZ3D["karin"] = _p(
    dict(t=-90, hd=-6, bacak=dict(ik=[0.13, 0.116, 0.5], diz=[170, 5]), kol=dict(ikg=[0.26, 0.06, 0.14], dirsek=[0, 90])),
    dict(ta=-93, tu=-121, hd=-12),
    ekipman=[_kutu([0, 0.01, -0.3], [0.7, 0.02, 1.9], m="minder")], kok=_pelvis(0, 0.14, 0), gorunus="yan")

POZ3D["bacak_kaldir"] = _p(
    dict(t=180, bacak=dict(h=2, s=2), kol=dict(ikg=[0.737, 0.04, 0.22], dirsek=[20, 25])),
    dict(ta=162, bacak=dict(h=95, s=95)),
    ekipman=BARFIKS, kok=dict(tur="eller", hedef=[0, 2.3, 0]), gorunus="yan")
