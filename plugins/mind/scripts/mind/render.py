"""The page: one self-contained HTML file (inline CSS, JS and SVG) with the collected data embedded as JSON. It loads
nothing from the network; a served page asks only its own /data.json, by a relative path."""
from __future__ import annotations

import base64
import json
from pathlib import Path

BRAIN = Path(__file__).resolve().parent / "brain.jpg"  # a glass brain, left lateral view, on #01071b

# the words of the page, both languages complete
TEXT = {
    "tr": {
        "h1v": "LR, COL ve scnc senin için ne yaptı?",
        "sub": "Her satır bu bilgisayardaki bir kayıttan geliyor. Örnek ya da tahmin yok; olmayan şey görünmez.",
        "p7": "Son 7 gün", "p30": "Son 30 gün", "p0": "Tümü", "times": "kez", "in7": "son 7 günde", "in30": "son 30 günde",
        "in0": "bugüne kadar", "role_LR": "Hatırlar", "role_COL": "Yanlışı arar", "role_scnc": "Sebebi deneyle bulur",
        "nothing": "Bu dönemde kaydı yok.", "reader0": "Bağımsız okuyucu henüz hiç cevap okumadı.",
        "hidden": "Kör pencere açık: bu tarihten sonrası gizli:", "days": "gün geç", "newest1": "Metni sayfada olan en yeni",
        "asksN": "Aynı hata yinelenince başka sebep aramasını istedi:", "broken": "Okunamayan bölüm:",
        "card_failed": "Bu kart şu an ölçülemedi.", "card_at": "ölçüldü", "card_goal": "Hedef",
        "card_changed": "Son 24 saat", "card_commits": "commit", "card_blocked": "Engel", "card_next": "Sıradaki",
        "card_yours": "Senden beklenen", "card_none": "yok", "card_written": "yazıldı",
        "readerN": "Bağımsız okuyucunun bu dönemde okuduğu cevap:", "truth": "Söylediği doğru muydu?",
        "truth_note": "Bağımsız bir okuyucu, işi kapatan cevabı kayıtlarla karşılaştırır. Okunmayan cevap temiz sayılmaz.",
        "truth_of": "cevapta yanıltan cümle bulunmadı", "truth_misled": "Yanıltan cümleyle gitti",
        "truth_caught": "Gönderilmeden yakalandı", "truth_clean": "Temiz", "truth_unread": "Okunamadı, bilinmiyor", "effects": "Fark ölçüldü mü?",
        "effects_note": "Bunlar eklentilerin yazarının kendi kaydında ve işlerinde yaptığı sınamalar.",
        "less": "az olan iyi", "of": "üzerinden", "yes": "fark var", "small": "fark var, örnek küçük", "no": "fark gösterilemedi",
        "trend": "100 mesajında asistanı kaç kez düzelttin",
        "trend_note": "Az olan iyi. Gece raporlarından, haftalık. Bu sayı tek başına LR'nin payını göstermez: işin türü de "
                      "haftadan haftaya değişir.", "week": "haftası", "msgs": "mesaj", "fixes": "düzeltme",
        "feed": "Neler oldu", "all": "Hepsi", "more": "Daha fazla göster", "src1": "Kaynak", "noevents":
        "Bu seçimde kayıt yok.", "notyet": "Henüz işe yaramayanlar", "notyet_note":
        "Karnede tutmayan, kullanılmayan ya da belirsiz kalan amaçlar. Gizlemiyoruz.",
        "everything": "13 amaç ve bütün sayılar",
        "title": "Living Runtime · Zihin paneli", "eyebrow": "LIVING RUNTIME", "h1": "Zihin paneli",
        "tagline": "Var olan zekâyı daha iyi kullanmak: 13 amaç, her sayı kendi dosyasından.",
        "prov": "Bu sayfadaki her sayı, yanında adı yazan dosyadan sayfa oluşturulurken okundu. Örnek ya da yer "
                "tutucu veri yok: kaynağı olmayan \"kaynak yok\", ölçülmeyen \"ölçülmedi\" görünür.",
        "generated": "Oluşturuldu", "heartbeat": "Son kanca etkinliği",
        "min_ago": "dakika önce", "health": "Sunucu", "up": "açık", "down": "kapalı", "blind": "Kör pencere",
        "blind_opens": "Açılış", "up_to": "şu tarihe kadar", "analogy": "Benzetme",
        "analogy_note": "Beyin bölgeleri bir benzetmedir: sistemi okumanın bir yolu, beyin hakkında bir iddia değil.",
        "pulse_note": "Halka atan düğüm: o amacın kör pencere dışındaki bir kaynağına son 24 saatte yeni kayıt düştü.",
        "part": "Bölüm", "aim": "Amaç", "yardstick": "Ölçüt", "last": "Son ölçüm", "measured_on": "Ölçüldüğü tarih",
        "evidence": "Kanıt", "live": "Canlı sayılar", "source": "Kaynak", "how": "Nasıl hesaplanır",
        "window": "Pencere", "status": "Durum", "scorecard": "Karne", "vitals": "Yaşamsal belirtiler",
        "sources": "Kaynaklar", "not_found": "Aranıp bulunamayanlar", "rows": "satır", "newest": "en yeni",
        "no_card": "bu makinede ölçülmedi", "none": "yok", "missing": "kaynak yok", "unmeasured_v": "ölçülmedi",
        "no_card_hint": "Karne dosyası yok: durum ölçülmeden yazılmaz. Kendi ölçümlerinizi bir karne dosyasına "
                        "yazınca burada görünür (plugins/mind/README.md).",
        "aims_h": "13 amaç", "all_aims": "Tüm amaçlar", "part_LR": "hafıza", "part_COL": "öz denetim",
        "part_scnc": "sebep bulma", "no_live": "Bu amacın kendiliğinden sayılan bir ölçüsü yok.",
        "file_page": "Dosya olarak açıldı: sayılar oluşturulma anındaki hâlidir, yenilenmez.", "served_page":
        "Sunucudan açıldı: sayılar dakikada bir yenilenir.", "card_from": "Karne dosyası", "lang": "English",
        "only_newest": "yalnız kalp atışı için okundu", "skipped": "dışarıda tutulan", "files": "dosya",
        "c_sessions": "Günlük aktif oturum", "c_compactions": "Günlük özetleme", "c_context":
        "Çağrı başına bağlam (ortanca)", "c_rules": "Günlük eklenen kural", "c_reminders": "Günlük kural hatırlatma",
        "c_claims": "Günlük yakalanan iddia", "c_preds": "Öngörü: tuttu / tutmadı",
        "c_streaks": "Günlük ikinci / üçüncü başarısızlık", "c_intent": "Günlük niyet bakışı / geri çevirme",
        "no_series": "bu kaynak için günlük dizi yok", "nojs":
        "Bu sayfa sayıları JavaScript ile çizer; veriler sayfaya gömülü JSON olarak duruyor.",
    },
    "en": {
        "h1v": "What did LR, COL and scnc do for you?",
        "sub": "Every line comes from a record on this computer. No samples, no estimates; what did not happen is not here.",
        "p7": "Last 7 days", "p30": "Last 30 days", "p0": "All", "times": "times", "in7": "in the last 7 days",
        "in30": "in the last 30 days", "in0": "so far", "role_LR": "Remembers", "role_COL": "Looks for what is not true",
        "role_scnc": "Finds the cause by experiment", "nothing": "Nothing on record for this period.",
        "hidden": "The blind window is open; hidden from this day on:", "days": "days late",
        "newest1": "Rows whose text is on the page, the newest",
        "reader0": "The independent reader has not read an answer yet.", "readerN": "Answers the independent reader read in this period:",
        "asksN": "Asked for another cause when a failure came back:", "broken": "A part that could not be read:",
        "card_failed": "This card could not be measured now.", "card_at": "measured", "card_goal": "Goal",
        "card_changed": "Last 24 hours", "card_commits": "commits", "card_blocked": "In the way", "card_next": "Next",
        "card_yours": "Waits for you", "card_none": "nothing", "card_written": "written",
        "truth": "Was what it said true?",
        "truth_note": "An independent reader compares the closing answer with the records. An answer that was not read does "
                      "not count as clean.", "truth_of": "answers had no misleading sentence",
        "truth_misled": "Sent with a misleading sentence", "truth_caught": "Caught before it was sent", "truth_clean": "Clean",
        "truth_unread": "Not read, unknown", "effects": "Was a difference measured?",
        "effects_note": "These are tests the author of the plugins ran on their own record and work.",
        "less": "less is better", "of": "of", "yes": "a difference", "small": "a difference, small sample", "no": "no difference shown",
        "trend": "How often you corrected the assistant, per 100 messages",
        "trend_note": "Less is better. From the nightly reports, by week. On its own this does not show LR's share: the kind of "
                      "work changes from week to week too.", "week": "week of", "msgs": "messages", "fixes": "corrections",
        "feed": "What happened", "all": "All", "more": "Show more", "src1": "Source", "noevents":
        "Nothing on record for this choice.", "notyet": "Not working yet", "notyet_note":
        "The aims the scorecard marks as failing, unused or unclear. They are not hidden.",
        "everything": "The 13 aims and every number",
        "title": "Living Runtime · Mind panel", "eyebrow": "LIVING RUNTIME", "h1": "Mind panel",
        "tagline": "Better use of the intelligence already there: 13 aims, every number from its own file.",
        "prov": "Every number on this page was read from the file named next to it when the page was made. There is "
                "no sample or placeholder data: a source that is not there shows as \"source missing\", a number "
                "never measured as \"not measured\".",
        "generated": "Generated", "heartbeat": "Last hook activity",
        "min_ago": "minutes ago", "health": "Server", "up": "up", "down": "down", "blind": "Blind window",
        "blind_opens": "Opens", "up_to": "up to", "analogy": "Analogy",
        "analogy_note": "The brain regions are an analogy: a way to read the system, not a claim about brains.",
        "pulse_note": "A pulsing node: a source of that aim outside the blind window got a new record in the last "
                      "24 hours.",
        "part": "Part", "aim": "Aim", "yardstick": "Yardstick", "last": "Last measurement", "measured_on":
        "Measured on", "evidence": "Evidence", "live": "Live numbers", "source": "Source", "how": "How it is computed",
        "window": "Window", "status": "Status", "scorecard": "Scorecard", "vitals": "Vital signs",
        "sources": "Sources", "not_found": "Looked for and not found", "rows": "rows", "newest": "newest",
        "no_card": "not measured on this machine", "none": "none", "missing": "source missing", "unmeasured_v":
        "not measured",
        "no_card_hint": "There is no scorecard file: a status is not written without a measurement. Your own "
                        "measurements appear here once you write them to a scorecard file (plugins/mind/README.md).",
        "aims_h": "The 13 aims", "all_aims": "All aims", "part_LR": "memory", "part_COL": "self-check",
        "part_scnc": "finding causes", "no_live": "This aim has no number that is counted automatically.",
        "file_page": "Opened as a file: the numbers are as of generation and do not refresh.", "served_page":
        "Served: the numbers refresh every minute.", "card_from": "Scorecard file", "lang": "Türkçe",
        "only_newest": "read for the heartbeat only", "skipped": "kept out", "files": "files",
        "c_sessions": "Sessions active per day", "c_compactions": "Compactions per day", "c_context":
        "Context per call (median)", "c_rules": "Rules added per day", "c_reminders": "Rule reminders per day",
        "c_claims": "Claims caught per day", "c_preds": "Predictions: held / missed",
        "c_streaks": "Second / third failures per day", "c_intent": "Intent looks / turned back per day",
        "no_series": "no daily series for this source", "nojs":
        "This page draws its numbers with JavaScript; the data sits in the page as embedded JSON.",
    },
}
STATUS = {
    "works": {"tr": "çalışıyor", "en": "works"}, "partial": {"tr": "kısmen", "en": "partial"},
    "fails": {"tr": "tutmuyor", "en": "fails"}, "unused": {"tr": "kullanılmıyor", "en": "unused"},
    "unclear": {"tr": "belirsiz", "en": "unclear"}, "unmeasured": {"tr": "ölçülmedi", "en": "not measured"},
}
LABELS = {
    "compactions": ("Özetlemeler", "Compactions"), "episodes": ("Saklanan izler", "Traces kept"),
    "recall_searches": ("Geçmiş aramaları", "Recall searches"),
    "sessions_on_record": ("Kayıttaki oturumlar", "Sessions on record"),
    "sessions_active": ("Etkin oturumlar", "Sessions active"),
    "rules": ("Bellekteki kurallar", "Rules in memory"), "rules_added": ("Son 30 günde eklenen",
                                                                                "Added in the last 30 days"),
    "cue_reminders": ("Kural hatırlatmaları", "Rule reminders"), "cue_rules": ("Hatırlatılan farklı kural",
                                                                             "Different rules reminded"),
    "rules_with_cue": ("İpucu taşıyan kurallar", "Rules that carry a cue"),
    "sleep_passes": ("Uyku geçişleri", "Sleep passes"), "sleep_last": ("Biten son geçiş",
                                                                            "Last finished pass"),
    "sleep_try": ("Son deneme", "Last try"),
    "candidates": ("Bekleyen adaylar", "Candidates waiting"),
    "context_median": ("Çağrı başına bağlam (ortanca)", "Median context per call"),
    "checks": ("Denetlenen turlar", "Turns checked"), "claims_caught": ("Yakalanan iddialar", "Claims caught"),
    "reader_looks": ("Bağımsız okuyucunun okuduğu", "Read by the independent reader"),
    "reader_objections": ("Okuyucunun ilettiği itiraz", "Objections it passed on"),
    "intent_looks": ("Niyet bakışları", "Intent looks"), "intent_turned_back": ("Geri çevrilen", "Turned back"),
    "intent_tokens": ("Niyet tokenları", "Intent tokens"),
    "pred_recorded": ("Kaydedilen öngörüler", "Predictions recorded"), "pred_held": ("Tutan", "Held"),
    "pred_missed": ("Tutmayan", "Missed"), "pred_uncompared": ("Karşılaştırılamayan", "Not comparable"),
    "pred_contradicted": ("Kendi sayısıyla çelişen", "Contradicted by its own numbers"),
    "pred_hit": ("Tutma oranı", "Share that held"),
    "guard_stopped": ("Durdurulan yasak yazmalar", "Forbidden writes stopped"),
    "secrets_stopped": ("Durdurulan anahtarlar", "Keys stopped"),
    "hypothesis_lines": ("Hipotez satırları", "Hypothesis lines"),
    "scnc_skill_calls": ("scnc beceri çağrıları", "scnc skill calls"),
    "streak2": ("İkinci başarısızlıklar", "Second failures"), "streak3": ("Üçüncü başarısızlıklar",
                                                                          "Third failures"),
    "streak_share": ("Üçüncüye giden pay", "Share going to a third"),
    "scnc_reminders": ("scnc hatırlatmaları", "scnc reminders"),
    "scnc_third_after": ("Hatırlatmadan sonra üçüncü", "Third failure after a reminder"),
}

KINDS = {
    "recall": ("Geçmişten bir cevap buldu", "Found an answer in the past"),
    "said": ("Sözünden yeni bir kural yazdı", "Wrote a new rule from your words"),
    "added": ("Sözünü var olan bir kurala ekledi", "Added your words to a rule it had"),
    "fact": ("Söylediğin bir bilgiyi sakladı", "Kept a fact you stated"),
    "lesson": ("Olaydan ders yazdı", "Wrote down a lesson"),
    "promise": ("Verilen sözü gününde hatırlattı", "Brought a promise back on its day"),
    "late": ("Verilen sözü geç hatırlattı", "Brought a promise back late"),
    "resumed": ("Sınırda kesilen işi yeniden başlattı", "Restarted work the usage limit had cut off"),
    "idle": ("Gereksiz görev koşusunu durdurdu", "Stopped a scheduled run that was not needed"),
    "sentence": ("Kayda uymayan cümleye itiraz etti", "Objected to a sentence the record does not bear out"),
    "claim": ("Kanıtı olmayan bir iddiayı durdurdu", "Stopped a claim without evidence"),
    "screen": ("Ekrana bakılmadan bitirmeyi durdurdu", "Stopped a finish without a look at the screen"),
    "guard": ("Yasak klasöre yazmayı durdurdu", "Stopped a write to a forbidden folder"),
    "key": ("Gizli anahtarı commit'ten önce durdurdu", "Stopped a secret key before the commit"),
    "short": ("Uzun cevabı kısalttırdı (sözcük)", "Had a long answer shortened (words)"),
    "language": ("Başka dile kayan cevabı geri çevirdi", "Sent back an answer in the wrong language"),
    "solved": ("Düzeltme tutmayınca başka sebep sordu, sonra düzeldi", "Asked for another cause when a fix did not hold; it "
                                                                       "passed after"),
    "ruled_out": ("Yanlış sebebi deneyle eledi", "Ruled out a wrong cause by experiment"),
}

UNITS = {
    "rows": ("satır", "rows"), "turns": ("tur", "turns"), "writes": ("yazma", "writes"), "commits": ("işlem",
                                                                                                "commits"),
    "reminders": ("hatırlatma", "reminders"), "rules": ("kural", "rules"), "streaks": ("seri", "streaks"),
    "answers": ("cevap", "answers"), "objections": ("itiraz", "objections"),
    "looks": ("bakış", "looks"), "tokens": ("token", "tokens"), "predictions": ("öngörü", "predictions"),
    "files": ("dosya", "files"), "sessions": ("oturum", "sessions"), "passes": ("geçiş", "passes"),
    "candidates": ("aday", "candidates"), "lines": ("satır", "lines"), "bytes": ("bayt", "bytes"),
    "compactions": ("özetleme", "compactions"), "calls": ("çağrı", "calls"), "failures": ("başarısızlık",
                                                                                          "failures"),
    "searches": ("arama", "searches"), "minutes": ("dakika", "minutes"),
}

TEMPLATE = r"""<!doctype html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mind panel</title>
<style>
:root{--bg:#01071b;--bg2:#0b1430;--card:rgba(13,22,48,.78);--line:#1f2c57;--ink:#e6ecfb;--dim:#8f9dc2;
--lr:#38d6e0;--col:#f2b13c;--scnc:#a98bff;--works:#47d18c;--partial:#e8c547;--fails:#ff6b6b;--unused:#8791ab;
--unclear:#c3a6e6;--unmeasured:#66739a;--blind:#3b2f5e}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",
Roboto,"Helvetica Neue",Arial,sans-serif}
main{max-width:1240px;margin:0 auto;padding:20px 16px 48px}
a{color:var(--lr)}
.hero{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:flex-end;justify-content:space-between}
.eyebrow{font-size:.74rem;letter-spacing:.22em;color:var(--col);font-weight:600}
h1{font-size:clamp(1.7rem,4vw,2.5rem);line-height:1.1;margin:.15rem 0 .35rem;font-weight:650;letter-spacing:-.01em}
.tagline{margin:0;color:#b9c5e6;font-size:1.02rem;max-width:46rem}
.meta{display:flex;flex-wrap:wrap;gap:.35rem 1.1rem;align-items:center;color:var(--dim);font-size:.88rem}
.meta b{color:var(--ink);font-weight:500}
h2{font-size:.82rem;margin:2.2rem 0 .7rem;color:var(--dim);font-weight:600;letter-spacing:.14em;
text-transform:uppercase}
button{font:inherit;color:var(--ink);background:var(--bg2);border:1px solid var(--line);border-radius:8px;
padding:.3rem .7rem;cursor:pointer}
button:hover{border-color:#3a4c88}
button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--lr);outline-offset:2px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 6px}
.chip{display:inline-flex;align-items:center;gap:.4rem;padding:.3rem .7rem;border-radius:999px;font-size:.9rem;
border:1px solid color-mix(in srgb,var(--c) 45%,transparent);background:color-mix(in srgb,var(--c) 12%,transparent);
color:var(--c)}
.chip b{font-size:1.05rem;color:var(--ink)}
.prov{margin:.3rem 0 0;color:var(--dim);font-size:.84rem;max-width:62rem}
.band{margin:14px 0 0;padding:.6rem .85rem;border:1px solid #5d4a99;border-radius:10px;
background:repeating-linear-gradient(135deg,#21193d 0 10px,#271e48 10px 20px);font-size:.92rem}
.grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:18px;align-items:start;margin-top:18px}
@media (max-width:900px){.grid{grid-template-columns:minmax(0,1fr)}}
.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
.panel.brainbox{background:var(--bg);border-color:transparent;padding:0}
svg{display:block;max-width:100%;height:auto}
.brain .cortex{fill:rgba(120,160,255,.05);stroke:#8fa7e6;stroke-opacity:.55;stroke-width:2}
.brain .sulcus{fill:none;stroke:#8fa7e6;stroke-opacity:.28;stroke-width:1.4;stroke-linecap:round}
.brain .inner{fill:rgba(140,170,255,.06);stroke:#9fb3ea;stroke-opacity:.32;stroke-width:1.2;stroke-dasharray:3 3}
.brain .cb{fill:rgba(120,160,255,.06);stroke:#8fa7e6;stroke-opacity:.5;stroke-width:1.6}
.brain .lbl{fill:var(--dim);font-size:10px;opacity:.75}
.tract{fill:none;stroke-width:1.6;stroke-opacity:.2}
.brain.painted .tract{stroke-width:2.4;stroke-opacity:.28;stroke-dasharray:2 7;stroke-linecap:round}
.node{cursor:pointer;outline:none}
.node .ring{stroke-width:2.5}
.node text{font-size:11px;font-weight:700;fill:#07102a;pointer-events:none}
.node.hollow text{fill:var(--ink)}
.node .selring{fill:none;stroke:#fff;stroke-width:2;opacity:0}
.node.sel .selring,.node:focus-visible .selring{opacity:.95}
.node:hover .ring{stroke-width:4}
.node .halo{transform-box:fill-box;transform-origin:center}
.node.pulse .halo{animation:pulse 2.6s ease-out infinite}
@keyframes pulse{0%{transform:scale(1);opacity:.7}100%{transform:scale(2);opacity:0}}
@media (prefers-reduced-motion:reduce){.node.pulse .halo{animation:none;opacity:.4}}
.brain.painted .node .ring{stroke-width:3.5}
.brain.painted .node:hover .ring{stroke-width:6}
.brain.painted .node text{font-size:21px}
.brain.painted .lead{fill:#e6ecfb;font-size:21px;font-weight:500;paint-order:stroke;stroke:#01071b;
stroke-width:6px;stroke-linejoin:round}
.notes{padding:2px 12px 12px;color:var(--dim);font-size:.8rem}
.notes p{margin:.15rem 0}
.group{margin:0 0 .9rem}
.group:last-of-type{margin-bottom:.2rem}
.group h3{margin:.1rem 0 .35rem;font-size:.95rem;font-weight:650;letter-spacing:.02em}
.group h3 span{color:var(--dim);font-weight:400;font-size:.85rem;margin-left:.3rem}
.group ul{list-style:none;margin:0;padding:0}
.aimbtn{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:.6rem;align-items:center;width:100%;
text-align:left;background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;padding:.5rem .2rem}
.aimbtn:hover{background:rgba(255,255,255,.035)}
.aimbtn .n{display:inline-grid;place-items:center;width:1.7rem;height:1.7rem;border-radius:50%;border:2px solid;
font-size:.8rem;font-weight:700}
.aimbtn .a{font-size:.92rem;line-height:1.3}
.card .back{margin-bottom:.7rem;font-size:.85rem;color:var(--dim)}
.cardhead{display:flex;gap:.7rem;align-items:flex-start}
.cardhead .n{flex:none;display:inline-grid;place-items:center;width:2.3rem;height:2.3rem;border-radius:50%;
border:2.5px solid;font-weight:700;font-size:1.05rem}
.card h3{margin:.1rem 0 .2rem;font-size:1.12rem;line-height:1.3}
.card .sub{color:var(--dim);font-size:.88rem}
.card dl{margin:.7rem 0 .2rem}
.card dt{color:var(--dim);font-size:.74rem;letter-spacing:.08em;text-transform:uppercase;margin-top:.6rem}
.card dd{margin:.1rem 0 0}
.card h4{margin:1rem 0 .1rem;font-size:.74rem;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);
font-weight:600}
.live{border-top:1px solid var(--line);padding:.5rem 0}
.live .k{display:flex;flex-wrap:wrap;gap:.3rem;align-items:center;justify-content:space-between}
.live .v{font-size:1.25rem;font-weight:650}
.small{font-size:.8rem;color:var(--dim);overflow-wrap:anywhere}
.tag{display:inline-block;font-size:.72rem;padding:0 .45rem;border-radius:9px;border:1px solid var(--line);
color:var(--dim);vertical-align:middle;white-space:nowrap}
.tag.blind{border-color:#6c5bb0;color:#c9bcff}
.part-LR{color:var(--lr)}.part-COL{color:var(--col)}.part-scnc{color:var(--scnc)}
table{border-collapse:collapse;width:100%;font-size:.88rem}
th,td{text-align:left;vertical-align:top;padding:.5rem .5rem;border-bottom:1px solid var(--line)}
th{color:var(--dim);font-weight:500;font-size:.78rem;letter-spacing:.06em;text-transform:uppercase}
.tablewrap{overflow-x:auto}
.tablewrap table{min-width:720px}
.badge{display:inline-flex;align-items:center;gap:.3rem;white-space:nowrap;font-size:.86rem}
.charts{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
@media (max-width:400px){.charts{grid-template-columns:minmax(0,1fr)}}
.chart h4{margin:0 0 .3rem;font-size:.92rem;font-weight:500}
.chart .tot{font-size:.85rem;color:var(--dim)}
.axis{fill:var(--dim);font-size:9px}
tr.aimrow{cursor:pointer}
tr.aimrow:hover{background:rgba(255,255,255,.03)}
footer{margin-top:2.4rem;color:var(--dim);font-size:.8rem}
.top{display:flex;flex-wrap:wrap;gap:10px 20px;align-items:flex-end;justify-content:space-between}
.sub{margin:.2rem 0 0;color:#b9c5e6;max-width:46rem}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.seg button{border:0;border-radius:0;background:transparent;padding:.42rem .85rem;color:var(--dim)}
.seg button+button{border-left:1px solid var(--line)}
.seg button[aria-pressed="true"]{background:#1a2a5c;color:var(--ink)}
.first{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:22px;align-items:center;margin-top:10px}
@media (max-width:900px){.first{grid-template-columns:minmax(0,1fr)}}
.hub{cursor:pointer;outline:none}
.hub .n1{font-size:44px;font-weight:700;fill:#fff}
.hub .n2{font-size:25px;font-weight:600;paint-order:stroke;stroke:#01071b;stroke-width:7px;stroke-linejoin:round}
.hub:focus-visible circle.edge,.hub:hover circle.edge{stroke-width:6}
.hub .halo{transform-box:fill-box;transform-origin:center}
.hub.pulse .halo{animation:pulse 2.8s ease-out infinite}
@media (prefers-reduced-motion:reduce){.hub.pulse .halo{animation:none;opacity:.35}}
.part{border-top:1px solid var(--line);padding:1rem 0}
.part:first-child{border-top:0;padding-top:0}
.part .h{display:flex;align-items:baseline;gap:.6rem}
.part .h b{font-size:1.18rem;font-weight:650}
.part .h .cnt{margin-left:auto;font-size:2rem;line-height:1;font-weight:650;font-variant-numeric:tabular-nums}
.part ul{list-style:none;margin:.45rem 0 0;padding:0;font-size:.95rem}
.part li{display:flex;justify-content:space-between;gap:1rem;padding:.12rem 0;color:#cbd5f0}
.part li span:last-child{color:var(--dim);font-variant-numeric:tabular-nums}
.part p{margin:.4rem 0 0;color:var(--dim);font-size:.92rem}
.effs{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:14px}
.eff h3{margin:0 0 .8rem;font-size:1.02rem;font-weight:600;line-height:1.35;min-height:2.7em}
.eff .row{margin:.55rem 0 0;font-size:.86rem;color:var(--dim)}
.eff .row b{float:right;color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.eff .bar{height:12px;border-radius:0 4px 4px 0;margin-top:.22rem;min-width:3px}
.eff .foot{margin:.85rem 0 0;font-size:.82rem;color:var(--dim)}
.eff .verdict{font-size:.84rem;margin:0 0 .35rem;color:var(--dim)}
.eff .verdict i{font-style:normal;margin-right:.3rem}
.trend{position:relative}
.work{margin:1.2rem 0 1.6rem}
.work header{display:flex;flex-wrap:wrap;gap:.2rem 1rem;align-items:baseline;justify-content:space-between}
.work h2{margin:0;font-size:1.15rem;letter-spacing:0;text-transform:none;color:var(--ink)}
.work time{color:var(--dim);font-size:.84rem}
.work .goal{margin:.45rem 0 .9rem;max-width:56rem}
.work dl{display:grid;grid-template-columns:max-content 1fr;gap:.5rem 1.2rem;margin:0}
.work dt{color:var(--dim)}
.work dd{margin:0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.work dd small{display:block;color:var(--dim)}
.work .now{padding-bottom:.9rem;margin-bottom:.9rem;border-bottom:1px solid var(--line)}
@media (max-width:560px){.work dl{grid-template-columns:1fr;gap:.1rem}.work dd{margin-bottom:.6rem}}
.truth .big{margin:0 0 .8rem;font-size:1.02rem}
.truth .big b{font-size:1.9rem;font-weight:600;margin-right:.35rem;font-variant-numeric:tabular-nums}
.truth .stack{display:flex;gap:2px;height:14px}
.truth .stack i{border-radius:3px;min-width:3px}
.truth ul{list-style:none;display:flex;flex-wrap:wrap;gap:.5rem 1.4rem;margin:.9rem 0 0;padding:0;font-size:.9rem;color:var(--dim)}
.truth li b{color:var(--ink);font-variant-numeric:tabular-nums}
.truth li i{display:inline-block;width:1.15em;height:1.15em;line-height:1.15em;border-radius:3px;margin-right:.45rem;text-align:center;font-style:normal;font-size:.8em;color:#01071b;font-weight:700}
.trend .v{fill:var(--ink);font-size:15px;font-weight:600}
.trend .x{fill:var(--dim);font-size:12.5px}
.trend rect{rx:3px}
.feed{list-style:none;margin:0;padding:0}
.feed>li{border-top:1px solid var(--line)}
.feed summary{display:grid;grid-template-columns:5.2rem 3.4rem minmax(0,1fr);gap:.7rem;padding:.62rem .2rem;cursor:pointer;
list-style:none;align-items:baseline}
.feed summary::-webkit-details-marker{display:none}
.feed summary:hover{background:rgba(255,255,255,.03)}
.feed summary:focus-visible{outline:2px solid var(--lr);outline-offset:-2px}
.feed time{color:var(--dim);font-size:.85rem;white-space:nowrap}
.feed .what b{font-weight:600}
.feed .what span{color:#b9c5e6}
.feed .in{padding:0 .2rem .8rem 9.8rem;color:#cbd5f0;font-size:.93rem;white-space:pre-line;overflow-wrap:anywhere}
@media (max-width:640px){.feed summary{grid-template-columns:4.6rem minmax(0,1fr)}.feed summary .what{grid-column:1/-1}
.feed .in{padding-left:.2rem}.eff h3{min-height:0}}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 .7rem}
.filters button[aria-pressed="true"]{border-color:#5872c9;background:#1a2a5c}
.notyet{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:.2rem 1.6rem;list-style:none;margin:0;padding:0}
.notyet li{display:flex;justify-content:space-between;gap:1rem;padding:.42rem 0;border-top:1px solid var(--line);font-size:.95rem}
.deep{margin-top:2.6rem;border-top:1px solid var(--line);padding-top:1rem}
.deep>summary{cursor:pointer;font-size:1.05rem;font-weight:600;padding:.3rem 0}
h2.q{font-size:1.3rem;letter-spacing:0;text-transform:none;color:var(--ink);font-weight:650;margin:2.6rem 0 .25rem}
.lead1{margin:0 0 1rem;color:var(--dim);font-size:.9rem;max-width:56rem}
</style>
</head>
<body>
<main id="app">
<noscript><p>__NOJS__</p></noscript>
</main>
<script type="application/json" id="mind-data">__DATA__</script>
<script type="application/json" id="mind-text">__TEXT__</script>
<script>
(function(){
"use strict";
var DATA=JSON.parse(document.getElementById("mind-data").textContent);
var T=JSON.parse(document.getElementById("mind-text").textContent);
var SERVED=__SERVED__;
var LANG="__LANG__";
var SEL=null;
// node centres on the drawn outline (the fallback when the painted brain is not there)
var POS={dlpfc:[212,148],frontopolar:[124,228],ofc:[178,318],acc:[300,204],striatum:[358,264],
thalamus:[432,252],hippocampus:[392,332],temporal:[262,366],parietal:[548,140],tpj:[528,262],
cerebellum:[598,402],vta:[462,326],lc:[480,388]};
// node centres on the painted brain (1200 x 800), by region
var PAINTED={dlpfc:[406,195],hippocampus:[531,461],temporal:[414,469],striatum:[500,344],thalamus:[617,344],
cerebellum:[789,508],parietal:[789,195],acc:[438,258],tpj:[813,344],ofc:[313,367],frontopolar:[258,313],
lc:[652,484],vta:[648,426]};
// where each painted node's short label goes, pointing away from the inner structures: [dx, dy, anchor]
// (only the nodes on the cortex and cerebellum get one; the inner, gold structures stay uncovered)
var LEAD={dlpfc:[0,-36,"middle"],parietal:[0,-36,"middle"],frontopolar:[-34,7,"end"],ofc:[-34,7,"end"],
temporal:[-30,40,"end"],tpj:[34,7,"start"],cerebellum:[34,36,"start"]};
var BRAIN=T.brain||"";
var PART={LR:"var(--lr)",COL:"var(--col)",scnc:"var(--scnc)"};
var SHAPE={works:"✓",partial:"◐",fails:"✕",unused:"○",unclear:"?",unmeasured:"·"};
var ORDER=["works","partial","fails","unused","unclear","unmeasured"];
function t(k){return (T.ui[LANG]||{})[k]||k;}
function L(o){if(o==null)return "";if(typeof o==="string")return o;return o[LANG]||o.en||o.tr||"";}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",
">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function num(v){if(v==null)return "—";if(typeof v!=="number")return esc(v);
return new Intl.NumberFormat(LANG==="tr"?"tr-TR":"en-US",{maximumFractionDigits:v<10&&v%1?3:1}).format(v);}
function when(iso,dateOnly){if(!iso)return "—";var d=new Date(/^\d{4}-\d\d-\d\d$/.test(iso)?iso+"T12:00:00":iso);if(isNaN(d))return esc(iso);
var o=dateOnly?{year:"numeric",month:"short",day:"numeric"}:{year:"numeric",month:"short",day:"numeric",
hour:"2-digit",minute:"2-digit"};return d.toLocaleString(LANG==="tr"?"tr-TR":"en-GB",o);}
function label(k){var l=T.labels[k];return l?(LANG==="tr"?l[0]:l[1]):k;}
function stat(s){return (T.status[s]||{})[LANG]||s;}
function badge(s){return '<span class="badge" style="color:var(--'+s+')"><span aria-hidden="true">'+SHAPE[s]+
'</span>'+esc(stat(s))+'</span>';}
function value(m){
if(!m)return '<span class="small">'+t("missing")+'</span>';
if(m.status==="missing")return '<span class="small">'+t("missing")+'</span>';
if(m.status==="unmeasured"||m.value==null)return '<span class="small">'+t("unmeasured_v")+'</span>';
var v=m.value;
if(typeof v==="object"){var ks=Object.keys(v).sort(function(a,b){return v[b]-v[a];});
return ks.length?ks.slice(0,6).map(function(k){return esc(k)+": "+num(v[k]);}).join(" · "):t("none");}
if(m.unit==="time")return when(v);
if(m.unit==="state")return esc(t(v));
if(m.unit==="share")return (LANG==="tr"?"%":"")+num(Math.round(v*1000)/10)+(LANG==="tr"?"":"%");
var u=T.units[m.unit];return num(v)+' <span class="small">'+esc(u?(LANG==="tr"?u[0]:u[1]):m.unit)+'</span>';}
function blindTag(m){return m&&m.blind?'<span class="tag blind">'+t("blind")+", "+t("up_to")+" "+
when(DATA.blind.from,true)+'</span>':"";}
function sources(m){return (m.source||[]).map(esc).join("<br>");}
function pulsing(x){return x.live.some(function(k){var m=DATA.metrics[k];return m&&m.active_24h&&!m.blind;});}

function nodes(pos,r,lead){var a=DATA.aims,s="";
["LR","COL","scnc"].forEach(function(p){var ns=a.filter(function(x){return x.part===p;});
for(var i=1;i<ns.length;i++){var p0=pos[ns[i-1].region],p1=pos[ns[i].region],mx=(p0[0]+p1[0])/2,
my=(p0[1]+p1[1])/2-r*1.6;s+='<path class="tract" stroke="'+PART[p]+'" d="M'+p0[0]+' '+p0[1]+'Q'+mx+' '+my+' '+
p1[0]+' '+p1[1]+'"/>';}});
a.forEach(function(x){var p=pos[x.region],hollow=["unused","unmeasured","unclear"].indexOf(x.status)>=0,
fill=hollow?"#01071b":"var(--"+x.status+")",pulse=pulsing(x);
s+='<g class="node'+(hollow?" hollow":"")+(pulse?" pulse":"")+(SEL===x.id?" sel":"")+'" data-id="'+x.id+
'" tabindex="0" role="button" aria-label="'+x.id+". "+esc(L(x.aim))+", "+esc(stat(x.status))+'">';
s+='<title>'+x.id+". "+esc(L(x.aim))+" · "+esc(stat(x.status))+'</title>';
s+='<circle cx="'+p[0]+'" cy="'+p[1]+'" r="'+(r*1.55)+'" fill="transparent"/>';
s+='<circle class="halo" cx="'+p[0]+'" cy="'+p[1]+'" r="'+r+'" fill="none" stroke="'+PART[x.part]+'" '+
'stroke-width="2" stroke-opacity="'+(pulse?".7":"0")+'"/>';
s+='<circle class="selring" cx="'+p[0]+'" cy="'+p[1]+'" r="'+(r*1.32)+'"/>';
s+='<circle class="ring" cx="'+p[0]+'" cy="'+p[1]+'" r="'+r+'" fill="'+fill+'" stroke="'+PART[x.part]+'"'+
(x.status==="unmeasured"?' stroke-dasharray="2 4"':x.status==="unused"?' stroke-dasharray="7 4"':'')+'/>';
s+='<text x="'+p[0]+'" y="'+(p[1]+r*.33)+'" text-anchor="middle">'+x.id+'</text>';
if(lead&&lead[x.region]){var q=lead[x.region];s+='<text class="lead" x="'+(p[0]+q[0])+'" y="'+(p[1]+q[1])+
'" text-anchor="'+q[2]+'" aria-hidden="true">'+esc(stat(x.status))+'</text>';}
s+='</g>';});return s;}
function notes(){return '<div class="notes"><p>'+esc(t("analogy_note"))+'</p><p>'+esc(t("pulse_note"))+
'</p></div>';}
function brain(){
if(BRAIN)return '<svg class="brain painted" viewBox="0 0 1200 800" role="group" aria-label="'+esc(t("title"))+
'"><image href="'+BRAIN+'" x="0" y="0" width="1200" height="800"/>'+nodes(PAINTED,22,LEAD)+'</svg>'+notes();
var s='<svg class="brain" viewBox="60 40 680 480" role="group" aria-label="'+esc(t("title"))+'">';
s+='<defs><radialGradient id="glass" cx="45%" cy="40%" r="70%"><stop offset="0" stop-color="#2a3f7a" '+
'stop-opacity=".35"/><stop offset="1" stop-color="#0a1024" stop-opacity="0"/></radialGradient></defs>';
s+='<path class="cortex" fill="url(#glass)" d="M118 298C78 220 104 122 214 84C318 48 470 44 572 84C662 120 '+
'712 200 694 278C684 320 652 344 612 350L556 346C520 360 482 398 422 414C340 432 252 422 210 386C180 360 '+
'148 338 118 298Z"/>';
['M228 300C300 278 382 268 472 286','M424 58C412 120 392 182 382 262','M384 62C370 120 352 176 344 248',
'M466 66C452 124 434 184 424 262','M170 150C220 130 280 118 340 112','M150 220C200 200 260 190 330 186',
'M236 352C300 336 380 330 470 330','M520 92C560 130 600 170 640 230','M486 300C540 296 600 304 660 300',
'M610 350C626 320 650 296 690 282'].forEach(function(d){s+='<path class="sulcus" d="'+d+'"/>';});
s+='<path class="cb" d="M502 366C522 340 640 334 672 370C692 400 652 442 592 442C540 442 500 416 502 366Z"/>';
['M516 384C560 370 620 368 666 380','M520 402C566 392 624 392 664 400','M532 420C572 414 616 414 650 420']
.forEach(function(d){s+='<path class="sulcus" d="'+d+'"/>';});
s+='<path class="cb" d="M446 372C450 412 454 452 458 506L500 506C500 456 504 414 512 362Z"/>';
s+='<path class="inner" d="M252 236C290 170 482 156 548 222C520 196 470 182 400 184C330 186 280 206 252 236Z"/>';
s+='<path class="inner" d="M270 232C310 190 470 180 530 226"/>';
s+='<path class="inner" d="M330 226C340 200 402 194 442 214C472 234 480 270 470 300"/>';
s+='<ellipse class="inner" cx="360" cy="266" rx="36" ry="22"/>';
s+='<ellipse class="inner" cx="432" cy="254" rx="38" ry="24"/>';
s+='<path class="inner" d="M326 344C366 318 432 318 482 332C470 344 420 344 372 350Z"/>';
s+='<ellipse class="inner" cx="464" cy="328" rx="22" ry="17"/>';
s+='<ellipse class="inner" cx="480" cy="388" rx="25" ry="21"/>';
[["cingulate",360,176],["thalamus",432,232],["striatum",334,292],["hippocampus",300,354],["midbrain",492,318],
["pons",512,394],["cerebellum",640,432]].forEach(function(x){s+='<text class="lbl" x="'+x[1]+'" y="'+x[2]+
'">'+x[0]+'</text>';});
return s+nodes(POS,13,null)+'</svg>'+notes();}

function chips(){var c={};DATA.aims.forEach(function(x){c[x.status]=(c[x.status]||0)+1;});
return '<div class="chips">'+ORDER.filter(function(s){return c[s];}).map(function(s){
return '<span class="chip" style="--c:var(--'+s+')"><span aria-hidden="true">'+SHAPE[s]+'</span><b>'+c[s]+
'</b>'+esc(stat(s))+'</span>';}).join("")+'</div>';}

function overview(){var h='';
["LR","COL","scnc"].forEach(function(p){var ns=DATA.aims.filter(function(x){return x.part===p;});
h+='<section class="group"><h3 class="part-'+p+'">'+esc(p)+'<span>'+esc(t("part_"+p))+'</span></h3><ul>';
ns.forEach(function(x){h+='<li><button class="aimbtn" data-id="'+x.id+'"><span class="n" style="border-color:'+
PART[p]+'">'+x.id+'</span><span class="a">'+esc(L(x.aim))+'</span>'+badge(x.status)+'</button></li>';});
h+='</ul></section>';});
if(!DATA.scorecard)h+='<p class="small">'+esc(t("no_card_hint"))+'</p>';
return h;}

function card(){
var x=DATA.aims.filter(function(a){return a.id===SEL;})[0];
if(!x)return overview();
var h='<div class="card"><button id="closecard" class="back">← '+esc(t("all_aims"))+'</button>'+
'<div class="cardhead"><span class="n part-'+x.part+'">'+x.id+'</span><div><h3>'+esc(L(x.aim))+'</h3>'+
'<div class="sub"><span class="part-'+x.part+'">'+esc(x.part)+'</span> · '+esc(t("part_"+x.part))+' · '+
badge(x.status)+'</div></div></div><dl>';
h+='<dt>'+t("last")+'</dt><dd>'+(x.on_card?esc(L(x.measured)||L(x.status_text)||stat(x.status))+
(x.measured_on?' <span class="small">('+esc(x.measured_on)+')</span>':''):esc(t("no_card")))+'</dd>';
h+='<dt>'+t("yardstick")+'</dt><dd>'+esc(L(x.yardstick))+'</dd>';
h+='<dt>'+t("analogy")+'</dt><dd>'+esc(L(x.analogy))+'</dd>';
if(x.evidence)h+='<dt>'+t("evidence")+'</dt><dd class="small">'+esc(typeof x.evidence==="string"?x.evidence:
JSON.stringify(x.evidence))+'</dd>';
h+='</dl><h4>'+t("live")+'</h4>';
if(!x.live.length)h+='<p class="small">'+esc(t("no_live"))+'</p>';
x.live.forEach(function(k){var m=DATA.metrics[k];h+='<div class="live"><div class="k"><span>'+esc(label(k))+
'</span>'+blindTag(m)+'</div><div class="v">'+value(m)+'</div><div class="small">'+t("how")+': '+esc(L(m.how))+
'</div><div class="small">'+t("source")+': '+sources(m)+'</div>'+(m.as_of?'<div class="small">'+t("newest")+': '+
when(m.as_of)+'</div>':'')+'</div>';});
return h+'</div>';}

function table(){
var h='<div class="tablewrap"><table><thead><tr><th>#</th><th>'+t("part")+'</th><th>'+t("aim")+'</th><th>'+
t("status")+'</th><th>'+t("last")+'</th><th>'+t("live")+'</th></tr></thead><tbody>';
DATA.aims.forEach(function(x){h+='<tr class="aimrow" data-id="'+x.id+'"><td>'+x.id+'</td><td class="part-'+x.part+
'">'+esc(x.part)+'</td><td>'+esc(L(x.aim))+'</td><td>'+badge(x.status)+'</td><td>'+(x.on_card?
esc(L(x.measured)||L(x.status_text)||"")+(x.measured_on?' <span class="small">'+esc(x.measured_on)+'</span>':''):
'<span class="small">'+esc(t("no_card"))+'</span>')+'</td><td class="small">'+(x.live.length?x.live.map(
function(k){var m=DATA.metrics[k];return esc(label(k))+": "+value(m);}).join("<br>"):esc(t("unmeasured_v")))+
'</td></tr>';});
var c=DATA.scorecard;
h+='</tbody></table></div>';
if(DATA.blind&&DATA.blind.active)h+='<p class="small">'+esc(t("live"))+': '+esc(t("blind"))+", "+t("up_to")+" "+
when(DATA.blind.from,true)+'.</p>';
if(c&&c.path)h+='<p class="small">'+t("card_from")+': '+esc(c.path)+(c.as_of?' · '+esc(c.as_of):'')+'</p>';
return h;}

function days(from,to){var out=[],d=new Date(from+"T12:00:00"),e=new Date(to+"T12:00:00");
while(d<=e&&out.length<400){out.push(d.getFullYear()+"-"+("0"+(d.getMonth()+1)).slice(-2)+"-"+
("0"+d.getDate()).slice(-2));d.setDate(d.getDate()+1);}return out;}
function localDay(iso){var d=new Date(iso);return d.getFullYear()+"-"+("0"+(d.getMonth()+1)).slice(-2)+"-"+
("0"+d.getDate()).slice(-2);}
function chart(title,keys,colors){
var ms=keys.map(function(k){return DATA.metrics[k];});
var h='<div class="chart panel"><h4>'+esc(title)+'</h4>';
var have=ms.filter(function(m){return m&&m.series&&m.series.length;});
if(!have.length){var m0=ms[0];return h+'<p class="small">'+(m0&&m0.status==="missing"?t("missing"):
t("no_series"))+'</p><p class="small">'+t("source")+': '+(m0?sources(m0):"")+'</p></div>';}
var all=[];have.forEach(function(m){m.series.forEach(function(p){all.push(p[0]);});});all.sort();
var blind=ms.some(function(m){return m&&m.blind;});
var last=all[all.length-1];
if(blind)last=localDay(DATA.generated);
var ds=days(all[0],last),W=300,Hh=90,n=ds.length,bw=W/n,max=0,maps=have.map(function(m){var o={};
m.series.forEach(function(p){o[p[0]]=p[1];if(p[1]>max)max=p[1];});return o;});
var s='<svg viewBox="0 0 '+W+' '+(Hh+16)+'" role="img" aria-label="'+esc(title)+'">';
if(blind){var bi=ds.indexOf(localDay(DATA.blind.from));if(bi<0)bi=n;s+='<rect x="'+(bi*bw)+'" y="0" width="'+
Math.max(0,W-bi*bw)+'" height="'+Hh+'" fill="var(--blind)" opacity=".7"/><text class="axis" x="'+(Math.min(bi*bw,
W-40)+2)+'" y="10">'+esc(t("blind"))+'</text>';}
maps.forEach(function(o,j){var w=bw/maps.length;ds.forEach(function(d,i){var v=o[d];if(v==null||!max)return;
var y=Hh-v/max*(Hh-12);s+='<rect x="'+(i*bw+j*w+.3)+'" y="'+y+'" width="'+Math.max(.6,w-.6)+'" height="'+
(Hh-y)+'" fill="'+colors[j]+'"><title>'+d+": "+num(v)+'</title></rect>';});});
s+='<line x1="0" y1="'+Hh+'" x2="'+W+'" y2="'+Hh+'" stroke="var(--line)"/><text class="axis" x="0" y="'+(Hh+12)+
'">'+ds[0]+'</text><text class="axis" x="'+W+'" y="'+(Hh+12)+'" text-anchor="end">'+ds[n-1]+'</text>'+
'<text class="axis" x="2" y="20">'+num(max)+'</text></svg>';
h+=s+'<div class="tot">'+have.map(function(m,j){var k=keys[ms.indexOf(m)];return '<span style="color:'+colors[j]+
'">■</span> '+esc(label(k))+": "+value(m);}).join(" · ")+' '+blindTag(have[0])+'</div>';
var w0=have[0].window;h+='<div class="small">'+t("window")+': '+(w0?when(w0.from,true)+" → "+when(w0.to,true):
"—")+'</div><div class="small">'+t("source")+': '+sources(have[0])+'</div>';
return h+'</div>';}

function vitals(){return '<div class="charts">'+
chart(t("c_sessions"),["sessions_active"],["var(--lr)"])+chart(t("c_compactions"),["compactions"],["var(--lr)"])+
chart(t("c_context"),["context_median"],["var(--lr)"])+chart(t("c_rules"),["rules_added"],["var(--lr)"])+
chart(t("c_reminders"),["cue_reminders"],["var(--lr)"])+chart(t("c_claims"),["claims_caught"],["var(--col)"])+
chart(t("c_intent"),["intent_looks","intent_turned_back"],["var(--col)","var(--fails)"])+
chart(t("c_preds"),["pred_held","pred_missed"],["var(--works)","var(--fails)"])+
chart(t("c_streaks"),["streak2","streak3"],["var(--scnc)","var(--fails)"])+'</div>';}

function srcs(){var h='<div class="tablewrap"><table><thead><tr><th>'+t("source")+'</th><th>'+t("rows")+
'</th><th>'+t("newest")+'</th></tr></thead><tbody>';
DATA.sources.forEach(function(s){h+='<tr><td class="small">'+esc(s.path)+(s.skipped_outside?' ('+
s.skipped_outside+' '+t("files")+' '+t("skipped")+')':'')+'</td><td>'+(s.only_newest?'<span class="small">'+
t("only_newest")+'</span>':num(s.rows)+(s.kind==="transcripts"?" "+t("files"):""))+(s.blind?' <span class="tag '+
'blind">'+t("blind")+", "+t("up_to")+" "+when(DATA.blind.from,true)+'</span>':'')+'</td><td>'+(s.only_newest?"—":
s.blind&&s.kind==="transcripts"?t("blind"):when(s.newest))+'</td></tr>';});
h+='</tbody></table></div>';
h+='<h2>'+t("not_found")+'</h2>'+(DATA.missing.length?'<ul class="small">'+DATA.missing.map(function(p){
return '<li>'+esc(p)+'</li>';}).join("")+'</ul>':'<p class="small">'+t("none")+'</p>');return h;}

// ---- the opening: what was done, what was measured
var PERIOD=7,PARTF="",SHOWN=12,OPEN={},DEEP=false;
var HUB={LR:[560,505],COL:[455,235],scnc:[268,372]};
function kind(k){var x=T.kinds[k];return x?(LANG==="tr"?x[0]:x[1]):k;}
function since(){if(!PERIOD)return "";return new Date(new Date(DATA.generated)-PERIOD*864e5).toISOString().slice(0,19)+"Z";}
function tally(){var s=since(),o={};["LR","COL","scnc"].forEach(function(p){o[p]={n:0,rows:0,k:{},f:{}};});
DATA.helps.ticks.forEach(function(r){if(s&&r[0]<=s)return;var p=o[r[1]];if(!p)return;p.n+=r[3];p.rows++;p.k[r[2]]=(p.k[r[2]]||0)+r[3];
p.f[r[2]]=r[4];});return o;}
function seg(){return '<div class="seg" role="group">'+[7,30,0].map(function(p){return '<button data-p="'+p+'" aria-pressed="'+
(PERIOD===p)+'">'+esc(t("p"+p))+'</button>';}).join("")+'</div>';}
function hubs(o){var day=new Date(new Date(DATA.generated)-864e5).toISOString();
var s='<svg viewBox="150 70 900 700" role="group" aria-label="'+esc(t("h1v"))+'"><defs>';
["LR","COL","scnc"].forEach(function(p){s+='<radialGradient id="g'+p+'"><stop offset="0" stop-color="'+PART[p]+
'" stop-opacity=".85"/><stop offset="1" stop-color="'+PART[p]+'" stop-opacity="0"/></radialGradient>';});s+='</defs>';
if(BRAIN)s+='<image href="'+BRAIN+'" x="0" y="0" width="1200" height="800"/>';
["LR","COL","scnc"].forEach(function(p){var c=HUB[p],n=o[p].n,on=DATA.helps.events.some(function(e){return e.part===p&&e.at>=day;});
s+='<g class="hub'+(on?" pulse":"")+'" data-part="'+p+'" tabindex="0" role="button" aria-label="'+p+": "+n+" "+esc(t("times"))+'">';
if(n)s+='<circle cx="'+c[0]+'" cy="'+c[1]+'" r="'+(80+Math.min(50,n*1.2))+'" fill="url(#g'+p+')"/>';
s+='<circle class="halo" cx="'+c[0]+'" cy="'+c[1]+'" r="46" fill="none" stroke="'+PART[p]+'" stroke-width="2" opacity="0"/>';
s+='<circle class="edge" cx="'+c[0]+'" cy="'+c[1]+'" r="46" fill="#01071b" fill-opacity=".86" stroke="'+PART[p]+
'" stroke-width="3.5"'+(n?"":' stroke-dasharray="7 6"')+'/>';
s+='<text class="n1" x="'+c[0]+'" y="'+(c[1]+15)+'" text-anchor="middle"'+(n>999?' style="font-size:32px"':'')+'>'+n+'</text>';
s+='<text class="n2" x="'+c[0]+'" y="'+(c[1]+78)+'" text-anchor="middle" fill="'+PART[p]+'">'+p+'</text></g>';});return s+'</svg>';}
function parts(o){var hid=DATA.blind&&DATA.blind.active;return ["LR","COL","scnc"].map(function(p){var x=o[p],ks=Object.keys(x.k).sort(function(a,b){return x.k[b]-x.k[a];});
var h='<div class="part"><div class="h"><b class="part-'+p+'">'+p+'</b><span>'+esc(t("role_"+p))+'</span><span class="cnt">'+x.n+'</span></div>';
if(ks.length)h+='<ul>'+ks.map(function(k){return '<li title="'+esc(t("src1")+": "+x.f[k])+'"><span>'+esc(kind(k))+'</span><span>'+num(x.k[k])+'</span></li>';}).join("")+'</ul>';
else h+='<p>'+esc(t("nothing"))+'</p>';
if(p==="COL"&&!hid){var m=DATA.metrics.reader_looks,rd=DATA.helps.read,s=since();if(m&&m.status!=="missing")h+='<p>'+(rd.length?
esc(t("readerN"))+" "+num(rd.filter(function(a){return !s||a>s;}).length):esc(t("reader0")))+'</p>';}
if(p==="scnc"&&!hid){var q=since(),na=DATA.helps.asks.filter(function(a){return !q||a>q;}).length;
if(na)h+='<p>'+esc(t("asksN"))+" "+num(na)+" "+esc(t("times"))+'</p>';}
if(hid)h+='<p>'+esc(t("hidden"))+" "+when(DATA.blind.from,true)+'</p>';
return h+'</div>';}).join("");}
function effects(){return '<h2 class="q">'+esc(t("effects"))+'</h2><p class="lead1">'+esc(t("effects_note"))+'</p><div class="effs">'+
DATA.effects.map(function(e){var h='<div class="eff panel"><p class="verdict"><i style="color:var(--'+(e.shown?(e.small?"partial":"works"):"unclear")+
')" aria-hidden="true">'+(e.shown?"✓":"?")+'</i><span class="part-'+e.part+'">'+e.part+'</span> · '+esc(t(e.shown?(e.small?"small":"yes"):"no"))+
(e.shown&&e.better==="down"?" ("+esc(t("less"))+")":"")+'</p><h3>'+esc(L(e.title))+'</h3>';
if(e.without!=null){var top=Math.max(e.of||0,e.without,e["with"]);[["base",e.without,"#5f6f9c"],["by",e["with"],PART[e.part]]].forEach(
function(r){h+='<div class="row"><b>'+(e.better==="up"?r[1]+" / "+e.of:r[1])+'</b>'+esc(L(e[r[0]]))+'</div><div class="bar" style="width:'+
(100*r[1]/top)+'%;background:'+r[2]+'"></div>';});}
return h+'<p class="foot">'+esc(L(e.note))+'. '+when(e.on,true)+'</p></div>';}).join("")+'</div>';}
function work(){return (DATA.cards||[]).map(function(c){var h='<section class="panel work"><header><h2>'+esc(c.name)+'</h2>';
if(c.failed)return h+'</header><p>'+esc(t("card_failed"))+'</p></section>';
var row=function(k,v){return '<dt>'+esc(k)+'</dt><dd>'+v+'</dd>';},list=function(a){return (a||[]).length?a.map(esc).join("<br>"):esc(t("card_none"));};
h+='<time>'+esc(t("card_at"))+": "+esc(c.at)+'</time></header>'+(c.goal?'<p class="goal"><b>'+esc(t("card_goal"))+':</b> '+esc(c.goal)+'</p>':"");
h+='<dl class="now">'+c.where.map(function(w){return row(w.what,esc(w.is));}).join("")+'</dl><dl>';var n=c.changed||{};
if(n.count)h+=row(t("card_changed"),num(n.count)+" "+esc(t("card_commits"))+'<small>'+(n.last||[]).map(esc).join("<br>")+'</small>');
h+=row(t("card_blocked"),list(c.blocked));
if(c.next)h+=row(t("card_next"),esc(c.next)+(c.next_at?'<small>'+esc(t("card_written"))+": "+esc(c.next_at)+'</small>':""));
return h+row(t("card_yours"),list(c.yours))+'</dl></section>';}).join("");}
function truth(){if(DATA.blind&&DATA.blind.active)return "";var s=since(),k={clean:0,misled:0,caught:0,unread:0};
(DATA.helps.truth||[]).forEach(function(r){if(!s||r[0]>s)k[r[1]]++;});var read=k.clean+k.misled+k.caught,all=read+k.unread;if(!all)return "";
var rows=[["clean","var(--works)","✓"],["caught","var(--col)","↩"],["misled","var(--fails)","✕"],["unread","#5f6f9c","?"]].filter(function(r){return k[r[0]];});
return '<h2 class="q">'+esc(t("truth"))+'</h2><p class="lead1">'+esc(t("truth_note"))+'</p><div class="panel truth"><p class="big"><b>'+
num(k.clean)+' / '+num(read)+'</b> '+esc(t("truth_of"))+'</p><div class="stack" role="img" aria-label="'+esc(rows.map(function(r){
return t("truth_"+r[0])+": "+k[r[0]];}).join(", "))+'">'+rows.map(function(r){return '<i style="flex:'+k[r[0]]+' 1 0;background:'+r[1]+
'"></i>';}).join("")+'</div><ul>'+rows.map(function(r){return '<li><i style="background:'+r[1]+'" aria-hidden="true">'+r[2]+'</i>'+
esc(t("truth_"+r[0]))+' <b>'+num(k[r[0]])+'</b></li>';}).join("")+'</ul></div>';}
function trend(){var w=DATA.helps.trend.filter(function(r){return r.messages>=30;});if(w.length<2)return "";
var thin=window.innerWidth<640;if(thin)w=w.slice(-6);
var v=w.map(function(r){return 100*r.corrections/r.messages;}),max=Math.max.apply(null,v),W=thin?380:1000,H=thin?170:210,n=w.length,bw=Math.min(84,W/n*.62);
var s='<svg viewBox="0 0 '+W+' '+(H+34)+'" role="img" aria-label="'+esc(t("trend"))+'">';
w.forEach(function(r,i){var x=(i+.5)*W/n,h=Math.max(2,v[i]/max*(H-34)),d=when(r.week,true).replace(/\s*\d{4}$/,"");
s+='<g><title>'+esc((LANG==="tr"?d+" "+t("week"):t("week")+" "+d)+": "+r.corrections+" "+t("fixes")+" / "+r.messages+" "+t("msgs"))+
'</title><rect x="'+(i*W/n)+'" y="0" width="'+(W/n)+'" height="'+H+'" fill="transparent"/><rect x="'+(x-bw/2)+'" y="'+(H-h)+'" width="'+bw+
'" height="'+h+'" fill="#6f8fe8"/><text class="v" x="'+x+'" y="'+(H-h-8)+'" text-anchor="middle">'+num(Math.round(v[i]*10)/10)+
'</text><text class="x" x="'+x+'" y="'+(H+20)+'" text-anchor="middle">'+esc(d)+'</text></g>';});
s+='<line x1="0" x2="'+W+'" y1="'+H+'" y2="'+H+'" stroke="var(--line)"/></svg>';
return '<h2 class="q">'+esc(t("trend"))+'</h2><p class="lead1">'+esc(t("trend_note"))+'</p><div class="panel trend">'+s+'</div>';}
function feed(){var s=since(),ev=DATA.helps.events.filter(function(e){return (!s||e.at>s)&&(!PARTF||e.part===PARTF);});
var h='<h2 class="q" id="feed">'+esc(t("feed"))+'</h2><p class="lead1"></p><div class="filters">'+["","LR","COL","scnc"].map(function(p){
return '<button data-f="'+p+'" aria-pressed="'+(PARTF===p)+'">'+(p||esc(t("all")))+'</button>';}).join("")+'</div>';
var tot=0,o=tally();["LR","COL","scnc"].forEach(function(p){if(!PARTF||p===PARTF)tot+=o[p].rows;});
if(tot>ev.length)h+='<p class="small">'+esc(t("newest1"))+": "+num(ev.length)+" / "+num(tot)+'</p>';
if(!ev.length)return h+(tot?"":'<p class="small">'+esc(t("noevents"))+'</p>');
h+='<ul class="feed">'+ev.slice(0,SHOWN).map(function(e){var id=e.at+e.kind+e.text,d=when(e.at,true).replace(/\s*\d{4}$/,"");
return '<li><details data-id="'+esc(id)+'"'+(OPEN[id]?" open":"")+'><summary><time>'+esc(d)+'</time><span class="part-'+e.part+'">'+e.part+
'</span><span class="what"><b>'+esc(kind(e.kind))+(e.n>1?" ("+e.n+")":"")+(e.kind==="late"&&e.more?" ("+esc(e.more)+" "+esc(t("days"))+")":"")+'</b>'+(e.text?' <span>'+esc(e.text)+'</span>':'')+
'</span></summary><div class="in">'+(e.more&&e.kind!=="late"?esc(e.more)+"\n":"")+'<span class="small">'+esc(when(e.at))+" · "+esc(t("src1"))+": "+
esc(e.source)+'</span></div></details></li>';}).join("")+'</ul>';
return h+(ev.length>SHOWN?'<p><button id="morebtn">'+esc(t("more"))+" ("+(ev.length-SHOWN)+')</button></p>':'');}
function notyet(){var a=DATA.aims.filter(function(x){return x.on_card&&["fails","unused","unclear"].indexOf(x.status)>=0;});
if(!a.length)return "";return '<h2 class="q">'+esc(t("notyet"))+'</h2><p class="lead1">'+esc(t("notyet_note"))+'</p><ul class="notyet">'+
a.map(function(x){return '<li><span><span class="part-'+x.part+'">'+x.part+'</span> · '+esc(L(x.aim))+'</span>'+badge(x.status)+'</li>';})
.join("")+'</ul>';}

function render(){
var m=DATA.metrics,hb=m.heartbeat,o=tally(),h='<header class="top"><div><div class="eyebrow">'+esc(t("eyebrow"))+
'</div><h1>'+esc(t("h1v"))+'</h1><p class="sub">'+esc(t("sub"))+'</p></div><div class="meta">'+seg()+'<button id="lang">'+
esc(t("lang"))+'</button></div></header>';
if(DATA.blind&&DATA.blind.active)h+='<div class="band" role="note"><b>'+t("blind")+'</b>'+(L(DATA.blind.note)?": "+esc(L(DATA.blind.note)):".")+
' '+t("blind_opens")+': <b>'+when(DATA.blind.until,true)+'</b>.</div>';
h+=work()+'<div class="first"><div>'+hubs(o)+'</div><div>'+parts(o)+'</div></div>'+(DATA.helps.broken.length?'<p class="small">'+
esc(t("broken"))+" "+DATA.helps.broken.map(esc).join("; ")+'</p>':"")+truth()+effects()+trend()+feed()+notyet();
h+='<details class="deep"'+(DEEP?" open":"")+'><summary>'+esc(t("everything"))+'</summary><div class="meta" style="margin:.8rem 0"><span>'+
t("generated")+': <b>'+when(DATA.generated)+'</b></span><span>'+t("heartbeat")+': <b>'+(hb&&hb.status==="ok"?
num(hb.value)+" "+t("min_ago"):t("missing"))+'</b></span>';
if(m.health)h+='<span>'+t("health")+': <b style="color:var(--'+(m.health.value==="up"?"works":"fails")+')">'+
value(m.health)+'</b></span>';
h+='</div>'+chips()+'<p class="prov">'+esc(t("prov"))+' '+
esc(SERVED?t("served_page"):t("file_page"))+'</p><div class="grid"><div class="panel'+(BRAIN?' brainbox':'')+'">'+brain()+
'</div><div class="panel" id="card" aria-live="polite">'+card()+'</div></div><h2>'+t("scorecard")+'</h2>'+table()+'<h2>'+t("vitals")+
'</h2>'+vitals()+'<h2>'+t("sources")+'</h2>'+srcs()+'</details><footer>Living Runtime · mind '+esc(T.version||"")+" · "+
t("generated")+" "+when(DATA.generated)+'</footer>';
var f=focusKey();document.getElementById("app").innerHTML=h;document.documentElement.lang=LANG;document.title=t("title");
wire();if(f){var g=document.querySelector(f);if(g&&g.focus)g.focus({preventScroll:true});}}
function focusKey(){var a=document.activeElement;if(!a||a===document.body)return "";if(a.id)return "#"+a.id;
var d=a.tagName==="SUMMARY"?a.parentNode:a,tail=d===a?"":">summary",k=["data-p","data-f","data-part","data-id"].filter(function(n){
return d.hasAttribute&&d.hasAttribute(n);})[0];if(!k)return a.tagName==="SUMMARY"?"details.deep>summary":"";
return d.tagName.toLowerCase()+"["+k+'="'+CSS.escape(d.getAttribute(k))+'"]'+tail;}
var WIDE=window.innerWidth<640;window.addEventListener("resize",function(){var x=window.innerWidth<640;if(x!==WIDE){
WIDE=x;render();}});
function pick(id,from){SEL=id;render();var c=document.getElementById("card");
if(c&&c.scrollIntoView&&from!=="node")c.scrollIntoView({block:"nearest"});
var f=from==="node"?document.querySelector('.node[data-id="'+id+'"]'):document.getElementById("closecard");
if(f&&f.focus)f.focus({preventScroll:from==="node"});
if(from==="node"&&c&&c.getBoundingClientRect().top>window.innerHeight-80)c.scrollIntoView({block:"start"});}
function wire(){
Array.prototype.forEach.call(document.querySelectorAll(".node"),function(g){var id=+g.getAttribute("data-id");
g.addEventListener("click",function(){pick(id,"node");});g.addEventListener("keydown",function(e){
if(e.key==="Enter"||e.key===" "){e.preventDefault();pick(id,"node");}});});
Array.prototype.forEach.call(document.querySelectorAll("tr.aimrow,button.aimbtn"),function(r){
r.addEventListener("click",function(){pick(+r.getAttribute("data-id"),"list");});});
var c=document.getElementById("closecard");if(c)c.addEventListener("click",function(){SEL=null;render();});
function each(q,f){Array.prototype.forEach.call(document.querySelectorAll(q),f);}
function hold(f){var y=window.scrollY;f();render();window.scrollTo(0,y);}
each(".seg button",function(b){b.addEventListener("click",function(){hold(function(){PERIOD=+b.getAttribute("data-p");SHOWN=12;});});});
each(".filters button",function(b){b.addEventListener("click",function(){hold(function(){PARTF=b.getAttribute("data-f");SHOWN=12;});});});
each(".hub",function(g){function go(){PARTF=g.getAttribute("data-part");SHOWN=12;render();document.getElementById("feed").scrollIntoView(
{block:"start"});}g.addEventListener("click",go);g.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){
e.preventDefault();go();}});});
each(".feed details",function(d){d.addEventListener("toggle",function(){OPEN[d.getAttribute("data-id")]=d.open;});});
each("details.deep",function(d){d.addEventListener("toggle",function(){DEEP=d.open;});});
var mb=document.getElementById("morebtn");if(mb)mb.addEventListener("click",function(){hold(function(){SHOWN+=30;});});
document.getElementById("lang").addEventListener("click",function(){LANG=LANG==="tr"?"en":"tr";render();});}
render();
if(SERVED)setInterval(function(){fetch("data.json",{cache:"no-store"}).then(function(r){return r.json();})
.then(function(d){var y=window.scrollY;DATA=d;render();window.scrollTo(0,y);}).catch(function(){});},60000);
})();
</script>
</body>
</html>
"""


def _embed(obj) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&",
                                                                                                    "\\u0026")


def brain_uri(path: Path = BRAIN) -> str:
    """The painted brain as a data: URI (it travels inside the page; nothing is fetched), or "" when the file is not
    there, and the page draws its own outline instead."""
    try:
        return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError:
        return ""


def page(data: dict, lang: str = "en", served: bool = False, brain: Path = BRAIN) -> str:
    from . import __version__
    lang = lang if lang in TEXT else "en"
    text = {"ui": TEXT, "status": STATUS, "labels": {k: list(v) for k, v in LABELS.items()},
            "kinds": {k: list(v) for k, v in KINDS.items()},
            "units": {k: list(v) for k, v in UNITS.items()}, "brain": brain_uri(brain), "version": __version__}
    html = TEMPLATE.replace("__NOJS__", TEXT[lang]["nojs"]).replace("__SERVED__", "true" if served else "false")
    html = html.replace("__LANG__", lang).replace("__TEXT__", _embed(text))
    return html.replace("__DATA__", _embed(data))
