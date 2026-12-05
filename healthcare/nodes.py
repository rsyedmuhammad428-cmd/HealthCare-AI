"""
LangGraph nodes: triage -> one specialist agent.

Each specialist follows the same grounded-generation pipeline:
  1. retrieve evidence (MedlinePlus / Wikipedia / web), or use the uploaded report
  2. generate with strict anti-hallucination rules and a low temperature
  3. verify citations: drop [n] markers that don't match a retrieved source,
     and append the source list from the retrieval results, not from the model
If every LLM provider fails, the user gets the retrieved sources (or a
rule-based report summary) instead of a bare error.
"""

import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from healthcare import prompts
from healthcare.emergency import GENERIC as GENERIC_EMERGENCY, match_emergency_template
from healthcare.knowledge import lookup as lookup_reference
from healthcare.models import get_llm
from healthcare.report_parser import build_report_context, local_report_summary
from healthcare.retrieval import Source, format_sources_for_prompt, is_trusted, retrieve
from healthcare.routing import detect_intent, is_followup

HISTORY_MESSAGES = 6
HISTORY_CHARS = 1500
MAX_SOURCES = 6

DISCLAIMERS = {
    "general": "⚕️ *Educational information only — please consult a doctor for personal medical advice.*",
    "research": "⚕️ *AI-generated educational content, not a peer-reviewed publication. Consult a qualified healthcare professional for personal advice.*",
    "lifestyle": "⚠️ *General wellness guidance. If you have a medical condition, are pregnant, or symptoms persist, check with a doctor first.*",
    "report": "⚕️ *This explanation is not a diagnosis. Please review your results with your doctor.*",
}

_SMALL_TALK_RE = re.compile(
    r"^\s*(hi+|hello|hey|salam|assalam\w*|aoa|good (morning|evening|afternoon|night)|thanks?( you)?|"
    r"thank you|ok(ay)?|bye|goodbye|who are you|what (can|do) you do|help)\W*$",
    re.I,
)
_CITATION_RE = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]")
_REFERENCE_HEADING_RE = re.compile(
    r"^\s*(#+\s*)?\**\s*(references|sources|citations|bibliography)\s*\**:?\s*\**\s*$",
    re.I | re.M,
)
# e.g. "*Sources: [1], [2]*" written by the model despite instructions
_INLINE_SOURCES_LINE_RE = re.compile(
    r"^\s*[*_]*\s*(sources?|references?|citations?)\s*:?\s*(\[\d+\][,;\s]*)+[*_]*\s*$",
    re.I | re.M,
)
_FULLWIDTH_CITATION_RE = re.compile(r"【(\d+)(?:†[^】]*)?】")
_THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)
_PARAGRAPHS_RE = re.compile(r"(\d+)\s*paragraphs?", re.I)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _history(state) -> list:
    msgs = []
    for m in (state.get("history") or [])[-HISTORY_MESSAGES:]:
        if isinstance(m, AIMessage) and len(m.content) > HISTORY_CHARS:
            m = AIMessage(content=m.content[:HISTORY_CHARS] + " …")
        msgs.append(m)
    return msgs


def _search_query(state) -> str:
    """Follow-ups like "tell me more" carry no topic; borrow it from the last user turn."""
    message = state["message"]
    if is_followup(message) or len(message.split()) < 4:
        previous = [m.content for m in (state.get("history") or []) if isinstance(m, HumanMessage)]
        if previous:
            return f"{previous[-1]} {message}"
    return message


def _invoke(agent: str, system_prompt: str, state) -> str:
    messages = [SystemMessage(content=system_prompt), *_history(state), HumanMessage(content=state["message"])]
    response = get_llm(agent).invoke(messages)
    content = response.content if hasattr(response, "content") else str(response)
    if isinstance(content, list):  # some providers return content blocks
        content = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    content = _THINK_RE.sub("", content).strip()
    if not content:
        raise RuntimeError("Model returned an empty response")
    return content


def verify_citations(text: str, sources: list[Source]) -> tuple[str, list[int]]:
    """Remove citations that point to non-existent sources; return the cited source numbers."""
    cited: list[int] = []

    def replace(match: re.Match) -> str:
        numbers = []
        for part in re.split(r"\s*,\s*", match.group(1)):
            bounds = [int(x) for x in re.split(r"\s*[–-]\s*", part) if x]
            span = range(bounds[0], bounds[-1] + 1) if len(bounds) == 2 and bounds[1] - bounds[0] < 10 else bounds
            numbers.extend(n for n in span if 1 <= n <= len(sources))
        valid = sorted(set(numbers))
        for n in valid:
            if n not in cited:
                cited.append(n)
        return "".join(f"[{n}]" for n in valid)

    text = _CITATION_RE.sub(replace, text)
    return re.sub(r"[ \t]+([.,;:])", r"\1", text), sorted(cited)


def finalize(text: str, intent: str, sources: list[Source]) -> str:
    # The model is told not to write its own reference list; drop one if it does,
    # because model-written references are where fabricated URLs come from.
    heading = list(_REFERENCE_HEADING_RE.finditer(text))
    if heading and heading[-1].start() > len(text) * 0.5:
        text = text[: heading[-1].start()].rstrip()

    text = _FULLWIDTH_CITATION_RE.sub(r"[\1]", text)  # gpt-oss sometimes cites as 【1】 or 【1†source】
    text = _INLINE_SOURCES_LINE_RE.sub("", text).rstrip()
    text, cited = verify_citations(text, sources)
    parts = [text]
    if sources:
        if cited:
            lines = [f"[{n}] [{sources[n - 1].title}]({sources[n - 1].url})" for n in cited]
            parts.append("**Sources:**\n" + "\n".join(lines))
        else:
            reading = [s for s in sources if s.origin != "Web" or is_trusted(s.url)][:3]
            if reading:
                parts.append("**Further reading:**\n" + "\n".join(f"- [{s.title}]({s.url})" for s in reading))
    if intent in DISCLAIMERS:
        parts.append(DISCLAIMERS[intent])
    return "\n\n".join(parts)


def offline_answer(intent: str, sources: list[Source]) -> str:
    """Grounded fallback when no LLM provider is reachable."""
    if not sources:
        return (
            "⚠️ I couldn't reach the AI service right now, so I can't answer this reliably. "
            "Please try again in a minute."
        )
    lines = [
        "⚠️ I couldn't reach the AI service right now. Here is what trusted sources say about your question:",
    ]
    for s in sources[:3]:
        lines.append(f"**[{s.title}]({s.url})**\n{s.text}")
    if intent in DISCLAIMERS:
        lines.append(DISCLAIMERS[intent])
    return "\n\n".join(lines)


def gather_sources(query: str) -> list[Source]:
    """Curated reference facts first, then live retrieval results."""
    sources = lookup_reference(query)
    seen = {s.url for s in sources}
    sources += [s for s in retrieve(query) if s.url not in seen]
    return sources[:MAX_SOURCES]


def _grounded_agent(intent: str, state, build_prompt, use_retrieval: bool = True) -> dict:
    sources = gather_sources(_search_query(state)) if use_retrieval else []
    try:
        draft = _invoke(intent, build_prompt(format_sources_for_prompt(sources)), state)
    except Exception as exc:
        print(f"[{intent}] LLM failed: {exc}")
        return {"response": offline_answer(intent, sources)}
    return {"response": finalize(draft, intent, sources)}


# ── Nodes ────────────────────────────────────────────────────────────────────

def triage_node(state) -> dict:
    intent = detect_intent(
        state["message"],
        last_intent=state.get("last_intent"),
        has_report=bool(state.get("report")),
    )
    return {"intent": intent}


def emergency_node(state) -> dict:
    template = match_emergency_template(state["message"])
    if template:
        return {"response": template}
    try:
        return {"response": _invoke("emergency", prompts.EMERGENCY_PROMPT, state)}
    except Exception as exc:
        print(f"[emergency] LLM failed: {exc}")
        return {"response": GENERIC_EMERGENCY}


def general_node(state) -> dict:
    small_talk = bool(_SMALL_TALK_RE.match(state["message"]))
    return _grounded_agent("general", state, prompts.general_prompt, use_retrieval=not small_talk)


def research_node(state) -> dict:
    match = _PARAGRAPHS_RE.search(state["message"])
    paragraphs = max(2, min(int(match.group(1)), 12)) if match else None
    return _grounded_agent("research", state, lambda src: prompts.research_prompt(src, paragraphs))


def lifestyle_node(state) -> dict:
    return _grounded_agent("lifestyle", state, prompts.lifestyle_prompt)


def report_node(state) -> dict:
    report = state.get("report") or {}
    try:
        draft = _invoke("report", prompts.report_prompt(build_report_context(report)), state)
    except Exception as exc:
        print(f"[report] LLM failed: {exc}")
        return {"response": local_report_summary(report)}
    return {"response": finalize(draft, "report", [])}


def route(state) -> str:
    return state.get("intent") or "general"
