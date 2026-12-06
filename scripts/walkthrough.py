"""Generate walkthrough.md from the actual reference run: one worked case per
observability mechanism, showing the resources, the PDP decision recorded in the
holder's AuditEvent, and what the measure engine saw."""
from __future__ import annotations

import json


def _find_audit(run, holder, vid):
    srv = run.servers.get(holder)
    if not srv:
        return None, None
    ref = f"Encounter/{vid}/_history/1"
    for ae in srv.audit:
        for ent in ae["entity"]:
            if ent.get("what", {}).get("reference") == ref:
                return ae, ent
    return None, None


def _short(obj):
    return "```json\n" + json.dumps(obj, indent=2) + "\n```"


def _trim_audit(ae, ent):
    keep = {k: ae[k] for k in ("resourceType", "id", "type", "action", "recorded", "outcome",
                               "outcomeDesc", "purposeOfEvent", "agent", "source")}
    keep["entity"] = [e for e in ae["entity"]
                      if e is ent or e.get("type", {}).get("code") in ("2", "Consent")]
    return keep


def _pick(world, pred):
    for e in world.episodes:
        if pred(e):
            return e
    return None


def write_walkthrough(world, runs, path):
    q = runs["query-time|patient-level-in-K=False"]
    enc = runs["encounter-time|patient-level-in-K=False"]
    store = {r["id"]: r for h, rs in world.stores.items() for r in rs
             if r["resourceType"] == "Encounter"}
    hie, p2 = world.hie_consents, world.p2_consents
    revoked = {p for p, vs in hie.items() if len(vs) > 1}
    after = {p for p, vs in hie.items()
             if vs[0]["provision"]["period"]["start"] > world.cfg.period_start.isoformat()}

    def qual(e):
        return [v for v in e.visits if v[2] == "qualifying"]

    cases = [
        ("A. Visible follow-up (no restriction)",
         lambda e: e.met_true and e.patient_id not in hie and len(qual(e)) == 1 and
         qual(e)[0][0] == "org-cmhc" and not qual(e)[0][3]),
        ("B. Part 2 record, no covering consent: withheld (record-level)",
         lambda e: e.met_true and e.patient_id not in hie and len(qual(e)) == 1 and
         qual(e)[0][0] == "org-p2" and e.patient_id not in p2),
        ("C. Part 2 record with a TPO consent on file: permitted",
         lambda e: e.met_true and e.patient_id not in hie and len(qual(e)) == 1 and
         qual(e)[0][0] == "org-p2" and e.patient_id in p2),
        ("D. HIPAA self-pay restriction to the health plan: withheld (record-level)",
         lambda e: e.met_true and e.patient_id not in hie and len(qual(e)) == 1 and
         "hipaa-selfpay-restriction" in qual(e)[0][3]),
        ("E. Patient-level HIE opt-out: withheld",
         lambda e: e.met_true and e.patient_id in hie and e.patient_id not in after and
         e.patient_id not in revoked and len(qual(e)) == 1 and
         qual(e)[0][0] == "org-cmhc" and not qual(e)[0][3]),
        ("F. Opt-out dated after the follow-up visit (dynamic consent)",
         lambda e: e.met_true and e.patient_id in after and e.patient_id not in revoked and
         len(qual(e)) == 1 and qual(e)[0][0] == "org-cmhc" and not qual(e)[0][3]),
        ("G. Opt-out later revoked (consent version 2)",
         lambda e: e.met_true and e.patient_id in revoked and e.patient_id not in after and
         any(v[0] in ("org-cmhc", "org-hosp") and not v[3] for v in qual(e))),
        ("H. Follow-up only at a non-connected practice (technical, not policy)",
         lambda e: e.met_true and e.patient_id not in hie and len(qual(e)) == 1 and
         qual(e)[0][0] == "org-priv"),
    ]

    md = ["# Step-by-step walkthrough: FUH-AD 30-day on synthetic FHIR R4 data", "",
          "Generated from the reference run. Every resource and decision below is the "
          "actual output of the code, not a hand-written example.", "",
          "**Actors.** Measurer: Summit Health Plan VBC Quality Office (`org-meas`), "
          "computing a digital measure from clinical data exchanged through the HIE. "
          "Holders: Riverside General Hospital, Harbor CMHC, Northside Integrated "
          "Recovery Clinic (a 42 CFR Part 2 program), and Lakeview Psychotherapy Group "
          "(not exchange-connected). Honest broker: Granite Regional HIE.", "",
          "**Request context.** For every index discharge the measure engine issues, at "
          f"each connected holder, `Encounter?patient=<id>&class=AMB&date=ge<d+1>&date=le<d+30>` "
          f"with purpose of use `HQUALIMP` at {world.cfg.query_time}. The holder's PEP "
          "sends each candidate resource to the PDP and, in the default silent mode, "
          "omits denied resources from the searchset.", ""]

    for title, pred in cases:
        e = _pick(world, pred)
        md += [f"## {title}", ""]
        if not e:
            md += ["_No episode of this type in this seed._", ""]
            continue
        v = qual(e)[0] if title[0] != "G" else next(
            x for x in qual(e) if x[0] in ("org-cmhc", "org-hosp") and not x[3])
        holder, vid = v[0], v[4]
        md += [f"Episode `{e.episode_id}`, patient `{e.patient_id}`, discharged "
               f"{e.discharge.isoformat()}; qualifying visit `{vid}` at `{holder}` "
               f"on day {v[1]}.", "", "Follow-up Encounter at the holder:", "",
               _short(store[vid])]
        if e.patient_id in hie:
            md += ["", "HIE consent registry (all versions):", ""]
            md += [_short(c) for c in hie[e.patient_id]]
        if holder == "org-p2" and e.patient_id in p2:
            md += ["", "Part 2 consent at the program:", "", _short(p2[e.patient_id])]
        for label, run in (("query-time", q), ("encounter-time", enc)):
            if label == "encounter-time" and title[0] not in "FG":
                continue
            ae, ent = _find_audit(run, holder, vid)
            seen = run.observed_met[e.episode_id]
            md += ["", f"**Evaluation mode: {label}.**"]
            if ae is None:
                md += ["", "No AuditEvent: the holder is not exchange-connected, so no "
                       "request reached it. The measure engine counts this episode as "
                       f"not met (observed_met = {seen}); the broker cannot see it either.",
                       ""]
                continue
            dec = next(d["valueString"] for d in ent["detail"] if d["type"] == "pdp-decision")
            md += [f"PDP decision: `{dec}`. Measure engine observed numerator event: "
                   f"`{seen}`.", "", "Holder's AuditEvent (trimmed to this resource):", "",
                   _short(_trim_audit(ae, ent))]
        md.append("")

    br = q.holder_responses[1]
    md += ["## Honest-broker exchange", "",
           "The measurer sends the broker its episode list with observed flags. Each "
           "connected holder evaluates the numerator locally for episodes the measurer "
           "could not close and returns keyed tokens (HMAC-SHA256 of the episode id under "
           "ONE key issued by the broker to all holders for this measurement cycle, so the "
           "same episode yields the same token at every holder) plus the PDP rule that "
           "withheld the event. Excerpt of "
           f"one holder's response (`{br['id']}`, first two tokens):", "",
           _short(dict(br, parameter=br["parameter"][:4])), "",
           "The broker unions tokens across holders (an episode withheld at two holders "
           "counts once), excludes patient-level opt-outs by default, applies small-cell "
           "suppression (1-10), and releases counts only:", "",
           _short({k: v for k, v in q.broker_response.items() if not k.startswith("_")}),
           ""]
    md += ["## Why silent denial produces Regime B", "",
           "In silent mode the searchset for case B is identical to the searchset for an "
           "episode with no follow-up at all (`total: 0`). The measure engine cannot "
           "distinguish withheld from absent, so it books a non-event against a fixed "
           "denominator. Explicit mode would add an OperationOutcome saying a resource was "
           "withheld, which itself discloses that a Part 2 or restricted record exists. "
           "The broker counts are the minimal disclosure that removes the bias without "
           "revealing which patients have restricted records.", ""]
    path.write_text("\n".join(md))
