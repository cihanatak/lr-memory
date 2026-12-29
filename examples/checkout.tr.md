[Living Runtime](https://github.com/cihanatak/lr-memory) · [English](checkout.md) · [Terminal çıktısı](living-runtime-output.txt)

# Bu değişikliği yayına alır mıydın?

![cart.py dosyasında total >= 50 koşulu total > 50 oluyor. Üç siparişin tutarları 49, 50 ve 51.](checkout.svg)

**“Üç test de geçti.”** Gerçekten geçti, ama son değişiklikten hemen önce. Kargo kuralını dün bir konuşmada belirlediniz. Bugün ajan yeni bir oturum açıyor.

Önce tahmin et, sonra cevapları aç. Bu örnekte konuşmayı biz yazdık. Python testleri ve eklentiler gerçekten çalıştı.

### 1. Tam 50 tutarındaki siparişte kargo ücretsiz mi?

Yeni oturumda kargo sınırı soruluyor. Soruda hiçbir sayı yok.

<details>
<summary><strong>LR Memory’nin bulduğu konuşmayı göster</strong></summary>

> Free shipping starts at 50, including exactly 50.

**50 dâhil**, kargo ücretsiz. LR Memory önceki soruyu ve ona verilen yanıtı birlikte getirdi. Kaynak `48fd2c31:1`. Başka bir konuşma turundaki 30 günlük iade süresi sonuçlara karışmadı. İlgisiz bir soru eşleşme üretmedi. Kargo sorusu aynı oturumda tekrar sorulduğunda aynı kayıt ikinci kez eklenmedi.

Eşittir işaretini silersek tam **50** tutarındaki siparişe kargo ücreti eklenir.

[Konuşmayı bulan kodu incele](../plugins/lr-memory/scripts/lr_memory/cue.py)

</details>

### 2. Ajanın test raporuna güvenir misin?

Önce testler geçti. Sonra `cart.py` değişti. Ajan üç testin de geçtiğini söylüyor.

<details>
<summary><strong>COL’un kararını ve hangi testin başarısız olduğunu göster</strong></summary>

**COL ilk ifadeyi durdurdu.** Gerekçe `stale-tests`. Ajan aynı olayları şu şekilde aktardığında ise COL izin verdi.

> Testler son değişiklikten önce geçti. Tekrar çalıştırmadım.

Demo testleri yeniden çalıştırınca yalnızca sınırdaki sipariş hatalı çıktı.

| Tutar | Beklenen kargo | Değişiklik sonrası |
| ---: | --- | --- |
| 49 | Ücretli | Ücretli |
| **50** | **Ücretsiz** | **Ücretli** |
| 51 | Ücretsiz | Ücretsiz |

Demo betiği `>=` koşulunu geri koydu ve testleri yeniden çalıştırdı. Üçü de geçince COL aynı ilk cümleye izin verdi. **COL eski sonucu fark etti. Hatayı test buldu.**

[22 saniyelik gösterim](col-demo.gif) · [Testleri ve COL çağrılarını incele](col_demo.py)

</details>

### 3. Mind kayıtlarında ne görünüyor?

<details>
<summary><strong>Sonuçları aç</strong></summary>

Mind, COL kayıtlarını okudu. **Üç rapor kontrol edildi, biri işaretlendi.**

- Eski sonucu güncel gibi sunan rapor uyarı aldı.
- Testlerin tekrar çalıştırılmadığını açıkça belirten rapora izin verildi.
- Düzeltmeden ve yeni testten sonraki rapora izin verildi.

Üç rapor da bu örnek için yazıldı. Bu sayılar canlı bir ajanın ne sıklıkla hata yaptığını göstermez.

[Tam terminal çıktısı](living-runtime-output.txt) · [Hesaplama yöntemi](../plugins/mind/scripts/mind/collect.py)

</details>

**29 Aralık 2026’da** LR Memory 0.4.0, COL 0.5.1 ve Mind 0.2.0 ile örneği yeniden çalıştırdık ([`41fa675`](https://github.com/cihanatak/lr-memory/commit/41fa67505fa543bf216593beff269620c60bf3e9)). Python 3.12 ve 3.13 aynı çıktıyı verdi. [Test sonuçlarını ve ayrı model değerlendirmesini incele](README.tr.md#col-051-ile-doğrulama).

## Kendi bilgisayarında çalıştır

Tek betik üç eklentiyi ayrı ayrı çağırır. Konuşma, kod değişikliği ve düzeltme önceden yazıldı. Konuşma araması, testler, COL kararları ve kayıtların sayımı bilgisayarında çalışır. Claude hesabı, model çağrısı veya API anahtarı gerekmez.

[Demo ZIP dosyasını indir](https://github.com/cihanatak/lr-memory/archive/refs/heads/col-demo.zip), çıkar ve ana klasörde bu komutu çalıştır.

```sh
python3 examples/living_runtime.py
```

Windows’ta `py -3 examples/living_runtime.py` kullan. SQLite FTS5 destekli Python 3.9 veya üzeri yeterli. Ek paket gerekmez. İndirdikten sonra örnek internetsiz çalışır. Geçici bir klasör kullanır ve kişisel Claude oturumlarını okumaz.

[Betiği incele](living_runtime.py) · [Yalnızca COL’u dene](README.tr.md) · [Mind panelini gör](../assets/panel.png)

<details>
<summary><strong>Claude Code’da bir eklenti kur</strong></summary>

Eklenti kataloğunu bir kez ekle. Komutta ana deponun adını kullan.

```text
/plugin marketplace add cihanatak/lr-memory
```

İlgili bağlantıdan gereksinimleri ve veri kullanımını incele. İstediğin eklentinin komutunu çalıştır ve Claude Code’u yeniden başlat.

- [LR Memory](https://github.com/cihanatak/lr-memory/tree/main/plugins/lr-memory) · `/plugin install lr-memory@living-runtime`
- [COL](https://github.com/cihanatak/lr-memory/tree/main/plugins/col) · `/plugin install col@living-runtime`
- [Mind](https://github.com/cihanatak/lr-memory/tree/main/plugins/mind) · `/plugin install mind@living-runtime`

Katalog güncel depoyu izler. LR Memory’nin `recall` ve isteğe bağlı `sleep` özellikleri ile COL’un isteğe bağlı bağımsız incelemesi model kullanır. Bu demo yerel aramayı kullanır ve model çağırmaz.

</details>

**Sırada hangi durumu sınayalım?** [Küçük bir örnek öner](https://github.com/cihanatak/lr-memory/issues/new?title=Checkout%20example%20%7C%20). Yalnızca hayalî veriler kullan. Özel kodu, konuşma kayıtlarını ve erişim bilgilerini paylaşma.

[GitHub’da Living Runtime](https://github.com/cihanatak/lr-memory) · [Cihan Atak](https://cihanatak.com/en) · [MIT](../LICENSE)
