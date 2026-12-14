"""Reference run: build the synthetic FUH world, evaluate all tiers, emit and
validate every FHIR artifact, and write the step-by-step walkthrough.

Usage:  python scripts/run_reference.py [--out outputs]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pgo import codes as C                                   # noqa: E402
from pgo import measure as M                                 # noqa: E402
from pgo.cohort import (CONNECTED_HOLDERS, HOLDERS, build_world,   # noqa: E402
                        organization_resources)
from pgo.report import (integrity_structure_definition, measure_report,  # noqa: E402
                        structure_definitions)
from pgo.validate import check_references, validate_resource  # noqa: E402
from pgo.conformance import definitions, reporting_contract_errors  # noqa: E402


def dump_ndjson(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for r in items:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")


def dump_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2))


def pct(x):
    return f"{100 * x:.1f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="outputs")
    out = Path(ap.parse_args().out)
    world = build_world()
    truth = M.truth(world)
    truth.pop("per_episode")

    runs, results = {}, {"truth": truth, "config": {
        k: (v if not hasattr(v, "isoformat") else v.isoformat())
        for k, v in vars(world.cfg).items()}}
    for mode in ("query-time", "encounter-time"):
        for incl in (False, True):
            servers, J = M.build_servers(world, mode)
            run = M.run_tier0(world, servers)
            M.honest_broker(world, run, include_patient_level_in_K=incl)
            est = M.estimates(run)
            key = f"{mode}|patient-level-in-K={incl}"
            runs[key] = run
            results[key] = {"estimates": est,
                            "broker": {k: v for k, v in run.broker_response.items()
                                       if not k.startswith("_")}}

    # v1.1.0: one integrity-failure demonstration (Part 2 holder on a stale linkage key),
    # emitted as a MeasureReport so the integrity extension is validated and round-tripped.
    servers_d, _ = M.build_servers(world, "query-time")
    run_d = M.run_tier0(world, servers_d)
    M.honest_broker(world, run_d, holder_keys={"org-p2": b"stale-linkage-key-demo"})
    est_d = M.estimates(run_d)
    results["integrity-demo|query-time|org-p2-stale-key"] = {
        "estimates": est_d,
        "broker": {k: v for k, v in run_d.broker_response.items() if not k.startswith("_")}}

    # ------------------------------------------------------------------ emit
    primary_key = "query-time|patient-level-in-K=False"
    primary = runs[primary_key]
    orgs = organization_resources()
    sds = list(structure_definitions()) + [integrity_structure_definition()]
    all_res = list(orgs) + list(world.patients.values())
    for h in HOLDERS:
        dump_ndjson(out / "fhir" / "holders" / f"{h}.ndjson",
                    [r for r in world.stores[h] if r["resourceType"] != "Patient"])
        all_res += [r for r in world.stores[h] if r["resourceType"] not in ("Patient",)]
    dump_ndjson(out / "fhir" / "organizations.ndjson", orgs)
    dump_ndjson(out / "fhir" / "patients.ndjson", list(world.patients.values()))
    hie_versions = [v for vs in world.hie_consents.values() for v in vs]
    dump_ndjson(out / "fhir" / "consents_hie_registry_all_versions.ndjson", hie_versions)
    dump_ndjson(out / "fhir" / "provenance.ndjson", world.provenance)
    dump_ndjson(out / "fhir" / "claims_index_encounters.ndjson", world.claims)
    all_res += [vs[-1] for vs in world.hie_consents.values()] + world.provenance + world.claims
    audits = []
    for h, srv in primary.servers.items():
        dump_ndjson(out / "fhir" / "audit" / f"{h}.ndjson", srv.audit)
        audits += srv.audit
    for p in primary.holder_responses:
        dump_json(out / "fhir" / "broker" / f"{p['id']}.json", p)
    reports = []
    for key, run in runs.items():
        mode, incl = key.split("|")
        incl_tag = "plK" if incl.endswith("True") else "rec"
        est = results[key]["estimates"]
        if incl_tag == "rec":
            r0 = measure_report(run, est, world, "tier0", mode)
            reports.append(r0)
        r2 = measure_report(run, est, world, "tier2", mode)
        r2["id"] = f"fuh-ad-30-tier2-{mode}-{incl_tag}"
        reports.append(r2)
    rd = measure_report(run_d, est_d, world, "tier2", "query-time")
    rd["id"] = "fuh-ad-30-tier2-query-time-integrity-demo"
    reports.append(rd)
    for r in reports:
        dump_json(out / "fhir" / "measurereports" / f"{r['id']}.json", r)
    for sd in sds:
        dump_json(out / "fhir" / "structuredefinitions" / f"{sd['id']}.json", sd)

    artifacts = definitions()
    for r in artifacts:
        dump_json(out / "fhir" / "conformance" / f"{r['resourceType']}-{r['id']}.json", r)

    # ------------------------------------------------------------- validate
    errors = reporting_contract_errors(reports, artifacts)
    to_check = all_res + hie_versions + audits + reports + sds + artifacts + primary.holder_responses
    for r in to_check:
        errors += validate_resource(r)
    extra = {f"Consent/{c['id']}" for c in hie_versions}
    missing = check_references(all_res + audits + reports + primary.holder_responses, extra)
    validation = {"resources_checked": len(to_check), "errors": errors,
                  "unresolved_references": missing}
    dump_json(out / "results" / "validation.json", validation)
    dump_json(out / "results" / "reference_run.json", results)

    # ---------------------------------------------------------- summary md
    lines = ["# Reference run: synthetic FUH-AD (30-day), N = "
             f"{truth['N']} index discharges", "",
             "All parameters are illustrative. Truth is known because the data are synthetic.",
             "", f"- True rate (all sources): **{pct(truth['p_true'])}**",
             f"- True rate reachable at exchange-connected sources: "
             f"**{pct(truth['p_reachable'])}** "
             f"({truth['technical_only_met']} episodes met only at the non-connected practice)",
             "", "| Evaluation | Tier 0 reported | Tier 1 diagnostic range (not a valid bound) | "
             "K released | Tier 2 conditional connected-source bounds | Tier 2 at s = 1 | "
             "Tier 2, s in [0.7, 1.3] |",
             "|---|---|---|---|---|---|---|"]
    for key, r in results.items():
        if "|" not in key:
            continue
        e = r["estimates"]
        t1 = f"{pct(e['tier1_bounds'][0])} - {pct(e['tier1_bounds'][1])}"
        t2 = f"{pct(e['tier2_bounds'][0])} - {pct(e['tier2_bounds'][1])}"
        s1 = pct(e["tier2_s1"]) if "tier2_s1" in e else (
            pct(e["tier2_point"]) if e.get("tier2_point") is not None else "n/a")
        si = (f"{pct(e['tier2_s_interval'][0])} - {pct(e['tier2_s_interval'][1])}"
              if "tier2_s_interval" in e else "n/a")
        label = key.replace("|", "\\|")
        lines.append(f"| {label} | {pct(e['tier0'])} | {t1} | {e['K']} | {t2} | {s1} | {si} |")
    lines += ["", "Validation: "
              f"{validation['resources_checked']} structural validation calls, "
              f"{len(errors)} errors, {len(missing)} unresolved references."]
    (out / "results" / "reference_run.md").write_text("\n".join(lines) + "\n")

    from walkthrough import write_walkthrough   # noqa: E402
    write_walkthrough(world, runs, out / "walkthrough.md")
    print("\n".join(lines))
    if errors or missing:
        print("VALIDATION PROBLEMS", errors[:5], missing[:5])
        sys.exit(1)


if __name__ == "__main__":
    main()
