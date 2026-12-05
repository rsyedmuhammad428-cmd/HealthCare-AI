from healthcare.report_parser import (
    analyze_report_health,
    build_report,
    build_report_context,
    detect_file_type,
    extract_vitals,
    local_report_summary,
    parse_medical_report,
)

LAB_REPORT = """
CITY LAB - Patient Report
Blood Pressure: 142/92 mmHg
Pulse Rate 78 bpm
Glucose Fasting        112 mg/dL      70 - 99
HbA1c                  6.1 %          < 5.7
Hemoglobin             11.2 g/dL      12 - 15.5
Total Cholesterol      245 mg/dL
LDL Cholesterol        150 mg/dL
HDL Cholesterol        38 mg/dL
Triglycerides          180 mg/dL
Serum Creatinine       0.9 mg/dL
TSH                    5.8 uIU/mL
"""


def test_extract_vitals_from_tabular_report():
    v = extract_vitals(LAB_REPORT)
    assert v == {
        "blood_pressure": "142/92 mmHg",
        "heart_rate": "78 bpm",
        "hba1c": "6.1%",
        "glucose": "112 mg/dL",
        "hemoglobin": "11.2 g/dL",
        "cholesterol": "245 mg/dL",
        "ldl": "150 mg/dL",
        "hdl": "38 mg/dL",
        "triglycerides": "180 mg/dL",
        "creatinine": "0.9 mg/dL",
        "tsh": "5.8 mIU/L",
    }


def test_hba1c_is_not_mistaken_for_hemoglobin():
    assert "hemoglobin" not in extract_vitals("Hemoglobin A1c 6.8 %")
    assert extract_vitals("Hemoglobin A1c 6.8 %")["hba1c"] == "6.8%"


def test_flags_use_correct_ranges():
    flags = " | ".join(analyze_report_health(extract_vitals(LAB_REPORT)))
    assert "stage 2" in flags
    assert "prediabetes" in flags.lower()
    assert "possible anaemia" in flags
    assert "TSH 5.8 mIU/L: high" in flags
    # 120/80 is "elevated"/stage 1 per AHA, not normal
    assert "normal" not in analyze_report_health({"blood_pressure": "120/80 mmHg"})[0]
    assert "normal" in analyze_report_health({"blood_pressure": "115/75 mmHg"})[0]


def test_detect_file_type_by_magic_bytes(tmp_path):
    pdf = tmp_path / "scan.jpg"  # wrong extension on purpose
    pdf.write_bytes(b"%PDF-1.4 rest")
    assert detect_file_type(str(pdf)) == "application/pdf"
    txt = tmp_path / "notes.txt"
    txt.write_text("Glucose 95 mg/dL")
    assert detect_file_type(str(txt)) == "text/plain"


def test_parse_txt_and_unsupported(tmp_path):
    txt = tmp_path / "r.txt"
    txt.write_text(LAB_REPORT)
    result = parse_medical_report(str(txt))
    assert result["success"] and "Glucose" in result["text"]

    doc = tmp_path / "old.doc"
    doc.write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 20)
    result = parse_medical_report(str(doc))
    assert not result["success"] and ".docx" in result["error"]


def test_report_context_and_offline_summary():
    report = build_report("labs.txt", LAB_REPORT)
    context = build_report_context(report)
    assert "RULE-BASED CHECKS" in context and "Glucose Fasting" in context
    summary = local_report_summary(report)
    assert "labs.txt" in summary and "HbA1c" in summary

    empty = local_report_summary(build_report("blurry.png", ""))
    assert "couldn't read" in empty
