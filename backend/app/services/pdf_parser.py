from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.services.normalizer import _fold_text, calculate_status, display_name_for, normalize_test_name


ALIASES = [
    "hemoglobin",
    "hgb",
    "hb",
    "wbc",
    "lokosit",
    "leukosit",
    "plt",
    "trombosit",
    "glukoz",
    "glucose",
    "blood sugar",
    "aclik kan sekeri",
    "açlık kan şekeri",
    "cholesterol",
    "kolesterol",
    "total kolesterol",
    "ldl kolesterol",
    "hdl kolesterol",
    "vldl kolesterol",
    "ldl",
    "hdl",
    "vldl",
    "trigliserid",
    "trigliserit",
    "triglyceride",
    "tsh",
    "crp",
    "demir",
    "ferritin",
    "kreatinin",
    "alt",
    "ast",
    "rbc",
    "eritrosit",
    "hct",
    "hematokrit",
    "mcv",
    "mch",
    "mchc",
    "rdw",
    "protein",
    "uric acid",
    "ph",
    "renk",
    "dansite",
    "density",
]

QUALITATIVE_WORDS = {
    "negatif", "negative", "pozitif", "positive", "trace", "iz", "eser", "sari", "yellow",
    "berrak", "bulanik", "acik", "koyu",
}

# Ondalık ayırıcının her zaman nokta olduğu testler (ör. idrar dansitesi 1.025).
DECIMAL_POINT_TESTS = {"dansite"}

# Sonucun hemen ardından gelebilen bayrak işaretleri: 13.5*  145*H  7.2!
_FLAG_PREFIX = re.compile(r"^[*!]+[HhLlNn]?(?=\s|$)")
_UNIT_TOKEN = re.compile(r"^(?:[A-Za-zµμ%][A-Za-zµμ/%^0-9.]*|10\^\d+/[A-Za-zµμ]+|/[A-Za-zµμ]+)$")
_GROUP_REF = re.compile(r"([A-Za-zÇĞİÖŞÜçğıöşü]+)\s*:\s*([0-9][0-9.,]*)\s*-\s*([0-9][0-9.,]*)")
_KNOWN_UNITS = {
    "g/dl", "mg/dl", "mg/l", "ug/dl", "µg/dl", "ng/ml", "pg/ml", "pg", "fl", "%", "u/l", "iu/l",
    "uiu/ml", "miu/l", "mmol/l", "umol/l", "/ul", "/mm3", "10^3/ul", "10^6/ul", "meq/l", "mm/saat",
    "mm/h", "sn", "s", "ng/dl",
}

ALLOWED_HEADER_TOKENS = {"test adi", "test adı", "sonuc", "sonuç", "birim", "referans", "referans araligi", "referans aralığı"}


def extract_text_from_pdf(file_path: str | Path) -> str:
    path = Path(file_path)

    if path.exists() and path.suffix.lower() == ".pdf":
        try:
            import pdfplumber

            pages: list[str] = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    pages.append(page.extract_text() or "")

            text = "\n".join(pages).strip()
            if text:
                return text
        except Exception:
            pass

    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        try:
            return path.read_bytes().decode("utf-8", errors="ignore")
        except Exception:
            return str(file_path)


def _preprocess_text(text: str) -> str:
    if not text:
        return ""

    replacements = {
        "\u00a0": " ",
        "\t": " ",
        "–": "-",
        "—": "-",
        "−": "-",
        "~": "-",
        "\ufb01": "fi",
        "\ufb02": "fl",
    }

    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line
        for old, new in replacements.items():
            line = line.replace(old, new)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


def _parse_number(value: str, decimal_point: bool = False) -> float:
    cleaned = value.strip().rstrip(".").replace(",", ".")
    cleaned = cleaned.lstrip("<>")

    if decimal_point:
        return float(cleaned)

    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        cleaned = cleaned.replace(".", "")
    elif re.fullmatch(r"\d+\.\d{3}", cleaned):
        cleaned = cleaned.replace(".", "")

    return float(cleaned)


def _first_alias_match(line: str) -> tuple[int, str, str] | None:
    """Satırdaki en soldaki test adını bul; aynı konumda en uzun olanı seç.

    Kelime sınırı zorunlu: "VLDL" içinde "ldl", "LDL Kolesterol" içinde
    "kolesterol" eşleşmez. İlk eleman, eşleşmenin satırdaki bitiş indeksidir
    (_fold_text karakter sayısını korur).
    """
    folded_line = _fold_text(line)
    best: tuple[int, int, str] | None = None
    for alias in ALIASES:
        folded_alias = _fold_text(alias)
        match = re.search(rf"(?<![a-z0-9]){re.escape(folded_alias)}(?![a-z0-9])", folded_line)
        if match is None:
            continue
        candidate = (match.start(), -len(folded_alias), alias)
        if best is None or candidate < best:
            best = candidate
    if best is None:
        return None
    start, neg_len, alias = best
    canonical = normalize_test_name(alias)
    return start - neg_len, canonical, display_name_for(canonical)


def _parse_reference_values(
    fragment: str, decimal_point: bool = False
) -> tuple[float | None, float | None]:
    fragment = fragment.lower()
    # Birimdeki sayılar (10^3/uL) aralık sanılmasın
    fragment = re.sub(r"10\^\d+/[a-zµμ]+", " ", fragment)

    inequality = re.search(r"([<>])\s*([0-9][0-9.,]*)", fragment)
    if inequality:
        operator, raw_value = inequality.groups()
        parsed = _parse_number(raw_value, decimal_point)
        if operator == "<":
            return None, parsed
        return parsed, None

    range_match = re.search(r"([0-9][0-9.,]*)\s*(?:-|\||to)\s*([0-9][0-9.,]*)", fragment)
    if range_match:
        low = _parse_number(range_match.group(1), decimal_point)
        high = _parse_number(range_match.group(2), decimal_point)
        if low > high:  # bozuk aralık (ör. "70-10.0"): uydurmak yerine boş bırak
            return None, None
        return low, high

    return None, None


def _extract_unit(after_value: str) -> str:
    """Değerden sonraki birimi bul; birim referans aralığından sonra da gelebilir."""
    for raw in after_value.split():
        token = raw.strip("()[]")
        if token.lower() in _KNOWN_UNITS:
            return token
    first = after_value.split()[0].strip("()[]") if after_value.split() else ""
    if first and _UNIT_TOKEN.match(first) and first.upper() not in {"H", "L", "N"}:
        return first
    return ""


def _parse_line(block: str) -> dict[str, Any] | None:
    compact = _preprocess_text(block).replace("\n", " ").strip()
    lowered = compact.lower()
    if not compact:
        return None
    if any(token in lowered for token in ALLOWED_HEADER_TOKENS):
        return None

    alias_match = _first_alias_match(compact)
    if alias_match is None:
        return None

    alias_end, canonical_name, display_name = alias_match
    tail = compact[alias_end:].strip()
    # Ad içindeki parantezli ek: "Hemoglobin (HGB) 13.5", "Glukoz (Aclik)"
    tail = re.sub(r"^\([^)]*\)\s*", "", tail)

    if not tail:
        return None

    value_match = re.search(r"([<>]?[0-9][0-9.,]*)", tail)
    if value_match is None:
        return None
    # Sonuç metinselse (ör. "Protein Negatif - Negatif") sayısal satır değildir
    first_word = _fold_text(tail.split()[0]).strip("():[]{}")
    if first_word in QUALITATIVE_WORDS:
        return None

    decimal_point = canonical_name in DECIMAL_POINT_TESTS
    value = _parse_number(value_match.group(1), decimal_point)
    after_value = tail[value_match.end():].strip()
    after_value = _FLAG_PREFIX.sub("", after_value).strip()

    unit = _extract_unit(after_value)
    ref_min, ref_max = _parse_reference_values(after_value, decimal_point)
    status = calculate_status(value, ref_min, ref_max)

    return {
        "test_name": canonical_name,
        "original_name": display_name,
        "value": value,
        "unit": unit,
        "ref_min": ref_min,
        "ref_max": ref_max,
        "status": status,
    }


def _parse_qualitative_line(block: str) -> dict[str, Any] | None:
    compact = _preprocess_text(block).replace("\n", " ").strip()
    lowered = compact.lower()
    if not compact:
        return None

    alias_match = _first_alias_match(compact)
    if alias_match is None:
        return None

    alias_end, canonical_name, display_name = alias_match
    tail = compact[alias_end:].strip()
    if not tail:
        return None

    first_token = tail.split()[0].strip().strip("():[]{}")
    normalized_token = first_token.lower()

    qualitative_map = {
        "negatif": (0.0, "normal"),
        "negative": (0.0, "normal"),
        "trace": (0.0, "low"),
        "iz": (0.0, "low"),
        "eser": (0.0, "low"),
        "pozitif": (1.0, "high"),
        "positive": (1.0, "high"),
        "sari": (0.0, "normal"),
        "yellow": (0.0, "normal"),
        "h": (1.0, "high"),
        "l": (0.0, "low"),
        "n": (0.0, "normal"),
    }

    if normalized_token not in qualitative_map:
        return None

    value, status = qualitative_map[normalized_token]
    # Metinsel sonuç: sayısal "value" yalnız DB uyumluluğu içindir, anlamı yoktur.
    # Gerçek sonuç "value_text"te; referans da metinse durum ona göre belirlenir.
    rest = [t.strip("():[]{}") for t in tail.split()[1:]]
    rest = [t for t in rest if t and t != "-"]
    reference_text = rest[-1] if rest else None
    if reference_text and not re.search(r"[0-9]", reference_text):
        same = _fold_text(reference_text) == _fold_text(first_token)
        status = "normal" if same else "abnormal"

    return {
        "test_name": canonical_name,
        "original_name": display_name,
        "value": value,
        "value_text": first_token,
        "unit": "",
        "ref_min": None,
        "ref_max": None,
        "reference_text": reference_text,
        "status": status,
    }


def _parse_multiline_followup(line: str, next_line: str) -> dict[str, Any] | None:
    combined = _preprocess_text(f"{line} {next_line}")
    if not combined:
        return None

    lowered = combined.lower()
    alias_match = _first_alias_match(combined)
    if alias_match is None:
        return None

    alias_end, canonical_name, display_name = alias_match
    if "sonuc" not in lowered and "result" not in lowered and "deger" not in lowered and "değer" not in lowered:
        return None

    tail = combined[alias_end:].strip()
    value_match = re.search(r"([<>]?[0-9][0-9.,]*)", tail)
    if value_match is None:
        return None

    decimal_point = canonical_name in DECIMAL_POINT_TESTS
    value = _parse_number(value_match.group(1), decimal_point)
    ref_min, ref_max = _parse_reference_values(tail[value_match.end():], decimal_point)
    status = calculate_status(value, ref_min, ref_max)

    unit = ""
    unit_match = re.search(r"([A-Za-zµμ/%^0-9]+(?:/[A-Za-zµμ0-9]+)?)", tail[value_match.end():])
    if unit_match:
        unit = unit_match.group(1)

    return {
        "test_name": canonical_name,
        "original_name": display_name,
        "value": value,
        "unit": unit,
        "ref_min": ref_min,
        "ref_max": ref_max,
        "status": status,
    }


def _attach_group_references(parsed: dict[str, Any], next_line: str) -> None:
    """Yaş/cinsiyet bazlı referans satırı: "Erkek: 13.5-17.5 Kadin: 12.0-15.5".

    Hangi grubun hastaya uyduğu bilinmediğinden birden çok grup varsa
    ref_min/ref_max boş kalır; gruplar "reference_ranges"e yazılır. Değer
    tüm gruplarda aynı duruma düşüyorsa durum odur, değilse "indeterminate".
    """
    groups = _GROUP_REF.findall(next_line)
    if not groups or _first_alias_match(next_line) is not None:
        return
    decimal_point = parsed["test_name"] in DECIMAL_POINT_TESTS
    ranges = {
        label: (_parse_number(low, decimal_point), _parse_number(high, decimal_point))
        for label, low, high in groups
    }
    parsed["reference_ranges"] = ranges
    if len(ranges) == 1:
        ((low, high),) = ranges.values()
        parsed["ref_min"], parsed["ref_max"] = low, high
        parsed["status"] = calculate_status(parsed["value"], low, high)
        return
    statuses = {calculate_status(parsed["value"], low, high) for low, high in ranges.values()}
    parsed["status"] = statuses.pop() if len(statuses) == 1 else "indeterminate"


def parse_test_results(text: str) -> list[dict[str, Any]]:
    processed = _preprocess_text(text)
    if not processed:
        return []

    lines = [line for line in processed.splitlines() if line.strip()]
    results: list[dict[str, Any]] = []
    seen: set[tuple[str, float, str]] = set()

    for index, line in enumerate(lines):
        parsed = _parse_line(line) or _parse_qualitative_line(line)
        if (
            parsed
            and parsed["ref_min"] is None
            and parsed["ref_max"] is None
            and index + 1 < len(lines)
        ):
            _attach_group_references(parsed, lines[index + 1])
        if parsed:
            key = (parsed["test_name"], float(parsed["value"]), parsed.get("unit", ""))
            if key not in seen:
                seen.add(key)
                results.append(parsed)

        if index + 1 < len(lines):
            multiline = _parse_multiline_followup(line, lines[index + 1])
            if multiline:
                key = (multiline["test_name"], float(multiline["value"]), multiline.get("unit", ""))
                if key not in seen:
                    seen.add(key)
                    results.append(multiline)

    return results


def parse_pdf(file_path: str | Path) -> list[dict[str, Any]]:
    path = Path(file_path)
    text = extract_text_from_pdf(path)
    results = parse_test_results(text)

    # Hiçbir test çıkarılamazsa boş liste döner. (Eskiden dosya adına göre
    # uydurma değerler dönülüyordu; klinik güvenlik ve ölçüm bütünlüğü için kaldırıldı.)
    return results
