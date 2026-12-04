"""Fracture-history rules used by the control snapshot and exact-date recheck."""

from ehrql import codelist_from_csv
from ehrql.tables.tpp import apcs, clinical_events


# These are the incident-fracture codelists used by the case extracts.
FRACTURE_CODELISTS = {
    "hip": ("hip-fracture-incident-icd10-md.csv", "hip-fracture-incident-snomed-pm.csv"),
    "wrist": ("wrist-fracture-incident-icd10-xi.csv", "wrist-fracture-incident-snomed-xi.csv"),
    "vertebral": (
        "vertebral-fracture-incident-icd10-xi.csv",
        "vertebral-fracture-incident-snomed-pm.csv",
    ),
    "prox_humerus": (
        "prox-humerus-fracture-incident-icd10-xi.csv",
        "prox-humerus-fracture-incident-snomed-xi.csv",
    ),
}


def no_fracture_in_window(fracture_type, start_date, end_date):
    icd_file, snomed_file = FRACTURE_CODELISTS[fracture_type]
    icd_codes = codelist_from_csv(f"local_codelists/{icd_file}", column="code")
    snomed_codes = codelist_from_csv(f"local_codelists/{snomed_file}", column="code")
    admissions = apcs.where(
        apcs.all_diagnoses.contains_any_of(icd_codes)
        & apcs.admission_date.is_on_or_between(start_date, end_date)
    )
    gp_events = clinical_events.where(
        clinical_events.snomedct_code.is_in(snomed_codes)
        & clinical_events.date.is_on_or_between(start_date, end_date)
    )
    return ~(admissions.exists_for_patient() | gp_events.exists_for_patient())
