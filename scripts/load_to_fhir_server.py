"""Load the generated synthetic resources into a FHIR R4 server as transaction
Bundles (PUT by id), e.g. a public sandbox such as https://hapi.fhir.org/baseR4.

The sandbox only stores the resources; consent enforcement in this framework is
done by the PDP/PEP in `pgo/`, not by the server. Public sandboxes are
world-readable and periodically purged: load synthetic data only.

Usage:
  python scripts/load_to_fhir_server.py --base https://hapi.fhir.org/baseR4 \
      [--out outputs] [--batch 200] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ORDER = ["organizations.ndjson", "patients.ndjson", "holders/org-hosp.ndjson",
         "holders/org-cmhc.ndjson", "holders/org-p2.ndjson", "holders/org-priv.ndjson",
         "consents_hie_registry_all_versions.ndjson", "provenance.ndjson"]


def read_resources(fhir_dir: Path):
    seen = {}
    for name in ORDER:
        for line in (fhir_dir / name).read_text().splitlines():
            r = json.loads(line)
            # consent versions: keep the latest per id (server assigns history)
            seen[(r["resourceType"], r["id"])] = r
    for p in sorted((fhir_dir / "measurereports").glob("*.json")) + \
            sorted((fhir_dir / "structuredefinitions").glob("*.json")) + \
            sorted((fhir_dir / "conformance").glob("*.json")):
        r = json.loads(p.read_text())
        seen[(r["resourceType"], r["id"])] = r
    out = []
    for r in seen.values():
        r = dict(r)
        # Servers own versionId; keep only security labels from meta.
        sec = r.pop("meta", {}).get("security")
        if sec:
            r["meta"] = {"security": sec}
        out.append(r)
    return out


def bundles(resources, size):
    for i in range(0, len(resources), size):
        yield {"resourceType": "Bundle", "type": "transaction", "entry": [
            {"fullUrl": f"{r['resourceType']}/{r['id']}", "resource": r,
             "request": {"method": "PUT", "url": f"{r['resourceType']}/{r['id']}"}}
            for r in resources[i:i + size]]}


def post(base, bundle):
    req = urllib.request.Request(base.rstrip("/"), data=json.dumps(bundle).encode(),
                                 headers={"Content-Type": "application/fhir+json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.status, json.loads(resp.read() or b"{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--batch", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    res = read_resources(Path(a.out) / "fhir")
    n = 0
    for b in bundles(res, a.batch):
        if a.dry_run:
            n += len(b["entry"])
            continue
        status, body = post(a.base, b)
        if status >= 300 or body.get("resourceType") == "OperationOutcome":
            print("server error", status, json.dumps(body)[:500])
            sys.exit(1)
        n += len(b["entry"])
        print(f"loaded {n}/{len(res)}")
    print(f"{'would load' if a.dry_run else 'loaded'} {n} resources")


if __name__ == "__main__":
    main()
