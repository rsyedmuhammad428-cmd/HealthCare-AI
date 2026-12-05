import healthcare.nodes as nodes
from healthcare.knowledge import lookup
from healthcare.retrieval import format_sources_for_prompt


def test_reference_facts_match_common_numeric_questions():
    assert "4 g" in lookup("can I take panadol twice")[0].text
    assert "Stage 1 hypertension: systolic 130–139" in lookup("what is normal blood pressure")[0].text
    assert "23" in lookup("ideal BMI for pakistani adults")[0].text
    assert lookup("tell me a joke") == []


def test_reference_facts_come_first_and_are_labelled(monkeypatch):
    monkeypatch.setattr(nodes, "retrieve", lambda query, include_web=True: [])
    sources = nodes.gather_sources("paracetamol and ibuprofen together")
    assert [s.origin for s in sources] == ["Reference", "Reference"]
    assert "Reference (curated guideline facts)" in format_sources_for_prompt(sources)
