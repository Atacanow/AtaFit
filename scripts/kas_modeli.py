"""Hareketler sayfasındaki kaslı insan figürünü üretir: docs/3d/insan.glb (ve çarpışma testinin kabuğu tests/veri/govde.glb).

Kaynak: BodyParts3D 4.0, (c) The Database Center for Life Science, CC BY 4.0; npm paketi @dagno/anatomy-model 0.1.2.
Kaslar, deri ve kemikler oradan gelir. Kanat kası (latissimus) kaynakta yok, gövde yüzeyine burada yontulur; düz karın
kasının bölmeleri dış oblik yüzeyine kabartılır. Figür mevcut iskeletin (Mesh2Motion, CC0) ölçülerine uydurulur ve
docs/poz3d.js çözücüsünün nötr duruşunda (dik gövde, sarkık kollar) kemiklere bağlanır.

Her köşe _KAS özniteliğinde (bölge, kiriş oranı, oyuk gölgesi) taşır; bölge adları GLB'de meshes[0].extras.bolgeler.

    npm pack @dagno/anatomy-model@0.1.2 && tar xzf dagno-anatomy-model-0.1.2.tgz
    pip install numpy scipy trimesh fast-simplification embreex
    python scripts/kas_modeli.py package/model
"""

import gzip
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter, maximum_filter, median_filter, minimum_filter
from scipy.sparse import coo_matrix, diags, eye
from scipy.sparse.linalg import spsolve

KOK = Path(__file__).resolve().parents[1]
MODEL = KOK / "docs" / "3d" / "insan.glb"
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
D = sys.argv[1].rstrip("/") + "/"
A = json.load(open(D + "atlas.json"))
_c = {}


def chunk(i):
    if i not in _c:
        _c[i] = gzip.open(D + f"body-{i}.bin.gz").read()
    return _c[i]


def part(p):
    b = chunk(p["chunk"])
    n = p["vertexCount"]
    V = np.frombuffer(b, "<f4", n * 3, p["positions"]).reshape(-1, 3).astype(float)
    it = "<u2" if p.get("indexType") != "u32" and n < 65536 and False else "<u4"
    F = np.frombuffer(b, it, p["indexCount"], p["indices"]).reshape(-1, 3).astype(int)
    return V, F


NEU = {
    k: np.array(v).reshape(4, 4).T
    for k, v in json.loads(
        subprocess.run(
            ["node", str(KOK / "scripts" / "kas_notr.mjs")], capture_output=True, text=True, check=True
        ).stdout
    ).items()
}
J = lambda n: NEU[n][:3, 3]
ss = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)
byname = {}
for p in A["parts"]:
    byname.setdefault(p["name"], []).append(p)


def geom(p):
    V, F = part(p)
    m = trimesh.Trimesh(V, F, process=False)
    m.merge_vertices(merge_tex=True, merge_norm=True)
    m.update_faces(m.nondegenerate_faces())
    return np.array(m.vertices), np.array(m.faces)


# --- kaynak eklemleri (sol)
SH = np.array([0.1669, 1.3958, -0.0212])
EL = np.array([0.2106, 1.1238, -0.0315])
WR = np.array([0.2519, 0.8912, 0.0137])
HP = np.array([0.0966, 0.8944, -0.024])
KN = np.array([0.0765, 0.4495, -0.025])
AN = np.array([0.0877, 0.0658, -0.0368])
BL = np.array([0.115, 0.013, 0.080])


def ends(name, ref):
    V, _ = geom(byname[name][0])
    c = V.mean(0)
    d = np.linalg.svd(V - c, full_matrices=False)[2][0]
    t = (V - c) @ d
    a, b = V[t < t.min() + 0.004].mean(0), V[t > t.max() - 0.004].mean(0)
    return (a, b) if np.linalg.norm(a - ref) < np.linalg.norm(b - ref) else (b, a)


FING = {}
for f, n in dict(index="index finger", middle="middle finger", ring="ring finger", pinky="little finger").items():
    p1 = ends(f"Proximal phalanx of left {n}", WR)
    p2 = ends(f"Middle phalanx of left {n}", WR)
    p3 = ends(f"Distal phalanx of left {n}", WR)
    FING[f] = [p1[0], (p1[1] + p2[0]) / 2, (p2[1] + p3[0]) / 2, p3[1] + unit(p3[1] - p3[0]) * 0.004]
mc = ends("Left first metacarpal bone", WR)
p1 = ends("Proximal phalanx of left thumb", WR)
p3 = ends("Distal phalanx of left thumb", WR)
FING["thumb"] = [mc[0], (mc[1] + p1[0]) / 2, (p1[1] + p3[0]) / 2, p3[1] + unit(p3[1] - p3[0]) * 0.004]


def frame(d, p):
    y = unit(d)
    z = unit(p - y * (p @ y))
    return np.stack([np.cross(y, z), y, z], 1)


def seg(a, b, p, A2, B2, P2, rad=1.0, rz=None):
    """a->b kaynak parçasını A2->B2 hedefine taşıyan afin eşleme"""
    s = np.linalg.norm(B2 - A2) / np.linalg.norm(b - a)
    M = frame(B2 - A2, np.array(P2, float)) @ np.diag([rad, s, rz or rad]) @ frame(b - a, np.array(p, float)).T
    return M, A2 - M @ a


ZP = [0, 0, 1.0]
R_UA, R_FA, R_TH, R_CA = P_RAD = (1.06, 1.06, 1.0, 1.06)
S = {}
TX = J("upperarm_l")[0] / SH[0]
ys = (J("upperarm_l")[1] - J("thigh_l")[1]) / (SH[1] - HP[1])
TRZ = 1.02


# gövde: x ölçek, y doğrusal, z kaydırma (noktasal, doğrusal değil)
def trunk(V):
    V = kutle_govde(V)
    y = J("thigh_l")[1] + (V[:, 1] - HP[1]) * ys
    zc = np.interp(
        V[:, 1],
        [HP[1] - 0.05, HP[1], 1.0, 1.12, 1.25, SH[1], 1.5],
        [0.018, 0.012, -0.013, -0.025, -0.022, -0.022, -0.030],
    )
    sx = np.interp(V[:, 1], [HP[1], 1.1, SH[1]], [J("thigh_l")[0] / HP[0] * 1.05, 1.03, TX])
    return np.c_[V[:, 0] * sx, y, V[:, 2] * TRZ + zc]


# --- kas kütlesi: kaynak beden ince yapılı; kaslar kemik ekseninden dışa büyütülür (eklemler ve iskelet yerinde kalır).
# Kaslar, taban deri ve çarpışma kabuğu aynı alandan geçer, katmanlar birbirine girmez.
def kutle_govde(V):
    x, y, z = V.T
    a = np.abs(x)
    ky = [0.80, 0.90, 1.00, 1.08, 1.16, 1.24, 1.31, 1.38, 1.44, 1.50, 1.56]
    kx = np.interp(y, ky, [1.08, 1.08, 1.03, 1.06, 1.17, 1.26, 1.24, 1.14, 1.12, 1.20, 1.0])
    on = np.interp(y, ky, [1.05, 1.03, 1.02, 1.06, 1.12, 1.20, 1.30, 1.26, 1.14, 1.12, 1.0])
    ar = np.interp(y, ky, [1.10, 1.12, 1.08, 1.08, 1.12, 1.16, 1.18, 1.18, 1.14, 1.12, 1.0])
    orta = 0.35 + 0.65 * ss(a, 0.0, 0.05)  # orta hat (omurga, göğüs kemiği) az büyür: oluk derinleşir
    dz = z + 0.02
    ust = 0.020 * np.exp(-(((a - 0.065) / 0.045) ** 2) - ((y - 1.445) / 0.045) ** 2)  # trapez
    return np.c_[x * kx, y + ust, dz * (1 + (np.where(dz > 0, on, ar) - 1) * orta) - 0.02]


KUTLE = {  # eksen, (eksendeki yer m, çevre katsayısı)
    "ustkol": (SH, EL, [-0.05, 0.0, 0.06, 0.12, 0.18, 0.235, 0.275], [1.20, 1.28, 1.40, 1.42, 1.46, 1.26, 1.12]),
    "onkol": (EL, WR, [0.0, 0.03, 0.075, 0.13, 0.19, 0.235], [1.10, 1.16, 1.28, 1.24, 1.10, 1.02]),
    "uyluk": (HP, KN, [-0.05, 0.05, 0.14, 0.24, 0.34, 0.40, 0.445], [1.08, 1.18, 1.30, 1.32, 1.24, 1.12, 1.08]),
    "baldir": (KN, AN, [0.0, 0.05, 0.11, 0.17, 0.25, 0.32, 0.384], [1.08, 1.24, 1.42, 1.38, 1.16, 1.04, 1.02]),
}


def kutle(V, k):
    a, b, s, c = KUTLE[k]
    d = unit(b - a)
    t = (V - a) @ d
    o = a + t[:, None] * d
    r = (V - o) * np.interp(t, s, c)[:, None]
    if k == "uyluk":  # içe doğru az: bacaklar birbirine girmesin
        r[:, 0] = np.where(r[:, 0] < 0, (V - o)[:, 0] * 1.04, r[:, 0])
    return o + r


HC = np.array([0, 1.60, -0.005])
HS = 1.045


def headm(V):
    c = trunk(HC[None])[0]
    return c + (V - HC) * HS


S["kol_ust"] = S["upperarm_l"] = seg(SH, EL, ZP, J("upperarm_l"), J("lowerarm_l"), ZP, R_UA)
palm = unit(np.cross(FING["index"][0] - WR, FING["pinky"][0] - WR))
palm = palm if palm[2] > 0 else -palm
S["onkol_ust"] = seg(EL, WR, ZP, J("lowerarm_l"), J("hand_l"), ZP, R_FA)
# el: nötr duruşta avuç gövdeye bakar (başparmak önde)
mid = FING["middle"][0]
EK_ = np.array([0.019, 0, 0])
S["hand_l"] = seg(WR, mid, palm, J("hand_l") + EK_ * 0.8, J("middle_01_l") + EK_, [-1.0, 0, 0], 1.05)
S["lowerarm_l"] = seg(EL, WR, palm, J("lowerarm_l"), J("hand_l") + EK_ * 0.8, [-1.0, 0, 0], R_FA)
for f, p in FING.items():
    nm = [f"{f}_0{i}_l" for i in (1, 2, 3)] + [f"{f}_04_leaf_l"]
    if f == "thumb":
        pn = unit(np.cross(p[1] - p[0], p[3] - p[1]))
        tn = unit(np.cross(J(nm[1]) - J(nm[0]), J(nm[3]) - J(nm[1])))
        pn = palm
        tn = np.array([-1.0, 0, 0])
    else:
        pn, tn = palm, np.array([-1.0, 0, 0])
    for i in range(3):
        S[nm[i]] = seg(
            p[i], p[i + 1], pn, J(nm[i]) + EK_ * (f != "thumb"), J(nm[i + 1]) + EK_ * (f != "thumb"), tn, 1.08
        )
S["thigh_l"] = seg(HP, KN, ZP, J("thigh_l"), J("calf_l"), ZP, R_TH)
S["calf_l"] = seg(KN, AN, ZP, J("calf_l"), J("foot_l"), ZP, R_CA)
fd = (BL - AN) * [1, 0, 1]
FL = np.linalg.norm((J("ball_l") - J("foot_l"))[[0, 2]]) / np.linalg.norm(fd)


def footm(V):
    f = unit(fd)
    r = np.cross([0, 1.0, 0], f)
    d = V - AN
    a = d @ f
    a = np.where(a > 0, a * FL * 0.92, a * 1.35)
    return np.c_[
        J("foot_l")[0] + d @ r * 1.12,
        (V[:, 1] - 0.0005) * np.where(V[:, 1] < AN[1], J("foot_l")[1] / AN[1], 1)
        + np.where(V[:, 1] < AN[1], 0, J("foot_l")[1] - AN[1]),
        J("foot_l")[2] + a,
    ]


def smap(b, V):
    if b in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01"):
        return trunk(V)
    if b == "head":
        return headm(V)
    if b in ("foot_l", "ball_l"):
        return footm(V)
    if b == "omuz_l":
        return 0.5 * (trunk(V) + smap("upperarm_l", V))
    if b == "kolust_l":
        b = "kol_ust"
    if b == "onkolust_l":
        b = "onkol_ust"
    if b == "dirsek_l":
        return 0.5 * (smap("upperarm_l", V) + smap("onkolust_l", V))
    if b == "kalca_l":
        return 0.5 * (trunk(V) + smap("thigh_l", V))
    if b == "dizy_l":
        return 0.5 * (smap("thigh_l", V) + smap("calf_l", V))
    k = dict(kol_ust="ustkol", upperarm_l="ustkol", onkol_ust="onkol", lowerarm_l="onkol", thigh_l="uyluk", calf_l="baldir")
    if b in k:
        V = kutle(V, k[b])
    M, t = S[b]
    return V @ M.T + t


BONES = [
    "pelvis",
    "spine_01",
    "spine_02",
    "spine_03",
    "neck_01",
    "head",
    "omuz_l",
    "kolust_l",
    "upperarm_l",
    "dirsek_l",
    "onkolust_l",
    "lowerarm_l",
    "hand_l",
    "kalca_l",
    "thigh_l",
    "dizy_l",
    "calf_l",
    "foot_l",
    "ball_l",
] + [f"{f}_0{i}_l" for f in FING for i in (1, 2, 3)]
BI = {b: i for i, b in enumerate(BONES)}
inv = lambda y: HP[1] + (y - J("thigh_l")[1]) / ys


def tri(w):
    return np.clip(1 - 2 * w, 0, 1), 1 - np.abs(2 * w - 1), np.clip(2 * w - 1, 0, 1)


def segd(V, a, b):
    d = b - a
    t = np.clip((V - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(V - a - t[:, None] * d, axis=1), (V - a) @ d / np.linalg.norm(d)


def armw(V, kind):
    r, s = segd(V, SH, EL)
    if kind == "pec":
        return 1 - ss(r, 0.02, 0.115)
    if kind == "delt":
        return ss(s, -0.045, 0.06)
    if kind == "kol":
        return ss(s, -0.03, 0.05)
    return np.zeros(len(V))


def weights(V, kind=None, wa=None, leg=0, lin=None):
    W = np.zeros((len(V), len(BONES)))
    y = V[:, 1]
    yt = y + np.where(y > 1.44, 0.45 * (V[:, 2] + 0.02), 0)
    prev = np.ones(len(V))
    ch = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"]
    lev = [inv(J(b)[1]) for b in ch]
    for i in range(5):
        h = [0.05, 0.05, 0.06, 0.045, 0.03][i]
        g = ss(yt, lev[i + 1] - h, lev[i + 1] + h)
        W[:, BI[ch[i]]] = prev * (1 - g)
        prev = prev * g
    W[:, BI["head"]] = prev
    if wa is None:
        wa = armw(V, kind)
    if (wa > 0).any():
        _, s = segd(V, SH, EL)
        _, q = segd(V, EL, WR)
        _, h = segd(V, WR, mid)
        a, b, c = tri(wa)
        # koltuk altından geçen lifler (göğüs, kanat) düz çizgide uzar, ara kemik kullanmaz
        if lin is None:
            lin = 1.0 if kind == "pec" else 0.0
        a = a * (1 - lin) + (1 - wa) * lin
        c = c * (1 - lin) + wa * lin
        b = b * (1 - lin)
        W *= a[:, None]
        W[:, BI["omuz_l"]] = b
        tw = ss(s, 0.06, 0.24)
        e = ss(np.where(s > 0.15, q, -1), -0.045, 0.045)
        e0, e1, e2 = tri(e)
        W[:, BI["kolust_l"]] = c * (1 - tw)
        W[:, BI["upperarm_l"]] = c * tw * e0
        W[:, BI["dirsek_l"]] = c * tw * e1
        tf = np.clip((q - 0.05) / 0.16, 0, 1)
        hw = ss(h, -0.018, 0.018) * (s > 0.2)
        W[:, BI["onkolust_l"]] = c * tw * e2 * (1 - tf)
        W[:, BI["lowerarm_l"]] = c * tw * e2 * tf * (1 - hw)
        H = c * tw * e2 * tf * hw
        # parmaklar
        fs = list(FING)
        D = np.stack([np.min([segd(V, FING[f][i], FING[f][i + 1])[0] for i in range(3)], 0) for f in fs], 1)
        nf = D.argmin(1)
        left = H.copy()
        for k, f in enumerate(fs):
            P = FING[f]
            pr = np.where(nf == k, 1.0, 0)
            for i in range(3):
                d = unit(P[i + 1] - P[i])
                dp = d if i == 0 else unit(d + unit(P[i] - P[i - 1]))
                if i == 0 and f == "thumb":
                    g = ss((V - P[0]) @ d, 0.0, 0.03) * (1 - ss(D[:, k], 0.012, 0.03))
                elif i == 0:
                    g = ss((V - P[0]) @ d, -0.006, 0.014)
                else:
                    g = ss((V - P[i]) @ dp, -0.006, 0.006)
                if i == 0:
                    cur = H * pr * g
                    left -= cur
                else:
                    n = cur * g
                    W[:, BI[f"{f}_0{i}_l"]] = cur - n
                    cur = n
            W[:, BI[f"{f}_03_l"]] = cur
        W[:, BI["hand_l"]] = left
    if leg:
        x = V[:, 0]
        z = V[:, 2]
        front = 0.865 + (x - 0.02) * 0.75
        back = 0.845 + 0 * x
        yl = back + (front - back) * ss(z, -0.06, 0.02)
        w = ss(yl + 0.06 - y, 0, 0.13)
        a, b, c = tri(w)
        k = ss(KN[1] + 0.05 - y, 0, 0.10)
        k0, k1, k2 = tri(k)
        an = ss(AN[1] + 0.045 - y + 0.0 * z, 0, 0.06)
        T = W.sum(1) * 0 + 1
        if leg == 2:
            W *= a[:, None]
        else:
            W *= a[:, None]
        T = 1.0
        W[:, BI["kalca_l"]] = b
        W[:, BI["thigh_l"]] = c * k0
        W[:, BI["dizy_l"]] = c * k1
        W[:, BI["calf_l"]] = c * k2 * (1 - an)
        bl = ss((V - BL) @ unit(fd), -0.012, 0.012)
        W[:, BI["foot_l"]] = c * k2 * an * (1 - bl)
        W[:, BI["ball_l"]] = c * k2 * an * bl
    return W / W.sum(1, keepdims=True)


def warp(V, W):
    o = np.zeros_like(V)
    for i, b in enumerate(BONES):
        m = W[:, i] > 1e-6
        if m.any():
            o[m] += W[m, i : i + 1] * smap(b, V[m])
    return o


def adj(n, F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.vstack([e, e[:, ::-1]])
    M = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr()
    M.data[:] = 1
    return diags(1 / np.maximum(np.asarray(M.sum(1)).ravel(), 1)) @ M


def lap(V, F, k, mask=None, lam=0.5):
    M = adj(len(V), F)
    for _ in range(k):
        n = V + lam * (M @ V - V)
        V = n if mask is None else np.where(mask[:, None], n, V)
    return V


G = [
    "yok",
    "gogus",
    "on_omuz",
    "yan_omuz",
    "arka_omuz",
    "trapez",
    "kanat",
    "ust_sirt",
    "bel",
    "pazu",
    "arka_kol",
    "on_kol",
    "karin",
    "yan_karin",
    "kalca",
    "on_bacak",
    "arka_bacak",
    "ic_bacak",
    "baldir",
    "boyun",
    "kaval",
]
GI = {g: i for i, g in enumerate(G)}
# (ad deseni, bölge, kol ağırlığı türü, bacak)
T = [
    ("part of left pectoralis major", "gogus", "pec", 0),
    ("Left serratus anterior", "yan_karin", None, 0),
    ("Clavicular part of left deltoid", "on_omuz", "delt", 0),
    ("Acromial part of left deltoid", "yan_omuz", "delt", 0),
    ("Spinal part of left deltoid", "arka_omuz", "delt", 0),
    ("part of left trapezius", "trapez", None, 0),
    ("Left (infraspinatus|teres|rhomboid major)", "ust_sirt", "pec", 0),
    ("Left (iliocostalis (lumborum|thoracis)|longissimus thoracis|spinalis thoracis)", "bel", None, 0),
    ("of left biceps brachii|Left brachialis|Left coracobrachialis", "pazu", "kol", 0),
    ("of left triceps brachii|Left anconeus", "arka_kol", "kol", 0),
    (
        "Left (extensor (carpi|digitorum$|digiti minimi|pollicis)|flexor (carpi|digitorum superf|pollicis longus)|abductor pollicis longus|brachioradialis|palmaris longus)|of left (flexor carpi ulnaris|pronator teres)",
        "on_kol",
        "kol",
        0,
    ),
    ("Left external oblique", "karin", None, 0),
    ("Left (gluteus maximus|gluteus medius)|Left tensor fasciae", "kalca", None, 1),
    ("Left iliotibial", "yok", None, 1),
    ("Left (rectus femoris|vastus)", "on_bacak", None, 1),
    ("Left sartorius", "on_bacak", None, 1),
    ("of left biceps femoris|Left semi(membranosus|tendinosus)", "arka_bacak", None, 1),
    ("Left (adductor (longus|magnus|brevis)|gracilis|pectineus)", "ic_bacak", None, 1),
    ("of left gastrocnemius|Left soleus", "baldir", None, 1),
    ("Left calcaneal tendon", "yok", None, 1),
    (
        "Left (tibialis anterior|fibularis (longus|brevis)|extensor (digitorum|hallucis) longus|flexor digitorum longus)",
        "kaval",
        None,
        1,
    ),
    (
        "Left (sternocleidomastoid|sternohyoid|omohyoid|splenius capitis|levator scapulae|scalenus (medius|posterior)|semispinalis capitis)|Left scalenus anterior|Left digastric",
        "boyun",
        None,
        0,
    ),
    ("Left patella$", "yok", None, 1),
    ("Left clavicle$", "yok", None, 0),
]
OUT = []  # (V nötr, F, W, grup, tendon, ad)


def simp(V, F, n):
    if len(F) <= n:
        return V, F
    v, f = fast_simplification.simplify(V.astype("f4"), F.astype("i4"), target_count=int(n))
    return v.astype(float), f.astype(int)


def thick(m, V, N):
    o = V - N * 4e-4
    loc, ir, _ = m.ray.intersects_location(o, -N, multiple_hits=False)
    d = np.zeros(len(V))
    d[ir] = np.linalg.norm(loc - o[ir], axis=1)
    return d


# ---- kanat kası (latissimus): kaynak veride yok, gövde yüzeyine yontulur
def lat():
    under = []
    for p in A["parts"]:
        n = p["name"]
        if re.search(
            r"^Left (serratus|external oblique|iliocostalis|longissimus thoracis|teres major|infraspinatus|external intercostal|spinalis thoracis|scapula$|serratus posterior)|^External intercostal|Left .*rib$|Left hip bone|Left gluteus medius",
            n,
        ):
            under.append(geom(p))
    off = 0
    v = []
    f = []
    for a, b in under:
        v.append(a)
        f.append(b + off)
        off += len(a)
    m = trimesh.Trimesh(np.vstack(v), np.vstack(f), process=False)
    skin = trimesh.Trimesh(*geom(byname["Skin"][0]), process=False)
    nu, nv = 44, 46
    ins = np.array([0.157, 1.338, -0.014])
    # köken eğrisi (açı derece: 180 sırt ortası, 90 yan; y)
    k = np.linspace(0, 1, nv)
    oy = np.interp(k, [0, 0.55, 0.78, 1], [1.245, 1.045, 1.005, 1.045])
    oa = np.interp(k, [0, 0.55, 0.78, 1], [178, 177, 150, 112])
    P = np.zeros((nv, nu, 3))
    C = np.array([0, -0.005])
    ia = np.interp(k, [0, 1], [118, 92])
    iy = np.interp(k, [0, 1], [1.318, 1.285])
    t = np.linspace(0, 1, nu)
    ang = np.zeros((nv, nu))
    yy = np.zeros((nv, nu))
    for j in range(nv):
        s = t
        bow = np.sin(np.pi * s)
        ang[j] = oa[j] + (ia[j] - oa[j]) * s**1.0 + bow * (k[j] * (-10) + 4 * (1 - k[j]))
        yy[j] = oy[j] + (iy[j] - oy[j]) * s ** np.interp(k[j], [0, 0.5, 1], [1.3, 1.0, 0.95])
    a = np.radians(ang)
    D = np.stack([np.sin(a), 0 * a, np.cos(a)], -1).reshape(-1, 3)
    Op = np.c_[np.zeros(D.shape[0]), yy.ravel(), np.full(D.shape[0], -0.02)]
    R = np.zeros(len(D))
    loc, ir, _ = m.ray.intersects_location(Op, D, multiple_hits=True)
    r = np.linalg.norm(loc - Op[ir], axis=1)
    np.maximum.at(R, ir, r)
    R = R.reshape(nv, nu)
    # boşlukları ve çıkıntıları yumuşat
    R = np.where(R < 0.04, np.nan, R)
    med = np.nanmedian(R)
    R = np.where(np.isnan(R), med, R)
    R = gaussian_filter(maximum_filter(median_filter(R, 5), 3), 1.6)
    edge = lambda x, w: ss(x, 0, w)
    tt, kk = np.meshgrid(t, k)
    th = 0.013 * edge(tt - 0.10, 0.45) * edge(kk, 0.16) * edge(1 - kk, 0.14) * (1 + 0.10 * np.sin(kk * np.pi * 7))
    R = R + 0.0005 + th
    Q = Op.reshape(nv, nu, 3) + D.reshape(nv, nu, 3) * R[..., None]
    # son bölüm: pazu kemiğine giden kiriş
    b = ss(tt, 0.80, 1.0)[..., None]
    tgt = ins + np.stack([0 * kk, (0.5 - kk) * 0.030, (kk - 0.5) * 0.012], -1)
    Q = Q * (1 - b) + tgt * b
    idx = np.arange(nv * nu).reshape(nv, nu)
    f = []
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    F = np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    V = Q.reshape(-1, 3)
    ten = (1 - ss(tt, 0.10, 0.34) * 1.0 * (kk >= 0)).ravel()
    ten = np.maximum(ten, ss(tt, 0.9, 1).ravel())
    # üst lifler (T7-T12) trapezin altından etli başlar, alt lifler torakolomber fasyadan
    ten *= np.maximum(ss(kk, 0.12, 0.4).ravel(), 0.25)
    n = trimesh.Trimesh(V, F, process=False)
    if (n.face_normals[:, 2] * 1.0).mean() > 0:
        F = F[:, ::-1]
    global LATW
    LATW = ss(tt, 0.70, 0.98).ravel()
    return V, F, ten


def run():
    for pat, g, kind, leg in T:
        found = 0
        for p in A["parts"]:
            n = p["name"]
            if not re.search(pat, n) or p["system"] in ("arterial", "venous", "nervous"):
                continue
            if re.search("hand|foot", n):
                continue
            found += 1
            V, F = geom(p)
            m = trimesh.Trimesh(V, F, process=False)
            area = m.area
            V, F = simp(V, F, max(260, area * 26000 if "oblique" not in n else 7000))
            m = trimesh.Trimesh(V, F, process=False)
            trimesh.repair.fix_normals(m)
            F = np.array(m.faces)
            N = np.array(m.vertex_normals)
            if "gluteus maximus" in n:
                V = V + N * 0.004
            th = thick(m, V, N)
            th = lap(th[:, None], F, 3)[:, 0]
            c = V - V.mean(0)
            ax = np.linalg.svd(c, full_matrices=False)[2][0]
            t = c @ ax
            t = (t - t.min()) / np.ptp(t)
            if g == "yok":
                ten = np.ones(len(V))
            elif g in ("trapez",):
                ten = (1 - ss(V[:, 0], 0.004, 0.022)) * 0.9
            elif g == "karin":
                x = V[:, 0]
                ten = np.maximum(
                    1 - ss(x, 0.002, 0.010),
                    np.exp(
                        -(((x - np.interp(V[:, 1], [0.88, 1.0, 1.2, 1.3], [0.03, 0.066, 0.075, 0.07])) / 0.0045) ** 2)
                    )
                    * (V[:, 2] > 0.02),
                )
            elif g == "gogus":
                ten = (1 - ss(V[:, 0], 0.004, 0.016)) * 0.9
            elif g in ("ust_sirt", "bel"):
                ten = np.zeros(len(V)) + (g == "bel") * (1 - ss(V[:, 1], 0.95, 1.06)) * 0.9
            else:
                e = 0.09 if g in ("kalca", "yan_karin") else 0.10
                ten = np.maximum(1 - ss(np.minimum(t, 1 - t), 0.02, e + 0.06), 1 - ss(th, 0.0035, 0.0085))
                if "gluteus" in n or "deltoid" in n:
                    ten = (1 - ss(np.minimum(t, 1 - t), 0.0, 0.10)) * 0.8
            W = weights(V, kind, leg=leg)
            OUT.append([V, F, W, g, np.clip(ten, 0, 1), n])
        if not found:
            print("YOK:", pat)
    V, F, ten = lat()
    OUT.append([V, F, weights(V, wa=LATW, lin=1.0), "kanat", ten, "Left latissimus dorsi (yontulmuş)"])
    return OUT


# ---- karın kası kabartması (düz karın: altı bölme) ve kanat kasının trapez altında kalması kaynak uzayında
SEMI = lambda y: np.interp(y, [0.87, 0.93, 1.0, 1.1, 1.2, 1.27], [0.012, 0.036, 0.058, 0.066, 0.066, 0.060])


def rectus(o):
    V, F, W, g, t, n = o
    x, y, z = V.T
    xs = SEMI(y)
    u = x / xs
    front = (z > 0.0) & (u < 1.12)
    rows = [1.215, 1.150, 1.085]
    gap = np.max([np.exp(-(((y - r - 0.010 * u) / 0.0055) ** 2)) for r in rows], 0)
    prof = (
        np.clip(1 - np.abs(2 * np.clip(u, 0, 1) - 1) ** 3.0, 0, 1)
        * (1 - 0.95 * gap)
        * ss(y, 0.90, 1.0)
        * (1 - ss(y, 1.25, 1.29))
    )
    V = V.copy()
    V[:, 2] += np.where(front, 0.0075 * prof, 0)
    t = np.where(
        front,
        np.maximum(np.exp(-(((u - 1.02) / 0.07) ** 2)), np.maximum(1 - ss(x, 0.002, 0.009), gap * 0.75 * (u < 1))),
        0,
    )
    t = np.maximum(t, (1 - ss(y, 0.875, 0.93)) * 0.8 * (z > 0))
    f = (u[F].mean(1) < 1.02) & (z[F].min(1) > 0)
    o1 = [V, F, W, "yan_karin", t, n]
    o2 = [V, F[f], W, "karin", t, n]
    o1[1] = F[~f]
    return [o1, o2]


def clean(V, F, *a):
    i = np.unique(F)
    r = -np.ones(len(V), int)
    r[i] = np.arange(len(i))
    return (V[i], r[F]) + tuple(q[i] for q in a)


O = run()
trap = trimesh.util.concatenate(
    [trimesh.Trimesh(*geom(p), process=False) for p in A["parts"] if "left trapezius" in p["name"]]
)
P = []
for o in O:
    if "external oblique" in o[5]:
        P += rectus(o)
    elif o[3] == "kanat":
        V = o[0]
        C = np.c_[np.zeros(len(V)), V[:, 1], np.full(len(V), -0.02)]
        d = V - C
        r = np.linalg.norm(d, axis=1)
        d /= r[:, None]
        loc, ir, _ = trap.ray.intersects_location(C, d, multiple_hits=False)
        R = np.full(len(V), 9.0)
        R[ir] = np.linalg.norm(loc - C[ir], axis=1)
        # trapezin altına gir: kenara doğru yumuşak
        lim = R - 0.0025
        nv, nu = 44 + 2, 44
        Lm = lim.reshape(nv, nu)
        dd = np.clip(r.reshape(nv, nu) - Lm, 0, 0.03)
        dd = np.maximum(dd, gaussian_filter(minimum_filter(-dd, 3) * -1, 1.2))
        o[0] = C + d * (r - dd.ravel())[:, None]
        # bel: torakolomber fasyanın altındaki kaslar; aynı yüzeyin alt-iç bölümü boyanır
        kk, tt = np.meshgrid(np.linspace(0, 1, nv), np.linspace(0, 1, nu), indexing="ij")
        bel = ((kk > 0.30) & (tt < 0.30 - 0.12 * np.abs(kk - 0.6))).ravel()
        F = o[1]
        fb = bel[F].all(1)
        t2 = o[4].copy()
        t2 = np.maximum(1 - ss(V[:, 0], 0.004, 0.02), 0.45)
        P.append([o[0], F[~fb], o[2], "kanat", o[4], o[5]])
        P.append([o[0], F[fb], o[2], "bel", t2, o[5]])
    else:
        P.append(o)
MV = []
MF = []
MW = []
MG = []
MT = []
off = 0
KB = [b for b in BONES if b not in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head")]
ALL = BONES + [b[:-2] + "_r" for b in KB]
AI = {b: i for i, b in enumerate(ALL)}
mir = [AI[b[:-2] + "_r"] if b in KB else AI[b] for b in BONES]
for V, F, W, g, t, n in P:
    X = warp(V, W)
    # el ve ayak içinde kalan kiriş uçlarını at
    hand = W[:, [BI[b] for b in BONES if b == "hand_l" or b[:-5] in FING]].sum(1)
    foot = W[:, BI["foot_l"]] + W[:, BI["ball_l"]]
    F = F[(hand[F].max(1) < 0.6) & (foot[F].max(1) < 0.45)]
    X, F, W, t = clean(X, F, W, t)
    for s in (1, -1):
        w = np.zeros((len(X), len(ALL)))
        if s > 0:
            w[:, : len(BONES)] = W
        else:
            for i, j in enumerate(mir):
                w[:, j] += W[:, i]
        MV.append(X * [s, 1, 1])
        MF.append((F if s > 0 else F[:, ::-1]) + off)
        MW.append(w)
        MG += [GI[g]] * len(X)
        MT.append(t)
        off += len(X)
MV = np.vstack(MV)
MF = np.vstack(MF)
MW = np.vstack(MW)
MG = np.array(MG)
MT = np.hstack(MT)
mus = trimesh.Trimesh(MV, MF, process=False)
print("kas", len(MV), len(MF))
# ---- taban deri: baş, el, ayak görünür; gerisi kasların altında fasya
V, F = geom(byname["Skin"][0])
m = trimesh.Trimesh(V, F, process=False)
rng = np.random.default_rng(0)
# kaynak deri iki katlı (2 mm): dışarıyı görebilen yüzler dış kattır
esc = np.zeros(len(F))
C = m.triangles_center + m.face_normals * 2e-4
for _ in range(60):
    d_ = unit(unit(rng.normal(size=C.shape)) + m.face_normals * 1.01)
    esc += ~m.ray.intersects_any(C, d_)
of = esc >= 4
AD = m.face_adjacency
for _ in range(6):  # komşu çoğunluğu
    n1 = np.bincount(AD.ravel(), minlength=len(F))
    k1 = np.bincount(AD[:, 0], of[AD[:, 1]], len(F)) + np.bincount(AD[:, 1], of[AD[:, 0]], len(F))
    of = np.where(k1 * 2 > n1, True, np.where(k1 * 2 < n1, False, of))
F = F[of]
V, F = clean(V, F)
cc = trimesh.graph.connected_component_labels(trimesh.Trimesh(V, F, process=False).edges_unique, len(V))
keep = cc == np.bincount(cc).argmax()
F = F[keep[F].all(1)]
V, F = clean(V, F)
print("dış deri", len(V), len(F))
v, f = fast_simplification.simplify(V.astype("f4"), F.astype("i4"), target_count=19000)
V, F = clean(v.astype(float), f.astype(int))
# cinsel bölge: çevresinden gerilen düz yüzey
x, y, z = V.T
gen = (np.abs(x) < 0.040) & (y > 0.74) & (y < 0.90) & (z > -0.03)
gen |= (np.abs(x) < 0.055) & (y > 0.75) & (y < 0.90) & (z > 0.035)
E0 = trimesh.Trimesh(V, F, process=False).edges_unique
M = adj(len(V), F).tocsr()
I = np.where(gen)[0]
K = np.where(~gen)[0]
Lp = (eye(len(V)) - M).tocsr()
V[I] = spsolve(Lp[I][:, I].tocsc(), -(Lp[I][:, K] @ V[K]))
side = np.where(V[:, 0] < 0, -1, 1)
Ls = np.c_[np.abs(V[:, 0]), V[:, 1:]]
low = Ls[:, 1] < 1.19
e = E0[low[E0].all(1)]
cc = trimesh.graph.connected_component_labels(e, len(V))
arm = np.zeros(len(V), bool)
for c in np.unique(cc[(Ls[:, 0] > 0.27) & (Ls[:, 1] < 0.9)]):
    arm |= cc == c
arm &= low
r, s = segd(Ls, SH, EL)
wa = np.where(arm, 1, np.where(low, 0, (1 - ss(r, 0.05, 0.12)) * ss(s, -0.05, 0.06)))
wa = lap(wa[:, None], F, 8)[:, 0]
W = weights(Ls, wa=wa, leg=1, lin=np.where(arm, 0, ss(s, 0, 0.05)))
W = np.where(arm[:, None], weights(Ls, wa=np.ones(len(Ls))), W)
W = lap(W, F, 3)
X = warp(Ls, W)
X[:, 0] *= side
X = lap(X, F, 2, mask=(V[:, 1] < 1.5) & (V[:, 1] > 0.09) & ~(arm & (V[:, 1] < 0.90)))
w = np.zeros((len(X), len(ALL)))
q = side > 0
w[q, : len(BONES)] = W[q]
for i, j in enumerate(mir):
    w[~q, j] += W[~q, i]
W = w
sm = trimesh.Trimesh(X, F, process=False)
N = np.array(sm.vertex_normals)
hb = [i for i, b in enumerate(ALL) if b.startswith("hand") or b.split("_")[0] in FING]
fb = [i for i, b in enumerate(ALL) if b.startswith(("foot", "ball"))]
exp_ = np.clip(ss(W[:, hb].sum(1), 0.25, 0.8) + ss(W[:, fb].sum(1), 0.35, 0.9) + ss(W[:, AI["head"]], 0.35, 0.9), 0, 1)
UP = 0.014
loc, ir, it = mus.ray.intersects_location(X + N * UP, -N, multiple_hits=False)
d = np.full(len(X), np.nan)
d[ir] = np.linalg.norm(loc - (X + N * UP)[ir], axis=1) - UP
hit = np.zeros(len(X), bool)
hit[ir] = True
hit &= ~(d > 0.045)
d[~hit] = np.nan
# ağırlık: üstündeki kasla birlikte bükülsün
HW = np.zeros_like(W)
bc = trimesh.triangles.points_to_barycentric(mus.triangles[it], loc)
HW[ir] = (MW[MF[it]] * bc[..., None]).sum(1)
kk_ = [
    i
    for i, b in enumerate(ALL)
    if b.split("_")[0] in FING or b.split("_")[0] in ("hand", "lowerarm", "onkolust", "upperarm", "kolust", "dirsek")
]
yanlis = hit & (np.abs(HW[:, kk_].sum(1) - W[:, kk_].sum(1)) > 0.5) & (Ls[:, 1] < 1.2)
print("yanlış isabet", yanlis.sum())
hit &= ~yanlis
d[~hit] = np.nan
mix = (hit * (1 - exp_))[:, None]
W = W * (1 - mix) + HW * mix
W = lap(W, F, 4, mask=exp_ < 0.98)
W /= W.sum(1, keepdims=True)
# derinlik: isabet almayanlar komşusundan
M_ = adj(len(X), F)
dk = np.where(hit, d, 0.0)
kk = hit.astype(float)
for _ in range(25):
    n_ = M_ @ dk
    q_ = M_ @ kk
    dk = np.where(hit, d, n_ / np.maximum(q_, 1e-9))
    kk = np.where(hit, 1.0, (q_ > 1e-6) * 1.0)
dk = np.clip(dk, 0, 0.03)
g_ = np.maximum(lap(dk[:, None], F, 8)[:, 0], np.where(hit, dk, 0)) + 0.0075
g_ = lap(g_[:, None], F, 2)[:, 0]
ti = trimesh.Trimesh(X, F, process=False).ray.intersects_location(X - N * 5e-4, -N, multiple_hits=False)
tk = np.full(len(X), 0.1)
tk[ti[1]] = np.linalg.norm(ti[0] - X[ti[1]], axis=1)
g_ = np.minimum(g_, np.maximum(0.30 * lap(tk[:, None], F, 6)[:, 0], 0.004))
kl = np.zeros(len(X))
kl[ir] = MG[MF[it, 0]] == GI["kalca"]
kl *= hit
g_ = g_ + 0.012 * lap(kl[:, None], F, 3)[:, 0] * (1 - exp_)
ENV = (X - N * (np.clip(np.nan_to_num(d, nan=0), -0.006, 0.03) * (1 - exp_))[:, None] * 0.9, F.copy(), W.copy())
X = X - N * (g_ * (1 - exp_))[:, None]
gd = gen.copy()
for _ in range(3):
    gd |= (adj(len(X), F) @ gd.astype(float)) > 0
X = lap(X, F, 400, mask=gd, lam=0.8)
for _ in range(6):  # taban kasın dışına taşan yerde biraz daha içeri
    nn = np.array(trimesh.Trimesh(X, F, process=False).vertex_normals)
    _l, r1, _t = mus.ray.intersects_location(X, nn, multiple_hits=False)
    cov = np.zeros(len(X), bool)
    cov[r1[np.linalg.norm(_l - X[r1], axis=1) < 0.035]] = True
    bad = hit & ~cov & (exp_ < 0.05)
    X = X - N * (lap(bad.astype(float)[:, None], F, 2) * 0.006)
print("taşan", bad.sum())
gs = lap(gd.astype(float)[:, None], F, 10)[:, 0]
X[:, 2] -= 0.020 * gs * (V[:, 2] > -0.03)
ex = exp_
# koltuk altı: kaynak deride kol gövdeye yapışık, açılınca perde oluyor; aradaki yüzleri at
aw = W[
    :,
    [
        i
        for i, b in enumerate(ALL)
        if b.split("_")[0] in ("omuz", "kolust", "upperarm", "dirsek", "onkolust", "lowerarm")
    ],
].sum(1)
_, sa = segd(Ls, SH, EL)
ax = SH[0] + (EL - SH)[0] * np.clip(sa / np.linalg.norm(EL - SH), 0, 1)
ff = F
web = (
    (sa[ff].max(1) > 0.045)
    & (Ls[ff, 0].mean(1) < ax[ff].mean(1) + 0.01)
    & (((aw[ff] > 0.06) & (aw[ff] < 0.94)).any(1) | (np.ptp(aw[ff], axis=1) > 0.3))
)
print("perde", web.sum())
F = F[~web]
kw = np.stack(
    [
        W[
            :,
            [
                i
                for i, b in enumerate(ALL)
                if (
                    b.split("_")[0] in FING
                    or b.split("_")[0] in ("hand", "lowerarm", "onkolust", "upperarm", "kolust", "dirsek")
                )
                and b.endswith(y)
            ],
        ].sum(1)
        for y in ("_l", "_r")
    ],
    1,
)
kot = (np.ptp(kw[F], axis=1).max(1) > 0.45) & (Ls[F, 1].mean(1) < 1.22)
F = F[~kot]
print("taban", len(X), len(F))


# gözler
def eye_(c):
    m = trimesh.creation.icosphere(subdivisions=2, radius=0.0125)
    return m.vertices + c, m.faces


parts = [(X, F, W, np.zeros(len(X)), 0.72 * np.ones(len(X)) + 0.28 * (1 - ex))]
hw = np.zeros((1, len(ALL)))
hw[0, AI["head"]] = 1
for s_ in (1, -1):
    a, b = eye_(headm(np.array([[0.031 * s_, 1.598, 0.0555]]))[0])
    parts.append((np.array(a), np.array(b), np.repeat(hw, len(a), 0), np.zeros(len(a)), np.full(len(a), 0.95)))
off = 0
AV = []
AF = []
AW = []
AG = []
AT = []
for a, b, c, g, t in parts + [(MV, MF, MW, MG, MT)]:
    AV.append(a)
    AF.append(b + off)
    AW.append(c)
    AG.append(g)
    AT.append(t)
    off += len(a)
AV = np.vstack(AV)
AF = np.vstack(AF)
AW = np.vstack(AW)
AG = np.hstack(AG).astype(int)
AT = np.hstack(AT)
# ---- görünmeyen yüzleri at + oyuk gölgesi (AO)
rng = np.random.default_rng(1)


def ao(V, N, n=48, mx=0.05):
    m = trimesh.Trimesh(AV, AF, process=False)
    hit = np.zeros(len(V))
    for _ in range(n):
        d = rng.normal(size=V.shape)
        d = unit(d)
        d = unit(d + N * 1.02)
        o = V + N * 0.0012
        loc, ir, _t = m.ray.intersects_location(o, d, multiple_hits=False)
        l = np.linalg.norm(loc - o[ir], axis=1)
        np.add.at(hit, ir, np.clip(1 - l / mx, 0, 1) ** 0.5)
    return 1 - hit / n


kolk = [
    i
    for i, b in enumerate(ALL)
    if b.split("_")[0] in ("kolust", "upperarm", "dirsek", "onkolust", "lowerarm", "hand") or b.split("_")[0] in FING
]
fk = AW[:, kolk].sum(1)[AF].min(1) > 0.5  # kol yüzleri: gövdeyle birbirini gizlemesin (kol kalkınca açılır)


def gor(sec, n=40):
    m = trimesh.Trimesh(AV, AF[sec], process=False)
    C = m.triangles_center
    N_ = m.face_normals
    h = np.zeros(len(C))
    for _ in range(n):
        d = unit(unit(rng.normal(size=C.shape)) + N_ * 1.02)
        o = C + N_ * 0.0012
        loc, ir, _t = m.ray.intersects_location(o, d, multiple_hits=False)
        l = np.linalg.norm(loc - o[ir], axis=1)
        np.add.at(h, ir, np.clip(1 - l / 0.25, 0, 1) ** 0.5)
    return 1 - h / n


fa = np.zeros(len(AF))
fa[fk] = gor(fk)
fa[~fk] = gor(~fk)
fa[np.isin(AG[AF[:, 0]], [GI["kanat"], GI["bel"], GI["kalca"]])] = 1
fv = np.maximum(fa, 0)
isb = AF.max(1) < len(parts[0][0])
keepf = (fv > 0.17) | (isb)
print("görünen", keepf.sum(), "/", len(AF))
AF = AF[keepf]
AV, AF, AW, AG, AT = clean(AV, AF, AW, AG, AT)
m = trimesh.Trimesh(AV, AF, process=False)
N = np.array(m.vertex_normals)
O_ = ao(AV, N, 96, 0.045)
o3 = lap(O_[:, None], AF, 4)[:, 0]
O_ = np.where(AG == 0, o3, lap(O_[:, None], AF, 1)[:, 0])
gp = (np.abs(AV[:, 0]) < 0.05) & (AV[:, 1] > 0.79) & (AV[:, 1] < 0.94) & (AV[:, 2] > -0.02) & (AG == 0)
O_[gp] = np.clip(O_[gp], 0.75, 1)
print("toplam", len(AV), len(AF))
# ---- GLB
# iskelet: yayındaki modelden, yardımcı kemikler ve ağ çıkarılarak
ham = MODEL.read_bytes()
J_ = json.loads(ham[20 : 20 + struct.unpack("<I", ham[12:16])[0]])
YK = ("omuz", "kolust", "dirsek", "onkolust", "kalca", "dizy")
yk = {i for i, n in enumerate(J_["nodes"]) if n["name"].split("_")[0] in YK}
assert not yk or min(yk) == len(J_["nodes"]) - len(yk)  # yardımcılar listenin sonunda
J_["skins"][0]["joints"] = [j for j in J_["skins"][0]["joints"] if j not in yk]
J_["nodes"] = J_["nodes"][: len(J_["nodes"]) - len(yk)]
for n in J_["nodes"]:
    if "children" in n:
        n["children"] = [c for c in n["children"] if c not in yk]
nodes = [{k: v for k, v in n.items() if k not in ("mesh", "skin")} for n in J_["nodes"]]
ni = {n["name"]: i for i, n in enumerate(nodes)}
HEL = [h for h in ALL if h.split("_")[0] in YK]
JP = {
    "omuz": "upperarm",
    "kolust": "upperarm",
    "dirsek": "lowerarm",
    "onkolust": "lowerarm",
    "kalca": "thigh",
    "dizy": "calf",
}
for h in HEL:
    ni[h] = len(nodes)
    nodes.append({"name": h})
    nodes[ni["root"]].setdefault("children", []).append(ni[h])
nodes[ni["Mannequin"]].update(mesh=0, skin=0)


def wn(b):
    if b in HEL:
        M = np.eye(4)
        M[:3, 3] = J(JP[b.split("_")[0]] + b[-2:])
        return M
    return NEU[b]


orj = [J_["nodes"][j]["name"] for j in J_["skins"][0]["joints"]]
JN = orj + HEL
ibm = np.stack([np.linalg.inv(wn(b)).T for b in JN]).astype("<f4")


def yaz(yol, V, N, F, W, kas=None):
    ix = np.argsort(-W, 1)[:, :4]
    ww = np.take_along_axis(W, ix, 1)
    ww /= ww.sum(1, keepdims=True)
    qw = np.floor(ww * 255 + 1e-6).astype(int)
    qw[:, 0] += 255 - qw.sum(1)
    cm = np.array([JN.index(b) for b in ALL])
    jx = np.where(qw > 0, cm[ix], 0)
    bufs = []
    bv = []
    acc = []

    def add(a, ty, ct, target=None, norm=False, mm=False, stride=None):
        raw = a.tobytes()
        o = sum(map(len, bufs))
        raw += b"\0" * (-len(raw) % 4)
        bufs.append(raw)
        d = dict(buffer=0, byteOffset=o, byteLength=len(raw))
        if target:
            d["target"] = target
        if stride:
            d["byteStride"] = stride
        bv.append(d)
        x = dict(bufferView=len(bv) - 1, componentType=ct, count=len(a) if ty != "SCALAR" else a.size, type=ty)
        if norm:
            x["normalized"] = True
        if mm:
            x["min"] = a.min(0).tolist()
            x["max"] = a.max(0).tolist()
        acc.append(x)
        return len(acc) - 1

    at = dict(POSITION=add(V.astype("<f4"), "VEC3", 5126, 34962, mm=True))
    ext = {}
    if kas is None:
        at["NORMAL"] = add(N.astype("<f4"), "VEC3", 5126, 34962)
    else:
        at["NORMAL"] = add(np.c_[np.round(N * 127), np.zeros(len(N))].astype("i1"), "VEC3", 5120, 34962, True, stride=4)
        ext = dict(extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"])
    at["JOINTS_0"] = add(jx.astype("u1"), "VEC4", 5121, 34962)
    at["WEIGHTS_0"] = (
        add(qw.astype("u1"), "VEC4", 5121, 34962, True)
        if kas is not None
        else add((qw / 255).astype("<f4"), "VEC4", 5126, 34962)
    )
    if kas is not None:
        at["_KAS"] = add(kas.astype("u1"), "VEC4", 5121, 34962)
    fi = add(F.astype("<u2").ravel(), "SCALAR", 5123, 34963)
    assert len(V) < 65536
    im = add(ibm.reshape(-1, 16), "MAT4", 5126)
    G_ = dict(
        asset=dict(
            version="2.0",
            generator="AtaFit scripts/kas_modeli.py",
            copyright="BodyParts3D (c) The Database Center for Life Science, CC BY 4.0 (uyarlandi); iskelet: Mesh2Motion, CC0",
        ),
        scene=0,
        scenes=J_["scenes"],
        nodes=nodes,
        meshes=[
            dict(name="kasli_insan", extras=dict(bolgeler=G), primitives=[dict(attributes=at, indices=fi, material=0)])
        ],
        materials=[dict(name="kas", pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.6))],
        skins=[dict(joints=[ni[b] for b in JN], inverseBindMatrices=im, skeleton=ni["root"])],
        accessors=acc,
        bufferViews=bv,
        buffers=[dict(byteLength=sum(map(len, bufs)))],
        **ext,
    )
    j = json.dumps(G_, separators=(",", ":"), ensure_ascii=False).encode()
    j += b" " * (-len(j) % 4)
    B = b"".join(bufs)
    open(yol, "wb").write(
        struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(B))
        + struct.pack("<II", len(j), 0x4E4F534A)
        + j
        + struct.pack("<II", len(B), 0x4E4942)
        + B
    )
    print(yol, (28 + len(j) + len(B)) / 1e6)


yaz(MODEL, AV, N, AF, AW, np.c_[AG, np.round(AT * 255), np.round(np.clip(O_, 0, 1) * 255), 0 * AG])
eV, eF, eW = ENV
em = trimesh.Trimesh(eV, eF, process=False)
eF = np.array(em.faces)
print("kabuk kapalı", em.is_watertight)
ed = np.sort(np.vstack([eF[:, [0, 1]], eF[:, [1, 2]], eF[:, [2, 0]]]), 1)
uu, cn = np.unique(ed, axis=0, return_counts=True)
print("açık kenar", (cn == 1).sum())
be = uu[cn == 1]
if len(be):  # kalan delikler: her halkaya orta nokta
    lb = trimesh.graph.connected_component_labels(be, len(eV))
    dire = set(map(tuple, np.vstack([eF[:, [0, 1]], eF[:, [1, 2]], eF[:, [2, 0]]]).tolist()))
    for l in np.unique(lb[be[:, 0]]):
        q = be[lb[be[:, 0]] == l]
        vs = np.unique(q)
        eV = np.vstack([eV, eV[vs].mean(0)])
        eW = np.vstack([eW, eW[vs].mean(0)])
        c_ = len(eV) - 1
        eF = np.vstack([eF, [[b, a, c_] if (a, b) in dire else [a, b, c_] for a, b in q.tolist()]])
yaz(KOK / "tests" / "veri" / "govde.glb", eV, np.array(trimesh.Trimesh(eV, eF, process=False).vertex_normals), eF, eW)
