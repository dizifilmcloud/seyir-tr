# Seyir TR

Türkçe film, dizi, canlı TV ve spor eklentilerini tek CloudStream deposunda topla. [Yayın durumunu kontrol et](KATALOG.md) · [Son otomatik denetimler](https://github.com/dizifilmcloud/seyir-tr/actions/workflows/guncelle.yml)

## CloudStream’e ekle

Aşağıdaki satırı kopyala. Uygulamada **Ayarlar → Eklentiler → Depo ekle** bölümünü açıp adresi yapıştır. Ad alanı görünürse **Seyir TR** yaz.

```text
https://raw.githubusercontent.com/dizifilmcloud/seyir-tr/main/repo.json
```

[Depo dosyasını aç](https://raw.githubusercontent.com/dizifilmcloud/seyir-tr/main/repo.json) · [Eklenti listesi](https://raw.githubusercontent.com/dizifilmcloud/seyir-tr/main/plugins.json)

<details>
<summary>Başka bir cihazdan QR kodla kopyala</summary>

<img src="./seyir-tr-qr.png" alt="Seyir TR depo adresi için QR kodu" width="220" height="220">

QR kod aynı HTTPS adresini içerir. Tarayıcıda metin açılırsa adresini kopyalayıp CloudStream’e yapıştır.

</details>

1. Depoyu daha önce eklediysen **Ayarlar → Güncellemeler ve Yedekleme → Eklentileri Güncelle** yolunu kullan. Otomatik eklenti güncellemelerini de açabilirsin.
2. **Ayarlar → Eklentiler → Seyir TR** listesini aç. İstediğin eklentinin yanındaki indirme simgesine dokun. Ana sayfada kaynak adına dokunarak geçiş yapabilirsin.
3. **Full HD Film İzle (FullHDFilm)**, **Full HD Film İzlesene** ve **HD Film İzle** ayrı eklentilerdir. DiziBox dahil her kaynak ancak bir örnek oynatabildiğinde indirme listesine girer. Aynı sitenin farklı sürümleri tek satırda gösterilir.

Listeyi yenilemek önceden indirdiğin dosyaları kaldırmaz. Başka depoların listeleri ve cihazındaki eski eklentiler ayrıca görünebilir.

## Yalnızca görüntü alınan eklentiler

[Canlı durum paneli](KATALOG.md#eklentiler) önce indirilebilir eklentileri gösterir. Çalışmayan, doğrulama bekleyen veya pasif paketler yalnızca [inceleme tablosunda](KATALOG.md#indirme-listesinden-gizlenenler) görünür. Başarılı bir testten sonra uygun olanlar otomatik olarak geri gelir.

GitHub Actions denetimleri Türkiye saatiyle **03.17, 09.17, 15.17 ve 21.17** için planlanır. GitHub kuyruğunda gecikme olabilir. Her denetimde ana sürüm ve yedekler ayrı ayrı sınanır. Android'de ilk video karesi gelirse o örnek başarılı sayılır. İndirme listesindeki her film ve bölümün her bağlantıda çalışması garanti edilemez.

Ana sürüm görüntü vermezse aynı sitenin o turda başarılı olan yedeği seçilir. Seçim eklenti güncellemesiyle cihaza ulaşır. Genel bir test kesintisinde yalnızca aynı dosyaya ait son 12 saatlik başarılı ölçüm, yeni sonuç yoksa geçici olarak korunabilir. Bu kayıtlar panelde ayrıca belirtilir.

## İsteğe bağlı topluluk listesi

**İnatBox · Kekik v30** ana listeden ayrı tutulur. Bu üçüncü taraf CloudStream eklentisinin resmîliği, kod güvenliği ve beIN Sports erişimi doğrulanmadı. Bu listede tek bir sürüm var. APK yüklenmez.

Topluluk listesini ayrıca görmek istiyorsan **Ayarlar → Eklentiler → Depo ekle** bölümünde bu adresi kullan.

```text
https://raw.githubusercontent.com/dizifilmcloud/seyir-tr/main/topluluk.json
```

Dosya bütünlüğü her turda kontrol edilir. Android denetim aracı bu eklentiyi çalıştırmaz. Aynı adlı eklentiyi başka bir depodan kurduysan kaynak bilgisini kontrol et. Canlı maçlar için paketinin desteklediği [beIN CONNECT](https://www.beinconnect.com.tr/) veya [TOD](https://www.todtv.com.tr/) hizmetini kullanabilirsin.

Üçüncü taraf eklentileri cihazında kod çalıştırır. Yalnızca güvendiğin eklentileri indir ve erişim hakkın olan içerikleri kullan.

[Kaynak seçimi ve denetim kapsamı](INCELEME.md) · [Bakım ve sorun giderme](BAKIM.md) · [Son ölçümler](durum.json)
