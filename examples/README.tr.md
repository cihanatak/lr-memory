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

Bu örnek COL 0.2.4 ile tek bir durumu gösteriyor. Ajanların bu hatayı ne sıklıkla yaptığını veya testlerin tüm gereksinimleri kapsadığını ölçmüyor.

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
