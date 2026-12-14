"""Stage 2 reporting contract, integration and wrapper tests (not official HL7 validation)."""
import copy
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgo import codes as C
from pgo.conformance import definitions, measure_url, reporting_contract_errors
from scripts.fhir_server_roundtrip import load_plan
from scripts.load_to_fhir_server import read_resources


def test_definitions_match_project_codes():
    ds = definitions()
    assert len(ds) == 4 and len({r["url"] for r in ds}) == 4
    assert {r["url"] for r in ds} == {C.ASCERTAINMENT, C.LOCAL_RESTRICTION, measure_url("tier0"), measure_url("tier2")}
    for r in ds:
        assert r["experimental"] is True and r["status"] == "draft"
        if r["resourceType"] == "CodeSystem":
            assert r["count"] == len(r["concept"])
        else:
            assert all(p["code"]["coding"][0]["system"] == C.MEASURE_POPULATION for p in r["group"][0]["population"])
    ds[0]["concept"].clear()
    assert definitions()[0]["concept"]


def test_contract_detects_bad_canonical_and_population():
    ds = definitions()
    m = next(r for r in ds if r["url"] == measure_url("tier0"))
    r = {"id": "example", "measure": m["url"], "group": [{"population": [
         {"code": copy.deepcopy(p["code"]), "count": 1} for p in m["group"][0]["population"]]}]}
    assert not reporting_contract_errors([r], ds)
    bad = copy.deepcopy(r); bad["measure"] = C.MEASURE_URL
    assert reporting_contract_errors([bad], ds)
    bad = copy.deepcopy(r); bad["group"][0]["population"][0]["code"]["coding"][0]["system"] = "wrong"
    assert reporting_contract_errors([bad], ds)
    assert reporting_contract_errors([r], [])


def test_both_loaders_include_all_definitions(tmp_path):
    fhir = tmp_path
    from scripts.load_to_fhir_server import ORDER
    for n in set(ORDER) | {"claims_index_encounters.ndjson"}:
        p = fhir/n; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("")
    d = fhir/"conformance"; d.mkdir()
    for r in definitions():
        (d/(r["id"]+".json")).write_text(json.dumps(r))
    waves, _ = load_plan(fhir)
    expected = {(r["resourceType"],r["id"]) for r in definitions()}
    assert {(r["resourceType"],r["id"]) for _, rs in waves for r in rs} == expected
    assert {(r["resourceType"],r["id"]) for r in read_resources(fhir)} == expected
