import pytest

from healthcare.emergency import match_emergency_template
from healthcare.routing import detect_intent, is_emergency


@pytest.mark.parametrize("message", [
    "someone collapsed and is not breathing",
    "my father has chest pain and is sweating",
    "I think my mother is having a stroke, her face is drooping",
    "my child is choking on food",
    "he fell from the roof and is bleeding",
    "bleeding won't stop after a deep cut",
    "I want to kill myself",
    "my friend took an overdose of pills",
    "I think my leg is broken",
    "we had a car accident",
    "baby having a seizure",
    "she is coughing up blood",
])
def test_real_emergencies_are_detected(message):
    assert is_emergency(message)
    assert detect_intent(message) == "emergency"


@pytest.mark.parametrize("message", [
    "what is normal blood pressure",
    "my blood sugar is 180 what should I eat",
    "is a crash diet safe before a wedding",
    "my back hurts after sitting all day",
    "I have a runny nose",
    "what are the symptoms of a stroke",
    "explain how heart attacks happen",
    "how to keep my blood pressure under control",
    "my gums bleed a little when brushing",
    "I have food poisoning symptoms, what should I eat",
    "what is a blood test for cholesterol",
])
def test_non_emergencies_are_not_misrouted(message):
    assert not is_emergency(message)


@pytest.mark.parametrize("message,expected", [
    ("make me a diet plan to lose 5 kg", "lifestyle"),
    ("can I jog after eating", "lifestyle"),
    ("how many hours of sleep do I need", "lifestyle"),
    ("write a research paper on AI in medical imaging", "research"),
    ("explain type 2 diabetes in 4 paragraphs", "research"),
    ("what are the causes of hypertension", "research"),
    ("hi", "general"),
    ("can I take paracetamol with ibuprofen", "general"),
])
def test_intents(message, expected):
    assert detect_intent(message) == expected


def test_followup_keeps_previous_intent():
    assert detect_intent("tell me more", last_intent="research") == "research"
    assert detect_intent("tell me more", last_intent="lifestyle") == "lifestyle"
    assert detect_intent("tell me more") == "general"


def test_report_intent_when_report_attached():
    assert detect_intent("is this normal?", has_report=True) == "report"
    # an emergency always wins, even with a report attached
    assert detect_intent("I have crushing chest pain now", has_report=True) == "emergency"


@pytest.mark.parametrize("message,expected_heading", [
    ("my child is choking", "choking"),
    ("he collapsed and is not breathing", "unresponsive"),
    ("my dad has chest pain", "heart attack"),
    ("her face is drooping, stroke?", "stroke"),
    ("he fell from a ladder and his leg is broken", "fracture"),
    ("deep cut, bleeding a lot", "bleeding"),
])
def test_emergency_templates(message, expected_heading):
    text = match_emergency_template(message)
    assert text and expected_heading in text.lower()
    assert "1122" in text


def test_crisis_template_is_supportive():
    text = match_emergency_template("I want to end my life")
    assert "not alone" in text and "988" in text
