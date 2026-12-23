# Interaction checks | development workspace only

Apply this change to a development branch from 739b86b with the original workflow.
Run the synthetic check first.

```bash
opensafely exec r:v3 Rscript test_stage4_pipeline.R --qa-interactions
```

This mode stops after the interaction checks. Use the existing development
workspace and inspect the planned dependencies. The two actions read existing
RDS inputs and the raw fracture estimate CSV internally. Select them separately
without forcing dependencies. If the plan includes regeneration, check the input
revision and file provenance first. Mixing results across cohorts invalidates
the comparison. Keep the outputs in the secure environment.

## Care home first

Select qa5_carehome_interactions. In qa5_fit_flags.csv compare original and
bootstrap separately for each site. The simple and interaction specifications
repeat the fit sequence with five matched-set resamples per model, using the
pilot seed. The two_way comparator uses the interaction model's exact resamples
and removes only the three-way term. No prediction curves are generated.
A bootstrap flag means at least one affected fit. The original pilot summary
includes prediction warnings too, so the two summaries can differ.

- possible_infinite means the warning text mentioned infinity, even if the final
  stored coefficient is finite. Check nonconvergence, singular and aliased too.
- interaction_warning, exposure_warning and three_way_warning use positions
  reported in standard survival warnings. A FALSE cannot rule out an implicated
  term when the warning did not identify the coefficient.
- If the interaction warns but the two-way model is stable, examine the need for
  the three-way term with the methods lead. This is a sensitivity check only.
- If both warn, examine event support and the other predictors before changing
  the interaction. Check fit_failed before interpreting any other flag.

## Fractures

Select qa4_fracture_interactions. This refits four same-site combinations and
both hip/vertebral cross-site combinations. Other pairs are outside this check.
Start with vertebral to vertebral, male (0), age 50–64, 0–12m. Check the later
period, female (1), older group and common-effect model for context.

1. In qa4_contrasts.csv, hr_reproduced should be TRUE for the simple and
   interaction rows. The check reconstructs log HR from model-matrix differences
   and coefficients and compares to the original emmeans result within 1e-6.
   FALSE calls for checking coding, contrast direction and input versions.
   NA means the comparison was unavailable or inapplicable. Agreement does not
   validate the model design or the underlying event definition.
2. Check qa4_fit_flags.csv. The standalone period indicator is constant across
   an event risk set. An alias limited to that main effect is different from a
   missing exposure or interaction coefficient.
3. The add_care_home fit adds baseline care-home residence to the interaction
   model on the same rows. care_home_shift flags an HR ratio outside 1/1.2 to
   1.2. This is an exploratory screen, not a model-selection rule.
4. Same-site events must occur strictly after the six-month exclusion. Cases
   and controls can leave follow-up earlier. The current extracts combine GP
   and hospital dates. They cannot distinguish a repeat code from a new
   fracture. If needed, review timing and source with a separate extraction.

## Event support and interpretation

In either support_flags table, support_review marks groups where either role
has fewer than ten distinct event people or fewer than ten distinct people
without a recorded event in that period. This diagnostic threshold is a choice
for investigation, not a disclosure rule or an automatic reason to exclude.
It uses original fitted rows only. Bootstrap samples may be sparser.
Exact role counts are highly sensitive. Review flags only inside Airlock.
No action changes the analysis models, eligibility or original outputs.
