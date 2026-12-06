"""Policy Decision Point: delta(R, Cst, J) -> Permit | Deny.

Fully automated and deterministic. Inputs are the request context R, the consent
state Cst in force at the evaluation instant, and the versioned jurisdictional /
organizational rule set J. The PDP never sees the clinical payload beyond the
resource's security labels and dates.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import codes as C

POLICY_VERSION = "2026.1"


@dataclass(frozen=True)
class Request:            # R = (S, A, O, P, D, T)
    subject: str          # S  patient id
    actor: str            # A  requesting system/user id
    org: str              # O  requesting organization id
    purpose: str          # P  purpose of use (v3-ActReason)
    scope: str            # D  requested data scope (resource type)
    time: str             # T  ISO datetime of request


@dataclass(frozen=True)
class Decision:
    permit: bool
    rule: str                     # id of the rule in J that decided
    consent_ref: str | None       # Consent/<id>/_history/<v> relied on, if any
    policy: str = f"{C.POLICY_SET_URI}|{POLICY_VERSION}"


class PolicySetJ:
    """J: versioned rules, evaluated in fixed order (first match decides)."""

    def __init__(self, trusted_orgs: dict, evaluation_mode: str = "query-time",
                 trusted_actors: dict | None = None):
        assert evaluation_mode in ("query-time", "encounter-time")
        self.trusted = trusted_orgs          # org id -> org type ("pay", "prov", ...)
        # Optional toy allow-list. A match is a configured policy check, NOT
        # cryptographic authentication of the requesting system or person.
        self.trusted_actors = trusted_actors
        self.mode = evaluation_mode
        self.version = POLICY_VERSION


# v3 ActReason subsumption used here (terminology.hl7.org PurposeOfUse value set:
# HQUALIMP is a child of HOPERAT). Whether a given Part 2 TPO consent legally
# covers a health plan's quality measurement is a legal determination this code
# does not make; it is configurable via SUBSUMES.
SUBSUMES = {
    "TREAT": {"TREAT"},
    "HPAYMT": {"HPAYMT"},
    "HOPERAT": {"HOPERAT", "HQUALIMP"},
    "HQUALIMP": {"HQUALIMP"},
}


def _covers(listed: str, requested: str) -> bool:
    return requested in SUBSUMES.get(listed, {listed})


def _provision_permits(prov: dict, purpose: str) -> bool:
    """R4 semantics: within one provision, every listed purpose must apply to the
    operation; nested provisions are exceptions to the parent. A request with a
    single purpose is permitted if some nested permit provision lists only
    purposes that cover it (or the base itself is a matching permit)."""
    def matches(p):
        listed = [c["code"] for c in p.get("purpose", [])]
        return bool(listed) and all(_covers(x, purpose) for x in listed)
    if prov.get("type") == "permit" and matches(prov):
        return True
    return any(sub.get("type") == "permit" and matches(sub)
               for sub in prov.get("provision", []))


def _labels(resource):
    return {(l["system"], l["code"]) for l in resource.get("meta", {}).get("security", [])}


def _active_version(versions, instant: date):
    """Consent version in force at `instant`: latest version whose provision period
    covers the instant and whose status is active. Returns (consent, ref) or None."""
    if not versions:
        return None
    ids = {v["id"] for v in versions}
    vnums = [int(v["meta"]["versionId"]) for v in versions]
    if len(ids) != 1 or vnums != list(range(1, len(versions) + 1)):
        raise ValueError("indeterminate consent history")
    latest = versions[-1]
    per = latest["provision"].get("period", {})
    start = date.fromisoformat(per["start"]) if "start" in per else date.min
    end = date.fromisoformat(per["end"]) if "end" in per else date.max
    if latest["status"] == "active" and start <= instant <= end:
        return latest, f"Consent/{latest['id']}/_history/{latest['meta']['versionId']}"
    if latest["status"] == "inactive" and start <= instant < end and len(versions) > 1:
        # instant falls before the revocation took effect: prior version governs
        prior = versions[-2]
        return prior, f"Consent/{prior['id']}/_history/{prior['meta']['versionId']}"
    return None


def evaluate(R: Request, resource: dict, cst_hie: list | None, cst_p2: dict | None,
             J: PolicySetJ) -> Decision:
    """delta(R, Cst, J). `cst_hie`: version list of the patient's HIE consent;
    `cst_p2`: the patient's Part 2 TPO consent (if any)."""
    # Evaluation instant: when the request is made (query-time) or when the
    # clinical event happened (encounter-time). This is the dynamic-consent choice.
    try:
        if J.mode == "query-time":
            instant = date.fromisoformat(R.time[:10])
        else:
            instant = date.fromisoformat(resource.get("period", {}).get("start", R.time[:10])[:10])
    except (TypeError, ValueError, AttributeError):
        return Decision(False, "J0-invalid-evaluation-time", None)

    # J1 identity and trust
    if R.org not in J.trusted:
        return Decision(False, "J1-untrusted-requester", None)
    if not R.actor or (J.trusted_actors is not None and
                       R.actor not in J.trusted_actors.get(R.org, ())):
        return Decision(False, "J1-untrusted-actor", None)
    if R.scope != resource.get("resourceType"):
        return Decision(False, "J1-scope-mismatch", None)
    subj = resource.get("subject", {}).get("reference")
    if R.scope == "Encounter" and subj != f"Patient/{R.subject}":
        return Decision(False, "J1-subject-mismatch", None)

    # J2 patient-level HIE opt-out (fail closed if the version history is
    # inconsistent: duplicate or out-of-order versions, or mixed resources)
    try:
        act = _active_version(cst_hie, instant)
    except ValueError:
        return Decision(False, "J0-consent-state-indeterminate", None)
    if act and act[0]["provision"]["type"] == "deny":
        return Decision(False, "J2-hie-opt-out", act[1])

    labels = _labels(resource)
    is_part2 = (C.V3_ACTCODE, "42CFRPart2") in labels
    is_selfpay = (C.LOCAL_RESTRICTION, "hipaa-selfpay-restriction") in labels
    if (C.V3_CONFIDENTIALITY, "R") in labels and not (is_part2 or is_selfpay):
        # A generic restricted label is not permission to guess at the legal
        # basis of a disclosure. Require an explicit modeled restriction rule.
        return Decision(False, "J0-unresolved-restriction-label", None)
    # J3 42 CFR Part 2 records need a Part 2 consent covering the purpose
    if is_part2:
        valid = bool(cst_p2 and cst_p2.get("status") == "active" and
                     cst_p2.get("patient", {}).get("reference") == f"Patient/{R.subject}")
        if valid:
            try:
                per = cst_p2.get("provision", {}).get("period", {})
                starts = date.fromisoformat(per["start"]) if "start" in per else date.min
                ends = date.fromisoformat(per["end"]) if "end" in per else date.max
                valid = starts <= instant <= ends and _provision_permits(
                    cst_p2["provision"], R.purpose)
            except (ValueError, TypeError, KeyError):
                valid = False
        if not valid:
            return Decision(False, "J3-part2-no-covering-consent",
                            f"Consent/{cst_p2['id']}/_history/1" if cst_p2 else None)
        p2ref = f"Consent/{cst_p2['id']}/_history/1"
    else:
        p2ref = None

    # J4 HIPAA restriction on disclosure to a health plan (self-pay)
    if is_selfpay and \
            J.trusted[R.org] == "pay" and R.purpose in {C.PURPOSE_PAYMENT,
                                                       C.PURPOSE_OPERATIONS,
                                                       C.PURPOSE_QUALITY}:
        return Decision(False, "J4-hipaa-selfpay-restriction", None)

    # J5 purpose-of-use gate
    if R.purpose not in C.TPO:
        return Decision(False, "J5-purpose-not-permitted", None)
    return Decision(True, "J5-permit-tpo", p2ref)
