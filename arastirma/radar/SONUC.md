# CoinRadar 2 · 13 Aralık 2026

**Kısa vadeli alım uyarısı kapalı.** [24 saatlik yükseliş sınavında](YON_SONUC.md) altı adayın hiçbiri koşulları karşılamadı. Günlük trend ve saatlik kâğıt kayıtları kendi vadelerinde okunmalıdır.

[Ön kayıt](ONKAYIT.md) a5331ff sürümünde, hesaplardan önce sabitlendi. [Günlük sonuçlar](gunluk.json) ve [saatlik sonuçlar](saatlik.json) tüm adayları ve maliyet/gecikme birleşimlerini içerir. Veriler USDT cinsinden. TL kuru, vergi, borsa iflası, derinlik kaybı ve nakit getirisi modele dahil değil.

## Günlük karar

5 Mart 2018 – 10 Aralık 2026 tarihli günlük mumlar, 706 sembollük arşiv. Bir gün gecikme ve her yönde %0,15 maliyetle ölçülen sonuçlar aşağıda. Yıllık büyüme, zincirlenmiş portföy değerinden hesaplandı. Azami düşüş, önceki zirveye göre en kötü günlük kayıp.

| Kural | Yıllık bileşik | Azami düşüş | 9 koşuldan M1'i geçtiği sayı |
|---|---:|---:|---:|
| M1 BTC ve ETH trendi | %44,53 | −%58,28 | — |
| BTC tut | %18,31 | −%76,63 | — |
| BTC ve ETH tut | %13,65 | −%79,89 | — |
| USDT | %0 | %0 | — |
| 2 gün teyit | %40,78 | −%58,13 | 5 |
| 3 gün teyit | %41,41 | −%50,38 | 3 |
| 5 gün ara | %43,33 | −%53,30 | 6 |
| 7 gün ara | %41,71 | −%48,49 | 3 |
| 20 coin katılımı | %42,97 | −%56,58 | 6 |
| 30 coin katılımı | %42,28 | −%56,64 | 6 |

Yeni bir aile koşulları geçmedi. Ana izleme kuralı M1 olarak kaldı. M1 iki gün gecikme ve %0,25 tek taraf maliyetinde yıllık %35,8 büyümüş, azami düşüş %61,6 olmuş. En iyi yılların etkisi çok büyük. 2020 getirisi +%361,3, 2022 getirisi −%48,1. Aynı tarihler önceki çalışmalarda da incelendi. Bu sayıların bağımsız geleceğe taşınacağı varsayılamaz.

| Kapanmış işlemler | Sayı | Kazanan | Ortalama | Ortanca | En iyi 5 hariç ortalama | En kötü |
|---|---:|---:|---:|---:|---:|---:|
| BTC | 88 | %29,55 | +%7,15 | −%1,82 | −%0,91 | −%23,57 |
| ETH | 78 | %43,59 | +%7,86 | −%0,88 | +%1,23 | −%29,80 |

[166 işlemin tarihleri, fiyatları ve masraf sonrası sonuçları](islemler.csv) UTC olarak kayıtlı. Her iki karar ile kâğıt uygulaması arasında bir gün var. Paneldeki hesap, seçilen net tutarı aşan kapanışları geçmişle karşılaştırır. İşlem sırasında fiyata dokunmak ile o getiriyle kapanmak farklıdır. Örneğin net %10 veya üstüyle BTC’de 88 işlemin 14’ü, ETH’de 78 işlemin 16’sı kapanmış. Bu gözlem kuralların seçimine katılmadı.

Geçmiş işlemin ortalaması seyrek büyük hareketlere bağlıdır. Kazanç olasılığı, kâr hedefi ya da beklenen TL tutarı olarak kullanılmaz. İlk ve son takvim yılı kısmi. Günlük karar tarihi mumun açılış günüdür, kapanış ertesi gün 00.00 UTC olur. Her giriş bütçesi masraf dahil toplam değerin en çok yarısı. Diğer coin değer kazanmışsa nakit daha az olabilir. Eldeki paylar sürüklenir. Ana evrende gün boşluğu yok. D3 geçmişteki likit coinleri her gün yeniden seçer ve bugünkü aktiflik bayrağını kullanmaz.

## Saatlik karar

3 Ocak 2024 – 11 Aralık 2026 döneminde 99 sembol ve 1.563.750 ölçüm. 8 Mart 2025'ten itibaren 6 dilimde ileri yürüyen karşılaştırma. 1.561.374 çiftin 24 saatlik getirisini gerçek kapanışlardan doğruladık. Her katın son eğitim saati ilk sınav saatinden en az 75 saat önce. 72. saatteki stop dahil. Bir saat gecikme ve her yönde %0,15 maliyet.

| Aday | İşlem | Gün | Kazanan | Ort. net | Ortanca | Eşit gün ort. | Hafta örneklemesi alt sınırları¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| H0 güçlü puan | 1.253 | 265 | %51,8 | +%0,73 | +%0,36 | +%0,56 | −%0,71 / −%0,96 |
| H1 dipten hacimli dönüş | 401 | 128 | %57,6 | +%1,62 | +%1,35 | +%0,32 | −%0,65 / −%1,24 |
| H2 doğrusal model | 61 | 45 | %39,3 | −%0,33 | −%1,11 | −%0,53 | −%2,03 / −%2,22 |
| H3 göreli toparlanma | 72 | 24 | %37,5 | −%1,72 | −%1,29 | −%1,45 | −%5,31 / −%4,18 |
| Her uygun anda gir | 8.310 | 638 | %44,1 | −%0,56 | −%1,15 | −%0,68 | −%1,44 / −%1,37 |
| USDT | — | — | — | %0 | — | %0 | — |

¹ Birinci değer işlem ağırlıklı, ikincisi eşit gün ağırlıklı ortalama için. UTC haftaları Pazartesi başlıyor. En iyi beş gün gün ortalamasına göre hesaplandı. Bunlar ortalama hakkındaki belirsizliği ölçer, tek işlemdeki kaybı sınırlamaz. İşlem başı net oranlar, aynı anda birden çok coin tutulabildiği için portföy büyümesi olarak yorumlanamaz.

**Kısa vadeli hiçbir aday kabul edilmedi.** H1 iki dönemde −%3,62 ve −%1,04 kaybetti. Günleri eşit ağırlıklandırınca H0'ın altında kaldı. H2 ve H3 eksi sonuç ve az örnek nedeniyle elendi. H0 ve H1 sadece kâğıt ölçümünde karşılaştırılacak. AL tavsiyesine otomatik dönüşüm yok. H1'in yüksek işlem ortalamasını gösterip belirsizliğini saklamak yanlış olur.

Arşiv güncel ağırlıklı ve işlemden kalkan coinlerle genişletilmiş sınırlı bir evrendir. Tarihsel ham bot kodları yeniden üretilmedi. Verideki eksik trend değerleri H2 için 0,5, hacim dönüşümü log(1+v) olarak kullanıldı. H2'nin saatteki en iyi adayı zaten açıksa sıradaki aday alınmaz. Arşivde stop anının açılışı bulunmadığından boşlukta dolum daha kötü olabilir. Sonu eksik işlemler ayrı sayıldı. Bu sınav, Telegram erişim zamanı veya gerçek emir gerçekleşmesi içermez.

## Tekrarlama

Python 3.12 ve NumPy sadece araştırma adımında gerekir. Arşivlerin SHA-256 özetleri kontrol edilir. Arşiv dalları üzerine yazıldığı için aynı girdileri saklamak gerekir. Yeni indirilmiş farklı bir dosya bu çalışmanın kopyası sayılmaz.

```sh
cd arastirma/radar
python kontrol.py
python gunluk.py /arsiv/gunluk_uzun.json.xz gunluk.json
python yeniden_oynat.py /arsiv/gunluk_uzun.json.xz --islemler islemler.csv
python dokum.py /arsiv/noktalar.json.xz /tmp/radar.npz
OPENBLAS_NUM_THREADS=1 python saatlik.py /tmp/radar.npz saatlik.json
```

Bağımsız denetim için canlı defteri 3.203 gün boyunca yalnız o tarihte kapanmış mumlarla yürüttük. İşlem sayıları, net ortalamalar, ortancalar, nihai değer ve zirveden düşüş araştırma motoruyla uyuştu. Bu bir uygulama kontrolüdür. Ayrı bir piyasa örneklemi sayılmaz.

Panel testinde Playwright ve Chromium yalnızca geliştirme makinesinde gerekir. Proje kökünde `python arastirma/radar/panel_kontrol.py --arsiv /arsiv/gunluk_uzun.json.xz` tarayıcının hesapladığı geçişleri ve bir sentlik giriş sınırını iki coin için her gün kontrol eder. `--arsiv` verilmezse ağ kesintisi, yedek kaynak, sahte veya eski veri, ücret, net hedef, 166 kapanış ve mobil yerleşim kontrolleri yine çalışır.

## İleri gözlem protokolü

Mevcut saatlik tarama içinde, kapalı son saat üzerinden her coine H0 ve H1 için ayrı bir kayıt defteri. Güncel eğitim dökümü 48 saatten eski, eksik ya da bozuksa yeni gözlem alınmaz. Denetçinin susturduğu görüşler, güncel tarama evreni ve ağ gecikmesi geçmişteki örneklerden farklı olabilir. Her giriş yalnız bir sonraki saat kapanışında, her çıkış 72 saat içinde ilk stop veya vade kapanışında işlenir. Stopun altında açılışta daha kötü fiyat kullanılır. Eksik yol sonradan tamamlanabiliyorsa yeniden denenir, aksi durumda eksik olarak yazılır. Açık pozisyonlar yeni eşiğe göre silinmez. H0 ve H1 aynı coin ve saatte ayrı sanal denemelerdir. Gerçek sermayeye toplanmaz.

90 tamamlanmış takvim günü ve her adayda en az 100 sonuçtan önce değerlendirme yok. Bundan sonra da eksik yollar ve birlikte hareket eden coinler hesaba katılarak gün ağırlıklı getiri ve H0 farkı incelenmeden kullanıcıya alım bildirimi verilmez. Geçmiş sınavı geçmeyen bir aday, ileri ölçüm başarılı olsa dahi yeni ön kayıt ve bağımsız sınav olmadan ana listeye eklenmez.

### İleri raporu okuma

İlk canlı örnekten önce seçilen hesap, `python arastirma/radar/ileri_rapor.py /arsiv/veri` ile aynı sürümdeki `hafiza.json` ve `ozet.json` üzerinden okunabilir. Program salt okunur. Son geçerli ortak saatten en az 73 saat önce oluşmuş sinyalleri kapsar. Böylece son üç gündeki erken stoplar, henüz kapanmamış işlemlerin önüne geçmez. Aynı sinyal iki kez sayılmışsa veya net tutar yanlışsa hesap durur. Kayıp fiyat yolları tam kayıp varsayımıyla ayrıca raporlanır ve sonuç yoruma kapatılır. Panelde ise bugüne kadar kapanmış tüm işlemlerin betimleyici istatistikleri yer alır.

İlk değerlendirme iki kola ortak 90 tam takvim günü ve her kolda 100 olgunlaşmış sonuç biriktikten sonra yapılır. Eksik taramalar için gözlenen saat sayısı ayrıca gösterilir. Her UTC giriş gününün ortalaması kendi kolunda eşit ağırlık alır. Haftalar iki kolda aynı çekilişlerle örneklenir. 10.000 tekrar, tohum 20261213 ve üç karşılaştırma için tek yönlü %5/3 alt sınırı kullanılır. H1 ile H0 farkı yüzde puandır. Farklı günlerde farklı coinlerin seçilmesi bu karşılaştırmanın bir sınırlamasıdır. Eşik geçilse bile yeni kullanıcı sinyali üretilmez. Aynı rapora tekrar tekrar bakarak başarılı bir tarih seçilmemelidir.
