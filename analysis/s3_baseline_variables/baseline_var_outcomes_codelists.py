from ehrql import codelist_from_csv

# -------------------------------------------------------------------------------------------------
# Read in codelists 
# -------------------------------------------------------------------------------------------------

# # Xi's ethnicity codes
# ethnicity_snomed = codelist_from_csv(
#     "local_codelists/user-xixiong-ethnicity-with-class.csv",
#     column = "code",
#     category_column = "class",
# )

ethnicity_snomed = codelist_from_csv(
    "codelists/opensafely-ethnicity-snomed-0removed.csv",
    column = "code",
    category_column = "Grouping_6",
)

bmi_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-bmival_cod.csv",
    column = "code",
)

corticosteroid_dmd = codelist_from_csv(
    "local_codelists/user-xixiong-oral-systemic-corticosteroids.csv",
    column = "code",
)

rheum_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-rarth_cod.csv",
    column = "code",
)

sle_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-slupus_cod.csv",
    column = "code",
)

hip_fracture_icd = codelist_from_csv(
    "local_codelists/hip-fracture-incident-icd10-md.csv",
    column="code",
)

hip_fracture_snomed = codelist_from_csv(
    "local_codelists/hip-fracture-incident-snomed-pm.csv",
    column="code",
)

vertebral_fracture_icd = codelist_from_csv(
    "local_codelists/vertebral-fracture-incident-icd10-xi.csv",
    column="code",
)

vertebral_fracture_snomed = codelist_from_csv(
    "local_codelists/vertebral-fracture-incident-snomed-pm.csv",
    column="code",
)

wrist_fracture_icd = codelist_from_csv(
    "local_codelists/wrist-fracture-incident-icd10-xi.csv",
    column="code",
)

wrist_fracture_snomed = codelist_from_csv(
    "local_codelists/wrist-fracture-incident-snomed-xi.csv",
    column="code",
)

prox_humerus_fracture_icd = codelist_from_csv(
    "local_codelists/prox-humerus-fracture-incident-icd10-xi.csv",
    column="code",
)

prox_humerus_fracture_snomed = codelist_from_csv(
    "local_codelists/prox-humerus-fracture-incident-snomed-xi.csv",
    column="code",
)

alendronic_acid_dmd = codelist_from_csv(
    "codelists/opensafely-alendronic-acid.csv",
    column="code",
)

ibandronic_acid_dmd = codelist_from_csv(
    "codelists/opensafely-ibandronic-acid.csv",
    column="code",
)

risedronate_dmd = codelist_from_csv(
    "codelists/opensafely-risedronate.csv",
    column="code",
)

zoledronic_acid_dmd = codelist_from_csv(
    "codelists/opensafely-zoledronic-acid.csv",
    column="code",
)

denosumab_dmd = codelist_from_csv(
    "local_codelists/user-xixiong-denosumab-for-osteoporosis.csv",
    column="code",
)

raloxifene_dmd = codelist_from_csv(
    "local_codelists/user-xixiong-raloxifene.csv",
    column="code",
)

teriparatide_dmd = codelist_from_csv(
    "codelists/opensafely-teriparatide.csv",
    column="code",
)

romosozumab_dmd = codelist_from_csv(
    "local_codelists/user-xixiong-romosozumab.csv",
    column="code",
)

osteoporosis_medicines_dmd = (
    alendronic_acid_dmd 
    + ibandronic_acid_dmd 
    + risedronate_dmd 
    + zoledronic_acid_dmd 
    + denosumab_dmd
    + raloxifene_dmd
    + teriparatide_dmd
    + romosozumab_dmd
)

fh_parental_hip_fracture_snomed = codelist_from_csv(
    "codelists/opensafely-parental-history-of-hip-fracture.csv",
    column="code",
)

fh_parental_osteoporosis_snomed = codelist_from_csv(
    "local_codelists/user-xixiong-parental-history-of-osteoporosis.csv",
    column="code",
)

fh_parental_hip_fracture_osteoporosis_snomed = (
    fh_parental_hip_fracture_snomed
    + fh_parental_osteoporosis_snomed
)

alcohol_snomed_class = codelist_from_csv(
    "local_codelists/user-xixiong-alcohol-with-class.csv",
    column="code",
    category_column = "class",
)

alcohol_snomed_unit = codelist_from_csv(
    "local_codelists/user-xixiong-alcohol-with-class.csv",
    column="code",
    category_column = "unit",
)

smoking_snomed_class = codelist_from_csv(
    "local_codelists/user-xixiong-smoking-with-class-modified.csv",
    column="code",
    category_column = "mod_class",
)

smoking_snomed_unit = codelist_from_csv(
    "local_codelists/user-xixiong-smoking-with-class-modified.csv",
    column="code",
    category_column = "mod_unit",
)
