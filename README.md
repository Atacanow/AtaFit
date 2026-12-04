# 🏋️ AtaFit — Spor Asistanın!


AtaFit ile antrenman seviyeni tahmin eden ve bunu kan değerlerin, yağ oranın, zayıf bölgelerin ve hedefinle birleştirip sana kişisel bir yol haritası çıkaran bir sporcu asistanı.

## Ne yapıyor? — "BANA YARDIM ET"

| | Modül | Nasıl? |
|---|---|---|
| 🩸 | **Kan değerleri** | Tahlil PDF'ini okur (`pdfplumber`) ya da elle girilen değerleri alır. Referans dışı değerleri işaretler, gidilmesi gereken branşları ve tahlilde eksik olan testleri listeler. |
| 📏 | **Yağ oranı** | Biliyorsan kullanır. Bilmiyorsan mezura ölçülerinden (US Navy formülü) tahmin eder ve nasıl ölçeceğini anlatır. |
| 🤖 | **Seviye tahmini** | 3 sınıflı **lojistik regresyon** (1-Başlangıç, 2-Orta, 3-İleri). Kaç yıldır spor yaptığın güvenlik amaçlı üst sınır olarak kullanılır. |
| 📸 | **Eksik bölgeler** | Boy fotoğraflarını yükleyip zayıf bölgelerini seçersin. Program bu bölgelere öncelik ve ek hacim verir. |
| 🎯 | **Program** | Hedefe (yağ yakma / kas / kuvvet / genel sağlık), seviyeye ve gün sayısına göre haftalık program ve kardiyo önerisi. |

> ⚠️ AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleri bölümü sadece hangi değere dikkat etmen ve hangi doktora gitmen gerektiğini gösterir.



## Gelecek çalışmalar

- "Kaç yıldır spor yapıyor" bilgisini de içeren gerçek kullanıcı verisiyle yeniden eğitim
- Poz tahmini (MediaPipe) ile fotoğraftan otomatik zayıf bölge tespiti
- Random Forest / XGBoost ile karşılaştırma
- Streamlit web arayüzü
