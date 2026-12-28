# Bakım ve hata ayıklama

## Sonucu oku

[Durum paneli](KATALOG.md) hem eklenti başına seçilen kaynağı hem her adayın ayrı ölçümünü listeler. [durum.json](durum.json) aynı çalışmanın sayısal çıktısıdır. [kayit.json](kayit.json) bir sonraki çalışmada kullanılan kalıcı kayıttır. Önceki sürüm, alan adı, hata sayısı ve seçili kaynak burada korunur. Bu dosyaları gereksiz yere silme.

| Durum | Ne oldu? |
|---|---|
| Görüntü geldi | Android oynatıcı o turda bir örnekten ilk kareyi aldı. |
| Yedek seçildi | Ana aday görüntü vermedi. İzinli bir yedek bu turdaki testten geçti. |
| Gizli | Görüntü doğrulanamadı. Yükleme listesine eklenmez ve sonraki turda yeniden sınanır. |
| Son ölçüm korundu | Genel kesintide aynı dosyaya ait en çok 12 saatlik doğrulama kullanıldı. |
| Pasif | Kaynak depoda kapalı veya hata eşiği aşıldı. Yeniden test edilir. |
| İncelemede | Paket bütünlüğü veya alan adı kontrolü geçilemedi. |

Kırmızı bir Actions çalışmasında **denetim** ve **yayin** adımlarını ayrı incele. Test cihazı açılamazsa yayın adımı yine mevcut kataloğu korumaya ve durumu işaretlemeye çalışır. Geçerli bir dağıtım kaynağı kalmazsa önceki dosyalar değişmez. Rapor tarihi bu yüzden önemlidir.

## Kurallar

- `ayarlar.json` dosyasında ana eklentiler seçilir. `esleme.json` içindeki `yedekler` yalnızca aynı eklenti adının farklı dağıtımlarını eşler. İsim karşılaştırmasında harf büyüklüğü ve sondaki `Provider` eki dikkate alınmaz. Yeni bulunan adaylar `durum.json` içinde gösterilebilir, otomatik kurulmaz.
- Bir yedek ancak güncel paket özetiyle eşleşen, o çalışmaya ait bir ilk kare sonucu varsa seçilir. Ana eklenti tekrar görüntü verirse ona dönülür. Hiçbir yedek görüntü vermezse eklenti indirme listesinden kalkar. Denetim listesinde kalır.
- `pasif_esigi` varsayılan olarak 2. Aynı çalışmanın tekrarı iki hata sayılmaz. Ölçümler arasında en az dört saat aranır. On dört saatten uzun boşlukta yeni hata dizisi başlar. Yeni başarı sayacı sıfırlar. Eksik rapor, kaynak deposuna geçici erişim hatası veya desteklenmeyen video tek başına kapatma nedeni olmaz.
- Yeterli sonuç yoksa veya geniş listede hiçbir görüntü alınamazsa toplu kapatma önlenir. Ana depo kapatması, bozuk paket ve alan adı kuralları yine uygulanır. Ölçüm alınamayan bir paket ancak aynı kimlik ve dosya özeti için en çok 12 saatlik başarılı kayıt varsa korunur. Yeni video hatası doğrulanmış kayıt korunmaz.
- Kullanımdaki eklentinin yerine başka geliştiricinin paketi seçildiğinde ana `internalName` korunur. Yeni sürüm numarası önceki en yüksek numarayı aşmıyorsa CloudStream 4.9.1’in `-1` güncelleme değeri kullanılır. Bu durumda uygulama aynı paketi açılışlarda tekrar indirebilir. Asıl paket sürümü panelde yer alır.
- `plugins.json` yalnızca `status=1` kayıtlarını içerir. İlk başarısız veya belirsiz turdan sonra yedeği olmayan eklenti indirme ekranından gizlenir. Pasif eşiği yalnızca izleme durumunu belirler. Kullanıcının cihazına önceden indirdiği dosya silinmez.
- Bir dizi sitesinin aramaya boş yanıt vermesi tek başına video hatası sayılmaz. İki ayrı oynatma hatası ve alan adı dışına yönlendirme kuralları korunur.
- Kaynağın dal bilgisi geçici olarak alınamazsa güncel eklenti listesi son doğrulanmış sürümün listesiyle bayt bayt karşılaştırılır. Listeler aynıysa dosyalar sabit sürümden alınarak yeniden denetlenir. Listeler farklıysa kaynak bir sonraki çalışmaya bırakılır. Kaldırılan dal için bu yöntem kullanılmaz.
- Planlanan adayların yarısından azı için Android sonucu gelirse genel koruma devreye girer. Hangi depodan kaç paketin teste girdiğini Actions kaydında görebilirsin. İlk adreste alınan 403 veya 429 yanıtı, yeni bir adrese geçildiğini göstermez. O turda bu adresten yeni ölçüm alınmaz.
- En fazla 20 paketin aktarımı geçici olarak aksarsa denetleyici sekiz saniye sonra bu dosyaları iki paralel bağlantıyla tekrar ister. Aynı sabit sürüm ve özetler kullanılır. Alan adı sorunu, bozuk arşiv veya değişen dosya özeti bu yolla geçerli sayılmaz.

## Alan adı değişikliği

Sağlayıcının açıkladığı ana adres ve ana sayfadaki ilk HTTP yönlendirmesi kontrol edilir. Şema HTTPS olmalı. İlk başarılı örnekte görülen alan adı sonraki tur için kaydedilir. Kimlik doğrulaması gerektiren bir hizmette ilk görülen adres bağımsız bir kimlik kanıtı sayılmaz. Paketin kendi içindeki bütün ağ istekleri bu yöntemle denetlenemez.

Yeni adrese otomatik güvenilmez. `durum.json` içindeki `pin`, `host`, `gecis` ve `redirect` alanlarını karşılaştır. Doğrulanmış bir ana alan değiştiyse, doğrudan o alanı kullanan eklentiler için `esleme.json` içindeki `onayli_alanlar` nesnesinde karşılık gelen aday kimliğiyle yeni alan adını belirt.

Dizi sitelerinde alan geçişleri her aday için `dizi_gecisleri` içinde sıralanır. Yalnızca listelenmiş HTTPS adresleri, kök dizin ve ileri yöndeki geçişler kabul edilir. Tanınmayan alan, beklenmedik dosya veya geriye yönlendirme incelemeye alınır. Son sayfadaki başlık ve dizi ibareleri kontrol edilir. Onaylı geçiş sonrasında HTTP 403 veya 429 alınırsa sonuç `limited` olur. Bu durumda site içeriği doğrulanamaz. Bu yanıtın kendisi indirme listesine alınmak için yeterli değildir. Android denetimi ayrıca video karesi almalıdır. Alınan yanıt tek başına sitenin güvenilirliğini kanıtlamaz.

Ayrı topluluk listesindeki tek paket `topluluk-eklentileri.json` içinde tutulur. Her yayında aynı dosyanın sürümü, arşivi, boyutu ve SHA-256 özeti kontrol edilir. Dosyanın kaldırıldığı veya değiştirildiği saptanırsa pasifleştirilir. Geçici ağ hatasında son durum korunur. Bu paket kendiliğinden başka bir sürümle değiştirilmez ve emülatöre yüklenmez.

## İş akışı

- Genel kullanıma açık depoda **Actions → Seyir TR → Run workflow** ile başlat. GitHub yoğunluğu işleri geciktirebilir. Herkese açık depoda 60 gün faaliyet olmazsa zamanlama devre dışı kalabilir. [GitHub zamanlama belgeleri](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
- `denetim` geçici bir GitHub makinesinde, depoya salt okuma yetkisiyle çalışır. Kontrol aracı, sürümü sabitlenen CloudStream’in yerel eklenti arayüzünü kullanır. Ana ve yedek eklentiler ayrı turlarda çalıştırılır. Denetim için kendi telefonunu bağlama. Kimlik bilgisi veya kişisel API anahtarı ekleme.
- Ayrı `yayin` makinesi yalnızca JSON sonuçlarını alır. Paketleri yeniden indirip doğrular. İlk ve ikinci aşama arasında paket değişirse eski ölçüm yeni dosyaya uygulanmaz. Bu makine eklentileri çalıştırmaz. `GITHUB_TOKEN` ile yalnızca ilgili depoya yazar. Yayımlama başarısızsa **Settings → Actions → General**, kurum izinleri ve dal korumasını kontrol et.
- Sürüm sabitleri ve dosya özetleri `android/build.sh` içindedir. CloudStream veya Kotlin sürümünü değiştirdiğinde kaynağı doğrula ve API uyumluluğunu tekrar test et. Android çözümleyici hatası, sağlayıcının her cihazda bozuk olduğu anlamına gelmez.
- Yerel kural testleri için proje kökünde `python3 -m unittest discover -s testler -v` çalıştır. Python 3.10 ve üzeri gerekir. `python3 -I guncelle.py hazirla` işlemi ağdan dosyaları doğrulayıp geçici `.seyir/` dizinine yazar. Bu dizini GitHub’a yükleme.
- `KATALOG.md`, `plugins.json`, `durum.json` ve `kayit.json` her tur yenilenir. Aynı dalda başka bir değişiklik olursa zorla yazılmaz. Başarısız güncellemeyi en son sürümden yeniden başlat.

Bir maç oynanmıyorken kanal örneği bulunamaması, bölge kısıtı, giriş ekranı ve Android medya uyumsuzluğu farklı sonuçlar üretebilir. Durum paneli ev internetinde yaşanabilecek kesintileri önceden tespit edemez.

## Film ve dizi denemelerinin kapsamı

Android oynatıcısı başarısız olursa isteğe bağlı videolar için CloudStream’in Media3 oynatıcısı da denenir. Bir bölümün süreli bağlantısı veya tek bir sunucunun kesintisi bütün dizileri etkilemeyebilir. Denetleyici her altı saatlik dönemde örneklerin sırasını değiştirir. Uygun olduğunda iki farklı dizinin bölümlerini dener. Bir testte en fazla iki video bağlantısı denenir. Bir başlığın oynatılması tüm arşiv için garanti sağlamaz.

Sadece alan adı geçişlerini görmek için [Dizi adreslerini incele](https://github.com/dizifilmcloud/seyir-tr/actions/workflows/adres.yml) sayfasında **Run workflow** seçeneğini kullan. Bu incelemenin depoya yazma izni yoktur.
