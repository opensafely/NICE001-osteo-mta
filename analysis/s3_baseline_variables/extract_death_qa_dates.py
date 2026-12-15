"""One private lookup per distinct baseline patient, irrespective of index date."""
from pathlib import Path
from ehrql import create_dataset, table_from_file
from ehrql.tables.tpp import patients, ons_deaths

ids = table_from_file(Path("output/death_qa_ids.arrow"), columns={"included": int})
dataset = create_dataset()
dataset.define_population(ids.exists_for_patient())
dataset.gp_present = patients.exists_for_patient()
dataset.gp_death = patients.date_of_death
dataset.ons_death = ons_deaths.date
