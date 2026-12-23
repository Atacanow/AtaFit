"""Kanıta dayalı katman: haftalık kas hacmi, beslenme hedefleri ve kaynaklı öneriler.

Programın kendisi (2 çalışma seti, role göre tekrar) kullanıcının antrenman tarzından gelir ve
burada değiştirilmez. Bu modül programı hakemli literatürle karşılaştırır, farkı raporda gösterir
ve her öneriye kaynağını ekler. Tarayıcıdaki docs/yerel.js aynı hesapları birebir yapar.

Tıbbi teşhis koymaz; ilaç ya da takviye dozu önermez.
"""
import math

from . import denetim

# ------------------------------------------------------------------ kaynaklar
# ozet: makalenin bulgusunun kendi cümlelerimizle Türkçe özeti
KAYNAKLAR = {
    "schoenfeld2017_hacim": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2017, dergi="Journal of Sports Sciences",
        baslik="Haftalık direnç antrenmanı hacmi ile kas kütlesi artışı arasındaki doz-yanıt ilişkisi (meta-analiz)",
        url="https://doi.org/10.1080/02640414.2016.1210197",
        ozet="15 çalışmanın meta-regresyonu: kas başına haftalık set sayısı arttıkça büyüme kademeli olarak artıyor; "
             "haftada 10 ve üzeri set, daha az sete göre belirgin biçimde daha fazla büyüme sağlıyor."),
    "baz2022_hacim": dict(
        yazar="Baz-Valle ve ark.", yil=2022, dergi="Journal of Human Kinetics",
        baslik="Farklı direnç antrenmanı hacimlerinin kas hipertrofisine etkisi (sistematik derleme)",
        url="https://doi.org/10.2478/hukin-2022-0017",
        ozet="Antrenmanlı genç erkeklerde kas başına haftada 12-20 set makul bir standart; 20 setin üstü "
             "orta hacme göre ek fayda göstermedi."),
    "pelland2026": dict(
        yazar="Pelland, Remmert, Robinson, Hinson, Zourdos", yil=2026, dergi="Sports Medicine 56(2):481-505",
        baslik="Direnç antrenmanında doz-yanıt: haftalık hacim ve frekansın hipertrofi ve kuvvete etkisi (meta-regresyon)",
        url="https://pubmed.ncbi.nlm.nih.gov/41343037/",
        ozet="Haftalık set sayısı arttıkça büyüme artıyor ama her ek setin katkısı azalıyor. Hacim eşitken frekansın "
             "büyümeye etkisi ihmal edilebilir düzeyde; kuvvette ise frekansın etkisi daha belirgin."),
    "schoenfeld2016_frekans": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2016, dergi="Sports Medicine",
        baslik="Antrenman frekansının kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-016-0543-8",
        ozet="Hacim eşitlendiğinde bir kası haftada 2 kez çalışmak, 1 kez çalışmaktan daha fazla büyüme sağladı; "
             "3 kezin 2 kezden üstün olup olmadığı belirsiz."),
    "krieger2010": dict(
        yazar="Krieger", yil=2010, dergi="Journal of Strength and Conditioning Research",
        baslik="Kas hipertrofisi için tek set ve çoklu set (meta-analiz)",
        url="https://pubmed.ncbi.nlm.nih.gov/20300012/",
        ozet="Hareket başına çoklu set, tek sete göre yaklaşık %40 daha büyük hipertrofi etkisiyle ilişkili; etki "
             "büyüklüğü 1 sette 0,24, 2-3 sette 0,34, 4-6 sette 0,44. Antrenmanlı ve antrenmansız kişilerde benzer."),
    "schoenfeld2019_hacim": dict(
        yazar="Schoenfeld, Contreras, Krieger ve ark.", yil=2019, dergi="Medicine & Science in Sports & Exercise",
        baslik="Antrenman hacmi antrenmanlı erkeklerde kas büyümesini artırıyor, kuvveti artırmıyor",
        url="https://pubmed.ncbi.nlm.nih.gov/30153194/",
        ozet="Antrenmanlı 34 erkek 8 hafta, haftada 3 seans, hareket başına 1, 3 ya da 5 set yaptı. Kuvvet ve "
             "dayanıklılık üç grupta benzer arttı; kas büyümesi kol bükücülerde ve uylukta set sayısıyla arttı."),
    "bickel2011": dict(
        yazar="Bickel, Cross, Bamman", yil=2011, dergi="Medicine & Science in Sports & Exercise",
        baslik="Direnç antrenmanı kazanımlarını korumak için gereken doz: genç ve yaşlı yetişkinler",
        url="https://pubmed.ncbi.nlm.nih.gov/21131862/",
        ozet="16 haftalık antrenmandan sonra 32 hafta boyunca haftalık hacmin üçte biri ya da dokuzda biri (haftada 1 "
             "gün, yük aynı) 20-35 yaşta kas lifi büyümesini korudu, 60-75 yaşta korumadı. Kuvvet iki yaş grubunda da "
             "korundu."),
    "spiering2021": dict(
        yazar="Spiering, Mujika, Sharp, Foulis", yil=2021, dergi="Journal of Strength and Conditioning Research",
        baslik="Performansı korumak için gereken en az egzersiz dozu (derleme)",
        url="https://pubmed.ncbi.nlm.nih.gov/33629972/",
        ozet="Kuvvet ve kas boyutu (en azından gençlerde) haftada 1 seans ve hareket başına 1 setle 32 haftaya kadar "
             "korunabiliyor, yeter ki yük korunsun; yaşlılarda haftada 2 seans ve 2-3 set gerekebiliyor. Korumada "
             "belirleyici değişken yoğunluk. Sporcular için yeterli veri yok."),
    "ramos_campo2024": dict(
        yazar="Ramos-Campo, Benito-Peinado, Andreu-Caravaca, Rojo-Tirado, Rubio-Arias", yil=2024,
        dergi="Journal of Strength and Conditioning Research",
        baslik="Bölünmüş ve tüm vücut direnç antrenmanının kuvvet ve kas büyümesine etkisi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0000000000004774",
        ozet="14 çalışma, 392 katılımcı: haftalık hacim eşitlendiğinde bölünmüş program (ör. itiş-çekiş-bacak) ile "
             "tüm vücut programı arasında kuvvet ve kas büyümesi açısından anlamlı fark yok. Katılımcıların çoğu erkek."),
    "schoenfeld2017_yuk": dict(
        yazar="Schoenfeld, Grgic, Ogborn, Krieger", yil=2017, dergi="Journal of Strength and Conditioning Research",
        baslik="Düşük ve yüksek yükle antrenmanda kuvvet ve hipertrofi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0000000000002200",
        ozet="Setler tükenişe yakın yapıldığında hafif ve ağır yük benzer kas büyümesi sağlıyor; "
             "maksimal kuvvet (1RM) ise ağır yükle daha çok artıyor."),
    "refalo2023": dict(
        yazar="Refalo, Helms, Trexler, Hamilton, Fyfe", yil=2023, dergi="Sports Medicine",
        baslik="Tükenişe yakınlığın kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-022-01784-y",
        ozet="Tam tükenişe gitmenin, tükenişe yakın bitirilen setlere göre büyümede anlamlı bir üstünlüğü bulunmadı; "
             "tükenişe yaklaştıkça büyüme artıyor ama ilişki doğrusal değil."),
    "robinson2024": dict(
        yazar="Robinson, Pelland, Remmert ve ark.", yil=2024, dergi="Sports Medicine",
        baslik="Tükenişe kalan tekrar (RIR) ile kuvvet ve hipertrofi arasındaki doz-yanıt (meta-regresyon)",
        url="https://rke.abertay.ac.uk/en/publications/exploring-the-dose-response-relationship-between-estimated-resist/",
        ozet="55 çalışmanın analizi: tükenişe yaklaştıkça kas büyümesi artıyor, kuvvet artışı ise tükenişe "
             "uzaklıktan pek etkilenmiyor."),
    "singer2024": dict(
        yazar="Singer, Wolf, Generoso ve ark.", yil=2024, dergi="Frontiers in Sports and Active Living",
        baslik="Setler arası dinlenme süresinin kas hipertrofisine etkisi (Bayesçi meta-analiz)",
        url="https://doi.org/10.3389/fspor.2024.1429789",
        ozet="60 saniyeden uzun dinlenmenin büyümeye küçük bir faydası olabilir; 90 saniyenin üstünde ek fark görülmedi."),
    "acsm2009": dict(
        yazar="American College of Sports Medicine (Ratamess ve ark.)", yil=2009, dergi="Medicine & Science in Sports & Exercise",
        baslik="Sağlıklı yetişkinlerde direnç antrenmanında ilerleme modelleri (pozisyon bildirgesi)",
        url="https://doi.org/10.1249/MSS.0b013e3181915670",
        ozet="Yeni başlayanlara haftada 2-3 gün, orta seviyeye 3-4 gün, ileri seviyeye 4-5 gün öneriyor; "
             "ağır kuvvet setlerinde en az 3 dk dinlenme tavsiye ediyor."),
    "morton2018": dict(
        yazar="Morton, Murphy, McKellar ve ark.", yil=2018, dergi="British Journal of Sports Medicine",
        baslik="Protein takviyesinin direnç antrenmanıyla kas ve kuvvet kazanımına etkisi (meta-analiz)",
        url="https://doi.org/10.1136/bjsports-2017-097608",
        ozet="49 çalışma, 1863 katılımcı: günlük toplam protein yaklaşık 1,6 g/kg'ı geçtikten sonra yağsız kütle "
             "kazanımına ek katkı görülmedi; güven aralığının üst ucu yaklaşık 2,2 g/kg."),
    "issn2017_protein": dict(
        yazar="Jäger, Kerksick, Campbell ve ark.", yil=2017, dergi="Journal of the International Society of Sports Nutrition",
        baslik="ISSN pozisyon bildirgesi: protein ve egzersiz",
        url="https://doi.org/10.1186/s12970-017-0177-8",
        ozet="Egzersiz yapan çoğu kişi için günde 1,4-2,0 g/kg protein yeterli; kalori açığında antrenmanlı kişiler "
             "kas korumak için 2,3-3,1 g/kg'a ihtiyaç duyabilir. Öğün başına yaklaşık 0,25 g/kg."),
    "helms2014": dict(
        yazar="Helms, Aragon, Fitschen", yil=2014, dergi="Journal of the International Society of Sports Nutrition",
        baslik="Doğal vücut geliştirmede yarışma hazırlığı için kanıta dayalı beslenme önerileri",
        url="https://doi.org/10.1186/1550-2783-11-20",
        ozet="Kası korumak için haftada vücut ağırlığının %0,5-1'i kadar kilo kaybı; yağsız kütlenin kilogramı başına "
             "2,3-3,1 g protein; kalorinin %15-30'u yağdan; günde 3-6 öğün."),
    "iraki2019": dict(
        yazar="Iraki, Fitschen, Espinar, Helms", yil=2019, dergi="Sports",
        baslik="Sezon dışında vücut geliştiriciler için beslenme önerileri",
        url="https://doi.org/10.3390/sports7070154",
        ozet="Kas kazanırken yağ birikimini sınırlamak için %10-20 kalori fazlası ve haftada vücut ağırlığının "
             "%0,25-0,5'i kadar kilo artışı; ileri seviyede daha temkinli bir fazla."),
    "tenhaaf2014": dict(
        yazar="ten Haaf, Weijs", yil=2014, dergi="PLoS One",
        baslik="18-35 yaş rekreasyonel sporcularda dinlenik enerji harcaması tahmini",
        url="https://doi.org/10.1371/journal.pone.0108460",
        ozet="Kilo, boy, yaş ve cinsiyetle çalışan yeni bir denklem geliştirildi; vücut kompozisyonu ölçülemediğinde "
             "spor beslenmesinde bu denklemin kullanılması öneriliyor."),
    "oneill2023": dict(
        yazar="O'Neill ve ark.", yil=2023, dergi="Sports Medicine",
        baslik="Sporcularda dinlenik metabolizma hızı denklemlerinin doğruluğu (meta-analiz)",
        url="https://doi.org/10.1007/s40279-023-01896-z",
        ozet="Karşılaştırılan denklemler içinde ten Haaf denklemi sporcularda en doğru ve en tutarlı sonucu verdi; "
             "katılımcıların yaklaşık %80'ini gerçek değerin ±%10'u içinde tahmin etti."),
    "frankenfield2005": dict(
        yazar="Frankenfield, Roth-Yousey, Compher", yil=2005, dergi="Journal of the American Dietetic Association",
        baslik="Sağlıklı yetişkinlerde dinlenik metabolizma hızı denklemlerinin karşılaştırılması (sistematik derleme)",
        url="https://doi.org/10.1016/j.jada.2005.02.005",
        ozet="Genel nüfusta Mifflin-St Jeor denklemi, ölçülen değerin ±%10'u içinde en çok kişiyi tahmin eden ve "
             "hata aralığı en dar denklem oldu."),
    "wilson2012": dict(
        yazar="Wilson, Marin, Rhea ve ark.", yil=2012, dergi="Journal of Strength and Conditioning Research",
        baslik="Eşzamanlı antrenman: aerobik ve direnç egzersizinin etkileşimi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0b013e31823a3e2d",
        ozet="Ağırlıkla birlikte yapılan koşu, kuvvet ve kas büyümesini azalttı; bisiklette bu etki görülmedi. "
             "Kardiyonun süresi ve sıklığı arttıkça olumsuz etki büyüdü."),
    "schumann2022": dict(
        yazar="Schumann ve ark.", yil=2022, dergi="Sports Medicine",
        baslik="Eşzamanlı aerobik ve kuvvet antrenmanının uyumu (güncel meta-analiz)",
        url="https://doi.org/10.1007/s40279-021-01587-7",
        ozet="Kardiyo eklemek kas büyümesini ve maksimal kuvveti genel olarak engellemedi; patlayıcı kuvvette, "
             "özellikle aynı seansta yapıldığında, küçük bir azalma görüldü."),
    "bell2023": dict(
        yazar="Bell, Strafford, Coleman, Androulakis Korakakis, Nolan", yil=2023, dergi="Sports Medicine - Open",
        baslik="Kuvvet ve fizik sporlarında deload'u programa yerleştirme (uluslararası Delphi uzlaşısı)",
        url="https://doi.org/10.1186/s40798-023-00633-0",
        ozet="Uzmanlara göre deload genellikle 4-6 haftada bir, yaklaşık 1 hafta yapılır; hacim ve yoğunluk düşürülür."),
    "rogerson2024": dict(
        yazar="Rogerson, Nolan, Androulakis Korakakis ve ark.", yil=2024, dergi="Sports Medicine - Open",
        baslik="Kuvvet ve fizik sporlarında deload uygulamaları (anket, n=246)",
        url="https://doi.org/10.1186/s40798-024-00691-y",
        ozet="Sporcular ortalama 5-6 haftada bir, yaklaşık 6 gün deload yapıyor; setleri ve tekrarları azaltıp "
             "antrenman sıklığını koruyor."),
    "lamon2021": dict(
        yazar="Lamon, Morabito, Arentson-Lantz ve ark.", yil=2021, dergi="Physiological Reports",
        baslik="Tek gecelik uykusuzluğun kas protein sentezine ve hormonlara etkisi",
        url="https://doi.org/10.14814/phy2.14660",
        ozet="Bir gece hiç uyumamak ertesi gün kas protein sentezini yaklaşık %18 düşürdü, kortizolü artırıp "
             "testosteronu azalttı."),
    "potter2022": dict(
        yazar="Potter, Tharion, Holden ve ark.", yil=2022, dergi="Frontiers in Physiology",
        baslik="Çevre ölçüsüne dayalı yağ oranı tahmini: ABD Deniz Piyadeleri araştırması",
        url="https://doi.org/10.3389/fphys.2022.868627",
        ozet="DXA ile karşılaştırıldığında mezura yöntemi erkeklerde yağ oranını ortalama yaklaşık 2,5 puan düşük, "
             "kadınlarda biraz yüksek tahmin etti; sınıflama için yeterli ama araştırma hassasiyetinde değil."),
    "ais_demir": dict(
        yazar="Australian Institute of Sport (Sim ve ark. 2019 çerçevesi)", yil=2022, dergi="AIS Sports Supplement Framework",
        baslik="Sporcularda demir: tarama ve değerlendirme çerçevesi",
        url="https://www.ais.gov.au/__data/assets/pdf_file/0014/1000490/Sport-supplement-fact-sheets-Iron-v4.pdf",
        ozet="Sporcularda ferritin 35 µg/L'nin altı, hemoglobin normal olsa bile anemisiz demir eksikliği olarak "
             "değerlendiriliyor; tanı ve tedavi hekim tarafından yapılmalı."),
    "scarpelli2022": dict(
        yazar="Scarpelli, Libardi ve ark.", yil=2022, dergi="Journal of Strength and Conditioning Research",
        baslik="Kas hipertrofisi yanıtı kişinin önceki antrenman hacminden etkileniyor (randomize kontrollü çalışma)",
        url="https://doi.org/10.1519/JSC.0000000000003558",
        ozet="Antrenmanlı kişilerde haftalık hacmi kişinin kendi önceki hacmine göre ayarlayan program, herkese aynı "
             "hacmi veren programa göre daha fazla kişide anlamlı kas büyümesi sağladı."),
    "hammarstrom2020": dict(
        yazar="Hammarström ve ark.", yil=2020, dergi="The Journal of Physiology",
        baslik="Daha yüksek antrenman hacminin faydası ribozom biyogenezi ile ilişkili",
        url="https://doi.org/10.1113/JP278455",
        ozet="34 kişide iki bacak farklı hacimle çalıştırıldı. Orta hacim ortalamada daha çok büyüttü, ama yüksek "
             "hacimden fayda gören ve görmeyen kişiler vardı: hacme verilen yanıt kişiye göre değişiyor."),
    "remmert2026": dict(
        yazar="Remmert ve ark.", yil=2026, dergi="Sports Medicine",
        baslik="Seans başına hacmin hipertrofi ve kuvvete etkisi (meta-regresyon)",
        url="https://pubmed.ncbi.nlm.nih.gov/43155272/",
        ozet="Seans başına set arttıkça kazanım artıyor ama getiri azalıyor; hipertrofide fark yaklaşık 11 fraksiyonel "
             "setten sonra saptanamıyor, kuvvette ise çok daha erken (yaklaşık 2 doğrudan set). Yazarlar dolaylı seti "
             "0,5 saymanın deneysel olarak türetilmediğini, eşiğin kayabileceğini belirtiyor."),
    "krieger2009": dict(
        yazar="Krieger", yil=2009, dergi="Journal of Strength and Conditioning Research",
        baslik="Tek set ve çoklu set direnç egzersizi: meta-regresyon",
        url="https://doi.org/10.1519/JSC.0b013e3181b370be",
        ozet="Hareket başına 2-3 set, tek sete göre yaklaşık %46 daha fazla kuvvet artışı sağladı; 4-6 set ile 2-3 set "
             "arasında anlamlı fark çıkmadı."),
    "maeo2021": dict(
        yazar="Maeo, Huang, Wu ve ark.", yil=2021, dergi="Medicine & Science in Sports & Exercise",
        baslik="Uzun ve kısa kas boyunda antrenman: arka bacak hipertrofisi",
        url="https://doi.org/10.1249/MSS.0000000000002523",
        ozet="Aynı kişilerin bir bacağı oturarak, diğeri yüzüstü leg curl yaptı; oturarak çalışan bacakta arka bacak "
             "hacmi daha çok arttı (%14'e karşı %9)."),
    "maeo2023": dict(
        yazar="Maeo ve ark.", yil=2023, dergi="European Journal of Sport Science",
        baslik="Kol başın üstündeyken triceps eğitimi daha fazla hipertrofi sağlıyor",
        url="https://doi.org/10.1080/17461391.2022.2100279",
        ozet="Overhead extension yapan kolda triceps, pushdown yapan kola göre belirgin biçimde daha çok büyüdü; "
             "üstelik daha hafif yükle."),
    "kinoshita2023": dict(
        yazar="Kinoshita, Maeo, Kobayashi ve ark.", yil=2023, dergi="Frontiers in Physiology",
        baslik="Ayakta calf raise, oturarak calf raise'e göre daha fazla baldır hipertrofisi sağlıyor",
        url="https://doi.org/10.3389/fphys.2023.1272106",
        ozet="Diz düzken gastrocnemius uzun boyda çalıştığı için ayakta yapılan calf raise baldırı daha çok büyüttü."),
    "simao2012": dict(
        yazar="Simão, de Salles, Figueiredo, Dias, Willardson", yil=2012, dergi="Sports Medicine",
        baslik="Direnç antrenmanında hareket sırası (derleme)",
        url="https://doi.org/10.2165/11597240-000000000-00000",
        ozet="Seansın başında yapılan hareket, tek ya da çok eklemli olsun, daha fazla tekrar ve daha iyi kazanım "
             "sağlıyor; öncelik verilen kas seansın başında çalıştırılmalı."),
    "thomas2018": dict(
        yazar="Thomas, Brownstein, Dent ve ark.", yil=2018, dergi="Medicine & Science in Sports & Exercise",
        baslik="Ağır direnç, sıçrama ve sprint antrenmanından sonra nöromüsküler yorgunluk",
        url="https://doi.org/10.1249/MSS.0000000000001733",
        ozet="Ağır squat (10 x 5, 1RM'nin %80'i) sonrası istemli aktivasyon 48 saat düşük kaldı, yorgunluk ancak 72 "
             "saatte geçti; sıçrama ve sprintten daha uzun sürdü. Yorgunluğun büyük kısmı kasın kendisindeydi."),
    "morannavarro2017": dict(
        yazar="Morán-Navarro ve ark.", yil=2017, dergi="European Journal of Applied Physiology",
        baslik="Tükenişe giden ve gitmeyen direnç antrenmanından sonra toparlanmanın zaman seyri",
        url="https://doi.org/10.1007/s00421-017-3725-7",
        ozet="Antrenmanlı erkeklerde bench ve tam squat: tükenişe giden setler (3 x 10) aynı hacimli tükenişsiz setlerden "
             "(6 x 5) daha büyük düşüş yaptı; tükenişsiz protokoller 24-48 saatte daha hızlı toparlandı."),
    "belcher2019": dict(
        yazar="Belcher ve ark.", yil=2019, dergi="Applied Physiology, Nutrition, and Metabolism",
        baslik="Squat, bench press ve deadlift sonrası toparlanma antrenmanlı erkeklerde benzer",
        url="https://pubmed.ncbi.nlm.nih.gov/30779596/",
        ozet="Ortalama 7 yıllık antrenmanlı 12 erkek her hareketi 4 set tükenişe kadar %80 1RM ile yaptı. Kas hasarı "
             "işaretleri üç hareketten sonra da 48-72 saatte toparlandı; deadlift squat ya da bench'ten daha yorucu çıkmadı."),
    "grgic2018": dict(
        yazar="Grgic, Schoenfeld, Davies ve ark.", yil=2018, dergi="Sports Medicine 48(5):1207-1220",
        baslik="Antrenman sıklığının kuvvet kazanımına etkisi (sistematik derleme ve meta-analiz)",
        url="https://pubmed.ncbi.nlm.nih.gov/29470825/",
        ozet="Haftalık sıklık arttıkça kuvvet kazanımı arttı, ama hacim eşitlendiğinde sıklığın anlamlı etkisi kalmadı: "
             "sık antrenman kuvveti esas olarak daha fazla hacme izin vererek artırıyor."),
    "coleman2024": dict(
        yazar="Coleman, Burke, Augustin ve ark.", yil=2024, dergi="PeerJ 12:e16777",
        baslik="Daha az yaparak daha çok kazanmak mı? Bir haftalık deload'un kas uyumlarına etkisi",
        url="https://doi.org/10.7717/peerj.16777",
        ozet="Antrenmanlı 39 yetişkin, 9 haftalık programın ortasında bir hafta antrenmanı tamamen bıraktı ya da devam "
             "etti. Kas kalınlığı farklı çıkmadı; devam eden grupta alt vücut kuvveti daha çok arttı."),
    "haugen2023": dict(
        yazar="Haugen ve ark.", yil=2023, dergi="BMC Sports Science, Medicine and Rehabilitation",
        baslik="Serbest ağırlık ve makineyle kuvvet antrenmanı: sistematik derleme ve meta-analiz",
        url="https://doi.org/10.1186/s13102-023-00713-4",
        ozet="13 çalışma, 1016 katılımcı. Kas büyümesini ölçen 5 çalışmada (katılımcıların çoğu antrenmansız) makine "
             "ve serbest ağırlık arasında fark çıkmadı. Kuvvet artışı ölçüldüğü araca bağlıydı: serbest ağırlıkla "
             "çalışanlar serbest ağırlık testinde daha çok güçlendi."),
    "nunes2021": dict(
        yazar="Nunes ve ark.", yil=2021, dergi="European Journal of Sport Science",
        baslik="Hareket sırasının kuvvet ve hipertrofiye etkisi (meta-analiz)",
        url="https://doi.org/10.1080/17461391.2020.1733672",
        ozet="Hareket sırası hipertrofiyi anlamlı etkilemedi; kuvvet ise seansın başında yapılan harekette daha çok arttı."),
    "schoenfeld2016_dinlenme": dict(
        yazar="Schoenfeld, Pope, Benik ve ark.", yil=2016, dergi="Journal of Strength and Conditioning Research",
        baslik="Uzun set arası dinlenme antrenmanlı erkeklerde kuvveti ve hipertrofiyi artırıyor",
        url="https://doi.org/10.1519/JSC.0000000000001272",
        ozet="Antrenmanlı genç erkeklerde setler arasında 3 dk dinlenen grup, 1 dk dinlenen gruba göre daha fazla "
             "kuvvet ve kas kazandı."),
    "schoenfeld2021_yuk": dict(
        yazar="Schoenfeld, Grgic, Van Every, Plotkin", yil=2021, dergi="Sports",
        baslik="Kuvvet, hipertrofi ve dayanıklılık için yük önerileri: tekrar sürekliliğinin yeniden incelenmesi",
        url="https://doi.org/10.3390/sports9020032",
        ozet="Kas büyümesi geniş bir yük aralığında benzer elde edilebiliyor; maksimal kuvvet için ağır, kas "
             "dayanıklılığı için hafif yük daha etkili."),
    "plotkin2022": dict(
        yazar="Plotkin, Coleman, Van Every ve ark.", yil=2022, dergi="PeerJ",
        baslik="Yük artırmadan aşamalı yüklenme: yük ya da tekrar ilerlemesi",
        url="https://doi.org/10.7717/peerj.14142",
        ozet="Antrenmanlı katılımcılarda her hafta ağırlık artıran grup ile aynı ağırlıkta tekrar artıran grup benzer "
             "kas büyümesi elde etti; çift ilerleme (önce tekrar, sonra ağırlık) bu yüzden işe yarıyor."),
    "schoenfeld2015_tempo": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2015, dergi="Sports Medicine",
        baslik="Tekrar süresinin hipertrofiye etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-015-0304-0",
        ozet="Bir tekrarın 0,5 ile 8 saniye arasında sürmesi benzer hipertrofi sağlıyor; çok yavaş tekrarlar avantaj getirmiyor."),
    "wolf2023": dict(
        yazar="Wolf, Androulakis-Korakakis, Fisher, Schoenfeld ve ark.", yil=2023,
        dergi="International Journal of Strength and Conditioning",
        baslik="Kısmi ve tam hareket açıklığı (meta-analiz)",
        url="https://doaj.org/article/99e86b317bec40f5abc2f0008358737e",
        ozet="Tam hareket açıklığının küçük bir üstünlüğü var; kısmi tekrar ise ancak kasın uzun boyda olduğu bölümde "
             "yapılırsa tam açıklığa yakın sonuç veriyor."),
    "zhang2025": dict(
        yazar="Zhang, Weakley, Li, Li, García-Ramos", yil=2025, dergi="Sports Medicine",
        baslik="Süperset ve geleneksel set: akut ve kronik etkiler (meta-analiz)",
        url="https://doi.org/10.1007/s40279-025-02176-8",
        ozet="Süpersetler toplam tekrarı ve yük hacmini düşürmeden seansı kısaltıyor; uzun vadede kuvvet ve "
             "hipertrofide geleneksel setlerle benzer sonuç veriyor. Aynı kası çalıştıran hareketleri eşlemek hacmi düşürüyor."),
    "pettersson2008": dict(
        yazar="Pettersson, Hindorf, Persson ve ark.", yil=2008, dergi="British Journal of Clinical Pharmacology",
        baslik="Kas egzersizi karaciğer testlerini belirgin biçimde yükseltebilir",
        url="https://doi.org/10.1111/j.1365-2125.2007.03001.x",
        ozet="Ağırlık çalışmaya alışkın olmayan sağlıklı erkeklerde 1 saatlik ağırlık antrenmanı AST, ALT ve CK'yı "
             "yükseltti; değerler en az 7 gün yüksek kaldı."),
    "kreider2017": dict(
        yazar="Kreider, Kalman, Antonio ve ark.", yil=2017, dergi="Journal of the International Society of Sports Nutrition",
        baslik="ISSN pozisyon bildirgesi: kreatin takviyesinin güvenliği ve etkinliği",
        url="https://doi.org/10.1186/s12970-017-0173-z",
        ozet="Kasta depolanan kreatinin bir kısmı her gün kreatinine dönüşüyor; kreatin kullananlarda serum kreatinin "
             "yükselebilir ve bu tek başına böbrek hasarı anlamına gelmez."),
    "iom2011": dict(
        yazar="Ross, Manson, Abrams ve ark. (Institute of Medicine)", yil=2011,
        dergi="Journal of Clinical Endocrinology & Metabolism",
        baslik="Kalsiyum ve D vitamini için diyet referans değerleri: IOM 2011 raporu",
        url="https://doi.org/10.1210/jc.2010-2704",
        ozet="Kemik sağlığı için en az 20 ng/mL (50 nmol/L) serum 25(OH)D düzeyi nüfusun en az %97,5'inin ihtiyacını karşılıyor."),
    "endo2024": dict(
        yazar="Demay, Pittas, Bikle ve ark. (Endocrine Society)", yil=2024,
        dergi="Journal of Clinical Endocrinology & Metabolism",
        baslik="Hastalıkları önlemek için D vitamini: Endokrin Derneği klinik kılavuzu",
        url="https://doi.org/10.1210/clinem/dgae290",
        ozet="Sağlıklı genel yetişkin nüfusta rutin 25(OH)D ölçümü önerilmiyor; yetersizlik için kanıta dayalı bir "
             "hedef düzey tanımlanmamış."),
    "ada2025": dict(
        yazar="American Diabetes Association", yil=2025, dergi="Diabetes Care",
        baslik="Diyabetin tanı ve sınıflaması: Standards of Care 2025",
        url="https://doi.org/10.2337/dc25-S002",
        ozet="Prediyabet: HbA1c %5,7-6,4 ya da açlık glukozu 100-125 mg/dL. Diyabet: HbA1c %6,5 ya da açlık glukozu "
             "126 mg/dL ve üstü, tanı için tekrar test gerekir."),
    "leproult2011": dict(
        yazar="Leproult, Van Cauter", yil=2011, dergi="JAMA",
        baslik="Bir haftalık uyku kısıtlamasının genç erkeklerde testosterona etkisi",
        url="https://doi.org/10.1001/jama.2011.710",
        ozet="Bir hafta gecede 5 saat uyuyan sağlıklı genç erkeklerde gündüz testosteron düzeyi %10-15 düştü."),
    "efsa2010_su": dict(
        yazar="EFSA Beslenme Paneli", yil=2010, dergi="EFSA Journal",
        baslik="Su için diyet referans değerleri",
        url="https://doi.org/10.2903/j.efsa.2010.1459",
        ozet="Orta sıcaklık ve orta fiziksel aktivitede yetişkin erkek için günde 2,5 L, kadın için 2,0 L toplam su "
             "(yiyeceklerden gelen dahil) yeterli kabul ediliyor."),
    "schoenfeld_aragon2018": dict(
        yazar="Schoenfeld, Aragon", yil=2018, dergi="Journal of the International Society of Sports Nutrition",
        baslik="Vücut tek öğünde ne kadar protein kullanabilir?",
        url="https://doi.org/10.1186/s12970-018-0215-1",
        ozet="Kas yapımını en üst düzeye çıkarmak için proteini en az 4 öğüne, öğün başına yaklaşık 0,4 g/kg olarak "
             "dağıtmak öneriliyor; bu günlük en az 1,6 g/kg eder."),
    "helms2023": dict(
        yazar="Helms, Spence, Sousa ve ark.", yil=2023, dergi="Sports Medicine - Open",
        baslik="Küçük ve büyük kalori fazlasının kuvvet, kas ve deri kıvrımına etkisi",
        url="https://doi.org/10.1186/s40798-023-00651-y",
        ozet="Antrenmanlı kişilerde %5-15 kalori fazlası aralığında daha hızlı kilo alımı kas ya da kuvvetten çok yağ "
             "birikimini hızlandırdı."),
    "schoenfeld_grgic2020": dict(
        yazar="Schoenfeld, Grgic", yil=2020, dergi="SAGE Open Medicine",
        baslik="Hareket açıklığının direnç antrenmanında kas gelişimine etkisi (sistematik derleme)",
        url="https://doi.org/10.1177/2050312120901559",
        ozet="Altı çalışmanın derlemesi: tam hareket açıklığı, alt vücutta kısmi açıklığa göre kas büyümesi için daha "
             "yararlı görünüyor; üst vücutta kanıt sınırlı ve çelişkili."),
    "green2007": dict(
        yazar="Green, Comfort", yil=2007, dergi="Strength and Conditioning Journal",
        baslik="Tutuş genişliğinin bench press performansına ve yaralanma riskine etkisi",
        url="https://doi.org/10.1519/00126548-200710000-00001",
        ozet="Omuzlar arası mesafenin yaklaşık 1,5 katından geniş tutuş, omuz ön instabilitesi, köprücük kemiği ucunda "
             "kemik erimesi ve pektoralis major yırtığı riskini artırabilir."),
    "escamilla2001_diz": dict(
        yazar="Escamilla", yil=2001, dergi="Medicine & Science in Sports & Exercise",
        baslik="Dinamik squat egzersizinde diz biyomekaniği (derleme)",
        url="https://doi.org/10.1097/00005768-200101000-00020",
        ozet="Paralel squat sağlıklı dizde zarar verici bulunmadı; diz kuvvetleri 0-50° bükülme aralığında en düşüktü."),
    "hartmann2013": dict(
        yazar="Hartmann, Wirth, Klusemann", yil=2013, dergi="Sports Medicine",
        baslik="Çömelme derinliği ve yük değişince diz eklemi ve omurgadaki yük (derleme)",
        url="https://doi.org/10.1007/s40279-013-0073-6",
        ozet="Derin squat'ın daha fazla yaralanma riski taşıdığı kaygısı kanıtla desteklenmedi; teknik uzman gözetiminde "
             "öğrenilip yük kademeli artırılırsa derin squat alt vücudu güçlendirmede etkili."),
    "edington2018": dict(
        yazar="Edington, Greening, Kmet ve ark.", yil=2018, dergi="Sports (Basel)",
        baslik="Deadlift başlangıç pozisyonunun kas aktivitesine ve bel omurgası yüklenmesine etkisi",
        url="https://doi.org/10.3390/sports6030090",
        ozet="Küçük bir pilot çalışmada (sekiz kişi, izometrik) barın başlangıç konumu bel omurgası yüklerini anlamlı "
             "değiştirmedi; yazarlar, aşırı bel bükülmesinden kaçınıp omurgayı nötr tutmanın daha önemli olduğunu savunuyor."),
    "fry2003": dict(
        yazar="Fry, Smith, Schilling", yil=2003, dergi="Journal of Strength and Conditioning Research",
        baslik="Squat'ta diz konumunun kalça ve diz torkuna etkisi",
        url="https://doi.org/10.1519/1533-4287(2003)017<0629:EOKPOH>2.0.CO;2",
        ozet="Dizin öne gitmesi engellendiğinde diz torku biraz azaldı ama kalça torku yaklaşık on kat arttı; yazarlar "
             "yükün kalçaya ve bele uygunsuz biçimde aktarıldığı sonucuna vardı."),
    "noteboom2024": dict(
        yazar="Noteboom, Belli, Hoozemans, Seth, Veeger, van der Helm", yil=2024, dergi="Frontiers in Physiology",
        baslik="Bench press tekniğindeki değişikliklerin omuz yüklerine ve olası yaralanma riskine etkisi",
        url="https://doi.org/10.3389/fphys.2024.1393235",
        ozet="On deneyimli sporcunun 21 bench varyasyonunda, omuz genişliğinin 1,5 katından dar tutuş omuz ucundaki "
             "sıkışmayı azalttı; dar tutuş kürek kemiklerinin geri çekilmesiyle birleşince omuz ekleminde makaslama "
             "kuvveti ve rotator manşet yükü de düştü."),
    "madsen1984": dict(
        yazar="Madsen, McLaughlin", yil=1984, dergi="Medicine & Science in Sports & Exercise",
        baslik="Bench press'te performansı ve yaralanma riskini etkileyen kinematik etkenler",
        url="https://pubmed.ncbi.nlm.nih.gov/6493018/",
        ozet="19 deneyimli ve 17 acemi kaldırıcı karşılaştırıldı: deneyimliler barı daha yavaş indirdi ve omuzlara "
             "daha yakın bir bar yolu izledi."),
    "kubo2019": dict(
        yazar="Kubo, Ikebukuro, Yata", yil=2019, dergi="European Journal of Applied Physiology",
        baslik="Farklı derinlikte squat antrenmanının alt vücut kas hacimlerine etkisi",
        url="https://doi.org/10.1007/s00421-019-04181-y",
        ozet="10 haftalık tam squat, yarım squat'a göre iç bacak (adduktor) ve kalça kaslarını daha çok büyüttü "
             "(%6,2 ve %6,7'ye karşı %2,7 ve %2,2); arka bacakta iki grupta da artış olmadı."),
    "plotkin2023_kalca": dict(
        yazar="Plotkin, Rodas, Vigotsky ve ark.", yil=2023, dergi="Frontiers in Physiology",
        baslik="Hip thrust ve squat antrenmanı benzer kalça hipertrofisi sağlıyor",
        url="https://doi.org/10.3389/fphys.2023.1279170",
        ozet="Set sayısı eşit 9 haftalık antrenmanda hip thrust ve squat kalçayı benzer büyüttü; squat ön bacak ve iç "
             "bacakta daha fazla büyüme sağladı."),
    # Haftalık yoklama ve "Neden ilerlemiyorum?" (teshis.py)
    "grandou2020": dict(
        yazar="Grandou, Wallace, Impellizzeri, Allen, Coutts", yil=2020, dergi="Sports Medicine 50(4):815-828",
        baslik="Direnç antrenmanında aşırı antrenman (sistematik derleme)",
        url="https://pubmed.ncbi.nlm.nih.gov/31820373/",
        ozet="22 çalışmanın derlemesi: aşırı yüklenmeyi gösteren tek güvenilir işaret, süren performans düşüşü. Kan ve "
             "diğer belirteçler tutarlı sonuç vermedi."),
    "meeusen2013": dict(
        yazar="Meeusen, Duclos, Foster ve ark. (ECSS/ACSM)", yil=2013, dergi="Medicine & Science in Sports & Exercise",
        baslik="Aşırı antrenman sendromu: önleme, tanı ve tedavi (ortak uzlaşı bildirisi)",
        url="https://pubmed.ncbi.nlm.nih.gov/23247672/",
        ozet="Performans düşüşünü antrenman yüküne bağlamadan önce yetersiz beslenme, hastalık, stres ve uyku "
             "sorunlarını dışlamak gerekir."),
    "craven2022": dict(
        yazar="Craven, McCartney, Desbrow ve ark.", yil=2022, dergi="Sports Medicine",
        baslik="Kısa süreli uyku kaybının fiziksel performansa etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-022-01706-y",
        ozet="24 saatte 6 saat ve altı uyku performansı ortalama %7,6, kuvveti yaklaşık %3 düşürdü. Akşam antrenmanı "
             "sabahınkinden daha çok etkilendi."),
    "watson2015": dict(
        yazar="Watson, Badr, Belenky ve ark. (AASM/SRS)", yil=2015, dergi="Journal of Clinical Sleep Medicine",
        baslik="Sağlıklı yetişkin için önerilen uyku süresi (ortak uzlaşı bildirisi)",
        url="https://doi.org/10.5664/jcsm.4758",
        ozet="Yetişkinler düzenli olarak gecede 7 saat ya da daha fazla uyumalı."),
    "bartholomew2008": dict(
        yazar="Bartholomew, Stults-Kolehmainen, Elrod, Todd", yil=2008,
        dergi="Journal of Strength and Conditioning Research",
        baslik="Direnç antrenmanından sonra kuvvet kazanımı: stresli yaşam olaylarının etkisi",
        url="https://doi.org/10.1519/JSC.0b013e318173d0bf",
        ozet="135 üniversite öğrencisinde 12 hafta: yaşam stresi düşük olanlar bench press ve squat'ta daha çok "
             "kuvvet kazandı."),
    "stults2014": dict(
        yazar="Stults-Kolehmainen, Bartholomew, Sinha", yil=2014, dergi="Journal of Strength and Conditioning Research",
        baslik="Kronik psikolojik stres 96 saat boyunca kas toparlanmasını bozuyor",
        url="https://doi.org/10.1519/JSC.0000000000000335",
        ozet="Ağır bir leg press seansından sonra stresi yüksek olanlarda kuvvet, enerji ve kas ağrısı 4 gün boyunca "
             "daha yavaş toparlandı."),
    "garthe2011": dict(
        yazar="Garthe, Raastad, Refsnes, Koivisto, Sundgot-Borgen", yil=2011,
        dergi="International Journal of Sport Nutrition and Exercise Metabolism",
        baslik="Elit sporcularda iki farklı kilo verme hızının vücut bileşimi ve kuvvete etkisi",
        url="https://doi.org/10.1123/ijsnem.21.2.97",
        ozet="24 elit sporcu: haftada %0,7 kilo veren grup yağsız kütlesini %2,1 artırdı, haftada %1 veren grup "
             "artıramadı."),
    "bosquet2013": dict(
        yazar="Bosquet, Berryman, Dupuy ve ark.", yil=2013,
        dergi="Scandinavian Journal of Medicine & Science in Sports 23(3):e140-9",
        baslik="Antrenmana ara vermenin kas performansına etkisi (meta-analiz)",
        url="https://pubmed.ncbi.nlm.nih.gov/23347054/",
        ozet="103 çalışma: antrenmana ara verildiğinde kuvvet düşüyor, ara uzadıkça kayıp büyüyor."),
    "murphy2022": dict(
        yazar="Murphy, Koehler", yil=2022, dergi="Scandinavian Journal of Medicine & Science in Sports",
        baslik="Enerji açığı yağsız kütle kazanımını bozuyor, kuvveti bozmuyor (meta-analiz)",
        url="https://doi.org/10.1111/sms.14075",
        ozet="Kalori açığında direnç antrenmanı yapanlar daha az yağsız kütle kazandı; kuvvet kazanımı anlamlı "
             "biçimde azalmadı. Günde yaklaşık 500 kcal açık yağsız kütle kazanımını engelledi."),
    "mountjoy2023": dict(
        yazar="Mountjoy, Ackerman, Bailey ve ark. (IOC)", yil=2023, dergi="British Journal of Sports Medicine",
        baslik="Sporda göreli enerji yetersizliği (REDs) uzlaşı bildirisi",
        url="https://doi.org/10.1136/bjsports-2023-106994",
        ozet="Uzun süren enerji açığı sağlığı ve performansı etkileyebilir; değerlendirme hekim ve ekibinin işidir."),
    "moesgaard2022": dict(
        yazar="Moesgaard, Beck, Christiansen, Aagaard, Lundbye-Jensen", yil=2022, dergi="Sports Medicine 52(7):1647-1666",
        baslik="Hacmi eşit programlarda periyotlamanın kuvvet ve hipertrofiye etkisi (meta-analiz)",
        url="https://pubmed.ncbi.nlm.nih.gov/35044672/",
        ozet="35 çalışma: tekrar ve yükü değiştiren programlar 1RM'yi biraz daha çok artırdı; antrenmanlılarda "
             "tekrarı günden güne değiştirmek daha iyiydi. Kas büyümesinde fark yoktu."),
    "steele2023": dict(
        yazar="Steele, Fisher, Giessing ve ark.", yil=2023, dergi="Research Quarterly for Exercise and Sport 94(4):913-930",
        baslik="En düşük dozda direnç antrenmanına uzun dönem kuvvet uyumu",
        url="https://pubmed.ncbi.nlm.nih.gov/35591809/",
        ozet="Haftada bir kez, tek setle çalışan 14.690 kişi: kuvvet ilk yıl %30-50 arttı, 1-2 yıldan sonra artış çok "
             "yavaşladı."),
    "latella2024": dict(
        yazar="Latella, van den Hoek, Wolf ve ark.", yil=2024, dergi="Sports Medicine 54(3):753-774",
        baslik="Powerlifting sporcularında yaşa göre kuvvet gelişimi (uzunlamasına model)",
        url="https://pubmed.ncbi.nlm.nih.gov/38060089/",
        ozet="Kuvvet yarışmadaki ilk yılda %7,5-12,5, on yılın sonunda toplam yaklaşık %20 arttı: ilerledikçe hız "
             "belirgin biçimde düşüyor."),
    "grgic2020": dict(
        yazar="Grgic, Lazinica, Schoenfeld, Pedisic", yil=2020, dergi="Sports Medicine - Open 6:31",
        baslik="1RM kuvvet testinin tekrar güvenilirliği (sistematik derleme)",
        url="https://pubmed.ncbi.nlm.nih.gov/32681399/",
        ozet="Aynı kişinin 1RM'i iki test arasında ortanca %4,2 oynuyor; küçük değişimler tek ölçümle "
             "yorumlanmamalı."),
}

# ------------------------------------------------------------------ makalelerin sayıları (grafikler)
# Her değer makalenin özetinde ya da yazarın kendi yayınında geçen sayıdır; tahmin ya da ara değer yoktur.
# tur: cubuk = tek seri çubuk, cift = iki koşul yan yana, esik = sayı doğrusu, sayi = tek büyük sayı, zaman = zaman çizelgesi
BULGULAR = [
    dict(id="hacim", baslik="Haftalık set arttıkça kas daha çok büyüyor", tur="cubuk", birim="%",
         eksen="Ortalama kas büyümesi", kaynak=["schoenfeld2017_hacim"],
         veri=[["Haftada 5 setten az", 5.4], ["5-9 set", 6.6], ["10 set ve üstü", 9.8]],
         sonuc="Haftada 10 ve üzeri set, 5'ten az sete göre yaklaşık 1,8 kat büyüme getirdi (15 çalışmanın meta-analizi).",
         programda="Program her kasa seviyene ve haftalık gün sayına göre haftada 3-20 set verir; bir seans en fazla 17 "
                   "set olduğu için az günde hedef düşük, gün eklendikçe yükselir."),
    dict(id="frekans", baslik="Sıklık: haftada 2 gün 1 günden biraz iyi, ama asıl belirleyici set sayısı", tur="cubuk",
         birim="", eksen="Büyüme etki büyüklüğü",
         kaynak=["schoenfeld2016_frekans", "pelland2026", "ramos_campo2024", "acsm2009"],
         veri=[["Haftada 1 gün", 0.30], ["Haftada 2 gün ve üstü", 0.49]],
         sonuc="2016 meta-analizinde haftada en az 2 gün çalışılan kas daha çok büyüdü (10 çalışma). Daha geniş, "
               "hacmi eşitleyen güncel analizlerde frekansın büyümeye etkisi ihmal edilebilir; bölünmüş program ile "
               "tüm vücut arasında da fark yok.",
         programda="Yeni başlayan haftada 2-3 gün tüm vücut yapar, her kas her seansta çalışır (ACSM 2009). Orta "
                   "seviyede program İtiş-Çekiş-Bacak döngüsüne geçer: haftada 3 gün çalışırsan her kas haftada 1, 6 "
                   "gün çalışırsan 2 kez çalışır. Hedef haftalık sete göre ayarlanır; seansta kas başına 11 set sınırı "
                   "aşılmaz."),
    dict(id="uzun", baslik="Kas uzunken yüklenen hareket daha çok büyütüyor", tur="cift", birim="%",
         eksen="12 haftada kas hacmi artışı (MR)", seriler=["Uzun pozisyon", "Kısa pozisyon"],
         kaynak=["maeo2023", "maeo2021", "kinoshita2023"],
         veri=[["Arka kol: overhead ext. / pushdown", 19.9, 13.9],
               ["Arka bacak: oturarak / yatarak leg curl", 14, 9],
               ["Baldır: ayakta / oturarak calf raise", 5.6, 2.1]],
         sonuc="Üç ayrı çalışmada da aynı kişinin bir kolu ya da bacağı uzun, diğeri kısa pozisyonda çalıştı; "
               "uzun pozisyon her seferinde kazandı.",
         programda="Programında oturarak leg curl ve ayakta calf raise bu yüzden var. Orta seviyeden itibaren arka "
                   "kol skull crusher ve pushdown ile çalışır; skull crusher yapamayanın programına overhead triceps "
                   "extension gelir."),
    dict(id="dinlenme", baslik="Setler arası 60 saniyeden uzun dinlenmek biraz daha iyi", tur="cubuk", birim="",
         eksen="Büyüme etki büyüklüğü", kaynak=["singer2024"],
         veri=[["60 sn ve altı", 0.48], ["60 sn'den uzun", 0.56]],
         sonuc="Fark küçük ama uzun dinlenme lehine; 90 saniyenin üstünde ek fark görülmedi (9 çalışmanın Bayes meta-analizi).",
         programda="Programda çok eklemli hareketlerde 2-3 dk, izole hareketlerde 60-90 sn dinlenme var."),
    dict(id="protein", baslik="Proteinin faydası günde 1,6 g/kg civarında doyuyor", tur="esik", birim="g/kg",
         eksen="Günlük protein (vücut ağırlığının kg'ı başına)", kaynak=["morton2018"], aralik=[0, 2.4],
         veri=[["Genel öneri", 0.8], ["Ek kazancın bittiği nokta", 1.62]],
         sonuc="49 çalışma ve 1863 kişide günde 1,62 g/kg'ın üstündeki protein yağsız kütleye ek katkı yapmadı.",
         programda="Kas kazanımı hedefinde protein hedefin 1,6-2,2 g/kg olarak hesaplanır."),
    dict(id="uyku", baslik="Bir hafta kısa uyku testosteronu düşürüyor", tur="sayi", birim="",
         eksen="", kaynak=["leproult2011"], veri=[["Gündüz testosteron düşüşü", "%10-15"]],
         sonuc="10 genç ve sağlıklı erkek 8 gece yalnızca 5 saat yatakta kaldı; gündüz testosteron düzeyleri %10-15 düştü.",
         programda="Testosteronun düşük çıkarsa rapor önce uyku ve kaloriyi düzeltip sabah tekrar ölçtürmeni söyler."),
    dict(id="tahlil", baslik="Ağır antrenman karaciğer ve kas değerlerini en az 7 gün yükseltebiliyor", tur="zaman",
         birim="gün", eksen="", kaynak=["pettersson2008"],
         veri=[[0, "1 saatlik ağırlık antrenmanı"], [7, "AST, ALT ve CK hâlâ yüksek"], [11, "Kontrol ölçümü (10-12. gün)"]],
         sonuc="Ağırlık çalışmaya alışkın olmayan 15 sağlıklı erkekte AST, ALT, CK ve miyoglobin en az 7 gün yüksek kaldı.",
         programda="Rapor tahlilden önceki hafta ağır antrenman yapmamanı söyler; yüksek çıkan bu değerlerde tekrar ölçüm önerir."),
]

# ------------------------------------------------------------------ eşikler
HACIM_KAYNAK = ["schoenfeld2017_hacim", "baz2022_hacim", "pelland2026"]

# Haftalık antrenman günü -> fiziksel aktivite katsayısı (TDEE = REE x katsayı, yaklaşık)
AKTIVITE = {2: 1.4, 3: 1.45, 4: 1.55, 5: 1.6, 6: 1.7}
KCAL_KG_YAG = 7700                               # 1 kg vücut ağırlığı değişimi ≈ 7700 kcal (Helms 2014: 3500 kcal/lb)

BESLENME_HEDEF = {
    "yag_yakma":    dict(tur="acik", haftalik=(0.5, 1.0), protein=(2.3, 3.1), protein_taban="yagsiz",
                         kaynak=["helms2014", "issn2017_protein"]),
    "kas_kazanimi": dict(tur="fazla", fazla={1: (10, 20), 2: (10, 20), 3: (5, 10)}, haftalik=(0.25, 0.5),
                         protein=(1.6, 2.2), protein_taban="kilo", kaynak=["iraki2019", "helms2023", "morton2018"]),
    "kuvvet":       dict(tur="idame", protein=(1.6, 2.2), protein_taban="kilo", kaynak=["morton2018", "issn2017_protein"]),
    "genel_saglik": dict(tur="idame", protein=(1.4, 2.0), protein_taban="kilo", kaynak=["issn2017_protein"]),
}
YAG_KALORI_ORAN = (15, 30)                        # Helms 2014


def yuvarla(x, adim=1):
    """Python ve JS'te aynı sonucu veren yarım yukarı yuvarlama."""
    return math.floor(x / adim + 0.5) * adim


def _kg(x):
    return f"{yuvarla(x, 0.05):.2f}".replace(".", ",")


def _erkek(c):
    return str(c).strip().lower().startswith(("e", "m"))


# ------------------------------------------------------------------ hacim
def haftalik_hacim(gunler, seviye, zayif_bolgeler=(), kisisel=None, seans=None, koruma=False):
    """Kas başına haftalık fraksiyonel set (Pelland 2026), haftalık sıklık ve kişiye özel hedef aralığı.

    gunler bir döngüdür (tüm vücut ya da İtiş-Çekiş-Bacak); haftada `seans` gün çalışılır."""
    seans = seans or len(gunler)
    haftalik, gun_sayisi, _, _ = denetim.hacim_hesapla(gunler, seans)
    aralik = denetim.hedef_araligi(seviye, seans, zayif_bolgeler, kisisel, len(gunler) or denetim.DONGU_GUN, koruma)
    sonuc = []
    for k in denetim.KASLAR:
        s, (alt, ust) = denetim.yuvarla(haftalik[k], 0.5), aralik[k]
        if s < alt:
            durum, yorum = "dusuk", f"Haftada {s:g} set, hedefin {alt}. Bu kasta {alt - s:g} set eksik."
        elif s <= ust:
            durum, yorum = "uygun", f"Haftada {s:g} set, hedef aralığı {alt}-{ust}."
        else:
            durum, yorum = "yuksek", f"Haftada {s:g} set, {ust} setin üstü. Toparlanmanı izle."
        sonuc.append({"kas": k, "set": s, "siklik": gun_sayisi[k], "alt": alt, "ust": ust, "durum": durum, "yorum": yorum})
    return sonuc


# ------------------------------------------------------------------ beslenme
def dinlenik_enerji(cinsiyet, yas, kilo, boy_cm):
    erkek = 1 if _erkek(cinsiyet) else 0
    ten_haaf = 11.936 * kilo + 587.728 * (boy_cm / 100) - 8.129 * yas + 191.027 * erkek + 29.279
    mifflin = 10 * kilo + 6.25 * boy_cm - 5 * yas + (5 if erkek else -161)
    return ten_haaf, mifflin


def beslenme(cinsiyet, yas, kilo, boy_cm, yag_orani, hedef, haftalik_gun, seviye):
    ree, mifflin = dinlenik_enerji(cinsiyet, yas, kilo, boy_cm)
    gun = int(min(max(haftalik_gun, 2), 6))
    katsayi = AKTIVITE[gun]
    idame = ree * katsayi
    h = BESLENME_HEDEF[hedef]

    if h["tur"] == "acik":
        a, b = h["haftalik"]
        alt, ust = idame - kilo * b / 100 * KCAL_KG_YAG / 7, idame - kilo * a / 100 * KCAL_KG_YAG / 7
        degisim = f"Haftada {_kg(kilo * a / 100)}–{_kg(kilo * b / 100)} kg kayıp"
    elif h["tur"] == "fazla":
        fa, fb = h["fazla"][seviye]
        alt, ust = idame * (1 + fa / 100), idame * (1 + fb / 100)
        a, b = h["haftalik"]
        degisim = f"Haftada {_kg(kilo * a / 100)}–{_kg(kilo * b / 100)} kg artış"
    else:
        alt, ust = idame * 0.95, idame * 1.05
        degisim = "Kilonu koru (haftalık ortalaman ±0,2 kg içinde kalsın)"

    taban = kilo * (1 - yag_orani / 100) if h["protein_taban"] == "yagsiz" else kilo
    p_alt, p_ust = h["protein"]
    pr = (yuvarla(taban * p_alt), yuvarla(taban * p_ust))
    orta = (alt + ust) / 2
    yag_g = (yuvarla(orta * YAG_KALORI_ORAN[0] / 100 / 9), yuvarla(orta * YAG_KALORI_ORAN[1] / 100 / 9))
    karb = (yuvarla(max(orta - pr[1] * 4 - yag_g[1] * 9, 0) / 4), yuvarla(max(orta - pr[0] * 4 - yag_g[0] * 9, 0) / 4))
    birim = "yağsız kütlenin kg'ı başına" if h["protein_taban"] == "yagsiz" else "vücut ağırlığının kg'ı başına"
    return {
        "dinlenik": yuvarla(ree, 10), "mifflin": yuvarla(mifflin, 10), "aktivite_katsayisi": katsayi,
        "idame": yuvarla(idame, 10), "kalori": [yuvarla(alt, 10), yuvarla(ust, 10)], "degisim": degisim,
        "protein_g": list(pr), "protein_kural": f"{p_alt:g}–{p_ust:g} g, {birim}",
        "yag_g": list(yag_g), "karbonhidrat_g": list(karb),
        "ogun": f"Günde en az 4 öğün, her öğünde yaklaşık {yuvarla(kilo * 0.4)} g protein (0,4 g/kg)",
        "kaynak": h["kaynak"] + ["schoenfeld_aragon2018", "tenhaaf2014", "oneill2023"],
        "not": ("Enerji ihtiyacı tahminidir; 2-3 hafta tartılıp haftalık ortalamaya göre kaloriyi 100-200 kcal ayarla. "
                "İdame kalori ten Haaf denklemi ile hesaplandı; genel nüfus denklemi (Mifflin-St Jeor) "
                f"dinlenik enerjiyi {yuvarla(mifflin, 10)} kcal veriyor."),
    }


# ------------------------------------------------------------------ kaynaklı notlar
# Programda geçen makine ve kablo hareketleri (makine notu, Haugen 2023)
MAKINE_ADLARI = {"Leg press", "Hack squat", "Makinede göğüs press", "Makinede omuz press", "Smith machine shoulder press",
                 "Pec deck (makinede fly)", "Ters pec deck (arka omuz)", "Lat pulldown", "Close grip lat pulldown",
                 "Oturarak kablo row", "Oturarak leg curl", "Yatarak leg curl", "Leg extension", "Triceps pushdown"}


# Uzun pozisyon hareketi -> kaynağı (Maeo 2021 arka bacak, Maeo 2023 arka kol, Kinoshita 2023 baldır)
UZUN_HAREKET = {"Oturarak leg curl": "maeo2021", "Overhead triceps extension": "maeo2023", "Ayakta calf raise": "kinoshita2023"}


def kanitlar(p, seviye, hacim, yag_kaynagi, kan_sonuclari=None, program=None):
    hedef = p["hedef"]
    k = []
    gunler = (program or {}).get("gunler", [])
    adlar = {h["Hareket"] for g in gunler for h in g["hareketler"]}
    # uzun pozisyon hareketleri: yalnızca programda olanlar sayılır (overhead extension yalnız skull crusher
    # yapamayanın programında, herkese önerilmez)
    uzun = [a for a in UZUN_HAREKET if a in adlar]
    if uzun:
        ad = [a[0].lower() + a[1:] for a in uzun]
        liste = ad[0] if len(ad) == 1 else ", ".join(ad[:-1]) + " ve " + ad[-1]
        k.append({"metin": f"{liste[0].upper() + liste[1:]} programda bilerek var: kas uzun boydayken yüklenince "
                           "daha çok büyüyor.",
                  "kaynak": [UZUN_HAREKET[a] for a in uzun]})
    if seviye >= 2 and gunler and "Deadlift" not in adlar and adlar & {"Romanian deadlift", "Dumbbell romanian deadlift"}:
        k.append({"metin": "Programda deadlift yok, kalça menteşesini Romanian deadlift çalıştırıyor. Deadlift "
                           "yapacaksan haftada en fazla bir kez, Bacak gününde Romanian deadlift'in yerine yap. İki "
                           "haftada bir yapmak da bir seçenek ama bu sıklık araştırmada sınanmadı.",
                  "kaynak": ["grgic2018", "belcher2019"]})
    if adlar & MAKINE_ADLARI:
        k.append({"metin": "Makine ve serbest ağırlık arasında kas büyümesinde fark bulunmadı (az sayıda çalışma, "
                           "çoğu yeni başlayanlarda). Bir serbest ağırlık hareketinde güçlenmek istiyorsan onu "
                           "programda tut: serbest ağırlıkla çalışanlar serbest ağırlık testinde daha çok güçlendi.",
                  "kaynak": ["haugen2023"]})
    if adlar & {"Squat", "Hack squat"}:
        k.append({"metin": "Squat ve hack squat'ı tam derinlikte yap: derin squat iç bacağı ve kalçayı da büyütüyor, "
                           "bu yüzden programda ayrıca adductor makinesi yok.",
                  "kaynak": ["kubo2019", "plotkin2023_kalca"]})
    if any(h.get("Süperset") for g in gunler for h in g["hareketler"]):
        k.append({"metin": "Aynı harfle eşlenen iki hareket süperset: birini bitirip dinlenmeden diğerine geç, "
                           "sonra dinlen. Hacim düşmeden seans kısalıyor.",
                  "kaynak": ["zhang2025"]})
    if ((program or {}).get("kisisel") or {}).get("set_tavani"):
        k.append({"metin": "Haftalık set sayısı senin söylediğin tavanla sınırlandı. Hacme verilen yanıt kişiden kişiye "
                           "değişiyor; hacmi kişinin kendi toparlanmasına göre ayarlamak herkese aynı hacmi vermekten "
                           "daha iyi sonuç veriyor.",
                  "kaynak": ["scarpelli2022", "hammarstrom2020"]})
    k.append({"metin": "Ağır ve toparlanması uzun süren çok eklemli hareketler önce, sonra makine ve tek eklemliler, "
                       "en son baldır ve karın; seansın başındaki hareket kuvvette daha çok gelişiyor. Bir seans en "
                       f"fazla {denetim.seans_set_ust((program or {}).get('kisisel'), seviye)} çalışma seti (pratik sınır).",
              "kaynak": ["simao2012", "nunes2021"]})
    if (program or {}).get("koruma"):
        k.append({"metin": "Öncelik vermediğin bölgeler bu döngüde koruma hacminde: hareket başına 1-2 set. Set az olsa "
                           "da ağırlığı düşürme; kası korumanın anahtarı yükü korumak. 20-35 yaşlarında haftada 3 set, "
                           "yük korunduğunda kas lifi büyümesini 32 hafta (yaklaşık 7 ay) korudu; 60 yaş üstünde "
                           "korumadı, bu yüzden 60 yaşından sonra bu yöntem uygulanmıyor. Bir bölgeyi 7 aydan uzun "
                           "koruma hacminde bırakma: döngü yenilenirken öncelik verdiğin bölgeleri değiştir. İleri "
                           "seviye sporcularda bu konuda yeterli veri yok.",
                  "kaynak": ["bickel2011", "spiering2021"]})
        k.append({"metin": "Öncelikli bölgeye hareket başına 3 set: set arttıkça kas daha çok büyüyor, ama her ek "
                           "setin katkısı azalıyor. Seanstaki toplam set sınırı ve \"zayıf bölgeye yüklen, diğerlerini "
                           "koru\" yöntemi bir bütün olarak test edilmedi; program bu iki bulguyu birleştiriyor.",
                  "kaynak": ["krieger2010", "schoenfeld2019_hacim", "bickel2011"]})
    if (program or {}).get("zayif_bolgeler"):
        k.append({"metin": "Öncelikli bölgenin hareketi seansın başında: seansın ilk hareketleri en iyi uyarıyı alıyor.",
                  "kaynak": ["simao2012", "nunes2021"]})
    k.append({"metin": "Çift ilerleme: tekrar aralığının üstüne iki sette ulaşınca ağırlığı artır. Tekrar artırmak da "
                       "ağırlık artırmak kadar kas büyütüyor.",
              "kaynak": ["plotkin2022"]})
    k.append({"metin": "İnişi kontrol et ve hareketi tam açıklıkta yap, özellikle kasın gerildiği alt bölümü kesme. "
                       "Tekrarı yapay biçimde yavaşlatmanın ek faydası yok.",
              "kaynak": ["schoenfeld2015_tempo", "wolf2023"]})
    dinlenme = p.get("dinlenme_sn")
    if dinlenme is not None and dinlenme < 60:
        k.append({"metin": "60 saniyeden kısa dinlenme, kas büyümesinde biraz daha az kazançla ilişkili; "
                           "90 saniyenin üstünde ise fark kalmıyor. Ağır hareketlerde 2-3 dk dinlen.",
                  "kaynak": ["singer2024"]})
    if hedef in ("kas_kazanimi", "yag_yakma", "genel_saglik"):
        k.append({"metin": "Kas büyümesi için ağır ya da hafif yük benzer sonuç verir, yeter ki setler tükenişe "
                           "yakın bitsin. Bu yüzden programda tekrar aralığı hareketin rolüne göre değişiyor.",
                  "kaynak": ["schoenfeld2017_yuk"]})
    else:
        k.append({"metin": "Maksimal kuvvet ağır yükle (düşük tekrar) daha çok artar; temel hareketlerde 3-5 tekrar bu yüzden.",
                  "kaynak": ["schoenfeld2017_yuk", "acsm2009"]})
    k.append({"metin": "Tam tükenişe gitmek, 1-2 tekrar kala bitirmekten daha fazla büyüme sağlamıyor ama daha çok "
                       "yorgunluk biriktiriyor; ağır çok eklemli harekette toparlanma 1-2 gün uzuyor. Tükenişi izole "
                       "hareketlerin son setine sakla.",
              "kaynak": ["refalo2023", "robinson2024", "morannavarro2017"]})
    seans = (program or {}).get("gun_sayisi")
    if seans and seviye == 1:
        k.append({"metin": f"Yeni başlayana haftada 2-3 gün tüm vücut öneriliyor; bölünmüş programa yaklaşık 6 ay "
                           f"düzenli antrenmandan sonra, orta seviyede geçiliyor. Bu yüzden programın tek bir tüm vücut "
                           f"antrenmanı: haftada {seans} gün, her kas her seansta çalışıyor.",
                  "kaynak": ["acsm2009"]})
    elif seans:
        siklik = f"{seans / 3:.2g}".replace(".", ",")
        k.append({"metin": f"Program tek bir İtiş-Çekiş-Bacak döngüsü: üç günü sırayla yap, bir gün atlarsan kaldığın "
                           f"günden devam et. Haftada {seans} gün çalıştığın için her kas haftada ortalama {siklik} kez "
                           "çalışıyor. Haftalık set sayısı eşitken bölünmüş program ile tüm vücut arasında büyüme ve "
                           "kuvvet farkı yok; bu yüzden hedef haftalık sete göre ayarlandı.",
                  "kaynak": ["ramos_campo2024", "pelland2026"]})
        if seans <= 3:
            k.append({"metin": "Her kas haftada bir kez çalıştığı için bir seansta kasa düşen set sınırlı (en fazla ~11): "
                               "daha fazla set kaldırabiliyorsan gün ekleyip döngüyü haftada iki kez döndürmek "
                               "hacmi seanslara yayar.",
                      "kaynak": ["remmert2026", "schoenfeld2016_frekans"]})
    if seviye == 1:
        k.append({"metin": "Başlangıçta haftada en fazla 3 seans, makinelerde 8-12 tekrarla başlıyorsun: önce formu "
                           "koruyarak set yapmayı öğren. Romanian deadlift ve squat gibi serbest ağırlık hareketleri "
                           "orta seviyede gelir.",
                  "kaynak": ["acsm2009"]})
        k.append({"metin": "Yeni başlayana ana hareketlerde 3 set: 2-3 set tek setten daha çok kuvvet kazandırıyor.",
                  "kaynak": ["krieger2009", "hammarstrom2020"]})
    if seviye >= 2:
        k.append({"metin": "Her 4-6 haftada bir, yaklaşık 1 haftalık hafif hafta (deload) yap: setleri yarıya indir "
                           "(sınanmış bir sayı değil, pratik kural), ağırlığı koru, antrenman günlerini koru. Bir hafta tamamen ara vermek kası daha çok "
                           "büyütmedi, kuvvet artışını azalttı.",
                  "kaynak": ["bell2023", "rogerson2024", "coleman2024"]})
    if hedef == "yag_yakma":
        k.append({"metin": "Kardiyoda bisiklet, yürüyüş veya eliptik seç ve bacak gününden ayrı yap. Koşu ve uzun "
                           "kardiyo kuvvet kazanımını daha çok baltalıyor.",
                  "kaynak": ["wilson2012", "schumann2022"]})
    k.append({"metin": "Uykusuz geçen tek bir gece bile ertesi gün kas protein sentezini düşürüyor. "
                       "Düzenli 7-9 saat uyku programın parçası.",
              "kaynak": ["lamon2021"]})
    su = p.get("su")
    su_alt = 2.0 if _erkek(p.get("cinsiyet", "")) else 1.6
    if su is not None and su < su_alt:
        k.append({"metin": f"Günde {su:g} L su içiyorsun. Yiyeceklerden gelenle birlikte önerilen toplam su "
                           f"{'2,5' if su_alt == 2.0 else '2,0'} L; antrenman günlerinde terle kaybettiğini de ekle.",
                  "kaynak": ["efsa2010_su"]})
    if yag_kaynagi.startswith("US Navy"):
        k.append({"metin": "Mezura yöntemi pratik ama yaklaşık ±3-4 puan hata payı taşır. Değişimi izlemek için "
                           "her ay aynı koşullarda ölç; mutlak değeri kesin sayma.",
                  "kaynak": ["potter2022"]})
    if kan_sonuclari:
        for r in kan_sonuclari:
            if r["Test"] == "Ferritin":
                deger = float(str(r["Değer"]).split()[0])
                if deger < 35:
                    k.append({"metin": f"Ferritinin {deger:g} ng/mL. Sporcularda 35'in altı, hemoglobin normal olsa da "
                                       "demir deposu azalması olarak değerlendiriliyor. Bunu doktorunla konuş.",
                              "kaynak": ["ais_demir"]})
    return k


def kaynak_listesi():
    return [{"id": i, **v} for i, v in KAYNAKLAR.items()]
