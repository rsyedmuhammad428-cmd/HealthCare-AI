"""
Medical report parsing: text extraction (PDF, images via OCR, DOCX, TXT),
lab-value extraction, and rule-based checks against standard adult ranges.

File types are detected from magic bytes with no external library, because
python-magic needs libmagic and hangs on import on Windows without it.
"""

import os
import re
import shutil
import zipfile
from typing import Dict
from xml.etree import ElementTree

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import pdfplumber
except ImportError:
    pdfplumber = None


IMAGE_TYPES = {"image/jpeg", "image/png", "image/bmp", "image/tiff"}
PDF_TYPE = "application/pdf"
TEXT_TYPE = "text/plain"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOC_TYPE = "application/msword"
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".doc", ".docx", ".txt"}
NO_TEXT_MESSAGE = (
    "No readable text could be extracted from this file. "
    "The image or document may be too blurry, empty, or not text-based."
)

_EXTENSION_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".bmp": "image/bmp",
    ".tif": "image/tiff", ".tiff": "image/tiff", ".pdf": PDF_TYPE, ".txt": TEXT_TYPE,
    ".docx": DOCX_TYPE, ".doc": DOC_TYPE,
}


def _find_tesseract() -> str | None:
    candidates = [
        os.getenv("TESSERACT_CMD"),
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


TESSERACT_CMD = _find_tesseract() if pytesseract else None
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def detect_file_type(file_path: str) -> str:
    """Detect a file's MIME type from its leading bytes, falling back to the extension."""
    try:
        with open(file_path, "rb") as handle:
            head = handle.read(8)
    except OSError:
        head = b""

    if head.startswith(b"%PDF"):
        return PDF_TYPE
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG"):
        return "image/png"
    if head.startswith(b"BM"):
        return "image/bmp"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return DOC_TYPE
    if head.startswith(b"PK"):
        try:
            with zipfile.ZipFile(file_path) as archive:
                if "word/document.xml" in archive.namelist():
                    return DOCX_TYPE
        except zipfile.BadZipFile:
            pass
        return "application/zip"
    return _EXTENSION_TYPES.get(os.path.splitext(file_path)[1].lower(), "application/octet-stream")


def extract_text_from_image(image_path: str) -> str:
    if Image is None or pytesseract is None:
        return "OCR unavailable: install the Python packages Pillow and pytesseract."
    if not TESSERACT_CMD:
        return (
            "OCR unavailable: the Tesseract OCR engine is not installed "
            "(Windows: https://github.com/UB-Mannheim/tesseract/wiki, Linux: apt install tesseract-ocr). "
            "You can also set TESSERACT_CMD to its path."
        )
    try:
        with Image.open(image_path) as img:
            img = img.convert("L")  # grayscale improves OCR accuracy on scans/photos
            return pytesseract.image_to_string(img, lang="eng").strip()
    except Exception as exc:
        return f"OCR error: {exc}"


def extract_text_from_pdf(pdf_path: str) -> tuple[str, int]:
    if pdfplumber is None:
        return "PDF extraction unavailable: install pdfplumber.", 1
    try:
        parts = []
        with pdfplumber.open(pdf_path) as pdf:
            pages = len(pdf.pages)
            for i, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    parts.append(f"--- Page {i} ---\n{text}")
        return "\n\n".join(parts), pages
    except Exception as exc:
        return f"PDF error: {exc}", 1


def extract_text_from_txt(text_path: str) -> str:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(text_path, "r", encoding=encoding) as handle:
                return handle.read().strip()
        except UnicodeDecodeError:
            continue
    return ""


def extract_text_from_docx(docx_path: str) -> str:
    try:
        with zipfile.ZipFile(docx_path) as archive:
            root = ElementTree.fromstring(archive.read("word/document.xml"))
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
        return f"DOCX error: {exc}"
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for paragraph in root.iter(f"{{{ns['w']}}}p"):
        line = "".join(node.text or "" for node in paragraph.iter(f"{{{ns['w']}}}t")).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def parse_medical_report(file_path: str) -> Dict:
    """
    Extract text from a report.

    Returns {"success": bool, "text": str, "file_type": str, "pages": int, "error": str | None}.
    `success` is False only when the file type is unsupported or unreadable.
    """
    result = {"success": False, "text": "", "file_type": "", "pages": 0, "error": None}
    if not os.path.exists(file_path):
        result["error"] = "File not found"
        return result

    file_type = detect_file_type(file_path)
    result["file_type"] = file_type
    try:
        if file_type in IMAGE_TYPES:
            result.update(text=extract_text_from_image(file_path), pages=1, success=True)
        elif file_type == PDF_TYPE:
            text, pages = extract_text_from_pdf(file_path)
            result.update(text=text, pages=pages, success=True)
        elif file_type == DOCX_TYPE:
            result.update(text=extract_text_from_docx(file_path), pages=1, success=True)
        elif file_type == TEXT_TYPE:
            result.update(text=extract_text_from_txt(file_path), pages=1, success=True)
        elif file_type == DOC_TYPE:
            result["error"] = (
                "Legacy .doc files are not supported. Please save the document as .docx, PDF or TXT and upload again."
            )
        else:
            result["error"] = f"Unsupported file type: {file_type}"
    except Exception as exc:
        result["error"] = str(exc)

    if result["success"] and not result["text"].strip():
        result["text"] = NO_TEXT_MESSAGE
    return result


# ── Lab value extraction ─────────────────────────────────────────────────────
# Each pattern allows a few filler words between the test name and the value,
# which is how values appear in tabular lab reports ("Glucose Fasting   95 mg/dL").

_NUM = r"(\d{1,4}(?:\.\d{1,2})?)"
_GAP = r"[^\d\n]{0,30}?"

_VITAL_PATTERNS = {
    "blood_pressure": [rf"(?:blood\s*pressure|\bbp\b){_GAP}(\d{{2,3}})\s*/\s*(\d{{2,3}})",
                       r"(\d{2,3})\s*/\s*(\d{2,3})\s*mm\s*hg"],
    "heart_rate": [rf"(?:heart\s*rate|pulse(?:\s*rate)?){_GAP}{_NUM}\s*(?:bpm|beats|/\s*min)?"],
    "hba1c": [rf"(?:hba1c|hb\s*a1c|a1c|glycated\s+ha?emoglobin|glycosylated\s+ha?emoglobin){_GAP}{_NUM}\s*%"],
    "glucose": [rf"(?:fasting\s+(?:blood\s+)?(?:glucose|sugar)|blood\s+sugar|\bglucose\b|\bfbs\b|\brbs\b){_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "hemoglobin": [rf"(?:ha?emoglobin|\bhgb\b|\bhb\b)(?!\s*a1c){_GAP}{_NUM}\s*g\s*/\s*dl"],
    "cholesterol": [rf"(?:total\s+cholesterol|\bcholesterol\b){_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "ldl": [rf"\bldl\b(?:[\s-]*cholesterol)?{_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "hdl": [rf"\bhdl\b(?:[\s-]*cholesterol)?{_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "triglycerides": [rf"triglycerides?{_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "creatinine": [rf"(?:serum\s+)?creatinine{_GAP}{_NUM}\s*mg\s*/\s*dl"],
    "tsh": [rf"\btsh\b{_GAP}{_NUM}\s*(?:µ|u|m)?iu\s*/\s*m?l"],
}
_UNITS = {
    "heart_rate": " bpm", "hba1c": "%", "glucose": " mg/dL", "hemoglobin": " g/dL",
    "cholesterol": " mg/dL", "ldl": " mg/dL", "hdl": " mg/dL", "triglycerides": " mg/dL",
    "creatinine": " mg/dL", "tsh": " mIU/L",
}


def extract_vitals(text: str) -> Dict[str, str]:
    """Extract common vitals and lab values, e.g. {"glucose": "95 mg/dL"}."""
    vitals = {}
    lower = (text or "").lower()
    for name, patterns in _VITAL_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, lower)
            if not match:
                continue
            if name == "blood_pressure":
                vitals[name] = f"{match.group(1)}/{match.group(2)} mmHg"
            else:
                vitals[name] = f"{match.group(1)}{_UNITS[name]}"
            break
    return vitals


def _value(vitals: Dict, key: str) -> float | None:
    match = re.match(r"[\d.]+", vitals.get(key, ""))
    return float(match.group()) if match else None


def analyze_report_health(vitals: Dict) -> list[str]:
    """
    Compare extracted values with common adult reference ranges
    (AHA blood pressure categories, ADA glucose/HbA1c cut-offs, NCEP lipids).
    Labs use slightly different ranges, so these are flags, not diagnoses.
    """
    flags = []

    if "blood_pressure" in vitals:
        bp = vitals["blood_pressure"]
        sys_, dia = (int(x) for x in re.findall(r"\d+", bp)[:2])
        if sys_ >= 180 or dia >= 120:
            flags.append(f"🔴 Blood pressure {bp}: hypertensive crisis range — seek urgent care.")
        elif sys_ >= 140 or dia >= 90:
            flags.append(f"🟠 Blood pressure {bp}: stage 2 high blood pressure.")
        elif sys_ >= 130 or dia >= 80:
            flags.append(f"🟠 Blood pressure {bp}: stage 1 high blood pressure.")
        elif sys_ >= 120:
            flags.append(f"🟡 Blood pressure {bp}: elevated.")
        elif sys_ < 90 or dia < 60:
            flags.append(f"🟡 Blood pressure {bp}: low.")
        else:
            flags.append(f"🟢 Blood pressure {bp}: normal (<120/80).")

    hr = _value(vitals, "heart_rate")
    if hr is not None:
        label = "normal resting range (60–100)" if 60 <= hr <= 100 else ("low" if hr < 60 else "high")
        flags.append(f"{'🟢' if label.startswith('normal') else '🟡'} Heart rate {vitals['heart_rate']}: {label}.")

    glucose = _value(vitals, "glucose")
    if glucose is not None:
        if glucose < 70:
            flags.append(f"🟠 Glucose {vitals['glucose']}: low (hypoglycaemia range).")
        elif glucose <= 99:
            flags.append(f"🟢 Glucose {vitals['glucose']}: normal if this was a fasting sample.")
        elif glucose <= 125:
            flags.append(f"🟡 Glucose {vitals['glucose']}: prediabetes range if fasting (normal after a meal if <140).")
        else:
            flags.append(f"🟠 Glucose {vitals['glucose']}: high — diabetes range if fasting; needs medical review.")

    a1c = _value(vitals, "hba1c")
    if a1c is not None:
        if a1c < 5.7:
            flags.append(f"🟢 HbA1c {vitals['hba1c']}: normal (<5.7%).")
        elif a1c < 6.5:
            flags.append(f"🟡 HbA1c {vitals['hba1c']}: prediabetes range (5.7–6.4%).")
        else:
            flags.append(f"🟠 HbA1c {vitals['hba1c']}: diabetes range (≥6.5%).")

    hb = _value(vitals, "hemoglobin")
    if hb is not None:
        if hb < 12.0:
            flags.append(f"🟠 Hemoglobin {vitals['hemoglobin']}: low — possible anaemia.")
        elif hb < 13.5:
            flags.append(f"🟡 Hemoglobin {vitals['hemoglobin']}: normal for women (12–15.5), low for men (13.5–17.5).")
        elif hb <= 17.5:
            flags.append(f"🟢 Hemoglobin {vitals['hemoglobin']}: within the usual adult range.")
        else:
            flags.append(f"🟠 Hemoglobin {vitals['hemoglobin']}: high.")

    for key, label, borderline, high in (("cholesterol", "Total cholesterol", 200, 240),
                                         ("ldl", "LDL cholesterol", 130, 160),
                                         ("triglycerides", "Triglycerides", 150, 200)):
        val = _value(vitals, key)
        if val is None:
            continue
        if val < borderline:
            flags.append(f"🟢 {label} {vitals[key]}: desirable (<{borderline}).")
        elif val < high:
            flags.append(f"🟡 {label} {vitals[key]}: borderline high.")
        else:
            flags.append(f"🟠 {label} {vitals[key]}: high.")

    hdl = _value(vitals, "hdl")
    if hdl is not None:
        flags.append(f"{'🟢' if hdl >= 40 else '🟠'} HDL cholesterol {vitals['hdl']}: "
                     f"{'acceptable (≥40; ≥50 preferred for women)' if hdl >= 40 else 'low (<40)'}.")

    creat = _value(vitals, "creatinine")
    if creat is not None:
        if creat > 1.3:
            flags.append(f"🟠 Creatinine {vitals['creatinine']}: above the usual adult range (~0.6–1.3) — kidney function should be reviewed.")
        elif creat < 0.5:
            flags.append(f"🟡 Creatinine {vitals['creatinine']}: below the usual adult range.")
        else:
            flags.append(f"🟢 Creatinine {vitals['creatinine']}: within the usual adult range.")

    tsh = _value(vitals, "tsh")
    if tsh is not None:
        if tsh < 0.4:
            flags.append(f"🟠 TSH {vitals['tsh']}: low — can indicate an overactive thyroid.")
        elif tsh > 4.5:
            flags.append(f"🟠 TSH {vitals['tsh']}: high — can indicate an underactive thyroid.")
        else:
            flags.append(f"🟢 TSH {vitals['tsh']}: within the usual range (0.4–4.5).")

    return flags


# ── Report context for the LLM, and an offline summary ───────────────────────
# A report is passed around as {"filename", "text", "vitals", "note"}.

REPORT_TEXT_LIMIT = 8000


def build_report(filename: str, text: str, note: str | None = None) -> Dict:
    return {"filename": filename, "text": text or "", "vitals": extract_vitals(text or ""), "note": note}


def build_report_context(report: Dict) -> str:
    flags = analyze_report_health(report.get("vitals") or {})
    lines = [f"UPLOADED REPORT: {report.get('filename') or 'report'}"]
    if report.get("note"):
        lines.append(f"EXTRACTION NOTE: {report['note']}")
    lines.append("RULE-BASED CHECKS (computed by the app from standard adult ranges):")
    if flags:
        lines.extend(f"- {flag}" for flag in flags)
    else:
        lines.append("- No standard values were detected automatically.")
    text = (report.get("text") or "").strip() or NO_TEXT_MESSAGE
    lines.append("REPORT TEXT (extracted by OCR/parser; may contain errors):")
    lines.append('"""')
    lines.append(text[:REPORT_TEXT_LIMIT])
    lines.append('"""')
    return "\n".join(lines)


def local_report_summary(report: Dict) -> str:
    """Rule-based summary used when no LLM provider is reachable."""
    filename = report.get("filename") or "your file"
    text = (report.get("text") or "").strip()
    if not text or text == NO_TEXT_MESSAGE or text.startswith("OCR unavailable"):
        return (
            f"I received **{filename}**, but I couldn't read enough text from it to analyse it safely.\n\n"
            + (f"Details: {text}\n\n" if text.startswith("OCR unavailable") else "")
            + "Please try a sharper, well-lit photo where the text fills the frame, or upload the original PDF.\n\n"
            "⚕️ *This is not a diagnosis. Please review your results with your doctor.*"
        )

    flags = analyze_report_health(report.get("vitals") or {})
    parts = [f"⚠️ The AI service is unavailable, so here is an automatic check of **{filename}**."]
    if flags:
        parts.append("**Values I could detect:**\n" + "\n".join(f"- {f}" for f in flags))
    else:
        parts.append("I couldn't automatically detect standard values (blood pressure, glucose, HbA1c, lipids, "
                     "hemoglobin, creatinine, TSH) in this file.")
    preview = text[:600] + ("…" if len(text) > 600 else "")
    parts.append(f"**Text read from the file (start):**\n> {preview.replace(chr(10), ' ')}")
    parts.append("Ask again in a minute for a full explanation.\n\n"
                 "⚕️ *This is not a diagnosis. Please review your results with your doctor.*")
    return "\n\n".join(parts)
