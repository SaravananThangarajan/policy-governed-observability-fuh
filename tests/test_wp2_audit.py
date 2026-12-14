"""Regression tests for WP2 validation harness; no server required."""
import importlib.util
from pathlib import Path
from unittest.mock import patch, MagicMock
import copy
import json
import unittest

P = Path(__file__).resolve().parents[1] / "scripts" / "fhir_server_roundtrip.py"
spec = importlib.util.spec_from_file_location("wp2_harness", P)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class TestWP2Harness(unittest.TestCase):
    def setUp(self):
        self.r = {"resourceType": "Encounter", "id": "a", "meta": {"security": [
            {"system": "s1", "code": "R", "display": "restricted"},
            {"system": "s2", "code": "part2", "display": "Part 2"}]}}
    def test_reordered_labels(self):
        got = copy.deepcopy(self.r)
        got["meta"]["security"].reverse()
        self.assertTrue(m.diff_paths(m.strip_server_meta(self.r), m.strip_server_meta(got)))
        self.assertEqual(m.compare_content(self.r, got), [])
        self.assertNotEqual(self.r, got)
    def test_removed_label(self):
        got = copy.deepcopy(self.r)
        got["meta"]["security"].pop()
        self.assertTrue(m.compare_content(self.r, got))
    def test_changed_label(self):
        got = copy.deepcopy(self.r)
        got["meta"]["security"][0]["code"] = "N"
        self.assertTrue(m.compare_content(self.r, got))
    def test_duplicate_label(self):
        got = copy.deepcopy(self.r)
        got["meta"]["security"].append(got["meta"]["security"][0])
        self.assertTrue(m.compare_content(self.r, got))
    def test_version_references_not_normalized(self):
        r = {"resourceType": "Provenance", "target": [{"reference": "Consent/a/_history/1"}]}
        for ref in ("Consent/a", "Consent/a/_history/2"):
            got = copy.deepcopy(r)
            got["target"][0]["reference"] = ref
            self.assertTrue(m.compare_content(r, got))
    def test_other_arrays_stay_ordered(self):
        self.assertTrue(m.compare_content({"x": [1, 2]}, {"x": [2, 1]}))
    def test_count_uses_fresh_and_requires_valid_bundle(self):
        c = m.Client("http://localhost/fhir")
        with patch.object(c, "get", return_value=(200, {"resourceType": "Bundle", "type": "searchset", "total": 3})) as get:
            self.assertEqual(c.count("Patient?_summary=count")[0], 3)
            get.assert_called_once_with("Patient?_summary=count", fresh=True)
        for body in ({"total": 0}, {"resourceType":"Bundle","type":"searchset"}, {"resourceType":"Bundle","type":"searchset","total":True}):
            with patch.object(c, "get", return_value=(200, body)):
                self.assertIsNone(c.count("Patient")[0])
    def test_fresh_request_header(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.return_value = b'{}'
        with patch.object(m.urllib.request, "urlopen", return_value=response) as urlopen:
            m.Client("http://localhost/fhir").get("Patient", fresh=True)
            req = urlopen.call_args.args[0]
            self.assertEqual(req.get_header("Cache-control"), "no-cache")
    def test_negative_checks_fail_if_wrong_status(self):
        c = MagicMock()
        c.req.side_effect = [(400, {})]*4 + [(400,{})]
        self.assertFalse(m.negative_tests(c)["pass"])
        c.req.side_effect = [(400, {})]*4 + [(404,{})]
        self.assertTrue(m.negative_tests(c)["pass"])
    def test_pagination_only_first_page_fresh(self):
        c = m.Client("http://localhost/fhir")
        b = {"resourceType":"Bundle", "type":"searchset", "entry":[{"resource":{"id":"a"}}], "link":[{"relation":"next","url":"next"}]}
        b2 = {"resourceType":"Bundle", "type":"searchset", "entry":[{"resource":{"id":"b"}}]}
        with patch.object(c,"get",side_effect=[(200,b),(200,b2)]) as get:
            self.assertEqual(c.search_all("Patient"), [{"id":"a"},{"id":"b"}])
            self.assertEqual(get.call_args_list[0].kwargs, {"fresh":True})
            self.assertEqual(get.call_args_list[1].kwargs, {"fresh":False})

    def test_provenance_adapter_is_opt_in_and_non_mutating(self):
        r = {"resourceType":"Provenance", "id":"p", "target":[{"reference":"Consent/a/_history/1"}]}
        orig = copy.deepcopy(r)
        self.assertEqual(m.to_send(r), orig)
        got = m.to_send(r, True)
        self.assertEqual(got["meta"]["extension"], [m.HAPI_PROVENANCE_EXTENSION])
        self.assertEqual(got["target"], orig["target"])
        self.assertEqual(r, orig)
        self.assertEqual(m.to_send(self.r, True), self.r)

    def test_provenance_adapter_preserves_other_extensions_and_is_idempotent(self):
        r = {"resourceType":"Provenance", "meta":{"extension":[{"url":"urn:other","valueString":"keep"}]}}
        got = m.to_send(r, True)
        self.assertEqual(got["meta"]["extension"][0], r["meta"]["extension"][0])
        self.assertEqual(m.to_send(got, True), got)

    def test_provenance_adapter_rejects_conflicting_extension(self):
        r = {"resourceType":"Provenance", "meta":{"extension":[dict(m.HAPI_PROVENANCE_EXTENSION, valueString="agent")]}}
        with self.assertRaises(ValueError):
            m.to_send(r, True)

    def test_provenance_wire_fidelity_requires_extension_and_exact_version(self):
        for version in (1, 2):
            r = {"resourceType":"Provenance", "target":[{"reference":f"Consent/a/_history/{version}"}]}
            expected = m.to_send(r, True)
            self.assertEqual(m.compare_content(expected, expected), [])
            self.assertTrue(m.compare_content(expected, r))
            for ref in ("Consent/a", f"Consent/a/_history/{3-version}"):
                got = copy.deepcopy(expected)
                got["target"][0]["reference"] = ref
                self.assertTrue(m.compare_content(expected, got))
            got = copy.deepcopy(expected)
            got["meta"]["extension"][0]["valueString"] = "agent"
            self.assertTrue(m.compare_content(expected, got))

    def test_transaction_uses_adapted_copy(self):
        r = {"resourceType":"Provenance", "id":"p", "target":[{"reference":"Consent/a/_history/1"}]}
        c = MagicMock()
        c.req.return_value = (200, {"resourceType":"Bundle", "type":"transaction-response", "entry":[{"response":{"status":"201 Created"}}]})
        count, failure = m.step_load(c, [("Provenance", [r])], 100, True)
        self.assertIsNone(failure)
        self.assertEqual(count["Provenance"], 1)
        self.assertEqual(c.req.call_args.args[2]["entry"][0]["resource"], m.to_send(r, True))
        self.assertNotIn("meta", r)
