"""Code systems, illustrative value-set subsets and reference constants.

Everything marked ILLUSTRATIVE is a small, hand-picked subset chosen to make the
reference implementation runnable. It is NOT the NCQA/CMS value set for FUH and
must not be used for production measure calculation.
"""

# --- HL7 code systems (canonical URLs) --------------------------------------
V3_ACTCODE = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
V3_CONFIDENTIALITY = "http://terminology.hl7.org/CodeSystem/v3-Confidentiality"
V3_ACTREASON = "http://terminology.hl7.org/CodeSystem/v3-ActReason"
V3_PARTICIPATION = "http://terminology.hl7.org/CodeSystem/v3-ParticipationType"
CONSENT_SCOPE = "http://terminology.hl7.org/CodeSystem/consentscope"
LOINC = "http://loinc.org"
ICD10CM = "http://hl7.org/fhir/sid/icd-10-cm"
CPT = "http://www.ama-assn.org/go/cpt"
ORG_TYPE = "http://terminology.hl7.org/CodeSystem/organization-type"
DICOM_DCM = "http://dicom.nema.org/resources/ontology/DCM"
RESTFUL_INTERACTION = "http://hl7.org/fhir/restful-interaction"
AUDIT_SOURCE_TYPE = "http://terminology.hl7.org/CodeSystem/security-source-type"
PROVENANCE_ACTIVITY = "http://terminology.hl7.org/CodeSystem/v3-DataOperation"
MEASURE_POPULATION = "http://terminology.hl7.org/CodeSystem/measure-population"
DISCHARGE_DISPOSITION = "http://terminology.hl7.org/CodeSystem/discharge-disposition"

# --- Project-local (example) systems and extension URLs ----------------------
BASE = "http://example.org/fhir/pgo"
LOCAL_RESTRICTION = f"{BASE}/CodeSystem/restriction-basis"   # illustrative
ASCERTAINMENT = f"{BASE}/CodeSystem/ascertainment-status"
EXT_OBSERVABILITY = f"{BASE}/StructureDefinition/policy-governed-observability"
EXT_ADJUSTED = f"{BASE}/StructureDefinition/policy-adjusted-score"
EXT_INTEGRITY = f"{BASE}/StructureDefinition/measure-integrity"   # v1.1.0
MEASURE_URL = f"{BASE}/Measure/FUH-AD-30-simplified"
POLICY_SET_URI = f"{BASE}/PolicySet/J"          # versioned as {POLICY_SET_URI}|{version}
EPISODE_ID_SYSTEM = f"{BASE}/episode-id"

# --- Purposes of use ----------------------------------------------------------
PURPOSE_QUALITY = "HQUALIMP"   # health quality improvement (child of HOPERAT)
PURPOSE_OPERATIONS = "HOPERAT"
PURPOSE_TREATMENT = "TREAT"
PURPOSE_PAYMENT = "HPAYMT"
TPO = {PURPOSE_TREATMENT, PURPOSE_PAYMENT, PURPOSE_OPERATIONS, PURPOSE_QUALITY}

# --- Security labels ----------------------------------------------------------
LABEL_RESTRICTED = {"system": V3_CONFIDENTIALITY, "code": "R", "display": "restricted"}
LABEL_PART2 = {"system": V3_ACTCODE, "code": "42CFRPart2",
               "display": "42 CFR Part2"}
# HIPAA 45 CFR 164.522(a)(1)(vi): restriction of disclosure to a health plan for
# items paid out of pocket in full. No dedicated HL7 code is assumed here;
# ILLUSTRATIVE local code — verify against current HL7 security-label vocabulary.
LABEL_SELFPAY = {"system": LOCAL_RESTRICTION, "code": "hipaa-selfpay-restriction",
                 "display": "HIPAA 164.522(a)(1)(vi) restriction to health plan"}

# --- ILLUSTRATIVE FUH value-set subsets ----------------------------------------
MENTAL_ILLNESS_DX = {        # principal diagnosis on index discharge
    "F20.9": "Schizophrenia, unspecified",
    "F31.9": "Bipolar disorder, unspecified",
    "F32.2": "Major depressive disorder, single episode, severe without psychotic features",
    "F33.2": "Major depressive disorder, recurrent severe without psychotic features",
    "F25.0": "Schizoaffective disorder, bipolar type",
}
MH_VISIT_CPT = {             # outpatient follow-up visit codes
    "90832": "Psychotherapy, 30 minutes",
    "90834": "Psychotherapy, 45 minutes",
    "90837": "Psychotherapy, 60 minutes",
    "99214": None,  # optional display omitted; code unchanged
}
NON_MH_DX = {"J06.9": "Acute upper respiratory infection, unspecified",
             "M54.50": "Low back pain, unspecified"}

FOLLOW_UP_WINDOW_DAYS = (1, 30)   # simplified: 1..30 days after discharge


def coding(system, code, display=None):
    c = {"system": system, "code": code}
    if display:
        c["display"] = display
    return c


def cc(system, code, display=None, text=None):
    out = {"coding": [coding(system, code, display)]}
    if text:
        out["text"] = text
    return out
