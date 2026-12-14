"""WP1 (v1.1.0): official HL7 FHIR validator over every emitted FHIR instance.

Prepares one JSON file per instance (including every historical Consent version,
AuditEvents, broker Parameters, MeasureReports and the two draft
StructureDefinitions), records a manifest, runs the official HL7 Java validator
(validator_cli.jar) against FHIR R4 4.0.1 with the project's StructureDefinitions
loaded as an implementation guide folder, and summarises every issue by severity,
resource type and message.

It reports what the validator says. The validator's own exit code is not treated as
conformance (it is nonzero whenever errors are found). This wrapper assigns one status:
  passed                 every expected instance has a result; no error/fatal issues;
                         online terminology                                  -> exit 0
  completed_with_errors  every expected instance has a result; errors found  -> exit 3
  partial                results missing for some instances, results cannot be
                         reconciled, or terminology run offline (-tx n/a)    -> exit 4
  failed_to_execute      validator could not run or produced no usable output -> exit 2
  not_validated          no usable validation evidence at all                -> exit 2
The output directory must be new or empty (no stale results) unless --clean is given.

Usage:
  python scripts/run_hl7_validator.py --jar /path/validator_cli.jar \
      [--sha256 <expected>] [--tx https://tx.fhir.org | n/a] [--out v110_outputs/hl7]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path


def instances(fhir: Path):
    for p in sorted(fhir.rglob("*.ndjson")):
        for n, line in enumerate(p.read_text().splitlines(), 1):
            if line.strip():
                yield p, json.loads(line)
    for p in sorted(fhir.rglob("*.json")):
        yield p, json.loads(p.read_text())


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jar", required=True)
    ap.add_argument("--sha256", default=None)
    ap.add_argument("--fhir", default="outputs/fhir")
    ap.add_argument("--out", default="v110_outputs/hl7")
    ap.add_argument("--tx", default="https://tx.fhir.org")
    ap.add_argument("--xmx", default="6g")
    ap.add_argument("--synthetic-example-urls", action="store_true",
                    help="Explicitly allow reserved example URLs for synthetic validation only")
    ap.add_argument("--clean", action="store_true", help="delete an existing output directory first")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        if not a.clean:
            sys.exit(f"output directory {out} is not empty; refuse to mix with stale results (use --clean)")
        import shutil
        shutil.rmtree(out)
    inst = out / "instances"
    inst.mkdir(parents=True, exist_ok=True)

    jar_hash = sha256(a.jar)
    if a.sha256 and a.sha256.lower() != jar_hash:
        sys.exit(f"validator jar SHA256 mismatch: {jar_hash}")
    ver = subprocess.run(["java", "-jar", a.jar, "-help"], capture_output=True, text=True)
    m = re.search(r"FHIR Validation tool Version (\S+)", ver.stdout + ver.stderr)
    java = subprocess.run(["java", "-version"], capture_output=True, text=True)

    counts, names = Counter(), Counter()
    expected_files = set()
    for src, r in instances(Path(a.fhir)):
        if r.get("resourceType") == "StructureDefinition":
            continue                                  # loaded as the IG, validated separately below
        v = r.get("meta", {}).get("versionId")
        base = f"{r['resourceType']}-{r['id']}" + (f"-v{v}" if v and r["resourceType"] == "Consent" else "")
        names[base] += 1
        if names[base] > 1:
            base += f"-dup{names[base]}"
        (inst / f"{base}.json").write_text(json.dumps(r, indent=1))
        expected_files.add(f"{base}.json")
        counts[r["resourceType"]] += 1
    sd_dir = Path(a.fhir) / "structuredefinitions"
    ig_dir = out / "ig"
    ig_dir.mkdir(exist_ok=False)
    import shutil
    conformance_files = sorted((Path(a.fhir) / "conformance").glob("*.json"))
    for p in sorted(sd_dir.glob("*.json")) + conformance_files:
        dst = ig_dir / p.name
        if dst.exists():
            sys.exit(f"Duplicate IG filename: {p.name}")
        shutil.copy2(p, dst)
    manifest = {"validator_version": m.group(1) if m else None, "validator_sha256": jar_hash,
                "java": (java.stderr or java.stdout).splitlines()[0] if (java.stderr or java.stdout) else None,
                "fhir_version": "4.0.1", "tx": a.tx, "instances_by_type": dict(counts),
                "synthetic_example_urls": a.synthetic_example_urls,
                "instances_total": sum(counts.values()),
                "profiles_loaded_as_ig": sorted(p.name for p in sd_dir.glob("*.json")),
                "conformance_loaded_as_ig": [p.name for p in conformance_files],
                "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))

    runs = {}
    for label, target in (("instances", str(inst)), ("structuredefinitions", str(sd_dir))):
        res = out / f"validation_{label}.json"
        cmd = ["java", f"-Xmx{a.xmx}", "-jar", a.jar, target, "-version", "4.0.1",
               "-ig", str(ig_dir), "-tx", a.tx, "-output", str(res), "-output-style", "json"]
        if a.synthetic_example_urls:
            cmd += ["-allow-example-urls", "true"]
        t0 = time.time()
        with open(out / f"console_{label}.log", "w") as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
        runs[label] = {"cmd": " ".join(cmd), "exit_code": rc, "seconds": round(time.time() - t0, 1),
                       "output_exists": res.exists()}
        print(label, runs[label])

    summary = {"manifest": manifest, "runs": runs, "by_severity": {}, "by_type_severity": {},
               "top_messages": {}, "files_with_results": 0}
    sev_total, by_type, msgs = Counter(), defaultdict(Counter), defaultdict(Counter)
    for label in runs:
        res = out / f"validation_{label}.json"
        if not res.exists():
            continue
        doc = json.loads(res.read_text())
        oos = [e["resource"] for e in doc.get("entry", [])] if doc.get("resourceType") == "Bundle" else [doc]
        for oo in oos:
            fname = next((x.get("valueString") for x in oo.get("extension", [])
                          if x.get("url", "").endswith("operationoutcome-file")), "")
            rtype = "StructureDefinition" if label == "structuredefinitions" else (Path(fname).name.split("-")[0] if fname else label)
            summary["files_with_results"] += 1
            if oo.get("resourceType") != "OperationOutcome":
                continue
            for iss in oo.get("issue", []) if isinstance(oo.get("issue"), list) else []:
                sev = iss.get("severity", "?")
                if sev == "information" and "All OK" in (iss.get("details", {}).get("text") or ""):
                    continue
                sev_total[sev] += 1
                by_type[rtype][sev] += 1
                text = re.sub(r"\b[\w.-]*\d{3,}[\w.-]*\b", "<id>",
                              iss.get("details", {}).get("text") or iss.get("diagnostics") or "")
                msgs[sev][text[:220]] += 1
    summary["by_severity"] = dict(sev_total)
    summary["by_type_severity"] = {k: dict(v) for k, v in by_type.items()}
    summary["top_messages"] = {k: v.most_common(25) for k, v in msgs.items()}
    # ---- status and reconciliation
    # A result counts only if it is a genuine OperationOutcome with well-formed issues
    # AND its file reference resolves to one of THIS run's input files.
    SEVERITIES = {"fatal", "error", "warning", "information"}
    inputs = {str((inst / f).resolve()): f for f in expected_files}
    inputs.update({str((sd_dir / f).resolve()): f for f in (p.name for p in sd_dir.glob("*.json"))})
    sd_expected = {p.name for p in sd_dir.glob("*.json")}
    got_files, malformed, foreign = set(), 0, 0
    duplicates = []
    run_errors = {label: 0 for label in runs}
    for label in runs:
        res = out / f"validation_{label}.json"
        runs[label]["parse_ok"] = False
        if not res.exists():
            continue
        try:
            doc = json.loads(res.read_text())
        except Exception as ex:
            runs[label]["parse_error"] = str(ex)[:200]
            continue
        runs[label]["parse_ok"] = True
        oos = [e.get("resource", {}) for e in doc.get("entry", [])] if doc.get("resourceType") == "Bundle" else [doc]
        for oo in oos:
            issues = oo.get("issue")
            ok = (oo.get("resourceType") == "OperationOutcome" and isinstance(issues, list) and issues
                  and all(isinstance(i, dict) and i.get("severity") in SEVERITIES and i.get("code") for i in issues))
            fname = next((x.get("valueString") for x in oo.get("extension", [])
                          if x.get("url", "").endswith("operationoutcome-file")), None)
            if not ok or not fname:
                malformed += 1
                continue
            key = str(Path(fname).resolve())
            if key not in inputs:
                foreign += 1
                continue
            if inputs[key] in got_files:
                duplicates.append(inputs[key])
            got_files.add(inputs[key])
            run_errors[label] += sum(i["severity"] in ("error", "fatal") for i in issues)
    # Execution consistency: the validator exits nonzero when it finds errors; a nonzero
    # exit with no error issues recorded means the run did not complete as reported.
    inconsistent = [l for l, r in runs.items() if r["exit_code"] != 0 and run_errors[l] == 0]
    console = "".join((out / f"console_{l}.log").read_text(errors="replace")
                      for l in runs if (out / f"console_{l}.log").exists())
    tx_host = re.sub(r"^https?://", "", a.tx).split("/")[0] if a.tx != "n/a" else None
    tx_failed = re.search(r"(unable to connect|not available|connection refused|tx server .*fail)", console, re.I)
    tx_evidenced = bool(tx_host and not tx_failed and all(
        re.search(r"Connected to Terminology Server at\s+" + re.escape(a.tx.rstrip("/")) + r"(?:/|\s|$)",
                  (out / f"console_{label}.log").read_text(errors="replace"), re.I)
        for label in runs if (out / f"console_{label}.log").exists())
        and all((out / f"console_{label}.log").exists() for label in runs))
    missing_inst = sorted(expected_files - got_files)
    missing_sd = sorted(sd_expected - got_files)
    executed = (all(r["output_exists"] and r.get("parse_ok") for r in runs.values())
                and manifest["validator_version"] and not malformed and not foreign and not inconsistent and not duplicates)
    n_err = sev_total.get("error", 0) + sev_total.get("fatal", 0)
    if not got_files:
        status = "not_validated"
    elif not executed:
        status = "failed_to_execute"
    elif missing_inst or missing_sd:
        status = "partial"
    elif n_err:
        status = "completed_with_errors"
    elif not tx_evidenced:
        status = "partial"
    else:
        status = "passed_synthetic" if a.synthetic_example_urls else "passed"
    summary["checks"] = {"malformed_results": malformed, "results_for_unknown_inputs": foreign, "duplicate_results": duplicates,
                         "runs_nonzero_exit_without_errors": inconsistent,
                         "terminology_connection_evidenced": tx_evidenced}
    summary["status"] = status
    summary["reconciliation"] = {"expected_instances": len(expected_files), "expected_structuredefinitions": len(sd_expected),
                                 "files_with_results": len(got_files & (expected_files | sd_expected)),
                                 "missing_instance_results": len(missing_inst), "missing_examples": missing_inst[:20],
                                 "missing_structuredefinition_results": missing_sd}
    summary["terminology_note"] = (
        "OFFLINE (-tx n/a): code-system and value-set bindings not fully validated" if a.tx == "n/a" else
        (f"Connection to terminology server {a.tx} evidenced in both validator logs" if tx_evidenced else
         f"Terminology server {a.tx} configured, but the console gives no evidence it was used; "
         "terminology validation NOT established"))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    lines = ["# Official HL7 validator results", "",
             f"Validator {manifest['validator_version']} (SHA256 {jar_hash[:16]}...), FHIR 4.0.1, "
             f"{manifest['instances_total']:,} instances. {summary['terminology_note']}.", "",
             "| Severity | Count |", "|---|---|"] + \
            [f"| {k} | {v:,} |" for k, v in sorted(sev_total.items())] + \
            ["", "| Resource type | Errors | Warnings | Information |", "|---|---|---|---|"] + \
            [f"| {t} | {c.get('error', 0) + c.get('fatal', 0):,} | {c.get('warning', 0):,} | "
             f"{c.get('information', 0):,} |" for t, c in sorted(by_type.items())] + \
            ["", "## Most frequent error/fatal messages", ""] + \
            [f"- ({n}) {t}" for sev in ("fatal", "error") for t, n in msgs[sev].most_common(15)]
    if a.synthetic_example_urls:
        lines.insert(2, "Synthetic-example mode: example URLs explicitly permitted; not strict publication/production conformance.")
    lines.insert(2, f"**Status: {summary['status']}** — reconciled {summary['reconciliation']['files_with_results']:,} of "
                    f"{len(expected_files) + len(sd_expected):,} expected files.")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:12]))
    sys.exit({"passed": 0, "passed_synthetic": 0, "completed_with_errors": 3, "partial": 4}.get(summary["status"], 2))


if __name__ == "__main__":
    main()
