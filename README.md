<p align="center">
  <img src="docs/ikon/ikon.svg" width="72" alt="AtaFit">
</p>

<h1 align="center">AtaFit</h1>

<p align="center">
  <b>Kanıta dayalı antrenman asistanı.</b><br>
  Seviyeni tahmin eder, sana özel haftalık programını çıkarır ve her önerisini hakemli bir araştırmaya dayandırır.
</p>

<p align="center">
  <a href="https://atacanow.github.io/AtaFit/"><b>Siteyi aç →</b></a>
</p>

<p align="center">
  <img src="docs/ekran/ana-sayfa.png" alt="AtaFit ana sayfa" width="860">
</p>

## Neler yapıyor

- **Seviye tahmini:** Üç sınıflı lojistik regresyon, vücut ve antrenman bilgilerinden Başlangıç, Orta ya da İleri seviyeni tahmin eder.
- **Kişisel program:** Hedefine, seviyene ve haftalık gün sayına göre program; 5 haftalık döngü, öncelikli bölgeler için ek set.
- **Kaynaklı öneriler:** Set sayısından protein hedefine kadar her karar 54 hakemli kaynaktan birine bağlı.
- **Takip:** Setlerini kaydedersin; bir sonraki seansta hangi ağırlıkla başlayacağını söyler, ilerlemeni grafikte gösterir.
- **Hareketler:** 36 hareketin animasyonlu doğru yapılışı ve sık yapılan hataları.
- **Uygulama gibi:** Telefona yüklenebilir, çevrimdışı açılır. Bilgilerin yalnızca tarayıcında kalır.

<p align="center">
  <img src="docs/ekran/bilim.png" alt="Bilim sayfası" width="860">
</p>

## Model

[Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset) (973 kişi) ile eğitilen lojistik regresyon. Veri önişleme, keşifsel analiz, eğitim ve değerlendirme adımları sitedeki [Yöntem](https://atacanow.github.io/AtaFit/#yontem) sayfasında, ayrıntılı çalışma [`AtaFit.ipynb`](AtaFit.ipynb) defterinde.

| Macro F1 | Doğruluk | ROC-AUC | 5 katlı CV |
|:-:|:-:|:-:|:-:|
| 0,79 | %75 | 0,93 | 0,84 ± 0,02 |

## Çalıştırma

```bash
pip install -r requirements.txt
python -m pytest -q tests          # testler
python -m atafit.web_paketi        # tarayıcı paketini yeniden üret
```

Site `docs/` klasöründen GitHub Pages ile yayınlanır; sunucu olmadan tarayıcıda çalışır.

---

<sub>AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleriyle ilgili sonuçlarını doktorunla değerlendir.</sub>
