"""Recheck provisional hip controls on the date of their matched case's fracture.

The input has one row per provisional control, with the matched set ID
and the case's fracture date. We use that date to measure the control's
age, GP practice, registration duration and care-home status, and to check
for recent hip fractures.

The output keeps one row per provisional control. The finalisation script
uses these values and flags to decide which controls stay matched.
"""

import datetime

from ehrql import (
    case,
    codelist_from_csv,
    create_dataset,
    months,
    table_from_file,
    get_parameter,
    when,
)
from ehrql.tables.tpp import (
    addresses,
    apcs,
    clinical_events,
    patients,
    practice_registrations,
)


MATCHED_CONTROLS_FILE = get_parameter(
    "matched_controls_file",
    default="output/hip_matched_controls_for_ehrql_2024.csv.gz",
)

matched_controls = table_from_file(
    MATCHED_CONTROLS_FILE,
    columns={
        "index_date": datetime.date,
        "set_id": int,
    },
)

hip_fracture_icd_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-icd10-md.csv",
    column="code",
)

hip_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-snomed-pm.csv",
    column="code",
)

index_date = matched_controls.index_date

# Use the GP registration active on the case's fracture date.
# The six-month rule and the registration-duration QA use that same record.

registration_at_index = practice_registrations.for_patient_on(
    index_date
)

address_at_index = addresses.for_patient_on(index_date)

# A missing address leaves care-home status unset for the final check.
care_home_status_at_index = case(
    when(
        address_at_index.exists_for_patient()
        & address_at_index.care_home_is_potential_match
    ).then("care_home"),
    when(
        address_at_index.exists_for_patient()
    ).then("not_care_home"),
)

has_6m_registration_at_index = (
     registration_at_index.exists_for_patient()
    & registration_at_index.start_date.is_on_or_before(
        index_date - months(6)
    )
)

# For controls, a hip fracture in either hospital or GP records fails the
# history check. The window includes the fracture date inherited from the
# case and the date exactly six calendar months before it.

hip_admissions_in_6m_window = apcs.where(
    apcs.all_diagnoses.contains_any_of(hip_fracture_icd_codes)
    & apcs.admission_date.is_on_or_between(
        index_date - months(6),
        index_date,
    )
)

hip_gp_events_in_6m_window = clinical_events.where(
    clinical_events.snomedct_code.is_in(
        hip_fracture_snomed_codes
    )
    & clinical_events.date.is_on_or_between(
        index_date - months(6),
        index_date,
    )
)

has_hip_fracture_in_6m_window = (
    hip_admissions_in_6m_window.exists_for_patient()
    | hip_gp_events_in_6m_window.exists_for_patient()
)

dataset = create_dataset()

dataset.define_population(
    matched_controls.exists_for_patient()
)

dataset.set_id = matched_controls.set_id
dataset.index_date = index_date
dataset.age_at_index = patients.age_on(index_date)
dataset.sex_at_index = patients.sex
dataset.practice_at_index = (
    registration_at_index.practice_pseudo_id
)
dataset.care_home_at_index = care_home_status_at_index
dataset.has_6m_registration_at_index = (
    has_6m_registration_at_index
)
# Measure time at the current practice on the inherited index date.
dataset.registration_days_at_index = (
    index_date - registration_at_index.start_date
).days
dataset.no_hip_fracture_6m_index = (
    ~has_hip_fracture_in_6m_window
)
