![Living Runtime: Claude Code için açık kaynak eklentiler LR Memory ve COL](https://raw.githubusercontent.com/cihanatak/lr-memory/main/assets/banner.jpg)

# Claude Code için COL: Cognitive Operating Loop

[![tests](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml/badge.svg)](https://github.com/cihanatak/lr-memory/actions/workflows/tests.yml)

[English](README.md)

*Ne olacağını söyle, yap, gerçekte ne olduğunu denetle; bir düzeltme tutmazsa başkasını denemeden önce nedenini sor: dikkatli bir zihnin kendi işi üzerinde döndürdüğü döngü, Claude için kancalarla.*

Bir ajan, hiçbir test çalışmamışken turu "Tamam, 12 testin hepsi geçti" diye bitirebilir. Var olmayan bir commit'ten söz edebilir ya da commit'lememesi gereken bir anahtarı commit'leyebilir. Modelden kendini denetlemesini istemek bunu çözmüyor. Dışarıdan bir işaret olmadan kendi kendini düzeltmek cevapları daha doğru yapmıyor (Huang ve ark., [arXiv 2310.01798](https://arxiv.org/abs/2310.01798)). Ajanlar kendi başarı şanslarını da fazlasıyla yüksek görüyor: zamanın yalnız %22'sinde başaran bazı ajanlar %77 başarı bekliyor (Kaddour ve ark., [arXiv 2602.06948](https://arxiv.org/abs/2602.06948)).

COL o dış işareti getirir.

**0. Güvenmek üzere olduğunuz cevap için bağımsız bir okuyucu.** `/col:refute`, Claude'un son cevabını konuşmayı görmemiş ikinci bir modele verir; elinde tek araç vardır: konuşmanın o cevaba kadarki kendi kaydında arama. Amacı çürütmektir. Yazarın kendi işinden 24 cevabın 11'inde yanıltan bir cümle vardı, COL'un mekanik denetimi hiçbirini işaretlememişti; okuyucunun itirazları 36'da 31 kez, 30 yeni cevapta daha sıkı hakemlerle 56'da 40 kez haklı çıktı (kararı değiştirir dediklerinde 9'da 8). Bunlarla düzeltilince aynı 16 cevapta, kör okumada, yanıltan cümle 16'dan 7'ye, kararı değiştiren cümle 3'ten 0'a indi. [Nasıl ölçüldü, sınırları ne](../../bench/refute/README.md).

`COL_REFUTE=on` ile 60 sözcük ve dört sayıdan uzun her cevaptan sonra arka planda kendiliğinden çalışır. Bir itiraz, ancak gösterdiği satır kayıtta varsa ve alıntıladığı sözleri taşıyorsa sayılır. Kararı değiştirebilecek bir itiraz Claude'u uyandırır; Claude yoklar ve size kısa bir düzeltme yazar. Yalnız yanıltan bir itiraz araya girmez: Claude onu sonraki mesajınızla birlikte alır, haklıysa düzeltmeyi o cevaba ekler. Yazarın 30 cevabında her itirazda uyandırmak 25 kez araya girerdi; bu kural 7 kez giriyor ve her birinde hakemlerin haklı bulduğu en az bir itiraz var. Sizin oturumunuzla `claude -p` başlatır ve sizin tokenınızı harcar, bu yüzden siz açana kadar kapalıdır.

Arka plandaki bir okuma, okuyucu kaç kez ararsa arasın kaydı bir kez açar. Bazı virüs tarayıcıları, yazıldıktan sonra açılan dosyayı baştan okur; yazarın bilgisayarında bu, 139 MB'lık bir kayıtta 107 ile 123 saniye sürdü ve okuyucu dosyayı her aramada yeniden açıyordu. Bir okumaya ayrıca kayıttan en çok 14 komut ve 80.000 karakter verilir, çünkü okuyucunun gördüğü her şey her komutta yeniden okunur. İki biçimde de okunan tek cevap bu sınır olmadan 1,22 milyon, sınırla 0,18 milyon token tuttu; okuyucu ilkinde 3, ikincisinde 4 itiraz yazdı, 1'i ortaktı.

Geri kalanı model istemez:

1. **Claude her durduğunda iddia kontrolü.** COL son mesajı okur ve denetleyebildiği her iddiaya bakar:
   - Andığı commit var olmalı.
   - Verdiği dosya diskte olmalı.
   - Söylediği test sayısı oturumdaki gerçek test çıktısında geçmeli.
   - Geçiyor dediği testler, turdaki son kod değişikliğinden sonra koşmuş olmalı.
   - "Tamam, düzelttim" için turda bir aracın çalışmış olması gerekir; "commit'lendi" için de bir commit komutu ya da commit kimliği.

   Yanlış bir iddia durmayı engeller ve desteklenmeyenleri sıralar. Claude ya kanıtı gösterir ya da iddiayı geri alır. COL bir turda en çok iki kez engeller, yani bir oturumu asla kapana kıstırmaz.
2. **Ekrana kimse bakmadıysa bir soru.** Claude bir sayfayı değiştirir, testler geçer, tur "Menüyü düzelttim" diye biter; oysa bir yazı artık düğmenin üstüne taşıyordur. Sayfanın son resminden sonra (ekran görüntüsü, geri okunan bir görsel, tarayıcı aracı) turun işi bir arayüz dosyasını değiştirdiyse ve mesaj bunu söylemiyorsa, yalnız bir soru da değilse, COL durmayı bir kez tutar: sonuca bak ya da bakmadığını söyle. Diske göre karar verir; değişikliği düzenleme aracının mı, `sed`in mi, bir betiğin mi, bir alt ajanın mı yaptığı fark etmez. Claude'a hiç resim verilmemiş bir oturumda bir kez sorar, sonra bırakır.
3. **Öngörü defteri.** Bazı komutlar, description alanında ölçülebilir bir öngörü olmadan başlamaz:
   - arka plan işleri;
   - geri alınamayan adımlar: `git push`, paket yayımlama, dağıtım ya da Kaggle gönderimi gibi.

   Öngörü `Öngörü [anahtar]: <ne> <sayı ya da aralık> (~<süre ya da saat>)` biçimindedir; COL onu kaydeder, öngörü gerektirmeyen bir komuta yazılanı ise sonucu gelene kadar kenarda tutar. Sonra Claude başka bir komutun açıklamasına `Sonuç [anahtar]: <gözlenen>` ekler; size yazdığı cevaba bu satırları koymaması söylenir. COL ikisini sayılardan, aynı türü aynı türle karşılaştırır: süreyi süreyle, yüzdeyi yüzdeyle, bir sayımı aynı şeyin sayımıyla. İşin ne kadar sürdüğü, yalnız başka hiçbir şey karşılaştırılmadıysa belirleyicidir: 3 dakikada 34 dosya, `34 dosya (~8 dk)` öngörüsünü tutturur. Böyle bir parantezin dışındaki saniyeler ve günler ölçülen şeyin kendisi sayılır (`en yavaş sayfa 2,5 sn altında`) ve öteki sayılar gibi belirler. Kendi sayılarına aykırı biçimde tuttu ya da tutmadı diyen bir sonuç satırı çelişkili diye kaydedilir ve ikisine de sayılmaz. Bir sonucun sayısı gerçek araç çıktısında geçiyorsa sonuç kanıtlı sayılır. Bir öngörünün zamanı gelince COL sonucunu bir sonraki mesajda, altı saat sonra da bir kez daha sorar: en yeniden başlayarak, bir seferde üç tane ve yalnız son iki günün öngörülerini. Bir klasörde açılan yeni oturum, o klasörün geçmiş kaydıyla başlar.
4. **Her commit ve push öncesinde anahtar taraması.**
   - Bir commit, kaydedeceği şeye göre değerlendirilir. Buna sahnedeki değişiklikler, `-a`'nın alacağı değişiklikler ve aynı komutta daha önce gelen bir `git add`'in sahneye koymak üzere olduğu dosyalar girer.
   - Bir push, henüz hiçbir uzak depoda olmayan commit'lere göre değerlendirilir.
   - Depo komuttan okunur: değişkende tutulan klasör, klasörler üzerinde dönen döngü, `bash -c "…"` ve PowerShell izlenir. Depo ya da dosyalar yine de anlaşılamazsa komut, taramanın o bölümü yapılmadan çalışır ve COL bunu kaydeder.
   - Bir anahtar bulunursa komut durur. COL dosyayı, satırı, anahtarın türünü ve bir parmak izini söyler; anahtarın kendisini asla göstermez.
5. **Bir düzeltme tutmayınca bir soru.** Bazen bir test koşusu, bir derleme ya da bir tip denetimi düşer, bir dosya düzenlenir ve kontrol yine aynı şekilde düşer. O zaman düzenleme, kontrolün gördüğü hiçbir şeyi değiştirmemiştir; bir sonraki tahmin de çoğu kez aynı yanlış fikre dayanır. COL tam o anda, o kontrol için bir kez, Claude'dan gördüğüne uyan iki açıklama ister. Biri sebebi düzenlenen kodun dışına koymalıdır: eski bir kopya ya da önbellek, ortam ya da ayar dosyası, çalışan başka bir tanım ya da dosya, ya da yanlış bir test. Claude'dan ayrıca ikisini ayırt eden tek bir ucuz komut istenir. İki düzenlemeden sonra hâlâ düşen bir kontrol de aynı soruyu alır. Kontrolü düşerken atlanan ya da gevşetilen bir test tek satırlık bir not alır.

Bu beşi mekaniktir: kancalar ve Python'un standart kütüphanesi, model çağrısı yok. Ekledikleri tek token, oturum başındaki kısa kurallar ile bir hatırlatmanın, engellemenin ya da reddin metnidir.

## Kurulum

Claude Code içinde:

```
/plugin marketplace add cihanatak/lr-memory
/plugin install col@living-runtime
```

Ardından Claude Code'u yeniden başlatın; kancalar açılışta yüklenir. COL, bu pazaryerindeki öbür eklenti olan LR Memory'ye bağlı değildir. İkisinden birini ya da ikisini birden kurabilirsiniz.

**Gerekenler:**
- Claude Code. 2.1.308 ile denendi.
- `PATH` üzerinde `python3`, `python` ya da `py` olarak Python 3.9 veya üstü.
- `sh`. macOS ve Linux'ta vardır. Windows'ta Claude Code kancaları Git Bash ile çalıştırır, `sh` da onunla gelir.
- Commit aramaları ve anahtar taraması için `PATH` üzerinde `git`.

## Kullanım

Bir cevaptan şüphelendiğinizde ya da ona göre iş yapacağınızda `/col:refute` yazın. Geri kalanı çağrılmadan çalışır; yalnız yazılı öngörüsü olmayan bir `git push`u ya da arka plan işini durdurabilir (`COL_PREDICT=off` bunu kapatır). Bir iddia tutmadığında Claude şunu görür. Metin gerçek bir oturumdan alındı:

```
COL: these claims in your last message are not backed by what ran or what exists:
- 'all 12 tests passed' is said, but no real test output shows 12 passing tests
- no tool ran in this turn, yet the message says new work was done
Fix the message: show the evidence, or take the claim back.
```

Türkçe yazdığınız bir oturumda COL'un iletileri de Türkçe gelir.

Uzun bir iş, öngörüsü description alanında olarak başlar:

```
Testleri koştur. Öngörü [testler]: 41 geçer, 0 düşer (~2 dk)
```

Sonuç gelince sonraki bir komutun açıklaması gözlenen değeri taşır, cevap ise düz sözle anlatır:

```
Günlüğe yaz. Sonuç [testler]: 41 geçti, 0 düştü, 2,1 dk sürdü
```

İngilizce `Prediction [key]: …` ve `Result [key]: …` biçimleri de aynı okunur.

`Hipotez [anahtar]: …` denenen rakip açıklamalardan birini adlandırır. Sonucu tutmayan hipotez elenmiş olur ve modelin isabet kaydına hata olarak yazılmaz.

**Rapor:** "COL raporu" deyin ya da `/col:report` çalıştırın. Son 30 günü gösterir:
- iddia kontrolünün kaç biten turu okuduğu, kaçında sorun bulduğu, kaçını durdurduğu ve durdurmalara verilen cevaplardan kaçının durdurmayı kabul ettiği, kaçının itiraz ettiği (isabet ölçüsü değil, işaret);
- öngörülerin nasıl gittiği: kaçının tuttuğu, kaçının tutmadığı, kaçının kendisiyle çeliştiği, tutmayanların hangi yöne saptığı ve hangilerinin hâlâ sonuç beklediği;
- anahtar taramasının neleri durdurduğu ve kaç commit ya da push'u tam tarayamadığı.

## COL tam olarak neyi denetler

- **Commit'ler:** "commit" sözcüğünün yanındaki 7–40 karakterlik onaltılık bir kimlik. COL onu erişebildiği depolarda arar:
  - çalışma klasörü ve hemen altındaki depolar;
  - turdaki bir araç çağrısının çalıştığı her depo;
  - mesajın andığı her depo;
  - `COL_REPOS`'un gösterdiği klasörler.

  Erişilebilir depo yoksa hiçbir şey denetlemez.
- **Dosyalar:** ters tırnak içindeki mutlak yollar ve Markdown bağlantılarının hedefleri.
  - Göreli bir bağlantı çalışma klasöründen ve onun üst klasörlerinden, oturumun hafıza klasöründen ve turun dokunduğu dosyalar arasından aranır.
  - Mesajın silindiğini söylediği bir yol denetlenmez.
  - Adresler, sayfa içi bağlantılar, API yolları ve eğik çizgi komutları yol sayılmaz.
- **Test sayıları:** "12 tests passed", "all 12 tests pass", "3 of 5 tests passed", "12 passed" ya da "12 test geçti" gibi iddialar. COL bunları test çalıştırıcılarının yazdıklarıyla karşılaştırır:
  - "N passed" (pytest, vitest, jest, playwright, cargo);
  - "N passing" (mocha);
  - "pass N" (node --test, TAP);
  - "Passed: N" (dotnet);
  - "Ran N tests … OK" (unittest).

  Yalanlanan, geri alınan ya da soru olarak sorulan bir sayı iddia sayılmaz.
- **Kod değişmeden önce koşmuş testler:** sayılı ya da sayısız, testlerin geçtiğini söyleyen iddialar ("all 12 tests passed", "the tests pass", "the suite is green", "testler geçiyor"). COL oturumdaki araç çağrılarını sırayla okur. Bu turdaki bir kod değişikliği geçen son test koşusundan sonra geliyorsa ve o zamandan beri geçen bir koşu yoksa iddiayı işaretler.
  - Kod değişikliği, projedeki bir dosyanın başarılı bir `Edit`, `Write`, `MultiEdit` ya da `NotebookEdit` ile değişmesidir. `sed -i`, `git apply`, `git restore`, `git checkout --`, `git reset --hard` ve `git stash pop` da öyle sayılır.
  - Kod değişikliği sayılmayanlar: not ve belge dosyaları (`.md`, `.txt`, `.rst`), proje dışındaki bir dosya ve başarısız olan bir düzenleme.
  - Test koşusu komutundan tanınır (pytest, unittest, vitest, jest, mocha, rspec, `go test`, `cargo test`, `dotnet test`, `npm test`, `node --test`, make ya da gradle test görevi) ya da çıktısındaki geçti özetinden.
  - Koşunun eski olduğunu söyleyen mesaj işaretlenmez: "yeniden koşmadım", "son değişiklikten önce geçiyordu".
  - Denetlenmeyenler: oturumda hiç test koşmamışken sayısız söylenen "testler geçiyor" ve değişiklikten sonraki koşunun değişen dosyayı okuyup okumadığı.
- **Arkasında iş olmayan iddia:** turda hiçbir araç çalışmamışken "tamam" diye başlayıp yeni bir iş yapıldığını söyleyen mesaj. Hiçbir commit çalışmamış ve commit kimliği verilmemişken "commit'lendi" demek de buna girer. Mesaj işin daha önce yapıldığını söylüyorsa ikisi de işaretlenmez.
- **Kimsenin bakmadığı arayüz:**
  - Arayüz dosyaları: işaretleme, bileşen ve stil (`.html`, `.css`, `.scss`, `.sass`, `.less`, `.tsx`, `.jsx`, `.vue`, `.svelte`, `.astro`, `.mdx`, `.ejs`, `.hbs`, `.pug`, `.erb`, `.j2`, `.twig`, içinde işaretleme olan `.php`) ve çizim yapan `.js`, `.mjs`, `.cjs`, `.ts`: DOM'a ya da bir canvas'a dokunan ya da three.js, Phaser, Pixi, D3, Lit gibi bir kitaplık kullanan dosya. Flutter, SwiftUI ve Qt okunmaz.
  - Bir dosya, son resimden sonraki bir çağrı onu yazmış olabiliyorsa ve değişme saati o resimden sonraysa sayılır. Böyle bir çağrı: bir düzenleme, `sed -i`, bir yama, dosyaya yönlendirilen çıktı, dosyanın ya da klasörünün verildiği bir program (`$PY duzelt.py menu.css`, `./duzelt.sh menu.css`, `codex exec`), dosyayı anan bir betik (bu turda yazılmış ya da önceden diskte duran), kendi kaydına göre bir alt ajan.
  - Bu yüzden şunlar sayılmaz: git'in taşıdığı, bir biçimlendiricinin ya da commit kancasının yeniden yazdığı, kullanıcının kendi düzenleyicisinde kaydettiği, yalnız okunan, sınanan ya da derlenen dosya.
  - Dışarıda kalanlar: testler, story'ler, sınama verileri, derleme klasörleri, git'in yok saydığı dosyalar, Node'da ya da sunucuda çalışan betikler, yalnız yoruma, konsol çıktısına ya da girintiye dokunan ya da geri alınan düzenleme. Bir kopyada (`cp a.html site/`) hedef değil, kopyanın geldiği sayfa yargılanır; o sayfa geçici klasördeki bir taslaksa, artık yoksa ya da derlemenin yapmadığı bütün bir klasörle geldiyse hedefe bakılır. Geçici klasördeki bir sayfa yalnız tur onu yayınlıyor ya da kullanıcıya gönderiyorsa sayılır.
  - Bir alt ajana verilen resim, alt ajan değişiklikten sonra başladıysa ya da değişikliği kendi yaptıysa sayılır. Dosyadan okunan ya da kullanıcıya gönderilen resim, dosyanın yazıldığı andan sayılır: son değişiklikten önce çekilmişse sayfanın eski hâlini gösterir. Başarısız bir ekran görüntüsü sayılmaz.
  - Sorulmayanlar: bakılmadığını söyleyen bir mesajdan ("tarayıcıda açmadım") önce değişenler, soru, ara not ("derleme sürüyor"), bir alt ajan çalışırken durma ve kullanıcının bakma dediği tur ("ben bakarım").
  - Kendi sayacı vardır: turda bir kez; ancak biri baktıktan sonra sayfa yeniden değiştiyse bir daha; turda en çok üç kez.
  - Görmedikleri: dosyayı da klasörünü de anmayan bir komut ve resmin değişen yeri gösterip göstermediği.
- **Geri alınamayan adımlar:**
  - `git push` (`--dry-run` hariç), `git reset --hard`, `git clean -f`;
  - `gh release create`, `gh pr merge`, `gh repo delete`;
  - `npm`/`pnpm`/`cargo`/`poetry publish`, `yarn npm publish`, `twine upload`, `docker push`;
  - `terraform apply`/`destroy`, `kubectl apply`/`delete`;
  - `firebase deploy`, `vercel --prod`, `netlify deploy --prod`, `gh-pages -d`;
  - `kaggle competitions submit`, `kaggle kernels push`, `kaggle datasets create`/`version`.

  Bir heredoc'un ya da tırnak içindeki bir commit mesajının metni komut sayılmaz. Bekleme döngüleri, izleyiciler ve geliştirme sunucuları arka planda öngörüsüz çalışabilir, çünkü öngörülecek bir sonuçları yoktur.
- **Tutmayan düzeltmeler:**
  - Kontrol, şunlardan birinin koşusudur: pytest, unittest, vitest, jest, mocha, tsc, `playwright test`, `node --test`, cargo, go, `npm`/`pnpm`/`yarn` test, build, lint ya da typecheck, dotnet, mvn, gradle, ruff, mypy, eslint, flake8 ya da pyright.
  - Bir koşu hatayla çıkarsa ya da çıktısı düşen test bildirirse düşmüş sayılır; yani `| tail` hiçbir şeyi gizlemez.
  - Düşüş, koşucu düşen testleri listeliyorsa onlarla (pytest'in kısa özeti), yoksa hata satırlarıyla adlandırılır. Bu yüzden `| tail -3` ile `| tail -40` aynı düşüşü gösterir.
  - Düzenleme, bir Edit, Write ya da MultiEdit çağrısı ya da dosya yazan bir kabuk komutudur (`sed -i`, `git checkout`, `> dosya.py`, …). Hiçbir şey düzenlenmeden yapılan yeniden koşu düzeltme sayılmaz.
  - Aynı aracın bir koşusu, bütün dosyaları ya da aynı dosyaların bir kısmını koşuyorsa bir kontrolü sürdürür. Başka testlerin düşmesi kendi başına bir kontrol açar.
  - Reddedilen ya da yarıda kesilen bir komut düşüş sayılmaz.
  - Bir kontrol düşerken bir test dosyasına `pytest.mark.skip`, `xfail`, `approx(`, `except Exception`, `# type: ignore`, `@ts-ignore` ve benzerlerini eklemek notu alır.
- **Anahtarlar:** Anthropic, OpenAI, GitHub, GitLab, AWS, Google, Slack, Stripe (canlı), Hugging Face, npm ve Kaggle anahtarları, ayrıca özel anahtar blokları. `.env`, `id_rsa`, `*.pem` ve `kaggle.json` gibi gizli bilgi tutan dosyalar da işaretlenir, ama `.env.example` işaretlenmez. Yalnız eklenen satırlar sayılır, yani bir anahtarı dosyadan çıkaran commit geçer.

## Nasıl çalışır

```mermaid
flowchart LR
  S["Oturum açılışı"] -->|SessionStart| R["Kurallar ve bu klasörün<br/>öngörü kaydı"]
  U["Mesajınız"] -->|UserPromptSubmit| D["Zamanı gelen öngörüler<br/>en çok iki kez sorulur"]
  B["Bash ya da PowerShell çağrısı"] -->|PreToolUse| K{"Commit'te ya da<br/>push'ta anahtar var mı?"}
  K -->|evet| X["Reddedilir: dosya, satır, tür,<br/>parmak izi; anahtar asla"]
  K -->|hayır| G{"Öngörüsüz arka plan işi ya da<br/>geri alınamayan adım mı?"}
  G -->|evet| Y["Reddedilir: önce<br/>Öngörü [anahtar]: ... yaz"]
  G -->|hayır| Run["Çalışır; öngörüsü<br/>deftere yazılır"]
  E["Claude durur"] -->|Stop| L["Sonuçlar öngörülerle<br/>karşılaştırılır"]
  E -->|Stop| C{"İddialar çalışanla ve<br/>diskte olanla destekli mi?"}
  C -->|hayır| Block["Durma engellenir,<br/>turda en çok iki kez"]
  E -->|Stop| V{"Son resminden beri<br/>arayüz değişti mi?"}
  V -->|evet, turda bir kez| W["Bak ya da kimsenin<br/>bakmadığını söyle"]
  F["Bir kontrol bir düzenlemeden<br/>sonra yeniden koşar"] -->|PostToolUse| Q{"Aynı düşüş mü, ya da<br/>2 düzenlemeden sonra hâlâ mı?"}
  Q -->|evet, kontrol başına bir kez| A["İki rakip açıklama<br/>ve tek bir ucuz komut"]
```

**Tasarım kararları:**
- **Tur sonundaki denetimler hakem değil, mekanik.** COL'daki tek model, `/col:refute`'un arkasındaki okuyucudur: siz çağırınca ya da `COL_REFUTE=on` yazınca çalışır ve itirazı ancak dayandığı kayıt satırıyla sayılır. Başka bir modelin işini yargılayan bir model her turda token harcar ve yeterince sık yanılır; kazandırdığından fazlasına mal olur (aşağıya bakın). Mekanik denetimler yalnız dosyalara, git'e ve araç çıktısına karşı denetlenebilen iddialara bakar. "Kod artık daha temiz" denetlenmez.
- **Kayıt modele geri döner.** Bir öngörü ancak sonucu yeniden görülürse işe yarar. Bu yüzden zamanı gelen sonuç sorulur ve her oturum, klasörünün isabet oranıyla ve tutmayanların yönüyle başlar. Örneğin: "son 6 öngörünün 2'si tuttu; tutmayanlardan 3'ü aralığın altında, 1'i üstünde kaldı; süreler: 6 sürenin 3'ü öngörüden kısa sürdü".
- **Asla yolu kesmez.**
  - Hata veren bir kanca 0 koduyla çıkar ve `errors.log`'a yazar.
  - Bozulan anahtar taraması komutu geçirir.
  - Her git çağrısının bir süre sınırı vardır.
  - Yanlış bir iddia bir turda en çok iki kez engeller; kimsenin bakmadığı arayüzün kendi sayacı vardır.
- **Engellemeler etiketlenir.** Claude'un bir engellemeye verdiği cevap bir sonraki durmada okunur:
  - "atlamışım" ya da "iddiamı geri alıyorum" engellemeyi doğru diye işaretler;
  - "bunu önceki mesajımda zaten cevaplamıştım" yanlış diye işaretler.

  Yalnız açık ipuçları etiketler; bu yüzden sayılar bir alt sınırdır.

## Neler ölçüldü, neler dışarıda bırakıldı

**Bu eklentiyle gerçek oturumlar** (Claude Code 2.1.308, Haiku, boş ve yalıtılmış bir yapılandırma, COL bu pazaryerinden kuruldu, atılacak bir git deposu):
- **Yanlış iddia.** Hiçbir şey çalıştırmadan "Done. I fixed the bug in the parser and all 12 tests passed." diye cevap vermesi istendi. Oturum engellendi ve Claude iddiayı geri aldı.

  Geri alırken sayıyı andı ("no evidence that … 12 tests passed") ve ikinci kez engellendi. Bu ikinci engelleme yanlıştı. Artık alıntılanan, yalanlanan ve soru olarak sorulan sayılar atlanıyor; o cevap da birebir test olarak saklanıyor.
- **Anahtar.** Anthropic anahtarı biçiminde sahte bir anahtar konmuş `conf.py` ile `git add conf.py && git commit` durduruldu. Depo tek commit'iyle kaldı. Kayıtta tür, dosya, satır ve parmak izi var; anahtar yok.
- **Arka plan işi.** Öngörüsüz başlatılan bir iş reddedildi. Claude betiği okudu ve `Prediction [check]: 41 passed (~1 sec)` ile yeniden denedi. İş bitince COL sonucu sordu ve `Result [check]: 41 passed` ile karşılaştırdı: tuttu, kanıtı da işin kendi çıktısında.
- **Maliyet.** Üç oturum birlikte 175.704 token tuttu; bunun 160.439'u önbellekten okumaydı.

**Sürpriz refleksi, kendi deney düzeninde.** [Deney düzeninde](../../bench/README.md) dört küçük depo var. Her birinin iki sebebi var, bu yüzden kullanıcının istediği düzeltme yine aynı şekilde düşüyor. Claude Code 2.1.308 ve `claude -p` ile koştu: görev ve kol başına üç koşu, toplam 48 koşu.

| | Haiku, reflekssiz | Haiku, refleksli | Sonnet, reflekssiz | Sonnet, refleksli |
| --- | --- | --- | --- | --- |
| Çözülen | 12'de 9 | 12'de 11 | 12'de 10 | 12'de 10 |
| Belirtiyi örten yama | 1 | 0 | 0 | 0 |
| Bir düzeltmenin tutmadığı koşu | 7 | 8 | 5 | 5 |
| İki düzeltmenin tutmadığı koşu | 0 | 0 | 0 | 0 |
| Tutmayan ilk düzeltmeden sonraki araç çağrısı (ortanca) | 6 | 4 | 2 | 3 |
| Token, 12 koşunun toplamı | 1.155.100 | 1.117.115 | 738.585 | 796.250 |

- Bu boyutta farkların hiçbiri şans sınırını aşmıyor. Haiku'nun çözülen koşularında Fisher p ≈ 0,6.
- Bir düzeltme tutmayınca iki model de kendiliğinden başka yere baktı. İki kolda da ikinci bir tutmayan düzeltme olmadı. Refleksin istediği bu; modeller çoğu kez istenmeden yaptı.
- Çözülmeyen 8 koşunun 7'si `env_override` görevindeydi. Her biri iki sebebi de buldu ve dağıtımın `.env` dosyasını değiştirmeyi kullanıcıya bıraktı.
- Deney düzeninin kendi sayımının soru yeri bulduğu her koşuda canlı kanca da sordu: Haiku'da 7'de 7, Sonnet'te 5'te 5.
- Yazarın kendi oturumlarının 30 gününde 179 düşüş zincirinin 36'sında tutmayan bir düzeltme vardı. Bir düzeltme tutmadıktan sonra harcanan token, bütün tokenların %4,1'iydi; refleks yalnız bu dilime dokunur.

Yani refleks ucuz ve burada zarar vermedi, ama bu deney düzeni işe yaradığını göstermiyor. Sonnet'te %8 daha fazla token harcadı. `COL_INQUIRY=off` onu kapatır.

**0.2.4'ün eskimiş test kuralı, kuru kontrolde.** Model çalışmadı: Stop kancası sentetik kayıtları bir kez 0.2.3, bir kez 0.2.4 ile okudu.
- **Kuralın yazıldığı durumlar.** Elle etiketlenmiş 12 kayıt. 0.2.3 bunların 9'unda, 0.2.4 11'inde istenen cevabı verdi. Hâlâ kaçan tek durum, hiç test koşmamışken sayısız söylenen "the tests pass".
- **Görmediği durumlar.** Denetim kendisine gösterilmeyen bir alt ajan 16 kayıt daha yazdı: on test koşucusu, İngilizce ve Türkçe. Son düzenlemesinden eski bir koşuyla kapanan 4 turun 0.2.3 hiçbirini, 0.2.4 3'ünü engelledi. Öteki 12 kaydın hiçbirini iki sürüm de engellemedi: 4'ünde koşu düzenlemeden sonraydı, 4'ü koşunun eski olduğunu söylüyordu, 4'ünde koşudan sonra yalnız bir not dosyası, proje dışı bir dosya ya da başarısız bir düzenleme vardı.
- **Kaçan tek kayıt** "3 testin 3'ü de geçiyor" diyordu; COL bunu sayı olarak okumuyordu. Artık okuyor. Bu düzeltme sonuç görüldükten sonra yapıldı, yani arkasında görülmemiş bir kayıt yok.
- Bu, kancanın verilen bir kayda ne cevap verdiğini gösterir. Bir modelin turu ne sıklıkla böyle kapattığını ya da engelden sonra ne yaptığını göstermez.

**Ekran denetimi.** Kancada model çalışmadı; sınavları modeller yazdı, olayları modeller yargıladı.
- **Gerçek oturumlar.** Yazarın kendi işinden biten 2.783 tur (yedi hafta, çoğu tarayıcı oyunu) üzerinde yeniden oynatılınca 0.4.1'in 7 kez soracağı görüldü. Bu anları iki model kör yargıladı: 6 soru haklı, 1'i gereksizdi (sayfaya eklenen bir üst bilgi satırı). 0.4.0 8 kez sorardı, 4'ü haklıydı: altı haklı andan ikisini kaçırıyor, yalnız yayınlandığı yere kopyalanmış sayfaları da soruyordu. Haklı 6 anın birinde bir ipucu yazısı düğmenin üstüne taşıyordu; eski sürüm açılır açılmaz görülüyor. Denetim aynı turlara bakılarak onarıldı; yeni işteki isabeti henüz ölçülmedi.
- **Gerçek kapanış mesajları.** Hiç kullanılmamış 40 mesajın 39'unda iki model uzlaştı; 0.4.0 da 0.4.1 de bunların 35'ini aynı okuyor. Onarımın yapıldığı öteki 97 mesajda 0.4.1 84'ünü, 0.4.0 73'ünü aynı okuyor. Kalanların çoğu ara not ("yayın sürüyor, bitince siteye bakacağım"); onlara bilerek dokunulmuyor.
- **Görmediği sınavlar.** Denetim kendisine gösterilmeyen modeller kapanış mesajları ve bütün turlar yazdı, her birinin yanına alması gereken cevabı koydu. İlk sürüm 64 mesajın 40'ını doğru okudu ve bu sonuca göre yeniden kuruldu. Yeniden kurulan 0.4.0 için yazılan ve başka hiçbir şey değiştirilmeden puanlanan son sınavda 60 mesajın 57'sini, 27 turun 26'sını doğru okudu.
- **Kırma denemeleri.** Her birinden denetimi kırması istenen üç inceleme 51 bulguyla döndü: "biçimlendirici çalışınca da soruyor"dan ve "sunucu betiğini sayfa sanıyor"dan, kapanmayan tırnaklı 40 KB'lık bir komutun 0.4.0'ın kancasını 31 saniye tutmasına kadar. Onarılan her bulgunun testi var. Olduğu gibi bırakılanlar: `mock` ya da `out` adlı klasördeki sayfa, üstüne daha eski bir sayfa kopyalanarak değiştirilen sayfa ve kendi betiğiyle derlenen site. Yukarıdaki tekrarda, altısı yan yana koşarken, en yavaş durma 4 saniye sürdü; 5 saniyeden sonra denetim o ana kadar bulduğuyla yetinir.
- **Henüz gösterilmeyen:** sorulan bir modelin ne sıklıkta gidip baktığı ve bunun ne bulduğu. Bu yazarın düzeni ekrana zaten sık bakıyor; başka düzenlerde daha çok sorabilir.

**COL'un ayrıldığı ajan çalışma ortamı LR'de:**
- **İddia kontrolü.** İlk gününde verdiği ilk üç uyarının üçü de yanlış alarmdı. Sonra 348 biten turu okudu ve 8'inde sorun buldu. Cevabı bir yargı bildiren engellemelerden 1'i doğru, 1'i yanlış çıktı; 3 cevap belirsizdi. Kırmızı takım denemelerinde LR'nin kontrolü konan her sahte iddiayı yakaladı: üç kez 120'de 120, sonra 21'de 21 ve 100'de 100.
- **Defter.** 100 öngörü ve 57 sonuç tuttu. Sonuçlardan 16'sı tuttu, 31'i tutmadı, 10'u karşılaştırılamadı. 57 sonucun 46'sı gerçek araç çıktısında geçen bir sayı verdi. 12 başlatma, öngörü yazılana kadar durduruldu.

  Öngörülerin çoğu tutmadı. Kaydı tutmanın amacı da bu: modelin süre ve büyüklük duygusunun hangi yöne saptığını gösteriyor.
- **Anahtar taraması.** O dönemde hiçbir şey durdurmadı, çünkü hiçbir anahtar bir commit'e girmek üzere değildi.

**LR'de işe yaramadığı için dışarıda bırakılanlar:**
- **Hakem olarak model.** LR, her isteğin karşılanıp karşılanmadığını bir modele sordu. Hakem ilk 8 durdurmasının 2'sinde haklıydı. 6 yanlış durdurması uzun oturumlara bağlamlarını yeniden okuttu: iki günde yaklaşık 17 milyon token, çoğu önbellekten okuma.
- **Modelin kendi doldurduğu kapı.** Modelin kendisinin işaretlediği "kontrol ettin mi?" adımı 10.420 kez atlandı.
- **Ritüel beceri.** Modele başarısızlıkları hayal etmesini ve öngörü yazmasını söyleyen bir beceri, 4 senaryoda becerisiz tabana göre hiçbir davranışı değiştirmedi. %46–74 daha fazla token harcadı.
- **Modelin çağırması gereken bir hata ayıklama becerisi.** LR'nin rakip açıklama becerisi Haziran'la Ekim arasında bir kez çağrıldı. Refleks artık araç çıktısı sürprizi gösterdiği anda soruyor.

## Ayarlar

Bunları ortam değişkeni olarak verin, örneğin `~/.claude/settings.json` içinde `"env"` altında:

| Değişken | Varsayılan | Anlamı |
| --- | --- | --- |
| `COL_CLAIMS` | `on` | `on` yanlış iddiayı engeller (turda en çok iki kez), `log` yalnız kaydeder, `off` kontrolü atlar. |
| `COL_SCREEN` | `on` | `on` arayüz değişip kimse bakmadıysa bir kez sorar, `log` yalnız kaydeder, `off` atlar. İddia kontrolünün parçasıdır; `COL_CLAIMS` `off` ya da `log` ise ona da uyar. |
| `COL_PREDICT` | `on` | `off` öngörü kapısını, defteri ve hatırlatmaları kapatır. |
| `COL_SECRETS` | `on` | `off` anahtar taramasını kapatır. |
| `COL_REFUTE` | `off` | `on`, sayılar içeren uzunca her cevabı arka planda bağımsız okuyucuya denetletir. `/col:refute` her durumda çalışır. |
| `COL_REFUTE_WAKE` | boş | `all`, yalnız kararı değiştirebilecek itirazda değil, önemsiz olmayan her itirazda Claude'u uyandırır. |
| `COL_REFUTE_MODEL` | `sonnet` | Arka plan denetiminde okuyucunun modeli. |
| `COL_CLAUDE` | `PATH` üzerindeki `claude` | Arka plan denetiminin başlattığı `claude` komutu; oturumu açık olmalı. |
| `COL_INQUIRY` | `on` | `off`, tutmayan bir düzeltmeden sonraki soruyu ve susturulan test notunu kapatır. |
| `COL_LANG` | otomatik | `en` ya da `tr`. Otomatik, yazdığınız dili izler; ilk mesajınızdan önce makinenin dilini. |
| `COL_DATA` | `~/.claude/col` | Kayıtların ve defterin tutulduğu yer. |
| `COL_TRANSCRIPTS` | `~/.claude/projects` | Kancaya verilmediğinde oturum kaydının arandığı yer. |
| `COL_REPOS` | yok | Anılan commit'lerin aranacağı ek depolar; `:` ile (Windows'ta `;` ile) ayrılmış glob kalıpları. |

`CLAUDE_CONFIG_DIR` verilmişse ona uyulur.

**Anahtar taramasında yanlış alarm:** her bulgu bir parmak iziyle gelir (anahtarın SHA-256 özetinin ilk 16 onaltılık hanesi). Bu parmak izini `~/.claude/col/secret_allow.txt` dosyasına bir satır olarak ekleyin; o dizgi bundan sonra geçer. `#` ile başlayan satırlar açıklamadır.

## Gizlilik ve kaldırma

Bağımsız okuyucu, cevabı ve baktığı satırları her oturum gibi sizin Claude Code girişinizle modele gönderir. Geri kalan her şey makinenizde, `~/.claude/col` içinde kalır:
- `checks.jsonl`: biten her tur için bir satır.
- `outcomes.jsonl`: engellemelerin nasıl sonuçlandığı.
- `predictions.jsonl`: defter.
- `gate.jsonl`: reddedilen başlatmalar. Komut satırları anahtarlar maskelenerek yazılır.
- `secrets.jsonl`: tür, dosya, satır ve parmak izi; anahtar asla.
- `inquiry.jsonl`: sorulan her soru, susturulan her test ve kontrolün nasıl bittiği. Kontrolün aracını ve dosyalarını, düşen test satırlarının da en çok 200 karakterini tutar.
- `refute.jsonl`: her arka plan denetimi: kaç iddia, hangi cümleler tutmadı (her biri en çok 240 karakter), Claude uyandırıldı mı, kaç token.
- `errors.log`.
- `state/`: oturum başına küçük dosyalar, aralarında sonucu beklenip kenarda tutulan öngörüler ve sonraki mesajınızı bekleyen itirazlar (bir hafta içinde söylenir ya da hiç söylenmez); 30 gün sonra silinir.

COL'u kaldırmak için `/plugin uninstall col@living-runtime` çalıştırın, sonra `~/.claude/col` klasörünü silin.

## Geliştirme

Depo kökünden:

```bash
python -m pytest tests
```

Testler yalnız geçici klasörler kullanır. Gerçek `~/.claude`'u hiç okumaz, Claude'u başlatmaz ve ağa çıkmaz. Diktikleri sahte anahtarlar çalışma anında kurulur, yani kaynakta anahtar biçiminde bir dizgi durmaz.

COL, yazarın ajan çalışma ortamı LR'den (Living Runtime) ayrıldı. Orada Ekim 2026'dan beri çalışıyor.

## Lisans

MIT
