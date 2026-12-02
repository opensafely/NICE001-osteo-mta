"""Build a snapshot of potential controls for the 2024 hip fracture pilot.

Each row represents one potential control on the requested snapshot date.
The matcher uses sex and the age, GP practice and care-home status
recorded for that snapshot. After provisional matching, we recheck each
control on the fracture date of their matched case.

The six-month registration and hip fracture history flags in this extract
are for QA counts. Final eligibility is checked on the case's fracture date.
"""
from datetime import date
from ehrql import case, codelist_from_csv, create_dataset, get_parameter, when
from ehrql.tables.tpp import (
    addresses,
    apcs,
    clinical_events,
    patients,
    practice_registrations,
)

ANCHOR_DATE = get_parameter("anchor_date", default="2024-01-01")
anchor_date = date.fromisoformat(ANCHOR_DATE)
if anchor_date.day != 1 or anchor_date.month not in (1, 4, 7, 10):
    raise ValueError("The snapshot date must be the first day of a calendar quarter")

# Quarter starts are always on day 1, so six months earlier is also on day 1.
if anchor_date.month <= 6:
    lookback_year = anchor_date.year - 1
    lookback_month = anchor_date.month + 6
else:
    lookback_year = anchor_date.year
    lookback_month = anchor_date.month - 6

FRACTURE_WINDOW_START = date(lookback_year, lookback_month, 1).isoformat()

dataset = create_dataset()

hip_fracture_icd_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-icd10-md.csv",
    column="code",
)

hip_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-snomed-pm.csv",
    column="code",
)

registration_at_anchor = practice_registrations.for_patient_on(
    ANCHOR_DATE
)

address_at_anchor = addresses.for_patient_on(ANCHOR_DATE)

# The registration and fracture-history flags below describe the snapshot
# pool for QA. Neither flag is used to filter potential controls here.

has_6m_registration_at_anchor = (
    practice_registrations
    .spanning(FRACTURE_WINDOW_START, ANCHOR_DATE)
    .exists_for_patient()
)

hip_admissions_in_anchor_window = apcs.where(
    apcs.all_diagnoses.contains_any_of(hip_fracture_icd_codes)
    & apcs.admission_date.is_on_or_between(
        FRACTURE_WINDOW_START,
        ANCHOR_DATE,
    )
)

hip_gp_events_in_anchor_window = clinical_events.where(
    clinical_events.snomedct_code.is_in(
        hip_fracture_snomed_codes
    )
    & clinical_events.date.is_on_or_between(
        FRACTURE_WINDOW_START,
        ANCHOR_DATE,
    )
)

has_hip_fracture_in_anchor_window = (
    hip_admissions_in_anchor_window.exists_for_patient()
    | hip_gp_events_in_anchor_window.exists_for_patient()
)

age_at_anchor = patients.age_on(ANCHOR_DATE)

care_home_status_at_anchor = case(
    when(
        address_at_anchor.care_home_is_potential_match
    ).then("care_home"),
    otherwise="not_care_home",
)

# Require an active registration and address to construct the snapshot pool.
dataset.define_population(
    patients.exists_for_patient()
    # Include patients who may turn 18 before the case date. Exact age is checked
    # later using the inherited case index date.
    & (age_at_anchor >= 17)
    & patients.sex.is_not_null()
    & registration_at_anchor.exists_for_patient()
    & address_at_anchor.exists_for_patient()
)

dataset.age = age_at_anchor
dataset.sex = patients.sex
dataset.practice = registration_at_anchor.practice_pseudo_id
dataset.care_home = care_home_status_at_anchor
dataset.has_6m_registration_at_anchor = (
    has_6m_registration_at_anchor
)
dataset.no_hip_fracture_6m_anchor = (
    ~has_hip_fracture_in_anchor_window
)
