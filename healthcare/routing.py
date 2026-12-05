"""
Intent routing.

Intents:
  emergency  - urgent, possibly life-threatening situation -> vetted first-aid guidance
  report     - question about an uploaded medical report
  research   - in-depth explanations, papers, technology, diseases
  lifestyle  - diet, exercise, sleep, stress, habits
  general    - everything else (greetings, short health Q&A, medicines)

Emergency detection is deliberately precise: an over-eager detector sends
questions like "what is normal blood pressure?" into an emergency script, which
is both unhelpful and alarming. All matching uses word boundaries.
"""

import re

# ── Emergency ────────────────────────────────────────────────────────────────

_EMERGENCY_PATTERNS = [
    r"chest (pain|tightness|pressure)", r"crushing (chest )?pain", r"heart attack", r"cardiac arrest",
    r"stroke", r"face (is )?droop\w*", r"slurred speech",
    r"(can ?not|can'?t|cannot|unable to|difficulty|trouble|struggling to) breath\w*",
    r"not breathing", r"stopped breathing", r"no pulse",
    r"unconscious", r"unresponsive", r"passed out", r"collapsed", r"fainted",
    r"seizure", r"convulsi\w+",
    r"overdose", r"overdosed", r"(?<!food )poison(ed|ing)?",r"swallowed (bleach|poison|acid|pills|tablets|chemicals?|battery)",
    r"anaphyla\w+", r"severe allergic", r"throat (is )?(swelling|closing)", r"tongue (is )?swelling",
    r"chok\w+",
    r"(cough\w*|vomit\w*|throw\w* up|spit\w*) (up )?blood", r"blood in (my |his |her )?vomit",
    r"suicid\w*", r"kill (my|him|her)self", r"want to die", r"end (my|his|her) life", r"self[- ]harm\w*",
    r"call (an )?ambulance", r"need (an )?ambulance", r"call (911|1122|112|999|115)",
    r"electric(al)? shock", r"electrocuted", r"drown\w*", r"snake ?bite", r"bitten by a snake",
    r"(severe|bad|serious|major) burns?", r"burn(ed|t)? (my |his |her )?(face|whole|badly)",
    r"(car|road|bike|motorcycle|motorbike|traffic|vehicle) (accident|crash)", r"hit by a (car|bus|truck|bike|vehicle)",
    r"had an accident", r"accident (happened|just happened)",
    r"head injury", r"hit (my|his|her) head",
    r"broken (bone|leg|arm|wrist|ankle|hand|foot|finger|toe|hip|neck|back|rib|collarbone|nose)",
    r"(bone|leg|arm|wrist|ankle|hip|rib) (is |was )?(broken|fractured)", r"dislocat\w+", r"bone (is )?sticking out",
]
_EMERGENCY_RE = re.compile(r"\b(" + "|".join(_EMERGENCY_PATTERNS) + r")\b", re.I)

_BLEED_RE = re.compile(r"\b(bleed\w*|blooding|hemorrhag\w*|haemorrhag\w*)\b", re.I)
_BLEED_SEVERITY_RE = re.compile(
    r"\b(heav\w*|severe\w*|a lot|lots|profuse\w*|spurting|gushing|pouring|won'?t stop|wont stop|"
    r"(does ?n[o']?t|not) stop\w*|deep|knife|glass|wound|cut|accident|fell|fall|injur\w*|pregnan\w*|"
    r"head|stab\w*|shot)\b",
    re.I,
)
_FALL_RE = re.compile(r"\b(fell|fallen|falling|fall)\b (from|off|down)\b", re.I)
_FALL_CONTEXT_RE = re.compile(
    r"\b(roof|height|stairs|ladder|building|balcony|window|tree|cliff|bridge|bike|motorcycle|"
    r"head|unconscious|can'?t move|cannot move|bleed\w*|broken)\b",
    re.I,
)
_EDUCATIONAL_RE = re.compile(
    r"^\s*(what (is|are)|what causes|explain|define|definition of|tell me about|describe|"
    r"symptoms of|signs of|causes of|risk factors|how (to|do you) prevent|prevention of|"
    r"difference between|write|research|history of|types of)\b",
    re.I,
)
_URGENT_PERSONAL_RE = re.compile(
    r"\b(i|i'm|im|my|me|he|she|his|her|someone|somebody|friend|mother|father|mom|dad|baby|child|son|"
    r"daughter|husband|wife|brother|sister|right now|now|urgent|help)\b",
    re.I,
)


def is_emergency(message: str) -> bool:
    msg = (message or "").strip()
    if not msg:
        return False

    # "What are the symptoms of a stroke?" is an educational question, not an event.
    if _EDUCATIONAL_RE.search(msg) and not _URGENT_PERSONAL_RE.search(msg):
        return False

    if _EMERGENCY_RE.search(msg):
        return True
    if _BLEED_RE.search(msg) and _BLEED_SEVERITY_RE.search(msg):
        return True
    if _FALL_RE.search(msg) and _FALL_CONTEXT_RE.search(msg):
        return True
    return False


# ── Other intents ────────────────────────────────────────────────────────────

FOLLOWUP_RE = re.compile(
    r"^\s*(tell me more|more( details| info)?|explain more|go on|continue|elaborate|what else|and then|"
    r"keep going|expand( on (it|that|this))?|give me more|why\??|how\??|and\??|ok(ay)?,? (and|so)|"
    r"what about (it|that|this)|how (to|do i|can i) (treat|control|manage|fix|prevent) (it|this|that)|"
    r"is (it|that|this) (normal|serious|dangerous|bad|good))\b",
    re.I,
)

_RESEARCH_EXPLICIT_RE = re.compile(
    r"\b(research ?p\w{2,5}r|literature review|write (a |an )?(paper|essay|article|report)|"
    r"\d+\s*paragraphs?|in detail|in depth|deep dive|langchain|langgraph|machine learning|"
    r"artificial intelligence|\bai\b in|medical imaging|telemedicine|robotic surgery|drug discovery|"
    r"clinical trials?|pathophysiology|mechanism of action|epidemiology)\b",
    re.I,
)

_LIFESTYLE_RE = re.compile(
    r"\b(diet( plan)?|meal plan|meals?|nutrition|calories|protein|carbs|keto|intermittent fasting|fasting|"
    r"weight (loss|gain)|lose weight|gain weight|lose fat|fat loss|bulk\w*|muscle (gain|building)|"
    r"jog\w*|run|running|walk\w*|swim\w*|cycling|exercise\w*|work ?outs?|gym|yoga|fitness|cardio|"
    r"stretch\w*|steps|sleep\w*|insomnia|nap|stress|meditat\w*|mindfulness|habits?|routine|hydrat\w*|"
    r"water intake|energy|tired|fatigue|supplements?|vitamins?|healthy (food|eating|lifestyle)|"
    r"what (should|can) i eat|posture|screen time)\b",
    re.I,
)

_RESEARCH_SCORE_RE = re.compile(
    r"\b(what (is|are)|how does|how do|explain|define|difference between|causes? of|symptoms? of|"
    r"treatment (for|of)|diagnos\w+|types of|stages of|effects? of|role of|compare|study|studies|evidence|"
    r"disease|disorder|syndrome|infection|cancer|diabetes|hypertension|cholesterol|asthma|"
    r"thyroid|kidney|liver|vaccines?|antibiotics?|immune|hormones?|genetic\w*)\b",
    re.I,
)

_REPORT_RE = re.compile(
    r"\b(my (lab |blood |test )?(report|results?|test|labs?|values?|cbc|scan|x-?ray)|the report|this report|"
    r"uploaded|abnormal values?|which values?|reference range|my (hba1c|glucose|hemoglobin|cholesterol|"
    r"creatinine|tsh|platelets?|wbc|rbc))\b",
    re.I,
)


def is_followup(message: str) -> bool:
    return bool(FOLLOWUP_RE.search(message or ""))


def refers_to_report(message: str) -> bool:
    return bool(_REPORT_RE.search(message or ""))


def detect_intent(message: str, last_intent: str | None = None, has_report: bool = False) -> str:
    msg = (message or "").strip()

    if is_emergency(msg):
        return "emergency"
    if has_report:
        return "report"
    if is_followup(msg) and last_intent in {"research", "lifestyle", "report", "general"}:
        return last_intent
    if _RESEARCH_EXPLICIT_RE.search(msg):
        return "research"

    lifestyle_hits = len(_LIFESTYLE_RE.findall(msg))
    research_hits = len(_RESEARCH_SCORE_RE.findall(msg))
    if lifestyle_hits and lifestyle_hits >= research_hits:
        return "lifestyle"
    if research_hits and len(msg.split()) >= 4:
        return "research"
    return "general"
