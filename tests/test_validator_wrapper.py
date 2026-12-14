"""Acceptance-criteria tests for scripts/run_hl7_validator.py (v1.1.0), using a stand-in
`java` executable. These test the WRAPPER's logic only; they are not HL7 validation."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

MOCK = textwrap.dedent('''\
    #!/usr/bin/env python3
    import json, os, sys
    a = sys.argv[1:]
    mode = os.environ["MOCK_MODE"]
    if a == ["-version"]:
        print('openjdk version "17"', file=sys.stderr); sys.exit(0)
    if "-help" in a:
        if mode == "fail": sys.exit(1)
        print("FHIR Validation tool Version 9.9.9-mock"); sys.exit(0)
    if mode == "fail":
        print("boom", file=sys.stderr); sys.exit(1)
    tgt = [x for x in a if not x.startswith("-") and not x.endswith(".jar")
           and x not in ("4.0.1",) and os.path.exists(x)][0]
    out = a[a.index("-output") + 1]
    tx = a[a.index("-tx") + 1]
    if tx != "n/a":
        print(f"  Terminology server {tx} - Version Connected to Terminology Server at {tx} (mock)")
    files = sorted(os.listdir(tgt))
    ents = []
    for f in files:
        if mode == "drop" and f.startswith("Patient-pt00005"):
            continue
        ext = [{"url": "http://hl7.org/fhir/StructureDefinition/operationoutcome-file",
                "valueString": os.path.join(tgt, f)}]
        if mode == "malformed":
            ents.append({"resource": {"resourceType": "Patient", "id": "x", "extension": ext}})
        else:
            ents.append({"resource": {"resourceType": "OperationOutcome", "extension": ext,
                         "issue": [{"severity": "information", "code": "informational",
                                    "details": {"text": "All OK"}}]}})
    json.dump({"resourceType": "Bundle", "type": "collection", "entry": ents}, open(out, "w"))
    sys.exit(1 if mode == "malformed" else 0)
''')


@pytest.fixture(scope="module")
def mockbin(tmp_path_factory):
    d = tmp_path_factory.mktemp("mockjava")
    j = d / "java"
    j.write_text(MOCK)
    j.chmod(0o755)
    (d / "fake.jar").write_text("x")
    return d


def run(mockbin, tmp, mode, tx="https://tx.fhir.org", extra=()):
    env = dict(os.environ, PATH=f"{mockbin}:{os.environ['PATH']}", MOCK_MODE=mode)
    out = tmp / f"hv_{mode}_{tx.replace('/', '_').replace(':', '')}"
    p = subprocess.run([sys.executable, "scripts/run_hl7_validator.py", "--jar", str(mockbin / "fake.jar"),
                        "--tx", tx, "--out", str(out), *extra], cwd=ROOT, env=env,
                       capture_output=True, text=True)
    summ = json.loads((out / "summary.json").read_text()) if (out / "summary.json").exists() else None
    return p.returncode, summ, out


def test_failing_validator_is_not_validated(mockbin, tmp_path):
    rc, s, _ = run(mockbin, tmp_path, "fail")
    assert rc == 2 and s["status"] == "not_validated"


def test_malformed_results_with_expected_filenames_are_rejected(mockbin, tmp_path):
    """Round-4 defect: Patient resources labelled with the right filenames, exit 1."""
    rc, s, _ = run(mockbin, tmp_path, "malformed")
    assert rc == 2 and s["status"] in ("not_validated", "failed_to_execute")


def test_complete_genuine_results_with_terminology_evidence_pass(mockbin, tmp_path):
    rc, s, _ = run(mockbin, tmp_path, "good")
    assert rc == 0 and s["status"] == "passed"
    r = s["reconciliation"]
    assert r["files_with_results"] == r["expected_instances"] + r["expected_structuredefinitions"]


def test_offline_terminology_is_only_partial(mockbin, tmp_path):
    rc, s, _ = run(mockbin, tmp_path, "good", tx="n/a")
    assert rc == 4 and s["status"] == "partial"


def test_missing_result_for_one_input_is_partial(mockbin, tmp_path):
    rc, s, _ = run(mockbin, tmp_path, "drop")
    assert rc == 4 and s["status"] == "partial"
    assert any("Patient-pt00005" in m for m in s["reconciliation"]["missing_examples"])


def test_stale_output_directory_is_refused(mockbin, tmp_path):
    rc, _, out = run(mockbin, tmp_path, "good")
    env = dict(os.environ, PATH=f"{mockbin}:{os.environ['PATH']}", MOCK_MODE="good")
    p = subprocess.run([sys.executable, "scripts/run_hl7_validator.py", "--jar", str(mockbin / "fake.jar"),
                        "--out", str(out)], cwd=ROOT, env=env, capture_output=True, text=True)
    assert p.returncode != 0 and "not empty" in (p.stderr + p.stdout)


def test_synthetic_example_mode_explicit(mockbin, tmp_path):
    rc, s, _ = run(mockbin, tmp_path, "good", extra=("--synthetic-example-urls",))
    assert rc == 0 and s["status"] == "passed_synthetic"
    assert s["manifest"]["synthetic_example_urls"] is True
    assert all("-allow-example-urls true" in r["cmd"] for r in s["runs"].values())


def test_conformance_artifacts_in_ig_and_as_targets(mockbin, tmp_path):
    from pgo.conformance import definitions
    fhir = tmp_path / "fhir"
    (fhir / "structuredefinitions").mkdir(parents=True)
    (fhir / "conformance").mkdir()
    (fhir / "structuredefinitions" / "sample.json").write_text(json.dumps({"resourceType": "StructureDefinition", "id": "sample"}))
    for r in definitions():
        (fhir / "conformance" / (r["id"] + ".json")).write_text(json.dumps(r))
    rc, s, out = run(mockbin, tmp_path, "good", extra=("--fhir", str(fhir), "--synthetic-example-urls"))
    assert rc == 0 and s["status"] == "passed_synthetic"
    assert len(list((out / "ig").glob("*.json"))) == 5
    assert s["manifest"]["instances_by_type"] == {"CodeSystem": 2, "Measure": 2}
    assert s["reconciliation"]["files_with_results"] == 5
    assert len(s["manifest"]["conformance_loaded_as_ig"]) == 4
