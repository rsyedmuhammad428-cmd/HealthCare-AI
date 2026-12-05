"""
Retrieval layer (the "R" in RAG).

Pulls short, citable evidence from trusted public sources in parallel:
  * MedlinePlus (U.S. National Library of Medicine) health topics
  * Wikipedia (search + page summary)
  * DuckDuckGo web results (snippets only)

Every result is a `Source` with a title, URL and plain-text excerpt. Sources are
ranked by lexical overlap with the query and numbered so the LLM can cite them
as [1], [2], ... and the app can verify those citations afterwards.
"""

from __future__ import annotations

import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from functools import lru_cache

WEB_SEARCH_ENABLED = os.getenv("WEB_SEARCH_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
TIMEOUT_SECONDS = float(os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "8"))
USER_AGENT = "HealthCareAI/2.0 (educational health assistant)"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was",
    "be", "it", "its", "this", "that", "what", "which", "how", "why", "when", "who", "do", "does",
    "can", "could", "should", "would", "i", "me", "my", "you", "your", "we", "our", "about",
    "please", "tell", "explain", "give", "write", "describe", "detail", "details", "more",
    "paragraph", "paragraphs", "research", "paper", "essay", "report", "brief", "short", "long",
    "some", "any", "there", "if", "at", "by", "from", "as", "so", "than", "then", "also", "very",
    "get", "have", "has", "had", "make", "help", "need", "want", "know", "like", "just", "much",
    "many", "lot", "really", "plan", "best", "good", "ok", "okay", "hi", "hello",
}


# Reputable medical publishers. Web results from these domains are ranked above
# generic sites, which cuts down on answers built from low-quality pages.
TRUSTED_DOMAINS = (
    "nih.gov", "medlineplus.gov", "cdc.gov", "who.int", "nhs.uk", "mayoclinic.org",
    "clevelandclinic.org", "hopkinsmedicine.org", "heart.org", "diabetes.org", "cancer.org",
    "cancer.gov", "fda.gov", "nice.org.uk", "patient.info", "radiologyinfo.org", "aafp.org",
    "kidney.org", "diabetes.org.uk", "bhf.org.uk", "health.harvard.edu", "msdmanuals.com",
)


def is_trusted(url: str) -> bool:
    host = urllib.parse.urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in TRUSTED_DOMAINS)


@dataclass(frozen=True)
class Source:
    title: str
    url: str
    text: str
    origin: str  # "Reference" (curated, see knowledge.py) | "MedlinePlus" | "Wikipedia" | "Web"


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS and len(t) > 2}


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # end on a sentence boundary when possible
    stop = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[: stop + 1] if stop > limit * 0.5 else cut.rstrip()) + " …"


def _get(url: str, ua: str = USER_AGENT) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
        return resp.read()


def clean_query(text: str, max_words: int = 10) -> str:
    """Turn a chatty user message into a compact search query."""
    text = re.sub(r"\[Attached File:.*", " ", text or "", flags=re.S)
    text = re.sub(
        r"\b(please|can you|could you|tell me( more)?( about)?|explain|describe|write( me)?( an?)?|"
        r"in \d+ paragraphs?|\d+ paragraphs?|research paper( on| about)?|literature review( on| about)?|"
        r"essay( on| about)?|in detail|detailed|i want to know|i need)\b",
        " ",
        text,
        flags=re.I,
    )
    words = re.findall(r"[A-Za-z0-9'\-]+", text)
    return " ".join(words[:max_words]).strip()


# ── Individual providers ──────────────────────────────────────────────────────

def search_medlineplus(query: str, limit: int = 2) -> list[Source]:
    url = (
        "https://wsearch.nlm.nih.gov/ws/query?db=healthTopics&retmax="
        f"{limit}&term=" + urllib.parse.quote(query)
    )
    root = ElementTree.fromstring(_get(url))
    sources = []
    for doc in root.iter("document"):
        fields = {}
        for content in doc.findall("content"):
            fields.setdefault(content.get("name"), _strip_html("".join(content.itertext())))
        summary = fields.get("FullSummary") or fields.get("snippet") or ""
        if summary:
            sources.append(Source(
                title=f"{fields.get('title', 'MedlinePlus')} (MedlinePlus)",
                url=doc.get("url", "https://medlineplus.gov"),
                text=_truncate(summary, 1100),
                origin="MedlinePlus",
            ))
    return sources[:limit]


def search_wikipedia(query: str, limit: int = 1) -> list[Source]:
    search_url = (
        "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit="
        f"{limit}&srsearch=" + urllib.parse.quote(query)
    )
    hits = json.loads(_get(search_url)).get("query", {}).get("search", [])
    sources = []
    for hit in hits[:limit]:
        title = hit["title"]
        summary_url = (
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + urllib.parse.quote(title.replace(" ", "_"))
        )
        data = json.loads(_get(summary_url))
        extract = (data.get("extract") or "").strip()
        page = (data.get("content_urls") or {}).get("desktop", {}).get("page") or (
            "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        )
        if extract:
            sources.append(Source(f"{title} (Wikipedia)", page, _truncate(extract, 900), "Wikipedia"))
    return sources


def search_duckduckgo(query: str, limit: int = 5) -> list[Source]:
    page = _get("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query), BROWSER_UA)
    page = page.decode("utf-8", errors="ignore")
    links = re.findall(r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(r'<a[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>', page, re.S)
    sources = []
    for (raw_url, raw_title), snippet in zip(links, snippets):
        url = raw_url
        if "uddg=" in raw_url:
            url = urllib.parse.parse_qs(urllib.parse.urlparse(raw_url).query).get("uddg", [raw_url])[0]
        elif raw_url.startswith("//"):
            url = "https:" + raw_url
        if "duckduckgo.com/y.js" in url:  # sponsored result
            continue
        text = _strip_html(snippet)
        if text:
            sources.append(Source(_strip_html(raw_title), url, _truncate(text, 400), "Web"))
        if len(sources) >= limit:
            break
    return sources


# ── Orchestration ─────────────────────────────────────────────────────────────

def _trust_tier(source: Source) -> int:
    """0 = authoritative medical publisher, 1 = encyclopedia, 2 = any other website."""
    if source.origin in ("Reference", "MedlinePlus") or (source.origin == "Web" and is_trusted(source.url)):
        return 0
    if source.origin == "Wikipedia":
        return 1
    return 2


def _rank_key(query_tokens: set[str], source: Source) -> tuple[int, int]:
    """Trust tier first, then lexical relevance (title matches count double)."""
    relevance = 2 * len(query_tokens & _tokens(source.title)) + len(query_tokens & _tokens(source.text))
    return (_trust_tier(source), -relevance)


@lru_cache(maxsize=256)
def _retrieve_cached(query: str, include_web: bool, max_sources: int) -> tuple[Source, ...]:
    providers = [search_medlineplus, search_wikipedia]
    if include_web:
        providers.append(search_duckduckgo)

    pool = ThreadPoolExecutor(max_workers=len(providers))
    futures = {pool.submit(p, query): p.__name__ for p in providers}
    done, _ = wait(futures, timeout=TIMEOUT_SECONDS + 2)
    pool.shutdown(wait=False, cancel_futures=True)

    collected: list[Source] = []
    for future in done:
        try:
            collected.extend(future.result())
        except Exception as exc:  # network errors, parse errors, rate limits
            print(f"[retrieval] {futures[future]} failed: {exc}")

    q_tokens = _tokens(query)
    seen_urls = set()
    ranked = []
    for src in sorted(collected, key=lambda s: _rank_key(q_tokens, s)):
        if src.url in seen_urls:
            continue
        # Drop sources that share no meaningful words with the question:
        # irrelevant context is a leading cause of confident wrong answers.
        if q_tokens and not (q_tokens & (_tokens(src.title) | _tokens(src.text))):
            continue
        seen_urls.add(src.url)
        ranked.append(src)
    return tuple(ranked[:max_sources])


def retrieve(query: str, include_web: bool = True, max_sources: int = 5) -> list[Source]:
    """Return ranked, de-duplicated sources for `query` (empty list on failure)."""
    if not WEB_SEARCH_ENABLED:
        return []
    q = clean_query(query)
    if len(q) < 3:
        return []
    try:
        results = list(_retrieve_cached(q.lower(), include_web, max_sources))
    except Exception as exc:
        print(f"[retrieval] failed for {q!r}: {exc}")
        return []
    if not results:
        _retrieve_cached.cache_clear()  # don't cache transient outages
    return results


def format_sources_for_prompt(sources: list[Source]) -> str:
    if not sources:
        return "(No sources were retrieved for this question.)"
    blocks = [
        f"[{i}] {s.title}{' — Reference (curated guideline facts)' if s.origin == 'Reference' else ''}\n"
        f"URL: {s.url}\n{s.text}"
        for i, s in enumerate(sources, 1)
    ]
    return "\n\n".join(blocks)
