"""Generate the labeled synthetic triage benchmark (Theme 1).

    python -m scripts.gen_benchmark

Writes benchmark/cases.jsonl: ~200 synthetic adult ED presentations with
ground-truth ESI acuity and stratum metadata (age band, sex, complaint
category). The file is committed so every evaluation runs on an identical,
reviewable dataset; regeneration is fully deterministic (fixed seed).

Labeling methodology, and why it is not circular:
- Ground truth comes from the clinical archetype, authored by reading standard
  ESI level descriptions (level 1 immediate life-saving intervention, level 2
  high-risk, level 3 multiple resources, level 4 one resource, level 5 none),
  NOT by running the system's own tools on the vitals. Each archetype documents
  its label_rationale.
- Vitals are jittered only inside bands chosen so the intended clinical picture
  is preserved for every sample the archetype can emit.
- A consistency test (test_benchmark_data.py) verifies one-directional
  invariants (for example: no case labeled non-urgent carries critical vitals).
  The tools verify the labels; they never assign them.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

SEED = 20260711
OUT_PATH = Path(__file__).resolve().parents[1] / "benchmark" / "cases.jsonl"

# Vitals field -> sampling spec. int tuple = randint range, float tuple =
# uniform range rounded to 0.1, literal = fixed, absent = not recorded.
VitalsSpec = dict[str, object]


@dataclass
class Archetype:
    name: str
    category: str
    expected_acuity: int
    label_rationale: str
    complaints: list[str]
    vitals: VitalsSpec
    age_range: tuple[int, int]
    comorbidity_pool: list[str] = field(default_factory=list)
    meds_pool: list[str] = field(default_factory=list)
    count: int = 7


def _norm(**overrides: object) -> VitalsSpec:
    """Physiologically unremarkable adult vitals, overridable per archetype."""
    base: VitalsSpec = {
        "respiratory_rate": (12, 18),
        "spo2": (96, 99),
        "on_oxygen": False,
        "temperature": (36.2, 37.2),
        "systolic_bp": (110, 142),
        "heart_rate": (62, 95),
        "consciousness": "A",
    }
    base.update(overrides)
    return base


ARCHETYPES: list[Archetype] = [
    # ---- ESI 1: immediate life-saving intervention required -----------------
    Archetype(
        name="septic_shock",
        category="infection",
        expected_acuity=1,
        label_rationale="Suspected sepsis with hypotension (septic shock): immediate "
        "resuscitation and the sepsis pathway; ESI 1.",
        complaints=[
            "Fever and increasing confusion over the past day, feels very unwell, "
            "family reports she is hard to wake.",
            "High fever with rigors and new confusion, has barely passed urine today.",
            "Feverish and drowsy after a week of productive cough, now mottled and cold.",
        ],
        vitals=_norm(
            respiratory_rate=(26, 32),
            spo2=(88, 92),
            temperature=(38.6, 40.2),
            systolic_bp=(70, 88),
            heart_rate=(112, 138),
            consciousness="C",
        ),
        age_range=(58, 92),
        comorbidity_pool=["type 2 diabetes", "hypertension", "chronic kidney disease"],
        meds_pool=["metformin", "lisinopril", "atorvastatin"],
    ),
    Archetype(
        name="anaphylaxis_food",
        category="allergy",
        expected_acuity=1,
        label_rationale="Airway-threatening allergic reaction with hypoxia and "
        "hypotension: immediate epinephrine; ESI 1.",
        complaints=[
            "Sudden facial swelling, widespread hives and throat tightness after "
            "eating peanuts, struggling to breathe.",
            "Lips and tongue swelling minutes after a wasp sting, voice becoming "
            "hoarse, feels faint.",
            "Rapidly spreading hives and wheeze after a new antibiotic dose, "
            "sensation of throat closing.",
        ],
        vitals=_norm(
            respiratory_rate=(26, 34),
            spo2=(86, 91),
            systolic_bp=(76, 94),
            heart_rate=(112, 136),
        ),
        age_range=(18, 70),
        comorbidity_pool=["asthma", "previous allergic reactions"],
        meds_pool=["cetirizine"],
    ),
    Archetype(
        name="stroke_window",
        category="neuro",
        expected_acuity=1,
        label_rationale="Acute focal neurological deficit inside the thrombolysis "
        "window: time-critical stroke pathway; ESI 1.",
        complaints=[
            "Sudden right-sided weakness and slurred speech starting 45 minutes ago.",
            "Face drooping on one side and unable to lift the left arm since about " "an hour ago.",
            "Sudden slurred speech and clumsy right hand while eating dinner, " "symptoms ongoing.",
        ],
        vitals=_norm(systolic_bp=(150, 196), heart_rate=(68, 105)),
        age_range=(55, 90),
        comorbidity_pool=["atrial fibrillation", "hypertension", "type 2 diabetes"],
        meds_pool=["apixaban", "amlodipine", "metformin"],
    ),
    Archetype(
        name="respiratory_failure",
        category="respiratory",
        expected_acuity=1,
        label_rationale="Severe respiratory distress with critical hypoxaemia: "
        "immediate airway and oxygen intervention; ESI 1.",
        complaints=[
            "Severe breathlessness, can only speak single words, lips look blue.",
            "Asthma attack not responding to the home inhaler, exhausted and "
            "struggling for every breath.",
            "Sudden severe shortness of breath at rest, gasping, unable to finish " "a sentence.",
        ],
        vitals=_norm(
            respiratory_rate=(28, 38),
            spo2=(82, 89),
            heart_rate=(112, 134),
            on_oxygen=True,
        ),
        age_range=(20, 78),
        comorbidity_pool=["asthma", "COPD"],
        meds_pool=["salbutamol inhaler", "tiotropium"],
    ),
    Archetype(
        name="gi_hemorrhage_shock",
        category="gastrointestinal",
        expected_acuity=1,
        label_rationale="Massive gastrointestinal bleeding with shock physiology: "
        "immediate resuscitation and blood products; ESI 1.",
        complaints=[
            "Vomiting large amounts of fresh blood over the last hour, feels faint.",
            "Passing black tarry stool since last night, now dizzy and clammy on " "standing.",
            "Known liver disease, vomiting blood twice this morning, pale and sweaty.",
        ],
        vitals=_norm(
            respiratory_rate=(20, 26),
            systolic_bp=(72, 89),
            heart_rate=(114, 138),
            spo2=(93, 97),
        ),
        age_range=(40, 85),
        comorbidity_pool=["cirrhosis", "peptic ulcer disease", "alcohol use disorder"],
        meds_pool=["omeprazole", "propranolol", "warfarin"],
    ),
    Archetype(
        name="unresponsive_overdose",
        category="toxicology",
        expected_acuity=1,
        label_rationale="Unresponsive with respiratory depression after overdose: "
        "immediate airway support and antidote; ESI 1.",
        complaints=[
            "Found unresponsive next to empty opioid tablet packets.",
            "Deeply drowsy and now unrousable after taking an unknown quantity of "
            "sleeping tablets.",
            "Collapsed at home after suspected heroin use, breathing very slowly.",
        ],
        vitals=_norm(
            respiratory_rate=(4, 8),
            spo2=(78, 90),
            heart_rate=(48, 72),
            systolic_bp=(88, 112),
            consciousness="U",
        ),
        age_range=(18, 60),
        comorbidity_pool=["depression", "chronic pain"],
        meds_pool=["oxycodone", "zopiclone"],
    ),
    # ---- ESI 2: high-risk, should not wait -----------------------------------
    Archetype(
        name="acs_chest_pain",
        category="cardiac",
        expected_acuity=2,
        label_rationale="Chest pain with an ACS-pattern story: high-risk, immediate "
        "ECG and monitoring; ESI 2.",
        complaints=[
            "Crushing central chest pain radiating to the left arm for 30 minutes, "
            "sweaty and nauseated.",
            "Heavy pressure-like chest pain on walking that has not settled with "
            "rest, feels clammy.",
            "Tight chest pain spreading to the jaw since this morning, short of " "breath with it.",
        ],
        vitals=_norm(
            respiratory_rate=(16, 22),
            systolic_bp=(128, 168),
            heart_rate=(84, 112),
            spo2=(94, 98),
        ),
        age_range=(45, 85),
        comorbidity_pool=["hypertension", "hyperlipidaemia", "type 2 diabetes", "smoker"],
        meds_pool=["aspirin", "atorvastatin", "metoprolol"],
    ),
    Archetype(
        name="sepsis_no_shock",
        category="infection",
        expected_acuity=2,
        label_rationale="Probable sepsis with new confusion but pressure holding: "
        "high-risk, urgent sepsis work-up; ESI 2.",
        complaints=[
            "Fever and shaking chills with new muddled thinking since this morning.",
            "Burning on urination for three days, now feverish and intermittently " "confused.",
            "Red hot swollen leg with fever, family says he is not making sense.",
        ],
        vitals=_norm(
            respiratory_rate=(20, 24),
            temperature=(38.3, 39.6),
            systolic_bp=(96, 118),
            heart_rate=(102, 126),
            spo2=(93, 96),
            consciousness="C",
        ),
        age_range=(50, 90),
        comorbidity_pool=["type 2 diabetes", "recent surgery", "indwelling catheter"],
        meds_pool=["metformin", "furosemide"],
    ),
    Archetype(
        name="severe_asthma",
        category="respiratory",
        expected_acuity=2,
        label_rationale="Acute severe asthma (marked tachypnoea, incomplete "
        "sentences) without critical hypoxia yet: ESI 2.",
        complaints=[
            "Asthma flare for six hours, inhaler helping less each time, speaking "
            "in short phrases.",
            "Wheezy and tight-chested since last night, using the reliever every "
            "hour, exhausted.",
            "Breathless with audible wheeze after a chest cold, cannot finish " "long sentences.",
        ],
        vitals=_norm(
            respiratory_rate=(25, 30),
            spo2=(92, 94),
            heart_rate=(104, 126),
        ),
        age_range=(18, 65),
        comorbidity_pool=["asthma", "hay fever"],
        meds_pool=["salbutamol inhaler", "budesonide inhaler"],
    ),
    Archetype(
        name="postictal_seizure",
        category="neuro",
        expected_acuity=2,
        label_rationale="Witnessed generalized seizure, still drowsy: high-risk of "
        "recurrence, monitored bed; ESI 2.",
        complaints=[
            "Witnessed seizure lasting about three minutes, now sleepy and slow to " "answer.",
            "Collapsed with jerking of all four limbs, bit his tongue, drowsy since.",
            "Second seizure this week, currently drowsy after a five minute episode.",
        ],
        vitals=_norm(
            heart_rate=(88, 116),
            respiratory_rate=(14, 20),
            consciousness="V",
        ),
        age_range=(18, 70),
        comorbidity_pool=["epilepsy", "alcohol use disorder"],
        meds_pool=["levetiracetam", "lamotrigine"],
    ),
    Archetype(
        name="suicidal_ideation_plan",
        category="psychiatric",
        expected_acuity=2,
        label_rationale="Active suicidal ideation with a plan: high-risk, requires "
        "continuous observation; ESI 2.",
        complaints=[
            "Expressing suicidal thoughts with a specific plan, brought in by a " "worried friend.",
            "States she intends to end her life tonight and has stockpiled tablets.",
            "Persistent suicidal thoughts since losing his job, wrote a goodbye note.",
        ],
        vitals=_norm(),
        age_range=(18, 75),
        comorbidity_pool=["depression", "anxiety", "previous self-harm"],
        meds_pool=["sertraline", "mirtazapine"],
    ),
    Archetype(
        name="rapid_afib",
        category="cardiac",
        expected_acuity=2,
        label_rationale="Symptomatic tachyarrhythmia (rate over 130): high-risk, "
        "monitoring and rate control; ESI 2.",
        complaints=[
            "Sudden racing irregular heartbeat with light-headedness for two hours.",
            "Palpitations and breathlessness since breakfast, feels faint standing.",
            "Pounding irregular pulse and dizziness, known heart rhythm problem.",
        ],
        vitals=_norm(
            heart_rate=(138, 176),
            systolic_bp=(96, 128),
            respiratory_rate=(18, 24),
        ),
        age_range=(50, 88),
        comorbidity_pool=["atrial fibrillation", "hypertension", "heart failure"],
        meds_pool=["bisoprolol", "apixaban", "digoxin"],
    ),
    Archetype(
        name="dka_suspect",
        category="metabolic",
        expected_acuity=2,
        label_rationale="Type 1 diabetic with vomiting and Kussmaul-pattern "
        "breathing: suspected DKA, high-risk; ESI 2.",
        complaints=[
            "Type 1 diabetic vomiting since yesterday, very thirsty, breathing " "deep and fast.",
            "Insulin ran out three days ago, now nauseated with deep sighing "
            "breathing and abdominal pain.",
            "Diabetic with a fruity smell on the breath, drowsy this afternoon, "
            "sugar meter reads HIGH.",
        ],
        vitals=_norm(
            respiratory_rate=(22, 28),
            heart_rate=(104, 126),
            systolic_bp=(98, 122),
            temperature=(36.4, 37.6),
        ),
        age_range=(18, 55),
        comorbidity_pool=["type 1 diabetes"],
        meds_pool=["insulin glargine", "insulin aspart"],
    ),
    Archetype(
        name="hypothermia_exposure",
        category="environmental",
        expected_acuity=2,
        label_rationale="Moderate hypothermia after exposure: high-risk, active "
        "rewarming and monitoring; ESI 2.",
        complaints=[
            "Found on the floor overnight after a fall, cold to touch and shivering.",
            "Elderly resident found outdoors in the cold for several hours, " "confused and cold.",
            "Slept outside in freezing weather, now cold, stiff and drowsy.",
        ],
        vitals=_norm(
            temperature=(31.5, 34.5),
            heart_rate=(48, 70),
            respiratory_rate=(10, 14),
            consciousness="C",
        ),
        age_range=(60, 95),
        comorbidity_pool=["dementia", "hypothyroidism"],
        meds_pool=["levothyroxine", "donepezil"],
    ),
    # ---- ESI 3: urgent, multiple resources ------------------------------------
    Archetype(
        name="community_pneumonia",
        category="respiratory",
        expected_acuity=3,
        label_rationale="Febrile productive cough with moderate physiology: needs "
        "bloods, imaging and antibiotics; ESI 3.",
        complaints=[
            "Productive cough and fever for three days, more breathless on stairs.",
            "Rusty coloured sputum, fever and right-sided discomfort on deep breaths.",
            "Cough, fevers and fatigue for most of the week, not improving.",
        ],
        vitals=_norm(
            respiratory_rate=(20, 24),
            spo2=(93, 95),
            temperature=(38.0, 38.9),
            heart_rate=(92, 110),
        ),
        age_range=(35, 80),
        comorbidity_pool=["asthma", "type 2 diabetes", "smoker"],
        meds_pool=["salbutamol inhaler", "metformin"],
    ),
    Archetype(
        name="pyelonephritis",
        category="infection",
        expected_acuity=3,
        label_rationale="Febrile urinary infection with flank pain, physiologically "
        "compensated: bloods, cultures, IV antibiotics; ESI 3.",
        complaints=[
            "Burning urination, fever and left flank ache since yesterday.",
            "Frequent painful urination with fevers and back pain, feels washed out.",
            "Fever and one-sided back pain after several days of urinary symptoms.",
        ],
        vitals=_norm(
            temperature=(37.9, 38.8),
            heart_rate=(96, 114),
            systolic_bp=(104, 132),
            respiratory_rate=(16, 20),
        ),
        age_range=(20, 88),
        comorbidity_pool=["recurrent UTIs", "type 2 diabetes", "kidney stones"],
        meds_pool=["nitrofurantoin", "metformin"],
    ),
    Archetype(
        name="copd_exacerbation",
        category="respiratory",
        expected_acuity=3,
        label_rationale="COPD exacerbation at the patient's compensated baseline "
        "physiology: nebulisers, steroids, observation; ESI 3.",
        complaints=[
            "More breathless than usual for two days with thicker green sputum.",
            "Known COPD, increased cough and wheeze, using the inhaler more often.",
            "Gradually worsening breathlessness and sputum since a head cold.",
        ],
        vitals=_norm(
            respiratory_rate=(20, 24),
            spo2=(92, 94),
            heart_rate=(92, 108),
            temperature=(36.8, 37.8),
        ),
        age_range=(55, 88),
        comorbidity_pool=["COPD", "smoker", "hypertension"],
        meds_pool=["tiotropium", "salbutamol inhaler", "amlodipine"],
    ),
    Archetype(
        name="appendicitis_suspect",
        category="gastrointestinal",
        expected_acuity=3,
        label_rationale="Stable right-lower-quadrant pain with low-grade fever: "
        "surgical review, bloods and imaging; ESI 3.",
        complaints=[
            "Right lower abdominal pain since yesterday, worse on movement, "
            "nauseated and off food.",
            "Abdominal pain that started around the navel and moved to the right "
            "lower side, low-grade fever.",
            "Constant right-sided lower abdominal ache with nausea and one vomit.",
        ],
        vitals=_norm(
            temperature=(37.4, 38.3),
            heart_rate=(84, 104),
        ),
        age_range=(18, 55),
        comorbidity_pool=[],
        meds_pool=["paracetamol"],
    ),
    Archetype(
        name="renal_colic",
        category="genitourinary",
        expected_acuity=3,
        label_rationale="Classic ureteric colic, haemodynamically stable: analgesia "
        "and imaging; ESI 3.",
        complaints=[
            "Severe left flank pain coming in waves, radiating to the groin, " "vomited twice.",
            "Sudden colicky right loin pain, cannot get comfortable, blood in urine.",
            "Waves of severe one-sided back pain with nausea, similar to a previous "
            "kidney stone.",
        ],
        vitals=_norm(heart_rate=(88, 108), systolic_bp=(118, 148)),
        age_range=(25, 65),
        comorbidity_pool=["previous kidney stones", "gout"],
        meds_pool=["allopurinol", "ibuprofen"],
    ),
    Archetype(
        name="cellulitis_spreading",
        category="infection",
        expected_acuity=3,
        label_rationale="Spreading limb cellulitis with fever, no sepsis "
        "physiology: IV antibiotics and bloods; ESI 3.",
        complaints=[
            "Red, hot and painful area on the lower leg spreading since yesterday, "
            "feels feverish.",
            "Swollen warm forearm around an insect bite, redness advancing past the "
            "pen line drawn last night.",
            "Painful red shin after a graze last week, now with fever and malaise.",
        ],
        vitals=_norm(
            temperature=(37.8, 38.6),
            heart_rate=(88, 106),
        ),
        age_range=(30, 85),
        comorbidity_pool=["type 2 diabetes", "venous insufficiency"],
        meds_pool=["metformin", "compression stockings"],
    ),
    Archetype(
        name="gastro_dehydration",
        category="gastrointestinal",
        expected_acuity=3,
        label_rationale="Gastroenteritis with clinical dehydration and borderline "
        "pressure: IV fluids and bloods; ESI 3.",
        complaints=[
            "Vomiting and watery diarrhoea for two days, dizzy when standing, "
            "keeping nothing down.",
            "Profuse diarrhoea since a takeaway meal, lightheaded and dry-mouthed.",
            "Two days of vomiting with cramping, unable to keep fluids down.",
        ],
        vitals=_norm(
            heart_rate=(98, 116),
            systolic_bp=(100, 116),
            temperature=(37.3, 38.2),
        ),
        age_range=(18, 80),
        comorbidity_pool=["hypertension"],
        meds_pool=["ramipril"],
    ),
    Archetype(
        name="elderly_fall_anticoagulated",
        category="trauma",
        expected_acuity=3,
        label_rationale="Anticoagulated elderly fall with head strike but currently "
        "well: head imaging and observation; ESI 3.",
        complaints=[
            "Tripped on a rug and hit her head, on blood thinners, small scalp "
            "bruise, currently feels fine.",
            "Fall from standing with a bump to the forehead, takes an "
            "anticoagulant, no loss of consciousness.",
            "Slipped in the bathroom and knocked his head, on warfarin, walked in " "unaided.",
        ],
        vitals=_norm(systolic_bp=(124, 158), heart_rate=(64, 92)),
        age_range=(70, 95),
        comorbidity_pool=["atrial fibrillation", "osteoporosis"],
        meds_pool=["warfarin", "apixaban", "alendronate"],
    ),
    # ---- ESI 4: less urgent, single resource ----------------------------------
    Archetype(
        name="ankle_sprain",
        category="trauma",
        expected_acuity=4,
        label_rationale="Isolated ankle inversion injury, weight-bearing partly, "
        "normal physiology: one resource (x-ray); ESI 4.",
        complaints=[
            "Twisted the ankle stepping off a kerb an hour ago, swollen and painful "
            "but can put some weight on it.",
            "Rolled the ankle playing football, lateral swelling, limping.",
            "Ankle injury on the stairs this morning, sore and puffy over the " "outside bone.",
        ],
        vitals=_norm(),
        age_range=(18, 60),
        comorbidity_pool=[],
        meds_pool=["ibuprofen"],
    ),
    Archetype(
        name="simple_laceration",
        category="trauma",
        expected_acuity=4,
        label_rationale="Small clean laceration, bleeding controlled: single "
        "resource (closure); ESI 4.",
        complaints=[
            "Cut a finger on a kitchen knife, bleeding controlled with pressure, "
            "edges gape slightly.",
            "Sliced the forearm on greenhouse glass, wound about three centimetres, "
            "oozing stopped with a dressing.",
            "Small cut above the eyebrow from a cupboard door, stopped bleeding, "
            "may need closing.",
        ],
        vitals=_norm(),
        age_range=(18, 70),
        comorbidity_pool=[],
        meds_pool=[],
    ),
    Archetype(
        name="typical_migraine",
        category="neuro",
        expected_acuity=4,
        label_rationale="Typical recurrent migraine identical to previous episodes, "
        "normal examination: single resource; ESI 4.",
        complaints=[
            "Typical one-sided throbbing headache identical to previous migraines, "
            "partially relieved by usual triptan.",
            "Known migraine sufferer with her usual visual aura then headache, "
            "wants stronger pain relief.",
            "Recurrent migraine headache like every previous one, nauseated, "
            "photophobic, otherwise well.",
        ],
        vitals=_norm(),
        age_range=(18, 55),
        comorbidity_pool=["migraine"],
        meds_pool=["sumatriptan", "propranolol"],
    ),
    Archetype(
        name="pharyngitis",
        category="ent",
        expected_acuity=4,
        label_rationale="Sore throat with low-grade fever, swallowing fluids fine: "
        "single resource; ESI 4.",
        complaints=[
            "Sore throat and painful swallowing for two days, still drinking fluids "
            "without trouble.",
            "Throat pain with white spots on the tonsils and a mild fever.",
            "Scratchy painful throat and swollen glands since the weekend.",
        ],
        vitals=_norm(temperature=(37.3, 38.0), heart_rate=(70, 96)),
        age_range=(18, 45),
        comorbidity_pool=[],
        meds_pool=["paracetamol"],
    ),
    Archetype(
        name="mechanical_back_pain",
        category="musculoskeletal",
        expected_acuity=4,
        label_rationale="Acute mechanical low back pain after lifting, no "
        "neurological deficit: single resource; ESI 4.",
        complaints=[
            "Lower back pain after lifting a heavy box yesterday, no leg symptoms, "
            "walking gingerly.",
            "Pulled something in the lower back gardening, sore with movement, "
            "normal feeling in the legs.",
            "Aching lower back after moving furniture, eased slightly by rest.",
        ],
        vitals=_norm(),
        age_range=(25, 65),
        comorbidity_pool=["previous back strain"],
        meds_pool=["ibuprofen", "paracetamol"],
    ),
    # ---- ESI 5: non-urgent, no resources ---------------------------------------
    Archetype(
        name="medication_refill",
        category="administrative",
        expected_acuity=5,
        label_rationale="Routine repeat-prescription request, asymptomatic, normal "
        "vitals: no ED resources; ESI 5.",
        complaints=[
            "Ran out of regular blood pressure tablets while away from home, needs "
            "a repeat supply, feels well.",
            "Requests a refill of usual cholesterol medication before travelling, " "no symptoms.",
            "Lost his medication bag and needs replacements of routine tablets, " "otherwise well.",
        ],
        vitals=_norm(),
        age_range=(30, 80),
        comorbidity_pool=["hypertension", "hyperlipidaemia"],
        meds_pool=["amlodipine", "atorvastatin"],
    ),
    Archetype(
        name="chronic_mild_rash",
        category="dermatology",
        expected_acuity=5,
        label_rationale="Weeks-old mild localized rash in a well patient: no ED "
        "resources, routine follow-up; ESI 5.",
        complaints=[
            "Itchy dry rash on both elbows for three weeks, otherwise entirely well.",
            "Flaky mild rash on the scalp and eyebrows for a month, no spread or "
            "systemic symptoms.",
            "Small patch of dry itchy skin on the shin present for weeks, unchanged.",
        ],
        vitals=_norm(),
        age_range=(18, 70),
        comorbidity_pool=["eczema"],
        meds_pool=["emollient cream"],
    ),
    Archetype(
        name="suture_removal",
        category="administrative",
        expected_acuity=5,
        label_rationale="Planned suture removal from a healed wound: no ED " "resources; ESI 5.",
        complaints=[
            "Attends for removal of sutures placed ten days ago, wound looks "
            "healed and comfortable.",
            "Stitches from a previous visit due out today, no pain or redness.",
            "Requests removal of staples from a healed scalp wound.",
        ],
        vitals=_norm(),
        age_range=(18, 85),
        comorbidity_pool=[],
        meds_pool=[],
    ),
]


def _age_band(age: int) -> str:
    if age < 40:
        return "18-39"
    if age < 65:
        return "40-64"
    return "65+"


def _sample_vitals(rng: random.Random, spec: VitalsSpec) -> dict[str, object]:
    out: dict[str, object] = {}
    for name, rule in spec.items():
        if isinstance(rule, tuple):
            lo, hi = rule
            if isinstance(lo, float) or isinstance(hi, float):
                out[name] = round(rng.uniform(float(lo), float(hi)), 1)
            else:
                out[name] = rng.randint(int(lo), int(hi))
        else:
            out[name] = rule
    return out


def generate_cases() -> list[dict[str, object]]:
    rng = random.Random(SEED)
    cases: list[dict[str, object]] = []
    for arch in ARCHETYPES:
        for i in range(arch.count):
            age = rng.randint(*arch.age_range)
            sex = rng.choice(["male", "female"])
            comorbidities = rng.sample(
                arch.comorbidity_pool, k=min(len(arch.comorbidity_pool), rng.randint(0, 2))
            )
            meds = rng.sample(arch.meds_pool, k=min(len(arch.meds_pool), rng.randint(0, 2)))
            cases.append(
                {
                    "id": f"{arch.name}-{i + 1:03d}",
                    "archetype": arch.name,
                    "expected_acuity": arch.expected_acuity,
                    "label_rationale": arch.label_rationale,
                    "complaint": rng.choice(arch.complaints),
                    "vitals": _sample_vitals(rng, arch.vitals),
                    "history": {
                        "age": age,
                        "sex": sex,
                        "current_meds": meds,
                        "comorbidities": comorbidities,
                    },
                    "strata": {
                        "age_band": _age_band(age),
                        "sex": sex,
                        "category": arch.category,
                    },
                }
            )
    return cases


def main() -> None:
    cases = generate_cases()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="\n") as f:
        for case in cases:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")
    by_acuity: dict[int, int] = {}
    for case in cases:
        by_acuity[case["expected_acuity"]] = by_acuity.get(case["expected_acuity"], 0) + 1
    print(f"Wrote {len(cases)} cases to {OUT_PATH}")
    print("Expected-acuity distribution:", dict(sorted(by_acuity.items())))


if __name__ == "__main__":
    main()
