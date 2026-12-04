"""SQLite veritabanı + KVKK gereksinimleri.

- Sağlık verisi (kan) yalnızca açık rızayla saklanır ve Fernet ile şifrelenir.
- Model eğitiminde yalnızca eğitim rızası veren kullanıcıların ölçümleri kullanılır.
- Kullanıcı verilerini indirebilir (taşınabilirlik) ve kalıcı olarak silebilir.
"""
import base64
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone

import pandas as pd
from cryptography.fernet import Fernet

from . import ayarlar
from .etiket import seviye_etiketi

SEMA = """
CREATE TABLE IF NOT EXISTS kullanicilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, olusturma TEXT NOT NULL,
    riza_saglik INTEGER NOT NULL DEFAULT 0, riza_egitim INTEGER NOT NULL DEFAULT 0, riza_tarihi TEXT);
CREATE TABLE IF NOT EXISTS olcumler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL, yas REAL, cinsiyet TEXT, kilo REAL, boy REAL, yag_orani REAL, dinlenik_nabiz REAL,
    haftalik_gun REAL, seans_suresi REAL, su REAL, spor_yili REAL,
    bench_kg REAL, bench_tekrar INTEGER, squat_kg REAL, squat_tekrar INTEGER,
    deadlift_kg REAL, deadlift_tekrar INTEGER, seviye INTEGER, dinlenme_sn REAL);
CREATE TABLE IF NOT EXISTS kan_sonuclari (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL, veri BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS antrenman_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL, sure_dk REAL, tamamlandi INTEGER NOT NULL DEFAULT 1);
"""
OLCUM_ALANLARI = ["yas", "cinsiyet", "kilo", "boy", "yag_orani", "dinlenik_nabiz", "haftalik_gun", "seans_suresi",
                  "su", "spor_yili", "dinlenme_sn", "bench_kg", "bench_tekrar", "squat_kg", "squat_tekrar", "deadlift_kg", "deadlift_tekrar"]


def _simdi():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fernet():
    anahtar = os.environ.get("ATAFIT_ANAHTAR")
    if anahtar:
        try:
            return Fernet(anahtar)
        except ValueError:   # Fernet biçiminde değilse (ör. Render'ın ürettiği rastgele metin) ondan türet
            return Fernet(base64.urlsafe_b64encode(hashlib.sha256(anahtar.encode()).digest()))
    else:   # geliştirme ortamı: anahtarı yerel dosyada tut (repoya girmez)
        dosya = ayarlar.KOK / ".anahtar"
        if not dosya.exists():
            dosya.write_bytes(Fernet.generate_key())
        anahtar = dosya.read_bytes()
    return Fernet(anahtar)


def baglan(yol=None):
    con = sqlite3.connect(yol or ayarlar.DB_YOLU, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SEMA)
    # Eski veritabanlarına yeni sütunu ekle (geçiş)
    if "dinlenme_sn" not in [r["name"] for r in con.execute("PRAGMA table_info(olcumler)")]:
        con.execute("ALTER TABLE olcumler ADD COLUMN dinlenme_sn REAL")
    return con


def kullanici_olustur(con, riza_saglik=False, riza_egitim=False):
    cur = con.execute("INSERT INTO kullanicilar (olusturma, riza_saglik, riza_egitim, riza_tarihi) VALUES (?,?,?,?)",
                      (_simdi(), int(riza_saglik), int(riza_egitim), _simdi()))
    con.commit()
    return cur.lastrowid


def kullanici(con, kid):
    r = con.execute("SELECT * FROM kullanicilar WHERE id=?", (kid,)).fetchone()
    return dict(r) if r else None


def riza_guncelle(con, kid, riza_saglik=None, riza_egitim=None):
    if riza_saglik is not None:
        con.execute("UPDATE kullanicilar SET riza_saglik=?, riza_tarihi=? WHERE id=?", (int(riza_saglik), _simdi(), kid))
        if not riza_saglik:   # rıza geri çekilirse sağlık verisi silinir
            con.execute("DELETE FROM kan_sonuclari WHERE kullanici_id=?", (kid,))
    if riza_egitim is not None:
        con.execute("UPDATE kullanicilar SET riza_egitim=?, riza_tarihi=? WHERE id=?", (int(riza_egitim), _simdi(), kid))
    con.commit()


def olcum_ekle(con, kid, olcum):
    kaldirislar = {h: (olcum.get(f"{h}_kg"), olcum.get(f"{h}_tekrar") or 1)
                   for h in ("bench", "squat", "deadlift") if olcum.get(f"{h}_kg")}
    seviye = seviye_etiketi(olcum["cinsiyet"], olcum["kilo"], kaldirislar)
    alanlar = OLCUM_ALANLARI + ["seviye"]
    degerler = [olcum.get(a) for a in OLCUM_ALANLARI] + [seviye]
    con.execute(f"INSERT INTO olcumler (kullanici_id, tarih, {', '.join(alanlar)}) VALUES (?, ?, {', '.join('?' * len(alanlar))})",
                [kid, _simdi(), *degerler])
    con.commit()
    return seviye


def kan_kaydet(con, kid, degerler):
    k = kullanici(con, kid)
    if not k or not k["riza_saglik"]:
        raise PermissionError("Sağlık verisi saklamak için açık rıza gerekli.")
    sifreli = _fernet().encrypt(json.dumps(degerler).encode())
    con.execute("INSERT INTO kan_sonuclari (kullanici_id, tarih, veri) VALUES (?,?,?)", (kid, _simdi(), sifreli))
    con.commit()


def kan_son(con, kid):
    r = con.execute("SELECT veri FROM kan_sonuclari WHERE kullanici_id=? ORDER BY id DESC LIMIT 1", (kid,)).fetchone()
    return json.loads(_fernet().decrypt(r["veri"])) if r else None


def antrenman_ekle(con, kid, sure_dk, tamamlandi=True):
    con.execute("INSERT INTO antrenman_kayitlari (kullanici_id, tarih, sure_dk, tamamlandi) VALUES (?,?,?,?)",
                (kid, _simdi(), sure_dk, int(tamamlandi)))
    con.commit()


def egitim_verisi(con):
    """Eğitim rızası veren kullanıcıların etiketli EN SON ölçümü (kullanıcı başına tek satır)."""
    df = pd.read_sql_query("""
        SELECT o.* FROM olcumler o JOIN kullanicilar k ON k.id = o.kullanici_id
        WHERE k.riza_egitim = 1 AND o.seviye IS NOT NULL
          AND o.id = (SELECT MAX(id) FROM olcumler WHERE kullanici_id = o.kullanici_id AND seviye IS NOT NULL)
    """, con)
    df["kaynak"] = "canli"
    return df


def disari_aktar(con, kid):
    return {
        "kullanici": kullanici(con, kid),
        "olcumler": [dict(r) for r in con.execute("SELECT * FROM olcumler WHERE kullanici_id=?", (kid,))],
        "kan_sonuclari": [json.loads(_fernet().decrypt(r["veri"]))
                          for r in con.execute("SELECT veri FROM kan_sonuclari WHERE kullanici_id=?", (kid,))],
        "antrenmanlar": [dict(r) for r in con.execute("SELECT * FROM antrenman_kayitlari WHERE kullanici_id=?", (kid,))],
    }


def sil(con, kid):
    con.execute("DELETE FROM kullanicilar WHERE id=?", (kid,))   # CASCADE ile her şey silinir
    con.commit()
