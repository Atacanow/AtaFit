"""'BANA YARDIM ET': bütün modülleri birleştirip JSON uyumlu rapor üretir."""
import pandas as pd

from . import bilim, denetim
from . import model as model_mod
from .ayarlar import SEVIYE_ADLARI
from .kan import KAN_REFERANS, ONERILEN_PANEL, kan_degerlendir
from .program import SEANS_SURELERI, mezosiklus, program_olustur, toplam_set
from .yag import yag_kategorisi, yag_orani_navy

UYARI = "Bu rapor bilgilendirme amaçlıdır, tıbbi tavsiye değildir."

# Hedefe göre önerilen setler arası dinlenme (saniye)
# Ağır, düşük tekrarlı setlerde toparlanma için daha uzun dinlenme gerekir
DINLENME_ARALIK = {"yag_yakma": (60, 90), "kas_kazanimi": (90, 180), "kuvvet": (180, 300), "genel_saglik": (60, 120)}


def sure_yazi(sn):
    return f"{sn:g} sn" if sn < 120 else f"{sn / 60:g} dk"


def dinlenme_yorumu(dinlenme_sn, hedef):
    alt, ust = DINLENME_ARALIK[hedef]
    oneri = f"{sure_yazi(alt)} – {sure_yazi(ust)}"
    if dinlenme_sn is None:
        return {"senin": None, "onerilen": oneri, "yorum": f"Hedefin için setler arasında {oneri} dinlen."}
    if dinlenme_sn < alt:
        yorum = (f"Setler arasında {sure_yazi(dinlenme_sn)} dinleniyorsun; hedefin için bu kısa. "
                 f"{oneri} dinlenirsen sonraki sette daha fazla tekrar ve ağırlıkla çalışırsın.")
    elif dinlenme_sn > ust:
        yorum = (f"Setler arasında {sure_yazi(dinlenme_sn)} dinleniyorsun; hedefin için bu uzun. "
                 f"{oneri} yeterli, antrenmanın da kısalır.")
    else:
        yorum = f"Setler arası {sure_yazi(dinlenme_sn)} dinlenmen hedefine uygun ({oneri})."
    return {"senin": dinlenme_sn, "onerilen": oneri, "yorum": yorum}


def program_notu(seviye, seans):
    if seviye == 1:
        return (f"Yeni başladığın için program tek bir tüm vücut antrenmanı: haftada {seans} gün, aralarında en az bir "
                "gün dinlenerek. Düzenli çalışıp orta seviyeye geçince (yaklaşık 6 ay düzenli antrenman) Takip sayfası "
                "seni İtiş-Çekiş-Bacak programına geçirir (ACSM 2009).")
    return (f"Program İtiş, Çekiş ve Bacak günlerinden oluşan tek bir döngü. Haftada {seans} gün çalış ve her seansta "
            "sıradaki günü yap.")


def seans_notu(istenen, verilen, seviye):
    """Program, kullanıcının seçtiği gün sayısından farklıysa nedeni (1 yıllık simülasyonda 211 kişide görüldü)."""
    if istenen == verilen:
        return None
    if istenen < verilen and seviye == 1:
        return (f"Haftada {istenen} gün seçtin; program haftada {verilen} gün. Yeni başlayana haftada 2-3 gün tüm "
                "vücut öneriliyor (ACSM 2009). 2 gün ayıramadığın haftada 1 gün de kazanç sağlar (Schoenfeld 2016); "
                "önemli olan düzenli olman.")
    if istenen < verilen:
        return (f"Haftada {istenen} gün seçtin; program haftada {verilen} gün. İtiş-Çekiş-Bacak döngüsünde haftada "
                f"{istenen} günle bir kas ancak {3 // istenen} haftada bir çalışırdı. {verilen} gün ayıramadığın "
                "haftalarda da günleri sırayla sürdür, atlama.")
    if seviye == 1:
        return (f"Haftada {istenen} gün seçtin; yeni başlayan için program haftada {verilen} gün (ACSM 2009: "
                "yeni başlayanlara haftada 2-3 gün). Deneyimin arttıkça Takip sayfası yeni döngüde gün sayısını artırır.")
    return f"Haftada {istenen} gün seçtin; program haftada {verilen} gün, en az bir gün dinlen."


def yetmedi_notu(gunler, kisisel, seans):
    """Koruma açıkken bir öncelikli (⭐) hareket 3 setten az aldıysa üçüncü seti neyin engellediğini söyleyen not;
    yoksa None. gunler: seansların hareket listeleri.

    Sırayla, ⭐ hareketi 3 setin altında kalan seanslarda: (1) kullanıcının sınırı bağlayıcı (seans seçilen set
    tavanında, bir set daha seçilen süreyi aşıyor ya da hareketin çalıştırdığı bir kas seçilen haftalık set tavanını
    aşıyor), (2) set tavanı seçilmedi ve seans 17 sette, (3) yoksa programın kendi haftalık ya da seans başına kas
    sınırı.
    """
    eksik = [(liste, h) for liste in gunler for h in liste if "⭐" in h["Bölge"] and h["Set"] < 3]
    if not eksik:
        return None
    ss, dk, tavan = kisisel.get("seans_set"), kisisel.get("seans_dk"), kisisel.get("set_tavani")
    haftalik = denetim.hacim_hesapla([{"hareketler": liste} for liste in gunler], seans)[0]
    oran = seans / len(gunler)

    def sinirda(liste, h):
        if ss and denetim.seans_seti(liste) >= ss:
            return True
        if dk and denetim.seans_suresi([dict(x, Set=x["Set"] + 1) if x is h else x for x in liste]) > dk:
            return True
        katki = denetim.KAS_KATKI.get(h["Hareket"], ("", {}, None))[1]
        return bool(tavan) and any(haftalik[m] + c * oran > tavan + 1e-9 for m, c in katki.items() if m in haftalik)

    if any(sinirda(liste, h) for liste, h in eksik):
        return ("Seçtiğin sınırlar (seans set tavanı, haftalık set tavanı ya da seans süresi) öncelikli bölgelerin her "
                "hareketine 3 set vermeye yetmedi. Daha az bölge seç ya da sınırı yükselt.")
    if not ss and any(denetim.seans_seti(liste) >= denetim.SEANS_SET_UST for liste, _ in eksik):
        return (f"Bir antrenman en fazla {denetim.SEANS_SET_UST} çalışma setiyle sınırlı; bu sınır öncelikli "
                "bölgelerin her hareketine 3 set vermeye yetmedi. Daha az bölge seçmeyi dene.")
    return ("Öncelikli bir kas, programın haftalık ya da seans başına set üst sınırına ulaştığı için bazı öncelikli "
            "hareketler 3 yerine 2 set aldı.")


class Asistan:
    def __init__(self, surum=None):
        self.yenile(surum)

    def yenile(self, surum=None):
        self.model, self.ozellikler, self.surum = model_mod.yukle(surum)

    def seviye_tahmin(self, p):
        if self.model is None:
            raise RuntimeError("Yayında model yok. Önce `python -m atafit.egitim` çalıştır.")
        satir = {"yas": p["yas"], "cinsiyet": "Male" if p["cinsiyet"].lower().startswith(("e", "m")) else "Female",
                 "kilo": p["kilo"], "boy": p["boy_cm"] / 100, "bmi": p["kilo"] / (p["boy_cm"] / 100) ** 2,
                 "yag_orani": p["yag_orani"], "dinlenik_nabiz": p["dinlenik_nabiz"],
                 "haftalik_gun": p["haftalik_gun"], "su": p["su"],
                 "spor_yili": p["spor_yili"], "dinlenme_sn": p.get("dinlenme_sn")}
        olas = self.model.predict_proba(pd.DataFrame([satir])[self.ozellikler])[0]
        model_seviye = int(self.model.classes_[olas.argmax()])
        yil = p["spor_yili"]
        tavan = 1 if yil < 1 else 2 if yil < 3 else 3   # deneyime göre güvenlik üst sınırı
        return {"olasiliklar": {SEVIYE_ADLARI[int(k)]: round(float(v), 4) for k, v in zip(self.model.classes_, olas)},
                "model_seviye": model_seviye, "deneyim_tavani": tavan, "seviye": min(model_seviye, tavan),
                "model_surumu": self.surum}

    def yardim_et(self, profil, kan=None):
        p = dict(profil)
        rapor = {"uyari": UYARI}

        # 1) Kan
        if kan:
            tablo, eksik = kan_degerlendir(kan, p["cinsiyet"])
            anormal = tablo[tablo["Durum"] != "✔ Normal"]
            rapor["kan"] = {
                "sonuclar": tablo.to_dict("records"),
                "gidilecek_branslar": {b: list(g["Test"]) for b, g in anormal.groupby("Branş")},
                "eksik_testler": eksik,
                "ipucu": "Ağır ağırlık antrenmanı AST, ALT ve CK'yı 7 gün kadar yükseltebilir. Tahlilden önceki hafta ağır antrenman yapma.",
            }
        else:
            rapor["kan"] = {"onerilen_panel": [KAN_REFERANS[k]["ad"] for k in ONERILEN_PANEL]}

        # 2) Yağ oranı
        if p.get("yag_orani") is None:
            o = p.get("olculer")
            if o:
                p["yag_orani"] = round(yag_orani_navy(p["cinsiyet"], p["boy_cm"], **o), 1)
                kaynak = "US Navy formülü (mezura ölçüleri)"
            else:
                p["yag_orani"] = 25.0 if p["cinsiyet"].lower().startswith(("e", "m")) else 30.0
                kaynak = "varsayılan (ölçü girilmedi; boyun, bel ve kadınlarda kalça ölçüsü girin)"
        else:
            kaynak = "kullanıcı girişi"
        rapor["yag"] = {"oran": p["yag_orani"], "kaynak": kaynak, "kategori": yag_kategorisi(p["cinsiyet"], p["yag_orani"])}

        # 3) Seviye
        s = self.seviye_tahmin(p)
        rapor["seviye"] = s

        # 4-5) Program
        zayif = p.get("zayif_bolgeler", [])
        program, ayar = program_olustur(s["seviye"], p["hedef"], p["haftalik_gun"], zayif, p.get("kisisel"), p.get("yas"))
        kisisel = ayar["kisisel"]
        dinlenme = dinlenme_yorumu(p.get("dinlenme_sn"), p["hedef"])
        notlar = [dinlenme["yorum"],
                  program_notu(s["seviye"], ayar["seans"]),
                  "Set sayıları çalışma setleridir; her harekete 1-2 hafif ısınma setiyle başla.",
                  "Tekrar aralığının üst sınırına iki sette de ulaştığında ağırlığı artır (ör. 4-6'da iki set 6 tekrar olunca)."]
        gun_notu = seans_notu(p["haftalik_gun"], ayar["seans"], s["seviye"])
        if gun_notu:
            notlar.append(gun_notu)
        istenen_dk = (p.get("kisisel") or {}).get("seans_dk")
        if istenen_dk in SEANS_SURELERI and istenen_dk < kisisel["seans_dk"]:
            notlar.append(f"{istenen_dk} dakika seçtin; tüm vücut antrenmanı ısınmayla birlikte en az {kisisel['seans_dk']} "
                          "dakika sürer, programın buna göre hazırlandı.")
        if s["seviye"] >= 2:
            notlar.append("Çok eklemli hareketlerde setleri tükenişe 1-2 tekrar kala bitir, tükenişe yalnızca izole hareketlerin son "
                          "setinde git; her 4-6 haftada bir hafif hafta (deload) yap.")
        else:
            notlar.append("Tükenişe gitme, 2 tekrar kala bitir: önce formu oturt.")
        if ayar["ertelenen"]:
            notlar.append(f"Haftada {ayar['seans']} gün antrenmanda aynı anda en fazla {len(ayar['oncelik'])} bölgeye "
                          f"öncelik verilir. Şimdilik {', '.join(ayar['oncelik'])}; "
                          f"{', '.join(ayar['ertelenen'])} sırada: Takip sayfası 5 haftalık döngü bitince öncelikleri "
                          "sırayla değiştirerek programını yeniler.")
        if kisisel["set_tavani"]:
            notlar.append(f"Bir kas için haftada en fazla {kisisel['set_tavani']} set kaldırabildiğini söyledin; program bu "
                          "sınırı aşmıyor. Toparlanman iyiyse bir sonraki döngüde tavanı 2 set artırmayı dene.")
        if kisisel.get("seans_set"):
            notlar.append(f"Bir antrenmanda en fazla {kisisel['seans_set']} set yapmak istediğini söyledin; program bu "
                          "sınırı aşmıyor.")
        if ayar["koruma"]:
            yetmedi = yetmedi_notu([t.to_dict("records") for _, t in program], kisisel, ayar["seans"])
            if yetmedi:
                notlar.append(yetmedi)
        if kisisel["kacinilan"]:
            notlar.append("Yapamadığını işaretlediğin hareketler aynı kası çalıştıran alternatifleriyle değiştirildi. "
                          "Ağrı yüzünden kaçınıyorsan bir hekime ya da fizyoterapiste danış.")
        if kan and any(r["Test"] in ("Hemoglobin", "Ferritin") and "Düşük" in r["Durum"]
                       for r in rapor["kan"]["sonuclar"]):
            notlar.append("Demir/hemoglobin değerin düşük görünüyor. Doktor kontrolüne kadar yorgunluk hissedersen yoğunluğu azalt.")
        gunler = [{"gun": g, "toplam_set": toplam_set(t), "sure_dk": denetim.yuvarla(denetim.seans_suresi(
                       t.to_dict("records")), 5), "hareketler": t.to_dict("records")} for g, t in program]
        rapor["program"] = {"hedef": ayar["ad"], "gun_sayisi": ayar["seans"], "zayif_bolgeler": ayar["oncelik"],
                            "gunler": gunler,
                            "kardiyo": ayar["kardiyo"], "dinlenme": dinlenme, "notlar": notlar,
                            "mezosiklus": mezosiklus(s["seviye"]), "kisisel": kisisel, "koruma": ayar["koruma"]}
        hacim = bilim.haftalik_hacim(gunler, s["seviye"], ayar["oncelik"], kisisel, ayar["seans"], ayar["koruma"])
        rapor["bilim"] = {
            "hacim": hacim, "hacim_kaynak": bilim.HACIM_KAYNAK,
            "beslenme": bilim.beslenme(p["cinsiyet"], p["yas"], p["kilo"], p["boy_cm"], p["yag_orani"],
                                       p["hedef"], p["haftalik_gun"], s["seviye"]),
            "kanitlar": bilim.kanitlar(p, s["seviye"], hacim, kaynak, rapor["kan"].get("sonuclar"), rapor["program"]),
            "denetim": denetim.denetle(rapor["program"], s["seviye"], ayar["oncelik"]),
        }
        return rapor
