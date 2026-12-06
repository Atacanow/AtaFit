<p align="center">
  <img src="docs/ikon/ikon.svg" width="72" alt="AtaFit">
</p>

<h1 align="center">AtaFit</h1>

<p align="center">
  <b>Kanıta dayalı antrenman asistanı.</b><br>
  Seviyeni tahmin eder, sana özel programını çıkarır, setlerini takip eder ve her önerisini hakemli bir araştırmaya dayandırır.
</p>

<p align="center">
  <a href="https://atacanow.github.io/AtaFit/"><b>Siteyi aç →</b></a>
  &nbsp;·&nbsp; <a href="#örnek-iki-kişi-iki-program">Örnekler</a>
  &nbsp;·&nbsp; <a href="#model">Model</a>
  &nbsp;·&nbsp; <a href="#doğrulama">Doğrulama</a>
</p>

<p align="center">
  <img src="docs/ekran/ana-sayfa.png" alt="AtaFit ana sayfa" width="860">
</p>

## Nasıl çalışıyor

1. **Yedi kısa adım.** Yaş, boy, kilo, haftalık gün, hedef ve istersen kan değerlerin. Bilgilerin yalnızca tarayıcında kalır.
2. **Seviye tahmini.** Üç sınıflı lojistik regresyon Başlangıç, Orta ya da İleri seviyeni hesaplar. Model deneyiminden yüksek bir seviye söylerse program güvenlik için bir kademe hafif tutulur.
3. **Program.** Yeni başlayana haftada 2-3 gün **tüm vücut**, orta seviyeden sonra **İtiş · Çekiş · Bacak** döngüsü (ACSM 2009). Set sayısı, sıra, dinlenme ve hareket seçimi 57 hakemli kaynağa bağlı 12 ölçütle denetlenir.
4. **Takip.** Setlerini kaydedersin; bir sonraki seansta hangi ağırlıkla başlayacağını söyler. 5 haftalık döngü bitince program yenilenir. Bölünmüş programa geçiş için yalnızca gerçekten yaptığın seanslar sayılır.

<p align="center">
  <img src="docs/ekran/seviye.png" alt="Rapordaki seviye tahmini ve modelin olasılıkları" width="860">
</p>

## Örnek: iki kişi, iki program

Aşağıdaki iki profil sitede girilip raporu alındı; sayılar sitenin kendi çıktısıdır.

| | Yeni başlayan | Orta seviye |
|---|---|---|
| **Profil** | Kadın, 21 yaş, 165 cm, 62 kg, yaklaşık 4 aydır spor yapıyor | Erkek, 27 yaş, 178 cm, 80 kg, 2 yıldır spor yapıyor |
| **İstek** | Kas kazanımı, haftada 3 gün, seans en fazla 60 dk | Kas kazanımı, haftada 4 gün, en fazla 75 dk, öncelik göğüs |
| **Model** | Başlangıç (%58) | İleri (%80) → deneyimi 3 yıldan az olduğu için **Orta** |
| **Program** | Tüm vücut, haftada 3 seans: 9 hareket, 20 set, ~60 dk | İtiş · Çekiş · Bacak, haftada 4 seans: 17 / 15 / 24 set, 50 / 45 / 60 dk |
| **Denetim** | 12 ölçütün 12'si geçti | 12 ölçütün 12'si geçti |

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/program-baslangic.png" alt="Yeni başlayan için tüm vücut programı"></td>
    <td width="50%"><img src="docs/ekran/program-orta.png" alt="Orta seviye için İtiş Çekiş Bacak programı"></td>
  </tr>
  <tr>
    <td align="center"><sub>Yeni başlayan: her seans aynı tüm vücut antrenmanı</sub></td>
    <td align="center"><sub>Orta seviye: günler sırayla, göğüs öncelikli (fazladan set)</sub></td>
  </tr>
</table>

**Kişisel sınırlar da hesaba katılır.** Aynı yeni başlayan seans süresi olarak 30 dakika seçip romanian deadlift yapamadığını işaretlerse:

- RDL'nin yerine aynı kalça menteşesi kalıbında **back extension**, arka bacak için de **oturarak leg curl** gelir.
- Tüm vücut antrenmanı ısınmayla 30 dakikaya sığmadığı için seans 45 dakikaya göre kurulur ve raporda nedeni yazar. Program yine 12 ölçütün hepsini geçer.

## Takip ve hareketler

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/takip.png" alt="Takip sayfası"></td>
    <td width="50%"><img src="docs/ekran/form.png" alt="Form sayfasında bench press 3B canlandırması"></td>
  </tr>
  <tr>
    <td align="center"><sub>Takip: seansın hedefleri, kaydettikçe sonraki ağırlık önerisi</sub></td>
    <td align="center"><sub>Form: 36 hareketin 3B canlandırması, doğru yapılış ve sık hatalar</sub></td>
  </tr>
</table>

- Her hareket kartında tekrar aralığı, dinlenme ve "Nasıl yapılır" bağlantısı var.
- Kayıtlar tarayıcıda durur; yedeği indirip başka cihaza yükleyebilirsin.
- Site telefona uygulama gibi yüklenir ve çevrimdışı açılır.

<p align="center">
  <img src="docs/ekran/telefon.png" alt="Telefonda rapor" width="300">
</p>

## Bilim

Programı en çok şekillendiren bulgular makalelerin kendi sayılarıyla gösterilir; yeşil çubuk programın uyguladığı seçenektir. Altında aranabilir bir kaynak kütüphanesi var. "Soru sor" penceresi bu kaynaklardan kaynaklı cevap verir; ilaç, takviye dozu ya da teşhis için kişiye özel öneri vermez.

<p align="center">
  <img src="docs/ekran/bilim.png" alt="Bilim sayfasında öne çıkan bulgular" width="860">
</p>

## Model

[Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset) (973 kişi, 15 sütun) ile eğitilen üç sınıflı lojistik regresyon. Ödevin dört adımı (veri ve önişleme, keşifsel analiz, model eğitimi, değerlendirme) sitedeki [Model](https://atacanow.github.io/AtaFit/#model) sayfasında; ayrıntılı çalışma [`AtaFit.ipynb`](AtaFit.ipynb) defterinde.

| Macro F1 | Doğruluk | ROC-AUC | 5 katlı CV |
|:-:|:-:|:-:|:-:|
| 0,79 | %75 | 0,93 | 0,84 ± 0,02 |

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/eda.png" alt="Keşifsel veri analizi"></td>
    <td width="50%"><img src="docs/ekran/model.png" alt="Karışıklık matrisi ve sınıf bazında sonuçlar"></td>
  </tr>
  <tr>
    <td align="center"><sub>Keşifsel analiz: seviye dağılımı ve değişken özeti</sub></td>
    <td align="center"><sub>Değerlendirme: karışıklık matrisi, sınıf bazında kesinlik ve duyarlılık</sub></td>
  </tr>
</table>

En zor ayrılan sınıf Orta (duyarlılık 0,61); hataların çoğu Orta ile Başlangıç arasında. İleri sınıf test bölümünde hatasız ayrıldı.

## Doğrulama

Program kuralları 900 simüle kullanıcıyla sınandı; her düzeltmeden sonra test yeniden çalıştırıldı.

- **Program turu:** 12 ölçütün tamamını geçen program %0'dan %97'ye çıktı.
- **1 yıllık simülasyon:** 900 kişilik test setiyle 52 hafta antrenman. İlk programların %86,6'sı bütün ölçütleri geçti (ilk tur %79). Takip her döngüde programı yenilediğinde istenen öncelikli bölgelerin hepsi yıl içinde öncelik aldı (sabit programda %80,5).

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/dogrulama.png" alt="Program kalitesi tur tur"></td>
    <td width="50%"><img src="docs/ekran/yillik.png" alt="1 yıllık simülasyon sonuçları"></td>
  </tr>
</table>

## Çalıştırma

```bash
pip install -r requirements.txt
python -m pytest -q tests          # testler (Python ve tarayıcı motoru aynı sonucu veriyor mu)
python -m atafit.web_paketi        # tarayıcı paketini yeniden üret
```

Site `docs/` klasöründen GitHub Pages ile yayınlanır; sunucu olmadan tarayıcıda çalışır.

---

<sub>AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleriyle ilgili sonuçlarını doktorunla değerlendir. Örneklerdeki profiller gösterim içindir, gerçek kişiler değildir.</sub>
