"""Measure matching attributes on each selected case's fracture date."""

from datetime import date

from ehrql import case, create_dataset, get_parameter, table_from_file, when
from ehrql.tables.tpp import addresses, patients, practice_registrations


selected_cases_file = get_parameter("selected_cases_file")
selected_cases = table_from_file(
    selected_cases_file,
    columns={"index_date": date, "age_at_index": int, "fracture_type": str},
)

index_date = selected_cases.index_date
registration_at_index = practice_registrations.for_patient_on(index_date)
address_at_index = addresses.for_patient_on(index_date)

dataset = create_dataset()
dataset.define_population(selected_cases.exists_for_patient())
dataset.index_date = index_date
dataset.age_at_index = selected_cases.age_at_index
dataset.fracture_type = selected_cases.fracture_type
dataset.sex = patients.sex
dataset.practice_at_index = registration_at_index.practice_pseudo_id

# As in the hip pipeline, absent address records leave care-home status missing.
dataset.care_home_at_index = case(
    when(
        address_at_index.exists_for_patient()
        & address_at_index.care_home_is_potential_match
    ).then("care_home"),
    when(address_at_index.exists_for_patient()).then("not_care_home"),
)
