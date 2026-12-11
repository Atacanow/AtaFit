"""Eğitim hattı: veri → ön işleme → EDA → eğitim → değerlendirme → kayıt → (koşullu) yayın → tarayıcı paketi.

Kullanım:
    python -m atafit.egitim            # Kaggle verisiyle eğitir

Model yalnızca Kaggle verisiyle eğitilir; site kullanıcı verisi toplamaz (veriler kullanıcının tarayıcısında kalır).
"""
import json

from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

from . import ayarlar
from . import model as M
from .eda import eda_raporu
from .veri import HEDEF, OZ_TEMEL, kaggle_yukle, on_isle


def veri_sec():
    temiz, rapor = on_isle(kaggle_yukle(), OZ_TEMEL)
    return "kaggle", temiz, OZ_TEMEL, rapor


def calistir():
    tur, df, oz, on_rapor = veri_sec()
    print(f"[1] Veri: {tur}, {on_rapor}")

    surum_tahmini = f"v{len(M.kayit_oku()['surumler']) + 1}"
    klasor = ayarlar.RAPOR_DIZINI / surum_tahmini
    eda = eda_raporu(df, oz, klasor)
    print(f"[2] EDA: sınıflar {eda['sinif_dagilimi']}, azınlık oranı {eda['azinlik_orani']}")

    egitim_df, test_df = train_test_split(df, test_size=0.2, stratify=df[HEDEF], random_state=ayarlar.RANDOM_STATE)
    model, egitim_bilgi = M.egit(egitim_df[oz], egitim_df[HEDEF], oz)
    print(f"[3] Eğitim: {egitim_bilgi}")

    metrik = M.degerlendir(model, test_df[oz], test_df[HEDEF], df[oz], df[HEDEF])
    metrik.update(egitim_bilgi)
    yorum = M.metrik_yorumu(metrik)
    print("[4] Değerlendirme:\n    " + "\n    ".join(yorum))

    surum = M.kaydet(model, tur, oz, metrik, eda, on_rapor)

    # Terfi: yayındaki modeli AYNI test verisinde ölç, yeni model daha kötü değilse yayına al
    eski, eski_oz, eski_surum = M.yukle()
    karar = {"yeni": surum, "yeni_macro_f1": metrik["macro_f1"]}
    if eski is None:
        M.yayina_al(surum); karar["sonuc"] = "ilk model, yayına alındı"
    elif not set(eski_oz) <= set(test_df.columns):
        M.yayina_al(surum); karar["sonuc"] = "eski model bu veriyle ölçülemiyor, yeni model yayına alındı"
    else:
        eski_f1 = f1_score(test_df[HEDEF], eski.predict(test_df[eski_oz]), average="macro")
        karar.update(eski=eski_surum, eski_macro_f1=round(eski_f1, 4))
        if metrik["macro_f1"] >= eski_f1 - ayarlar.TERFI_TOLERANS:
            M.yayina_al(surum); karar["sonuc"] = "yeni model yayına alındı"
        else:
            karar["sonuc"] = "yeni model daha kötü, eski model yayında kaldı"
    print(f"[5] Terfi: {karar}")
    if M.kayit_oku()["yayinda"] == surum:   # tarayıcıdaki motor da yeni modeli kullansın
        from .web_paketi import yaz
        print(f"[6] Tarayıcı paketi: {yaz()}")

    (klasor / "metrikler.json").write_text(json.dumps({"metrikler": metrik, "terfi": karar}, ensure_ascii=False, indent=2))
    (klasor / "yorum.md").write_text(f"# {surum} ({tur})\n\n" + "\n".join(f"- {y}" for y in yorum)
                                     + f"\n\n**Terfi kararı:** {karar['sonuc']}\n")
    return {"surum": surum, "tur": tur, "metrikler": metrik, "yorum": yorum, "terfi": karar}


if __name__ == "__main__":
    calistir()
