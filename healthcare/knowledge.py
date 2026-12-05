"""
Curated reference facts (local knowledge base).

LLMs most often get *numbers* wrong: blood-pressure categories, lab cut-offs,
maximum doses. These short fact sheets come from the organisation linked in
each entry and are added as the first sources whenever a question matches, so
the model quotes verified thresholds instead of recalling them.
Keep entries short, factual and linked to their source. Review them when
guidelines change.
"""

import re

from healthcare.retrieval import Source

_FACTS = [
    (
        r"blood pressure|\bbp\b|hypertension|hypotension|systolic|diastolic",
        Source(
            "Blood pressure categories (American Heart Association)",
            "https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings",
            "Adult blood pressure categories (mm Hg): Normal: systolic below 120 AND diastolic below 80. "
            "Elevated: systolic 120–129 AND diastolic below 80. Stage 1 hypertension: systolic 130–139 OR "
            "diastolic 80–89. Stage 2 hypertension: systolic 140 or higher OR diastolic 90 or higher. "
            "Severe hypertension / hypertensive crisis: above 180 and/or above 120 — seek medical care "
            "immediately, especially with chest pain, shortness of breath, weakness, vision or speech changes. "
            "Diagnosis is based on the average of two or more readings on two or more occasions.",
            "Reference",
        ),
    ),
    (
        r"sugar|glucose|diabet|hba1c|\ba1c\b|prediabet|insulin resistance|hypoglyc",
        Source(
            "Diabetes diagnosis cut-offs (American Diabetes Association)",
            "https://diabetes.org/about-diabetes/diagnosis",
            "Fasting plasma glucose (no food for at least 8 hours): normal below 100 mg/dL (5.6 mmol/L); "
            "prediabetes 100–125 mg/dL; diabetes 126 mg/dL (7.0 mmol/L) or higher. HbA1c: normal below 5.7%; "
            "prediabetes 5.7–6.4%; diabetes 6.5% or higher. 2-hour oral glucose tolerance test: normal below "
            "140 mg/dL; prediabetes 140–199; diabetes 200 or higher. A random glucose of 200 mg/dL or higher "
            "with classic symptoms also indicates diabetes. Results are normally confirmed by repeat testing. "
            "Low blood sugar (hypoglycaemia) is generally below 70 mg/dL (3.9 mmol/L).",
            "Reference",
        ),
    ),
    (
        r"cholesterol|\bldl\b|\bhdl\b|triglycerid|lipid",
        Source(
            "Cholesterol levels (MedlinePlus / NCEP adult ranges)",
            "https://medlineplus.gov/cholesterollevelswhatyouneedtoknow.html",
            "Adult lipid ranges (mg/dL): Total cholesterol: below 200 desirable, 200–239 borderline high, "
            "240 or higher high. LDL: below 100 optimal, 100–129 near optimal, 130–159 borderline high, "
            "160–189 high, 190 or higher very high. HDL: below 40 is low (a risk factor); 60 or higher is "
            "protective. Triglycerides: below 150 normal, 150–199 borderline high, 200–499 high, 500 or higher "
            "very high. Treatment targets depend on a person's overall cardiovascular risk.",
            "Reference",
        ),
    ),
    (
        r"\bbmi\b|body mass index|overweight|obes|underweight|ideal weight|healthy weight",
        Source(
            "BMI categories (WHO) and Asian cut-offs (WHO expert consultation, Lancet 2004)",
            "https://pubmed.ncbi.nlm.nih.gov/14726171/",
            "BMI = weight (kg) / height (m)². WHO adult categories: below 18.5 underweight; 18.5–24.9 normal; "
            "25–29.9 overweight; 30 or higher obese. For Asian populations, including South Asians, a WHO expert "
            "consultation found higher health risk at lower BMI and proposed public-health action points at "
            "23 (increased risk) and 27.5 (high risk). BMI does not distinguish muscle from fat; waist "
            "circumference adds information.",
            "Reference",
        ),
    ),
    (
        r"heart rate|pulse|breathing rate|respiratory rate|body temperature|fever|oxygen|spo2|saturation|vital signs",
        Source(
            "Normal adult vital signs (Cleveland Clinic)",
            "https://my.clevelandclinic.org/health/articles/10881-vital-signs",
            "Typical resting values for healthy adults: heart rate 60–100 beats per minute (well-trained "
            "athletes can be lower); breathing rate 12–20 breaths per minute; body temperature about "
            "36.1–37.2 °C (97–99 °F), with 38 °C (100.4 °F) or higher usually considered a fever; blood oxygen "
            "saturation (SpO2) about 95–100%.",
            "Reference",
        ),
    ),
    (
        r"paracetamol|acetaminophen|panadol|calpol|tylenol",
        Source(
            "Paracetamol for adults (NHS)",
            "https://www.nhs.uk/medicines/paracetamol-for-adults/",
            "Usual adult dose: 1 or 2 × 500 mg tablets (500 mg–1 g), at least 4 hours between doses. "
            "Maximum: 8 × 500 mg tablets (4 g) in 24 hours. Lower maximum doses may be needed for people who "
            "weigh under 50 kg, have liver or kidney problems, or drink heavily — ask a pharmacist or doctor. "
            "Do not take with other medicines that contain paracetamol (many cold and flu remedies do). "
            "An overdose can cause serious liver damage even if the person feels well — get emergency help.",
            "Reference",
        ),
    ),
    (
        r"ibuprofen|brufen|advil|nurofen|nsaid|painkiller",
        Source(
            "Ibuprofen for adults (NHS)",
            "https://www.nhs.uk/medicines/ibuprofen-for-adults/",
            "Usual adult dose for most 200 mg tablets: 1 or 2 tablets (200–400 mg) up to 3 times a day, "
            "ideally with or after food, at least 4 hours apart; do not take more than 6 × 200 mg tablets "
            "(1,200 mg) in 24 hours unless a doctor advises. Ibuprofen can be taken with paracetamol. "
            "Check with a doctor or pharmacist first if you have had a stomach ulcer or bleeding, have kidney, "
            "liver or heart problems, high blood pressure, asthma worsened by NSAIDs, take blood thinners, "
            "or are pregnant.",
            "Reference",
        ),
    ),
    (
        r"exercise|physical activity|workout|work out|how much (should i )?walk|steps|cardio|fitness",
        Source(
            "Physical activity guidelines (WHO)",
            "https://www.who.int/news-room/fact-sheets/detail/physical-activity",
            "Adults (18–64) should do at least 150–300 minutes of moderate-intensity aerobic activity, or "
            "75–150 minutes of vigorous activity, per week (or a combination), plus muscle-strengthening "
            "activities on 2 or more days a week. Reduce sedentary time; any activity is better than none.",
            "Reference",
        ),
    ),
    (
        r"sleep|insomnia|neend|nind",
        Source(
            "How much sleep is enough (NHLBI, U.S. National Institutes of Health)",
            "https://www.nhlbi.nih.gov/health/sleep/how-much-sleep",
            "Adults generally need 7 or more hours of sleep per night; adults who sleep less than 7 hours a "
            "night may have more health issues. Teenagers need about 8–10 hours and school-age children "
            "9–12 hours.",
            "Reference",
        ),
    ),
    (
        r"lose weight|weight loss|fat loss|lose fat|losing weight|slim|cutting",
        Source(
            "Losing weight safely (NHS Better Health)",
            "https://www.nhs.uk/better-health/lose-weight/",
            "A safe and sustainable rate of weight loss for most adults is about 0.5–1 kg (1–2 lb) per week, "
            "achieved through a modest calorie deficit, a balanced diet, and regular physical activity. "
            "Very-low-calorie diets should only be followed under medical supervision.",
            "Reference",
        ),
    ),
]
_COMPILED = [(re.compile(pattern, re.I), source) for pattern, source in _FACTS]


def lookup(query: str, limit: int = 2) -> list[Source]:
    """Return curated reference facts relevant to `query`."""
    return [source for pattern, source in _COMPILED if pattern.search(query or "")][:limit]
