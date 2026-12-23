"""Build a snapshot of potential controls for one quarter.

Each row represents one potential control on the requested snapshot date.
The shared snapshot includes the date a control's age changes within the
quarter so the provisional matcher can use their age on the case's date.
GP practice and care-home status are recorded at the snapshot and rechecked
with the other eligibility rules on the case's fracture date.

The six-month registration and fracture history flags in this extract
are for QA counts. Final eligibility is checked on the case's fracture date.
"""
from datetime import date
from ehrql import case, create_dataset, get_parameter, months, when, years
from ehrql.tables.tpp import (
    addresses,
    patients,
    practice_registrations,
)

from control_fracture_history import FRACTURE_CODELISTS, no_fracture_in_window


ANCHOR_DATE = get_parameter("anchor_date", default="2024-01-01")
minimum_age_at_anchor = get_parameter("minimum_age_at_anchor", type=int, default=17)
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
    & (age_at_anchor >= minimum_age_at_anchor)
    & (age_at_anchor <= 99)
    & patients.sex.is_in(["male", "female"])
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
# The shared snapshot carries a separate QA history flag for each fracture type.
# Keep the single hip flag as the default for older direct invocations.
fracture_type = get_parameter("fracture_type", default="hip")
if fracture_type == "all":
    next_birthday = patients.date_of_birth + years(age_at_anchor + 1)
    next_quarter_start = ANCHOR_DATE + months(3)
    dataset.age_increase_date = case(
        when(next_birthday.is_before(next_quarter_start)).then(next_birthday)
    )
fracture_types = FRACTURE_CODELISTS if fracture_type == "all" else (fracture_type,)
for cohort in fracture_types:
    setattr(
        dataset,
        f"no_{cohort}_fracture_6m_anchor",
        no_fracture_in_window(cohort, FRACTURE_WINDOW_START, ANCHOR_DATE),
    )
