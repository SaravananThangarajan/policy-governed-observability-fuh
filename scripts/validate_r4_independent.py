"""Secondary FHIR R4 structural check using fhirkit-rs' Rust schema models.

This deliberately runs independently of the project's R4B/Pydantic checks.
It checks emitted JSON against R4 resource/datatype structures. It is NOT the
official HL7 Java validator, profile snapshot expansion, terminology-server
validation, or an R4 FHIR REST interoperability test.

Usage: python scripts/validate_r4_independent.py [--out outputs]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def resources_in(out):
    for path in sorted((out / "fhir").rglob("*.ndjson")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                yield str(path), n, json.loads(line)
    for path in sorted((out / "fhir").rglob("*.json")):
        yield str(path), 1, json.loads(path.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="outputs")
    args = ap.parse_args()
    try:
        import fhirkit
    except ImportError as exc:
        raise SystemExit("Install fhirkit-rs==0.1.0 before the R4 independent check") from exc
    count, type_counts, problems = 0, {}, []
    for path, lineno, obj in resources_in(Path(args.out)):
        count += 1
        rt = obj.get("resourceType", "MISSING")
        type_counts[rt] = type_counts.get(rt, 0) + 1
        for issue in fhirkit.validate(obj):
            problems.append({"path": path, "line": lineno, "issue": str(issue)})
    report = {"validator": f"fhirkit-rs/{fhirkit.__version__}",
              "fhir_version": fhirkit.FHIR_VERSION,
              "scope": "FHIR R4 structural JSON validation, not HL7 Java profile validation",
              "objects_checked": count, "type_counts": type_counts,
              "issue_count": len(problems), "issues": problems}
    dst = Path(args.out) / "results" / "r4_structural_validation.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{count} emitted FHIR-oriented objects checked with {report['validator']}; "
          f"{len(problems)} issues")
    for item in problems[:12]:
        print(item)
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
