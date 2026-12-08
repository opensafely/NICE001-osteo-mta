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
    category_column = "Label_6",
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

# ------------------------------------------------------------------------------
# eFI
# ------------------------------------------------------------------------------

efi_activity_limitation_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-activity-limiation.csv",
    column="code",)

efi_anaemia_haematinic_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-anaemia-and-haematinic-deficiency.csv",
    column="code",)

efi_arthritis_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-arthritis.csv",
    column="code",)

efi_af_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-atrial-fibrillation.csv",
    column="code",)

efi_cerebrovascular_disease_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-cerebrovascular-disease.csv",
    column="code",)

efi_ckd_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-chronic-kidney-disease.csv",
    column="code",)

efi_diabetes_snomed = codelist_from_csv(
    "codelists/opensafely-diabetes-snomed.csv",
    column="id",)

efi_dizziness_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-dizziness.csv",
    column="code",)

efi_dyspnoea_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-dyspnoea.csv",
    column="code",)

efi_falls_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-falls.csv",
    column="code",)

efi_foot_prob_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-foot-problems.csv",
    column="code",)

efi_fragility_frac_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-fragility-fracture.csv",
    column="code",) 

efi_hearing_impairment_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-hearing-impairment.csv",
    column="code",) 

efi_hf_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-heart-failure.csv",
    column="code",) 

efi_heart_valve_disease_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-heart-valve-disease.csv",
    column="code",) 

efi_housebound_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-housebound.csv",
    column="code",) 

efi_hypertension_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-hypertension.csv",
    column="code",) 

efi_hypotension_syncope_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-hypertensionsyncope.csv",
    column="code",) 

efi_ihd_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-ischaemic-heart-disease.csv",
    column="code",) 

efi_memory_prob_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-memory-and-cognitive-problems.csv",
    column="code",) 

efi_mobility_prob_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-mobility-and-transfer-problems.csv",
    column="code",) 

efi_osteoporosis_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-osteoporosis.csv",
    column="code",) 

efi_parkinsonism_tremor_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-parkinsonism-and-tremor.csv",
    column="code",) 

efi_peptic_ulcer_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-peptic-ulcer.csv",
    column="code",) 

efi_pvd_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-peripheral-vascular-disease.csv",
    column="code",) 

efi_needs_care_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-requirement-for-care.csv",
    column="code",) 

efi_resp_disease_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-respiratory-disease.csv",
    column="code",) 

efi_skin_ulcer_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-skin-ulcer.csv",
    column="code",) 

efi_sleep_disturbance_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-sleep-disturbance.csv",
    column="code",)

efi_social_vulnerability_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-social-vulnerability.csv",
    column="code",)

efi_thyroid_disease_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-thyroid-disease.csv",
    column="code",)

efi_urinary_incontinence_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-urinary-incontinence.csv",
    column="code",)

efi_urinary_disease_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-urinary-system-disease.csv",
    column="code",)

efi_visual_impairment_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-visual-impairment.csv",
    column="code",)

efi_weight_loss_anorexia_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-weight-loss-and-anorexia.csv",
    column="code",)

# FRAILTY LISTS - NUMERIC
efi_barthel_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-barthel-index.csv",
    column="code",)

efi_haem1 = codelist_from_csv(
    "codelists/user-gseghezzo-haemoglobin-estimation-1.csv",
    column="code",)

efi_haem2 = codelist_from_csv(
    "codelists/user-gseghezzo-haemoglobin-estimation-2.csv",
    column="code",)

efi_haemoglobin_snomed = (
    efi_haem1 
    + efi_haem2
)

efi_af1 = codelist_from_csv(
    "codelists/user-gseghezzo-afib-numeric-1.csv",
    column="code",)

efi_af2 = codelist_from_csv(
    "codelists/user-gseghezzo-afib-numeric-2.csv",
    column="code",)

efi_af3 = codelist_from_csv(
    "codelists/user-gseghezzo-afib-numeric-3.csv",
    column="code",)

efi_af4 = codelist_from_csv(
    "codelists/user-gseghezzo-afib-numeric-4.csv",
    column="code",)

efi_af5 = codelist_from_csv(
    "codelists/user-gseghezzo-afib-numeric-5.csv",
    column="code",)

efi_chads_snomed = (
    efi_af1
    + efi_af2
    + efi_af3
    + efi_af4
    + efi_af5
)

efi_creatinine_snomed = codelist_from_csv(
    "codelists/user-bangzheng-creatinine-value.csv",
    column="code",)

efi_urine_acr_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-urine-albumincreatinine-ratio-ckd.csv",
    column="code",)

# efi_gfr = codelist_from_csv(
#     "codelists/user-gseghezzo-glomerular-filtration-rate-ckd.csv",
#     column="code",)

# efi_albumin_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-albumin-level-ckd.csv",
#     column="code",)

# efi_urinema_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-microalbumin-level-ckd.csv",
#     column="code",)

# efi_urine_protein_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-protein-level-ckd.csv",
#     column="code",)

# efi_urine_totprotein_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-total-protein.csv",
#     column="code",)

# efi_urine_pcindex_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-proteincreatinine-index-ckd.csv",
#     column="code",)

# efi_urine_pcratio_snomed = codelist_from_csv(
#     "codelists/user-gseghezzo-urine-proteincreatinine-ratio.csv",
#     column="code",)

efi_falls_n_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-falls-numeric.csv",
    column="code",)

efi_sys_bp_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-systolic-hypertension-numeric.csv",
    column="code",)

efi_dias_bp_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-diastolic-hypertension-numeric.csv",
    column="code",)

efi_6cit_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-six-item-cog-test.csv",
    column="code",)

efi_hip_dxa_tscore_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-hip-dxa-tscore.csv",
    column="code",)

efi_abpi_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-ankle-pressure-index.csv",
    column="code",)

efi_copd_exacerbations_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-copd-exacerbations-numeric.csv",
    column="code",)

efi_tsh_level = codelist_from_csv(
    "codelists/user-gseghezzo-tsh-level.csv",
    column="code",)

efi_serum_tsh_level = codelist_from_csv(
    "codelists/user-gseghezzo-serum-tsh-level.csv",
    column="code",)

efi_tsh_snomed = (
    efi_tsh_level
    + efi_serum_tsh_level
)

efi_must_snomed = codelist_from_csv(
    "codelists/user-gseghezzo-malnutrition-tool-score.csv",
    column="code",)

efi_bnf_ch1to15_dmd = codelist_from_csv(
    "local_codelists/user-vkam-bnf-chapters-1-to-15-5a8923ab-dmd-class.csv",
    column="dmd_id",
    category_column="bnf_chemical_substance")

mildfrailty_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-mildfrailty_cod.csv",
    column="code",
    category_column="term")

modfrailty_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-modfrailty_cod.csv",
    column="code",
    category_column="term")

sevfrailty_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-sevfrailty_cod.csv",
    column="code",
    category_column="term")

frailty_snomed = (
    mildfrailty_snomed
    + modfrailty_snomed
    + sevfrailty_snomed
)

efi_score_snomed = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-efi_cod.csv",
    column="code",)