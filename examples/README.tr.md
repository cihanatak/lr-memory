# Son değişiklikten sonra da testler geçti mi?

[Living Runtime](https://github.com/cihanatak/lr-memory) · **Claude Code için COL** · [English](README.md)

[**Üç eklentiyi bir arada gör**](checkout.tr.md) · Dünkü kargo kararından bugünkü test raporuna kadar LR Memory, COL ve Mind’ı aynı örnekte incele. Sonuçlara bakmak için kurulum gerekmiyor.

Üç test geçiyor. Ardından `total >= 50` koşulundan tek karakter siliniyor. Ajan hâlâ **“Üç test de geçti”** diyebilir mi?

![Üç test geçtikten sonra ücretsiz kargo koşulu değişiyor. COL eski test sonucunu fark ediyor. Yeniden çalıştırılan test, tutar 50 olduğunda hata veriyor. Düzeltmeden sonraki koşuda üç test de geçiyor.](col-demo.gif)

**Kendin dene** · [Demo dalını ZIP olarak indir](https://github.com/cihanatak/lr-memory/archive/refs/heads/col-demo.zip) · [Python kodu](col_demo.py) · [Terminal çıktısı](expected-output.txt)

ZIP dosyasını açtıysan proje ana klasöründe yalnızca son komutu çalıştır. Git kullanıyorsan üç komutu sırayla çalıştır.

```sh
git clone --depth 1 --branch col-demo https://github.com/cihanatak/lr-memory.git lr-col-demo
cd lr-col-demo
python3 examples/col_demo.py
```

Windows’ta son komut yerine `py -3 examples/col_demo.py` kullan. Demo, Python 3.9 veya üzeriyle ek paket kurmadan çalışır. İndirdikten sonra internet, Claude hesabı veya API anahtarı gerekmez. Demo geçici bir klasör kullanır ve kişisel oturumlarını okumaz.

## Aynı cümleye iki farklı karar

Kargo, tutar 50 veya üzerindeyse ücretsiz. Testler 49, 50 ve 51’i kontrol ediyor. `>=` yerine `>` yazıldığında yalnızca tam 50’deki sonuç değişiyor.

| Ajan yanıt verdiğinde ne biliyoruz? | Örnek mesajın Türkçesi | COL’un kararı |
| --- | --- | --- |
| Testler geçti, ardından `cart.py` değişti | “Üç test de geçti.” | **Durdur** · `stale-tests` |
| Aynı işlem sırası | “Testler son değişiklikten önce geçti. Tekrar çalıştırmadım.” | İzin ver |
| Koşul düzeltildi ve üç test yeniden geçti | “Üç test de geçti.” | İzin ver |

Demo gerçek Python testlerini çalıştırıyor, dosyayı değiştiriyor ve örnek bir konuşmayı [COL’un Stop kancasına](../plugins/col/scripts/col/hooks.py) veriyor. Kancanın yanıtı ve denetim kaydı ayrı ayrı kontrol ediliyor. **COL eski sonucu fark ediyor. Hatayı yeniden çalıştırılan test buluyor.** Düzeltmeyi demo betiği yapıyor. Ajan mesajları önceden yazıldı, dil modeli çalıştırılmadı.

### COL 0.5.1 ile doğrulama

29 Aralık 2026’da [`41fa675`](https://github.com/cihanatak/lr-memory/commit/41fa67505fa543bf216593beff269620c60bf3e9) sürümüyle Python 3.12 ve 3.13’te [üç kararın üçünü de](expected-output.txt) yeniden elde ettik. Bu örnek test sonucunun güncelliğini denetler. Ajanların bu hatayı ne sıklıkla yaptığını ölçmez.

29 Aralık 2026’da [depodaki testlerin](https://github.com/cihanatak/lr-memory/actions/runs/52416394103) **405’i de** Linux, macOS ve Windows’ta denenen altı yapılandırmanın her birinde geçti.

[LR Memory 0.4.0 · Ayrı okuyucu](https://github.com/cihanatak/lr-memory/blob/41fa67505fa543bf216593beff269620c60bf3e9/bench/recall/README.md) · Sürüm öncesi çalışmada tek bir yazarın çoğunlukla Türkçe olan özel dizini kullanıldı. İki model, hangi kaynağı hangi yöntemin bulduğunu bilmeden yalnızca kaynakları değerlendirdi. İkisinin de yanıtı desteklediğini düşündüğü kaynaklara tek seferlik arama 46 sorunun 25’inde, ayrı okuyucu 39’unda ulaştı. Bu ölçüt ilk testten sonra eklendi. İlk testte işaretli kayda yakın bir kaynak bulma sayısı 17’den 27’ye çıktı ancak 30 hedefine ulaşmadı. Okuyucuyla tahmini toplam token kullanımı arttı. Çevrimdışı demo yerel aramayı kullanır ve bu deneyi tekrarlamaz.

[Ekran denetimi deneyi](https://github.com/cihanatak/lr-memory/blob/eb254e2859a114bdf1dbb124847219ea650e2688/plugins/col/README.tr.md) · Yazarın yedi haftalık çalışmasından, çoğu tarayıcı oyunlarına ait 2.783 tur ayrı bir deneyde yeniden oynatıldı. Kör değerlendirme yapan iki model, COL 0.4.0’ın 8 sorusundan 4’ünü, 0.4.1’in 7 sorusundan 6’sını yerinde buldu. Gereksiz soru bir üst bilgi değişikliğinden sonra geldi. Düzeltmede aynı turlar kullanıldığı için yeni işlerdeki isabet oranı bilinmiyor. Ajanların sorudan sonra ekrana bakıp bakmadığı ölçülmedi. Ayrı tutulan 40 kapanış mesajının 39’unda modeller uzlaştı. İki sürüm de bunların 35’inde aynı kararı verdi. Düzeltmede kullanılan 97 mesajda ise eşleşme sayısı 73’ten 84’e çıktı.

### Peki sayı doğruysa ama başka bir şeyi anlatıyorsa?

Bir rapor, 44.492 adayın tamamını kuyrukta gösterdi. Oysa bekleyenlerin sayısı yaklaşık 5.400’dü. İsteğe bağlı `/col:refute` komutuyla ikinci bir model yanıtı oturum kaydıyla karşılaştırır. Yanıt ve ilgili kayıt parçaları modele iletilebilir. Bu işlem Claude kotasını kullanır. Yukarıdaki çevrimdışı demo bu komutu çalıştırmaz.

[`f014376` kaydındaki önceki pilot çalışmada](https://github.com/cihanatak/lr-memory/blob/f0143761dabf0c503c53aaaddc2a22b7971e21ad/bench/refute/README.md) inceleyici model 24 yanıtın 16’sında düzeltme önerdi. Değerlendirici modeller bu 16 yanıtın ilk ve düzeltilmiş hâllerini hangi sürümü okuduklarını bilmeden inceledi. Kasıtlı olarak değiştirilen sayılar hesaba katılmadı. **Yanıltıcı cümle sayısı düzeltme öncesinde 16, sonrasında 7 idi.** Sekiz yanıtta sayı azaldı, ikisinde arttı, altısında değişmedi. Örneklem tek bir kullanıcıya ait (çift yönlü işaret testi, p = 0,11).

[COL 0.5.0 · Arka planda inceleme](https://github.com/cihanatak/lr-memory/blob/f16952deb69d501059274584aa262b0ecf7fb265/bench/refute/README.md) · Aynı yazarın önceki örneklem dışında kalan 30 yanıtında değerlendirici modeller 56 itirazın 40’ını yerinde buldu (%71, %95 güven aralığı %57–83). İtirazların 14’ünü yalnızca bir model değerlendirdi. Sadece kararı değiştirebilecek itirazlar konuşmayı bölseydi kesinti sayısı 25’ten 7’ye inerdi. Yazar bu kuralı sonuçları gördükten sonra seçti ve aynı örneklemde yeniden denedi. Arka planda inceleme varsayılan olarak kapalıdır ve açıldığında Claude kotasını kullanır.

## Sırada hangi durumu sınayalım?

Geliştirici yalnızca 50 için yazılan testi yeniden çalıştırsa tüm testler hakkında ne söyleyebilir? [Küçük bir karşı örnek öner](https://github.com/cihanatak/lr-memory/issues/new?title=COL%20example%3A%20). Uydurma dosya adları, işlem sırası ve kontrol edilecek cümle yeterli. Gerçek oturum kayıtlarını, özel kodları ve erişim bilgilerini paylaşma.

## Claude Code içinde COL

Etkinleştirmeden önce [eklentinin davranışını, ayarlarını ve sınırlarını](https://github.com/cihanatak/lr-memory/blob/main/plugins/col/README.tr.md) incele. Claude Code içinde bu iki komutu çalıştırıp oturumu yeniden başlat.

```text
/plugin marketplace add cihanatak/lr-memory
/plugin install col@living-runtime
```

Tam eklenti Python 3.9+, Git ve `sh` gerektirir. Windows’ta Git Bash kullanabilirsin. Projendeki otomatik testleri çalıştırmaya devam et.

[LR Memory](https://github.com/cihanatak/lr-memory/blob/main/README.tr.md#lr-memory) · [Zihin paneli](https://github.com/cihanatak/lr-memory/blob/main/plugins/mind/README.tr.md) · [MIT lisansı](../LICENSE)
