# Currently for hip fracture cases with index date in 2024 and their controls only
# Change input file path when ready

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
)

# Specify paths for files
# File with final cases and controls
cases_and_controls_file = (
    "output/matched_combined_hip_2024.arrow"
)

# Set parameters
study_end_date = "2026-01-31"

# -------------------------------------------------------------------------------------------------
# Read in patient list with index date and create dataset
# -------------------------------------------------------------------------------------------------
# Read in patient ID for cases and controls and their index date
cohort = table_from_file(
    cases_and_controls_file,
    columns={
        "index_date": datetime.date,
        "fracture_type": str,
        # "age": int,
        # "sex": str,
        "practice": int,
        "care_home": str,
        # "set_id": int,
        "case": int,
    },
)

# Include all patients in cohort in dataset
dataset = create_dataset()
dataset.define_population(
    cohort.exists_for_patient()
)

# -------------------------------------------------------------------------------------------------
# Date of birth 
# -------------------------------------------------------------------------------------------------
dataset.dob = patients.date_of_birth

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
dataset.ethnicity = case(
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
    .where(clinical_events.numeric_value.is_not_null())
    .where((clinical_events.numeric_value >= 10.0) & (clinical_events.numeric_value <= 50.0))
    .sort_by(clinical_events.date)
    .last_for_patient()
)

# Add BMI value and date from latest BMI record to dataset
dataset.baseline_bmi = latest_bmi.numeric_value
dataset.baseline_bmi_date = latest_bmi.date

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
dataset.corticosteroids_use = (count_6m_corticosteroid_use >= 2)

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
dataset.rheum_sle = (rheum & sle)

# -------------------------------------------------------------------------------------------------
# Family history of osteoporosis 
# -------------------------------------------------------------------------------------------------
# Add indicator for whether patient has GP record of parental osteoporosis or hip fracture before the index date
dataset.fh_osteoporosis = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(fh_parental_hip_fracture_osteoporosis_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# -------------------------------------------------------------------------------------------------
# Alcohol intake 
# -------------------------------------------------------------------------------------------------
# Get all alcohol records on the latest date per patient (may be more than one)
# Some have known alcohol consumption category - choose the highest
# Some represent units/day or units/week - assign numeric value into alcohol consumption category and choose the highest
# If an individual has both a known alcohol consumption category and one calculated from a value,
# choose the highest category amongst the two as their alcohol consumption category

# Get alcohol intake records for patients before their index date
alcohol_events = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(alcohol_snomed_class))
    .where(clinical_events.date.is_before(cohort.index_date))
)

# Get date of the latest alcohol GP record per patient
latest_alcohol_date = alcohol_events.date.maximum_for_patient()

# Get all events on the latest alcohol date per patient
# Each patient may have more than one alcohol record on that day
latest_alcohol_events = alcohol_events.where(clinical_events.date == latest_alcohol_date)

# Get alcohol consumption category for SNOMED codes representing alcohol consumption categorical results 
# (e.g. SNOMED code for "Heavy drinker - 7-9u/day" is labelled with category "7-9 units/day")
# Convert categories to ordered integers and choose the highest category if patient has more than one category on the latest day
# Ignore category "Current_unknown" - becomes null 
# (e.g. SNOMED code for "Alcohol units consumed per week" is labelled with category "Current_unknown")
latest_alcohol_code_category_max = (
    latest_alcohol_events.snomedct_code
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

# Get units for SNOMED codes representing recorded alcohol consumption units
# (e.g. SNOMED code for "Alcohol units consumed per week" is labelled with unit "units/week")
# Same codelist but read in with units as category column
latest_alcohol_events_unit = (
    latest_alcohol_events.snomedct_code
    .to_category(alcohol_snomed_unit)
)

# Where an alcohol event on the latest day is for recorded alcohol consumption units
# and the numeric value for that event is 0 or greater
# calculate alcohol units/day and choose maximum for patient
latest_alcohol_units_per_day_max = (
    case(
        # Value is already in units/day
        when(
            (latest_alcohol_events_unit == "units/day")
            & (latest_alcohol_events.numeric_value >= 0.0)
        ).then(
            latest_alcohol_events.numeric_value
        ),

        # Value is in units/week so convert to units/day
        when(
            (latest_alcohol_events_unit == "units/week")
            & (latest_alcohol_events.numeric_value >= 0.0)
        ).then(
            latest_alcohol_events.numeric_value / 7.0
        ),
    )
    .maximum_for_patient()
)

# Convert the maximum latest alcohol units/day to the alcohol consumption categories
latest_alcohol_units_per_day_category_max = (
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

# For each patient, for their latest alcohol record day,
# get the highest of the code-based category and the numeric value-based category
# Both are integer patient series
# If one is null, the non-null value is chosen
# If both are null, returns null
final_alcohol_category = maximum_of(latest_alcohol_code_category_max, latest_alcohol_units_per_day_category_max)

# Convert category from ordered integers back to labels
dataset.alcohol = final_alcohol_category.map_values(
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
dataset.smoking = latest_smoking_category_max.map_values(
    {
        0: "never",
        1: "former",
        2: "current",
    }
)

# -------------------------------------------------------------------------------------------------
# eFI 
# -------------------------------------------------------------------------------------------------

# -------------------------------------------------------------------------------------------------
# Hospital admissions in previous 5 years 
# -------------------------------------------------------------------------------------------------
# Add count of number of hospital admission spells in the 5 years before the index date
dataset.hosp_admissions_5yrs = (
    apcs
    .where(apcs.admission_date.is_on_or_between(cohort.index_date - years(5), cohort.index_date - days(1)))
    .count_for_patient()
)

# -------------------------------------------------------------------------------------------------
# Previous hip fracture 
# -------------------------------------------------------------------------------------------------
# Whether patients had vertebral fracture GP record before the index date
prev_hip_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(hip_fracture_snomed))
    .where(clinical_events.date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Whether patients had vertebral fracture admission before the index date
prev_hip_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(hip_fracture_icd))
    .where(apcs.admission_date.is_before(cohort.index_date))
    .exists_for_patient()
)

# Add indicator for whether patient had vertebral fracture admission before the index date
dataset.prev_hip_frac = (prev_hip_frac_gp | prev_hip_frac_hes)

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
dataset.prev_vert_frac = (prev_vert_frac_gp | prev_vert_frac_hes)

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
dataset.prev_wrist_frac = (prev_wrist_frac_gp | prev_wrist_frac_hes)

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
dataset.prev_hum_frac = (prev_hum_frac_gp | prev_hum_frac_hes)

# -------------------------------------------------------------------------------------------------
# 1-year osteoporosis medication use
# -------------------------------------------------------------------------------------------------
# Add indicator for whether patient was prescribed any osteoporosis medicines in primary care 
# in the year before the index date
dataset.osteo_meds_use = (
    medications
    .where(medications.dmd_code.is_in(osteoporosis_medicines_dmd))
    .where(medications.date.is_on_or_between(cohort.index_date - years(1), cohort.index_date - days(1)))
    .exists_for_patient()
)

# -------------------------------------------------------------------------------------------------
# Subsequent death
# -------------------------------------------------------------------------------------------------
# Date of death, for deaths between index date and study end date
dataset.subsequent_death = (
    ons_deaths
    .where(ons_deaths.date.is_on_or_between(cohort.index_date, study_end_date))
    .date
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

# Separate practice registrations where end date is on or before study end date
practice_end_before_study_end = (
    current_practice
    .where(practice_registrations.end_date.is_on_or_before(study_end_date))
)

# Add practice registration end date, if on or before study end date
dataset.subsequent_registration_end = practice_end_before_study_end.end_date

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
dataset.subsequent_care_home_admission = subsequent_care_home_addresses.start_date

# -------------------------------------------------------------------------------------------------
# Subsequent hip fracture
# -------------------------------------------------------------------------------------------------
# Get earliest admission spell for hip fracture after the index date
subsequent_hip_frac_hes = (
    apcs
    .where(apcs.all_diagnoses.contains_any_of(hip_fracture_icd))
    .where(
        apcs.admission_date.is_after(cohort.index_date) 
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add date of earliest admission for hip fracture after the index date
dataset.subsequent_hip_frac_date = subsequent_hip_frac_hes.admission_date

# -------------------------------------------------------------------------------------------------
# Subsequent vertebral fracture
# -------------------------------------------------------------------------------------------------
# Get earliest GP record for vertebral fracture after the index date
subsequent_vert_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(vertebral_fracture_snomed))
    .where(
        clinical_events.date.is_after(cohort.index_date)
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
        apcs.admission_date.is_after(cohort.index_date) 
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for vertebral fracture after the index date
dataset.subsequent_vert_frac_date = minimum_of(
    subsequent_vert_frac_gp.date, 
    subsequent_vert_frac_hes.admission_date
)

# -------------------------------------------------------------------------------------------------
# Subsequent wrist fracture
# -------------------------------------------------------------------------------------------------
# Get earliest GP record for wrist fracture after the index date
subsequent_wrist_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(wrist_fracture_snomed))
    .where(
        clinical_events.date.is_after(cohort.index_date)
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
        apcs.admission_date.is_after(cohort.index_date) 
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for wrist fracture after the index date
dataset.subsequent_wrist_frac_date = minimum_of(
    subsequent_wrist_frac_gp.date, 
    subsequent_wrist_frac_hes.admission_date
)

# -------------------------------------------------------------------------------------------------
# Subsequent proximal humerus fracture
# -------------------------------------------------------------------------------------------------
# Get earliest GP record for proximal humerus fracture after the index date
subsequent_hum_frac_gp = (
    clinical_events
    .where(clinical_events.snomedct_code.is_in(prox_humerus_fracture_snomed))
    .where(
        clinical_events.date.is_after(cohort.index_date)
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
        apcs.admission_date.is_after(cohort.index_date) 
        & apcs.admission_date.is_on_or_before(study_end_date)
    )
    .sort_by(apcs.admission_date)
    .first_for_patient()
)

# Add earliest of GP record or admission for proximal humerus fracture after the index date
dataset.subsequent_hum_frac_date = minimum_of(
    subsequent_hum_frac_gp.date, 
    subsequent_hum_frac_hes.admission_date
)