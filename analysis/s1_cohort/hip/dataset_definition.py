"""Extract candidate hip fracture dates for index-event selection.

Each output row represents one patient with a coded hospital hip fracture
admission in the study period, outside the excluded COVID periods. The
extract records up to 15 distinct admission dates and checks eligibility
at each date. A separate script picks one eligible date per patient.
"""

from ehrql import case, create_dataset, codelist_from_csv, months, when

from ehrql.tables.tpp import (
    addresses,
    apcs,
    clinical_events,
    patients,
    practice_registrations,
)

MIN_CASE_AGE = 50
MAX_CASE_AGE = 99

dataset = create_dataset()

hip_fracture_icd_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-icd10-md.csv",
    column="code",
)

hip_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/hip-fracture-incident-snomed-pm.csv",
    column="code",
)

vertebral_fracture_icd_codes = codelist_from_csv(
    "local_codelists/vertebral-fracture-incident-icd10-xi.csv",
    column="code",
)

vertebral_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/vertebral-fracture-incident-snomed-pm.csv",
    column="code",
)

wrist_fracture_icd_codes = codelist_from_csv(
    "local_codelists/wrist-fracture-incident-icd10-xi.csv",
    column="code",
)

wrist_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/wrist-fracture-incident-snomed-xi.csv",
    column="code",
)

prox_humerus_fracture_icd_codes = codelist_from_csv(
    "local_codelists/prox-humerus-fracture-incident-icd10-xi.csv",
    column="code",
)

prox_humerus_fracture_snomed_codes = codelist_from_csv(
    "local_codelists/prox-humerus-fracture-incident-snomed-xi.csv",
    column="code",
)

hip_admissions = apcs.where(
    apcs.all_diagnoses.contains_any_of(hip_fracture_icd_codes)
)

# The study dates and COVID exclusions apply to index candidates.
# Earlier hip fractures can still count towards the lookback.

# Apply the case age cutoff before counting or enumerating candidate dates.
candidate_hip_admissions = hip_admissions.where(
    apcs.admission_date.is_on_or_between("2019-03-01", "2026-01-31")
    & (patients.age_on(apcs.admission_date) >= MIN_CASE_AGE)
    & (patients.age_on(apcs.admission_date) <= MAX_CASE_AGE)
    & patients.sex.is_in(["male", "female"])
    & ~apcs.admission_date.is_on_or_between("2020-03-23", "2020-05-30")
    & ~apcs.admission_date.is_on_or_between("2020-09-07", "2021-04-24")
    & ~apcs.admission_date.is_on_or_between("2021-05-28", "2021-12-14")
)

hip_gp_events = clinical_events.where(
    clinical_events.snomedct_code.is_in(hip_fracture_snomed_codes)
)

dataset.define_population(candidate_hip_admissions.exists_for_patient())

dataset.sex = patients.sex

MAX_CANDIDATE_DATES = 15

remaining_candidate_hip_admissions = candidate_hip_admissions

for candidate_number in range(1, MAX_CANDIDATE_DATES + 1):
    candidate_admission = (
        remaining_candidate_hip_admissions
        .sort_by(apcs.admission_date)
        .first_for_patient()
    )

    candidate_date = candidate_admission.admission_date

    registration_at_candidate_date = (
        practice_registrations.for_patient_on(candidate_date)
    )

    address_at_candidate_date = addresses.for_patient_on(
        candidate_date
    )

    care_home_status_at_candidate_date = case(
        when(
            address_at_candidate_date.exists_for_patient()
            & address_at_candidate_date.care_home_is_potential_match
        ).then("care_home"),
        when(
            address_at_candidate_date.exists_for_patient()
        ).then("not_care_home"),
    )

    # Check hospital and GP records from exactly six months before the candidate date up to,
    # but excluding, the candidate date itself.

    prior_hip_admissions_6m_for_candidate = hip_admissions.where(
        apcs.admission_date.is_on_or_after(
            candidate_date - months(6)
        )
        & apcs.admission_date.is_before(candidate_date)
    )

    prior_hip_gp_events_6m_for_candidate = hip_gp_events.where(
        clinical_events.date.is_on_or_after(
            candidate_date - months(6)
        )
        & clinical_events.date.is_before(candidate_date)
    )

    has_prior_hip_fracture_6m_for_candidate = (
        prior_hip_admissions_6m_for_candidate.exists_for_patient()
        | prior_hip_gp_events_6m_for_candidate.exists_for_patient()
    )

    passes_6m_rule = (
        candidate_date.is_not_null()
        & ~has_prior_hip_fracture_6m_for_candidate
    )     
    
    age_at_candidate_date = patients.age_on(candidate_date)

    age_eligible = (
        candidate_date.is_not_null()
        & (age_at_candidate_date >= MIN_CASE_AGE)
        & (age_at_candidate_date <= MAX_CASE_AGE)
    )

    # The GP registration active on the candidate date
    # must have started at least six calendar months earlier.

    has_6m_registration = (
        registration_at_candidate_date.exists_for_patient()
    & registration_at_candidate_date.start_date.is_on_or_before(
        candidate_date - months(6)
        )
    )

    is_eligible_index = (
        passes_6m_rule
        & age_eligible
        & has_6m_registration
    )

    dataset.add_column(
        f"candidate_hip_date_{candidate_number}",
        candidate_date,
    )

    dataset.add_column(
        f"candidate_hip_prior_hospital_count_6m_{candidate_number}",
        prior_hip_admissions_6m_for_candidate.count_for_patient(),
    )

    dataset.add_column(
        f"candidate_hip_prior_gp_count_6m_{candidate_number}",
        prior_hip_gp_events_6m_for_candidate.count_for_patient(),
    )

    dataset.add_column(
        f"candidate_hip_has_prior_fracture_6m_{candidate_number}",
        has_prior_hip_fracture_6m_for_candidate,
    )

    dataset.add_column(
        f"candidate_hip_passes_6m_rule_{candidate_number}",
        passes_6m_rule,
    )

    dataset.add_column(
        f"candidate_hip_age_{candidate_number}",
        age_at_candidate_date,
    )

    dataset.add_column(
        f"candidate_hip_practice_{candidate_number}",
        registration_at_candidate_date.practice_pseudo_id,
    )

    # Measure time at the same practice registration used for eligibility.
    dataset.add_column(
        f"candidate_hip_registration_days_{candidate_number}",
        (candidate_date - registration_at_candidate_date.start_date).days,
    )

    dataset.add_column(
        f"candidate_hip_care_home_{candidate_number}",
        care_home_status_at_candidate_date,
    )

    dataset.add_column(
        f"candidate_hip_age_eligible_{candidate_number}",
        age_eligible,
    )

    dataset.add_column(
        f"candidate_hip_has_6m_registration_{candidate_number}",
        has_6m_registration,
    )

    dataset.add_column(
        f"candidate_hip_is_eligible_index_{candidate_number}",
        is_eligible_index,
    )

    # Move to the next distinct admission date.
    # Multiple admissions on the same day count as one candidate date.

    remaining_candidate_hip_admissions = (
        remaining_candidate_hip_admissions.where(
            apcs.admission_date.is_after(candidate_date)
        )
    )
    
dataset.add_column(
    f"has_more_than_{MAX_CANDIDATE_DATES}_candidate_hip_dates",
    remaining_candidate_hip_admissions.exists_for_patient(),
)

# Count admission records, including multiple records on the same date.
# The 15-date limit above counts distinct dates.

dataset.number_of_candidate_hip_admission_records = (
    candidate_hip_admissions.count_for_patient()
)

dataset.number_of_hip_gp_events = hip_gp_events.count_for_patient()




