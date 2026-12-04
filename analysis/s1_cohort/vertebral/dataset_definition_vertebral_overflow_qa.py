"""Audit hospital candidate dates for patients whose vertebral history hit the cap."""

from ehrql import create_dataset
from ehrql.tables.tpp import apcs

from dataset_definition_vertebral import (
    MAX_CANDIDATE_DATES_PER_SOURCE,
    candidate_vertebral_admissions,
    dataset as selection_dataset,
    vertebral_fracture_icd_codes,
)


dataset = create_dataset()
dataset.define_population(
    selection_dataset.has_more_than_15_candidate_vertebral_hospital_dates
)

# Reuse the selection dates and flags so the diagnostic uses the same window,
# clinical history and eligibility logic as the production cohort.
for number in range(1, MAX_CANDIDATE_DATES_PER_SOURCE + 1):
    prefix = f"candidate_vertebral_hospital_{number}"
    date = getattr(selection_dataset, f"{prefix}_date")
    admissions_on_date = candidate_vertebral_admissions.where(
        apcs.admission_date == date
    )
    # Consider every qualifying spell on the date. A same-day spell with
    # M48.5 as the primary diagnosis takes precedence over additional coding.
    primary = admissions_on_date.where(
        apcs.primary_diagnosis.is_in(vertebral_fracture_icd_codes)
    ).exists_for_patient()
    unknown = admissions_on_date.where(
        apcs.primary_diagnosis.is_null()
    ).exists_for_patient()
    dataset.add_column(f"{prefix}_has_primary_vertebral_code", primary)
    dataset.add_column(f"{prefix}_unknown_diagnosis_position", unknown & ~primary)
    for suffix in ("passes_6m_rule", "is_eligible_index"):
        column = f"{prefix}_{suffix}"
        dataset.add_column(column, getattr(selection_dataset, column))
