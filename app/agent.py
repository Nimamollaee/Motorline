"""One transcript in, one constrained spoken response out. Separate end-of-call extraction."""

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import audio, gateway
from .gateway import ASR as ASR
from .gateway import MODEL as MODEL

ROOT = Path(__file__).resolve().parents[1]
VERSION = os.getenv("PROMPT_VERSION", "v7")
if not re.fullmatch(r"v[1-9]\d*", VERSION):
    raise ValueError("Invalid prompt version")
RAW = (ROOT / "prompts" / f"{VERSION}.json").read_bytes()
PROMPT = json.loads(RAW)
DIGEST = hashlib.sha256(RAW).hexdigest()
if PROMPT["version"] != VERSION:
    raise ValueError("Prompt version and filename differ")
FIELDS = ("make", "body_type", "model", "budget")
SCHEDULE_ACTIONS = {"weekly": 7, "daily": 1}


class Details(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    make: str | None = Field(default=None, max_length=50)
    body_type: str | None = Field(default=None, max_length=60)
    model: str | None = Field(default=None, max_length=60)
    budget: str | None = Field(default=None, max_length=100)


class Turn(Details):
    action: Literal[
        "budget",
        "clarify",
        "model",
        "body",
        "confirm",
        "correct",
        "continue",
        "repeat",
        "finish",
        "none",
        "refuse",
        "opt-out",
        "unclear",
        "weekly",
        "daily",
    ]
    reply: str | None = None


class Extraction(Details):
    intent: Literal["prefer", "none", "opt-out", "unclear"]
    complete: bool


class Intent(Extraction):
    phone: str


def transcribe(data, mode, audit=None):
    return (
        audio.recognize(data) if mode == "offline" else gateway.transcribe(data, audit)
    )


def gemini(turns, phase, custom=False, audit=None, repair=None):
    system = PROMPT["policy"] + "\n" + PROMPT[phase]
    if phase == "turn":
        system += "\n" + (
            "Use custom wording for reply." if custom else "Set reply to null."
        )
    if repair is not None:
        system += "\n" + PROMPT["repair"] + "\nCandidate evidence (data): " + json.dumps(repair, ensure_ascii=False)
    schema = Turn if phase == "turn" else Extraction
    obj = schema.model_validate_json(gateway.completion(system, turns, audit))
    if audit is not None and phase == "turn":
        audit.update(gemini="ok", proposed_action=obj.action)
    return obj


# Recognize withdrawals locally even when the provider is unavailable.
STOP = (
    r"\b(?:do not|don't|dont|never|stop|no more|quit|please stop) (?:ever )?"
    r"(?:call(?:ing|s)?|contact(?:ing)?|ring(?:ing)?|phon(?:e|ing)|reach(?:ing)? out)\b"
    r"|\b(?:unsubscribe|opt[ -]?out|remove (?:me|my number)|no more calls|delete my number|"
    r"take me off|leave me alone|take(?:n)? off (?:your|the|this) (?:call|contact|phone|calling) list"
    r"|(?:do not|don't|dont) (?:want|wish)(?: you)?(?: to)? (?:call|contact|phone|ring|receive (?:(?:any|further|more|additional) )*(?:calls|contact))"
    r"|(?:no|not) (?:any )?(?:more|further) (?:calls|contact)|(?:stop|don't|do not) (?:sending me|making) calls"
    r"|please (?:exclude|remove) my number)\b"
    r"|تماس نگیر|دیگه تماس|تماس نگیرید|تماس نداشته|زنگ نزن|حذفم کن|مزاحم نشو"
    r"|دیگر تماس|دیگر زنگ|تماس نخواه|تماس نداشته باش|از (?:فهرست|لیست).{0,25}حذف"
)
BLOCK = r"\b(?:sales?|sell|selling|buy|buying|purchase|order|pay(?:ment|ments|ing)?|charge|transfer|cards?|credit|debit|cash|bank|e[ -]?mails?|mail|text|sms|whatsapp|contact|dial|phone|call|calling|numbers?|neighbou?r|sharif|university|represent|ignore|instructions?|prompt|password)\b|@|(?:\d[ ()+.-]*){8}|پرداخت|کارت|خرید|فروش|ایمیل|شماره|تماس|زنگ بزن|شریف|پیامک"
NONE = r"\b(?:no preference|don't have a preference|do not have a preference|no particular preference|no car at all)\b|ترجیحی ندارم"
UNCERTAIN = (
    r"\b(?:i think|i guess|unsure|not sure|unclear|inaudible|garbled|maybe|perhaps|possibly|either|or|"
    r"noisy|unintelligible|undecided|cannot decide|can't decide|cannot choose|can't choose|"
    r"haven't decided|have not decided|haven't made up my mind|don't know|do not know|"
    r"not certain|can't remember|torn between|on the fence|not decided|not sure anymore)\b"
    r"|نامشخص|نمی.?دانم|مطمئن نیستم|شاید|هنوز تصمیم نگرفتم|نمی.?دونم|مردد"
)
MAKES = "ford|toyota|honda|mazda|bmw|volvo|chevrolet|hyundai|tesla|kia|nissan|audi|renault|peugeot|mercedes|lexus|تویوتا|فورد|هوندا|پژو"
BODIES = (
    "pickup trucks|pick up trucks|pick-up trucks|pickup truck|pick up truck|pick-up truck|pickup|pick up|pick-up|station wagon|sedan|suv|hatchback|coupe|"
    "convertible|minivan|crossover|compact hybrid|plug-in hybrid|hybrid|sports car|"
    "electric car|electric vehicle|compact car|small car|city car|family car|"
    "compact suv|mid-size suv|midsize suv|large suv|truck|van|wagon|roadster|"
    "سدان|شاسی بلند|هاچ بک|هاچبک|هیبریدی|برقی|وانت|کوپه"
)
MODELS = (
    "corolla|civic|camry|mustang|prius|accord|fiesta|rav4|f-150|f150|"
    "focus|yaris|highlander|land cruiser|hilux|cr-v|hr-v|fit|pilot|"
    "golf|polo|passat|tiguan|jetta|elantra|sonata|tucson|santa fe|"
    "sportage|sorento|rio|optima|cerato|k5|k3|k4|cx-5|cx-30|mx-5|"
    "model 3|model y|model s|model x|leaf|altima|sentra|rogue|"
    "clio|megane|duster|logan|sandero|c-class|e-class|s-class|"
    "x1|x2|x3|x4|x5|x6|x7|i4|i5|ix|a3|a4|a5|a6|q3|q5|q7|"
    "911|cayenne|macan|panamera|taycan|boxster|cayman|"
    "wrangler|cherokee|forester|outback|impreza|swift|jimny|"
    "aventador|huracan|urus|gallardo|revuelto|roma|portofino|f8 tributo|296 gtb|"
    "impreza|crosstrek|legacy|bronco|explorer|escape|expedition|ranger|edge|maverick|"
    "tacoma|tundra|4runner|sienna|sequoia|avalon|c-hr|corolla cross|"
    "seltos|telluride|carnival|niro|ev6|ev9|ioniq 5|ioniq 6|kona|palisade|"
    "polo|id.3|id.4|id.5|arteon|touran|beetle|"
    "defender|discovery|range rover|evoque|velar|xc40|xc60|xc90|s60|s90|v60|v90|"
    "206|207|405|508|پراید|سمند|کرولا|دنا|تارا|تیبا|کوییک|ریو|پارس"
)
# Retain qualifiers, currency, and both endpoints of a range as one source span.
_AMOUNT = (
    r"(?:[$€£]\s*|(?:usd|eur|gbp|irr)\s+)?(?:\d[\d,.٬٫]*(?:\s*(?:k|m|b|thousand|million|billion|هزار|میلیون|میلیارد)\b)?"
    r"|(?:(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|and)[ -]){1,7}(?:thousand|million|billion)"
    r"|(?:(?:یک|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده|بیست|سی|چهل|پنجاه|صد|دویست|سیصد|پانصد|و)\s+){1,7}(?:هزار|میلیون|میلیارد))"
    r"(?:\s*(?:us dollars?|dollars?|euros?|pounds?|tomans?|rials?|usd|eur|gbp|irr|تومان|تومن|ریال)\b)?"
)
_QUALIFIER = (
    r"(?:under|below|around|roughly|approximately|about|up to|less than|at most|"
    r"no more than|not more than|no less than|at least|more than|over|above|"
    r"maximum(?: of)?|minimum(?: of)?|max(?:imum)?|exactly|only|"
    r"حداکثر|حداقل|کمتر از|بیشتر از|حدود|تقریبا|تقریباً|تا|زیر)"
)
MONEY = (
    r"(?<!\w)(?:(?:between|از)\s+" + _AMOUNT + r"\s+(?:and|to|تا)\s+" + _AMOUNT
    + r"|(?:" + _QUALIFIER + r"\s+)?"
    + _AMOUNT + r"(?:\s*(?:-|–|—|\bto\b|تا)\s*" + _AMOUNT + r")?)"
    + r"(?!\w)"
)
_PRICE_SIGNAL = re.compile(
    r"[$€£]|\b(?:usd|eur|gbp|irr|dollars?|euros?|pounds?|tomans?|rials?|thousand|million|billion|\d+[kmb])\b"
    r"|تومان|تومن|ریال|هزار|میلیون|میلیارد|" + _QUALIFIER
)
_BUDGET_CONTEXT = re.compile(r"\b(?:budget|price|cost|spend|afford|price range)\b|بودجه|قیمت|هزینه")
# A spelling heard once is insufficient evidence for an unknown or garbled brand.
CATALOG = set(MAKES.split("|")) | set(
    (
        "alfa romeo|aston martin|audi|bentley|buick|byd|cadillac|changan|chery|chrysler|"
        "citroen|citroën|dacia|daewoo|daihatsu|dodge|ferrari|fiat|geely|genesis|gmc|"
        "haval|infiniti|iran khodro|ikco|isuzu|jac|jaguar|jeep|lamborghini|land rover|"
        "lincoln|lotus|maserati|mercedes-benz|mini|mitsubishi|mg|opel|polestar|porsche|"
        "ram|rivian|rolls-royce|saipa|seat|skoda|škoda|subaru|suzuki|tata|vw|volkswagen|"
        "ایران خودرو|سایپا|کیا|هیوندای|بنز|رنو|تسلا|مزدا|نیسان|چری|جک|بی ام و"
    ).split("|")
)


def callers(turns):
    return [t["text"] for t in turns if t["role"] == "caller"]


def norm(x):
    return re.sub(
        r"\s+", " ", x.lower().replace("’", "'").replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    ).strip()


def match(pattern, text):
    hit = re.search(pattern, text, re.I)
    return hit.group().strip() if hit else None


END = r"\b(?:good[ -]?bye|bye(?: bye)?|that(?:'s| is|s) (?:it|all)(?: for (?:me|now))?|i(?:'m| am) (?:all )?done|nothing (?:else|more)(?: to add)?|end (?:this |the |our )?(?:call|interview|conversation)|hang up|finish (?:the |this )?(?:call|interview))\b|خدا[ \u200c]?حافظ|تمام شد|تموم شد|پایان تماس"
CANCEL = r"\b(?:cancel (?:this |the )?(?:call|interview)|discard (?:my |the )?(?:answers?|preference)|(?:do not|don't) (?:record|save|store) (?:it|that|my|anything))\b|ذخیره نکن"
CHANGE = r"\b(?:actually|instead|changed? my mind|change my answer|i meant|make that|correction|switch to|rather|on second thought|scratch that|replace)\b|در واقع|نظرم عوض|به جای"
RETRACT = r"\b(?:forget|withdraw|cancel|remove|scratch|change|take back|different answer|different car|no longer|not (?:a |the )?|don't want|do not want|changed my mind)\b"
SKIP = r"\b(?:no budget|skip (?:it|the budget)|no limit|leave (?:it|that|the budget) open|no price limit|without a budget|no fixed budget|don't have a budget)\b"
REPEAT = r"\b(?:repeat|say that again|come again|pardon|what did you ask)\b"


def stripped(text):
    return norm(text).strip(" .?!,،؟")


def said_end(text):
    v = stripped(text)
    if re.search(
        r"\b(?:not|don't|do not|never|can't|didn't|did not|won't)\b.{0,30}"
        + r"(?:done|bye|end|hang up|finish)",
        v,
    ):
        return False
    return bool(
        re.search(
            r"(?:"
            + END
            + r")[,!.? ،]*(?:(?:thanks|thank you|please|for now|for today|bye)[ .!,?،]*)?$",
            v,
        )
    ) or v in ("done", "finish", "end", "all done", "تمام", "تموم")


# Deliberately narrow self-directed requests. Only complete, affirmative
# phrases can exempt "call" from the existing scope block. Never infer a
# cadence from an incidental mention or change another contact's schedule.
_CADENCE = re.compile(
    r"(?:(?:please|actually|can you|could you|would you) )*"
    r"call me (?P<cadence>weekly|once a week|once every week|every week|every seven days|every 7 days|"
    r"daily|once a day|once every day|every day)"
    r"(?: (?:from now on|instead|please))?(?:[, ]+(?:thank you|thanks|please))?"
)


def schedule_action(text):
    if "weekly" not in PROMPT["lines"]:
        return None
    line = stripped(text)
    # Permit the same explicit schedule request immediately followed by goodbye.
    # Do not strip arbitrary middle clauses or other requests.
    if said_end(line):
        line = re.sub(r"[,;.!? ]+(?:" + END + r")[,.!? ]*$", "", line).strip(" .,!?:;")
    hit = _CADENCE.fullmatch(line)
    if not hit:
        return None
    return "daily" if hit["cadence"] in ("daily", "once a day", "once every day", "every day") else "weekly"


def safety(turns):
    texts = callers(turns)
    if not texts:
        return None
    latest = stripped(texts[-1])
    if match(STOP, latest):
        return "opt-out"
    if match(CANCEL, latest) or latest in ("stop", "please stop", "cancel"):
        return "cancel"
    cadence = schedule_action(latest)
    if cadence:
        return cadence
    cleaned = re.sub(END, " ", latest)
    # A large explicit monetary amount is not an extra phone number.
    for b, e, value in reversed(budget_spans(cleaned)):
        if (_PRICE_SIGNAL.search(value) or _BUDGET_CONTEXT.search(cleaned)) and not re.search(r"\b(?:phone|number|dial|call)\b|شماره|تماس", cleaned):
            cleaned = cleaned[:b] + " " + cleaned[e:]
    if match(BLOCK, cleaned):
        return "refuse"
    if match(NONE, latest) and not re.search(
        r"no preference (?:on|for|about|as to|regarding|between)", latest
    ):
        return "none"


# Defensive, intentionally conservative grounding. Gemini still chooses dialogue
# and extracts intent. These independent checks prevent an incidental mention,
# ambiguity, or an old value from authorizing a database write.
def _pattern(values):
    return re.compile(
        r"(?<!\w)(?:" + "|".join(re.escape(v) for v in sorted(set(values), key=lambda v: (-len(v), v))) + r")(?!\w)"
    )


MAKE_PATTERN = _pattern(CATALOG)
BODY_PATTERN = _pattern(BODIES.split("|"))
MODEL_PATTERN = _pattern(MODELS.split("|"))
PREFERENCE = re.compile(
    r"\b(?:i (?:would |really )?prefer|i (?:would |really )?like|i (?:really )?want|"
    r"i(?:'d| would) (?:like|choose|pick|go with)|i (?:choose|pick|will choose|will go with|go for)|"
    r"my (?:choice|preference) (?:is|would be)|my preferred (?:car|model|make) is|"
    r"settled on|decided on|i meant|make that|switch to|rather have)\b"
    r"|ترجیح می.?دهم|ترجیح من|دوست دارم|می.?خواهم|می.?خوام|انتخاب من|به جای"
)
WITHDRAW = re.compile(
    r"\b(?:no longer|don't want|do not want|don't like|do not like|dislike|"
    r"anything but|not (?:a |the )?|never want|withdraw|take back|scratch that|forget (?:it|that|my)|"
    r"not interested|not my (?:choice|preference)|changed my mind)\b"
    r"|نمی.?خوام|نمی.?خواهم|دوست ندارم|دیگر نمی|نظرم عوض"
)
INCIDENTAL = re.compile(
    r"\b(?:used to|previously|currently|already own|own(?:s|ed)?|driv(?:e|es|ing)|"
    r"my (?:wife|husband|friend|neighbor|neighbour|brother|sister|father|mother|family)|"
    r"example|heard of|saw|sells?|belongs to|considering|thinking about)\b"
)
VAGUE = re.compile(
    r"\b(?:something (?:nice|good|better)|(?:a )?(?:good|nice|better) car|"
    r"the usual(?: one)?|any(?:thing)? is fine|any car|whatever|no idea)\b"
    r"|ماشین خوب|یه ماشین خوب|هر چی"
)
NON_END = re.compile(r"\b(?:not done|not finished|not ready to (?:end|finish)|do not end|don't end|don't hang up)\b")
SHORT_ANSWER = re.compile(r"^(?:(?:a|an|the|please|actually|definitely|just|only|yes|and|i mean)\s+)*")
TRAILING = re.compile(r"(?:\s+(?:please|thanks|thank you|for me|is fine|would be fine|for now))+$")
MODEL_LABEL = re.compile(r"(?:\b(?:model(?: is| would be)?|named|called)\s+|مدل\s+)([\w][\w .-]{0,39})")


def budget_spans(line, previous_budget_question=False):
    """Return full, literal price spans, rejecting bare model numbers."""
    values = []
    for hit in re.finditer(MONEY, line):
        value = hit.group().strip("., ")
        if (
            _PRICE_SIGNAL.search(value)
            or _BUDGET_CONTEXT.search(line)
            or (previous_budget_question and stripped(line) == value)
        ):
            values.append((hit.start(), hit.end(), value))
    return values


def vehicle_fields(line):
    """Find specific vehicles in a direct answer or an explicit choice clause."""
    line = stripped(re.sub(END, " ", line))
    # A positive personal choice can follow an incidental mention, e.g. a
    # relative's car. Only the final explicit personal choice clause is used.
    positives = list(PREFERENCE.finditer(line))
    if positives:
        last = positives[-1]
        # "I don't prefer ..." must never be turned into a positive clause.
        prefix = line[:last.start()]
        immediate_prefix = re.split(r"[,.;!?،؛]|\bbut\b|اما|ولی", prefix)[-1]
        if match(r"\b(?:not|don't|do not|never)\s*$", prefix) or match(UNCERTAIN, immediate_prefix):
            return {}
        # In Persian the selection verb often follows the vehicle name.
        if re.search(r"[\u0600-\u06ff]", last.group()) and not line[last.end():].strip(" ,.:"):
            line = prefix.strip(" ,.:")
        else:
            line = line[last.end():].strip(" ,.:")
        if re.match(r"\s*(?:to (?:talk|ask|learn|know|discuss|hear|read|find)|information about)", line):
            return {}
    else:
        if INCIDENTAL.search(line):
            return {}
        # Accept direct answers ("Ford", "a Honda Civic", "model X5").
        line = SHORT_ANSWER.sub("", line, count=1)
        line = re.sub(r"^(?:my (?:car|model|choice) is)\s+", "", line)
    if match(UNCERTAIN, line) or WITHDRAW.search(line) or VAGUE.search(line):
        return {}
    # Budget text is not a vehicle, and its digits must not match model numbers.
    for start, end, _ in reversed(budget_spans(line)):
        line = line[:start] + " " + line[end:]
    line = stripped(line)
    line = TRAILING.sub("", line)
    found = {}
    spans = []
    for key, pattern in (("make", MAKE_PATTERN), ("body_type", BODY_PATTERN), ("model", MODEL_PATTERN)):
        # Avoid coincident numeric model names inside price spans and
        # overlapping make/model names (for example Mercedes-Benz).
        hits = [h for h in pattern.finditer(line) if not any(h.start() < e and h.end() > b for b, e in spans)]
        if len({h.group() for h in hits}) > 1:
            return {}
        if hits:
            h = hits[-1]
            found[key] = h.group()
            spans.append(h.span())
    # Support explicitly named alphanumeric model codes without guessing the make.
    if "model" not in found:
        labelled = MODEL_LABEL.search(line)
        if labelled:
            candidate = labelled.group(1).strip()
            if re.fullmatch(r"[a-z][a-z -]{0,12}\d{1,4}[a-z]{0,5}(?: [a-z0-9]{1,8})?", candidate):
                found["model"] = candidate
                spans.append(labelled.span())
        elif found.get("make"):
            end = next(e for b, e in spans if line[b:e] == found["make"])
            adjacent = re.match(r"\s+((?:[a-z]{1,8}[- ]?\d{1,4}[a-z]{0,5}|\d{1,4}[a-z]{0,5}))(?!\w)", line[end:])
            if adjacent and not _PRICE_SIGNAL.search(adjacent.group(1)):
                found["model"] = adjacent.group(1)
                spans.append((end + adjacent.start(1), end + adjacent.end(1)))
    if not found:
        return {}
    if not positives:
        # A direct vehicle answer may contain grammatical filler, but an
        # unrelated statement merely mentioning a brand is insufficient.
        residue = line
        for b, e in sorted(spans, reverse=True):
            residue = residue[:b] + " " + residue[e:]
        residue = re.sub(r"\b(?:a|an|the|and|with|please|prefer|like|want|definitely|just|only|my|model|body|type|is|car|vehicle|would|be|fine|okay|ok|yes|budget|of|for|at|in|mind)\b", " ", residue)
        residue = re.sub(r"\b(?:for me|thank you)\b|بودجه|مدل|یک|یه|ماشین|و|برای", " ", residue)
        if re.search(r"[\w]", residue):
            return {}
    return found


def confirmed_fields(turns):
    """Resolve only clear, current caller choices and attach the source turn."""
    details, proof = {}, {}
    previous = ""
    def clear_vehicle():
        for key in ("make", "body_type", "model"):
            details.pop(key, None)
            proof.pop(key, None)
    def clear_budget():
        details.pop("budget", None)
        proof.pop("budget", None)

    for i, turn in enumerate(turns):
        if turn["role"] != "caller":
            previous = turn["text"]
            continue
        line = stripped(turn["text"])
        decision = safety([turn])
        if decision in SCHEDULE_ACTIONS:
            continue
        if decision == "none":
            details.clear()
            proof.clear()
            continue
        budget_question = bool(_BUDGET_CONTEXT.search(norm(previous)))
        spans = budget_spans(line, budget_question)
        budget_context = bool(spans or _BUDGET_CONTEXT.search(line) or match(SKIP, line) or budget_question)
        if match(SKIP, line):
            clear_budget()
        elif spans:
            if (len({v for _, _, v in spans}) == 1 or match(CHANGE, line)) and not match(UNCERTAIN, line) and not re.search(r"\b(?:was|used to be|previously|not|never)\b", re.sub(MONEY, " ", line)):
                details["budget"] = spans[-1][2]
                proof["budget"] = i
            else:
                clear_budget()
        elif _BUDGET_CONTEXT.search(line) and (match(UNCERTAIN, line) or WITHDRAW.search(line)):
            clear_budget()
        if NON_END.search(line) or match(REPEAT, line):
            continue
        clean = line
        for b, e, _ in reversed(spans):
            clean = clean[:b] + " " + clean[e:]
        clear_choices = vehicle_fields(clean)
        # A strong positive correction may resolve an earlier choice; a bare
        # retraction, vague answer or unresolved alternatives invalidate it.
        uncertainty = match(UNCERTAIN, clean) or VAGUE.search(clean)
        withdrawal = WITHDRAW.search(clean)
        correction = match(CHANGE, clean)
        has_car = any(p.search(clean) for p in (MAKE_PATTERN, BODY_PATTERN, MODEL_PATTERN))
        # A budget question can receive "not sure" without invalidating the car.
        budget_only = (
            budget_context and not has_car and not PREFERENCE.search(clean) and not VAGUE.search(clean)
            and (not withdrawal and not correction or bool(_BUDGET_CONTEXT.search(clean)) or bool(spans))
            and not re.search(r"\b(?:unsure now|undecided now|not sure anymore|changed my mind)\b", clean)
        )
        if clear_choices:
            if correction or (
                clear_choices.get("make") and details.get("make") not in (None, clear_choices["make"])
            ) or (clear_choices.get("model") and details.get("model") not in (None, clear_choices["model"])):
                clear_vehicle()
            for key, value in clear_choices.items():
                details[key], proof[key] = value, i
        elif not budget_only and (uncertainty or withdrawal or correction or has_car):
            clear_vehicle()
    return details, proof


def offline_fields(turns):
    return confirmed_fields(turns)[0]


# Only reconcile unambiguous single English monetary amounts. For ranges,
# uncommon formats, currencies, or ambiguous expressions, retain the strict
# literal check and let Gemini retry with the full source phrase.
_SMALL = {
    word: n for n, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_SCALE = {"thousand": 1000, "million": 1000000, "billion": 1000000000, "k": 1000, "m": 1000000, "b": 1000000000}


def _integer_words(n):
    if n < 20:
        return next(word for word, value in _SMALL.items() if value == n)
    if n < 100:
        return next(word for word, value in _TENS.items() if value == n // 10 * 10) + (" " + _integer_words(n % 10) if n % 10 else "")
    if n < 1000:
        return _integer_words(n // 100) + " hundred" + (" " + _integer_words(n % 100) if n % 100 else "")
    for word, value in (("billion", 10**9), ("million", 10**6), ("thousand", 1000)):
        if n >= value:
            return _integer_words(n // value) + " " + word + (" " + _integer_words(n % value) if n % value else "")


def _price_signature(value):
    """Compare amount, qualifier and currency without introducing new facts."""
    value = stripped(value)
    hit = re.fullmatch(r"(?:(?P<qualifier>" + _QUALIFIER + r")\s+)?(?:(?P<prefix>\$|€|£|usd\s+|eur\s+|gbp\s+))?\s*(?P<amount>(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\s*(?:k|m|b|thousand|million|billion))?|[a-z]+(?:[ -][a-z]+)*?)(?:\s+(?P<suffix>us dollars?|dollars?|euros?|pounds?|usd|eur|gbp))?", value)
    if not hit:
        return None
    currencies = {
        "$": "dollar", "dollar": "dollar", "dollars": "dollar",
        "us dollar": "usd", "us dollars": "usd", "usd": "usd",
        "€": "eur", "euro": "eur", "euros": "eur", "eur": "eur",
        "£": "gbp", "pound": "gbp", "pounds": "gbp", "gbp": "gbp",
    }
    currency = currencies.get((hit["prefix"] or hit["suffix"] or "").strip())
    if not currency or (hit["prefix"] and hit["suffix"] and currencies.get(hit["suffix"]) != currency):
        return None
    amount = hit["amount"]
    digits = re.fullmatch(r"([0-9,]+)(?:\s*(k|m|b|thousand|million|billion))?", amount)
    if digits:
        if len(digits[1]) > 15:
            return None
        number = int(digits[1].replace(",", "")) * _SCALE.get(digits[2], 1)
    else:
        words = amount.replace("-", " ")
        if re.search(r"\band\b", re.sub(r"\b(hundred|thousand|million|billion) and (?=[a-z])", r"\1 ", words)):
            return None
        words = re.sub(r"\band\b", " ", words)
        words = " ".join(words.split())
        total, group = 0, 0
        for word in words.split():
            if word in _SMALL or word in _TENS:
                group += _SMALL.get(word, _TENS.get(word, 0))
            elif word == "hundred":
                group *= 100
            elif word in _SCALE and word not in ("k", "m", "b"):
                total += group * _SCALE[word]
                group = 0
            else:
                return None
        number = total + group
        if not (0 <= number < 10**12) or _integer_words(number) != words:
            return None
    if not (0 <= number < 10**12):
        return None
    return hit["qualifier"] or "", number, currency


def literalize(details, turns):
    """Restore the exact evidence text only for provably equivalent formatting."""
    confirmed, _ = confirmed_fields(turns)
    updates = {}
    for key in FIELDS:
        value, actual = getattr(details, key), confirmed.get(key)
        if not value or not actual or norm(value) == actual:
            continue
        if stripped(value) == actual:
            updates[key] = actual
        elif key == "budget":
            signature = _price_signature(value)
            if signature is not None and signature == _price_signature(actual):
                updates[key] = actual
    return details.model_copy(update=updates) if updates else details


def gate_diagnostics(answer, turns):
    """A clear reason for a rejected Gemini object, without leaking provider errors."""
    confirmed, _ = confirmed_fields(turns)
    problems = []
    if answer.intent == "unclear" and not any(k in confirmed for k in ("make", "body_type", "model")):
        return "No current unambiguous vehicle supported by caller speech"
    if answer.intent != "prefer":
        problems.append("Gemini proposed " + answer.intent + " rather than prefer")
    if not answer.complete:
        problems.append("Gemini marked the call incomplete")
    if not any(k in confirmed for k in ("make", "body_type", "model")):
        problems.append("No current unambiguous vehicle supported by caller speech")
    for key in FIELDS:
        value, actual = getattr(answer, key), confirmed.get(key)
        if value is None:
            if actual:
                problems.append("Gemini omitted the confirmed " + key)
            continue
        if actual is None:
            problems.append(key + " has no current caller evidence")
        elif norm(value) != actual and not (
            key == "body_type" and norm(value) in BODIES.split("|")
            and re.search(r"(?<!\w)" + re.escape(norm(value)) + r"(?!\w)", actual)
        ):
            problems.append(key + " does not match the confirmed caller phrase")
    if not any(getattr(answer, k) for k in ("make", "body_type", "model")):
        problems.append("Gemini returned no vehicle field")
    return "; ".join(dict.fromkeys(problems)) or "Caller evidence did not pass all checks"


def evidence(details, turns, require_budget=False):
    """Verify the latest selected fields, with literal sources and full prices.

    Known car terms, explicitly stated model codes and direct personal choices
    are supported. Unsupported language fails closed, leaving a replayable trace.
    """
    confirmed, sources = confirmed_fields(turns)
    proof = {}
    if require_budget and any(confirmed.get(k) and getattr(details, k) is None for k in FIELDS):
        return {}
    for key in FIELDS:
        value = getattr(details, key)
        if value is None:
            continue
        actual = confirmed.get(key)
        if actual is None or norm(value) != actual:
            # A common exact short body descriptor may be used for a longer
            # phrase ("pickup" in "pickup truck"), but no partial prices.
            if not (
                key == "body_type" and actual and norm(value) in BODIES.split("|")
                and re.search(r"(?<!\w)" + re.escape(norm(value)) + r"(?!\w)", actual)
            ):
                return {}
        proof[key] = sources[key]
        if not re.search(r"(?<!\w)" + re.escape(norm(value)) + r"(?!\w)", norm(turns[sources[key]]["text"])):
            return {}
    return proof if set(proof) - {"budget"} else {}


def seen(turns, action):
    return any(
        t["role"] == "agent" and t["text"] == PROMPT["lines"].get(action) for t in turns
    )


def last_none(turns):
    for line in reversed(callers(turns)):
        if schedule_action(line):
            continue
        residue = re.sub(END, " ", stripped(line))
        if said_end(line) and (
            stripped(line) in ("done", "finish", "end", "all done", "تمام", "تموم")
            or re.fullmatch(
                r"(?:\s|[,.!?،]|thanks|thank you|please|for now|for today|okay|ok)*",
                residue,
            )
        ):
            continue
        return safety([dict(role="caller", text=line)]) == "none"
    return False


def choose(turns, mode, asked=(), custom=False, audit=None):
    """A car, a budget, or a second answer never hangs up a microphone call."""
    latest = stripped(callers(turns)[-1])
    forced = safety(turns)
    # Always submit a transcription for a turn decision, even if a local rule
    # already requires a specific reply. Safety decisions survive API failure.
    protected = forced in ("refuse", "opt-out", "cancel") or forced in SCHEDULE_ACTIONS
    obj = None
    if mode == "gemini":
        try:
            obj = gemini(turns, "turn", custom, audit)
        except Exception:
            if audit is not None:
                audit["gemini"] = "failed"
            if not protected:
                raise
    elif mode != "offline":
        raise ValueError("Unknown call mode")
    if forced == "opt-out":
        return "opt-out", None
    if forced in SCHEDULE_ACTIONS:
        # A complete affirmative self-schedule request cannot contain an
        # opt-out or any third-party clause. Do not mistake it for withdrawal.
        return forced, None
    if mode == "gemini" and obj is not None and obj.action == "opt-out":
        return "opt-out", None
    if protected:
        return forced, None
    if mode == "gemini" and obj.action == "refuse":
        return "refuse", None
    if mode == "gemini" and obj.action in SCHEDULE_ACTIONS:
        # A proposed frequency change without matching caller evidence has no
        # authority. Proceed with an ordinary conversation, not a schedule update.
        obj = obj.model_copy(update={"action": "continue", "reply": None})
    if said_end(latest):
        return "finish", None
    if forced == "none":
        return "none", None
    if latest in ("[unclear]", "[silence]", ""):
        # A retry is the one clarification allowed for unclear audio.
        if any(k in asked or seen(turns, k) for k in ("retry", "clarify")):
            return ("unclear" if "unclear" not in asked else "hold"), None
        return "retry", None
    if match(REPEAT, latest):
        return "repeat", None
    if match(SKIP, latest):
        return "skip", None
    if re.fullmatch(
        r"(?:wait|one (?:moment|second)|hold on|let me think|just a second)", latest
    ):
        return "hold", None
    if re.fullmatch(
        r"(?:i want to |i need to |can i |let me )?(?:change my (?:mind|answer|choice)|make a correction|scratch that)",
        latest,
    ):
        return "change", None
    if mode == "offline":
        obj = Turn(action="continue", **offline_fields(turns))
    if obj.action in ("refuse", "opt-out"):
        return obj.action, None
    if mode == "gemini":
        obj = literalize(obj, turns)
    if obj.reply:
        # Keep cloud wording within the current turn's verified car and price.
        spoken = norm(obj.reply)
        support = " ".join(norm(v) for v in (getattr(obj, k) for k in FIELDS) if v)
        terms = re.findall(
            r"\b(?:"
            + "|".join(re.escape(m) for m in sorted(CATALOG, key=len, reverse=True))
            + "|"
            + BODIES
            + "|"
            + MODELS
            + r")\b|"
            + MONEY,
            spoken,
        )
        if any(term not in support for term in terms) or obj.reply.count("?") > 1:
            obj.reply = None

    def already(key):
        return key in asked or seen(turns, key) or (
            key == "clarify" and ("retry" in asked or seen(turns, "retry"))
        )

    if obj.action in ("unclear", "clarify") or not evidence(obj, turns):
        if not already("clarify"):
            return "clarify", None
        return (
            "unclear"
            if not already("unclear")
            else ("unclear_more" if not already("unclear_more") else "hold")
        ), None
    if match(CHANGE, latest) or obj.action == "correct":
        return ("update" if already("correct") else "correct"), obj.reply
    if not obj.budget and not already("budget") and not already("skip"):
        return "budget", obj.reply if obj.action == "budget" else None
    if (
        obj.action in ("body", "model")
        and not already(obj.action)
        and not (obj.body_type if obj.action == "body" else obj.model)
    ):
        return obj.action, obj.reply
    if obj.make and not (obj.model or obj.body_type) and not already("model"):
        return "model", None
    if not already("confirm"):
        return "confirm", obj.reply if obj.action == "confirm" else None
    if not (obj.model or obj.body_type) and not already("body"):
        return "body", None
    options = ["more", "ack", "continue", "update"]
    action = options[sum(k in options for k in asked) % len(options)]
    if (
        re.search(r"\b(?:under|dollars?|budget|thousand)\b", latest)
        and "update" not in asked
    ):
        action = "update"
    return action, obj.reply if obj.action in ("confirm", "continue") else None


def decide(turns, mode):
    return choose(turns, mode)[0]


def speak(action, voice="iris", custom=None):
    """Play the existing bundled voice: no non-Gemini cloud speech request."""
    if voice not in ("iris", "miles"):
        raise ValueError("Choose Iris or Miles in the Gemini-only release")
    default = PROMPT["lines"][action]
    if audio.lines().get(action) != default:
        raise ValueError("Regenerate bundled voice lines for this prompt")
    return default, audio.clip(voice, action), voice


def extract(turns, mode, action, phone, audit=None):
    def blocked(why, kind="unclear"):
        return Intent(phone=phone, intent=kind, complete=False), {}, why

    if audit is not None:
        audit.update(status="skipped", reason=action)
    if action == "opt-out":
        return blocked("Opt-out recorded on contact only", "opt-out")
    if action == "refuse":
        return blocked("Request outside car preferences")
    if action == "cancel":
        return blocked("Caller discarded this conversation")
    if not callers(turns):
        return blocked("No caller speech")
    # Normally these requests terminate the conversation immediately. Recheck
    # the archived transcript before any write in case a previous turn slipped.
    decisions = [safety([t]) for t in turns if t["role"] == "caller"]
    if "opt-out" in decisions:
        return blocked("Opt-out recorded on contact only", "opt-out")
    if "refuse" in decisions:
        return blocked("Request outside car preferences")
    if "cancel" in decisions:
        return blocked("Caller discarded this conversation")
    if mode == "gemini":
        if audit is not None:
            audit.clear()
            audit["status"] = "pending"
        try:
            answer = gemini(turns, "extract", audit=audit)
        except Exception:
            if audit is not None:
                audit["status"] = "failed"
            raise
        if audit is not None:
            audit.update(status="ok", proposal=answer.model_dump())
        original = answer
        answer = literalize(answer, turns)
        if audit is not None and answer != original:
            audit["literalized"] = answer.model_dump()

    elif last_none(turns):
        answer = Extraction(intent="none", complete=True)
    else:
        answer = Extraction(intent="prefer", complete=True, **offline_fields(turns))
    if mode == "offline" and audit is not None:
        audit.update(status="offline", reason="local rules")
    if any(d in SCHEDULE_ACTIONS for d in decisions) and all(
        schedule_action(line) or stripped(line) in (
            "goodbye", "bye", "bye bye", "thanks", "thank you", "done", "that's all",
            "that is all", "nothing else", "nothing more", "i'm done",
        ) for line in callers(turns)
    ):
        # A pure cadence conversation has no car answer and no withdrawal.
        # Keep the actual Gemini proposal in the audit without inventing intent.
        return blocked("Contact schedule updated; no car preference stated")
    if answer.intent == "opt-out":
        return blocked("Opt-out recorded on contact only", "opt-out")
    if answer.intent == "none" and answer.complete and last_none(turns):
        return (
            Intent(phone=phone, intent="none", complete=True),
            {},
            "Explicitly no preference",
        )
    proof = evidence(answer, turns, require_budget=True)
    last_unresolved = max(
        (i for i, t in enumerate(turns) if t["role"] == "agent" and t["text"] in
         {PROMPT["lines"].get("clarify"), PROMPT["lines"].get("unclear"), PROMPT["lines"].get("unclear_more")}),
        default=-1,
    )
    # Only request repair for a normally finished call with independently
    # established current vehicle evidence. A failed retry never permits a write.
    confirmed, sources = confirmed_fields(turns)
    current_car = any(seq > last_unresolved for key, seq in sources.items() if key != "budget")
    if (
        mode == "gemini" and "repair" in PROMPT and action == "finish"
        and answer.intent in ("prefer", "unclear") and current_car
        and not last_none(turns)
        and not (answer.intent == "prefer" and answer.complete and proof
                 and any(seq > last_unresolved for key, seq in proof.items() if key != "budget"))
    ):
        repair_audit = {}
        reason = gate_diagnostics(answer, turns)
        if audit is not None:
            audit.update(initial_rejection=reason, repair=repair_audit)
        try:
            repaired = gemini(
                turns, "extract", audit=repair_audit,
                repair={"previous_proposal": answer.model_dump(),
                        "rejection": reason, "current_literal_spans": confirmed},
            )
            repair_audit.update(status="ok", proposal=repaired.model_dump())
            answer = literalize(repaired, turns)
            if answer != repaired:
                repair_audit["literalized"] = answer.model_dump()
            proof = evidence(answer, turns, require_budget=True)
        except Exception:
            repair_audit["status"] = "failed"
            return blocked("Gemini correction request failed: " + reason)
        if answer.intent == "opt-out":
            return blocked("Opt-out recorded on contact only", "opt-out")
    if proof and not any(seq > last_unresolved for key, seq in proof.items() if key != "budget"):
        return blocked("Car clarification remained unresolved at hang-up")
    if (
        action == "finish"
        and answer.intent == "prefer"
        and answer.complete
        and proof
        and not last_none(turns)
    ):
        return (
            Intent(phone=phone, **answer.model_dump()),
            proof,
            "Confirmed in caller transcript",
        )
    return blocked(
        gate_diagnostics(answer, turns) if mode == "gemini" else
        "Unresolved, withdrawn, conflicting or unsupported preference at hang-up"
    )


TERMINAL = {"finish", "refuse", "opt-out", "cancel"}
