# IN DEVELOPMENT

# Run once for each fracture cohort and role, using its matched input file.

from pathlib import Path

import datetime

from ehrql import (
    case,
    create_dataset,
    months,
    years,
    days,
    table_from_file,
    when,
    maximum_of,
    minimum_of,
    weeks,
    get_parameter,
)

from ehrql.tables.tpp import (
    addresses,
    apcs,
    clinical_events,
    patients,
    practice_registrations,
    ethnicity_from_sus,
    medications,
    ons_deaths,
)

# Import codelists loaded in analysis/s3_baseline_variables/baseline_var_outcomes_codelists.py
from baseline_var_outcomes_codelists import (
    ethnicity_snomed,
    bmi_snomed,
    corticosteroid_dmd,
    rheum_snomed,
    sle_snomed,
    hip_fracture_icd,
    hip_fracture_snomed,
    vertebral_fracture_icd,
    vertebral_fracture_snomed,
    wrist_fracture_icd,
    wrist_fracture_snomed,
    prox_humerus_fracture_icd,
    prox_humerus_fracture_snomed,
    osteoporosis_medicines_dmd,
    fh_parental_hip_fracture_osteoporosis_snomed,
    alcohol_snomed_class,
    alcohol_snomed_unit,
    smoking_snomed_class,
    efi_activity_limitation_snomed,
    efi_anaemia_haematinic_snomed,
    efi_arthritis_snomed,
    efi_af_snomed,
    efi_cerebrovascular_disease_snomed,
    efi_ckd_snomed,
    efi_diabetes_snomed,
    efi_dizziness_snomed,
    efi_dyspnoea_snomed,
    efi_falls_snomed,
    efi_foot_prob_snomed,
    efi_fragility_frac_snomed,
    efi_hearing_impairment_snomed,
    efi_hf_snomed,
    efi_heart_valve_disease_snomed,
    efi_housebound_snomed,
    efi_hypertension_snomed,
    efi_hypotension_syncope_snomed,
    efi_ihd_snomed,
    efi_memory_prob_snomed,
    efi_mobility_prob_snomed,
    efi_osteoporosis_snomed,
    efi_parkinsonism_tremor_snomed,
    efi_peptic_ulcer_snomed,
    efi_pvd_snomed,
    efi_needs_care_snomed,
    efi_resp_disease_snomed,
    efi_skin_ulcer_snomed,
    efi_sleep_disturbance_snomed,
    efi_social_vulnerability_snomed,
    efi_thyroid_disease_snomed,
    efi_urinary_incontinence_snomed,
    efi_urinary_disease_snomed,
    efi_visual_impairment_snomed,
    efi_weight_loss_anorexia_snomed,
    efi_barthel_snomed,
    efi_haemoglobin_snomed,
    efi_chads_snomed,
    efi_creatinine_snomed,
    efi_urine_acr_snomed,
    efi_falls_n_snomed,
    efi_sys_bp_snomed,
    efi_dias_bp_snomed,
    efi_6cit_snomed,
    efi_hip_dxa_tscore_snomed,
    efi_abpi_snomed,
    efi_copd_exacerbations_snomed,
    efi_tsh_snomed,
    efi_must_snomed,
    efi_bnf_ch1to15_dmd,
    frailty_snomed,
    efi_score_snomed,
)

# Get path for file with final cases or controls for a fracture type, after matching
# output/baseline_input_<fracture_type>_<role>.arrow
input_file = get_parameter("input_file", type=Path)

# Set parameters
study_end_date = datetime.date(2026, 1, 31)

# -------------------------------------------------------------------------------------------------
# Read in patient list and variables from matching and create dataset
# -------------------------------------------------------------------------------------------------
# Read in cases/controls file from matching
# Each input has one row per patient. A patient can appear in multiple inputs.
cohort = table_from_file(
    input_file,
    columns={
        "index_date": datetime.date,
        "fracture_type": str,
        "age": int,
        "sex": str,
        "practice": int,
        "care_home": str,
        "set_id": int,
        "case": int,
    },
)

dataset = create_dataset()

# Include all patients in cohort in dataset, except those with gender other than male or female
dataset.define_population(
    (cohort.exists_for_patient())
    & (cohort.sex.is_in(["male", "female"]))
)

# Specify number of patients in dummy data (if using this script to generate dummy data)
dataset.configure_dummy_data(population_size=20)

# Terminal code to generate dummy data
# opensafely exec ehrql:v1 generate-dataset analysis/s3_baseline_variables/get_baseline_variables_and_outcomes.py --output analysis/s3_baseline_variables/dummy_tables/dummy_output_hip_cases.csv -- --input_file analysis/s3_baseline_variables/dummy_tables/dummy_input_hip_cases.arrow

# -------------------------------------------------------------------------------------------------
# Ethnicity
# -------------------------------------------------------------------------------------------------
# Get latest GP record for ethnicity before the index date
# (chooses arbitrarily if there are ties)
# get 2001 census main grouping
latest_ethnicity_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(ethnicity_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .snomedct_code
    .to_category(ethnicity_snomed)
)

# Get ethnicity in HES
# Assign 2001 census ethnicity groups - main groupings (except not stated)
ethnicity_sus = (
    ethnicity_from_sus.code
    .map_values(
        {
            "A": "White",
            "B": "White",
            "C": "White",
            "D": "Mixed",
            "E": "Mixed",
            "F": "Mixed",
            "G": "Mixed",
            "H": "Asian or Asian British",
            "J": "Asian or Asian British",
            "K": "Asian or Asian British",
            "L": "Asian or Asian British",
            "M": "Black or Black British",
            "N": "Black or Black British",
            "P": "Black or Black British",
            "R": "Chinese or Other Ethnic Groups",
            "S": "Chinese or Other Ethnic Groups",
        }
    )
)

# Assign ethnicity to patient
# Use latest GP ethnicity if available
# If latest GP ethnicity is missing, use ethnicity from HES
# If both missing, assign not stated or not known
ethnicity = case(
    when(latest_ethnicity_gp.is_not_null()).then(latest_ethnicity_gp),
    when(ethnicity_sus.is_not_null()).then(ethnicity_sus),
    otherwise = "Unstated or unknown",
)

# -------------------------------------------------------------------------------------------------
# BMI value
# -------------------------------------------------------------------------------------------------
# Get latest non-missing BMI value (with a plausible value between 10 and 50) before the index date
latest_bmi = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(bmi_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .where((clinical_events.numeric_value >= 10.0) & (clinical_events.numeric_value <= 50.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
)

# Add BMI value and date from latest BMI record to dataset
bmi_on_index = latest_bmi.numeric_value

# -------------------------------------------------------------------------------------------------
# 6-month oral systemic corticosteroid use
# -------------------------------------------------------------------------------------------------
# Count the number of oral corticosteroid records in the 6 months before the index date
count_6m_corticosteroid_use = (
    medications
    .where(medications.dmd_code.is_in(corticosteroid_dmd))
    .where(medications.date.is_on_or_between(cohort.index_date - months(6), cohort.index_date - days(1)))
    .count_for_patient()
)

# Add indicator for whether patient had two records of oral corticosteroids in the 6 months
# before the index date
corticosteroid_use = (count_6m_corticosteroid_use >= 2).as_int()

# -------------------------------------------------------------------------------------------------
# History of rheumatoid arthritis or SLE
# -------------------------------------------------------------------------------------------------
# History of rheumatoid arthritis
# Add indicator for whether patient had any GP record of rheumatoid arthritis before the index date
rheum = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(rheum_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# History of systemic lupus erythematosus (SLE)
# Add indicator for whether patient had any GP record of SLE before the index date
sle = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(sle_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had any GP record of rheumatoid arthritis or SLE before the index date
rheum_sle = (rheum | sle).as_int()

# -------------------------------------------------------------------------------------------------
# Family history of osteoporosis
# -------------------------------------------------------------------------------------------------
# Add indicator for whether patient has GP record of parental osteoporosis or hip fracture before the index date
fh_osteoporosis = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(fh_parental_hip_fracture_osteoporosis_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
    .as_int()
)

# -------------------------------------------------------------------------------------------------
# Alcohol intake
# -------------------------------------------------------------------------------------------------
# Get the latest alcohol records with known category per patient (may be more than one)
# Choose the highest
# Get the latest alcohol records with units/day or units/week per patient (may be more than one)
# Assign numeric value into alcohol consumption category and choose the highest

# Choose either the most recent of either, or if both on the same date, choose the highest

# Get alcohol category records for patients before their index date
alcohol_cat_events = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(alcohol_snomed_class))
    .where(clinical_events.date.is_before(cohort.index_date))
)

# Get date of the latest alcohol category GP record per patient
latest_alcohol_cat_date = alcohol_cat_events.date.maximum_for_patient()

# Get all alcohol category records on the latest date per patient
# Each patient may have more than one record on that day
latest_alcohol_cat_events = alcohol_cat_events.where(clinical_events.date == latest_alcohol_cat_date)

# Get alcohol consumption category
# (e.g. SNOMED code for "Heavy drinker - 7-9u/day" is labelled with category "7-9 units/day")
# Convert categories to ordered integers and choose the highest category if patient has more than one category on the latest day
latest_alcohol_cat_max = (
    latest_alcohol_cat_events.snomedct_code
    .to_category(alcohol_snomed_class)
    .map_values(
        {
            "None": 0,
            "<1 unit/day": 1,
            "1-2 units/day": 2,
            "3-6 units/day": 3,
            "7-9 units/day": 4,
            ">9 units/day": 5,
        }
    )
    .maximum_for_patient()
)

# Get alcohol units/day or units/week records for patients before their index date
# where a numeric value of 0 or more is recorded
alcohol_units_events = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(alcohol_snomed_unit))
    .where(clinical_events.date.is_before(cohort.index_date))
    .where(clinical_events.numeric_value >= 0.0)
)

# Get date of the latest alcohol unit GP record per patient
latest_alcohol_units_date = alcohol_units_events.date.maximum_for_patient()

# Get all alcohol unit records on the latest date per patient
# Each patient may have more than one record on that day
latest_alcohol_units_events = alcohol_units_events.where(clinical_events.date == latest_alcohol_units_date)

# Get units
# (e.g. SNOMED code for "Alcohol units consumed per week" is labelled with unit "units/week")
latest_alcohol_units_unit = (
    latest_alcohol_units_events.snomedct_code
    .to_category(alcohol_snomed_unit)
)

# For the alcohol unit record on the latest day, choose maximum for patient
# Convert to units/day if recorded in units/week and
latest_alcohol_units_per_day_max = (
    case(
        # Value is already in units/day
        when(
            (latest_alcohol_units_unit == "units/day")
        ).then(
            latest_alcohol_units_events.numeric_value
        ),

        # Value is in units/week so convert to units/day
        when(
            (latest_alcohol_units_unit == "units/week")
        ).then(
            latest_alcohol_units_events.numeric_value / 7.0
        ),
    )
    .maximum_for_patient()
)

# Convert the maximum latest alcohol units/day to the alcohol consumption categories
latest_alcohol_units_per_day_cat_max = (
    case(
        # None
        when(
            latest_alcohol_units_per_day_max == 0.0
        ).then(0),

        # <1 unit/day
        when(
            (latest_alcohol_units_per_day_max > 0.0)
            & (latest_alcohol_units_per_day_max < 1.0)
        ).then(1),

        # 1-2 units/day
        when(
            (latest_alcohol_units_per_day_max >= 1.0)
            & (latest_alcohol_units_per_day_max < 3.0)
        ).then(2),

        # 3-6 units/day
        when(
            (latest_alcohol_units_per_day_max >= 3.0)
            & (latest_alcohol_units_per_day_max < 7.0)
        ).then(3),

        # 7-9 units/day
        when(
            (latest_alcohol_units_per_day_max >= 7.0)
            & (latest_alcohol_units_per_day_max <= 9.0)
        ).then(4),

        # >9 units/day
        when(
            latest_alcohol_units_per_day_max > 9.0
        ).then(5),
    )
)

# Select final alcohol intake category
# For each patient:
# if only one of either the latest alcohol category or latest alcohol units is present, use it
# if both are present, use whichever is most recent
# if both are recorded on the same date, use the highest category
final_alcohol_category = case(
    when(
        (latest_alcohol_cat_date.is_not_null()) & (latest_alcohol_units_date.is_null())
    ).then(latest_alcohol_cat_max),
    when(
        (latest_alcohol_cat_date.is_null()) & (latest_alcohol_units_date.is_not_null())
    ).then(latest_alcohol_units_per_day_cat_max),
    when(
        latest_alcohol_cat_date > latest_alcohol_units_date
    ).then(latest_alcohol_cat_max),
    when(
        latest_alcohol_cat_date < latest_alcohol_units_date
    ).then(latest_alcohol_units_per_day_cat_max),
    when(
        latest_alcohol_cat_date == latest_alcohol_units_date
    ).then(maximum_of(latest_alcohol_cat_max, latest_alcohol_units_per_day_cat_max))
)

# Convert category from ordered integers back to labels
alcohol = final_alcohol_category.map_values(
    {
        0: "none",
        1: "trivial (<1 unit/day)",
        2: "light (1-2 units/day)",
        3: "moderate (3-6 units/day)",
        4: "heavy (7-9 units/day)",
        5: "very heavy (>9 units/day)",
    }
)

# -------------------------------------------------------------------------------------------------
# Smoking
# -------------------------------------------------------------------------------------------------
# Get all smoking records on the latest date per patient (may be more than one)
# Some have known smoking category - choose the highest
# Some have pack-years recorded - these are ignored as cannot distinguish between ex and current smoker

# Get smoking records for patients before their index date
# Ignore records with TBC category in smoking code list (codes for pack size)
smoking_events = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(smoking_snomed_class))
    .where(clinical_events.date.is_before(cohort.index_date))
    .where(
        clinical_events.snomedct_code
        .to_category(smoking_snomed_class)
        .is_in(["never", "former", "current"])
    )
)

# Get date of the latest smoking GP record per patient
latest_smoking_date = smoking_events.date.maximum_for_patient()

# Get all events on the latest smoking date per patient
# Each patient may have more than one smoking record on that day
latest_smoking_events = smoking_events.where(clinical_events.date == latest_smoking_date)

# Get smoking category for SNOMED codes representing smoking categorical results
# Convert categories to ordered integers and choose the highest category if patient has more than one category on the latest day
latest_smoking_category_max = (
    latest_smoking_events.snomedct_code
    .to_category(smoking_snomed_class)
    .map_values(
        {
            "never": 0,
            "former": 1,
            "current": 2,
        }
    )
    .maximum_for_patient()
)

# Convert category from ordered integers back to labels
smoking = latest_smoking_category_max.map_values(
    {
        0: "never",
        1: "former",
        2: "current",
    }
)

# -------------------------------------------------------------------------------------------------
# Hospital admissions in previous 5 years
# -------------------------------------------------------------------------------------------------
# Add count of number of hospital admission spells in the 5 years before the index date
hosp_admissions_5yrs = (
    apcs
    .where(apcs.admission_date.is_on_or_between(cohort.index_date - years(5), cohort.index_date - days(1)))
    .count_for_patient()
)

# -------------------------------------------------------------------------------------------------
# Previous hip fracture
# -------------------------------------------------------------------------------------------------
# Whether patients had hip fracture GP record before the index date
prev_hip_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(hip_fracture_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Whether patients had hip fracture admission before the index date
prev_hip_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(hip_fracture_icd))
    .where(apcs.admission_date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had hip fracture admission before the index date
prev_hip_frac = (prev_hip_frac_gp | prev_hip_frac_hes).as_int()

# -------------------------------------------------------------------------------------------------
# Previous vertebral fracture
# -------------------------------------------------------------------------------------------------
# Whether patients had vertebral fracture GP record before the index date
prev_vert_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(vertebral_fracture_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Whether patients had vertebral fracture admission before the index date
prev_vert_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(vertebral_fracture_icd))
    .where(apcs.admission_date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had vertebral fracture admission before the index date
prev_vert_frac = (prev_vert_frac_gp | prev_vert_frac_hes).as_int()

# -------------------------------------------------------------------------------------------------
# Previous wrist fracture
# -------------------------------------------------------------------------------------------------
# Whether patients had wrist fracture GP record before the index date
prev_wrist_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(wrist_fracture_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Whether patients had wrist fracture admission before the index date
prev_wrist_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(wrist_fracture_icd))
    .where(apcs.admission_date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had wrist fracture admission before the index date
prev_wrist_frac = (prev_wrist_frac_gp | prev_wrist_frac_hes).as_int()

# -------------------------------------------------------------------------------------------------
# Previous proximal humerus fracture
# -------------------------------------------------------------------------------------------------
# Whether patients had proximal humerus fracture GP record before the index date
prev_hum_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(prox_humerus_fracture_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Whether patients had proximal humerus fracture admission before the index date
prev_hum_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(prox_humerus_fracture_icd))
    .where(apcs.admission_date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had proximal humerus fracture admission before the index date
prev_hum_frac = (prev_hum_frac_gp | prev_hum_frac_hes).as_int()

# -------------------------------------------------------------------------------------------------
# 1-year osteoporosis medication use
# -------------------------------------------------------------------------------------------------
# Add indicator for whether patient was prescribed any osteoporosis medicines in primary care
# in the year before the index date
osteo_meds_use = (
    medications
    .where(medications.dmd_code.is_in(osteoporosis_medicines_dmd))
    .where(medications.date.is_on_or_between(cohort.index_date - years(1), cohort.index_date - days(1)))
    .exists_for_patient()
    .as_int()
)

# -------------------------------------------------------------------------------------------------
# Subsequent death
# -------------------------------------------------------------------------------------------------
# Date of death, for deaths between index date and study end date
subsequent_death = case(
    when(ons_deaths.date.is_on_or_between(cohort.index_date, study_end_date)).then(ons_deaths.date),
    otherwise=None,
)

# -------------------------------------------------------------------------------------------------
# Subsequent registration end with current GP
# -------------------------------------------------------------------------------------------------
# Get the practice registration record for the practice ID already selected for the patient
# (selected in previous scripts using for_patient_on(index_date))

# Unsure if for_patient_on(index_date) will return the same registration (slim chance of different arbitrary selection for patients
# registered to multiple practices)

# So selecting practice registration records with the same practice ID
# Where the start date is before the index date and the end date is either null of after the index date
# (previous selection would have ensured start date is at least 6 months before index date
# and registration is active on the index date)

# To get one record per patient (not sure if possible but in rare instance of multiple registrations at same practice),
# choose using same logic as for_patient_on()
current_practice = (
    practice_registrations
    .where(practice_registrations.practice_pseudo_id == cohort.practice)
    .where(
        practice_registrations.start_date.is_before(cohort.index_date)
        & (practice_registrations.end_date.is_null() | practice_registrations.end_date.is_after(cohort.index_date))
    )
    .sort_by(practice_registrations.start_date, practice_registrations.end_date)
    .last_for_patient()
)

# Add practice registration end date, if on or before study end date
subsequent_registration_end = case(
    when(current_practice.end_date.is_on_or_before(study_end_date)).then(current_practice.end_date),
    otherwise=None
)

# -------------------------------------------------------------------------------------------------
# Subsequent care home admission
# -------------------------------------------------------------------------------------------------
# Get all addresses for patients with a start date after their index date
# and a start date before the study end date
# where the address is a care home.
# Get the earliest start date for this subsequent care home admission
subsequent_care_home_addresses = (
    addresses
    .where(
        addresses.start_date.is_after(cohort.index_date)
        & addresses.start_date.is_on_or_before(study_end_date)
    )
    .where(addresses.care_home_is_potential_match)
    .sort_by(addresses.start_date)
    .first_for_patient()
)

# Add care home start date, if on or before study end date
subsequent_care_home_admission = subsequent_care_home_addresses.start_date

# -------------------------------------------------------------------------------------------------
# Subsequent hip fracture
# -------------------------------------------------------------------------------------------------
# Set start date to capture subsequent events
# If the patients are in the hip fracture cohort (cases and controls),
# set the start date to (day after) 6 months after their index date to avoid capturing
# readmission or re-recording of the same fracture
# For other fracture cohorts, capture any event after the index date
hip_frac_event_start = case(
    when(cohort.fracture_type == "hip").then(cohort.index_date + months(6)),
    otherwise = cohort.index_date
)

# Get earliest admission spell for hip fracture after the index date
subsequent_hip_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(hip_fracture_icd))
    .where(
        apcs.admission_date.is_after(hip_frac_event_start)
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add date of earliest admission for hip fracture after the index date
subsequent_hip_frac_date = subsequent_hip_frac_hes.admission_date

# -------------------------------------------------------------------------------------------------
# Subsequent vertebral fracture
# -------------------------------------------------------------------------------------------------
# Set start date to capture subsequent events
# If the patients are in the vertebral fracture cohort (cases and controls),
# set the start date to (day after) 6 months after their index date to avoid capturing
# readmission or re-recording of the same fracture
# For other fracture cohorts, capture any event after the index date
vert_frac_event_start = case(
    when(cohort.fracture_type == "vertebral").then(cohort.index_date + months(6)),
    otherwise = cohort.index_date
)

# Get earliest GP record for vertebral fracture after the index date
subsequent_vert_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(vertebral_fracture_snomed))
    .where(
        clinical_events.date.is_after(vert_frac_event_start)
        & clinical_events.date.is_on_or_before(study_end_date)
    )
    .sort_by(clinical_events.date)
    .first_for_patient()
)

# Get earliest admission spell for vertebral fracture after the index date
subsequent_vert_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(vertebral_fracture_icd))
    .where(
        apcs.admission_date.is_after(vert_frac_event_start)
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for vertebral fracture after the index date
subsequent_vert_frac_date = minimum_of(
    subsequent_vert_frac_gp.date,
    subsequent_vert_frac_hes.admission_date
)

# -------------------------------------------------------------------------------------------------
# Subsequent wrist fracture
# -------------------------------------------------------------------------------------------------
# Set start date to capture subsequent events
# If the patients are in the wrist fracture cohort (cases and controls),
# set the start date to (day after) 6 months after their index date to avoid capturing
# readmission or re-recording of the same fracture
# For other fracture cohorts, capture any event after the index date
wrist_frac_event_start = case(
    when(cohort.fracture_type == "wrist").then(cohort.index_date + months(6)),
    otherwise = cohort.index_date
)

# Get earliest GP record for wrist fracture after the index date
subsequent_wrist_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(wrist_fracture_snomed))
    .where(
        clinical_events.date.is_after(wrist_frac_event_start)
        & clinical_events.date.is_on_or_before(study_end_date)
    )
    .sort_by(clinical_events.date)
    .first_for_patient()
)

# Get earliest admission spell for wrist fracture after the index date
subsequent_wrist_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(wrist_fracture_icd))
    .where(
        apcs.admission_date.is_after(wrist_frac_event_start)
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for wrist fracture after the index date
subsequent_wrist_frac_date = minimum_of(
    subsequent_wrist_frac_gp.date,
    subsequent_wrist_frac_hes.admission_date
)

# -------------------------------------------------------------------------------------------------
# Subsequent proximal humerus fracture
# -------------------------------------------------------------------------------------------------
# Set start date to capture subsequent events
# If the patients are in the proximal humerus fracture cohort (cases and controls),
# set the start date to (day after) 6 months after their index date to avoid capturing
# readmission or re-recording of the same fracture
# For other fracture cohorts, capture any event after the index date
hum_frac_event_start = case(
    when(cohort.fracture_type == "prox_humerus").then(cohort.index_date + months(6)),
    otherwise = cohort.index_date
)

# Get earliest GP record for proximal humerus fracture after the index date
subsequent_hum_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(prox_humerus_fracture_snomed))
    .where(
        clinical_events.date.is_after(hum_frac_event_start)
        & clinical_events.date.is_on_or_before(study_end_date)
    )
    .sort_by(clinical_events.date)
    .first_for_patient()
)

# Get earliest admission spell for proximal humerus fracture after the index date
subsequent_hum_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(prox_humerus_fracture_icd))
    .where(
        apcs.admission_date.is_after(hum_frac_event_start)
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for proximal humerus fracture after the index date
subsequent_hum_frac_date = minimum_of(
    subsequent_hum_frac_gp.date,
    subsequent_hum_frac_hes.admission_date
)

# -------------------------------------------------------------------------------------------------
# eFI
# Method adapted from https://github.com/opensafely/covid_collateral_hf_update
# -------------------------------------------------------------------------------------------------

# Function to return binary patient series for whether a patient has a code in the codelist
# any time before the week before the index date
def efi_deficit_exists_week_before_index(codelist):
    return(
        clinical_events
        .where(clinical_events.snomedct_code.is_in(codelist))
        .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
        .exists_for_patient()
        .as_int()
    )

# -------------------- Deficits identified using binary indicator only --------------------

# (i.e. patient has selected codes any time before the week before the index date)
efi_cerebrovascular_disease = efi_deficit_exists_week_before_index(efi_cerebrovascular_disease_snomed)
efi_diabetes = efi_deficit_exists_week_before_index(efi_diabetes_snomed)
efi_dizziness = efi_deficit_exists_week_before_index(efi_dizziness_snomed)
efi_dyspnoea = efi_deficit_exists_week_before_index(efi_dyspnoea_snomed)
efi_foot_prob = efi_deficit_exists_week_before_index(efi_foot_prob_snomed)
efi_fragility_frac = efi_deficit_exists_week_before_index(efi_fragility_frac_snomed)
efi_hearing_impairment = efi_deficit_exists_week_before_index(efi_hearing_impairment_snomed)
efi_hf = efi_deficit_exists_week_before_index(efi_hf_snomed)
efi_heart_valve_disease = efi_deficit_exists_week_before_index(efi_heart_valve_disease_snomed)
efi_housebound = efi_deficit_exists_week_before_index(efi_housebound_snomed)
efi_hypotension_syncope = efi_deficit_exists_week_before_index(efi_hypotension_syncope_snomed)
efi_ihd = efi_deficit_exists_week_before_index(efi_ihd_snomed)
efi_mobility_prob = efi_deficit_exists_week_before_index(efi_mobility_prob_snomed)
efi_parkinsonism_tremor = efi_deficit_exists_week_before_index(efi_parkinsonism_tremor_snomed)
efi_peptic_ulcer = efi_deficit_exists_week_before_index(efi_peptic_ulcer_snomed)
efi_skin_ulcer = efi_deficit_exists_week_before_index(efi_skin_ulcer_snomed)
efi_sleep_disturbance = efi_deficit_exists_week_before_index(efi_sleep_disturbance_snomed)
efi_social_vulnerability = efi_deficit_exists_week_before_index(efi_social_vulnerability_snomed)
efi_urinary_incontinence = efi_deficit_exists_week_before_index(efi_urinary_incontinence_snomed)
efi_urinary_disease = efi_deficit_exists_week_before_index(efi_urinary_disease_snomed)
efi_visual_impairment = efi_deficit_exists_week_before_index(efi_visual_impairment_snomed)

# -------------------- Deficits where additional information is used --------------------

# ----- Activity limitation -----
# Using codes existing
efi_activity_lim_exists = efi_deficit_exists_week_before_index(efi_activity_limitation_snomed)

# Get latest numeric value for Barthel score to supplement
# (original method dropped nulls after the latest record was selected)
efi_barthel = (
     clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_barthel_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with if Barthel score is 18 or less
# (Two scales but assumes 0-20 scale used
# Assesses incontinence (bowels and bladder) and independence for grooming, toilet use, feeding, transfer,
# mobility, dressing, stairs and bathing
# 18 or less threshold suggests bar is reduction in one or two of these components
efi_activity_lim = when(efi_barthel <= 18.0).then(1).otherwise(efi_activity_lim_exists)

# ------ Anaemia and haematinic deficiency -----
# Using codes existing
efi_anaemia_haematinic_exists = efi_deficit_exists_week_before_index(efi_anaemia_haematinic_snomed)

# Get latest numeric value for haemoglobin estimation to supplement (plausible range 30 <= x < 250 g/L)
# (original method applied plausible range after the latest record was selected)
efi_haemoglobin = (
     clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_haemoglobin_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where((clinical_events.numeric_value >= 30.0) & (clinical_events.numeric_value < 250.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with latest plausible haemoglobin estimate below adult reference range
# If male, less than 130g/L (original method used 135g/L)
# If female, less than 115g/L (original method used 120g/L)
efi_anaemia_haematinic = case(
    when((efi_haemoglobin < 130.0) & (cohort.sex == "male")).then(1),
    when((efi_haemoglobin < 115.0) & (cohort.sex == "female")).then(1),
    otherwise=efi_anaemia_haematinic_exists
)

# ----- Atrial fibrillation -----
# Using codes existing
efi_af_exists = efi_deficit_exists_week_before_index(efi_af_snomed)

# Get latest numeric value for CHADS and CHA2DS2-VASc score to supplement - tools used to assess
# stroke risk score for people with atrial fibrillation
# (original method dropped nulls and applied plausible range after the latest record was selected)
efi_chads = (
     clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_chads_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .exists_for_patient()
)

# Supplement "exists" with whether patient had plausible CHADS score
efi_af = when(efi_chads).then(1).otherwise(efi_af_exists)

# ----- CKD ------
# Using codes existing
efi_ckd_exists = efi_deficit_exists_week_before_index(efi_ckd_snomed)

# *** eGFR calculated from serum creatinine is in CKD stage 3 to 5 range ***

# Get latest numeric value for serum creatinine level to calculate eGFR to supplement
# Standard units in NHS is umol/L
# (original method applied plausible range after the latest record was selected)
efi_creatinine_umoll = (
     clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_creatinine_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where((clinical_events.numeric_value >= 20.0) & (clinical_events.numeric_value < 3000.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Convert serum creatinine from umol/L to mg/dL
efi_creatinine_mgdl = efi_creatinine_umoll / 88.4

# Calculate serum creatinine/k (k depends on sex)
efi_creatinine_over_k = case(
      when(cohort.sex == "male").then(efi_creatinine_mgdl / 0.9),
      when(cohort.sex == "female").then(efi_creatinine_mgdl / 0.7),
)

# Get minimum of serum creatinine/k or 1 (for patients with non-null creatinine)
efi_min_creatinine_over_k_or_1 = when(efi_creatinine_over_k.is_not_null()).then(minimum_of(efi_creatinine_over_k, 1.0)).otherwise(None)

# Get maximum of serum creatinine/k or 1 (for patients with non-null creatinine)
efi_max_creatinine_over_k_or_1 = when(efi_creatinine_over_k.is_not_null()).then(maximum_of(efi_creatinine_over_k, 1.0)).otherwise(None)

# Convert age to float for eGFR calculation
age_float = cohort.age.as_float()

# Calculate eGFR using the CKD-EPI 2009 equation without ethnicity adjustment (Levey et al. 2009)
efi_egfr_calc = case(
      when(
          (cohort.sex == "male")
          ).then(141.0 * (efi_min_creatinine_over_k_or_1**-0.411) * (efi_max_creatinine_over_k_or_1**-1.209) * (0.993**age_float)),
      when(
          (cohort.sex == "female")
          ).then(141.0 * (efi_min_creatinine_over_k_or_1**-0.329) * (efi_max_creatinine_over_k_or_1**-1.209) * (0.993**age_float) * 1.018),
      otherwise=None
)

# *** Urine albumin:creatinine ratio - ***
# Get latest numeric value for urine ACR to supplement
# (original method applied plausible range after the latest record was selected
# and used 100 as max plausible range)
efi_urine_acr = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_urine_acr_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where((clinical_events.numeric_value > 0.0) & (clinical_events.numeric_value < 300.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether patient eGFR in CKD G3a to G5 range (< 60 ml/min/1.73m2)
# or urine ACR in A2 or A3 range (>= 3 mg/mmol)
efi_ckd = when((efi_egfr_calc < 60.0)|(efi_urine_acr >= 3.0)).then(1).otherwise(efi_ckd_exists)

# *** Original method also marks CKD deficit as 1 if patient's latest urine albumin, microalbumin,
# total protein or protein:creatinine ratio is abnormal (outside of reference range) ***

# ----- Falls -----
# Using codes existing
efi_falls_exists = efi_deficit_exists_week_before_index(efi_falls_snomed)

# Get latest number of falls in the last year, recorded in year before the week before the index date (plausible range x >= 0)
# (original method counts the number of records)
efi_falls_n = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_falls_n_snomed))
    .where(clinical_events.date.is_on_or_between(cohort.index_date - weeks(1) - years(1), cohort.index_date - days(8)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether patient had more than 0 falls in the last year
# (recorded in the year before the week before the index date)
efi_falls = when(efi_falls_n > 0.0).then(1).otherwise(efi_falls_exists)

# ----- Hypertension -----
# Using codes existing
efi_hypertension_exists = efi_deficit_exists_week_before_index(efi_hypertension_snomed)

# Get latest systolic blood pressure (plausible range x >= 40 mmHg)
# (original method applied plausible range after the latest record was selected
# and used >= 20mmHg)
efi_sys_bp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_sys_bp_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 40.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Get latest diastolic blood pressure (plausible range x >= 20 mmHg)
# (original method applied plausible range after the latest record was selected)
efi_dias_bp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_dias_bp_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 20.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether latest systolic blood pressure or latest diastolic blood pressure
# is above clinic measurement threshold for hypertension (systolic >= 140 mmHg, diastolic >= 90 mmHg)
efi_hypertension = when((efi_sys_bp >= 140.0) | (efi_dias_bp >= 90.0)).then(1).otherwise(efi_hypertension_exists)

# ----- Memory and cognitive problems -----
# Using codes existing
efi_memory_prob_exists = efi_deficit_exists_week_before_index(efi_memory_prob_snomed)

# Get latest score for the Six-item Cognitive Impariment Test (6CIT) (score from 0 to 28),
# a dementia screening tool
# (original method did not apply plausible range)
efi_6cit = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_6cit_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where((clinical_events.numeric_value >= 0.0) & (clinical_events.numeric_value <= 28.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether latest 6CIT score is 8 or more
# (score of 8 or more considered "significant")
efi_memory_prob = when(efi_6cit >= 8.0).then(1).otherwise(efi_memory_prob_exists)

# ----- Osteoporosis -----
# Using codes existing
efi_osteoporosis_exists = efi_deficit_exists_week_before_index(efi_osteoporosis_snomed)

# Get latest hip DEXA t-score to supplement
# (Hip only, and no plausible range applied)
efi_hip_dxa_tscore = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_hip_dxa_tscore_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with hip DXA t-score of -2.5 or less
# (original method used <-2.5)
efi_osteoporosis = when(efi_hip_dxa_tscore <= -2.5).then(1).otherwise(efi_osteoporosis_exists)

# ----- Peripheral vascular disease -----
# Using codes existing
efi_pvd_exists = efi_deficit_exists_week_before_index(efi_pvd_snomed)

# Get latest ankle-brachial pressure index (ABPI) to supplement
# (original method does not apply plausible range)
efi_abpi = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_abpi_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with ABPI of less than 0.9
# (original method used < 0.95)
efi_pvd = when(efi_abpi < 0.9).then(1).otherwise(efi_pvd_exists)

# ----- Respiratory disease -----
# Using codes existing
efi_resp_disease_exists = efi_deficit_exists_week_before_index(efi_resp_disease_snomed)

# Get latest number of COPD exacerbations in the last year, recorded in year before the week before the index date (plausible range x >= 0)
# (original method counts the number of records)
efi_copd_exacerbations = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_copd_exacerbations_snomed))
    .where(clinical_events.date.is_on_or_between(cohort.index_date - weeks(1) - years(1), cohort.index_date - days(8)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether patient had more than 0 COPD exacerbations in the last year
# (recorded in the year before the week before the index date)
efi_resp_disease = when(efi_copd_exacerbations > 0.0).then(1).otherwise(efi_resp_disease_exists)

# ----- Thyroid disease -----
# Using codes existing
efi_thyroid_disease_exists = efi_deficit_exists_week_before_index(efi_thyroid_disease_snomed)

# Get latest thyroid-stimulating hormone level (plausible range 0 <= x <= 100 mU/L)
# (original method applied plausible range after the latest record was selected)
efi_tsh = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_tsh_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where((clinical_events.numeric_value >= 0.0) & (clinical_events.numeric_value <= 100.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether latest TSH is outside of reference range
# Reference ranges vary between labs (original method used <0.4 and >4)
# Hyperthyroidism suspected if TSH below reference range (plus other tests, e.g. FT3 and FT4)
# Hypothyroidism suspected if TSH above reference range (plus other tests,k e.g. FT4)
efi_thyroid_disease = when((efi_tsh < 0.3) | (efi_tsh > 4.5)).then(1).otherwise(efi_thyroid_disease_exists)

# ----- Weight loss and anorexia -----
# Using codes existing
efi_weight_loss_anorexia_exists = efi_deficit_exists_week_before_index(efi_weight_loss_anorexia_snomed)

# Get latest Malnutrition Universal Screening Tool (MUST) score to supplement (plausible range >= 0)
# (original method applied plausible range after the latest record was selected)
efi_must = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_must_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Supplement "exists" with whether the patient is at medium risk (MUST score == 1) or high risk (MUST score >= 2)
# of malnutrition
efi_weight_loss_anorexia = when(efi_must >= 1.0).then(1).otherwise(efi_weight_loss_anorexia_exists)

# ----- Polypharmacy -----
# (Different method from the original used)
# Count number of distinct BNF chemical substances per patient amongst all their prescriptions of products
# in BNF chapters 1 to 15 in the year before the week before the index date
chemical_substances_in_past_year = (
    medications
    .where(medications.dmd_code.is_in(efi_bnf_ch1to15_dmd))
    .where(medications.date.is_on_or_between(cohort.index_date - weeks(1) - years(1), cohort.index_date - days(8)))
    .dmd_code
    .to_category(efi_bnf_ch1to15_dmd)
    .count_distinct_for_patient()
)

# Mark polypharmacy deficit if patient has 5 or more chemical substances prescribed in primary care
# in the year before the week before their index date
efi_polypharmacy = (chemical_substances_in_past_year >= 5).as_int()

# -------------------- Deficits supplemented by earlier info --------------------
# Original method uses binary only for the deficits below
# Supplementing this with variables identified either in the selection or matching process or earlier in this script

# ----- Arthritis -----
# Use both code lists with the eFI cutoff. Standalone rheum_sle keeps its own window.
efi_arthritis = efi_deficit_exists_week_before_index(
    efi_arthritis_snomed + rheum_snomed
)

# ----- Requirement for care -----
# Using codes existing
efi_needs_care_exists = efi_deficit_exists_week_before_index(efi_needs_care_snomed)

# Supplement with care home status, identified earlier
efi_needs_care = when(cohort.care_home == "care_home").then(1).otherwise(efi_needs_care_exists)

# ****** Calculate eFI ******
efi_other_count = (
      efi_activity_lim
      + efi_anaemia_haematinic
      + efi_arthritis
      + efi_af
      + efi_cerebrovascular_disease
      + efi_ckd
      + efi_diabetes
      + efi_dizziness
      + efi_dyspnoea
      + efi_falls
      + efi_foot_prob
      + efi_fragility_frac
      + efi_hearing_impairment
      + efi_hf
      + efi_heart_valve_disease
      + efi_housebound
      + efi_hypertension
      + efi_hypotension_syncope
      + efi_ihd
      + efi_memory_prob
      + efi_mobility_prob
      + efi_osteoporosis
      + efi_parkinsonism_tremor
      + efi_peptic_ulcer
      + efi_pvd
      + efi_needs_care
      + efi_resp_disease
      + efi_skin_ulcer
      + efi_sleep_disturbance
      + efi_social_vulnerability
      + efi_thyroid_disease
      + efi_urinary_incontinence
      + efi_urinary_disease
      + efi_visual_impairment
      + efi_weight_loss_anorexia
)
efi_calc = (efi_other_count + efi_polypharmacy).as_float() / 36.0

# Assign frailty categories to eFI score
efi_calc_cat = case(
      when(efi_calc <= 0.12).then("fit"),
      when((efi_calc > 0.12) & (efi_calc <= 0.24)).then("mild frailty"),
      when((efi_calc > 0.24) & (efi_calc <= 0.36)).then("moderate frailty"),
      when(efi_calc > 0.36).then("severe frailty"),
)

# ****** Recorded frailty ******
# Get latest recorded frailty "diagnosis", latest eFI score and categorise the latest eFI score
# For comparison with calculated eFI

# Get latest frailty "diagnosis" before the week before the index date
latest_frailty_recorded = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(frailty_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .snomedct_code
    .to_category(frailty_snomed)
)

# Get latest eFI score before the week before the index date (plausible range >= 0)
latest_efi_recorded = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(efi_score_snomed))
    .where(clinical_events.date.is_before(cohort.index_date - weeks(1)))
    .where(clinical_events.numeric_value >= 0.0)
    .sort_by(clinical_events.date)
    .last_for_patient()
    .numeric_value
)

# Categorise latest eFI score
latest_efi_recorded_cat = case(
      when(latest_efi_recorded <= 0.12).then("fit"),
      when((latest_efi_recorded > 0.12) & (latest_efi_recorded <= 0.24)).then("mild frailty"),
      when((latest_efi_recorded > 0.24) & (latest_efi_recorded <= 0.36)).then("moderate frailty"),
      when(latest_efi_recorded > 0.36).then("severe frailty"),
)

# -------------------------------------------------------------------------------------------------
# Specify columns in dataset
# -------------------------------------------------------------------------------------------------

# patient_id
# Only selected dataset fields are compiled into the extraction.
component = get_parameter("component", type=str, default="full")
dataset.index_fracture_type = cohort.fracture_type  # Hip, vertebral, wrist or proximal_humerus
dataset.match_id = cohort.set_id  # To group cases and their matched controls
dataset.index_date = cohort.index_date
dataset.index_fracture_indicator = cohort.case # 1 for case, 0 for control
if component in ("full", "baseline"):
    dataset.dob = patients.date_of_birth
    dataset.ethnicity = ethnicity
    dataset.gp_practice_on_index = cohort.practice
    dataset.sex_on_index = cohort.sex.map_values({"male": 0, "female": 1})
    dataset.bmi_on_index = bmi_on_index
    dataset.care_home_on_index = cohort.care_home.map_values({"care_home": 1, "not_care_home": 0})
    dataset.corticosteroid_use = corticosteroid_use
    dataset.rheum_sle = rheum_sle
    dataset.fh_osteoporosis = fh_osteoporosis
    dataset.alcohol = alcohol
    dataset.smoking = smoking
    dataset.hosp_admissions_5yrs = hosp_admissions_5yrs
    dataset.prev_hip_frac = prev_hip_frac
    dataset.prev_vert_frac = prev_vert_frac
    dataset.prev_wrist_frac = prev_wrist_frac
    dataset.prev_hum_frac = prev_hum_frac
    dataset.osteo_meds_use = osteo_meds_use
    dataset.subsequent_death = subsequent_death
    dataset.subsequent_care_home_admission = subsequent_care_home_admission
    dataset.subsequent_registration_end = subsequent_registration_end
    dataset.subsequent_hip_frac_date = subsequent_hip_frac_date
    dataset.subsequent_vert_frac_date = subsequent_vert_frac_date
    dataset.subsequent_wrist_frac_date = subsequent_wrist_frac_date
    dataset.subsequent_hum_frac_date = subsequent_hum_frac_date
    dataset.study_end = maximum_of(study_end_date, study_end_date) # Workaround to convert date to ehrQL series
    dataset.age_on_index = cohort.age
if component == "full":
    dataset.efi = efi_calc
    dataset.efi_calc_cat = efi_calc_cat
    dataset.latest_frailty_recorded = latest_frailty_recorded
    dataset.latest_efi_recorded = latest_efi_recorded
    dataset.latest_efi_recorded_cat = latest_efi_recorded_cat
elif component == "deficits":
    # Raw subtotal, never an eFI score.
    dataset.efi_other_count = efi_other_count
    dataset.latest_frailty_recorded = latest_frailty_recorded
    dataset.latest_efi_recorded = latest_efi_recorded
    dataset.latest_efi_recorded_cat = latest_efi_recorded_cat
elif component == "products":
    # Alternative definition for testing only. Repeated issues count once.
    products = (
        medications.where(medications.dmd_code.is_in(efi_bnf_ch1to15_dmd))
        .where(medications.date.is_on_or_between(
            cohort.index_date - weeks(1) - years(1), cohort.index_date - days(8)
        ))
        .dmd_code.count_distinct_for_patient()
    )
    dataset.distinct_dmd_products = products
    dataset.polypharmacy_product_proxy = (products >= 5).as_int()
elif component != "baseline":
    raise ValueError("Unknown component")
