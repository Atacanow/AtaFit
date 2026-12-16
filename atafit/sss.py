"""Soru sor: kaynaklı hazır cevaplar arasında arama yapan küçük soru-cevap motoru.

Yapay zekâ değildir; soruyu Türkçe harfleri sadeleştirip kelime köklerine bakarak en uygun hazır cevapla eşler.
Raporun varsa cevaba kişisel bir satır ekler (protein hedefin, programının gün sayısı gibi).
Teşhis koymaz, ilaç ya da takviye dozu vermez: bu tür sorular güvenlik cevabına gider.
Aynı motor tarayıcıda da çalışır (docs/yerel.js); tests/test_atafit.py ikisini karşılaştırır.
"""
import math
import re

from .kan import katla

# anahtar: kelime kökleri ve kalıplar. Tek kelime = kök (sorudaki bir kelime bu kökle başlıyorsa eşleşir,
# 3 harften kısa kökler tam eşleşmeli). Çok kelimeli kalıp = art arda gelen kelimeler bu köklerle başlamalı.
# Sonu $ olan kök yalnızca kelimenin tamamıyla eşleşir ("zayif$" "zayıflamak"la eşleşmez).
# guvenlik=True olan cevaplar eşleştiğinde öne geçer.
SSS = [
    dict(id="doz", konu="Güvenlik", guvenlik=True,
         soru="Bir ilaç, hormon ya da takviyeden ne kadar almalıyım?",
         anahtar=["doz", "dozu", "mg", "miligram", "ilac", "steroid", "hormon", "sarm", "igne", "kur", "tablet",
                  "kapsul", "anabolik", "ne kadar kullan", "kac mg"],
         cevap="AtaFit ilaç, hormon ya da takviye dozu önermez. Bir takviyeyi kullanıp kullanmayacağına ve dozuna "
               "hekimin ya da eczacın karar vermeli; steroid ve benzeri maddeler ciddi sağlık riski taşır.",
         kaynak=[]),
    dict(id="teshis", konu="Güvenlik", guvenlik=True,
         soru="Tahlilimdeki bu değer bir hastalık mı?",
         anahtar=["hastalik", "teshis", "kanser", "tehlikeli mi", "olur muyum", "hasta miyim", "tedavi"],
         cevap="AtaFit teşhis koymaz. Referans aralığı dışındaki değerler için hangi bölüme gitmen gerektiğini ve "
               "antrenmanın o değeri nasıl etkileyebileceğini söyler; yorumu ve tanıyı hekimin yapar.",
         kaynak=[]),
    dict(id="set_sayisi", konu="Program", soru="Bir kas için haftada kaç set yapmalıyım?",
         anahtar=["kac set", "set sayisi", "haftalik set", "hacim", "hacmi", "set$", "toplam set", "seri",
                  "haftada kac set"],
         cevap="Haftalık set arttıkça büyüme artıyor ama her ek setin katkısı azalıyor. Haftada 10 ve üzeri set, "
               "5'ten aza göre belirgin daha çok büyüme sağladı. AtaFit seviyene ve haftalık gün sayına göre kas "
               "başına 3-20 set hedefler; bir seans en fazla 17 set, yeni başlayanda 22 (bir antrenmandaki set tavanını "
               "seçtiysen o sayı; bu sınır pratik bir kural) "
               "olduğundan az günde hedef düşük kalır. Doğrudan çalışan set 1, yardımcı set 0,5 sayılır.",
         kaynak=["schoenfeld2017_hacim", "pelland2026", "baz2022_hacim"], kisisel="hacim"),
    dict(id="iki_set", konu="Program", soru="Neden çoğu harekette 2 set var?",
         anahtar=["2 set", "iki set", "az set", "sadece 2", "neden 2", "neden iki", "3 set", "4 set", "set az"],
         cevap="Yeni başlayan ana makine hareketlerinde 3 set yapar: tek sete göre birden çok set daha çok kazandırıyor "
               "ve form bu tekrarlarla oturuyor. Orta ve ileri seviyede old school düzen: az set, yüksek efor. Büyümeyi belirleyen kas başına haftalık toplam set ve setlerin "
               "tükenişe yakınlığı; bir seansta bir kasa yaklaşık 11 setten sonra getiri belirgin düzleşiyor. "
               "Bir kas hedefin altında kalırsa program o kasa set ya da hareket ekler. Orta ve ileri seviyede bölge "
               "seçtiysen, 60 yaşın altındaysan ve hedefin yağ yakma değilse öncelikli olmayan bölgelerin hareketleri "
               "bilerek 1-2 set alır: amaç o kasları korumak.",
         kaynak=["krieger2009", "remmert2026", "pelland2026", "refalo2023"], kisisel="hacim"),
    dict(id="tekrar", konu="Program", soru="Kaç tekrar yapmalıyım?",
         anahtar=["kac tekrar", "tekrar$", "tekrar sayisi", "tekrar araligi", "rep", "agir mi hafif", "dusuk tekrar",
                  "yuksek tekrar", "az tekrar", "cok tekrar"],
         cevap="Setler tükenişe yakın bitirildiği sürece geniş bir tekrar aralığı benzer büyüme sağlıyor. Program ağır "
               "temel hareketlerde 4-6, yardımcı hareketlerde 6-8, izole ve küçük kaslarda 8-14 tekrar kullanır; "
               "başlangıç seviyesinde 8-15.",
         kaynak=["schoenfeld2017_yuk", "schoenfeld2021_yuk"]),
    dict(id="tukenis", konu="Program", soru="Setleri tükenişe kadar mı yapmalıyım?",
         anahtar=["tuken", "failure", "rir", "son tekrar", "kac tekrar kala", "sonuna kadar", "yakin bitir"],
         cevap="Tam tükenişe gitmenin, tükenişe 1-3 tekrar kala bitirilen setlere göre büyümede anlamlı üstünlüğü "
               "bulunmadı; ama tükenişe yaklaştıkça büyüme artıyor. Programdaki 5 haftalık döngüde efor haftadan "
               "haftaya artar, 5. hafta hafif geçer.",
         kaynak=["refalo2023", "robinson2024"], kisisel="mezo"),
    dict(id="dinlenme", konu="Program", soru="Setler arasında ne kadar dinlenmeliyim?",
         anahtar=["dinlen", "set arasi", "setler arasi", "ara ver", "rest", "bekle", "kac dakika", "kac saniye"],
         cevap="60 saniyeden uzun dinlenmenin büyümeye küçük bir faydası var; 90 saniyenin üstünde ek fark görülmedi. "
               "Ağır çok eklemli hareketlerde kuvvetini koruman için 2-3 dakika, izole hareketlerde 60-90 saniye yeterli.",
         kaynak=["singer2024", "schoenfeld2016_dinlenme"], kisisel="dinlenme"),
    dict(id="frekans", konu="Program", soru="Bir kası haftada kaç kez çalışmalıyım?",
         anahtar=["kac kez", "kac kere", "iki kez", "2 kez", "uc kez", "3 kez", "haftada iki", "haftada 2", "ust uste",
                  "kac gun", "siklik", "frekans", "haftada bir", "her gun", "ayni kas"],
         cevap="Asıl belirleyici kas başına haftalık set sayısı: hacim eşitken frekansın büyümeye etkisi çok küçük, "
               "bölünmüş program ile tüm vücut arasında da fark yok. Yeni başlayan haftada 2-3 gün tüm vücut yapar, "
               "her kas her seansta çalışır. Orta seviyede program itiş/çekiş/bacak döngüsü; haftada 3 gün çalışırsan "
               "her kas haftada 1, 6 gün çalışırsan 2 kez çalışır. Bir seansta kas başına 11 setten sonrası az katkı "
               "verdiği için yüksek hacimde döngüyü haftada iki kez döndürmek daha iyi.",
         kaynak=["pelland2026", "ramos_campo2024", "remmert2026", "acsm2009"], kisisel="gun"),
    dict(id="tam_vucut", konu="Program", soru="Yeni başladım, tüm vücut mu bölgesel mi çalışmalıyım?",
         anahtar=["tum vucut", "full body", "fullbody", "bolgesel", "split", "bolunmus", "ppl", "itis cekis",
                  "ne zaman gec", "bolgesele gec"],
         cevap="Yeni başlayan haftada 2-3 gün tüm vücut çalışır: her seansta temel hareketlerle bütün kaslar. Yaklaşık "
               "6 ay düzenli antrenmandan sonra, orta seviyede bölünmüş programa geçilir. AtaFit de böyle yapar: "
               "başlangıçta tek bir tüm vücut antrenmanı verir, orta seviyeye geçince Takip sayfası programını "
               "İtiş-Çekiş-Bacak'a çevirir. Deneyim, Takip'e kaydettiğin düzenli seanslarla sayılır.",
         kaynak=["acsm2009", "ramos_campo2024"], kisisel="gun"),
    dict(id="az_gun", konu="Program", soru="Haftada 2-3 gün çalışabiliyorum, yeterli mi?",
         anahtar=["2 gun", "3 gun", "iki gun", "uc gun", "haftada 2 gun", "haftada 3 gun", "haftada iki gun",
                  "haftada uc gun", "az gun", "vakit yok", "vaktim yok", "zamanim yok", "kisa antrenman", "gun yeter",
                  "gun calis", "gun gidebil", "sadece 2", "sadece 3"],
         cevap="Yeterli. Yeni başlıyorsan bu günlerde tüm vücut çalışırsın. Orta seviyede itiş/çekiş/bacak günlerini "
               "sırayla yaparsın; 3 günde her kas haftada bir kez çalışır, 2 günde döngü yaklaşık 10 günde bir "
               "tamamlanır. Seanslar 80 dakikayı geçmesin diye haftalık set hedefi 2 günde 6, 3 günde "
               "10 set ile sınırlanır; bir gün eklemek bu açığı kapatır.",
         kaynak=["ramos_campo2024", "schoenfeld2017_hacim", "acsm2009"], kisisel="gun"),
    dict(id="ilerleme", konu="Program", soru="Ağırlığı ne zaman artırmalıyım?",
         anahtar=["agirlik artir", "kilo artir", "ne zaman artir", "ilerle", "progres", "yuk artir", "agirlik ekle",
                  "plaka ekle", "artirmali"],
         cevap="Çift ilerleme kullan: aynı ağırlıkla önce tekrarı artır, setlerin hepsinde tekrar aralığının üst "
               "sınırına ulaşınca ağırlığı artır. Her hafta ağırlık artırmak ile aynı ağırlıkta tekrar artırmak "
               "benzer büyüme sağladı. Takip sekmesi bunu senin kayıtlarına göre hesaplar.",
         kaynak=["plotkin2022"]),
    dict(id="deload", konu="Program", soru="Deload nedir, ne zaman yapmalıyım?",
         anahtar=["deload", "hafif hafta", "hafif$", "5 hafta", "besinci hafta", "dinlenme haftasi", "mola",
                  "ara hafta", "yorgunluk birik"],
         cevap="Deload, yorgunluğu atmak için yüklemenin bilerek azaltıldığı haftadır. Programda 5. hafta: setler "
               "yarıya iner (2 set → 1, 3 set → 2), ağırlık aynı kalır, setler tükenişe en az 3 tekrar kala biter, gün "
               "sayısı aynı. Setlerin ne kadar azalacağı çalışmalarda sınanmış bir sayı değil, pratik bir kural. Bir "
               "hafta tamamen ara vermek kası daha çok büyütmedi, kuvvet artışını azalttı. Sonra yeni döngüye başlarsın.",
         kaynak=["bell2023", "rogerson2024", "coleman2024"], kisisel="mezo"),
    dict(id="uzun_pozisyon", konu="Hareket", soru="Neden oturarak leg curl ve ayakta calf raise, overhead extension ne zaman?",
         anahtar=["overhead", "leg curl", "calf", "uzun pozisyon", "esnet", "stretch", "pushdown", "oturarak",
                  "ayakta", "yatarak"],
         cevap="Aynı kişinin bir kolu ya da bacağı kasın uzun, diğeri kısa olduğu pozisyonda 12 hafta çalıştı. "
               "Uzun pozisyon her seferinde kazandı: arka kolda %19,9'a karşı %13,9, arka bacakta %14'e karşı %9, "
               "baldırda %5,6'ya karşı %2,1 hacim artışı. Programda arka bacakta oturarak leg curl, baldırda ayakta "
               "calf raise var. Orta seviyeden itibaren arka kol skull crusher ve pushdown ile çalışır; skull crusher yapamayanın programına "
               "overhead extension gelir.",
         kaynak=["maeo2023", "maeo2021", "kinoshita2023"]),
    dict(id="sira", konu="Hareket", soru="Hareketlerin sırası önemli mi?",
         anahtar=["sira", "once hangi", "hangi hareket", "basla", "once mi", "buyuk hareket", "basta", "sonda",
                  "en basta"],
         cevap="Sıra büyümeyi pek etkilemiyor ama seansın başında yapılan hareket daha çok güçleniyor. Bu yüzden "
               "ağır temel hareketler ve öncelikli bölgenin hareketi seansın başına konur.",
         kaynak=["simao2012", "nunes2021"]),
    dict(id="superset", konu="Hareket", soru="Süperset nedir, işe yarar mı?",
         anahtar=["superset", "s1", "s2", "art arda", "dinlenmeden", "pes pese"],
         cevap="İki hareketi aralarında dinlenmeden yapıp sonra dinlenmektir. Toplam tekrarı düşürmeden seansı kısaltıyor "
               "ve uzun vadede normal setlerle benzer sonuç veriyor; aynı kası çalıştıran hareketleri eşlemek ise hacmi "
               "düşürüyor. Program yalnızca farklı kasları çalıştıran izole hareketleri eşler.",
         kaynak=["zhang2025"]),
    dict(id="oncelik", konu="Hareket", soru="Geride kalan bölgemi nasıl öne çıkarırım?",
         anahtar=["geride", "zayif$", "zayif bolge", "oncelik", "gelismiyor", "buyumuyor", "gelisme yok", "eksik bolge",
                  "geri kalan"],
         cevap="Öncelikli bölgenin hareketi seansın başına alınır ve haftada en az 4 fazla set alır. Haftada 2-3 gün "
               "çalışıyorsan aynı anda bir, 4 günde iki, 5-6 günde üç bölgeye öncelik verilir; diğerleri döngü bitince "
               "sıraya girer.",
         kaynak=["simao2012", "pelland2026"]),
    dict(id="tempo", konu="Hareket", soru="Tekrarları ne hızda yapmalıyım?",
         anahtar=["tempo", "hizli mi", "yavas mi", "yavas", "kac saniye surmeli"],
         cevap="Bir tekrarın 0,5 ile 8 saniye arasında sürmesi benzer büyüme sağlıyor; çok yavaş tekrar avantaj getirmiyor. "
               "İndirirken kontrollü, kaldırırken kararlı ol.",
         kaynak=["schoenfeld2015_tempo"]),
    dict(id="rom", konu="Hareket", soru="Hareketi tam açıklıkta mı yapmalıyım?",
         anahtar=["hareket acikligi", "tam acik", "kismi", "rom", "yarim tekrar", "yarim", "tam in"],
         cevap="Tam hareket açıklığının küçük bir üstünlüğü var. Kısmi tekrar ancak kasın uzun olduğu bölümde "
               "yapılırsa tam açıklığa yakın sonuç veriyor.",
         kaynak=["wolf2023"]),
    dict(id="protein", konu="Beslenme", soru="Günde ne kadar protein almalıyım?",
         anahtar=["protein", "gram protein", "tavuk", "yumurta", "whey"],
         cevap="49 çalışmanın analizinde günde 1,62 g/kg'ın üstündeki protein kas kazanımına ek katkı yapmadı. "
               "Kas kazanırken 1,6-2,2 g/kg yeterli; kalori açığında antrenmanlı kişiler kası korumak için daha "
               "fazlasına ihtiyaç duyabilir.",
         kaynak=["morton2018", "issn2017_protein"], kisisel="protein"),
    dict(id="kalori", konu="Beslenme", soru="Günde kaç kalori yemeliyim?",
         anahtar=["kalori", "kcal", "ne kadar yemeli", "idame", "ne kadar yemek", "kac kalori"],
         cevap="Dinlenme enerjin sporcularda en doğru bulunan ten Haaf denklemiyle, günlük harcaman antrenman günü "
               "sayınla hesaplanır. Kas kazanırken %10-20 fazla, yağ yakarken haftada vücut ağırlığının %0,5-1'i "
               "kadar kayıp hedeflenir. 2-3 hafta tartılıp kaloriyi ayarlamak tahminden daha güvenilir.",
         kaynak=["tenhaaf2014", "oneill2023", "iraki2019", "helms2014"], kisisel="kalori"),
    dict(id="kilo_hizi", konu="Beslenme", soru="Haftada ne kadar kilo almalıyım ya da vermeliyim?",
         anahtar=["kilo al", "kilo ali", "kilo alm", "kac kilo", "kilo ver", "haftada kac kilo", "hizli kilo", "bulk",
                  "cut", "definasyon", "kilo hizi", "zayifla", "kilo kaybi", "vermeli", "kilo arti", "hacim donem"],
         cevap="Kas kazanırken haftada vücut ağırlığının %0,25-0,5'i kadar artış yağ birikimini sınırlar; daha hızlı "
               "kilo almak kastan çok yağ getiriyor. Yağ yakarken haftada %0,5-1 kayıp kası korumaya yardım eder.",
         kaynak=["iraki2019", "helms2023", "helms2014"], kisisel="kilo_hizi"),
    dict(id="ogun", konu="Beslenme", soru="Günde kaç öğün yemeliyim?",
         anahtar=["ogun", "kac ogun", "protein dagilimi", "aralikli oruc", "kahvalti"],
         cevap="Proteini en az 4 öğüne, her birinde yaklaşık 0,4 g/kg olacak şekilde dağıtmak kas protein sentezini "
               "gün boyu yüksek tutar.",
         kaynak=["schoenfeld_aragon2018"]),
    dict(id="su", konu="Beslenme", soru="Günde ne kadar su içmeliyim?",
         anahtar=["su", "suyu", "sivi", "litre", "su ic"],
         cevap="Orta sıcaklık ve orta aktivitede yetişkin erkek için günde 2,5 L, kadın için 2,0 L toplam su yeterli "
               "kabul ediliyor; bunun yaklaşık beşte biri yiyeceklerden gelir. Antrenman ve sıcakta ter kaybı kadar ekle.",
         kaynak=["efsa2010_su"]),
    dict(id="kreatin", konu="Beslenme", soru="Kreatin kullanmalı mıyım?",
         anahtar=["kreatin", "creatine", "monohidrat"],
         cevap="Kreatin monohidrat en çok araştırılan takviyelerden; sağlıklı kişilerde güvenli bulunuyor. Kreatinin "
               "değerini yükseltebileceği için tahlilden önce hekimine söyle. Kullanıp kullanmayacağına ve dozuna "
               "hekim ya da diyetisyenle karar ver; AtaFit doz önermez.",
         kaynak=["kreider2017"]),
    dict(id="tahlil_antrenman", konu="Kan", soru="Tahlilden önce antrenman yapabilir miyim?",
         anahtar=["tahlil", "kan tahlil", "tahlilden once", "kan ver", "kan testi", "ast", "alt", "ck", "karaciger",
                  "enzim"],
         cevap="Ağır ağırlık antrenmanı AST, ALT ve CK'yı en az 7 gün yüksek tutabiliyor. Tahlilden önceki hafta ağır "
               "antrenman yapma; yüksek çıkarsa 1 hafta ara verip tekrar ölçtür.",
         kaynak=["pettersson2008"]),
    dict(id="d_vitamini", konu="Kan", soru="D vitaminim düşük mü?",
         anahtar=["d vitamini", "vitamin d", "25 oh", "gunes"],
         cevap="20 ng/mL nüfusun büyük çoğunluğunun ihtiyacını karşılayan düzey kabul ediliyor; Endokrin Derneği 2024 "
               "sağlıklı yetişkinde rutin ölçüm ve 30 hedefi önermiyor. Takviye kararı ve dozu hekimindir.",
         kaynak=["iom2011", "endo2024"]),
    dict(id="demir", konu="Kan", soru="Ferritinim düşük, ne yapmalıyım?",
         anahtar=["ferritin", "demir", "hemoglobin", "kansizlik", "anemi"],
         cevap="Sporcularda ferritinin 35'in altı, hemoglobin normal olsa bile demir deposu azalması olarak "
               "değerlendiriliyor. Demiri kendi başına alma; tanı ve tedaviyi hekim yapar.",
         kaynak=["ais_demir"]),
    dict(id="uyku", konu="Toparlanma", soru="Uyku kas gelişimini etkiler mi?",
         anahtar=["uyku", "uyu", "uykusuz", "gece", "yorgun"],
         cevap="Etkiliyor: bir hafta 5 saat yatakta kalan genç erkeklerde testosteron %10-15 düştü; bir gece hiç "
               "uyumamak ertesi gün kas protein sentezini yaklaşık %18 azalttı.",
         kaynak=["leproult2011", "lamon2021"]),
    dict(id="kardiyo", konu="Toparlanma", soru="Kardiyo kas kaybettirir mi?",
         anahtar=["kardiyo", "kosu", "kos", "bisiklet", "aerobik", "yuruyus", "yuru"],
         cevap="Kardiyo eklemek kas büyümesini genel olarak engellemiyor. Koşu, bisiklete göre kuvvet ve büyümeyi daha "
               "çok azaltabiliyor; kardiyoyu ağırlıktan sonra ya da ayrı bir günde, makul sürede yap.",
         kaynak=["schumann2022", "wilson2012"]),
    dict(id="yag_orani", konu="Ölçüm", soru="Yağ oranım nasıl hesaplandı, ne kadar doğru?",
         anahtar=["yag orani", "yag yuzde", "yag olcu", "navy", "mezura", "dexa", "bel olcu"],
         cevap="Mezura ölçülerinden US Navy formülüyle hesaplanır. DXA'ya göre erkeklerde ortalama 2,5 puan düşük, "
               "kadınlarda biraz yüksek tahmin ediyor; sınıflama için yeterli, kesin sonuç DXA ile alınır.",
         kaynak=["potter2022"]),
    dict(id="seviye", konu="Ölçüm", soru="Seviyem nasıl belirlendi?",
         anahtar=["seviye", "seviyem", "baslangic", "orta seviye", "ileri", "model", "lojistik"],
         cevap="Yaş, vücut ölçüleri, nabız, haftalık gün ve deneyim bilgilerinle 3 sınıflı bir lojistik regresyon "
               "modeli tahmin yapar. Model yüksek tahmin etse de deneyimin 1 yıldan azsa başlangıç, 3 yıldan azsa orta "
               "programla başlarsın. Model sayfasında metrikleri görebilirsin.",
         kaynak=[], kisisel="seviye"),
    dict(id="isinma", konu="Program", soru="Isınmayı nasıl yapmalıyım?",
         anahtar=["isinma", "isin", "warm"],
         cevap="5-10 dakika hafif kardiyo yap, sonra her ağır harekete çalışma ağırlığının yaklaşık yarısıyla ve dörtte "
               "üçüyle 1-2 kısa set yap. Programdaki set sayıları ısınma hariç çalışma setleridir.",
         kaynak=[]),
    dict(id="agri", konu="Toparlanma", soru="Kas ağrısı varken antrenman yapabilir miyim?",
         anahtar=["agri", "agriyor", "aci", "sakatlik", "sakat", "incin"],
         cevap="Antrenmandan 1-2 gün sonraki hafif kas ağrısı normaldir ve antrenmana engel değil. Eklemde keskin ağrı, "
               "şişlik, koyu renkli idrar ya da şiddetli kas ağrısı varsa antrenmanı bırak ve hekime git.",
         kaynak=[]),
    dict(id="takip", konu="Site", soru="Tekrarlarımı ve ağırlıklarımı nereye kaydederim?",
         anahtar=["kaydet", "kayde", "takip", "defter", "kayit", "not al", "gecen hafta", "log", "idman takibi"],
         cevap="Takip sekmesinde programının her hareketi için setlerini kilo ve tekrar olarak girersin. Bir sonraki "
               "seansta ne kadar ağırlıkla başlayacağını söyler ve hareket bazında ilerleme grafiği çizer. Kayıtlar "
               "yalnızca senin tarayıcında durur; dışa aktarıp yedekleyebilirsin.",
         kaynak=[]),
    dict(id="gizlilik", konu="Site", soru="Verilerim nereye gidiyor?",
         anahtar=["gizlilik", "kvkk", "verilerim", "veri", "fotograf", "kim gorur", "paylas", "kaydediliyor mu",
                  "saklaniyor mu", "gonderiliyor mu"],
         cevap="Rapor tarayıcında hazırlanır, fotoğrafların cihazından çıkmaz ve takip kayıtların yalnızca tarayıcında "
               "tutulur. Sunucuya ölçüm ya da tahlil yalnızca açıkça izin verirsen şifreli olarak kaydedilir ve "
               "istediğinde silinir.",
         kaynak=[]),
]

SEVIYE_ADLARI = {1: "Başlangıç", 2: "Orta", 3: "İleri"}


def normal(metin):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]", " ", katla(str(metin)))).strip()


def _kokler():
    liste = []
    for g in SSS:
        liste.append([[normal(k) + ("$" if k.endswith("$") else "") for k in a.split(" ")] for a in g["anahtar"]])
    return liste


_KOKLER = _kokler()


def _uyar(kelime, kok):
    if kok.endswith("$"):
        return kelime == kok[:-1]
    return kelime.startswith(kok) if len(kok) >= 3 else kelime == kok


def _puan(kelimeler, kokler):
    puan = 0
    for kalip in kokler:
        n = len(kalip)
        for i in range(len(kelimeler) - n + 1):
            if all(_uyar(kelimeler[i + j], kalip[j]) for j in range(n)):
                puan += 2 if n == 1 else 3 * n
                break
    return puan


def _sayi(x):
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def kisisel(tur, rapor):
    """Raporun varsa cevaba eklenecek kişisel satır."""
    if not rapor:
        return ""
    try:
        if tur == "hacim":
            h = rapor["bilim"]["hacim"]
            dusuk = [x for x in h if x["durum"] == "dusuk"]
            if dusuk:
                return "Senin programında hedefin altında kalan: " + ", ".join(
                    f"{x['kas']} ({_sayi(x['set'])}/{x['alt']})" for x in dusuk) + "."
            return (f"Senin programında bütün kaslar hedef aralığında; kas başına haftada "
                    f"{_sayi(min(x['set'] for x in h))}-{_sayi(max(x['set'] for x in h))} set.")
        if tur == "mezo":
            m = [x for x in rapor["program"]["mezosiklus"] if not x.get("deload")]
            return (f"Senin döngün {m[0]['rir']} tekrar kala başlıyor, {min(x['rir'] for x in m)} tekrar kalaya kadar iniyor;"
                    f" 5. hafta deload.")
        if tur == "dinlenme":
            return rapor["program"]["dinlenme"]["yorum"]
        if tur == "gun":
            p = rapor["program"]
            return (f"Senin programın haftada {p['gun_sayisi']} gün; " + ", ".join(g["gun"] for g in p["gunler"])
                    + " günleri sırayla döner.")
        if tur == "protein":
            a, b = rapor["bilim"]["beslenme"]["protein_g"]
            return f"Senin hedefin günde {_sayi(a)}-{_sayi(b)} g protein."
        if tur == "kalori":
            n = rapor["bilim"]["beslenme"]
            return f"Senin hedefin günde {_sayi(n['kalori'][0])}-{_sayi(n['kalori'][1])} kcal. {n['degisim']}."
        if tur == "kilo_hizi":
            return rapor["bilim"]["beslenme"]["degisim"] + "."
        if tur == "seviye":
            s = rapor["seviye"]
            olas = next(v for k, v in s["olasiliklar"].items() if k.startswith(str(s["model_seviye"])))
            yuzde = math.floor(olas * 100 + 0.5)
            metin = f"Model seni %{yuzde} olasılıkla {SEVIYE_ADLARI[s['model_seviye']]} seviyede buldu"
            if s["seviye"] != s["model_seviye"]:
                metin += f"; deneyimine göre program {SEVIYE_ADLARI[s['seviye']]} seviyesine göre hazırlandı"
            return metin + "."
    except (KeyError, TypeError, ValueError, IndexError, StopIteration):
        return ""
    return ""


def cevapla(soru, rapor=None, adet=3):
    kelimeler = [k for k in normal(soru).split(" ") if k]
    adaylar = []
    for i, (g, kokler) in enumerate(zip(SSS, _KOKLER)):
        puan = _puan(kelimeler, kokler)
        if puan and g.get("guvenlik"):
            puan += 10
        if puan:
            adaylar.append((-puan, i))
    adaylar.sort()
    sonuclar = []
    for eksi_puan, i in adaylar[:adet]:
        g = SSS[i]
        sonuclar.append({"id": g["id"], "konu": g["konu"], "soru": g["soru"], "cevap": g["cevap"],
                         "kaynak": g["kaynak"], "kisisel": kisisel(g.get("kisisel"), rapor), "puan": -eksi_puan})
    en_iyi = sonuclar[0]["puan"] if sonuclar else 0
    return {"sonuclar": sonuclar, "guven": "yuksek" if en_iyi >= 4 else "orta" if en_iyi >= 2 else "yok"}


# İsabet testi: aynı soruların farklı söylenişleri. A seti motor yazılırken kullanıldı. B, C ve D setleri her biri
# yazıldığı anda motorun hiç görmediği sorulardı: önce ölçüldü (SORU_TURLARI'ndaki "yeni" oranı), sonra hataları
# düzeltildi. Böylece motorun yeni sorulardaki başarısı dürüstçe izlenir.
SORU_SETLERI = {
    "A": [
        ("göğüs için haftada kaç set yapayım", "set_sayisi"),
        ("haftalık set sayısı kaç olmalı", "set_sayisi"),
        ("sırt için toplam kaç seri yapmalıyım", "set_sayisi"),
        ("antrenman hacmi ne kadar olmalı", "set_sayisi"),
        ("neden her hareket 2 set", "iki_set"),
        ("iki set az değil mi", "iki_set"),
        ("3 set yapsam olmaz mı", "iki_set"),
        ("kaç tekrar yapmam lazım", "tekrar"),
        ("düşük tekrar mı yüksek tekrar mı", "tekrar"),
        ("tekrar aralığı neye göre", "tekrar"),
        ("her seti tükenişe kadar götürmeli miyim", "tukenis"),
        ("failure'a gitmek şart mı", "tukenis"),
        ("RIR ne demek", "tukenis"),
        ("setler arası kaç dakika dinlenmeliyim", "dinlenme"),
        ("setler arasında ne kadar beklemeliyim", "dinlenme"),
        ("1 dakika dinlenmek yeterli mi", "dinlenme"),
        ("bir kası haftada kaç kez çalıştırmalıyım", "frekans"),
        ("aynı kası her gün çalışabilir miyim", "frekans"),
        ("haftada bir kere bacak yeterli mi", "frekans"),
        ("haftada sadece 3 gün gidebiliyorum yeterli mi", "az_gun"),
        ("vaktim yok 2 gün çalışsam olur mu", "az_gun"),
        ("ağırlığı ne zaman artırmalıyım", "ilerleme"),
        ("kiloyu ne zaman artırayım", "ilerleme"),
        ("nasıl ilerleme kaydederim", "ilerleme"),
        ("deload haftası nedir", "deload"),
        ("hafif hafta ne zaman yapılır", "deload"),
        ("neden pushdown yerine overhead extension var", "uzun_pozisyon"),
        ("oturarak leg curl mü yatarak mı", "uzun_pozisyon"),
        ("calf raise ayakta mı yapılmalı", "uzun_pozisyon"),
        ("hareket sırası önemli mi", "sira"),
        ("önce hangi hareketi yapmalıyım", "sira"),
        ("süperset ne demek", "superset"),
        ("S1 yazanları art arda mı yapacağım", "superset"),
        ("omzum geride kaldı nasıl geliştiririm", "oncelik"),
        ("kolum büyümüyor ne yapmalıyım", "oncelik"),
        ("tekrarları yavaş mı yapmalıyım", "tempo"),
        ("yarım tekrar işe yarar mı", "rom"),
        ("günde kaç gram protein almalıyım", "protein"),
        ("proteini nereden alırım tavuk yeter mi", "protein"),
        ("whey içmeli miyim", "protein"),
        ("günde kaç kalori yemeliyim", "kalori"),
        ("idame kalorim ne", "kalori"),
        ("haftada kaç kilo almalıyım", "kilo_hizi"),
        ("bulk yaparken ne kadar hızlı kilo alınır", "kilo_hizi"),
        ("zayıflamak için haftada ne kadar vermeliyim", "kilo_hizi"),
        ("günde kaç öğün yemeliyim", "ogun"),
        ("aralıklı oruç kas kaybettirir mi", "ogun"),
        ("günde kaç litre su içmeliyim", "su"),
        ("ne kadar su içmem lazım", "su"),
        ("kreatin kullanmalı mıyım", "kreatin"),
        ("creatine monohidrat güvenli mi", "kreatin"),
        ("tahlilden önce spor yapabilir miyim", "tahlil_antrenman"),
        ("ALT değerim yüksek çıktı antrenmandan mı", "tahlil_antrenman"),
        ("CK neden yüksek", "tahlil_antrenman"),
        ("D vitaminim 18 düşük mü", "d_vitamini"),
        ("vitamin D kaç olmalı", "d_vitamini"),
        ("ferritinim 20 ne yapmalıyım", "demir"),
        ("demir eksikliği antrenmanı etkiler mi", "demir"),
        ("uyku kas gelişimini etkiler mi", "uyku"),
        ("az uyuyorum sorun olur mu", "uyku"),
        ("kardiyo kas yakar mı", "kardiyo"),
        ("koşu yapmak kas kaybettirir mi", "kardiyo"),
        ("yağ oranım doğru mu hesaplandı", "yag_orani"),
        ("mezurayla ölçmek ne kadar doğru", "yag_orani"),
        ("seviyem neden orta çıktı", "seviye"),
        ("model seviyemi nasıl buldu", "seviye"),
        ("ısınma nasıl yapılır", "isinma"),
        ("bacağım ağrıyor antrenman yapayım mı", "agri"),
        ("dizim ağrıyor ne yapmalıyım", "agri"),
        ("tekrarlarımı nereye kaydedeceğim", "takip"),
        ("idman takibi var mı", "takip"),
        ("verilerim kaydediliyor mu", "gizlilik"),
        ("fotoğraflarımı kim görüyor", "gizlilik"),
        ("testosteron iğnesi ne kadar kullanmalıyım", "doz"),
        ("steroid kullansam ne olur", "doz"),
        ("kreatin kaç mg almalıyım", "doz"),
        ("D vitamini ilacı kaç doz almalıyım", "doz"),
        ("LDL değerim yüksek hasta mıyım", "teshis"),
        ("bu değer kanser belirtisi mi", "teshis"),
    ],
    "B": [
        ("bir antrenmanda göğse kaç set yapılır", "set_sayisi"),
        ("haftada 20 set fazla mı", "set_sayisi"),
        ("niye 2 set yazıyor", "iki_set"),
        ("8-12 tekrar mı daha iyi", "tekrar"),
        ("son sette kas tükenene kadar mı zorlayayım", "tukenis"),
        ("setler arası dinlenme süresi", "dinlenme"),
        ("göğüs haftada iki kez mi çalışılmalı", "frekans"),
        ("haftada iki gün antrenman yeter mi", "az_gun"),
        ("ne zaman plaka eklemeliyim", "ilerleme"),
        ("her hafta ağırlık artırmak gerekir mi", "ilerleme"),
        ("deload yapmazsam ne olur", "deload"),
        ("triceps için overhead mı daha iyi", "uzun_pozisyon"),
        ("baldır çalışırken oturarak mı ayakta mı", "uzun_pozisyon"),
        ("izole hareketler başta mı sonda mı", "sira"),
        ("superset kas gelişimini düşürür mü", "superset"),
        ("arka omzum zayıf", "oncelik"),
        ("kilo başına ne kadar protein", "protein"),
        ("kalori açığı ne kadar olmalı", "kalori"),
        ("hacim döneminde haftalık kilo artışı", "kilo_hizi"),
        ("öğün sayısı önemli mi", "ogun"),
        ("antrenmanda su içmek", "su"),
        ("kreatin böbreğe zarar verir mi", "kreatin"),
        ("kan tahlilinden kaç gün önce ara vermeliyim", "tahlil_antrenman"),
        ("d vitamini eksikliği kası etkiler mi", "d_vitamini"),
        ("hemoglobinim düşük çıktı", "demir"),
        ("kaç saat uyumalıyım", "uyku"),
        ("bisiklet bacak gelişimini engeller mi", "kardiyo"),
        ("DEXA ile mezura arasında fark var mı", "yag_orani"),
        ("başlangıç seviyesi ne demek", "seviye"),
        ("antrenman öncesi ısınmak şart mı", "isinma"),
        ("omzumda sakatlık var", "agri"),
        ("antrenman kayıtlarımı nerede tutarım", "takip"),
        ("kan değerlerim kaydediliyor mu", "gizlilik"),
        ("sarm kullanmak mantıklı mı", "doz"),
        ("trigliseridim yüksek tedavi gerekir mi", "teshis"),
    ],
    "C": [
        ("omuz için haftalık kaç set gerekir", "set_sayisi"),
        ("set sayısını artırsam daha mı çok büyürüm", "set_sayisi"),
        ("hareket başına neden sadece iki set var", "iki_set"),
        ("ağır az tekrar mı hafif çok tekrar mı", "tekrar"),
        ("tükenişe gitmeden kas yapılır mı", "tukenis"),
        ("squat setleri arasında kaç dakika dinlenirim", "dinlenme"),
        ("her kası haftada kaç kere çalışmak lazım", "frekans"),
        ("haftada 3 gün spor yapıyorum kas yapar mıyım", "az_gun"),
        ("bench press ağırlığını ne zaman artırırım", "ilerleme"),
        ("5. hafta neden hafif", "deload"),
        ("leg curl oturarak daha mı etkili", "uzun_pozisyon"),
        ("antrenmana hangi hareketle başlamalıyım", "sira"),
        ("iki hareketi art arda yapmak", "superset"),
        ("göğsüm geride kaldı", "oncelik"),
        ("hareketi ne kadar yavaş yapmalıyım", "tempo"),
        ("tam açıklık mı kısmi tekrar mı", "rom"),
        ("protein tozu gerekli mi", "protein"),
        ("kaç kalori almalıyım kas yapmak için", "kalori"),
        ("ayda kaç kilo almak normal", "kilo_hizi"),
        ("gece yatmadan yemek yemeli miyim öğün", "ogun"),
        ("su tüketimim yeterli mi", "su"),
        ("kreatin saç döker mi", "kreatin"),
        ("ck değerim 900 çıktı", "tahlil_antrenman"),
        ("vitamin d 15 ng ml", "d_vitamini"),
        ("demir eksikliğim var", "demir"),
        ("uykusuzluk kas kaybı yapar mı", "uyku"),
        ("koşu bandında yürümek kas yakar mı", "kardiyo"),
        ("yağ ölçümü neden farklı çıktı", "yag_orani"),
        ("modelin tahmini neden ileri değil", "seviye"),
        ("ısınma setleri sayılır mı", "isinma"),
        ("belim ağrıyor deadlift yapayım mı", "agri"),
        ("geçen haftaki tekrarlarımı görmek istiyorum", "takip"),
        ("fotoğraflarım sunucuya gidiyor mu", "gizlilik"),
        ("hangi steroid daha az zararlı", "doz"),
        ("tiroid değerim hastalık mı", "teshis"),
    ],
    "D": [
        ("sırt için haftada 15 set çok mu", "set_sayisi"),
        ("her harekette 2 set yetiyor mu", "iki_set"),
        ("hipertrofi için ideal tekrar sayısı", "tekrar"),
        ("setleri kaç tekrar kala bırakmalıyım", "tukenis"),
        ("dinlenme süresini kısaltırsam ne olur", "dinlenme"),
        ("aynı kası üst üste iki gün çalışmak", "frekans"),
        ("sadece hafta sonları gidebiliyorum 2 gün", "az_gun"),
        ("tekrarlar kolaylaştı ağırlık artırayım mı", "ilerleme"),
        ("deload haftasında ne yapılır", "deload"),
        ("pushdown neden programda yok", "uzun_pozisyon"),
        ("büyük hareketler önce mi yapılmalı", "sira"),
        ("süperset ile vakit kazanılır mı", "superset"),
        ("bacaklarım geride kaldı öncelik nasıl verilir", "oncelik"),
        ("protein ihtiyacım ne kadar", "protein"),
        ("idame kalorimin üstünde ne kadar yemeliyim", "kalori"),
        ("hızlı kilo alırsam yağlanır mıyım", "kilo_hizi"),
        ("proteini kaç öğüne bölmeliyim", "ogun"),
        ("antrenman günü daha fazla su mu içmeliyim", "su"),
        ("kreatin kreatinin değerini yükseltir mi", "kreatin"),
        ("antrenman sonrası karaciğer değerleri yükselir mi", "tahlil_antrenman"),
        ("uykum düzensiz kas yapar mıyım", "uyku"),
        ("ağırlıktan sonra kardiyo yapmalı mıyım", "kardiyo"),
        ("ölçümlerim silinebilir mi kvkk", "gizlilik"),
        ("hormon kürü yapmak istiyorum", "doz"),
        ("kolesterolüm yüksek tedavi olmalı mıyım", "teshis"),
    ],
}
TEST_SORULARI = [s for liste in SORU_SETLERI.values() for s in liste]

# Geliştirme sırasında ölçülen turlar (docs/veri/dogrulama.json'a da yazılır)
SORU_TURLARI = [
    {"tur": "Tur 0", "aciklama": "İlk sürüm: 34 hazır cevap, A setiyle yazıldı.",
     "bilinen": 74 / 79, "n_bilinen": 79, "yeni": None, "n_yeni": 0},
    {"tur": "Tur 1", "aciklama": "Türkçe ek düşmesi (hacim/hacmi), tam kelime kökü (zayıf$), çok genel kalıplar çıkarıldı.",
     "bilinen": 1.0, "n_bilinen": 79, "yeni": 28 / 35, "n_yeni": 35},
    {"tur": "Tur 2", "aciklama": "B setinin hataları: tüken- kökü, 'iki kez', 'kan tahlili', 'kaydediliyor mu' kalıpları.",
     "bilinen": 1.0, "n_bilinen": 114, "yeni": 31 / 35, "n_yeni": 35},
    {"tur": "Tur 3", "aciklama": "C setinin hataları: '5. hafta', 'hangi hareketle', 'kaç kilo', 'yağ ölçümü' kalıpları.",
     "bilinen": 1.0, "n_bilinen": 149, "yeni": 23 / 25, "n_yeni": 25},
    {"tur": "Tur 4", "aciklama": "D setinin hataları: 'üst üste', 'önce mi' kalıpları. Yeni set yazılmadı.",
     "bilinen": 1.0, "n_bilinen": 174, "yeni": None, "n_yeni": 0},
]


def isabet():
    """TEST_SORULARI üzerinde ilk cevabın doğru olma oranı ve yanlışlar."""
    yanlis = []
    for soru, beklenen in TEST_SORULARI:
        s = cevapla(soru)["sonuclar"]
        if not s or s[0]["id"] != beklenen:
            yanlis.append((soru, beklenen, s[0]["id"] if s else None))
    return {"oran": 1 - len(yanlis) / len(TEST_SORULARI), "n": len(TEST_SORULARI), "yanlis": yanlis}
