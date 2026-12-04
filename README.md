# 🏋️ AtaFit — Spor Asistanın!

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Atacanow/AtaFit/blob/main/AtaFit.ipynb)

**Ders konusu:** Sınıflandırma — Lojistik Regresyon
**Hazırlayan:** Atacan Aydın

AtaFit, **lojistik regresyon** ile antrenman seviyeni tahmin eden ve bunu kan değerlerin, yağ oranın, zayıf bölgelerin ve hedefinle birleştirip sana kişisel bir yol haritası çıkaran bir sporcu asistanı. Proje iki parçadan oluşuyor:

1. **`AtaFit.ipynb`:** Ödevin bütün analizleri (veri, EDA, model, değerlendirme) ve asistanın demosu.
2. **Web servisi (`atafit/` + `api/`):** Canlı kullanıcı verisiyle sürekli yeniden eğitilen modeli kullanan FastAPI backend. Arayüz daha sonra eklenecek.

## Ne yapıyor? — "BANA YARDIM ET"

| | Modül | Nasıl? |
|---|---|---|
| 🩸 | **Kan değerleri** | Tahlil PDF'ini okur (`pdfplumber`) ya da elle girilen değerleri alır. Referans dışı değerleri işaretler, gidilmesi gereken branşları ve tahlilde eksik olan testleri listeler. |
| 📏 | **Yağ oranı** | Biliyorsan kullanır. Bilmiyorsan mezura ölçülerinden (US Navy formülü) tahmin eder. |
| 🤖 | **Seviye tahmini** | 3 sınıflı **lojistik regresyon** (1-Başlangıç, 2-Orta, 3-İleri). Kaç yıldır spor yaptığın güvenlik amaçlı üst sınır olarak kullanılır. |
| 📸 | **Eksik bölgeler** | Zayıf bölgelerini seçersin. Program bu bölgelere öncelik ve ek hacim verir. |
| 🎯 | **Program** | Hedefe, seviyeye ve gün sayısına göre haftalık program ve kardiyo önerisi. |

> ⚠️ AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleri bölümü sadece hangi değere dikkat etmen ve hangi doktora gitmen gerektiğini gösterir.

## Ödev şartları

Şartlar hem notebook'ta hem de canlı eğitim hattında (her yeniden eğitimde otomatik olarak) karşılanır.

| Şart | Notebook | Canlı eğitim hattı (`python -m atafit.egitim`) |
|---|---|---|
| 1. Veri seti ve ön işleme | §1, §3 | `veri.on_isle`: eksik değer, fizyolojik aralık kontrolü, tekrar silme, BMI'yi yeniden hesaplama, rıza filtresi; satır başına atılma raporu |
| 2. Model eğitimi ve doğru uygulama | §4 | `model.egit`: Pipeline içinde ölçekleme ve one-hot, sadece eğitim verisinde 5 katlı stratified GridSearchCV, etiket sızıntısı olmadan özellik seçimi |
| 3. Keşifçi veri analizi (EDA) | §2 | `eda.eda_raporu`: her sürüm için `reports/vN/` altında sınıf dengesi, korelasyonlar, grafikler |
| 4. Model değerlendirme ve metrik yorumlama | §5 | `model.degerlendir` + `metrik_yorumu`: accuracy, balanced accuracy, macro F1, log loss, ROC-AUC, karışıklık matrisi, baseline, 5 katlı CV ve otomatik Türkçe yorum |

## Sonuçlar

**Kaggle verisi (notebook, test seti 195 kişi):**

| Model | Accuracy | Macro F1 | ROC-AUC |
|---|---|---|---|
| Baseline (en sık sınıf) | 0.421 | 0.197 | 0.500 |
| A) Tüm özellikler | 0.872 | 0.894 | 0.972 |
| **B) Asistan modeli** ✅ | **0.882** | **0.902** | **0.972** |
| C) Sızıntı testi (gün + süre olmadan) | 0.533 | 0.614 | 0.737 |

Sızıntı testi, Kaggle verisinin büyük ihtimalle sentetik olduğunu ve performansın çoğunun iki değişkenden geldiğini gösteriyor. Bu yüzden canlı veriye geçiş planlandı (aşağıda).

## Canlı veri ve sürekli eğitim

**Etiket sorunu:** Kullanıcıya "seviyen ne?" diye sormak yanlı etiket üretir. AtaFit bunun yerine bench, squat ve deadlift için girilen ağırlık ve tekrardan 1RM tahmin eder (Epley formülü). 1RM'nin vücut ağırlığına oranını kuvvet standartlarıyla karşılaştırarak **objektif seviye etiketi** üretir (`atafit/etiket.py`). Kaldırış değerleri etiketi ürettiği için modele **özellik olarak verilmez**, yoksa hedef sızıntısı olur.

**Eğitim hattı:**
1. Eğitim rızası veren kullanıcıların etiketli son ölçümleri alınır.
2. En az 150 kullanıcı ve her sınıftan en az 15 kişi varsa **canlı model** (+ `spor_yili` özelliği) eğitilir. Yoksa Kaggle modeli kullanılır.
3. Ön işleme, EDA, eğitim ve değerlendirme otomatik çalışır.
4. Model `models/vN.joblib` olarak, metrikleri `models/kayit.json` dosyasına sürümlü kaydedilir.
5. **Terfi kuralı:** Yeni model ile yayındaki model aynı test verisinde ölçülür. Yeni model daha kötü değilse (macro F1 toleransı 0.01) yayına alınır, değilse eski model yayında kalır.

**Simülasyon denemesi** (`scripts/demo_veri_uret.py`, 500 sahte kullanıcı, **gerçek veri değildir**): Canlı model macro F1 **0.61** (baseline 0.27). Aynı test verisinde Kaggle modeli 0.51 aldığı için yeni model otomatik olarak yayına alındı. Gerçekçi ve gürültülü veride skorların Kaggle'daki kadar yüksek çıkmaması beklenen bir durum.

## KVKK

Kan değerleri **özel nitelikli kişisel veri** sayılır:
- Kan sonuçları yalnızca **açık sağlık rızasıyla** saklanır ve veritabanında **şifrelenir** (Fernet, anahtar `ATAFIT_ANAHTAR` ortam değişkeninde).
- Rıza geri çekilirse kan verileri anında silinir.
- Model eğitiminde yalnızca **eğitim rızası** veren kullanıcıların verisi kullanılır. Kan verisi eğitimde hiç kullanılmaz.
- `GET /kullanicilar/{id}/verilerim` ile veriler indirilebilir, `DELETE /kullanicilar/{id}` ile her şey kalıcı olarak silinir.

## API

| Uç nokta | Ne yapar |
|---|---|
| `POST /kullanicilar` | Kayıt (sağlık ve eğitim rızaları) |
| `PATCH /kullanicilar/{id}/riza` | Rızaları güncelle |
| `POST /kullanicilar/{id}/olcumler` | Vücut ve kaldırış ölçümü ekle → objektif seviye etiketi |
| `POST /kullanicilar/{id}/antrenman` | Antrenman kaydı (ileride bırakma riski modeli için) |
| `POST /kan/oku` | Tahlil PDF'ini oku (rıza varsa şifreli kaydet) |
| `POST /yardim-et` | **BANA YARDIM ET** raporu (JSON) |
| `GET /model` | Yayındaki model, metrikleri ve sürüm geçmişi |
| `POST /admin/yeniden-egit` | Yeniden eğitim (`x-admin-anahtar` başlığı gerekir) |
| `GET /kullanicilar/{id}/verilerim`, `DELETE /kullanicilar/{id}` | KVKK: verileri indir / sil |

## Çalıştırma

```bash
pip install -r requirements.txt
python -m atafit.egitim                      # ilk modeli eğit (canlı veri yoksa Kaggle)
uvicorn api.main:app --reload                # API → http://127.0.0.1:8000/docs
pytest -q                                    # testler

# Canlı hattı denemek için (SİMÜLASYON verisi):
python scripts/demo_veri_uret.py --adet 500
python -m atafit.egitim
```

**Notebook:** README'nin başındaki rozetle Colab'da aç → *Tümünü çalıştır*.

## Proje yapısı

```
AtaFit/
├── AtaFit.ipynb            # Ödev: analiz, model, değerlendirme, asistan demosu
├── atafit/
│   ├── ayarlar.py          # yollar ve eşikler
│   ├── veri.py             # veri yükleme + ön işleme
│   ├── etiket.py           # kaldırışlardan objektif seviye etiketi
│   ├── eda.py              # otomatik EDA raporu
│   ├── model.py            # eğitim, değerlendirme, metrik yorumu, sürüm kaydı
│   ├── egitim.py           # uçtan uca eğitim hattı (CLI)
│   ├── kan.py  yag.py  program.py  asistan.py
│   └── db.py               # SQLite + rıza + şifreleme
├── api/main.py             # FastAPI
├── scripts/demo_veri_uret.py
├── tests/test_atafit.py
└── data/                   # (isteğe bağlı) Kaggle CSV
```

## Yol haritası (1 ay)

- [x] **Hafta 1:** Modüler yapı, API, veritabanı, KVKK, objektif etiketleme, sürümlü yeniden eğitim
- [ ] **Hafta 2:** Gerçek kullanıcı verisi toplamaya başlama, zamanlanmış haftalık yeniden eğitim, e-Nabız ve laboratuvar PDF'leriyle kan okuyucu testleri
- [ ] **Hafta 3:** Yeni lojistik regresyon modelleri: **programı bırakma riski** (antrenman kayıtlarından) ve **hedefe ulaşma olasılığı**. Random Forest ile karşılaştırma
- [ ] **Hafta 4:** Fotoğraftan vücut oranı çıkarma (MediaPipe Pose), web arayüzü, sunum
