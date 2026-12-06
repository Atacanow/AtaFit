"""AtaFit web API (FastAPI).

Çalıştırma:  uvicorn api.main:app --reload
Dokümantasyon: http://127.0.0.1:8000/docs
"""
import io
import os
from typing import Literal, Optional

from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from atafit import db, egitim
from atafit import model as M
from atafit.asistan import Asistan
from atafit.kan import KAN_REFERANS, kan_metninden_oku
from atafit.yag import yag_orani_navy

app = FastAPI(title="AtaFit API", version="0.2.0",
              description="Kişisel sporcu asistanı. Tıbbi tavsiye değildir.")
con = db.baglan()
asistan = Asistan()
ADMIN_ANAHTAR = os.environ.get("ATAFIT_ADMIN", "gelistirme")
WEB = Path(__file__).resolve().parent.parent / "docs"   # GitHub Pages da bu klasörü yayınlar

# GitHub Pages'teki arayüzün bu sunucuya istek atabilmesi için
IZINLI = os.environ.get("ATAFIT_CORS", "https://atacanow.github.io,http://localhost:8000,http://127.0.0.1:8000")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in IZINLI.split(",")],
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/saglik", tags=["model"])
def saglik():
    return {"durum": "ok", "model": asistan.surum}

BOLGE = Literal["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"]


class KayitIstek(BaseModel):
    riza_saglik: bool = Field(False, description="Kan değerlerimin şifreli saklanmasına açık rıza veriyorum")
    riza_egitim: bool = Field(False, description="Ölçümlerimin anonim olarak model eğitiminde kullanılmasına izin veriyorum")


class Olcum(BaseModel):
    yas: int = Field(..., ge=14, le=90)
    cinsiyet: Literal["Erkek", "Kadın"]
    kilo: float = Field(..., ge=30, le=250)
    boy_cm: float = Field(..., ge=130, le=230)
    yag_orani: Optional[float] = Field(None, ge=3, le=60)
    boyun_cm: Optional[float] = None
    bel_cm: Optional[float] = None
    kalca_cm: Optional[float] = None
    dinlenik_nabiz: float = Field(..., ge=30, le=120)
    haftalik_gun: int = Field(..., ge=0, le=7)
    dinlenme_sn: int = Field(..., ge=15, le=600, description="setler arası dinlenme (saniye)")
    su: float = Field(..., ge=0.3, le=8, description="litre/gün")
    spor_yili: float = Field(..., ge=0, le=60)
    bench_kg: Optional[float] = None
    bench_tekrar: Optional[int] = Field(None, ge=1, le=10)
    squat_kg: Optional[float] = None
    squat_tekrar: Optional[int] = Field(None, ge=1, le=10)
    deadlift_kg: Optional[float] = None
    deadlift_tekrar: Optional[int] = Field(None, ge=1, le=10)


class YardimIstek(Olcum):
    hedef: Literal["yag_yakma", "kas_kazanimi", "kuvvet", "genel_saglik"]
    zayif_bolgeler: list[BOLGE] = []
    kisisel: Optional[dict] = Field(None, description="{'set_tavani': 8-20, 'seans_dk': 45|60|80, 'kacinilan': [hareket anahtarı]}")
    kan:Optional[dict[str, float]] = Field(None, description="Elle giriş, ör. {'vitamin_d': 14}")
    kayitli_kan_kullan: bool = False


def _kullanici_kontrol(kid):
    if not db.kullanici(con, kid):
        raise HTTPException(404, "Kullanıcı bulunamadı")


def _profil(o: Olcum):
    p = o.model_dump()
    if p["yag_orani"] is None and p["boyun_cm"] and p["bel_cm"]:
        p["olculer"] = {"boyun_cm": p["boyun_cm"], "bel_cm": p["bel_cm"],
                        **({"kalca_cm": p["kalca_cm"]} if p["kalca_cm"] else {})}
    return p


@app.post("/kullanicilar", tags=["kullanıcı"])
def kullanici_olustur(istek: KayitIstek):
    return {"kullanici_id": db.kullanici_olustur(con, istek.riza_saglik, istek.riza_egitim)}


@app.patch("/kullanicilar/{kid}/riza", tags=["kullanıcı"])
def riza(kid: int, istek: KayitIstek):
    _kullanici_kontrol(kid)
    db.riza_guncelle(con, kid, istek.riza_saglik, istek.riza_egitim)
    return db.kullanici(con, kid)


@app.get("/kullanicilar/{kid}/verilerim", tags=["KVKK"])
def verilerim(kid: int):
    _kullanici_kontrol(kid)
    return db.disari_aktar(con, kid)


@app.delete("/kullanicilar/{kid}", tags=["KVKK"])
def hesabi_sil(kid: int):
    _kullanici_kontrol(kid)
    db.sil(con, kid)
    return {"silindi": True}


@app.post("/kullanicilar/{kid}/olcumler", tags=["veri"])
def olcum_ekle(kid: int, o: Olcum):
    _kullanici_kontrol(kid)
    p = o.model_dump()
    if p["yag_orani"] is None and p["boyun_cm"] and p["bel_cm"]:
        try:
            p["yag_orani"] = round(yag_orani_navy(p["cinsiyet"], p["boy_cm"], p["boyun_cm"], p["bel_cm"], p["kalca_cm"]), 1)
        except (ValueError, ZeroDivisionError):
            pass
    p["boy"] = p.pop("boy_cm") / 100
    seviye = db.olcum_ekle(con, kid, p)
    return {"kaydedildi": True, "objektif_seviye": seviye,
            "not": None if seviye else "Seviye etiketi için en az bir kaldırış (bench/squat/deadlift) girin."}


@app.post("/kullanicilar/{kid}/antrenman", tags=["veri"])
def antrenman(kid: int, sure_dk: float, tamamlandi: bool = True):
    _kullanici_kontrol(kid)
    db.antrenman_ekle(con, kid, sure_dk, tamamlandi)
    return {"kaydedildi": True}


@app.get("/bilim/kaynaklar", tags=["bilim"])
def bilim_kaynaklar():
    from atafit.bilim import kaynak_listesi
    return kaynak_listesi()


@app.get("/soru", tags=["asistan"])
def soru_sor(q: str = Query(..., min_length=2, max_length=300)):
    """Soru sor: kaynaklı hazır cevaplar arasında arama (teşhis ve doz vermez)."""
    from atafit.sss import cevapla
    return cevapla(q)


class SetKaydi(BaseModel):
    kg: float = Field(..., ge=0, le=1000)
    tekrar: int = Field(..., ge=0, le=100)


class SeansKaydi(BaseModel):
    rir: int = Field(2, ge=0, le=5, description="O haftanın tükenişe kalan tekrar hedefi")
    setler: list[SetKaydi]


class OneriIstek(BaseModel):
    hareket: str
    tekrar: str = Field(..., description="Programdaki tekrar aralığı, ör. '4-6'")
    gecmis: list[SeansKaydi] = Field([], description="Bu hareketin deload dışı seansları, en yeniden eskiye")
    deload: bool = False
    rir: int = Field(2, ge=0, le=5, description="Bu haftanın tükenişe kalan tekrar hedefi")


@app.post("/takip/oneri", tags=["takip"])
def takip_oneri(istek: OneriIstek):
    """İdman takibi: bir sonraki seansın ağırlık önerisi (çift ilerleme)."""
    from atafit.takip import ilerleme_oner
    return ilerleme_oner(istek.hareket, istek.tekrar, [s.model_dump() for s in istek.gecmis], istek.deload, istek.rir)


@app.get("/kan/testler", tags=["kan"])
def kan_testleri():
    return [{"anahtar": k, "ad": r["ad"], "birim": r["birim"]} for k, r in KAN_REFERANS.items()]


@app.post("/kan/oku", tags=["kan"])
async def kan_pdf_oku(dosya: UploadFile = File(...), kullanici_id: Optional[int] = None,
                      cinsiyet: Optional[Literal["Erkek", "Kadın"]] = None):
    """Tahlil PDF'ini okur. kullanici_id verilirse ve sağlık rızası varsa şifreli kaydeder."""
    import pdfplumber
    icerik = await dosya.read()
    try:
        with pdfplumber.open(io.BytesIO(icerik)) as pdf:
            metin = "\n".join((s.extract_text() or "") for s in pdf.pages)
    except Exception:
        raise HTTPException(400, "PDF okunamadı")
    degerler = kan_metninden_oku(metin, cinsiyet)
    kaydedildi = False
    if kullanici_id is not None:
        _kullanici_kontrol(kullanici_id)
        try:
            db.kan_kaydet(con, kullanici_id, degerler); kaydedildi = True
        except PermissionError as e:
            raise HTTPException(403, str(e))
    return {"degerler": degerler, "bulunamayan": [KAN_REFERANS[k]["ad"] for k in KAN_REFERANS if k not in degerler],
            "kaydedildi": kaydedildi}


@app.post("/yardim-et", tags=["asistan"])
def yardim_et(istek: YardimIstek, kullanici_id: Optional[int] = None):
    """BANA YARDIM ET: kan + yağ oranı + seviye + program raporu."""
    kan = istek.kan
    if istek.kayitli_kan_kullan and kullanici_id is not None:
        _kullanici_kontrol(kullanici_id)
        kan = db.kan_son(con, kullanici_id) or kan
    try:
        return asistan.yardim_et(_profil(istek), kan=kan)
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@app.get("/model", tags=["model"])
def model_durumu():
    kayit = M.kayit_oku()
    yayinda = next((s for s in kayit["surumler"] if s["surum"] == kayit["yayinda"]), None)
    return {"yayinda": yayinda, "surum_gecmisi": [
        {k: s[k] for k in ("surum", "tarih", "tur", "yayinlandi")} | {"macro_f1": s["metrikler"]["macro_f1"]}
        for s in kayit["surumler"]]}


@app.post("/admin/yeniden-egit", tags=["model"])
def yeniden_egit(x_admin_anahtar: str = Header(...), kaggle: bool = False):
    if x_admin_anahtar != ADMIN_ANAHTAR:
        raise HTTPException(401, "Yetkisiz")
    sonuc = egitim.calistir(zorla_kaggle=kaggle, con=con)
    asistan.yenile()
    return {k: sonuc[k] for k in ("surum", "tur", "yorum", "terfi")}


# Arayüz: API yollarından SONRA bağlanır, böylece API yollarını ezmez
app.mount("/", StaticFiles(directory=WEB, html=True), name="arayuz")
