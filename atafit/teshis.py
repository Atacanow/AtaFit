"""Haftalık yoklama ve "Neden ilerlemiyorum?" teşhisi.

Kişinin set kayıtlarına ve haftada bir verdiği kısa cevaplara bakar; sabit bir neden tablosunda ilk uyan satır ana
nedendir. Önce toparlanma ve düzen (yorgunluk, eksik seans, uyku, stres, diyet), sonra program: yorgun, uykusuz,
stresli ya da kilo veren kişiye set eklenmez (Meeusen 2013: düşüşü antrenmana bağlamadan önce bunları dışla).

Kuvvet endeksi: hareketlerin haftalık en iyi tahmini 1RM'inin (Epley) log değişimlerinin ortalaması, zincirleme.
Hareket ya da tekrar aralığı değişince sıçramaz; hafif hafta ve "hastaydım" haftası girmez. Haftalar takvim haftası
(pazartesi başlar), yalnız biten haftalar sayılır.

Pencere uzunlukları ve eşikler (ESIK) AtaFit'in kararıdır, bir makaleden gelmez. Kendiliğinden "ilerlemiyorsun" uyarısı
yalnız bir yıldan az deneyimde çıkar: sonrasında yavaş ilerleme ölçüm oynamasından ayrılamıyor.
Aynı kurallar docs/yerel.js'te (teshis* işlevleri); tests/test_teshis.py ikisini karşılaştırır.
"""
import math
from datetime import date, timedelta

from . import denetim, kendi, program as program_mod, takip

ESIK = {
    "yontem_ust": 12,        # endekse giren en yüksek tekrar aralığı (üstünde 1RM tahmini güvenilmez)
    "tekrar_ust": 15,        # tek sette bundan çok tekrar 1RM tahminine girmez
    "aktif": 3,              # hareket son kaç kayıtlı haftada yapıldıysa endekste sayılır
    "ara": 3,                # bu kadar hafta hiç antrenman yoksa endeks yeniden başlar
    "aktif_en_az": 4,        # kendiliğinden uyarı için endekste en az hareket
    "dusus": 0.05, "dusus_hafta": 3, "dusus_onceki": 9,
    "durma_hafta": 12, "durma_kayit": 8, "durma_deneyim": 1,
    "taze": 2,               # son kayıt bu kadar haftadan eskiyse uyarı yok
    "pencere": 4,            # yoklama, katılım ve müdahale penceresi (hafta)
    "yoklama_yeter": 2,
    "katilim": 0.75, "yorgun": 4, "stres": 4, "uyku": 1, "hafta": 2,
    "kilo_hiz": 0.01, "kilo_kayit": 3, "uzun_diyet": 10, "uzun_diyet_pencere": 12,
    "kayit": 4, "artir_hafta": 8, "artir": 2, "az": 10, "monoton": 8, "monoton_deneyim": 1,
    "sonuc_hafta": 8, "sonuc_kucuk": 2,
    "gerileme": 3,           # 12 haftada bu yüzdeden çok azalma "normal hız" sayılmaz
}
UYKU = ["6 saatten az", "6-7 saat", "7-8 saat", "8 saatten fazla"]
KILO_YON = {"ver": "Veriyorum", "koru": "Koruyorum", "al": "Alıyorum"}
RIR = ["Tükendim", "1-2 kala", "3+ kala"]

# Sıra önemli: ilk uyan ana neden. set_yok: bu neden varken set ekleyen öneri çıkmaz
NEDENLER = {
    "guvenlik": dict(
        baslik="Önce sağlığın", set_yok=True, kaynak=["mountjoy2023", "meeusen2013"],
        ozet="Uzun ya da hızlı kilo verirken kuvvetin düşüyor ve yorgunsun.",
        yapilacak=["Bunu bir spor hekimi ya da diyetisyenle konuş.", "O zamana kadar programa set ekleme."]),
    "yorgunluk": dict(
        baslik="Toparlanamıyorsun", set_yok=True, kaynak=["grandou2020", "meeusen2013", "bell2023"],
        ozet="Kuvvetin düşüyor ve yorgunsun. İkisi birlikteyse önce dinlenmek gerekir.",
        yapilacak=["Bu haftayı hafif hafta yap: setler yarıya iner, ağırlık aynı kalır.",
                   "Yemeğine ve uykuna bak; hastaysan önce iyileş."],
        hafifte=["Hafif haftadasın: setleri yarıda tut, tükenişe en az 3 tekrar kala bitir.",
                 "Hafta bitince hâlâ yorgunsan yeniden sor."],
        sonra=["Hafif haftadan sonra da sürüyor: bir döngü boyunca her hareketten 1 set az yap.",
               "İki hafta içinde düzelmezse hekime görün."]),
    "katilim": dict(
        baslik="Seansların eksik", set_yok=False, kaynak=["bosquet2013", "spiering2021"],
        ozet="Planladığın seansların dörtte birinden fazlası yapılmamış. Sorun programda değil, düzende.",
        yapilacak=["Programı değiştirme; önce 4 hafta düzenli yap."]),
    "uyku": dict(
        baslik="Az uyuyorsun", set_yok=True, kaynak=["craven2022", "watson2015"],
        ozet="Kısa uyku kuvveti düşürüyor; bu sürerken programı değiştirmek işe yaramaz.",
        yapilacak=["Gecede en az 7 saat uyumayı hedefle.", "Ağırlıkları koru, set ekleme.",
                   "Kısa bir gecenin ertesinde akşam yerine sabah çalış."]),
    "stres": dict(
        baslik="Salon dışı stresin yüksek", set_yok=True, kaynak=["bartholomew2008", "stults2014"],
        ozet="Yüksek stres hem kuvvet kazanımını hem toparlanmayı yavaşlatıyor.",
        yapilacak=["Ağırlıkları koru, set ekleme.", "Aynı kasın ağır günleri arasına en az 3 gün koy."]),
    "hizli_kesim": dict(
        baslik="Hızlı kilo veriyorsun", set_yok=True, kaynak=["garthe2011", "helms2014"],
        ozet="Haftada %1 ve üstü kilo verirken kası ve kuvveti korumak zorlaşır.",
        yapilacak=["Hızı haftada %0,5-1'e indir.", "Ağırlıkları koru, set ekleme."]),
    "kesim_normal": dict(
        baslik="Kilo verirken bu beklenir", set_yok=True, kaynak=["murphy2022", "helms2014"],
        ozet="Kalori açığında kas kazanmak zorlaşır; kuvvetini koruyorsan program işini yapıyor.",
        yapilacak=["Ağırlıkları koru, set ekleme."]),
    "bekle": dict(
        baslik="Son değişiklik henüz yeni", set_yok=False, kaynak=["grgic2020"],
        ozet="Bir değişikliğin etkisi 4 haftadan önce okunmaz.",
        yapilacak=["Programı şimdilik değiştirme, kayda devam et."]),
    "kayit_az": dict(
        baslik="Karar için kayıt az", set_yok=False, kaynak=["grgic2020"],
        ozet="En az 4 haftalık kayıt gerekiyor; tek tek seanslar ölçüm oynamasından ayrılamaz.",
        yapilacak=["Setlerini kaydetmeye devam et, sonra yeniden sor."]),
    "yuklenme": dict(
        baslik="Setler kolay kalıyor", set_yok=False, kaynak=["robinson2024", "plotkin2022"],
        ozet="Kaslar yeterince zorlanmıyor: setler erken bitiyor ya da ağırlık artmıyor.",
        yapilacak=["Her hareketin son setini tükenişe 1-2 tekrar kala bitir.",
                   "Takip ağırlığı artır deyince artır; tekrarın biraz düşmesi normal."]),
    "hacim_az": dict(
        baslik="Az set alıyor", set_yok=False, kaynak=["schoenfeld2017_hacim", "pelland2026"],
        ozet="Haftalık set sayısı arttıkça gelişim artıyor; burada artıracak yer var.",
        yapilacak=["Haftada yaklaşık 2 set ekle, 4 hafta sonra bak."],
        bos="Bu kası çalıştırdığın günlerde yer yok. Bir antrenman günü ekle ya da daha az önemsediğin bir kasın setini azalt."),
    "hacim_cok": dict(
        baslik="Çok set alıyor", set_yok=False, kaynak=["baz2022_hacim"],
        ozet="Bu sınırın üstündeki setler ek gelişim göstermedi, toparlanmayı zorlaştırabilir.",
        yapilacak=["Fazla setleri azalt."],
        bos="Azaltma programın başka bir ölçütünü bozuyor. Programını düzenleyip yeniden denetle."),
    "yigilma": dict(
        baslik="Setler tek seansa yığılmış", set_yok=False, kaynak=["remmert2026"],
        ozet="Bir seansta bir kasa 11 setten sonrası çok az şey ekliyor.",
        yapilacak=["Setleri iki güne böl ya da fazlasını azalt."],
        bos="Bölmek programın başka bir ölçütünü bozuyor. Programını düzenleyip yeniden denetle."),
    "monoton": dict(
        baslik="Uzun süredir aynı tekrar", set_yok=False, kaynak=["moesgaard2022"],
        ozet="Bir yıldan uzun çalışanlarda tekrar sayısını değiştirmek kuvveti biraz daha çok artırıyor.",
        yapilacak=["Tekrarı değiştir: ağır (4-6) ve orta (8-12) çalışma dönüşümlü olsun."],
        bos="Tekrar aralığı bu programda değiştirilemiyor. Programını düzenleyip yeniden denetle."),
    "belirsiz": dict(
        baslik="Kayıtlarda neden görünmüyor", set_yok=False, kaynak=["meeusen2013", "grandou2020"],
        ozet="İlerleme durmuş ya da gerilemiş ama yoklama ve programda bir neden çıkmadı.",
        yapilacak=["Yeterince yediğine, hastalık ya da ağrı olmadığına bak.",
                   "Ağırlıkları ve tekrarları doğru yazdığını kontrol et.", "Düşüş sürerse hekime görün."]),
    "normal": dict(
        baslik="Bu hız seviyen için normal", set_yok=False, kaynak=["steele2023", "latella2024", "grgic2020"],
        ozet="", yapilacak=["Programı değiştirme, kayda devam et."]),
}
NORMAL_HIZ = [
    "Kuvvet en hızlı ilk yılda artar; birkaç haftalık duraklama yine de olağan.",
    "İlk yıldan sonra kuvvet yılda yaklaşık %10 artar. Bir aylık artış, ölçüm oynamasından küçüktür.",
    "Üç yıldan sonra kuvvet yılda birkaç yüzde artar; ilerlemeyi görmek aylar alır."]


def paket():
    return {"esik": ESIK, "uyku": UYKU, "kilo_yon": KILO_YON, "rir": RIR, "nedenler": NEDENLER, "normal_hiz": NORMAL_HIZ}


# --- Haftalar ve kayıtlar ------------------------------------------------------------------------------------------
def gun_no(tarih):
    return (date.fromisoformat(tarih) - date(1970, 1, 1)).days


def hafta_no(tarih):
    """Takvim haftası (pazartesi başlar), 1970'ten beri."""
    return (gun_no(tarih) + 3) // 7


def hafta_basi(no):
    return str(date(1970, 1, 1) + timedelta(days=no * 7 - 3))


def _ort(x):
    return sum(x) / len(x)


def _egim(xs, ys):
    mx, my = _ort(xs), _ort(ys)
    pay = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    payda = sum((x - mx) * (x - mx) for x in xs)
    return pay / payda if payda else 0


def _yuzde(log_fark):
    return takip.ondalik((math.exp(log_fark) - 1) * 100, 1)


def _yoklama_haritasi(yoklamalar):
    """Hafta no → cevap. Haftalık cevap önce gelir; "son 4 hafta" cevabı (donem 4) boş ya da atlanmış haftaları
    doldurur."""
    harita = {hafta_no(y["hafta"]): y for y in yoklamalar if (y.get("donem") or 1) == 1}
    for y in yoklamalar:
        if (y.get("donem") or 1) > 1:
            son = hafta_no(y["hafta"])
            for h in range(son - y["donem"] + 1, son + 1):
                if h not in harita or harita[h].get("atlandi"):
                    harita[h] = y
    return harita


def _haric(harita):
    return {h for h, y in harita.items() if y.get("haric")}


def _cevaplar(harita, bas, son, alan):
    """[bas, son) haftalarında bu soruya verilen cevaplar (atlanan ve sayılmayan haftalar hariç): (hafta, değer)."""
    return [(h, harita[h][alan]) for h in range(bas, son)
            if h in harita and not harita[h].get("atlandi") and not harita[h].get("haric") and harita[h].get(alan) is not None]


def _dolu(seans):
    return any((s.get("tekrar") or 0) > 0 for h in seans["hareketler"] for s in h["setler"])


def _haftalik_e1rm(seanslar, haric, w, hareket):
    """Hafta → {hareket|tekrar aralığı: log tahmini 1RM} (hafif seans ve sayılmayan hafta hariç, w'den önce)."""
    haftalar = {}
    for s in seanslar:
        h = hafta_no(s["tarih"])
        if s.get("deload") or h in haric or h >= w:
            continue
        for x in s["hareketler"]:
            if hareket is not None and x["ad"] != hareket:
                continue
            aralik = takip.aralik_coz(x.get("tekrar"))
            if not aralik or aralik[1] > ESIK["yontem_ust"]:
                continue
            for k in x["setler"]:
                kg, tekrar = k.get("kg") or 0, k.get("tekrar") or 0
                if kg <= 0 or not 0 < tekrar <= ESIK["tekrar_ust"]:
                    continue
                v = math.log(kg * (1 + tekrar / 30))
                d, a = haftalar.setdefault(h, {}), f"{x['ad']}|{x['tekrar']}"
                if a not in d or v > d[a]:
                    d[a] = v
    return haftalar


def endeks(seanslar, yoklamalar, bugun, hareket=None):
    """Kuvvet endeksi: [{"hafta", "deger" (log, ilk hafta 0), "aktif" (sayılan hareket)}], son kesintisiz dönem.
    hareket verilirse yalnız o hareket."""
    w = hafta_no(bugun)
    haftalar = _haftalik_e1rm(seanslar, _haric(_yoklama_haritasi(yoklamalar)), w, hareket)
    idmanli = sorted({hafta_no(s["tarih"]) for s in seanslar if _dolu(s)})
    noktalar, son, onceki = [], {}, None
    for i, h in enumerate(sorted(haftalar)):
        if onceki is not None:
            yol = [x for x in idmanli if onceki <= x <= h]
            if any(b - a > ESIK["ara"] for a, b in zip(yol, yol[1:])):
                noktalar, son = [], {}
        aktif = [k for k, (j, _) in son.items() if i - j <= ESIK["aktif"]]
        deger = 0.0
        if noktalar:
            fark = sum(haftalar[h][k] - son[k][1] for k in aktif if k in haftalar[h])
            deger = noktalar[-1]["deger"] + (fark / len(aktif) if aktif else 0)
        for k, v in haftalar[h].items():
            son[k] = (i, v)
        noktalar.append({"hafta": h, "deger": deger, "aktif": sum(i - j < ESIK["aktif"] for j, _ in son.values())})
        onceki = h
    return noktalar


def _dusus(noktalar, w):
    """Son 3 kayıtlı haftada, her birinde son 3 haftanın ortalaması önceki en iyi 3 haftalık ortalamanın %5'ten fazla
    altındaysa düşüş yüzdesi; değilse None."""
    n = ESIK["dusus_hafta"]
    if not noktalar or noktalar[-1]["hafta"] < w - ESIK["taze"]:
        return None
    v = [x["deger"] for x in noktalar]
    fark = None
    for i in range(len(v) - 1, len(v) - 1 - n, -1):
        bas = max(0, i - n + 1 - ESIK["dusus_onceki"])
        onceki = [_ort(v[j:j + n]) for j in range(bas, i - 2 * n + 2)]
        if not onceki:
            return None
        f = _ort(v[i - n + 1:i + 1]) - max(onceki)
        if f >= math.log(1 - ESIK["dusus"]) - 1e-9:
            return None
        fark = f if fark is None else fark
    return -_yuzde(fark)


def _durma(noktalar, w):
    son = [x for x in noktalar if x["hafta"] >= w - ESIK["durma_hafta"]]
    if len(son) < ESIK["durma_kayit"] or son[-1]["hafta"] < w - ESIK["taze"]:
        return False
    return _egim([x["hafta"] - w for x in son], [x["deger"] for x in son]) <= 1e-9


def deneyim(prog, seanslar, bugun):
    """Bugünkü deneyim (yıl): başlangıçtaki yıl + düzenli yapılan haftalar; bilinmiyorsa None."""
    b = (prog.get("bilgi") or {}).get("deneyim") if prog.get("kaynak") == "kendi" else (prog.get("profil") or {}).get("spor_yili")
    if not isinstance(b, (int, float)) or isinstance(b, bool):
        return None
    gecen = max(0, gun_no(bugun) - gun_no(prog["baslangic"])) / 7
    yapilan = sum(s["tarih"] >= prog["baslangic"] for s in seanslar)
    return b + program_mod.duzenli_hafta(yapilan, prog.get("seans") or len(prog["gunler"]), gecen) / 52


# --- Yoklama ve uyarı ----------------------------------------------------------------------------------------------
def yoklama_sor(seanslar, yoklamalar, bugun):
    """Yoklama kartı sorulacaksa sorulan haftanın pazartesisi, yoksa None: biten son hafta için, o hafta ya da
    öncekinde antrenman varsa ve cevaplanmadıysa (atlamak da cevaptır)."""
    w = hafta_no(bugun)
    if (w - 1) in _yoklama_haritasi(yoklamalar):
        return None
    return hafta_basi(w - 1) if any(w - 2 <= hafta_no(s["tarih"]) < w for s in seanslar if _dolu(s)) else None


def yoklama_yeter(yoklamalar, bugun):
    """Teşhis için son 4 haftada en az 2 haftanın cevabı var mı."""
    w, harita = hafta_no(bugun), _yoklama_haritasi(yoklamalar)
    return sum(h in harita and not harita[h].get("atlandi") for h in range(w - ESIK["pencere"], w)) >= ESIK["yoklama_yeter"]


def uyari(prog, seanslar, yoklamalar, mudahaleler, bugun, gizle=None):
    """Kendiliğinden uyarı: düşüş herkeste, durma yalnız bir yıldan az deneyimde. Son 4 haftada bir değişiklik
    yapıldıysa ya da kişi uyarıyı kapattıysa çıkmaz."""
    w = hafta_no(bugun)
    if any(hafta_no(t) > w - ESIK["pencere"] for t in [gizle] + [m["tarih"] for m in mudahaleler] if t):
        return None
    noktalar = endeks(seanslar, yoklamalar, bugun)
    if not noktalar or noktalar[-1]["aktif"] < ESIK["aktif_en_az"]:
        return None
    d = _dusus(noktalar, w)
    if d is not None:
        return {"tur": "dusus", "yuzde": d, "metin": f"Kuvvetin 3 haftadır önceki en iyinin altında (%{takip.yaz(d)})."}
    yil = deneyim(prog, seanslar, bugun)
    if yil is not None and yil < ESIK["durma_deneyim"] and _durma(noktalar, w):
        return {"tur": "durma", "yuzde": None, "metin": "Kuvvetin 12 haftadır artmadı. İlk yılda bu beklenmez."}
    return None


# --- Teşhis --------------------------------------------------------------------------------------------------------
def _hazirla(prog):
    """Takip programını denetlenebilir biçime çevirir: (bilgi, program); denetlenemiyorsa None."""
    kisi = prog.get("kaynak") == "kendi"
    p = prog.get("profil") or {}
    b = (prog.get("bilgi") or {}) if kisi else (p.get("kisisel") or {})
    try:
        bilgi = kendi.bilgi_duzenle({
            "seviye": prog.get("seviye"), "deneyim": b.get("deneyim") if kisi else p.get("spor_yili"),
            "hedef": b.get("hedef") if kisi else p.get("hedef"), "seans": prog.get("seans") or len(prog["gunler"]),
            "oncelik": prog.get("oncelik"), "seans_dk": b.get("seans_dk"), "seans_set": b.get("seans_set"),
            "kacinilan": b.get("kacinilan")})
        cozuk = kendi.cozumle(prog, bilgi, superset=True)
    except ValueError:
        return None
    if not kisi and b.get("set_tavani"):
        cozuk["kisisel"]["set_tavani"] = b["set_tavani"]
    return bilgi, cozuk


def _ana_kas(hareket):
    kayit = denetim.KAS_KATKI.get(hareket)
    return next((k for k, c in kayit[1].items() if c >= 1 and k in denetim.KASLAR), None) if kayit else None


def _yorgun(harita, w):
    son4 = [y for _, y in _cevaplar(harita, w - ESIK["pencere"], w, "yorgunluk")]
    son = son4[-2:]
    if not son:
        return False
    if all(y >= ESIK["yorgun"] for y in son):
        return True
    onceki = [y for _, y in _cevaplar(harita, w - 12, w, "yorgunluk")][:-2]
    return len(onceki) >= 4 and _ort(son) >= max(3, _ort(onceki) + 1) - 1e-9


def _kilo_hizi(harita, w):
    """Son 4 haftanın tartılarından haftalık değişim oranı (en az 3 tartı); yoksa None."""
    t = [(h, harita[h]["kilo"]) for h in range(w - ESIK["pencere"], w)
         if h in harita and harita[h].get("kilo") and hafta_no(harita[h]["hafta"]) == h]
    if len(t) < ESIK["kilo_kayit"]:
        return None
    return _egim([h - w for h, _ in t], [k for _, k in t]) / _ort([k for _, k in t])


def _artmayan(seanslar, ad, w):
    """Takip'in "ağırlığı artır" dediği ama ağırlığın artmadığı seans sayısı (son 8 hafta); son öneri uygulandıysa 0."""
    gecmis, sayi = [], 0
    for s in seanslar:
        x = next((x for x in s["hareketler"] if x["ad"] == ad), None)
        if s.get("deload") or not x:
            continue
        agirlik = [k["kg"] for k in x["setler"] if (k.get("kg") or 0) > 0 and (k.get("tekrar") or 0) > 0]
        if not agirlik:
            continue
        rir = 2 if s.get("rir") is None else s["rir"]
        if gecmis and hafta_no(s["tarih"]) >= w - ESIK["artir_hafta"]:
            o = takip.ilerleme_oner(ad, x.get("tekrar"), gecmis, False, rir)
            if o["durum"] == "artir":
                sayi = sayi + 1 if max(agirlik) < o["kg"] - 1e-9 else 0
        gecmis.insert(0, {"rir": rir, "setler": x["setler"]})
        del gecmis[3:]
    return sayi


def _ayni_tekrar(seanslar, ad, tekrar, haric, w):
    """Hareketin kaç kayıtlı haftadır (geriye doğru, kesintisiz) yalnız bu tekrar aralığıyla yapıldığı."""
    haftalar = {}
    for s in seanslar:
        h = hafta_no(s["tarih"])
        if s.get("deload") or h in haric or h >= w:
            continue
        for x in s["hareketler"]:
            if x["ad"] == ad:
                haftalar.setdefault(h, set()).add(x.get("tekrar"))
    n = 0
    for h in sorted(haftalar, reverse=True):
        if haftalar[h] != {tekrar}:
            break
        n += 1
    return n


def teshis(prog, seanslar, yoklamalar, mudahaleler, bugun, hareket=None):
    """Tek ana neden. hareket: takip programındaki ad; None ise programın geneli.

    Dönüş: neden, baslik, ozet, kanit (dayandığı kayıt), yapilacak, kaynak, bos (değişiklik çıkmazsa gösterilecek metin),
    diger (uyan başka nedenler, en çok 2), set_ekleme (öneride set eklenebilir mi), eylem ("hafif_hafta" ya da None),
    duzeltme (oneri() için: {"tur", "kaslar" ya da "satirlar"} ya da None)."""
    w, n4 = hafta_no(bugun), ESIK["pencere"]
    harita = _yoklama_haritasi(yoklamalar)
    haric = _haric(harita)
    genel = endeks(seanslar, yoklamalar, bugun)
    ozel = endeks(seanslar, yoklamalar, bugun, hareket) if hareket is not None else genel
    dusus = _dusus(ozel, w)
    if dusus is None and hareket is not None:
        dusus = _dusus(genel, w)
    yorgun = _yorgun(harita, w)
    yil = deneyim(prog, seanslar, bugun)
    hafta4 = [y for _, y in _cevaplar(harita, w - n4, w, "yorgunluk")]
    bulunan = []                       # (neden, kanıt, ek alanlar) sırayla

    def ekle(neden, kanit, **ek):
        bulunan.append((neden, kanit, ek))

    def say(alan, uygun):
        c = _cevaplar(harita, w - n4, w, alan)
        return sum(uygun(y) for _, y in c), len(c)

    dusus_kanit = [f"Kuvvet, önceki en iyi 3 haftanın %{takip.yaz(dusus)} altında."] if dusus is not None else []
    yorgun_kanit = [f"Son yorgunluk ve ağrı cevapların: {', '.join(str(y) for y in hafta4[-2:])} / 5."] if hafta4 else []
    hiz = _kilo_hizi(harita, w)
    hizli = hiz is not None and hiz <= -ESIK["kilo_hiz"] + 1e-9
    hiz_kanit = [f"Kilon haftada %{takip.yaz(-hiz * 100)} düşüyor."] if hizli else []
    diyet = _cevaplar(harita, w - ESIK["uzun_diyet_pencere"], w, "kilo_yon")
    diyet_hafta = sum(y == "ver" for _, y in diyet)

    # 1-2: güvenlik ve yorgunluk
    if dusus is not None and yorgun:
        if hizli or diyet_hafta >= ESIK["uzun_diyet"]:
            ekle("guvenlik", dusus_kanit + yorgun_kanit + (hiz_kanit or [f"Son 12 haftanın {diyet_hafta} haftasında kilo verdin."]))
        gecen = max(0, gun_no(bugun) - gun_no(prog["baslangic"])) // 7
        n = NEDENLER["yorgunluk"]
        if prog["mezosiklus"][gecen % 5].get("deload"):
            ekle("yorgunluk", dusus_kanit + yorgun_kanit, yapilacak=n["hafifte"])
        elif any(s.get("deload") and hafta_no(s["tarih"]) >= w - 2 for s in seanslar):
            ekle("yorgunluk", dusus_kanit + yorgun_kanit, yapilacak=n["sonra"])
        else:
            ekle("yorgunluk", dusus_kanit + yorgun_kanit, eylem="hafif_hafta")
    # 3: katılım (ilk antrenman haftasından sonraki tam haftalar)
    plan = prog.get("seans") or len(prog["gunler"])
    dolu = [hafta_no(s["tarih"]) for s in seanslar if _dolu(s)]
    if dolu:
        tam = [h for h in range(max(min(dolu) + 1, w - n4), w) if h not in haric]
        yapilan = sum(min(plan, dolu.count(h)) for h in tam)
        if len(tam) >= ESIK["hafta"] and yapilan < ESIK["katilim"] * plan * len(tam) - 1e-9:
            gun = max(2, int(denetim.yuvarla(yapilan / len(tam))))
            ek = [f"Haftada {gun} gün sana daha uygunsa programı {gun} güne göre kur."] if gun < plan else []
            ekle("katilim", [f"Son {len(tam)} haftada yapılan seans: {yapilan} / {plan * len(tam)}."],
                 yapilacak=NEDENLER["katilim"]["yapilacak"] + ek)
    # 4-7: uyku, stres, kilo
    az, top = say("uyku", lambda y: y <= ESIK["uyku"])
    if az >= ESIK["hafta"]:
        ekle("uyku", [f"7 saatten az uyuduğun hafta: {az} / {top}."])
    cok, top = say("stres", lambda y: y >= ESIK["stres"])
    if cok >= ESIK["hafta"]:
        ekle("stres", [f"Stresin 4 ya da 5 olduğu hafta: {cok} / {top}."])
    if hizli:
        ekle("hizli_kesim", hiz_kanit)
    ver, top = say("kilo_yon", lambda y: y == "ver")
    if ver >= ESIK["hafta"]:
        ekle("kesim_normal", [f"Kilo verdiğin hafta: {ver} / {top}."])
    set_ekleme = not yorgun and not any(NEDENLER[i]["set_yok"] for i, _, _ in bulunan)
    # 8-9: sonuç beklenen değişiklik, az kayıt
    son_mudahale = next((m for m in reversed(mudahaleler) if m.get("ozet")), None)
    if son_mudahale:
        gecti = (gun_no(bugun) - gun_no(son_mudahale["tarih"])) // 7
        if 0 <= gecti < n4:
            ekle("bekle", [f"Son değişikliğin üstünden {gecti} hafta geçti." if gecti else "Son değişikliği bu hafta yaptın."])
    kayitli = {hafta_no(s["tarih"]) for s in seanslar if not s.get("deload") and any(
        (hareket is None or x["ad"] == hareket) and x["setler"] for x in s["hareketler"])}
    kayitli = [h for h in kayitli if w - 12 <= h < w and h not in haric]
    if len(kayitli) < ESIK["kayit"]:
        ekle("kayit_az", [f"Son 12 haftada kayıtlı hafta: {len(kayitli)}."])
    # 10: yüklenme
    hedef_rir = {}
    for s in seanslar:
        if not s.get("deload") and s.get("rir") is not None:
            h = hafta_no(s["tarih"])
            hedef_rir[h] = min(hedef_rir.get(h, 9), s["rir"])
    kolay = [h for h, y in _cevaplar(harita, w - n4, w, "rir") if y == 2 and hedef_rir.get(h, 9) <= 2]
    satirlar = [(gi, hi, h) for gi, g in enumerate(prog["gunler"]) for hi, h in enumerate(g["hareketler"])]
    adlar = list(dict.fromkeys(h["ad"] for _, _, h in satirlar)) if hareket is None else [hareket]
    artmayan = [(a, _artmayan(seanslar, a, w)) for a in adlar]
    artmayan = [(a, n) for a, n in artmayan if n >= ESIK["artir"]]
    if len(kolay) >= ESIK["hafta"] or artmayan and (hareket is not None or len(artmayan) >= max(2, len(adlar) / 2)):
        kanit = [f"Setleri 3 ya da daha çok tekrar kala bitirdiğin hafta: {len(kolay)}."] if len(kolay) >= ESIK["hafta"] else []
        kanit += [f"{a}: Takip {n} kez ağırlığı artır dedi, ağırlık artmadı." for a, n in artmayan[:2]]
        ekle("yuklenme", kanit)
    # 11-13: program
    hazir = _hazirla(prog)
    if hazir:
        _program_nedenleri(hazir, seanslar, haric, w, hareket, satirlar, yil, set_ekleme, ekle)
    # 14: neden bulunamadı ya da hız normal
    if not bulunan:
        if dusus is not None:
            ekle("belirsiz", dusus_kanit, eylem="hafif_hafta")
        elif yil is not None and yil < ESIK["durma_deneyim"] and _durma(ozel, w):
            ekle("belirsiz", ["12 haftalık kayıtta artış yok."])
        elif (_degisim(ozel, w) or 0) <= -ESIK["gerileme"]:
            ekle("belirsiz", [])
        else:
            yas = 0 if yil is not None and yil < 1 else 1 if yil is None or yil < 3 else 2
            ekle("normal", [], ozet=NORMAL_HIZ[yas])
    neden, kanit, ek = bulunan[0]
    n = NEDENLER[neden]
    diger = [{"neden": i, "baslik": NEDENLER[i]["baslik"], "kanit": k} for i, k, _ in bulunan[1:]
             if i not in ("bekle", "kayit_az", "kesim_normal", neden)][:2]
    return {"neden": neden, "hareket": hareket, "baslik": n["baslik"], "ozet": ek.get("ozet", n["ozet"]),
            "kanit": kanit + _degisim_kanit(ozel, w, dusus), "yapilacak": list(ek.get("yapilacak", n["yapilacak"])),
            "kaynak": list(n["kaynak"]), "bos": n.get("bos"), "diger": diger, "set_ekleme": set_ekleme,
            "eylem": ek.get("eylem"), "duzeltme": ek.get("duzeltme")}


def _degisim(noktalar, w):
    """Son 12 haftada endeksin yüzde değişimi (ilk ve son 3 kaydın ortalaması); 6 kayıttan azsa None."""
    son = [x["deger"] for x in noktalar if x["hafta"] >= w - 12]
    return None if len(son) < 6 else _yuzde(_ort(son[-3:]) - _ort(son[:3]))


def _degisim_kanit(noktalar, w, dusus):
    """Endeks değişiminin cümlesi; düşüş zaten yazıldıysa ya da kayıt azsa boş."""
    y = _degisim(noktalar, w)
    if dusus is not None or y is None:
        return []
    n = w - next(x["hafta"] for x in noktalar if x["hafta"] >= w - 12)
    return [f"Tahmini kuvvet son {n} haftada " + (f"%{takip.yaz(abs(y))} {'arttı' if y > 0 else 'azaldı'}." if abs(y) >= .5 else "aynı kaldı.")]


def _program_nedenleri(hazir, seanslar, haric, w, hareket, satirlar, yil, set_ekleme, ekle):
    bilgi, cozuk = hazir
    gunler = cozuk["gunler"]
    haftalik, _, seans_en, _ = denetim.hacim_hesapla(gunler, bilgi["seans"])
    hedef = denetim.hedef_araligi(bilgi["seviye"], bilgi["seans"], bilgi["oncelik"], cozuk["kisisel"], len(gunler), False)
    cozuk_satir = [(h["ad"], h["tekrar"], gunler[gi]["hareketler"][hi]) for gi, hi, h in satirlar]
    if hareket is None:
        kaslar = denetim.ANA_KASLAR
    else:
        kas = next((_ana_kas(c["Hareket"]) for ad, _, c in cozuk_satir if ad == hareket and not c.get("_bilinmeyen")), None)
        kaslar = [kas] if kas else []

    def yaz(x):
        return takip.yaz(denetim.yuvarla(x, .5))
    # az set: seviyenin alt hedefi, en çok 10 (karında haftalık antrenmana göre), kişinin tavanını aşmaz
    taban = min(ESIK["az"], denetim.HEDEF_HACIM[bilgi["seviye"]][0])
    eksik = []
    for k in kaslar:
        alt = min(denetim.KARIN_ALT.get(bilgi["seans"], 5) if k == "karın" else taban, hedef[k][1])
        if haftalik[k] < alt - 1e-9:
            eksik.append((alt - haftalik[k], k, alt))
    eksik = sorted(eksik, key=lambda x: (-x[0], denetim.KASLAR.index(x[1])))[:2]
    if eksik and set_ekleme:
        ekle("hacim_az", [f"{k}: haftada {yaz(haftalik[k])} set (alt sınır {yaz(alt)})." for _, k, alt in eksik],
             duzeltme={"tur": "az", "kaslar": [k for _, k, _ in eksik]})
    fazla = [k for k in kaslar if haftalik[k] > hedef[k][1] + 1e-9]
    if fazla:
        ekle("hacim_cok", [f"{k}: haftada {yaz(haftalik[k])} set; sınır {yaz(hedef[k][1])}." for k in fazla[:2]],
             duzeltme={"tur": "cok", "kaslar": fazla})
    yogun = [k for k in kaslar if seans_en[k] > denetim.SEANS_UST]
    if yogun:
        ekle("yigilma", [f"{k}: tek seansta {yaz(seans_en[k])} set." for k in yogun[:2]],
             duzeltme={"tur": "cok", "kaslar": yogun})
    # aynı tekrar: çok eklemli hareket, programda tek aralıkla, en az 8 kayıtlı hafta
    if yil is not None and yil >= ESIK["monoton_deneyim"]:
        aday = []
        for sira, ad in enumerate(dict.fromkeys(a for a, _, _ in cozuk_satir)):
            if hareket is not None and ad != hareket:
                continue
            araliklar = {t for a, t, _ in cozuk_satir if a == ad}
            c = next(c for a, _, c in cozuk_satir if a == ad)
            kayit = None if c.get("_bilinmeyen") else denetim.KAS_KATKI.get(c["Hareket"])
            if len(araliklar) != 1 or not kayit or kayit[0] != "cok" or not takip.aralik_coz(min(araliklar)):
                continue
            n = _ayni_tekrar(seanslar, ad, min(araliklar), haric, w)
            if n >= ESIK["monoton"]:
                aday.append((not denetim._agir_kaliplar([c]), sira, ad, c["Hareket"], min(araliklar), n))
        aday = sorted(aday)[:2]
        if aday:
            ekle("monoton", [f"{ad}: {n} haftadır {t} tekrar." for _, _, ad, _, t, n in aday],
                 duzeltme={"tur": "tekrar", "satirlar": [x[3] for x in aday]})


def oneri(prog, t):
    """Teşhisin program değişikliği: {"bilgi", "prog", "degisiklikler", "sonuc"}. Değişiklikler kendi.uygula ile tek
    tek seçilip uygulanır; sonuc hacim değişikliğini yazar (set eklemede hedef kas ve seti azalan kaslar). duzeltme yoksa ya da yer yoksa değişiklik listesi boştur."""
    bos = {"bilgi": None, "prog": None, "degisiklikler": [], "sonuc": []}
    hazir = _hazirla(prog) if t.get("duzeltme") else None
    if not hazir:
        return bos
    bilgi, cozuk = hazir
    d = t["duzeltme"]
    gerekce = {"olcut": "teshis", "ad": t["baslik"], "detay": " ".join(t["kanit"][:min(2, len(d.get("kaslar") or d.get("satirlar")))]),
               "kaynak": list(t["kaynak"])}
    s = kendi.hedefli(cozuk, bilgi, d["tur"], gerekce, d.get("kaslar") or [], d.get("satirlar") or [], t["set_ekleme"])
    once = denetim.hacim_hesapla(cozuk["gunler"], bilgi["seans"])[0]
    sonra = denetim.hacim_hesapla(s["program"]["gunler"], bilgi["seans"])[0]
    sonuc = [f"{k}: haftada {takip.yaz(denetim.yuvarla(once[k], .5))} → {takip.yaz(denetim.yuvarla(sonra[k], .5))} set"
             for k in denetim.KASLAR if d["tur"] != "tekrar" and abs(sonra[k] - once[k]) > 1e-9
             and (d["tur"] != "az" or k in d["kaslar"] or sonra[k] < once[k])]
    return {"bilgi": bilgi, "prog": cozuk, "degisiklikler": s["degisiklikler"], "sonuc": sonuc}


def mudahale_sonuc(m, seanslar, yoklamalar, bugun):
    """Değişiklikten sonra: 4 hafta dolmadıysa "bekle"; sonra değişiklikten sonraki haftaların kuvveti önceki 4 haftayla.
    8 haftadan sonra None."""
    gecen = (gun_no(bugun) - gun_no(m["tarih"])) // 7
    if gecen < 0 or gecen > ESIK["sonuc_hafta"]:
        return None
    if gecen < ESIK["pencere"]:
        return {"durum": "bekle", "hafta": gecen, "yuzde": None, "metin": f"{gecen} / {ESIK['pencere']} hafta geçti."}
    wi = hafta_no(m["tarih"])
    noktalar = endeks(seanslar, yoklamalar, bugun, m.get("hareket"))
    once = [x["deger"] for x in noktalar if wi - 4 <= x["hafta"] < wi]
    sonra = [x["deger"] for x in noktalar if wi < x["hafta"] <= wi + 4]
    if len(once) < 2 or len(sonra) < 2:
        return {"durum": "kayit_az", "hafta": gecen, "yuzde": None, "metin": "Karşılaştırmak için kayıt az."}
    y = _yuzde(_ort(sonra) - _ort(once))
    if abs(y) < ESIK["sonuc_kucuk"]:
        metin = f"Kuvvet önceki 4 haftayla neredeyse aynı (fark %{takip.yaz(abs(y))}). Bu fark ölçüm oynamasından küçük."
    else:
        metin = f"Kuvvet önceki 4 haftanın %{takip.yaz(abs(y))} {'üstünde' if y > 0 else 'altında'}."
    return {"durum": "sonuc", "hafta": gecen, "yuzde": y, "metin": metin}
