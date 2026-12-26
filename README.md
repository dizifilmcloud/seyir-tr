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

1. **Seyir TR** deposunu aç. Önce açıklamasında **Görüntü doğrulandı** veya **Yedek kaynaktan görüntü geldi** yazan eklentilere bak. [Durum panelindeki eklenti tablosunda](KATALOG.md#eklentiler) bu kayıtların **Video** sütununda **Geçti** yazar.
2. İstediğin eklentilerin yanındaki indirme simgesine dokun. Ana sayfada kaynak adına dokunarak aralarında geçiş yap. Sık kullandığın kaynakları uzun basarak sabitleyebilirsin.
3. Yedek seçimi ve yeni sürümlerin cihazına ulaşması için eklentilerin otomatik güncellenmesini etkinleştir. Aynı kaynağı birden fazla depodan indirdiysen kopyaları kontrol et.

## Oynatma ve yedekler

GitHub Actions denetimleri Türkiye saatiyle **03.17, 09.17, 15.17 ve 21.17** için planlanır. Çalışma kuyruğunda gecikme olabilir. [Durum panelinde](KATALOG.md) denetim tarihine, seçilen kaynağa ve **Video** sütununa bak.

| Sonuç | Ne anlama gelir? |
|---|---|
| Görüntü geldi | Android oynatıcı, test edilen örnekten bir görüntü karesi aldı. |
| Yedek seçildi | Ana kaynaktan sonuç alınamadı. O turda görüntü veren, önceden eşleştirilmiş bir yedek seçildi. |
| Cihazında dene | İncelenen dizi yönlendirmesi tanımlı adresleri izliyor. Oynatma testinden olumlu sonuç alınamadı. |
| Tek hata | Örnek açılamadı. Denetleyici ikinci kontrolü bekliyor. |
| Önceki sürüm | Güncel ölçüm yetersiz kaldı. Önceki kayıt korunuyor. |
| Pasif | Kaynak depo paketi kapattı veya uygun yedek olmadan iki ayrı denetim başarısız oldu. |
| İncelemede | Paket bütünlüğü veya alan adı değişikliği kontrol gerektiriyor. |
| Koruma açık | Yeterli sonuç yok. Genel bir kesinti yüzünden toplu kapatma yapılmıyor. |

Yedek seçimi cihaz eklentileri güncellediğinde etkili olur. Oynatılan video başka siteye taşınmaz. Aynı başlıklı her film, bölüm veya maçın erişilebilirliği ve kesintisiz oynatılması garanti edilemez. Coğrafi kısıtlamalar ve ağ bağlantısı sonucu etkileyebilir.

## İsteğe bağlı topluluk listesi

**İnatBox · Kekik v30** ana listeden ayrı tutulur. Bu üçüncü taraf CloudStream eklentisinin resmîliği, kod güvenliği ve beIN Sports erişimi doğrulanmadı. Bu listede tek bir sürüm var. APK yüklenmez.

Topluluk listesini ayrıca görmek istiyorsan **Ayarlar → Eklentiler → Depo ekle** bölümünde bu adresi kullan.

```text
https://raw.githubusercontent.com/dizifilmcloud/seyir-tr/main/topluluk.json
```

Dosya bütünlüğü her turda kontrol edilir. Android denetim aracı bu eklentiyi çalıştırmaz. Aynı adlı eklentiyi başka bir depodan kurduysan kaynak bilgisini kontrol et. Canlı maçlar için paketinin desteklediği [beIN CONNECT](https://www.beinconnect.com.tr/) veya [TOD](https://www.todtv.com.tr/) hizmetini kullanabilirsin.

Üçüncü taraf eklentileri cihazında kod çalıştırır. Yalnızca güvendiğin eklentileri indir ve erişim hakkın olan içerikleri kullan.

[Kaynak seçimi ve denetim kapsamı](INCELEME.md) · [Bakım ve sorun giderme](BAKIM.md) · [Son ölçümler](durum.json)
