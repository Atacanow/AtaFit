"""'BANA YARDIM ET': bütün modülleri birleştirip JSON uyumlu rapor üretir."""
import pandas as pd

from . import model as model_mod
from .ayarlar import SEVIYE_ADLARI
from .kan import KAN_REFERANS, ONERILEN_PANEL, kan_degerlendir
from .program import program_olustur
from .yag import yag_kategorisi, yag_orani_navy

UYARI = "Bu rapor bilgilendirme amaçlıdır, tıbbi tavsiye değildir."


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
                 "haftalik_gun": p["haftalik_gun"], "seans_suresi": p["seans_suresi"], "su": p["su"],
                 "spor_yili": p["spor_yili"]}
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
                "ipucu": "Tahlilden önceki 48 saat ağır antrenman yapma (CK, AST ve kreatinini yükseltebilir).",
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
        program, ayar = program_olustur(s["seviye"], p["hedef"], p["haftalik_gun"], zayif)
        notlar = ["Bütün tekrarları temiz formla tamamladığında ağırlığı %2.5-5 artır."]
        if s["seviye"] >= 2:
            notlar.append("Her 6-8 haftada bir hafif hafta (deload) yap: setleri yarıya indir.")
        if kan and any(r["Test"] in ("Hemoglobin", "Ferritin") and "Düşük" in r["Durum"]
                       for r in rapor["kan"]["sonuclar"]):
            notlar.append("Demir/hemoglobin değerin düşük görünüyor. Doktor kontrolüne kadar yorgunluk hissedersen yoğunluğu azalt.")
        rapor["program"] = {"hedef": ayar["ad"], "gun_sayisi": len(program), "zayif_bolgeler": zayif,
                            "gunler": [{"gun": g, "hareketler": t.to_dict("records")} for g, t in program],
                            "kardiyo": ayar["kardiyo"], "notlar": notlar}
        return rapor
