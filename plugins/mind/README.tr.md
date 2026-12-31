# Zihin paneli

[English](README.md)

![Zihin paneli: her parça için bir sayı taşıyan cam bir beyin, bugüne kadar ne yaptıkları ve ölçülmüş farklar](../../assets/panel.png)

Claude Code üstündeki Living Runtime katmanı için tek bir yerel sayfa: LR Memory (hafıza), COL (öz denetim) ve scnc (sebep bulma). Tek bir soruya cevap verir: **bunun bana bir faydası var mı?** Yukarıdan aşağıya:

- **İşiniz nerede duruyor**, sayfaya bir kart verirseniz: sayfa yapılırken onu ölçen, sizin yazdığınız bir komut (aşağıda `cards`). Kart yoksa sayfa bir sonraki bölümle başlar.
- **Sizin için ne yaptı**, son 7 günde, 30 günde ya da baştan beri; her olay bir satır, metni ve geldiği dosyayla:
  - LR Memory: geçmişten bulunan bir cevap, sözünüzden yazılan bir kural ya da bilgi, bir olaydan yazılan ders.
  - COL: okuyucusunun itiraz ettiği bir cümle (yazarın sınamasında 56 itirazın 40'ı haklıydı), kanıtsız olduğu anlaşılan ve durdurulan bir iddia, kimsenin bakmadığı bir ekran, commit'e girmeden durdurulan bir anahtar.
  - scnc: bir deneyin elediği sebep; düzeltme tutmayınca COL başka sebep sorduktan sonra geçen denetim. Kaç kez sorduğu altında sayı olarak durur.
  - Kendi kancalarınız, bir `data` klasörüne şu günlükleri yazıyorsa (yazarınkiler yazıyor): `promises` (gününde ya da geç hatırlatılan söz), `resume` (kullanım sınırından sonra yeniden başlatılan iş), `ended` (gereksiz görev koşuları), `guard`, `brevity`, `language`.
- **Söylediği doğru muydu**, COL'un okuyucusu arka planda çalışıyorsa: kaç cevap okundu, kaçında yanıltan cümle vardı, kaçı taslakta yakalandı (taslağı okutan kancalarda) ve kaçı okunmadı. Kimsenin okumadığı cevap temiz sayılmaz.
- **Fark ölçüldü mü**, her parçayla ve onsuz. Bunlar yazarın sınamalarıdır ve öyle yazılır; fark göstermeyen de listededir.
- **Asistanı ne sıklıkta düzelttiniz**, 100 mesajda, hafta hafta; gece raporları `messages` ve `corrections` sayıyorsa. Yazarınki sayar, LR Memory'ninki saymaz; o zaman grafik çıkmaz.
- **Henüz işe yaramayanlar**, karnenizden.
- En altta kapalı durur: [13 amaç](../../docs/AIMS.tr.md), ölçütleri, bütün sayılar ve kaynaklar.

**Sayfadaki hiçbir şey örnek veri değildir.** Her olay hangi dosyadan geldiğini, kapalı bölümdeki her sayı nasıl hesaplandığını yanında taşır. Kaynağı olmayan "kaynak yok" görünür. Hiç ölçülmemiş olan "ölçülmedi" görünür. Hiçbir şey yapmamış parça 0 gösterir. Bir amacın durumu ancak siz bir ölçümden sonra karneye yazdığınızda vardır.

## Kurulum ve çalıştırma

```
/plugin marketplace add cihanatak/lr-memory
/plugin install mind@living-runtime
```

Sonra Claude Code içinde:

```
/mind:panel
```

Kabuktan, eklentinin kurulduğu klasörle (klonlanmış depoda `plugins/mind`):

```bash
sh <eklenti klasörü>/scripts/run.sh --open --lang tr
```

`~/.claude/mind/panel.html` dosyasını yazar ve açar. İlk çalıştırma bütün kayıtları okur, dakikalar sürebilir; sonrakiler yalnız değişeni okur.

| Seçenek | Anlamı |
| --- | --- |
| `--open` | Sayfayı tarayıcıda açar. |
| `--out DOSYA` | Sayfanın yazılacağı yer. |
| `--lang en\|tr` | Sayfanın dili; sayfanın içinden de değişir. |
| `--serve PORT` | Sayfayı `127.0.0.1:PORT` adresinde sunar; sayılar dakikada bir yenilenir. |
| `--scorecard DOSYA` | Amaçların üstüne konacak karne. |
| `--config DOSYA` | `~/.claude/mind/config.json` yerine başka bir ayar dosyası. |
| `--no-transcripts` | Kayıt taramasını atlar. |
| `--json` | Sayfayı yazmak yerine toplanan veriyi basar. |

**Gerekenler:** `PATH` üzerinde `python3`, `python` ya da `py` adıyla Python 3.9 ya da daha yenisi ve `sh`. Öbür iki eklenti olmadan da çalışır; onların kaynakları o zaman "kaynak yok" görünür.

## Ne okur

- **COL günlükleri** (`~/.claude/col/*.jsonl` ya da `COL_DATA`) ve **LR Memory klasörü** (`~/.claude/lr-memory` ya da `LR_MEMORY_DATA`): günlük satır sayıları ve alanların izin verdiği sayılar: denetlenen turlar, yakalanan iddialar, tutan ve tutmayan öngörüler, durdurulan anahtarlar, kural hatırlatmaları. Satır bir yardımsa (yakalanan bir cümle, hatırlatılan bir söz) metni de sayfaya girer.
- **İz kayıtları ve gece geçişinin klasörü:** dosya adları, sayıları, `state.json` içindeki saatler ve her gece raporundan yazdığı kurallar ile, varsa, saydığı mesaj ve düzeltme sayısı. Biten son geçiş ile son deneme ayrı yazılır; başarısız bir gece geçiş gibi görünmez.
- **Bellek kuralları** (`~/.claude/projects/*/memory/*.md`): kaç tane, hangi türden, kaçı ipucu taşıyor, günde kaç tane eklendi ve gece geçişinin yazdığı kuralın açıklaması.
- **Kayıtlar** (`~/.claude/projects` ya da `LR_MEMORY_TRANSCRIPTS`): oturumlar, özetlemeler, çağrı başına bağlam, kabuk hataları ve tekrarlanan hatalar, hipotez satırları, beceri çağrıları. Sayılar, zamanlar ve her hatırlamanın sorusu ile cevabı saklanır: `~/.claude/mind/cache.json` (sayfanın göstermediği kör pencerede de).

Sayfa sizin içindir: kendi kurallarınızı, sözlerinizi ve cevaplarınızı alıntılar. Ağdan hiçbir şey yüklemez, hiçbir yere bir şey göndermez. Yollar ev klasöründen başlayarak yazılır (`~/…`), kullanıcı adınızı taşımaz; yine de paylaşmadan önce olay listesine bakın.

## Karne

Yeni bir makinede her amaç ölçülmedi görünür. Sayfa durum tahmin etmez; bir şey ölçtükten sonra durumu siz yazarsınız: `~/.claude/mind/scorecard.json` (ya da `--scorecard DOSYA`):

```json
{
  "as_of": "2026-11-11",
  "source": "kendi kaydım, Ekim",
  "aims": [
    {"id": 8, "status": "works",
     "yardstick": "Tutmayan iddialar: yakalanan ve bana ulaşan",
     "measured": "1.370 turda 15 yakalandı",
     "measured_on": "2026-11-11"}
  ]
}
```

`status` şunlardan biridir: `works` (çalışıyor), `partial` (kısmen), `fails` (tutmuyor), `unused` (kullanılmıyor), `unclear` (belirsiz), `unmeasured` (ölçülmedi). Metin alanları tek bir dize ya da `{"en": …, "tr": …}` olabilir. Yazarın karnesi: [docs/scorecard.json](../../docs/scorecard.json).

## Ayarlar

`~/.claude/mind/config.json` (ya da `--config DOSYA`); bütün anahtarlar isteğe bağlıdır. Örnek ve anahtarların tam listesi [İngilizce README](README.md#configuration) içinde. Önemli olanlar:

- **`outside`**, `{"folders": […], "sessions": […]}` biçiminde bir JSON dosyasını gösterir: hiçbir okuyucunun açmayacağı proje klasörleri ve oturum kimlikleri. Bu kayıtlar açılmadan, adından atlanır.
- **`cards`**, sayfa yapılırken çalışan kendi komutlarınızdır (her birine 10 saniye; sonra başlattığı her şeyle birlikte kapatılır) ve sayfanın başında durur. Her komut, bir işin hedefe göre nerede olduğunu söyleyen bir JSON nesnesi basar; alanları İngilizce README'de. Ölçülemeyen kart bunu söyler, son cevabı onun yerine gösterilmez.
- **`exclude_logs`**, hiç okunmayacak günlükleri listeler (`.jsonl` uzantısı olmadan).
- **`probe_rules`**, çalışıyor mu diye bilerek çiğnediğiniz `guard` kurallarının adlarını listeler; o satırlar durdurulmuş yazma sayılmaz. **`idle_skip`**, `ended` günlüğünde size yararı olmayan sebepleri listeler (örneğin bir kancanın iş bulamayan kendi yoklaması).
- **`health_url`** yalnız localhost adresiyse, iki saniyelik tek bir istekle sorulur.
- **`blind`**, kendi üstünüzde, sonucuna bakmadan deney yürütmek içindir. Şimdiki an `from` ile `until` arasındayken, tarihi `from` ya da sonrası olan her satır sayılmadan atılır; sayfa bunu etkilenen her sayının yanında söyler. Kalanlar: sonuç taşımayan sayımlar (günlük oturum, özetleme ve iz dosyası sayıları, kural dosyaları, gece geçişleri) ve tek bir kalp atışı, yani en yeni satırın zamanı. `blind.heartbeat_extra`, yalnız bu kalp atışı için okunacak ek günlük dosyalarını listeler.

## Ne yapmaz

Ağ isteği yapmaz, model çağırmaz, kendi klasörü (`~/.claude/mind` ya da `MIND_DATA`) dışına yazmaz. Okumadığı hiçbir sayıyı göstermez. Beyin resmi sistemi okumak için bir benzetmedir; beyin hakkında bir iddia değildir.

Yalnız standart kütüphane, Python 3.9 ya da daha yenisi. Testler [tests/test_mind.py](../../tests/test_mind.py) dosyasında: geçici bir klasöre küçük bir düzen yazar; sayfadaki sayıların yazılanla birebir aynı olduğunu, kör pencerenin iz bırakmadığını ve sayfanın ağdan hiçbir şey yüklemediğini denetler.
