"""Yayındaki modeli ve kural tablolarını tarayıcının okuyabileceği tek bir JSON dosyasına aktarır.

GitHub Pages'te sunucu olmadan da rapor üretilebilsin diye: lojistik regresyonun katsayıları,
ölçekleyicinin ortalama/standart sapması ve kan, program, dinlenme kuralları docs/veri/atafit.json'a yazılır.
Eğitim hattı yeni bir modeli yayına aldığında bu dosya otomatik yenilenir. Elle çalıştırmak için:

    python -m atafit.web_paketi
"""
import json

from . import asistan, ayarlar, bilim, denetim, form, kan, kendi, program, sss, teshis
from . import model as M


def hedef_dosya():
    return ayarlar.KOK / "docs" / "veri" / "atafit.json"


def model_paketi():
    model, ozellikler, surum = M.yukle()
    if model is None:
        raise SystemExit("Yayında model yok. Önce: python -m atafit.egitim")
    on, clf = model.named_steps["on_isleme"], model.named_steps["clf"]
    olcek = on.named_transformers_["sayisal"]
    kod = on.named_transformers_["kategorik"]
    sayisal = list(on.transformers_[0][2])
    kategorik = []
    dusenler = kod.drop_idx_ if kod.drop_idx_ is not None else [None] * len(kod.categories_)
    for ad, kategoriler, dusen in zip(on.transformers_[1][2], kod.categories_, dusenler):
        kalan = [str(k) for i, k in enumerate(kategoriler) if dusen is None or i != dusen]
        kategorik.append({"ad": ad, "kategoriler": kalan})
    kayit = M.kayit_oku()
    bilgi = next(s for s in kayit["surumler"] if s["surum"] == surum)
    return {
        "surum": surum, "ozellikler": ozellikler,
        "sayisal": sayisal, "ortalama": olcek.mean_.tolist(), "olcek": olcek.scale_.tolist(),
        "kategorik": kategorik,
        "siniflar": [int(c) for c in clf.classes_], "katsayi": clf.coef_.tolist(), "sabit": clf.intercept_.tolist(),
        "bilgi": bilgi,
        "surum_gecmisi": [{k: s[k] for k in ("surum", "tarih", "tur", "yayinlandi")} | {"macro_f1": s["metrikler"]["macro_f1"]}
                          for s in kayit["surumler"]],
    }


def kurallar():
    return {
        "kan_referans": kan.KAN_REFERANS, "onerilen_panel": kan.ONERILEN_PANEL,
        "bolgeler": program.BOLGELER, "hareketler": program.HAREKETLER, "gunler": program.GUNLER,
        "dongu": program.DONGU, "tam_vucut": program.TAM_VUCUT, "tam_vucut_alternatif": program.TAM_VUCUT_ALTERNATIF,
        "tam_vucut_ek": program.TAM_VUCUT_EK, "deadlift_seans_ust": program.DEADLIFT_SEANS_UST,
        "bacak_alternatif": program.BACAK_ALTERNATIF, "baslangic_kucuk": sorted(program.BASLANGIC_KUCUK), "makine_adlari": sorted(bilim.MAKINE_ADLARI), "tam_vucut_en_kisa": program.TAM_VUCUT_EN_KISA, "gun_kaslari": program.GUN_KASLARI, "her_gune": program.HER_GUNE,
        "seans_araligi": {str(s): list(v) for s, v in program.SEANS_ARALIGI.items()},
        "tekrar": program.TEKRAR, "tekrar_baslangic": program.TEKRAR_BASLANGIC, "dinlenme": program.DINLENME,
        "zayif_ek": program.ZAYIF_EK, "ek_hareket": program.EK_HAREKET, "en_fazla_set": program.EN_FAZLA_SET,
        "alternatif": program.ALTERNATIF, "set_tavanlari": list(program.SET_TAVANLARI),
        "seans_sureleri": list(program.SEANS_SURELERI), "seans_set_secenekleri": list(program.SEANS_SET_SECENEKLERI),
        "oncelik_siniri": {str(g): n for g, n in program.ONCELIK_SINIRI.items()},
        "koruma_yas": program.KORUMA_YAS, "koruma_disi_hedef": program.KORUMA_DISI_HEDEF,
        "koruma_set": program.KORUMA_SET, "oncelikli_set": program.ONCELIKLI_SET,
        "uc_setlik": sorted(program.UC_SETLIK), "sinir_yuku": program.SINIR_YUKU, "tukenise_kadar": sorted(program.TUKENISE_KADAR),
        "cok_eklemli": sorted(program.COK_EKLEMLI), "mezosiklus": program.MEZOSIKLUS,
        "hedef_ayar": program.HEDEF_AYAR,
        "dinlenme_aralik": asistan.DINLENME_ARALIK, "uyari": asistan.UYARI,
        "denetim": {"kaslar": denetim.KASLAR, "ana_kaslar": denetim.ANA_KASLAR, "bolge_kas": denetim.BOLGE_KAS,
                    "kas_katki": denetim.KAS_KATKI, "uzun_pozisyon": denetim.UZUN_POZISYON,
                    "kaliplar": denetim.KALIPLAR, "uzun_zorunlu": list(denetim.UZUN_ZORUNLU),
                    "agir_kaliplar": list(denetim.AGIR_KALIPLAR), "agir_disi": sorted(denetim.AGIR_DISI),
                    "hedef_hacim": {str(k): v for k, v in denetim.HEDEF_HACIM.items()},
                    "gun_kisiti": {str(k): v for k, v in denetim.GUN_KISITI.items()},
                    "karin_alt": {str(k): v for k, v in denetim.KARIN_ALT.items()},
                    "zayif_ek": {str(k): v for k, v in denetim.ZAYIF_EK.items()},
                    "seans_set_ust": denetim.SEANS_SET_UST, "baslangic_seans_set_ust": denetim.BASLANGIC_SEANS_SET_UST, "koruma_alt": denetim.KORUMA_ALT, "zayif_ust": denetim.ZAYIF_UST,
                    "seans_ust": denetim.SEANS_UST, "sure_ust": denetim.SURE_UST, "dongu_gun": denetim.DONGU_GUN,
                    "olcutler": [{"id": i, "ad": ad, "kaynak": k} for i, ad, k in denetim.OLCUTLER]},
        "bilim": {"kaynaklar": bilim.KAYNAKLAR, "hacim_kaynak": bilim.HACIM_KAYNAK,
                  "aktivite": bilim.AKTIVITE, "kcal_kg": bilim.KCAL_KG_YAG,
                  "hedef": {h: {**v, "fazla": {str(k): x for k, x in v.get("fazla", {}).items()}} if "fazla" in v else v
                            for h, v in bilim.BESLENME_HEDEF.items()},
                  "yag_kalori_oran": bilim.YAG_KALORI_ORAN, "bulgular": bilim.BULGULAR},
        "kendi": {"es_ad": kendi.ES_AD, "dinlenme_secenekleri": kendi.DINLENME_SECENEKLERI,
                  "seans_araligi": list(kendi.SEANS_ARALIGI), "sure_sinir": list(kendi.SURE_SINIR),
                  "set_sinir": list(kendi.SET_SINIR), "deneyim_sinir": list(kendi.DENEYIM_SINIR),
                  "gun_ust": kendi.GUN_UST, "hareket_ust": kendi.HAREKET_UST, "set_araligi": list(kendi.SET_ARALIGI),
                  "ad_ust": kendi.AD_UST, "komsu_kas": kendi.KOMSU_KAS, "agir_hafif": kendi.AGIR_HAFIF,
                  "temel_ek": kendi.TEMEL_EK, "temel_kas": kendi.TEMEL_KAS, "uzun_ek": kendi.UZUN_EK,
                  "ek_kas_bolge": kendi.EK_KAS_BOLGE, "hacim_koru": list(kendi.HACIM_KORU),
                  "dalga": list(kendi.DALGA)},
        "teshis": teshis.paket(),
        "form": form.paket(),
        "sss": [{k: g[k] for k in ("id", "konu", "soru", "anahtar", "cevap", "kaynak")}
                | {"guvenlik": bool(g.get("guvenlik")), "kisisel": g.get("kisisel")} for g in sss.SSS],
    }


def yaz():
    dosya = hedef_dosya()
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.write_text(json.dumps({"model": model_paketi(), "kurallar": kurallar()}, ensure_ascii=False,
                                separators=(",", ":")), encoding="utf8")
    return dosya


if __name__ == "__main__":
    print("Yazıldı:", yaz())
