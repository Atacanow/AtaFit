# 🏋️ AtaFit — Spor Asistanın!

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Atacanow/AtaFit/blob/main/AtaFit.ipynb)

**Ders konusu:** Sınıflandırma — Lojistik Regresyon
**Hazırlayan:** Atacan Aydın

AtaFit, **lojistik regresyon** ile antrenman seviyeni tahmin eden ve bunu kan değerlerin, yağ oranın, zayıf bölgelerin ve hedefinle birleştirip sana kişisel bir yol haritası çıkaran bir sporcu asistanı.

## Ne yapıyor? — "BANA YARDIM ET"

| | Modül | Nasıl? |
|---|---|---|
| 🩸 | **Kan değerleri** | Tahlil PDF'ini okur (`pdfplumber`) ya da elle girilen değerleri alır. Referans dışı değerleri işaretler, gidilmesi gereken branşları ve tahlilde eksik olan testleri listeler. |
| 📏 | **Yağ oranı** | Biliyorsan kullanır. Bilmiyorsan mezura ölçülerinden (US Navy formülü) tahmin eder ve nasıl ölçeceğini anlatır. |
| 🤖 | **Seviye tahmini** | 3 sınıflı **lojistik regresyon** (1-Başlangıç, 2-Orta, 3-İleri). Kaç yıldır spor yaptığın güvenlik amaçlı üst sınır olarak kullanılır. |
| 📸 | **Eksik bölgeler** | Boy fotoğraflarını yükleyip zayıf bölgelerini seçersin. Program bu bölgelere öncelik ve ek hacim verir. |
| 🎯 | **Program** | Hedefe (yağ yakma / kas / kuvvet / genel sağlık), seviyeye ve gün sayısına göre haftalık program ve kardiyo önerisi. |

> ⚠️ AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleri bölümü sadece hangi değere dikkat etmen ve hangi doktora gitmen gerektiğini gösterir.

## Ödev şartları

| Şart | Notebook bölümü |
|---|---|
| 1. Veri seti ve ön işleme | §1, §3: eksik/tekrar kontrolü, BMI tutarlılığı, IQR aykırı değer analizi, özellik mühendisliği, stratified ayrım, Pipeline içinde ölçekleme ve one-hot |
| 2. Model eğitimi ve doğru uygulama | §4: multinomial lojistik regresyon, sızıntısız Pipeline, 5 katlı stratified CV ile `C` ve `class_weight` araması, baseline |
| 3. Keşifçi veri analizi (EDA) | §2: sınıf dengesi, dağılımlar, seviyeye göre boxplot'lar, korelasyon, çoklu doğrusallık |
| 4. Model değerlendirme ve metrik yorumlama | §5: accuracy, balanced accuracy, macro F1, log loss, ROC-AUC, karışıklık matrisi, CV kararlılığı, öğrenme eğrisi, katsayı ve odds yorumu, sızıntı testi |

## Sonuçlar (test seti, 195 kişi)

| Model | Accuracy | Macro F1 | ROC-AUC |
|---|---|---|---|
| Baseline (en sık sınıf) | 0.421 | 0.197 | 0.500 |
| A) Tüm özellikler | 0.872 | 0.894 | 0.972 |
| **B) Asistan modeli** ✅ | **0.882** | **0.902** | **0.972** |
| C) Sızıntı testi (gün + süre olmadan) | 0.533 | 0.614 | 0.737 |

- İleri seviye kusursuz ayrılıyor. Hataların hepsi başlangıç ile orta seviye arasında.
- 5 katlı CV'de macro F1 **0.901 ± 0.003**. Aşırı öğrenme yok.
- Sızıntı testi, performansın büyük kısmının haftalık gün sayısı ve seans süresinden geldiğini gösteriyor. Veri büyük ihtimalle sentetik. Ayrıntılı yorum notebook'un §5 bölümünde.

## Veri seti

[Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset) (Vala Khorasani, Kaggle). 973 kişi, 15 sütun. Notebook veriyi `data/` klasöründen okur. Klasör yoksa Kaggle'dan veya yedek bir kopyadan otomatik indirir.

## Çalıştırma

**Colab:** Yukarıdaki rozete tıkla → *Çalışma zamanı → Tümünü çalıştır*. Kendi bilgilerin için §6.6'daki formu doldur.

**Yerel:**
```bash
pip install -r requirements.txt
jupyter notebook AtaFit.ipynb
```

## Proje yapısı

```
AtaFit/
├── AtaFit.ipynb        # Bütün analiz, model ve asistan
├── data/               # (isteğe bağlı) gym_members_exercise_tracking.csv
├── requirements.txt
└── README.md
```

## Gelecek çalışmalar

- "Kaç yıldır spor yapıyor" bilgisini de içeren gerçek kullanıcı verisiyle yeniden eğitim
- Poz tahmini (MediaPipe) ile fotoğraftan otomatik zayıf bölge tespiti
- Random Forest / XGBoost ile karşılaştırma
- Streamlit web arayüzü
