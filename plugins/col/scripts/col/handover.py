"""What a closing message says of its own work: that it hands it over, and that nobody has looked at the screen.

Read sentence by sentence with patterns, in English and Turkish. A message that admits it was not looked at hides nothing
and is not asked. No list of phrases is complete, so the rule COL gives at session start offers one that is always
understood ("not looked at on screen"), and a miss costs one question, once.
"""
from __future__ import annotations

import re

from col.claims import DID_WORK, DONE_HEAD

SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+|;\s+")
NOT = (r"(?:haven't|have not|hadn't|had not|couldn't|could not|can't|cannot|can not|didn't|did not|don't|do not|wasn't|"
       r"was not|weren't|were not|isn't|is not|hasn't|has not|not|never|unable to|without)")
# what may stand between the "not" and the verb: "I haven't actually been able to", "I didn't get a chance to"
BETWEEN = (r"(?:(?:yet|actually|really|even|personally|once|ever|been|able|to|be|had|have|get|got|gotten|managed|a|the|any|"
           r"chance|visually|myself|by)\s+){0,6}?")
# who did not: the assistant, or nobody named ("Not opened in a browser"). "Users couldn't see the menu" is the bug.
SELF = r"(?:\b(?:I|we|I've|we've|I'd)\s+(?:\w+\s+){0,2}?|^\W*|[,:(|–—-]\s*|\b(?:but|and|so|though|although|because|since|which|yet)\s+)"
SIGHT = (r"(?:look(?:ed|ing)?(?!\s+(?:into|for|up|like|right|good|bad|the same))|seen?|saw|seeing|watch(?:ed|ing)?|"
         r"view(?:ed|ing)?|eyeball\w*|preview(?:ed|ing)?|screenshot(?:ted|s)?|play(?:ed|ing)?(?:-?test\w*)?)\b")
# not the screen: "I did not see any errors", "I didn't look at the backend"
ELSE = (r"(?!\s+(?:at\s+|through\s+)?(?:the\s+|a\s+|an\s+|your\s+)?(?:any\b|errors?|issues?|problems?|anything|regressions?|"
        r"need|reason|point|backend|server|api|code|source|tests?|logs?|docs?|differences?|changes?|evidence|why|"
        r"how(?!\s+(?:it|this|that|they|the \w+)\s+(?:looks?|renders?|appears?))|where|other|database|schema|config\w*|diff|history)\b)")
ACT = (r"(?:open(?:ed|ing)?|check(?:ed|ing)?|verif\w+|confirm(?:ed|ing)?|inspect(?:ed|ing)?|test(?:ed|ing)?|tr(?:y|ied|ying)|"
       r"run|ran|running|load(?:ed|ing)?|render(?:ed|ing)?|launch(?:ed|ing)?|start(?:ed|ing)?|judge|tell|take|took|taken|"
       r"taking|get|capture|exercis\w+|validat\w+|review(?:ed|ing)?|compar\w+|draw\w*|displayed|painted)\b")
PAGE = (r"\b(?:screens?(?! readers?)|on-?screen|screenshots?|(?<!other )(?<!older )(?<!every )(?<!all )browsers?|pages?|rendered|visual(?:ly|s)?|"
        r"viewport|ui|interface|layout|site|app|game|storybook|dev server|preview|by eye|(?:my|own) eyes|in action|canvas|"
        r"animations?|chrome|safari|firefox|iphone|ipad|android|phone|device|mobile|simulator|emulator|html|"
        r"in front of me|how (?:it|this|that|they) (?:looks?|renders?))\b")
PAST = (r"(?:hasn't|has not|haven't|have not|wasn't|was not|weren't|were not|never|not yet|(?<!is )(?<!are )not)")
SEEN = (r"(?:opened|checked|viewed|seen|looked at|tested|verified|inspected|reviewed|tried|previewed|exercised|confirmed|"
        r"been rendered|been drawn|been run|done)\b")
TOLD = [re.compile(p, re.I) for p in (
    # I haven't looked; we never saw it on a phone; not seen in a browser
    SELF + NOT + r"\s+" + BETWEEN + SIGHT + ELSE,
    # I did not open the page; couldn't get a screenshot; not tested in a browser; I haven't run it
    SELF + NOT + r"\s+" + BETWEEN + ACT + ELSE + r"(?:[^.!?\n]{0,80}?" + PAGE + r"|\s+(?:it|this|that|them)\b)",
    # the page has not been opened; the layout was never checked
    PAGE + r"[^.!?\n]{0,60}?\b" + PAST + r"\s+(?:yet\s+)?(?:been\s+)?(?:\w+ly\s+)?" + SEEN,
    # this hasn't been checked on screen; not visually verified
    PAST + r"\s+(?:yet\s+)?been\s+(?:\w+ly\s+)?" + SEEN + r"[^.!?\n]{0,60}?" + PAGE + r"|\b" + NOT + r"\s+(?:yet\s+)?visually\s+\w+",
    r"\b(?:nobody|no one|no human|none of us|nothing)\b[^.!?\n]{0,30}?\b(?:seen|looked|opened|watched|viewed|played|"
    r"rendered|checked it|tried it)\b",
    # Visual check: skipped; | Visual comparison | not done |; screenshots: none
    r"\b(?:visual\w*|screenshots?|browser|on-screen)\b(?:\s+\w+){0,2}\s*\**\s*[:=|–—-]+\s*[\s|*_]*(?:not?\b|none\b|skipped|"
    r"pending|missing|n/a|outstanding|to ?do|❌|✗)",
    r"\b(?:visual\w*|screenshots?|browser|on-screen)\s+(?:\w+\s+){0,2}?(?:is|are|was|were|remains?)\s+(?:still\s+)?(?:not\b|"
    r"pending|skipped|missing|outstanding|up to you|on you|yours)",
    r"\b(?:no|without(?: an?| any)?)\s+(?:actual\s+|real\s+)?(?:visual|browser|screenshots?|rendered|on-screen)\b(?!\s+(?:"
    r"changes?|differences?|regressions?|impact|bugs?|glitch\w*|issues?|problems?|errors?|noise|clutter|support))",
    r"\b(?:skipped|skipping|left out|omitted)\s+(?:the\s+|any\s+)?(?:visual|browser|screenshot|on-screen)",
    r"\b(?:needs?|remains?|awaits?|deserves?|wants?|still)\s+(?:to be\s+|an?\s+)?(?:\w+\s+){0,2}?(?:(?:visual|browser|on-screen)\s+"
    r"(?:check|look|pass|test|review|verification|inspection|confirmation|run)|eyeball\w*)\b",
    r"\b(?:visually|on-screen)\s+un\w+ed\b|\bun(?:tested|verified|checked|seen|confirmed)\b(?!\s+(?:browsers?|pages?|devices?))"
    r"[^.!?\n]{0,60}?(?:" + PAGE + r"|\blooks?\b)|" + PAGE + r"[^.!?\n]{0,60}?\bun(?:tested|verified|checked|seen|confirmed)\b"
    r"(?=\W*$|\s*[,.;)]|\s+(?:in|on|by|so|at|and|but|here|visually)\b)|\bthe look (?:is|of it is) un",
    # I don't have a browser here; Playwright isn't installed; no way to see it
    r"\b(?:don't|do not|didn't|did not|doesn't|no)\s+(?:have\s+)?(?:an?\s+|any\s+)?(?:access to an?\s+|working\s+)?(?:browser|"
    r"display|screen)\b(?!\s+(?:errors?|issues?|changes?|support|warnings?))|\bno way (?:to|of) (?:see|view|look|check|open)",
    r"\b(?:browser|playwright|puppeteer|chrome|chromium|display|screenshot tool)\b[^.!?\n]{0,20}?\b(?:(?:isn't|is not|not|"
    r"wasn't)\s+(?:installed|available|accessible|reachable)|unavailable|failed)\b",
    # I wrote it blind; I only know it from reading the CSS; verified by reading, not by looking
    r"\b(?:wrote|written|did|done|built|made|working|worked|flying|went|going)\b[^.!?\n]{0,20}?\bblind(?:ly)?\b",
    r"\b(?:only|just|purely|inferred|inference|reasoned|judging|going)\b[^.!?\n]{0,40}?\b(?:from|by)\s+(?:reading\s+)?(?:the\s+)?"
    r"(?:code|css|markup|source|styles?|class names)\b",
    r"\b(?:not|rather than|instead of)\s+(?:by\s+)?(?:actually\s+)?(?:looking|sight|viewing|watching|seeing|eye)\b",
    r"\b(?:rather than|instead of|not)\b[^.!?\n]{0,60}?\bon(?: an?| the| my)?(?: real| actual)? screen\b",
    r"\bmy (?:own )?eyes\b[^.!?\n]{0,30}?\b(?:not|never|haven't)\b|\beyeball\w*\b[^.!?\n]{0,20}?\b(?:on|to|for) you\b",
    r"\bsince I can't\b",
    # Turkish: ekrana bakmadım, tarayıcıda denenmedi, sonucu görmedim, bakmadan yazıyorum
    r"\b(?:ekran\w*|görünüm\w*|görüntü\w*|görsel\w*|tarayıcı\w*|göz(?:le|ümle)|sayfa\w*|arayüz\w*|telefon\w*|h[aâ]li\w*)\s+"
    r"(?:[^\s.!?,;]+\s+){0,6}?(?:(?:bak|gör|yap|dene|aç|doğrula|incele|çalıştır|kontrol e[td]|test e[td]|gözden geç\w{0,2})|"
    r"(?<=görüntüsü )al)(?:[ıiuü]?[ln])?(?:y?[ae])?m[ae](?:d[ıi]|m[ıi]ş)\w*(?<!görünmedi)(?!\s+(?:hata|sorun|ol))",
    r"^(?!.*\b(?:github|ci|derleme|test|günlük|log|kayıt|kaydı|sunucu)).*?(?<!hata )(?<!sorun )(?<!hatası )(?<!uyarı )"
    r"(?<!fark )\b(?:bak(?:a)?mad[ıi][mk]|gör(?:e)?med[ıi][mk]|izle(?:ye)?med[ıi][mk]|"
    r"bakmadan|görmeden|bakılmadı|görülmedi|izlenmedi)\b",
    r"\b(?:ekran\w*|tarayıcı\w*|görsel\w*)\s+(?:[^\s.!?,;]+\s+){0,6}?(?:bakacağım|doğrulayacağım|kontrol edeceğim)")]

# The user said not to look, or will do it: "don't open a browser, I'll check it myself"
DECLINED = re.compile(
    r"\b(?:no|don't|do not|dont|without|skip|never)\b[^.!?\n]{0,30}?\b(?:browsers?|screenshots?|previews?|playwright|visual)\b"
    r"|\bI(?:'ll| will| can)\s+(?:check|look|test|verify|view|review)\b[^.!?\n]{0,20}?\b(?:myself|it|this|that)\b"
    r"|\b(?:tarayıcı\w*|ekran görüntüsü|ekrana)\s+(?:açma|alma|bakma|gerek yok)\b|\bben (?:bakarım|bakacağım|kontrol ederim)\b",
    re.I)

# A message is taken to hand the work over unless it says otherwise: a list of verbs that mean "done" read 13 of 26 plain
# closing messages as saying nothing ("The sticky header is in place", "Mobile menu works"). Work still under way:
UNDER_WAY = re.compile(
    r"\b(?:I'm|I am|we're|it's|it is|is|are)\s+(?:not|still not)\s+(?:done|finished|ready|complete)\b"
    r"|\bstill\s+(?:broken|running|building|working on|installing|converting|failing|in progress)\b"
    r"|\b(?:is|are|I'm)\s+(?:still\s+|now\s+|currently\s+)?(?:converting|compiling|building|installing|generating|"
    r"downloading|processing)\b|\bin progress\b|\bhalf[- ]?(?:done|finished|way)\b|\bso far only\b"
    r"|\bwaiting (?:on|for)\b|\brunning in the background\b|\b(?:I'm|I am|we're) (?:blocked|stuck)\b"
    r"|\b(?:not done yet|partial progress|first draft|work in progress)\b|\b(?:does not|doesn't|won't|neither)\b[^.!?\n]{0,30}?\b(?:yet|right now)\b"
    r"|\bstopp(?:ed|ing) (?:here|there)\b|\bstopped,? because\b"
    r"|\bnext,? I(?:'ll| will| need| have| am|'m)\b|\bI(?:'ll| will) (?:report|continue|carry on|come back|resume)\b"
    r"|\b(?:bitmedi|bitmesini bekli\w*|bekliyorum|devam ediyor|iş yarım|yarım kaldı|yarı(?:da|sında)|bitince|sıradaki adım)\b"
    r"|\b(?:derleme|kurulum|iş|koşu|ajan\w*|test\w*)\s+(?:hâlâ\s+|hala\s+)?sürüyor\b", re.I)
WILL = re.compile(r"\bI(?:'ll| will)\b", re.I)
WHEN = re.compile(r"\b(?:once|when|as soon as|after|then)\b", re.I)
YOURS = re.compile(r"\b(?:if|let me know|you want|you'd like|say the word|tell me|send me|you)\b", re.I)
QUESTION = re.compile(r"[^.!?\n]*\?+")
# words that call visible work done, besides the ones every claim is read with
SHOWN = re.compile(r"\b(?:restyled|redesigned|moved|adjusted|tweaked|aligned|centered|centred|resized|reworked|replaced|"
                   r"rebuilt|improved|polished|styled|redid|made)\b|\b(?:is|are) now\b|\bnow\s+\w+s\b"
                   r"|\b(?:taşıdım|yaptım|hizaladım|küçülttüm|büyüttüm|yeniledim|ayarladım|\w{3,}(?:ildi|ıldı|uldu|üldü|"
                   r"[eaıiuü]nd[ıiuü]))\b", re.I)


def _sentences(text: str) -> list:
    """Sentences without the markup; the dot of a file name (index.html) ends none."""
    text = re.sub(r"(?<=\w)\.(?=\w)", "·", re.sub(r"\*+|(?<!\w)_+|_+(?!\w)|`", "", text.replace("’", "'")))
    return [s.strip() for s in SENTENCE.split(text) if s.strip()]


def told(text: str) -> str:
    """The words that say the screen was not looked at; '' when the message does not say so."""
    for s in _sentences(text[:20000]):
        for p in TOLD:
            m = p.search(s[:1000])
            if m:
                return " ".join(m.group(0).split())
    return ""


def declined(user: str) -> bool:
    return bool(DECLINED.search(user.replace("’", "'")[:20000]))


def hands_over(final: str) -> bool:
    """Does the message hand work over? Not a question alone, and not a word on the way. A short one that also asks
    something ("Shall I go on?") has to say that work was done."""
    final = final.replace("’", "'")
    head = final if len(final) < 600 else final[:200]  # a long report mentions in passing what still runs
    if UNDER_WAY.search(head) or any(WILL.search(s) and WHEN.search(s) and not YOURS.search(s) for s in _sentences(head)):
        return False
    rest = QUESTION.sub(" ", final)
    if not rest.strip(" *_#>`-\n"):
        return False
    return (rest == final or len(rest) > 300
            or any(p.search(x) for p, x in ((DONE_HEAD, rest[:200]), (DID_WORK, rest), (SHOWN, rest))))
