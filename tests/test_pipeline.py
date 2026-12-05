"""Graph-level tests with the LLM and retrieval mocked (no network)."""

from langchain_core.messages import AIMessage, HumanMessage

import healthcare.nodes as nodes
from healthcare.graph import chat
from healthcare.retrieval import Source, clean_query

SOURCES = [
    Source("Diabetes (MedlinePlus)", "https://medlineplus.gov/diabetes.html", "Diabetes is ...", "MedlinePlus"),
    Source("Type 2 diabetes (Wikipedia)", "https://en.wikipedia.org/wiki/Type_2_diabetes", "T2D is ...", "Wikipedia"),
]


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        if isinstance(self.reply, Exception):
            raise self.reply
        return AIMessage(content=self.reply)


def install(monkeypatch, reply, sources=SOURCES):
    llm = FakeLLM(reply)
    monkeypatch.setattr(nodes, "get_llm", lambda agent: llm)
    monkeypatch.setattr(nodes, "retrieve", lambda query, include_web=True: list(sources))
    return llm


def test_invalid_citations_are_removed_and_sources_appended(monkeypatch):
    install(monkeypatch, "Diabetes raises blood sugar [1]. A made-up claim [7]. Both [1, 2].\n\n"
                         "References:\n1. Fake Journal, https://fake.example.com")
    out = chat("what is type 2 diabetes and how does it affect the body")
    text = out["response"]
    assert out["intent"] == "research"
    assert "[7]" not in text and "fake.example.com" not in text
    assert "[1][2]" in text
    assert "**Sources:**" in text and "https://medlineplus.gov/diabetes.html" in text


def test_sources_and_history_reach_the_model(monkeypatch):
    llm = install(monkeypatch, "Answer [1].")
    chat("tell me more", history=[{"message": "what is diabetes", "response": "Diabetes is..."}],
         last_intent="research")
    system, *rest = llm.calls[0]
    assert "medlineplus.gov/diabetes.html" in system.content
    assert "ACCURACY RULES" in system.content
    assert isinstance(rest[0], HumanMessage) and rest[0].content == "what is diabetes"
    assert rest[-1].content == "tell me more"


def test_emergency_uses_vetted_template_without_llm(monkeypatch):
    llm = install(monkeypatch, "should not be used")
    out = chat("my dad collapsed and is not breathing")
    assert out["intent"] == "emergency"
    assert "CPR" in out["response"]
    assert llm.calls == []


def test_llm_outage_falls_back_to_sources(monkeypatch):
    install(monkeypatch, RuntimeError("rate limited"))
    out = chat("what are the symptoms of type 2 diabetes")
    assert "couldn't reach the AI service" in out["response"]
    assert "https://medlineplus.gov/diabetes.html" in out["response"]


def test_report_question_uses_report_and_rule_checks(monkeypatch):
    llm = install(monkeypatch, "Your glucose of 112 mg/dL is above the range.")
    report = {"filename": "labs.txt", "text": "Glucose Fasting 112 mg/dL", "vitals": {"glucose": "112 mg/dL"}}
    out = chat("is my report normal?", report=report)
    assert out["intent"] == "report"
    system = llm.calls[0][0].content
    assert "Glucose Fasting 112 mg/dL" in system and "prediabetes range" in system
    assert "not a diagnosis" in out["response"]


def test_report_outage_gives_rule_based_summary(monkeypatch):
    install(monkeypatch, RuntimeError("down"))
    report = {"filename": "labs.txt", "text": "Glucose Fasting 112 mg/dL", "vitals": {"glucose": "112 mg/dL"}}
    out = chat("explain my report", report=report)
    assert "prediabetes range" in out["response"]


def test_clean_query():
    assert clean_query("Please write a research paper on AI in medical imaging in 5 paragraphs") == \
        "AI in medical imaging"
    assert clean_query("tell me about diabetes") == "diabetes"


def test_model_written_sources_line_is_removed(monkeypatch):
    install(monkeypatch, "Short answer [1].\n\n*Sources: [1], [2]*")
    text = chat("can I take paracetamol and ibuprofen together")["response"]
    assert "*Sources: [1], [2]*" not in text
    assert text.count("Sources:") == 1


def test_fullwidth_citations_are_normalised(monkeypatch):
    install(monkeypatch, "Max dose is 4 g【1】 and see also【2†source】.")
    text = chat("can I take paracetamol and ibuprofen together")["response"]
    assert "【" not in text and "**Sources:**" in text


def test_trusted_sources_rank_first():
    from healthcare.retrieval import _rank_key
    junk = Source("Normal blood pressure chart blood pressure", "https://www.youtube.com/watch?v=x", "blood pressure", "Web")
    nhs = Source("High blood pressure", "https://www.nhs.uk/conditions/high-blood-pressure/", "...", "Web")
    q = {"normal", "blood", "pressure"}
    assert sorted([junk, nhs], key=lambda s: _rank_key(q, s))[0] is nhs
