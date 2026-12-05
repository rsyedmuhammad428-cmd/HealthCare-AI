"""
Vetted first-aid guidance for emergencies.

For known emergency categories we answer from fixed, reviewed templates instead
of free-form LLM text: it is instant, works offline, and cannot hallucinate a
dangerous instruction. The LLM is only used for emergencies that match no
category, and even then the generic template is the fallback.
"""

import re

CALL_LINE = (
    "🚨 **Call your local emergency number now** — **1122** (Pakistan), **911** (US/Canada), "
    "**112** (EU), **999** (UK). If you are alone, put the phone on speaker while you help."
)
FOOTER = (
    "⚠️ *This is first-aid guidance only, not a substitute for emergency services. "
    "Follow the instructions of the emergency operator.*"
)


def _card(title: str, steps: list[str], call_line: str = CALL_LINE) -> str:
    body = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    return f"{call_line}\n\n### {title}\n{body}\n\n{FOOTER}"


_TEMPLATES = [
    (
        r"suicid|kill (my|him|her)self|want to die|end (my|his|her) life|self[- ]harm",
        lambda: (
            "💙 **You are not alone, and help is available right now.**\n\n"
            "If you are in immediate danger or have already hurt yourself, **call 1122 (Pakistan), "
            "911 (US), 112 (EU) or 999 (UK)** now. In the US you can also call or text **988** "
            "(Suicide & Crisis Lifeline).\n\n"
            "### Right now\n"
            "1. Move away from anything you could use to hurt yourself, or ask someone to remove it.\n"
            "2. Call or message one person you trust and tell them how you feel — you don't have to explain everything.\n"
            "3. If you can, go to a place where other people are around.\n"
            "4. These feelings can pass with support. A doctor, psychiatrist or psychologist can help, and asking for help is a strong step.\n\n"
            "If you'd like, tell me what's going on — I'm here to listen."
        ),
    ),
    (
        r"chok",
        lambda: _card("First aid for choking (adult or child over 1 year)", [
            "If the person **can cough or speak**, encourage them to keep coughing. Do not hit their back yet.",
            "If they **cannot breathe, speak or cough**: stand behind them, lean them forward and give up to **5 firm back blows** between the shoulder blades.",
            "Then give up to **5 abdominal thrusts**: fist just above the navel, other hand over it, pull sharply **inward and upward**.",
            "Repeat 5 back blows and 5 abdominal thrusts until the object comes out or help arrives.",
            "If they become **unresponsive**, lower them to the ground and start **CPR** (30 chest compressions, then check the mouth for the object).",
            "For a **baby under 1 year**: use back blows and **chest thrusts with two fingers** — never abdominal thrusts.",
        ]),
    ),
    (
        r"not breathing|stopped breathing|no pulse|cardiac arrest|unresponsive|unconscious|collapsed",
        lambda: _card("If the person is unresponsive", [
            "Check for danger, then tap their shoulders and shout. Check for **normal breathing for up to 10 seconds**.",
            "If they are **not breathing normally**, start **hands-only CPR**: heel of hand in the centre of the chest, push **5–6 cm deep at 100–120 per minute**. Don't stop.",
            "Send someone to bring an **AED (defibrillator)** if one is nearby and follow its voice prompts.",
            "If they **are breathing**, roll them onto their side into the **recovery position** and keep checking their breathing.",
            "Do not give food or water.",
        ]),
    ),
    (
        r"anaphyla|severe allergic|throat (is )?(swelling|closing)|tongue (is )?swelling",
        lambda: _card("Severe allergic reaction (anaphylaxis)", [
            "If they have an **adrenaline auto-injector (EpiPen)**, use it now in the outer thigh — through clothing is fine.",
            "Lay them flat with legs raised; if breathing is hard, let them **sit up**. Do not let them stand or walk.",
            "If there is no improvement after **5 minutes**, give a second auto-injector if available.",
            "Remove the trigger if possible (e.g., stinger scraped away, stop eating the food).",
            "If they stop breathing normally, start **CPR**.",
        ]),
    ),
    (
        r"chest (pain|tightness|pressure)|crushing|heart attack",
        lambda: _card("Possible heart attack", [
            "Have the person **stop all activity and sit down** in a comfortable, half-sitting position.",
            "Loosen tight clothing and keep them calm. **Do not let them drive themselves** to hospital.",
            "If they are **not allergic to aspirin** and have no bleeding problem, the emergency operator may advise chewing **one 300 mg aspirin** — follow their advice.",
            "If they have prescribed **nitroglycerin** spray/tablets, help them use it as prescribed.",
            "If they become unresponsive and stop breathing normally, start **hands-only CPR** and use an AED if available.",
        ]),
    ),
    (
        r"stroke|droop|slurred speech",
        lambda: _card("Possible stroke — act F.A.S.T.", [
            "**F**ace: is one side drooping when they smile?",
            "**A**rms: can they raise both arms, or does one drift down?",
            "**S**peech: is it slurred or strange?",
            "**T**ime: if you see any of these, call emergency services **immediately** and **note the time symptoms started** — doctors need it.",
            "Do **not** give food, drink or medicines (including aspirin) — swallowing may be affected and some strokes involve bleeding.",
            "If they are drowsy or vomiting, place them in the **recovery position**.",
        ]),
    ),
    (
        r"seizure|convulsi",
        lambda: _card("Seizure", [
            "Stay calm and **time the seizure**.",
            "Move hard or sharp objects away and **cushion their head**. Do **not** restrain them.",
            "Do **not** put anything in their mouth.",
            "When the shaking stops, roll them into the **recovery position** and stay with them until fully awake.",
            "Call emergency services if the seizure lasts **more than 5 minutes**, repeats, it is their first seizure, they are injured, pregnant, or don't wake up.",
        ]),
    ),
    (
        r"overdos|poison|swallowed",
        lambda: _card("Poisoning or overdose", [
            "Find out **what was taken, how much, and when** — keep the packet or bottle to show the paramedics.",
            "Do **not** make them vomit unless a medical professional tells you to.",
            "If chemicals are on the skin or in the eyes, rinse with **running water for 15–20 minutes**.",
            "If they are drowsy, place them in the **recovery position**; if they stop breathing normally, start **CPR**.",
        ]),
    ),
    (
        r"bleed|blood|hemorrhag|haemorrhag|wound|cut|stab|shot",
        lambda: _card("Severe bleeding", [
            "Wear gloves if available. **Press firmly** on the wound with a clean cloth or bandage.",
            "**Keep pressing** — don't lift the cloth to check. If blood soaks through, add more cloth on top.",
            "If an object is **stuck in the wound, do not remove it** — press around it.",
            "Have the person **lie down** and keep them warm to reduce the risk of shock.",
            "For life-threatening bleeding from an arm or leg that pressure cannot stop, a **tourniquet** 5–7 cm above the wound may be used if you are trained.",
            "Coughing or vomiting blood, or heavy bleeding in pregnancy, always needs emergency care.",
        ]),
    ),
    (
        r"burn|electric|electrocuted",
        lambda: _card("Burns or electric shock", [
            "For electric shock: **switch off the power** before touching the person.",
            "Cool the burn under **cool running water for 20 minutes**. Do not use ice, toothpaste, butter or oil.",
            "Remove rings, watches and clothing near the burn unless stuck to the skin.",
            "Cover loosely with **cling film** or a clean, non-fluffy cloth.",
            "Get emergency care for burns larger than the person's hand, on the face, hands, feet, genitals, or any electrical/chemical burn.",
        ]),
    ),
    (
        r"broken|fracture|dislocat|bone|fell|fall|accident|crash|hit by|head injury|hit (my|his|her) head",
        lambda: _card("Fall, accident or suspected fracture", [
            "Make sure the area is safe. If a **neck or back injury** is possible, **do not move the person** unless they are in danger — keep the head and neck still.",
            "Control any bleeding with **firm pressure** using a clean cloth.",
            "**Immobilise** the injured limb in the position you found it (pad with clothing or a rolled towel). Do not try to straighten it.",
            "Apply a **cold pack wrapped in cloth** for up to 20 minutes to reduce swelling.",
            "After a head injury, watch for **vomiting, confusion, drowsiness, severe headache or unequal pupils** — these need emergency care.",
            "Don't give food or drink in case surgery is needed.",
        ]),
    ),
]
_COMPILED = [(re.compile(pattern, re.I), builder) for pattern, builder in _TEMPLATES]

GENERIC = _card("While you wait for help", [
    "Make sure the scene is safe for you and the person.",
    "Keep the person still, calm and warm. Loosen tight clothing.",
    "If they stop breathing normally, start **hands-only CPR** (hard and fast in the centre of the chest).",
    "Do not give food or drink.",
    "Note what happened and when, and any medicines they take, for the paramedics.",
])


def match_emergency_template(message: str) -> str | None:
    """Return vetted guidance for a known emergency category, or None."""
    for pattern, builder in _COMPILED:
        if pattern.search(message or ""):
            return builder()
    return None
