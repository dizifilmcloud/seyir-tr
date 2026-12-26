# Seyir TR · CloudStream

Film, dizi, canlı TV ve spor eklentilerini tek depoda toplayan kişisel GitHub projesi. [Durum panelini aç](KATALOG.md) · [Kaynak seçimi](INCELEME.md) · [Bakım ve sorun giderme](BAKIM.md)

| Başlangıç seçkisi | Sayı |
|---|---:|
| Dosyası doğrulanan ana eklenti | 73 |
| Aynı ad için seçilen yedek aday | 38 |
| Kaynak deposunda pasif ana eklenti | 3 |

Bu sayılar 26 Aralık 2026 tarihindeki dosya denetimini gösterir. Gerçek oynatma sonucuna **KATALOG.md → İlk kare geldi** sütunundan bak. Kurulumdan sonra panelin en üstünde kendi `repo.json` adresin görünür.

**İnatBox ve İnatBox BC’yi daha önce kurduysan CloudStream’den ayrıca kaldır.** Bu sürüm İnat Box veya İnat TV adıyla bir paket ya da APK bağlantısı sunmaz. Depodan bir kaydın çıkarılması cihazındaki eski dosyayı silmez.

## Mevcut kurulumu güncelle

1. `SeyirTR-Kurulum.html` dosyasını tarayıcıda aç. Önceki Seyir TR GitHub bağlantını ilk kutuya yapıştır.
2. **Kodu kopyala → Mevcut dosyayı güncelle** yolunu izle. `.github/workflows/guncelle.yml` içindeki eski kodun tamamını değiştir ve varsayılan dalda **Commit changes** ile kaydet. Bu yöntem sürüm 1’den 2’ye geçişte eski betik, Android aracı, testler ve proje rehberlerini kurar. Kendi kod düzenlemelerin varsa önce yedekle.
3. **Actions → Seyir TR** çalışmasının bitmesini bekle. Aynı depo adresini kullanmaya devam edebilirsin. Otomatik eklenti güncellemelerini etkinleştir ve CloudStream’i yeniden başlat. Başka bir depodan kurulmuş kopya aynı güncellemeyi almayabilir.

## İlk kurulum

**Kolay yol** için `SeyirTR-Kurulum.html` dosyasındaki üç adımı izle. Yeni ve bu işe ayrılmış bir **Public** depo kullan. HTML, kurulum kodunu ve adresi yerel olarak hazırlar. Şifre ya da erişim anahtarı istemez. GitHub'a bağlanıp kendiliğinden yayın yapmaz.

**ZIP ile kurmak için** aşağıdaki adımları uygula. İki yöntemden birini seçmen yeterli.

1. ZIP’i çıkar. [Yeni GitHub deposu](https://github.com/new) oluştur. Önerilen ad `seyir-tr`. Herkese açık depo seç. Projenin README dosyası zaten var.
2. ZIP’in **içindekileri** deponun köküne yükle. `guncelle.py`, `esleme.json`, `ayarlar.json`, `android/` ve `testler/` görünmeli. Tarayıcı gizli klasörü atladıysa **Add file → Create new file** yoluyla `.github/workflows/guncelle.yml` oluşturup paket içindeki aynı dosyayı yapıştır. ZIP’teki kısa YAML yanında kaynak dosyalarını gerektirir.
3. **Actions → Seyir TR** bölümüne git. Gerekirse **Run workflow** ile varsayılan dalda başlat. İlk kontrol emülatör hazırlığı ve video denemeleri nedeniyle zaman alabilir.
4. **Code → KATALOG.md** içinde **CloudStream depo adresi** bağlantısını kopyala. GitHub Pages gerekmez. ZIP’teki ilk tablo yerel bir başlangıç kaydıdır. Kişisel `repo.json` adresi ilk çalışmada üretilir.
5. CloudStream’de **Ayarlar → Eklentiler → Depo ekle** bölümüne adresi yapıştır. Yalnızca güvendiğin eklentileri indir. Ana sayfada kaynak adına dokunarak kaynak değiştir. Sık kullandığın kaynakları uzun basarak sabitleyebilirsin.

## Otomatik kontrol nasıl işler?

GitHub Actions, varsayılan dalda Türkiye saatiyle **03.17, 09.17, 15.17 ve 21.17** için planlanmıştır. Kuyruklar gecikebilir. Eklentiler her turda site erişimi, arama, örnek içerik ve oynatma aşamalarından geçer. Durum panelindeki **Video** alanında **Geçti** yazması için Android oynatıcısının ilk görüntü karesini bildirmesi gerekir.

- Ana kaynak görüntü verirse öncelik onundur. Aksi halde yalnızca o turda görüntü veren, önceden eşleştirilmiş yedek seçilebilir. Yedek, farklı bir geliştiricinin aynı adla sunduğu eklentidir. İki kataloğun birebir eşleşmesi garanti edilmez.
- Uygun yedek yoksa iki ayrı başarısız kontrolün ardından kaynak pasif olur. Bir sonraki başarılı denemede geri açılır. Kaynak depo bir paketi kapatırsa ya da alan adı şüpheli görünürse bekleme uygulanmaz.
- Genel test arızasında mevcut liste korunur. Sonucun neden eksik olduğunu **KATALOG.md** ve **Actions** içinde görebilirsin.
- Değişiklikler CloudStream eklenti güncellemelerini aldığında etkili olur. O anda izlediğin video kesilirse oturumun otomatik olarak başka siteye aktarılmaz.
- Test bir örneğin açılabildiğini gösterir. Belirli bir maç, film, bölüm veya ev bağlantısı için kesintisiz oynatma garantisi vermez. Üyelik, bölge, kullanılan ağ ve oynatıcı desteği sonucu etkileyebilir.

Üçüncü taraf paketler cihazında kod çalıştırır. Paket bütünlüğü denetimi güvenlik denetiminin yerini tutmaz. Yalnızca erişim hakkın olan içerikleri kullan. Proje medya dosyası, yayın URL’si veya kurulum APK’sı dağıtmaz.
