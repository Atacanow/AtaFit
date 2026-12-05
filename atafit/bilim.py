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
        yazar="Pelland, Remmert, Robinson, Hinson, Zourdos", yil=2026, dergi="Sports Medicine (ön baskı: SportRxiv 2024)",
        baslik="Direnç antrenmanında doz-yanıt: haftalık hacim ve frekansın hipertrofi ve kuvvete etkisi (meta-regresyon)",
        url="https://sportrxiv.org/index.php/server/preprint/view/460",
        ozet="Haftalık set sayısı arttıkça büyüme artıyor ama her ek setin katkısı azalıyor. Hacim eşitken frekansın "
             "büyümeye etkisi ihmal edilebilir düzeyde; kuvvette ise frekansın etkisi daha belirgin."),
    "schoenfeld2016_frekans": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2016, dergi="Sports Medicine",
        baslik="Antrenman frekansının kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-016-0543-8",
        ozet="Hacim eşlendiğinde bir kası haftada 2 kez çalışmak, 1 kez çalışmaktan daha fazla büyüme sağladı; "
             "3 kezin 2 kezden üstün olup olmadığı belirsiz."),
    "schoenfeld2017_yuk": dict(
        yazar="Schoenfeld, Grgic, Ogborn, Krieger", yil=2017, dergi="Journal of Strength and Conditioning Research",
        baslik="Düşük ve yüksek yükle antrenmanda kuvvet ve hipertrofi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0000000000002200",
        ozet="Setler tüketişe yakın yapıldığında hafif ve ağır yük benzer kas büyümesi sağlıyor; "
             "maksimal kuvvet (1RM) ise ağır yükle daha çok artıyor."),
    "refalo2023": dict(
        yazar="Refalo, Helms, Trexler, Hamilton, Fyfe", yil=2023, dergi="Sports Medicine",
        baslik="Tüketişe yakınlığın kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-022-01784-y",
        ozet="Tam tüketişe gitmenin, tüketişe yakın bitirilen setlere göre büyümede anlamlı bir üstünlüğü bulunmadı; "
             "tüketişe yaklaştıkça büyüme artıyor ama ilişki doğrusal değil."),
    "robinson2024": dict(
        yazar="Robinson, Pelland, Remmert ve ark.", yil=2024, dergi="Sports Medicine",
        baslik="Tüketişe kalan tekrar (RIR) ile kuvvet ve hipertrofi arasındaki doz-yanıt (meta-regresyon)",
        url="https://rke.abertay.ac.uk/en/publications/exploring-the-dose-response-relationship-between-estimated-resist/",
        ozet="55 çalışmanın analizi: tüketişe yaklaştıkça kas büyümesi artıyor, kuvvet artışı ise tüketişe "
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
        ozet="Sporcular ortalama 5-6 haftada bir, yaklaşık 6 gün deload yapıyor; setleri ve tekrarları azaltap "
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
    "remmert2025": dict(
        yazar="Remmert, Pelland, Robinson, Hinson, Zourdos", yil=2025, dergi="SportRxiv (ön baskı)",
        baslik="Seans başına hacmin hipertrofi ve kuvvete etkisi (meta-regresyon)",
        url="https://sportrxiv.org/index.php/server/preprint/view/537",
        ozet="Seans başına set arttıkça kazanım artıyor ama getiri azalıyor; hipertrofide fayda yaklaşık 11 fraksiyonel "
             "setten sonra belirgin biçimde düzleşiyor, kuvvette ise çok daha erken."),
    "maeo2021": dict(
        yazar="Maeo, Huang, Wu ve ark.", yil=2021, dergi="Medicine & Science in Sports & Exercise",
        baslik="Uzun ve kısa kas boyunda antrenman: arka bacak hipertrofisi",
        url="https://doi.org/10.1249/MSS.0000000000002523",
        ozet="Aynı kişilerin bir bağı oturarak, diğeri yüzüstü leg curl yaptı; oturarak çalışan bacakta arka bacak "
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
        baslik="Kuvvet, hipertrofi ve dayanıklılık için yük önerileri: tekrar sürekliliginin yeniden incelenmesi",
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
        baslik="Küçük ve büyük kalori fazlasının kuvvet, kas ve deri kıvırımına etkisi",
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
}
