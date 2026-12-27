# Kaynaklar ve denetim kapsamı

**26 Aralık 2026** · Dört dağıtım kaynağında 76 ana ve 38 yedek kayıt incelendi. 111 paket dosya denetiminden geçti. Son Android ölçümlerini görmek için [durum panelini](KATALOG.md) aç.

| Kaynak | Dosya kontrolünü geçen | Ana | Yedek adayı | İncelenen dizin |
|---|---:|---:|---:|---|
| [MRC](https://github.com/lepotane/MRC-builds) | 60 | 60 | 0 | [a0dd9211](https://raw.githubusercontent.com/lepotane/MRC-builds/a0dd9211b3cd5dabac877e30f957e927402233be/plugins.json) |
| [BTVault](https://github.com/baristomruk-max/BTVault) | 28 | 8 | 20 | [a449173b](https://raw.githubusercontent.com/baristomruk-max/BTVault/a449173bf36ebeb6bc8f755e19bc472ee733a00e/plugins.json) |
| [Kekik](https://github.com/feroxx/Kekik-cloudstream) | 17 | 2 | 15 | [1b6cf665](https://raw.githubusercontent.com/feroxx/Kekik-cloudstream/1b6cf665e8a03c4c7ee0a8d90afa4e231cba52fe/plugins.json) |
| [UlgenCS3](https://gitlab.com/ulgenzade/ulgencs3) | 6 | 3 | 3 | [79bb39f5](https://gitlab.com/ulgenzade/ulgencs3/-/raw/79bb39f54d7e14f112610b7e7420fac91e77d6d8/plugins.json) |

SineWix, TRasyalog ve Taraftarium24 ana kaynakları MRC’de `status=0` olarak göründü. İlk ikisi için Kekik’te birer yedek adayı var. Taraftarium24 için bu sürümde bir yedek yok. [Kraptor](https://github.com/Kraptor123/cs-kraptor) arşivlendiği için otomatik güncelleme kaynakları arasına alınmadı.

## Kimlik ve güvenlik

İnat TV’nin verdiği Android uygulama bilgileri, üçüncü taraf CloudStream eklentisinin yayıncısını doğrulamıyor. Ana depoda bu paketler yok. Ayrı topluluk listesi yalnızca [Kekik v30 kaynak kaydına](https://github.com/feroxx/Kekik-cloudstream/blob/9d8c6bb20d932f17b0b866582557a2d225fca34a/InatBox/build.gradle.kts) karşılık gelen sabit [dağıtım sürümünü](https://github.com/feroxx/Kekik-cloudstream/commit/6179e143967d48885b38ec158f8d58381b48b900) içerir. Dosya 36.900 bayt. SHA-256 özeti `006c7b68f7deb24c5356c753429c20607896f78009a8edbf27a46bd6ff0651fb`. İndirme ve arşiv kontrolleri kod güvenliği, resmîlik ya da oynatma güvencesi sağlamaz. Bu paket Android testine alınmaz. İnat TV APK’sı indirilmez.

Eklenti adresi izinli depo ve sabit commit üzerinden kurulur. Dosya boyutu, arşiv içeriği, DEX başlığı, eklenti adı, sürüm ve SHA-256 kontrol edilir. UlgenCS3 listesindeki paketler kaynak özeti sağlamadığından bunlar için yerel özet hesaplanır. Önceden saklanan sürüm ve özetle kıyaslama yapılır. Bu denetimler üçüncü taraf geliştiricinin kimliğini, her sitenin gerçekliğini veya kodun güvenliğini tek başına kanıtlamaz.

## Dizi kaynakları

27 Aralık 2026 güncellemesiyle 18 yedek daha tanımlandı. Ana ve yedek dağıtımlar aynı siteyi kullanabilir. Yedek bir hizmetin farklı sürümüdür ve site kesintisinde erişim sağlayamayabilir. Dizi kayıtlarında ilk bölüm listesi boşsa üç kategoriye kadar bakılır. Uygun içerik için arama denenir ve bölüm verisi aranır. Film sonucuyla dizi doğrulanmaz.

## Android denetimi

1. [CloudStream v4.9.1](https://github.com/recloudstream/cloudstream/releases/tag/v4.9.1) ve derleme bağımlılığı sabit özetlerle doğrulanır. Denetleyici sadece geçici Android ortamına eklenir. Katalogda yer almaz.
2. Sağlayıcının ana sayfası ve eklentinin döndürdüğü sayfa sonuçları kontrol edilir. Örneğin başlığıyla arama denenir. Sonuç yoksa ana sayfadaki örnek de kullanılabilir. Filmlerde içerik, dizilerde bir bölüm açılır. Canlı spor ve belirlenen canlı TV sağlayıcılarında canlı türü aranır.
3. Bir kaynakta en fazla iki içerik ve toplam iki video bağlantısı denenir. Desteklenen HTTPS video ve HLS akışlarıyla sınırlıdır. Dizi örneğinde Android oynatıcıdan sonuç gelmezse uygulamanın içindeki Media3 oynatıcı da aynı bağlantıyı dener. Media3 için yalnızca ilk video karesi bildirimi başarı sayılır. DRM korumalı yayınlar denenmez. Android oynatıcı [ilk görüntü karesini](https://developer.android.com/reference/android/media/MediaPlayer#MEDIA_INFO_VIDEO_RENDERING_START) bildirdiğinde oynatma durdurulur.
4. Rapor yalnızca kaynak bilgilerini, paket özetlerini, alan adlarını, durum kodlarını ve sayaçları kullanır. Video, çerez veya doğrudan medya bağlantısı kataloğa kaydedilmez.
5. İkinci makine adayları yeniden denetler ve seçimi yayımlar. CloudStream’in [güncelleme kuralları](https://github.com/recloudstream/cloudstream/blob/v4.9.1/app/src/main/java/com/lagradost/cloudstream3/plugins/PluginManager.kt) geçerlidir.

## Yayımdan önceki yerel deneme

- Android 9 emülatöründe CloudStream içinden çalışan test aracı, bu deneme için üretilen sessiz yerel videonun ilk karesini algıladı. Bu sonuç dış yayın sayısına eklenmedi.
- ATV, DMAX, Kanal D, Show TV, Star TV, TLC ve TV8 eklentilerinden sonuç geldi. Yedi sağlayıcıda da örnek içerik bulunamadı. Video denemesi başlamadı. Ana sayfaların ayrıca tarayıcı dışından yapılan HTTPS kontrolleri 200 yanıtı verdi. Bu yanıt içerik aramasının veya yayının çalıştığını kanıtlamaz.
- Genel koruma devrede kaldı, bu yedi ölçüm nedeniyle eklenti kapatılmadı. Diğer 104 etkin aday için bu yerel turda Android oynatma ölçümü bulunmuyor. Dosya kontrolleri hem ana hem yedek adayları kapsıyor.

GitHub’daki denetimler ayrı bir Android cihazında çalışır. Güncel sonuçlar için [durum panelini](KATALOG.md) ve [GitHub Actions kayıtlarını](https://github.com/dizifilmcloud/seyir-tr/actions/workflows/guncelle.yml) aç.
