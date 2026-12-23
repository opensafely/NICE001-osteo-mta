from datetime import date

from dataset_definition import dataset


test_data = {
    # A GP hip-fracture event occurs two months before the candidate admission.
    1: {    
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 1,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [
            {
                "date": date(2024, 4, 1),
                "snomedct_code": "5913000",
            },
        ],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 1,
            "number_of_hip_gp_events": 1,
            "candidate_hip_date_1": date(2024, 6, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_prior_gp_count_6m_1": 1,
            "candidate_hip_has_prior_fracture_6m_1": True,
            "candidate_hip_passes_6m_rule_1": False,
            "candidate_hip_date_2": None,
            "candidate_hip_passes_6m_rule_2": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # One GP event is too old and the other occurs after the admission.
    2: {        
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],        
        "apcs": [
            {
                "apcs_ident": 2,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [
            {
                "date": date(2023, 10, 1),
                "snomedct_code": "5913000",
            },
            {
                "date": date(2024, 7, 1),
                "snomedct_code": "5913000",
            },
        ],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 1,
            "number_of_hip_gp_events": 2,
            "candidate_hip_date_1": date(2024, 6, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_prior_gp_count_6m_1": 0,
            "candidate_hip_has_prior_fracture_6m_1": False,
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_date_2": None,
            "candidate_hip_passes_6m_rule_2": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # The earlier hospital admission occurred during an excluded wave,
    # but it should still count in the six-month lookback.
    3: {        
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 3,
                "admission_date": date(2021, 10, 15),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 4,
                "admission_date": date(2022, 1, 15),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 1,
            "number_of_hip_gp_events": 0,
            "candidate_hip_date_1": date(2022, 1, 15),
            "candidate_hip_prior_hospital_count_6m_1": 1,
            "candidate_hip_prior_gp_count_6m_1": 0,
            "candidate_hip_has_prior_fracture_6m_1": True,
            "candidate_hip_passes_6m_rule_1": False,
            "candidate_hip_date_2": None,
            "candidate_hip_passes_6m_rule_2": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # The first candidate fails because of a recent GP event.
    # The second candidate occurs after a six-month fracture-free interval.
    4: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 5,
                "admission_date": date(2023, 12, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 6,
                "admission_date": date(2024, 8, 15),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [
            {
                "date": date(2023, 10, 1),
                "snomedct_code": "5913000",
            },
        ],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 2,
            "number_of_hip_gp_events": 1,
            "candidate_hip_date_1": date(2023, 12, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_prior_gp_count_6m_1": 1,
            "candidate_hip_has_prior_fracture_6m_1": True,
            "candidate_hip_passes_6m_rule_1": False,
            "candidate_hip_date_2": date(2024, 8, 15),
            "candidate_hip_prior_hospital_count_6m_2": 0,
            "candidate_hip_prior_gp_count_6m_2": 0,
            "candidate_hip_has_prior_fracture_6m_2": False,
            "candidate_hip_passes_6m_rule_2": True,
            "candidate_hip_date_3": None,
            "candidate_hip_passes_6m_rule_3": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # Multiple APCS records on the same admission date should produce one
    # candidate date. A hip code in a secondary diagnosis position should
    # also be identified.
    5: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 7,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||K219,S720",
            },
            {
                "apcs_ident": 8,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 9,
                "admission_date": date(2025, 1, 1),
                "all_diagnoses": "||S721",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 3,
            "number_of_hip_gp_events": 0,
            "candidate_hip_date_1": date(2024, 6, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_prior_gp_count_6m_1": 0,
            "candidate_hip_has_prior_fracture_6m_1": False,
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_date_2": date(2025, 1, 1),
            "candidate_hip_prior_hospital_count_6m_2": 0,
            "candidate_hip_prior_gp_count_6m_2": 0,
            "candidate_hip_has_prior_fracture_6m_2": False,
            "candidate_hip_passes_6m_rule_2": True,
            "candidate_hip_date_3": None,
            "candidate_hip_passes_6m_rule_3": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # A hospital hip-fracture record exactly six months before the next
    # candidate is included in the lookback, so the later candidate fails.
    6: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 10,
                "admission_date": date(2024, 1, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 11,
                "admission_date": date(2024, 7, 1),
                "all_diagnoses": "||S721",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 2,
            "number_of_hip_gp_events": 0,
            "candidate_hip_date_1": date(2024, 1, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_has_prior_fracture_6m_1": False,
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_date_2": date(2024, 7, 1),
            "candidate_hip_prior_hospital_count_6m_2": 1,
            "candidate_hip_prior_gp_count_6m_2": 0,
            "candidate_hip_has_prior_fracture_6m_2": True,
            "candidate_hip_passes_6m_rule_2": False,
            "candidate_hip_date_3": None,
            "candidate_hip_passes_6m_rule_3": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # Eleven distinct candidate dates should populate the first ten date
    # columns and set the overflow flag.
    7: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 12,
                "admission_date": date(2022, 1, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 13,
                "admission_date": date(2022, 2, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 14,
                "admission_date": date(2022, 3, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 15,
                "admission_date": date(2022, 4, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 16,
                "admission_date": date(2022, 5, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 17,
                "admission_date": date(2022, 6, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 18,
                "admission_date": date(2022, 7, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 19,
                "admission_date": date(2022, 8, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 20,
                "admission_date": date(2022, 9, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 21,
                "admission_date": date(2022, 10, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 22,
                "admission_date": date(2022, 11, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 31,
                "admission_date": date(2022, 12, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 32,
                "admission_date": date(2023, 1, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 33,
                "admission_date": date(2023, 2, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 34,
                "admission_date": date(2023, 3, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 35,
                "admission_date": date(2023, 4, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 16,
            "number_of_hip_gp_events": 0,
            "candidate_hip_date_1": date(2022, 1, 1),
            "candidate_hip_date_15": date(2023, 3, 1),
            "has_more_than_15_candidate_hip_dates": True,
        },
    },

    # A GP hip-fracture record on the same date as the hospital admission
    # is not a prior event, so the candidate passes the six-month rule.
    8: {        
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 23,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [
            {
                "date": date(2024, 6, 1),
                "snomedct_code": "5913000",
            },
        ],
        "expected_in_population": True,
        "expected_columns": {
            "number_of_candidate_hip_admission_records": 1,
            "number_of_hip_gp_events": 1,
            "candidate_hip_date_1": date(2024, 6, 1),
            "candidate_hip_prior_hospital_count_6m_1": 0,
            "candidate_hip_prior_gp_count_6m_1": 0,
            "candidate_hip_has_prior_fracture_6m_1": False,
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_date_2": None,
            "candidate_hip_passes_6m_rule_2": False,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # An unrelated admission inside the study period and a hip-fracture
    # admission after the study end do not place the patient in the population.
    9: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2018, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 24,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||K219",
            },
            {
                "apcs_ident": 25,
                "admission_date": date(2026, 2, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [],
        "expected_in_population": False,
    },

    # The first admission is at age 49. The later admission is at age 50
    # and becomes the first candidate.
    10: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1974, 9, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2020, 1, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 26,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 27,
                "admission_date": date(2025, 6, 1),
                "all_diagnoses": "||S721",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "candidate_hip_date_1": date(2025, 6, 1),
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_age_1": 50,
            "candidate_hip_age_eligible_1": True,
            "candidate_hip_has_6m_registration_1": True,
            "candidate_hip_is_eligible_index_1": True,
            "candidate_hip_date_2": None,

            "has_more_than_15_candidate_hip_dates": False,
        },
    },
        
    # The patient has less than six months' registration at the first
    # candidate date but sufficient registration at the second candidate date.
    11: {
        "patients": {
            "sex": "female",
            "date_of_birth": date(1960, 1, 1),
        },
        "practice_registrations": [
            {
                "start_date": date(2024, 3, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 28,
                "admission_date": date(2024, 5, 1),
                "all_diagnoses": "||S720",
            },
            {
                "apcs_ident": 29,
                "admission_date": date(2024, 12, 1),
                "all_diagnoses": "||S721",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "candidate_hip_date_1": date(2024, 5, 1),
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_age_eligible_1": True,
            "candidate_hip_has_6m_registration_1": False,
            "candidate_hip_is_eligible_index_1": False,

            "candidate_hip_date_2": date(2024, 12, 1),
            "candidate_hip_prior_hospital_count_6m_2": 0,
            "candidate_hip_passes_6m_rule_2": True,
            "candidate_hip_age_eligible_2": True,
            "candidate_hip_has_6m_registration_2": True,
            "candidate_hip_is_eligible_index_2": True,

            "has_more_than_15_candidate_hip_dates": False,
        },
    },

    # A patient who is exactly 50 and has exactly six months of continuous
    # registration on the candidate date meets both eligibility criteria.
    12: {
        "patients": {
            "date_of_birth": date(1974, 6, 1),
            "sex": "male",
        },
        "practice_registrations": [
            {
                "start_date": date(2023, 12, 1),
                "end_date": None,
                "practice_pseudo_id": 100,
            },
        ],
        "addresses": [
            {
                "address_id": 12,
                "start_date": date(2023, 1, 1),
                "end_date": None,
                "care_home_is_potential_match": False,
            },
        ],
        "apcs": [
            {
                "apcs_ident": 30,
                "admission_date": date(2024, 6, 1),
                "all_diagnoses": "||S720",
            },
        ],
        "clinical_events": [],
        "expected_in_population": True,
        "expected_columns": {
            "candidate_hip_date_1": date(2024, 6, 1),
            "candidate_hip_passes_6m_rule_1": True,
            "candidate_hip_age_1": 50,
            "sex": "male",
            "candidate_hip_practice_1": 100,
            "candidate_hip_care_home_1": "not_care_home",
            "candidate_hip_age_eligible_1": True,
            "candidate_hip_has_6m_registration_1": True,
            "candidate_hip_is_eligible_index_1": True,
            "has_more_than_15_candidate_hip_dates": False,
        },
    },
}

# ehrQL assurance requires every patient to provide every referenced table.
# Most existing hip scenarios do not need an address record, so supply an
# empty address table unless the scenario defines one explicitly.
for patient in test_data.values():
    patient.setdefault("addresses", [])

# Reuse a qualifying diagnosis to isolate age and recorded-sex exclusions.
for key, birth, sex in [(9901, date(1924, 1, 1), "male"),
                        (9902, date(1960, 1, 1), "unknown")]:
    test_data[key] = {
        "patients": {"date_of_birth": birth, "sex": sex},
        "practice_registrations": [dict(test_data[1]["practice_registrations"][0])],
        "clinical_events": [],
        "addresses": [],
        "apcs": [dict(test_data[1]["apcs"][0], apcs_ident=key)],
        "expected_in_population": False,
    }
