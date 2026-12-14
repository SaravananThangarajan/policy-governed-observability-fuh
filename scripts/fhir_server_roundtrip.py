"""WP2 (v1.1.0): independent FHIR R4 server round trip.

Loads every generated synthetic resource (except the holder-to-broker Parameters
messages) into an independently developed FHIR R4 server, then checks:

  1. server identity           CapabilityStatement software/version, fhirVersion 4.0.1
  2. persistence               per-type counts on the server equal the loaded counts
  3. content fidelity          every resource read back equals what was sent
                               (server-owned meta.versionId/lastUpdated/source ignored)
  4. consent version history   each HIE opt-out Consent's _history matches all local versions
  5. reference integrity       every reference (incl. versioned Consent/_history refs) resolves
  6. search                    date-window Encounter search per episode returns the local set
  7. MeasureReport             populations, measureScore, stratifier and extensions preserved
  8. recalculation             the PDP/PEP pipeline re-run on server-retrieved resources
                               reproduces the reference estimates (m, K, q, bounds)
  9. negative tests            invalid writes are rejected; outcomes recorded as observed

The server stores and serves resources only. Consent enforcement is done by the
project's PDP/PEP (pgo/), not by the server: a passing round trip shows
interoperability of the artifacts, not legally compliant enforcement.

Run against a FRESH, EMPTY local server with synthetic data only, e.g. via
scripts/run_hapi_roundtrip.sh.

Usage: python scripts/fhir_server_roundtrip.py --base http://localhost:8080/fhir [--out outputs]
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SERVER_META = ("versionId", "lastUpdated", "source")


# ------------------------------------------------------------------ http
class Client:
    def __init__(self, base, timeout=120):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.calls = 0

    def req(self, method, path, body=None, raw=None, fresh=False):
        url = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {"Content-Type": "application/fhir+json", "Accept": "application/fhir+json"}
        if fresh:
            headers["Cache-Control"] = "no-cache"
        r = urllib.request.Request(url, data=data, method=method, headers=headers)
        self.calls += 1
        try:
            with urllib.request.urlopen(r, timeout=self.timeout) as resp:
                txt = resp.read()
                return resp.status, (json.loads(txt) if txt else None)
        except urllib.error.HTTPError as e:
            txt = e.read()
            try:
                return e.code, json.loads(txt)
            except Exception:
                return e.code, {"raw": txt[:500].decode(errors="replace")}

    def get(self, path, fresh=False):
        return self.req("GET", path, fresh=fresh)

    def count(self, path):
        st, b = self.get(path, fresh=True)
        total = b.get("total") if isinstance(b, dict) else None
        valid = (st == 200 and isinstance(b, dict) and b.get("resourceType") == "Bundle"
                 and b.get("type") == "searchset" and type(total) is int and total >= 0)
        return (total if valid else None), {"status": st, "total": total, "valid": valid}

    def search_all(self, path):
        out, nxt = [], path
        seen_pages = set()
        while nxt:
            if nxt in seen_pages:
                raise RuntimeError(f"repeated pagination URL for {path}")
            st, b = self.get(nxt, fresh=not seen_pages)
            seen_pages.add(nxt)
            if (st != 200 or not isinstance(b, dict) or b.get("resourceType") != "Bundle"
                    or b.get("type") != "searchset"):
                raise RuntimeError(f"search failed {st} {path}: {str(b)[:300]}")
            out += [e["resource"] for e in b.get("entry", [])
                    if e.get("search", {}).get("mode", "match") == "match"]
            nxt = next((l["url"] for l in b.get("link", []) if l["relation"] == "next"), None)
        return out


# ------------------------------------------------------------------ data
def read_ndjson(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def load_plan(fhir: Path):
    """Return ordered list of 'waves'; each wave may contain each id at most once."""
    orgs = read_ndjson(fhir / "organizations.ndjson")
    pats = read_ndjson(fhir / "patients.ndjson")
    claims = read_ndjson(fhir / "claims_index_encounters.ndjson")
    holder = [r for h in sorted((fhir / "holders").glob("*.ndjson")) for r in read_ndjson(h)]
    hie = read_ndjson(fhir / "consents_hie_registry_all_versions.ndjson")
    prov = read_ndjson(fhir / "provenance.ndjson")
    audit = [r for h in sorted((fhir / "audit").glob("*.ndjson")) for r in read_ndjson(h)]
    reports = [json.loads(p.read_text()) for p in sorted((fhir / "measurereports").glob("*.json"))]
    sds = [json.loads(p.read_text()) for p in sorted((fhir / "structuredefinitions").glob("*.json"))]

    defs = [json.loads(p.read_text()) for p in sorted((fhir / "conformance").glob("*.json"))]
    by_version = defaultdict(list)
    for r in hie:
        by_version[int(r.get("meta", {}).get("versionId", "1"))].append(r)
    waves = [("Organization", orgs), ("Patient", pats), ("Encounter+Part2 Consent", holder + claims)]
    waves += [(f"HIE Consent version {v}", by_version[v]) for v in sorted(by_version)]
    waves += [("Provenance", prov), ("AuditEvent", audit), ("StructureDefinition", sds),
              ("CodeSystem", [r for r in defs if r["resourceType"] == "CodeSystem"]),
              ("Measure", [r for r in defs if r["resourceType"] == "Measure"]),
              ("MeasureReport", reports)]
    return waves, hie


def strip_server_meta(r):
    r = copy.deepcopy(r)
    meta = r.get("meta")
    if meta is not None:
        for k in SERVER_META:
            meta.pop(k, None)
        if not meta:
            r.pop("meta")
    r.pop("text", None)
    return r


HAPI_PROVENANCE_EXTENSION = {
    "url": "http://hapifhir.io/fhir/StructureDefinition/auto-version-references-at-path",
    "valueString": "target",
}


def to_send(r, preserve_provenance=False):
    """Adapt a copy for the tested HAPI transport; never rewrite target references."""
    result = strip_server_meta(r)
    if preserve_provenance and result.get("resourceType") == "Provenance":
        extensions = result.setdefault("meta", {}).setdefault("extension", [])
        existing = [e for e in extensions if e.get("url") == HAPI_PROVENANCE_EXTENSION["url"]]
        if existing and existing != [HAPI_PROVENANCE_EXTENSION]:
            raise ValueError("Conflicting or duplicate HAPI provenance extension")
        if not existing:
            extensions.append(copy.deepcopy(HAPI_PROVENANCE_EXTENSION))
    return result


def comparable(r):
    """Normalize only order of Meta.security, retaining every Coding field and multiplicity."""
    r = strip_server_meta(r)
    sec = r.get("meta", {}).get("security")
    if isinstance(sec, list):
        r["meta"]["security"] = sorted(sec, key=lambda c: json.dumps(c, sort_keys=True, separators=(",", ":")))
    return r


def compare_content(expected, observed):
    return diff_paths(comparable(expected), comparable(observed))


def diff_paths(a, b, path=""):
    if type(a) is not type(b):
        return [path or "/"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += diff_paths(a.get(k), b.get(k), f"{path}/{k}") if k in a and k in b else [f"{path}/{k}"]
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}[len]"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff_paths(x, y, f"{path}[{i}]")
        return out
    return [] if a == b else [path]


# ------------------------------------------------------------------ steps
def step_load(c, waves, batch, preserve_provenance=False):
    loaded = Counter()
    for label, rs in waves:
        for i in range(0, len(rs), batch):
            chunk = rs[i:i + batch]
            bundle = {"resourceType": "Bundle", "type": "transaction", "entry": [
                {"resource": to_send(r, preserve_provenance), "request": {"method": "PUT", "url": f"{r['resourceType']}/{r['id']}"}}
                for r in chunk]}
            st, body = c.req("POST", "", bundle)
            # Strict acceptance: HTTP 200, a Bundle of type transaction-response, one
            # response entry per request entry, and a 2xx status on every entry.
            body = body if isinstance(body, dict) else {}
            entries = body.get("entry", [])
            bad = [e.get("response", {}).get("status", "") for e in entries
                   if not str(e.get("response", {}).get("status", "")).startswith("2")]
            problems = []
            if st != 200:
                problems.append(f"HTTP {st}")
            if body.get("resourceType") != "Bundle":
                problems.append(f"response resourceType {body.get('resourceType')!r}")
            elif body.get("type") != "transaction-response":
                problems.append(f"bundle type {body.get('type')!r}")
            if len(entries) != len(chunk):
                problems.append(f"{len(entries)} response entries for {len(chunk)} requests")
            if bad:
                problems.append(f"non-2xx entry statuses {bad[:5]}")
            if problems:
                return loaded, {"failed_wave": label, "problems": problems, "body": str(body)[:800]}
            for r in chunk:
                loaded[r["resourceType"]] += 1
        print(f"  loaded wave: {label} ({len(rs)})", flush=True)
    return loaded, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--report", default=None)
    ap.add_argument("--hapi-preserve-provenance", action="store_true",
                    help="Use the experimentally tested HAPI Meta.extension transport adaptation")
    a = ap.parse_args()
    out = Path(a.out)
    fhir = out / "fhir"
    c = Client(a.base)
    rep = {"validation_revision": "wp2-audit-3-stage2", "base": a.base, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "checks": {}}
    chk = rep["checks"]

    # 1 server identity
    st, cs = c.get("metadata")
    if st != 200:
        rep["verdict"] = f"ABORTED: metadata request failed ({st})"
        finish(rep, a, out)
        sys.exit(2)
    chk["1_server_identity"] = {
        "status": st, "software": (cs or {}).get("software", {}),
        "fhirVersion": (cs or {}).get("fhirVersion"),
        "pass": st == 200 and (cs or {}).get("fhirVersion") == "4.0.1"}
    print("server:", chk["1_server_identity"]["software"], chk["1_server_identity"]["fhirVersion"])
    if not chk["1_server_identity"]["pass"]:
        rep["verdict"] = "ABORTED: server does not declare FHIR 4.0.1"
        finish(rep, a, out)
        sys.exit(2)

    if a.hapi_preserve_provenance and chk["1_server_identity"]["software"].get("name") != "HAPI FHIR Server":
        rep["verdict"] = "ABORTED: HAPI-specific adaptation requested on a different server"
        finish(rep, a, out)
        sys.exit(2)

    # empty-server precondition
    pre, pre_details = {}, {}
    for t in ("Organization", "Patient", "Encounter", "Consent", "Provenance", "AuditEvent",
              "MeasureReport"):
        pre[t], pre_details[t] = c.count(f"{t}?_summary=count&_total=accurate")
    # A server may ship its own conformance resources; only the project's ids must be absent.
    sd_ids = ",".join(sorted(json.loads(p.read_text())["id"] for p in (fhir / "structuredefinitions").glob("*.json")))
    pre["StructureDefinition (project ids)"], pre_details["StructureDefinition (project ids)"] = c.count(
        f"StructureDefinition?_id={sd_ids}&_summary=count&_total=accurate")
    for rt in ("CodeSystem", "Measure"):
        ids = sorted(r["id"] for p in (fhir / "conformance").glob("*.json")
                     for r in [json.loads(p.read_text())] if r["resourceType"] == rt)
        if ids:
            label = rt + " (project ids)"
            pre[label], pre_details[label] = c.count(f"{rt}?_id={','.join(ids)}&_summary=count&_total=accurate")
    rep["precondition_count_details"] = pre_details
    rep["precondition_empty_server"] = pre
    if any(v for v in pre.values()) or any(v is None for v in pre.values()):
        rep["verdict"] = "ABORTED: server not empty (or counts unavailable); use a fresh server"
        finish(rep, a, out)
        sys.exit(2)

    # load
    waves, hie = load_plan(fhir)
    expected = Counter()
    for _, rs in waves:
        for r in rs:
            expected[r["resourceType"]] += 1
    # each HIE consent id counts once as a current resource
    distinct = Counter({k: len({(r["resourceType"], r["id"]) for _, rs in waves for r in rs
                                if r["resourceType"] == k}) for k in expected})
    t0 = time.time()
    adapted = [f"{r['resourceType']}/{r['id']}" for _, rs in waves for r in rs
               if to_send(r, a.hapi_preserve_provenance) != to_send(r)]
    rep["transport_adaptation"] = {"enabled": a.hapi_preserve_provenance,
                                   "extension": HAPI_PROVENANCE_EXTENSION if a.hapi_preserve_provenance else None,
                                   "adapted_count": len(adapted), "adapted_ids": adapted}
    loaded, failure = step_load(c, waves, a.batch, a.hapi_preserve_provenance)
    rep["load"] = {"writes_by_type": dict(loaded), "seconds": round(time.time() - t0, 1),
                   "failure": failure}
    if failure:
        rep["verdict"] = "LOAD FAILED"
        finish(rep, a, out)
        sys.exit(1)

    # 2 persistence: fresh exact counts plus paginated ID inventory.
    latest = {}
    for _, rs in waves:
        for r in rs:
            latest[(r["resourceType"], r["id"])] = r
    counts, count_details, server, duplicate_ids, unexpected_ids = {}, {}, {}, [], []
    for t in distinct:
        query = t
        if t in ("StructureDefinition", "CodeSystem", "Measure"):
            query += "?_id=" + ",".join(sorted(k[1] for k in latest if k[0] == t))
        sep = "&" if "?" in query else "?"
        counts[t], count_details[t] = c.count(query + sep + "_summary=count&_total=accurate")
        for r in c.search_all(query + sep + "_count=200"):
            key = (r.get("resourceType"), r.get("id"))
            if key not in latest or key[0] != t:
                unexpected_ids.append(str(key))
                continue
            if key in server:
                duplicate_ids.append("/".join(key))
            server[key] = r
    missing = ["/".join(k) for k in sorted(set(latest) - set(server))]
    chk["2_persistence"] = {"expected_distinct": dict(distinct), "server": counts,
                            "count_details": count_details, "inventory_distinct": len(server),
                            "missing_ids": missing, "unexpected_ids": unexpected_ids,
                            "duplicate_ids": duplicate_ids,
                            "pass": all(counts.get(t) == n for t, n in distinct.items())
                            and not (missing or unexpected_ids or duplicate_ids)}

    # 3 content fidelity: retain raw differences and exact governance evidence.
    mism, raw_mism, security, provenance, direct_bad = [], [], [], [], []
    for key, r in latest.items():
        observed = server.get(key)
        if observed is None:
            continue
        rid = "/".join(key)
        wire_expected = to_send(r, a.hapi_preserve_provenance)
        raw = diff_paths(strip_server_meta(wire_expected), strip_server_meta(observed))
        d = compare_content(wire_expected, observed)
        if raw:
            raw_mism.append({"resource": rid, "paths": raw})
        if d:
            mism.append({"resource": rid, "paths": d})
        a_sec = r.get("meta", {}).get("security")
        b_sec = observed.get("meta", {}).get("security")
        if a_sec is not None or b_sec is not None:
            security.append({"resource": rid, "expected": a_sec, "observed": b_sec,
                             "order_only": a_sec != b_sec and comparable(r).get("meta", {}).get("security")
                             == comparable(observed).get("meta", {}).get("security"),
                             "match": comparable(r).get("meta", {}).get("security")
                             == comparable(observed).get("meta", {}).get("security")})
        if key[0] == "Provenance":
            st, direct = c.get(rid)
            direct_paths = compare_content(wire_expected, direct) if isinstance(direct, dict) else ["/"]
            direct_ok = st == 200 and not direct_paths
            if not direct_ok:
                direct_bad.append(rid)
            provenance.append({"resource": rid, "expected": r.get("target"), "observed": observed.get("target"),
                               "match": r.get("target") == observed.get("target"),
                               "expected_meta_extension": wire_expected.get("meta", {}).get("extension"),
                               "observed_meta_extension": observed.get("meta", {}).get("extension"),
                               "direct_status": st, "direct_target": direct.get("target") if isinstance(direct, dict) else None,
                               "direct_meta_extension": direct.get("meta", {}).get("extension") if isinstance(direct, dict) else None,
                               "direct_differing_paths": direct_paths, "direct_match": direct_ok})
    path_counter = Counter(p for m in mism for p in m["paths"])
    chk["3_content_fidelity"] = {"compared": len(server), "missing": len(missing),
                                 "raw_mismatched": len(raw_mism), "raw_differences": raw_mism,
                                 "mismatched": len(mism), "top_differing_paths": path_counter.most_common(15),
                                 "examples": mism[:10], "differences": mism,
                                 "security_labels": security, "provenance_targets": provenance,
                                 "provenance_direct_failures": direct_bad,
                                 "comparison_basis": "exact transmitted resources (including any explicitly recorded transport extension)",
                                 "normalization": "server-owned metadata and narrative as before; Meta.security order only",
                                 "pass": not missing and not mism and not direct_bad}

    # 4 consent history
    local_versions = defaultdict(list)
    for r in hie:
        local_versions[r["id"]].append(r)
    hist_bad = []
    for cid, vs in local_versions.items():
        vs = sorted(vs, key=lambda r: int(r["meta"]["versionId"]))
        st, b = c.get(f"Consent/{cid}/_history")
        entries = sorted((e["resource"] for e in (b or {}).get("entry", [])),
                         key=lambda r: int(r["meta"]["versionId"]))
        if (st != 200 or len(entries) != len(vs) or any(
                x["meta"]["versionId"] != y["meta"]["versionId"] or compare_content(x, y)
                for x, y in zip(vs, entries))):
            hist_bad.append({"id": cid, "local": len(vs), "server": len(entries)})
        for v in vs:                                  # vread of each version
            st, got = c.get(f"Consent/{cid}/_history/{v['meta']['versionId']}")
            if (st != 200 or not isinstance(got, dict) or got.get("meta", {}).get("versionId")
                    != v["meta"]["versionId"] or compare_content(v, got)):
                hist_bad.append({"id": cid, "vread_failed": v["meta"]["versionId"], "status": st})
    chk["4_consent_history"] = {"consents": len(local_versions),
                                "multi_version": sum(len(v) > 1 for v in local_versions.values()),
                                "problems": hist_bad[:20], "n_problems": len(hist_bad),
                                "pass": not hist_bad}

    # 5 reference integrity (resolve every distinct reference found in server copies)
    refs = set()

    def collect(o):
        if isinstance(o, dict):
            if isinstance(o.get("reference"), str) and "/" in o["reference"]:
                refs.add(o["reference"])
            for v in o.values():
                collect(v)
        elif isinstance(o, list):
            for v in o:
                collect(v)
    for s in server.values():
        collect(s)
    unresolved, versioned = [], 0
    for ref in sorted(refs):
        if ref.startswith("#") or ref.startswith("http"):
            continue
        versioned += "/_history/" in ref
        st, _ = c.get(ref)
        if st != 200:
            unresolved.append({"ref": ref, "status": st})
    local_versioned = sum("/_history/" in json.dumps(r) for r in latest.values())
    chk["5_reference_integrity"] = {"distinct_refs": len(refs), "versioned_refs_on_server": versioned,
                                    "resources_with_versioned_refs_locally": local_versioned,
                                    "unresolved": unresolved[:20], "n_unresolved": len(unresolved),
                                    "pass": not unresolved}

    # 6 search: date-window Encounter search per episode (claims define the episodes)
    claims = read_ndjson(fhir / "claims_index_encounters.ndjson")
    holder_encs = [r for h in sorted((fhir / "holders").glob("*.ndjson")) for r in read_ndjson(h)
                   if r["resourceType"] == "Encounter"]
    search_bad = 0
    for cl in claims:
        pid = cl["subject"]["reference"].split("/")[1]
        dis = date.fromisoformat(cl["period"]["end"][:10])
        lo, hi = dis + timedelta(days=1), dis + timedelta(days=30)
        # FHIR date search on a Period matches when the ranges intersect (ge: end >= lo; le: start <= hi)
        want = {e["id"] for e in holder_encs if e["subject"]["reference"] == f"Patient/{pid}"
                and date.fromisoformat(e["period"]["start"][:10]) <= hi
                and date.fromisoformat(e["period"].get("end", e["period"]["start"])[:10]) >= lo}
        got = {r["id"] for r in c.search_all(
            f"Encounter?subject=Patient/{pid}&date=ge{lo.isoformat()}&date=le{hi.isoformat()}&_count=200")
            if not r["id"].endswith("-claim")}
        search_bad += want != got
    chk["6_search"] = {"episodes_searched": len(claims), "mismatched_episodes": search_bad,
                       "pass": search_bad == 0}

    # 7 MeasureReport fidelity is part of 3; summarise explicitly
    mr = {k: v for k, v in latest.items() if k[0] == "MeasureReport"}
    mr_bad = [k[1] for k in mr if diff_paths(strip_server_meta(mr[k]), strip_server_meta(server.get(k, {})))]
    integ = [k[1] for k in mr if k[1].endswith("integrity-demo")]
    from pgo.conformance import reporting_contract_errors
    returned_defs = [r for (rt, _), r in server.items() if rt in ("Measure", "CodeSystem")]
    returned_reports = [server[k] for k in mr if k in server]
    has_contract = any(rt == "Measure" for rt, _ in latest)
    contract_errors = reporting_contract_errors(returned_reports, returned_defs) if has_contract else []
    chk["7_measurereport"] = {"reports": len(mr), "mismatched": mr_bad,
                              "contract_check_enabled": has_contract, "contract_errors": contract_errors,
                              "integrity_flagged_reports_persisted": [i for i in integ if i not in mr_bad],
                              "note": "Persistence of reports as stored; recalculation is check 8.",
                              "pass": not mr_bad and bool(integ) and not contract_errors}

    # 8 recalculation from server-retrieved resources
    chk["8_recalculation"] = recalc(c, out)

    # 9 negative tests (observed outcomes are recorded, not assumed)
    chk["9_negative_tests"] = negative_tests(c)

    rep["http_calls"] = c.calls
    core = ["1_server_identity", "2_persistence", "3_content_fidelity", "4_consent_history",
            "5_reference_integrity", "6_search", "7_measurereport", "8_recalculation", "9_negative_tests"]
    rep["verdict"] = "ALL CORE CHECKS PASSED" if all(chk[k]["pass"] for k in core) else \
        "SOME CHECKS FAILED: " + ", ".join(k for k in core if not chk[k]["pass"])
    finish(rep, a, out)
    sys.exit(0 if rep["verdict"] == "ALL CORE CHECKS PASSED" else 1)


def recalc(c, out):
    """Re-run the PDP/PEP pipeline on server-retrieved copies of EVERY resource it
    uses. Any resource that cannot be retrieved makes this check FAIL; local copies
    are never substituted."""
    from pgo import measure as M
    from pgo.cohort import build_world
    world = build_world()
    missing = []

    def fetch(path):
        st, s = c.get(path)
        if st != 200 or not isinstance(s, dict) or "resourceType" not in s:
            missing.append({"path": path, "status": st})
            return None
        return s

    n = 0
    for h, store in world.stores.items():
        for i, r in enumerate(store):
            store[i] = fetch(f"{r['resourceType']}/{r['id']}")
            n += 1
    for pid in list(world.p2_consents):
        r = world.p2_consents[pid]
        world.p2_consents[pid] = fetch(f"Consent/{r['id']}")
        n += 1
    for i, r in enumerate(world.claims):
        world.claims[i] = fetch(f"Encounter/{r['id']}")
        n += 1
    for pid, vs in world.hie_consents.items():
        world.hie_consents[pid] = [fetch(f"Consent/{v['id']}/_history/{v['meta']['versionId']}")
                                   for v in vs]
        n += len(vs)
    if missing:
        return {"resources_required": n, "missing": len(missing), "examples": missing[:20],
                "pass": False, "note": "not recalculated: required server resources unavailable"}
    ref_all = json.loads((out / "results" / "reference_run.json").read_text())
    keys = ["tier0", "K", "tier2_bounds", "tier2_s1", "integrity_flags", "tier2_point_withheld"]
    scenarios = {
        "clean (query-time)": ("query-time|patient-level-in-K=False", {}),
        "integrity demo: Part 2 holder on stale linkage key":
            ("integrity-demo|query-time|org-p2-stale-key", {"holder_keys": {"org-p2": b"stale-linkage-key-demo"}}),
    }
    results = {}
    for name, (refkey, kw) in scenarios.items():
        w = copy.deepcopy(world)
        servers, _ = M.build_servers(w, "query-time")
        run = M.run_tier0(w, servers)
        M.honest_broker(w, run, include_patient_level_in_K=False, **kw)
        est = M.estimates(run)
        got = json.loads(json.dumps({k: est.get(k) for k in keys}))
        want = json.loads(json.dumps({k: ref_all[refkey]["estimates"].get(k) for k in keys}))
        results[name] = {"server_based": got, "reference": want, "match": got == want}
    return {"resources_required": n, "retrieved_from_server": n, "missing": 0,
            "note": ("Recalculation re-runs the pipeline on clinical and consent resources RETRIEVED "
                     "FROM THE SERVER, for the clean case and for the integrity-failure demonstration. "
                     "Persistence of the integrity-flagged MeasureReport itself is checked separately "
                     "(checks 3 and 7)."),
            "scenarios": results, "pass": all(r["match"] for r in results.values())}


def negative_tests(c):
    tests = []

    def t(name, method, path, body=None, raw=None, expect="4xx"):
        st, b = c.req(method, path, body, raw)
        ok = st == 404 if expect == "404" else 400 <= st < 500
        tests.append({"test": name, "expected": expect, "observed_status": st,
                      "as_expected": ok, "detail": str(b)[:300]})
    t("reference to non-existent Patient", "PUT", "Encounter/neg-dangling",
      {"resourceType": "Encounter", "id": "neg-dangling", "status": "finished",
       "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"},
       "subject": {"reference": "Patient/does-not-exist-999"}})
    t("invalid required code (Encounter.status)", "PUT", "Encounter/neg-badcode",
      {"resourceType": "Encounter", "id": "neg-badcode", "status": "not-a-status",
       "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"}})
    t("malformed JSON", "POST", "Encounter", raw=b'{"resourceType": "Encounter", ')
    t("resource type does not match URL", "PUT", "Patient/neg-mismatch",
      {"resourceType": "Encounter", "id": "neg-mismatch", "status": "finished",
       "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"}})
    t("read of non-existent resource", "GET", "Consent/neg-not-there", expect="404")
    n_ok = sum(x["as_expected"] for x in tests)
    return {"tests": tests, "as_expected": n_ok, "total": len(tests), "pass": n_ok == len(tests),
            "note": "Recorded as observed; server behaviour on invalid writes depends on its configuration"}


def finish(rep, a, out):
    rep["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path = Path(a.report) if a.report else out / "results" / "fhir_server_roundtrip.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rep, indent=2, default=str))
    print("\nVERDICT:", rep["verdict"])
    for k, v in rep.get("checks", {}).items():
        print(f"  {k}: {'PASS' if v.get('pass') else 'FAIL'}")
    print("report:", path)


if __name__ == "__main__":
    main()
