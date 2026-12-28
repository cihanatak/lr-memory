"""The differences that were measured, with and without a part, by the author of these plugins. The page shows them under
that name: they are not measurements of this machine. A test that showed no difference is listed as well."""
from __future__ import annotations

EFFECTS = [
    {"part": "LR", "better": "up", "without": 25, "with": 39, "of": 46, "on": "2026-12-29", "shown": True,
     "base": {"tr": "Tek seferlik arama", "en": "One-shot search"}, "by": {"tr": "LR okuyucusuyla", "en": "With the LR reader"},
     "title": {"tr": "Geçmişte konuşulanın kaynağını bulma", "en": "Finding the source of what was said before"},
     "note": {"tr": "46 gerçek soru; iki kör hakem, getirilen kaynak cevabı taşıyor mu diye baktı; p = 0,0005. Önceden yazılan daha sert "
                    "ölçüde 27'ye 17 çıktı, orada eşik 30'du",
              "en": "46 real questions; two blind judges read whether the sources brought back hold the answer; p = 0.0005. By a "
                    "stricter yardstick written down first it was 27 to 17, where 30 was needed"},
     "evidence": "bench/recall"},
    {"part": "LR", "better": "up", "without": 3, "with": 12, "of": 20, "on": "2026-10-28", "shown": True, "small": True,
     "base": {"tr": "Yalnız Claude Code", "en": "Claude Code alone"}, "by": {"tr": "LR ile", "en": "With LR"},
     "title": {"tr": "Dünkü bilgiyi ertesi gün yeni sohbette kullanma", "en": "Using yesterday's facts in a new session"},
     "note": {"tr": "5 kurgu iş zincirinde 20 denetim. Kazancın hepsi bilgide; kısa cevap gibi üslup kurallarında fark yok",
              "en": "20 checks in 5 made-up job chains. All of the gain is in facts; rules of style, such as short answers, show none"},
     "evidence": "bench/cross_session"},
    {"part": "COL", "better": "down", "without": 16, "with": 7, "of": 16, "on": "2026-12-27", "shown": True, "small": True,
     "base": {"tr": "Okuyucudan önce", "en": "Before the reader"}, "by": {"tr": "COL okuyucusundan sonra", "en": "After the COL reader"},
     "title": {"tr": "Bitmiş cevaplarda okuyanı yanıltan cümle", "en": "Misleading sentences in finished answers"},
     "note": {"tr": "Okuyucunun itiraz ettiği 16 gerçek cevap, düzeltmeden önce ve sonra. Azaldı ama kesin değil (p = 0,11)",
              "en": "The 16 real answers the reader objected to, before and after the correction. Fewer, but not certain (p = 0.11)"},
     "evidence": "bench/refute"},
    {"part": "scnc", "better": "up", "without": None, "with": None, "of": None, "on": "2026-12-29", "shown": False,
     "title": {"tr": "Yanlış sebebi baştan yakalama", "en": "Catching a wrong cause early"},
     "note": {"tr": "27 eski teşhiste sınandı: okuyucu ötekilere de yanlış çıkanlar kadar itiraz etti, yani ayıramadı. Bu "
                    "yüzden kurulmadı. scnc, hata ikinci kez gelince başka sebep sormayı sürdürüyor; bunun farkı ölçülemedi",
              "en": "Tried on 27 past diagnoses: the reader objected to the others as often as to the ones later proved wrong, so it "
                    "could not tell them apart. It was not built in. scnc still asks for another cause when a failure comes "
                    "back; no difference from that has been shown"},
     "evidence": "bench/recall"},
]
