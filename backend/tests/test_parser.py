from app.services.normalizer import calculate_status, normalize_test_name
from app.services.pdf_parser import parse_test_results


def test_parse_pattern1():
    text = "Hemoglobin  13.5  g/dL  12.0-16.0"
    results = parse_test_results(text)
    assert len(results) > 0
    assert results[0]["value"] == 13.5


def test_parse_pattern2():
    text = "HGB: 13.5 (g/dL) [12-16]"
    results = parse_test_results(text)
    assert len(results) > 0


def test_normalize_test_name():
    assert normalize_test_name("HGB") == "hemoglobin"
    assert normalize_test_name("hgb") == "hemoglobin"
    assert normalize_test_name("lokosit") == "wbc"
    assert normalize_test_name("PLT") == "trombosit"


def test_calculate_status_normal():
    assert calculate_status(13.5, 12.0, 16.0) == "normal"


def test_calculate_status_low():
    assert calculate_status(10.0, 12.0, 16.0) == "low"


def test_calculate_status_high():
    assert calculate_status(18.0, 12.0, 16.0) == "high"


def test_calculate_status_boundary():
    assert calculate_status(12.0, 12.0, 16.0) == "normal"
    assert calculate_status(16.0, 12.0, 16.0) == "normal"


def test_parse_empty_text():
    assert parse_test_results("") == []


def test_parse_no_match():
    results = parse_test_results("Bu metin hicbir test sonucu icermiyor.")
    assert results == []


def test_parse_multiline_result_rows():
    text = (
        "Hemoglobin (HGB)\n"
        "Sonuc: 13.5 g/dL  Referans: 12.0 - 16.0\n"
        "Glukoz (Aclik)\n"
        "Sonuc: 95 mg/dL   Referans: 70 - 100"
    )

    results = parse_test_results(text)

    assert [result["test_name"] for result in results] == ["hemoglobin", "glukoz"]
    assert results[0]["value"] == 13.5
    assert results[1]["value"] == 95.0


def test_parse_qualitative_urine_rows():
    text = (
        "Renk  Sari  -  Sari\n"
        "pH  6.0  -  5.0-8.0\n"
        "Dansite  1.025  -  1.005-1.030\n"
        "Protein  Negatif  -  Negatif\n"
        "Glukoz  Negatif  -  Negatif"
    )

    results = parse_test_results(text)

    assert [result["test_name"] for result in results] == ["renk", "ph", "dansite", "protein", "glukoz"]


def _by_name(text):
    return {r["test_name"]: r for r in parse_test_results(text)}


def test_lipid_subtypes_not_collapsed_to_cholesterol():
    rows = parse_test_results(
        "Total Kolesterol   220  mg/dL   0-200\nLDL Kolesterol     140  mg/dL   0-130\n"
        "HDL Kolesterol     45   mg/dL   40-100\nVLDL               25   mg/dL   0-30\n"
        "Trigliserit        180  mg/dL   0-150"
    )
    assert [(r["test_name"], r["value"]) for r in rows] == [
        ("kolesterol", 220.0), ("ldl", 140.0), ("hdl", 45.0), ("vldl", 25.0), ("trigliserid", 180.0)
    ]


def test_ldl_with_inequality_reference():
    r = _by_name("LDL Kolesterol  140  mg/dL  < 130")["ldl"]
    assert (r["ref_min"], r["ref_max"], r["status"]) == (None, 130.0, "high")


def test_urine_density_keeps_decimal_point():
    r = _by_name("Dansite  1.025  -  1.005-1.030")["dansite"]
    assert (r["value"], r["ref_min"], r["ref_max"]) == (1.025, 1.005, 1.03)


def test_thousands_separator_still_parsed():
    assert _by_name("Lokosit Sayisi   7.200  /uL  4.000-10.000")["wbc"]["value"] == 7200.0


def test_qualitative_result_kept_as_text():
    rows = _by_name("Protein  Negatif  -  Negatif\nGlukoz  Pozitif  -  Negatif")
    assert rows["protein"]["value_text"] == "Negatif"
    assert rows["protein"]["status"] == "normal"
    assert rows["glukoz"]["value_text"] == "Pozitif"
    assert rows["glukoz"]["status"] == "abnormal"


def test_unit_after_reference_range():
    r = _by_name("Hemoglobin 13.5 12.0 - 16.0 g/dL")["hemoglobin"]
    assert (r["unit"], r["ref_min"], r["ref_max"]) == ("g/dL", 12.0, 16.0)


def test_flagged_value_keeps_unit():
    rows = _by_name("Hemoglobin  13.5*  g/dL  12.0-16.0\nGlukoz  145*H  mg/dL  70-100")
    assert rows["hemoglobin"]["unit"] == "g/dL"
    assert rows["glukoz"]["unit"] == "mg/dL" and rows["glukoz"]["status"] == "high"


def test_group_references_on_next_line():
    r = _by_name("Hemoglobin  12.8  g/dL\nErkek: 13.5-17.5  Kadin: 12.0-15.5")["hemoglobin"]
    assert r["reference_ranges"] == {"Erkek": (13.5, 17.5), "Kadin": (12.0, 15.5)}
    assert r["status"] == "indeterminate"


def test_inverted_reference_range_rejected():
    r = _by_name("Glukoz  95  mg/dL  70\u201410.0")["glukoz"]
    assert (r["ref_min"], r["ref_max"]) == (None, None)


def test_parse_pdf_has_no_filename_fallback(tmp_path):
    from app.services.pdf_parser import parse_pdf

    fake = tmp_path / "glukoz_hemoglobin.txt"
    fake.write_text("hicbir sonuc yok", encoding="utf-8")
    assert parse_pdf(fake) == []
