"""Synthetic FUH world: organizations, patients, index discharges, follow-up visits,
consents and security labels, distributed across data holders.

All parameters are ILLUSTRATIVE. They are chosen to exercise every observability
mechanism in the framework, not to estimate real-world prevalence.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import codes as C

# --------------------------------------------------------------------------- #
# Organizations                                                                #
# --------------------------------------------------------------------------- #
ORGS = {
    "org-hosp": dict(name="Riverside General Hospital (synthetic)", type="prov",
                     role="holder", connected=True),
    "org-cmhc": dict(name="Harbor Community Mental Health Center (synthetic)", type="prov",
                     role="holder", connected=True),
    "org-p2": dict(name="Northside Integrated Recovery Clinic, Part 2 program (synthetic)",
                   type="prov", role="holder", connected=True),
    "org-priv": dict(name="Lakeview Psychotherapy Group (synthetic, not exchange-connected)",
                     type="prov", role="holder", connected=False),
    "org-hie": dict(name="Granite Regional HIE (synthetic)", type="other",
                    role="hie-broker", connected=True),
    "org-meas": dict(name="Summit Health Plan, Value-Based Care Quality Office (synthetic)",
                     type="pay", role="measurer", connected=True),
}
HOLDERS = ["org-hosp", "org-cmhc", "org-p2", "org-priv"]


def organization_resources():
    return [{"resourceType": "Organization", "id": oid, "active": True, "name": o["name"],
             "type": [C.cc(C.ORG_TYPE, o["type"])]} for oid, o in ORGS.items()]
CONNECTED_HOLDERS = [h for h in HOLDERS if ORGS[h]["connected"]]


@dataclass
class WorldConfig:
    seed: int = 20261120
    n_episodes: int = 1413                 # New Hampshire FUH scale (illustrative anchor)
    p_followup: float = 0.55               # P(qualifying 30-day follow-up) among non-opt-out
    s_optout: float = 0.90                 # outcome ratio for patient-level opt-outs
    optout_share: float = 0.08             # patients with HIE opt-out
    optout_after_discharge_share: float = 0.25  # of opt-outs, consent dated after discharge
    optout_revoked_n: int = 5              # opt-outs later revoked (consent version 2)
    loc_probs: dict = field(default_factory=lambda: {
        "org-hosp": 0.10, "org-cmhc": 0.55, "org-p2": 0.20, "org-priv": 0.15})
    second_visit_prob: float = 0.15        # extra qualifying visit at another location
    part2_tpo_consent_share: float = 0.50  # Part 2 patients with a TPO consent on file
    selfpay_restriction_share: float = 0.06  # CMHC qualifying visits restricted from plan
    late_visit_prob: float = 0.15          # decoy: MH visit on day 31-45
    non_mh_visit_prob: float = 0.25        # decoy: non-MH visit inside window
    readmit_patient_share: float = 0.08    # patients with a second index discharge
    period_start: date = date(2026, 1, 1)
    last_discharge: date = date(2026, 12, 1)   # FUH: discharges Jan 1 - Dec 1
    query_time: str = "2027-02-15T09:00:00+00:00"


@dataclass
class Episode:
    episode_id: str
    patient_id: str
    discharge: date
    dx: str
    met_true: bool
    visits: list = field(default_factory=list)   # (org, day_offset, kind, labels)
    optout: bool = False


@dataclass
class World:
    cfg: WorldConfig
    patients: dict
    episodes: list
    stores: dict          # holder org id -> list[FHIR resource dict]
    claims: list          # measurer's own claims-derived index Encounters (denominator)
    hie_consents: dict    # patient id -> list of Consent versions (latest last)
    p2_consents: dict     # patient id -> Consent (stored at Part 2 program)
    provenance: list


def _rand_date(rng, start, end):
    return start + timedelta(days=rng.randrange((end - start).days + 1))


def _encounter(eid, pid, org, cls, start, end, type_code, type_sys, type_disp, dx,
               labels=(), discharge=False):
    enc = {
        "resourceType": "Encounter",
        "id": eid,
        "meta": {"versionId": "1"},
        "status": "finished",
        "class": C.coding(C.V3_ACTCODE, cls, {"IMP": "inpatient encounter",
                                              "AMB": "ambulatory"}[cls]),
        "type": [C.cc(type_sys, type_code, type_disp)],
        "subject": {"reference": f"Patient/{pid}"},
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "reasonCode": [C.cc(C.ICD10CM, dx, {**C.MENTAL_ILLNESS_DX, **C.NON_MH_DX}[dx])],
        "serviceProvider": {"reference": f"Organization/{org}"},
    }
    if labels:
        enc["meta"]["security"] = [dict(l) for l in labels]
    if discharge:
        enc["hospitalization"] = {"dischargeDisposition": C.cc(
            C.DISCHARGE_DISPOSITION, "home", "Home")}
    return enc


def _hie_optout_consent(pid, version, start, status="active"):
    return {
        "resourceType": "Consent",
        "id": f"optout-{pid}",
        "meta": {"versionId": str(version)},
        "status": status,
        "scope": C.cc(C.CONSENT_SCOPE, "patient-privacy", "Privacy Consent"),
        "category": [C.cc(C.LOINC, "59284-0", "Patient Consent")],
        "patient": {"reference": f"Patient/{pid}"},
        "dateTime": f"{start.isoformat()}T12:00:00+00:00",
        "organization": [{"reference": "Organization/org-hie"}],
        "policyRule": C.cc(C.V3_ACTCODE, "OPTOUT", "opt-out"),
        "provision": {
            "type": "deny",
            "period": {"start": start.isoformat()},
            "actor": [{"role": C.cc(C.V3_PARTICIPATION, "IRCP", "information recipient"),
                       "reference": {"reference": "Organization/org-hie",
                                     "display": "Any recipient via the HIE"}}],
        },
    }


def _part2_tpo_consent(pid, start):
    return {
        "resourceType": "Consent",
        "id": f"p2tpo-{pid}",
        "meta": {"versionId": "1"},
        "status": "active",
        "scope": C.cc(C.CONSENT_SCOPE, "patient-privacy", "Privacy Consent"),
        "category": [C.cc(C.LOINC, "59284-0", "Patient Consent")],
        "patient": {"reference": f"Patient/{pid}"},
        "dateTime": f"{start.isoformat()}T12:00:00+00:00",
        "organization": [{"reference": "Organization/org-p2"}],
        "policyRule": C.cc(C.V3_ACTCODE, "42CFRPart2", "42 CFR Part2"),
        # R4: multiple purposes in ONE provision must ALL apply to the operation.
        # A TPO consent (any of T, P, O) is therefore a base deny over Part 2
        # data with one nested permit per purpose.
        "provision": {
            "type": "deny",
            "period": {"start": start.isoformat()},
            "securityLabel": [dict(C.LABEL_PART2)],
            "provision": [{"type": "permit",
                           "purpose": [C.coding(C.V3_ACTREASON, p)]}
                          for p in ["TREAT", "HPAYMT", "HOPERAT"]],
        },
    }


def _provenance(target_ref, version, when, activity, agent_org):
    return {
        "resourceType": "Provenance",
        "id": f"prov-{target_ref.replace('/', '-')}-v{version}",
        "target": [{"reference": f"{target_ref}/_history/{version}"}],
        "recorded": f"{when.isoformat()}T12:00:00+00:00",
        "activity": C.cc(C.PROVENANCE_ACTIVITY, activity),
        "agent": [{"who": {"reference": f"Organization/{agent_org}"}}],
    }


def build_world(cfg: WorldConfig | None = None) -> World:
    cfg = cfg or WorldConfig()
    rng = random.Random(cfg.seed)
    stores = {h: [] for h in HOLDERS}
    patients, episodes, claims, provenance = {}, [], [], []
    hie_consents, p2_consents = {}, {}

    # Patients: most have one index discharge; some have two.
    n_patients_two = int(round(cfg.n_episodes * cfg.readmit_patient_share / (1 + cfg.readmit_patient_share)))
    n_patients = cfg.n_episodes - n_patients_two
    pids = [f"pt{i:05d}" for i in range(n_patients)]
    two = set(rng.sample(pids, n_patients_two))
    optout = set(rng.sample(pids, int(round(cfg.optout_share * n_patients))))

    for pid in pids:
        patients[pid] = {
            "resourceType": "Patient", "id": pid,
            "identifier": [{"system": f"{C.BASE}/mrn", "value": pid.upper()}],
            "name": [{"family": "Synthetic", "given": [pid]}],
            "gender": rng.choice(["female", "male"]),
            "birthDate": _rand_date(rng, date(1950, 1, 1), date(2006, 1, 1)).isoformat(),
        }
        for h in HOLDERS:
            stores[h].append(patients[pid])

    ep_counter = 0
    for pid in pids:
        n_eps = 2 if pid in two else 1
        for _ in range(n_eps):
            ep_counter += 1
            eid = f"ep{ep_counter:05d}"
            dis = _rand_date(rng, cfg.period_start + timedelta(days=3), cfg.last_discharge)
            adm = dis - timedelta(days=rng.randint(3, 14))
            dx = rng.choice(list(C.MENTAL_ILLNESS_DX))
            p = cfg.p_followup * (cfg.s_optout if pid in optout else 1.0)
            met = rng.random() < p
            ep = Episode(eid, pid, dis, dx, met, optout=pid in optout)

            idx = _encounter(f"{eid}-index", pid, "org-hosp", "IMP", adm, dis,
                             "32485007", "http://snomed.info/sct", "Hospital admission",
                             dx, discharge=True)
            idx["identifier"] = [{"system": C.EPISODE_ID_SYSTEM, "value": eid}]
            stores["org-hosp"].append(idx)
            claim = dict(idx, id=f"{eid}-claim", meta={"versionId": "1",
                         "source": f"{C.BASE}/claims"})
            claims.append(claim)

            def add_visit(org, day, cpt, vdx, kind):
                labels = []
                if org == "org-p2":
                    labels = [C.LABEL_RESTRICTED, C.LABEL_PART2]
                elif org == "org-cmhc" and kind == "qualifying" and \
                        rng.random() < cfg.selfpay_restriction_share:
                    labels = [C.LABEL_RESTRICTED, C.LABEL_SELFPAY]
                vid = f"{eid}-v{len(ep.visits) + 1}"
                d = dis + timedelta(days=day)
                stores[org].append(_encounter(
                    vid, pid, org, "AMB", d, d, cpt, C.CPT, C.MH_VISIT_CPT.get(cpt, cpt),
                    vdx, labels=labels))
                ep.visits.append((org, day, kind, tuple(l["code"] for l in labels), vid))

            if met:
                locs = list(cfg.loc_probs)
                org = rng.choices(locs, weights=[cfg.loc_probs[l] for l in locs])[0]
                add_visit(org, rng.randint(*C.FOLLOW_UP_WINDOW_DAYS),
                          rng.choice(["90832", "90834", "90837", "99214"]), dx, "qualifying")
                if rng.random() < cfg.second_visit_prob:
                    org2 = rng.choice([l for l in locs if l != org])
                    add_visit(org2, rng.randint(*C.FOLLOW_UP_WINDOW_DAYS), "90834", dx,
                              "qualifying")
            else:
                if rng.random() < cfg.late_visit_prob:
                    add_visit(rng.choice(["org-cmhc", "org-hosp"]), rng.randint(31, 45),
                              "90834", dx, "late")
            if rng.random() < cfg.non_mh_visit_prob:
                add_visit("org-hosp", rng.randint(*C.FOLLOW_UP_WINDOW_DAYS), "99214",
                          rng.choice(list(C.NON_MH_DX)), "non-mh")
            episodes.append(ep)

    # Part 2 TPO consents for a share of patients seen at the Part 2 program.
    p2_patients = sorted({e.patient_id for e in episodes
                          if any(v[0] == "org-p2" for v in e.visits)})
    for pid in rng.sample(p2_patients, int(round(cfg.part2_tpo_consent_share * len(p2_patients)))):
        c = _part2_tpo_consent(pid, cfg.period_start - timedelta(days=30))
        p2_consents[pid] = c
        stores["org-p2"].append(c)
        provenance.append(_provenance(f"Consent/{c['id']}", 1, cfg.period_start -
                                      timedelta(days=30), "CREATE", "org-p2"))

    # HIE opt-out consents. Some dated after the patient's first discharge
    # (mid-period opt-out); a few later revoked (version 2, inactive).
    first_dis = {}
    for e in episodes:
        first_dis[e.patient_id] = min(first_dis.get(e.patient_id, e.discharge), e.discharge)
    optout_sorted = sorted(optout)
    after = set(rng.sample(optout_sorted, int(round(cfg.optout_after_discharge_share * len(optout)))))
    revoked = set(rng.sample(optout_sorted, cfg.optout_revoked_n))
    for pid in optout_sorted:
        if pid in after:
            start = first_dis[pid] + timedelta(days=rng.randint(40, 60))
        else:
            start = cfg.period_start - timedelta(days=rng.randint(10, 400))
        v1 = _hie_optout_consent(pid, 1, start)
        versions = [v1]
        provenance.append(_provenance(f"Consent/{v1['id']}", 1, start, "CREATE", "org-hie"))
        if pid in revoked:
            rev_date = date(2027, 1, 20)
            v2 = _hie_optout_consent(pid, 2, start, status="inactive")
            v2["provision"]["period"]["end"] = rev_date.isoformat()
            versions.append(v2)
            provenance.append(_provenance(f"Consent/{v1['id']}", 2, rev_date, "UPDATE",
                                          "org-hie"))
        hie_consents[pid] = versions

    return World(cfg, patients, episodes, stores, claims, hie_consents, p2_consents,
                 provenance)
