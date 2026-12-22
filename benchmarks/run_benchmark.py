from __future__ import annotations

from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).resolve().parent / "cases"
sys.path.insert(0, str(ROOT))

from app.ai_client import AIServiceError, analyze_invoice


def normalize(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split()).casefold()


def equivalent(actual: str | None, expected: str | None) -> bool:
    if actual is None or expected is None:
        return actual is None and expected is None
    a, e = normalize(actual), normalize(expected)
    if a == e:
        return True
    # Numeric comparison tolerates currency symbols and thousands separators.
    def as_decimal(value: str):
        cleaned = re.sub(r"(?i)\b(?:INR|USD|GBP|EUR|CAD|AUD)\b", "", value)
        cleaned = re.sub(r"[^0-9.\-]", "", cleaned)
        if not cleaned or cleaned in {".", "-", "-."}:
            return None
        try:
            return Decimal(cleaned)
        except InvalidOperation:
            return None
    da, de = as_decimal(a), as_decimal(e)
    if da is not None and de is not None:
        return da == de
    return False


def run() -> int:
    reports = []
    total = correct = 0
    for expected_path in sorted(CASES.glob("*.expected.json")):
        pdf_path = expected_path.with_name(expected_path.name.replace(".expected.json", ".pdf"))
        if not pdf_path.is_file():
            print(f"SKIP {pdf_path.name}: PDF fixture missing")
            continue
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        field_names = list(expected["fields"])
        print(f"Running {pdf_path.name} ({len(field_names)} fields)…", flush=True)
        try:
            result = analyze_invoice(
                pdf_path.read_bytes(), pdf_path.name, field_names,
                expected.get("instructions", ""),
            )
        except AIServiceError as error:
            print(f"ERROR {pdf_path.name}: {error}")
            return 2

        actual_by_name = {normalize(item.name): item.value for item in result.extracted_fields}
        comparisons = []
        for field, expected_value in expected["fields"].items():
            actual_value = actual_by_name.get(normalize(field))
            passed = equivalent(actual_value, expected_value)
            total += 1
            correct += int(passed)
            comparisons.append({
                "field": field,
                "expected": expected_value,
                "actual": actual_value,
                "match": passed,
            })
        matched = sum(item["match"] for item in comparisons)
        reports.append({
            "document": pdf_path.name,
            "matched": matched,
            "total": len(comparisons),
            "accuracy": matched / len(comparisons) if comparisons else 0,
            "comparisons": comparisons,
            "warnings": result.warnings,
            "totals_check": result.totals_check,
            "line_items_returned": len(result.line_items),
        })
        print(f"  {matched}/{len(comparisons)} exact/normalized field matches")

    output = {
        "benchmark": "invoice-intelligence-synthetic-v1",
        "documents": len(reports),
        "fields_matched": correct,
        "fields_tested": total,
        "field_accuracy": correct / total if total else 0,
        "reports": reports,
        "note": "Synthetic fixtures only. This score is not a guarantee of performance on real invoices.",
    }
    result_path = ROOT / "benchmark-results.json"
    result_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nOverall field accuracy: {correct}/{total} ({output['field_accuracy']:.1%})")
    print(f"Detailed report: {result_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
