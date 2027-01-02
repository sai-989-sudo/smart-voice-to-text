# Plan: trusted medicine data, possible conditions, and the problem to solve

Status: research and a proposal, 2 January 2027. Nothing here is built. No doctor or pharmacist has reviewed it.

"Opened" means the page or paper summary was read at its source. "Search only" means a search result was read, not the page.

## What the app uses today

| Part | What | Good enough? |
|---|---|---|
| Patient records and photos | MongoDB, started by the app, on this computer | Yes for one clinic computer. It has no sign-in, encryption or backup |
| Medicine names | 1,790 ingredients and about 205,000 brand names, from the Indian Medicine Dataset (MIT) | For names and strengths only. It is not an official source |
| Conditions and symptoms | 20,414 names from the Symptom and Human Disease Ontologies (CC0) | For finding names. It does not link symptoms to diseases |
| Speech | NVIDIA Parakeet, pretrained | English only |

**Database choice.** Keep MongoDB for patient records for now. Put medicine facts in a separate read-only SQLite file: one file, works offline,
and can be replaced as a whole when a source is updated. Move patient records to PostgreSQL when visits, patients, prescriptions and
several users must be linked.

## Trusted sources

| Source | Gives | May it be copied? | Checked |
|---|---|---|---|
| [openFDA drug labels](https://open.fda.gov/apis/drug/label/) | Uses, dose, who must not take it, warnings, interactions, pregnancy | Yes, CC0, except items marked otherwise | Opened |
| [WHO Essential Medicines List](https://list.essentialmeds.org/) | Essential medicines, with an export button | Yes, with credit (CC BY 3.0 IGO) | Opened |
| [MedlinePlus](https://medlineplus.gov/about/using/usingcontent/) | Plain-language health topics and medical tests | Topic summaries yes. Its licensed content no | Opened |
| [National List of Essential Medicines 2022](https://icmr.gov.in/icmrobject/custom_data/1720338777_report_nlem_2022_f_website.pdf) | India's essential medicines and strengths | Terms to be confirmed | Opened |
| [CDSCO lists of prohibited combinations](https://cdsco.gov.in/opencms/opencms/en/Drugs/FDC/) | Combinations banned in India | The website asks for permission. Gazette text may be freer: to be confirmed | Opened |
| [National Formulary of India 2026](https://ipc.gov.in/mandates/nfi/about-nfi.html) | The best Indian reference for dose and use | All rights reserved. Ask the Indian Pharmacopoeia Commission | Opened |
| [ICMR Standard Treatment Workflows](https://www.icmr.gov.in/standard-treatment-workflows-stws) | How common illnesses are treated in India, 197 linked PDFs | The PDF that was read says no copying without permission. Link only | Opened |
| DrugBank, [DDInter](https://ddinter2.scbdd.com/terms/) | Interactions | Non-commercial only. DrugBank academic downloads are paused | Opened |
| [DDXPlus](https://arxiv.org/abs/2205.09148) | 1.3 million invented patients, 49 conditions | CC BY | Search, and its copy on Hugging Face |
| [DISPLACE-M](https://arxiv.org/abs/2603.02813) | 55 hours of health worker conversations | Licence not found yet | Opened |

Not to be used: textbooks, college notes, pharmacy shop pages and blogs. They are copyrighted, or nobody checks them.

## Two tests made on 1 and 2 January 2027

These were one-time checks. Their scripts are not in this repository, so the numbers must not go into README.md.

1. **Do US labels cover Indian medicines?** Of the 200 ingredients found in the most Indian brand entries, 163 have a US label under the same name.
   A few of the 37 others only differ in spelling. Real gaps include aceclofenac, domperidone, nimesulide, etoricoxib, gliclazide,
   vildagliptin and ambroxol. So an Indian source is needed.
2. **Can banned combinations be spotted with today's brand list?** Not safely. All 156 entries of the August 2024 list could be read, but every
   ingredient was recognised in only 7. Our brand list keeps at most two ingredients for each product. One entry bans only the
   *injection* of mefenamic acid with paracetamol; matching by ingredients alone would have warned about 1,148 brand names.

## Possible conditions from symptoms

**Why not simply show a disease.** In a [review of 10 studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC9385087), symptom checkers put the right disease first in 19 to 38% of
cases. In a [trial with 1,298 people](https://pmc.ncbi.nlm.nih.gov/articles/PMC12920132), people helped by a language model did no better than people without it. In a
[trial with 44 doctors](https://doi.org/10.1101/2025.08.23.25334280) (a preprint), wrong suggestions lowered the score from 85% to 73%.

**What to build: "Worth considering", for the doctor only.**

1. Danger signs first, such as chest pain with sweating.
2. Questions that would separate the possibilities, such as "Any travel? Any rash?"
3. Up to five conditions in no order of chance, each with the patient's words for and against it, and a link to its source.
4. It never enters the record by itself, never suggests a medicine, and says when it does not know.

Rules checked by a doctor come first. Start with about 20 common conditions. A trained model is tried later beside the rules and shown only if it is
better on cases it has never seen.

**The law.** India's [2026 guidance on medical software](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf) counts software that aids diagnosis or informs about options as
medical device software. A student demo with invented patients is different from use in a clinic, which needs expert advice first.

## Training

Facts about medicines are **looked up, not trained**. A model can invent a dose; a table shows where it came from and can be corrected.

| Train | With | Test |
|---|---|---|
| Finding symptoms and medicines in text | The existing small spaCy model, plus new invented cases | New speakers and new cases |
| Ranking conditions, as an experiment | DDXPlus | Cases written by medical students. Right condition in the first five, and danger signs missed |
| Hindi and Telugu speech | Public speech data with a clear licence | Real speakers who were not in training |

This Mac (M1, 8 GB) can train the first two. The third needs a rented computer.

## The problem to solve

**"Nobody knows exactly what this patient is taking, and the patient goes home unsure."**

- Medicine lists: at one Indian hospital, 79 of 165 patients had discrepancies as they moved between wards (search only).
- Prescriptions: at 13 Indian centres, [475 of 4,838](https://pmc.ncbi.nlm.nih.gov/articles/PMC11050754) had deviations that could cause harm or extra cost.
- Taking medicines: about [48% of Indian patients with high blood pressure](https://doi.org/10.2174/0115734021377630250903105143) did not take them as advised. Studies ranged widely.
- Reasons include [not understanding the disease, forgetting, and cost](https://pmc.ncbi.nlm.nih.gov/articles/PMC8948385).
- Time: [half the world's people](https://doi.org/10.1136/bmjopen-2017-017902) get 5 minutes or less with a primary care doctor.

**The answer: one checked medicine list, and a slip the patient understands.** The patient speaks and shows the packs. The app joins brand names into
ingredients, asks about duplicates, allergies and differences, and the doctor confirms. The patient leaves with a slip in their own language: what it
is for, when to take it, what to stop, and when to come back. The patient then says it back, and the app shows the doctor any difference.
`backend/safety/teachback.py` already compares what a patient repeats with the plan.

## Order

1. **Medicine facts card** ([design](MEDICINE_FACTS.md)). US labels in SQLite, with source and date on every fact. The WHO list follows. "No trusted information found" when there is none.
2. **Read the medicine photos** and compare them with what was said.
3. **Patient slip and say-it-back**, in English first, then Hindi and Telugu checked by speakers of each language.
4. **Linked visits and corrections** to saved records.
5. **"Worth considering"** for 20 conditions, after a doctor has checked the rules.
6. **Indian checks:** banned combinations with the form of the medicine, and low-cost Jan Aushadhi medicines. Both need better data first.

## Needed from the owner

- A doctor or pharmacist, or a teacher at a medical or pharmacy college, to check content.
- Permission requests to the Indian Pharmacopoeia Commission and ICMR.
- 20 to 30 photos of medicine packs without patient names.
