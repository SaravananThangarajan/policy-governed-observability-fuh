"""Source-level checks; not official FHIR validation."""
import sys
from pathlib import Path
from datetime import date
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgo import codes as C
from pgo.cohort import _hie_optout_consent
from pgo.report import structure_definitions, integrity_structure_definition

def test_cpt_display_is_optional_and_code_retained():
    assert "99214" in C.MH_VISIT_CPT
    assert C.coding(C.CPT, "99214", C.MH_VISIT_CPT["99214"]) == {"system": C.CPT, "code": "99214"}

def test_optout_code_unchanged():
    c = _hie_optout_consent("pt1", 1, date(2026,1,1))["policyRule"]["coding"][0]
    assert c == {"system": C.V3_ACTCODE, "code": "OPTOUT"}

def test_complex_extension_depth_first_order():
    for sd, name in ((structure_definitions()[0], "withheldByBasis"), (integrity_structure_definition(), "flag")):
        els = sd["differential"]["element"]
        ids = [e["id"] for e in els]
        base = "Extension.extension:" + name
        pos = ids.index(base + ".url")
        assert ids.index(base + ".extension") < pos < ids.index(base + ".value[x]")
        assert all(i < pos for i, e in enumerate(ids) if e.startswith(base + ".extension:"))
        assert len(ids) == len(set(ids))
