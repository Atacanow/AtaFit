"""İdman takibi: kaydedilen setlerden bir sonraki seansın ağırlığını önerir (çift ilerleme).

Kural (Plotkin ve ark. 2022: tekrar artırmak da ağırlık artırmak da benzer büyüme sağlıyor):
- Setlerin hepsi tekrar aralığının üst sınırına ulaştıysa ağırlığı artır; yeni ağırlıkta alt sınıra inilemeyecekse
  (Epley tahmini) önce aynı ağırlıkla tekrarı biraz daha artır.
- En zayıf set alt sınırın altında kaldıysa aynı ağırlıkta kal; açık büyükse ya da iki seans sürerse ağırlığı
  alt sınıra yetecek kadar azalt.
- Arada ise aynı ağırlıkla tekrar ekle.
- 5 haftalık döngüde tükenişe kalan tekrar hedefi haftadan haftaya değiştiği için beklenti bu farkla kaydırılır.
- Deload haftasında setler yarıya iner (2 → 1, 3 → 2), ağırlık aynı kalır.
Artış: 20 kg altı 1 kg, 20-40 kg 2 kg, üstü 2,5 kg; 60 kg üstündeki alt vücut çok eklemli hareketlerde 5 kg.
Simülasyon testi: scripts/simulasyon_testi.py --bolum takip
Aynı kural tarayıcıda da çalışır (docs/yerel.js); tests/test_atafit.py ikisini karşılaştırır.
"""
import math
import re

from . import denetim

ALT_VUCUT = ("ön bacak", "arka bacak", "kalça")


def ondalik(x, basamak=2):
    return math.floor(x * 10 ** basamak + 0.5) / 10 ** basamak


def yaz(x):
    return f"{ondalik(x):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def aralik_coz(tekrar):
    """'8-12' -> (8, 12); tek sayı '5' -> (5, 5) (kendi programında 5x5 gibi); başka metin -> None"""
    m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", str(tekrar))
    return (int(m.group(1)), int(m.group(2) or m.group(1))) if m else None


def _aralik_metni(alt, ust):
    return f"{alt}" if alt == ust else f"{alt}-{ust}"


def e1rm(kg, tekrar):
    """Tahmini 1 tekrar maksimum (Epley): kg x (1 + tekrar / 30)."""
    return ondalik(kg * (1 + tekrar / 30), 1) if kg > 0 and tekrar > 0 else 0


def artis(hareket, kg):
    if kg < 20:
        return 1.0
    if kg < 40:
        return 2.0
    kayit = denetim.KAS_KATKI.get(hareket)
    if kg >= 60 and kayit and kayit[0] == "cok" and any(kayit[1].get(k, 0) >= 1 for k in ALT_VUCUT):
        return 5.0
    return 2.5


def _gecerli(seans):
    return [s for s in seans or [] if (s.get("kg") or 0) > 0 and (s.get("tekrar") or 0) > 0]


def ilerleme_oner(hareket, tekrar, gecmis, deload=False, rir=2, set_sayisi=None):
    """Bir sonraki seansın ağırlık önerisi.

    gecmis: bu hareketin deload dışı seansları, en yeniden eskiye:
        [{"rir": 2, "setler": [{"kg": 80, "tekrar": 6}, ...]}, ...]
    rir: bu haftanın tükenişe kalan tekrar hedefi (5 haftalık döngüden). Geçen seansın hedefi farklıysa
    tekrar beklentisi o kadar kaydırılır: döngünün yeni haftasında tükenişe yaklaşınca tekrar doğal olarak artar.
    """
    aralik = aralik_coz(tekrar)
    seanslar = []
    for x in gecmis or []:
        setler = _gecerli(x.get("setler"))
        if setler:
            seanslar.append((x.get("rir", rir), setler))
    if not seanslar:
        hedef = f"{_aralik_metni(*aralik)} tekrar" if aralik else "tükenişe kadar"
        return {"durum": "ilk", "kg": None, "set": None,
                "mesaj": f"İlk kayıt: {hedef} yapıp tükenişe {rir} tekrar kalacağın bir ağırlık seç."}
    rir_son, son = seanslar[0]
    kg_son = max(s["kg"] for s in son)
    calisan = [s for s in son if s["kg"] == kg_son]
    en_cok = max(s["tekrar"] for s in calisan)
    if deload:
        # hafif hafta (program metniyle aynı): setler yarıya iner (2 → 1, 3 → 2), ağırlık aynı kalır, tekrar
        # sayısı geçen seferki en iyi sete göre tükenişe en az 3 tekrar kalacak kadar
        set_d = max(1, -(-int(set_sayisi or 2) // 2))
        alt = max(1, en_cok + rir_son - 3)
        alt = min(aralik[0], alt) if aralik else alt
        return {"durum": "deload", "kg": ondalik(kg_son), "set": set_d,
                "mesaj": f"Hafif hafta: {set_d} set, {yaz(kg_son)} kg ile {alt} tekrar. Ağırlık aynı, tükenişe "
                         f"en az 3 tekrar kala bitir."}
    if not aralik:
        return {"durum": "tukenis", "kg": ondalik(kg_son), "set": None,
                "mesaj": f"{yaz(kg_son)} kg ile geçen seferki {en_cok} tekrarı geçmeyi dene."}
    alt, ust = aralik
    fark = rir_son - rir
    tahmin = min(s["tekrar"] for s in calisan) + fark          # bu hafta en zayıf setten beklenen tekrar
    # her setin tükenişe kadar tahmini 1RM'si (Epley); en zayıf set yorgunluğu da içerir
    e1 = min(s["kg"] * (1 + (s["tekrar"] + rir_son) / 30) for s in calisan)
    adim = artis(hareket, kg_son)
    if tahmin >= ust:
        kg = ondalik(kg_son + adim)
        if 30 * (e1 / kg - 1) - rir >= alt:
            return {"durum": "artir", "kg": kg, "set": None,
                    "mesaj": f"Geçen sefer {yaz(kg_son)} kg ile bütün setlerde {ust} tekrara ulaştın. "
                             f"Bugün {yaz(kg)} kg dene; {alt} tekrardan başlaman normal."}
        return {"durum": "tekrar", "kg": ondalik(kg_son), "set": None,
                "mesaj": f"{yaz(kg)} kg bu harekette büyük bir sıçrama. {yaz(kg_son)} kg ile bütün setlerde "
                         f"{ust + 2} tekrara çık, sonra ağırlığı artır."}
    if tahmin < alt:
        hedef = ondalik(max(math.floor(e1 / (1 + (alt + rir) / 30) / adim) * adim, adim))
        onceki = [s for s in (seanslar[1][1] if len(seanslar) > 1 else []) if s["kg"] == kg_son]
        tekrarlayan = bool(onceki) and min(s["tekrar"] for s in onceki) + seanslar[1][0] - rir < alt
        if hedef < kg_son and (tahmin <= alt - 2 or tekrarlayan):
            return {"durum": "azalt", "kg": hedef, "set": None,
                    "mesaj": f"Bu hafta hedefin tükenişe {rir} tekrar kala; {yaz(kg_son)} kg ile {alt} tekrara "
                             f"ulaşman zor görünüyor. {yaz(hedef)} kg ile {_aralik_metni(alt, ust)} tekrar yap."}
        return {"durum": "koru", "kg": ondalik(kg_son), "set": None,
                "mesaj": f"{yaz(kg_son)} kg'da kal; bu sefer bütün setlerde en az {alt} tekrar hedefle."}
    return {"durum": "tekrar", "kg": ondalik(kg_son), "set": None,
            "mesaj": f"{yaz(kg_son)} kg ile bir tekrar daha ekle. Bütün setler {ust} tekrara gelince ağırlığı artırırsın."}
