"""Conservative, database-backed intent and term extraction for chat."""

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from models import FacilityService, HealthcareFacility


# This exact Bangla location form is present in the stored name_bangla for
# Savar Upazila Health Complex; it is a location alias, not a service alias.
VERIFIED_LOCATION_ALIASES: dict[str, tuple[str, ...]] = {
    "savar": ("\u09b8\u09be\u09ad\u09be\u09b0",),
}

# Conversational Bangla aliases are mapped only to the service labels specified
# for this feature. Facility results still require matching stored service rows.
VERIFIED_SERVICE_ALIASES: dict[str, str] = {
    "\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a4\u09c7 \u099a\u09be\u0987": "OPD",
    "\u09ac\u09b9\u09bf\u09b0\u09cd\u09ac\u09bf\u09ad\u09be\u0997": "OPD",
    "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb": "OPD",
    "\u09b8\u09be\u09a7\u09be\u09b0\u09a3 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "OPD",
    "\u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Pharmacy",
    "\u0993\u09b7\u09c1\u09a7 \u0995\u09c7\u09a8\u09be\u09b0 \u099c\u09be\u09df\u0997\u09be": "Pharmacy",
    "\u09b0\u0995\u09cd\u09a4 \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u0995\u09b0\u09be\u09ac": "Pathology",
    "\u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be-\u09a8\u09bf\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u09b9\u09df": "Pathology",
    "\u09aa\u09cd\u09af\u09be\u09a5\u09b2\u099c\u09bf": "Pathology",
    "\u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Ambulance",
    "\u09b0\u09cb\u0997\u09c0 \u09a8\u09c7\u0993\u09df\u09be\u09b0 \u0997\u09be\u09dc\u09bf": "Ambulance",
    "\u099c\u09b0\u09c1\u09b0\u09bf \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Emergency",
    "\u099c\u09b0\u09c1\u09b0\u09bf \u09ac\u09bf\u09ad\u09be\u0997": "Emergency",
}

FACILITY_CUES = (
    "hospital", "hospitals", "clinic", "clinics", "health center", "health centers",
    "health centre", "health centres", "healthcare facility", "healthcare facilities",
    "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2", "\u0995\u09cd\u09b2\u09bf\u09a8\u09bf\u0995", "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af \u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0",
    "\u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7",
)
NAVIGATION_CUES = (
    "where", "find", "available", "nearby", "near me", "around me",
    "\u0995\u09cb\u09a5\u09be\u09af\u09bc", "\u0995\u09cb\u09a5\u09be\u09df", "\u09aa\u09be\u0993\u09af\u09bc\u09be \u09af\u09be\u09ac\u09c7", "\u09aa\u09be\u0993\u09df\u09be \u09af\u09be\u09ac\u09c7",
    "\u0995\u09cb\u09a5\u09be\u09af\u09bc \u09aa\u09be\u09ac", "\u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "\u0995\u09be\u099b\u09be\u0995\u09be\u099b\u09bf",
    "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09af\u09bc", "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09df",
)
HEALTHCARE_OFFERING_CUES = (
    "service", "care", "treatment", "department", "specialist",
    "pediatric", "pediatrics", "child care", "children's care",
    "\u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be", "\u09b8\u09c7\u09ac\u09be", "\u09ac\u09bf\u09ad\u09be\u0997",
    "\u09b6\u09bf\u09b6\u09c1",
)
NEARBY_CUES = (
    "near me", "nearby", "around me", "\u0995\u09be\u099b\u09be\u0995\u09be\u099b\u09bf",
    "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09af\u09bc", "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09df",
)
BANGLA_CONJUNCTIONS = ("\u098f\u09ac\u0982", "\u0986\u09b0")

INFORMATIONAL_QUERY_CUES = (
    "what are", "what is", "causes of", "why does", "symptoms of", "signs of",
    "tell me about", "explain", "definition of",
    "লক্ষণ কী", "লক্ষণ কি", "কেন হয়", "কেন হয়", "কারণ কী", "কারণ কি",
    "সম্পর্কে জানতে", "ব্যাখ্যা",
)

CARE_SEEKING_CUES = (
    FACILITY_CUES
    + NAVIGATION_CUES
    + (
        "doctor", "treatment", "checkup", "specialist", "department",
        "visit", "consult", "should i go", "which hospital", "which department",
        "what should i do",
        "ডাক্তার", "দেখাব", "দেখাবো", "দেখাতে", "যাব", "নিয়ে যাব", "নিয়ে যাব",
        "চিকিৎসা", "বিভাগ", "কোথায়", "কোথায়", "কী করব", "কি করব",
    )
)

PERSONAL_SYMPTOM_CUES = (
    "i have", "i've", "i am having", "i'm having", "i feel", "i'm feeling",
    "having ", "experiencing ", "suffering from", "can't ", "cannot ",
    "my child", "my baby", "my mother", "my father",
    "আমার", "আমি", "বাচ্চার", "শিশুর", "মায়ের", "মায়ের", "বাবার", "রোগীর",
    "হচ্ছে", "করছে", "লাগছে", "দেখছি", "পড়ছে", "পড়ছে", "গেছে",
    "পারছি না", "পাচ্ছি না",
)

EMERGENCY_SYMPTOM_CUES = (
    "severe chest pain", "crushing chest pain", "chest pain and sweating",
    "chest pain with shortness of breath", "heart attack",
    "can't breathe", "cannot breathe", "difficulty breathing",
    "shortness of breath", "trouble breathing", "choking", "suffocating",
    "unconscious", "passed out", "fainted", "fainting",
    "seizure", "convulsion", "stroke", "paralysis", "face drooping",
    "slurred speech", "sudden weakness", "sudden numbness",
    "heavy bleeding", "severe bleeding", "uncontrolled bleeding",
    "vomiting blood", "coughing blood", "road accident", "severe burn",
    "poisoning", "poison", "overdose", "snake bite", "head injury",
    "anaphylaxis", "throat swelling", "pregnancy bleeding",
    "তীব্র বুকে ব্যথা", "প্রচণ্ড বুকে ব্যথা", "বুকে প্রচণ্ড ব্যথা", "বুকে তীব্র ব্যথা",
    "বুকে ব্যথা ও শ্বাসকষ্ট", "হার্ট অ্যাটাক",
    "শ্বাস নিতে পারছি না", "শ্বাস নিতে কষ্ট", "তীব্র শ্বাসকষ্ট", "প্রচণ্ড শ্বাসকষ্ট",
    "শ্বাসকষ্ট হচ্ছে", "শ্বাসকষ্ট", "দম বন্ধ হয়ে আসছে", "দম বন্ধ লাগছে",
    "অজ্ঞান হয়ে গেছে", "অজ্ঞান হয়ে গেছে", "জ্ঞান হারিয়েছে", "জ্ঞান হারিয়েছে",
    "অচেতন", "খিঁচুনি", "স্ট্রোক", "প্যারালাইসিস", "মুখ বেঁকে",
    "কথা জড়িয়ে যাচ্ছে", "কথা জড়িয়ে যাচ্ছে", "হাত পা অবশ",
    "প্রচুর রক্তপাত", "অতিরিক্ত রক্তপাত", "রক্তক্ষরণ বন্ধ হচ্ছে না",
    "রক্ত বমি", "বমির সাথে রক্ত", "কাশির সাথে রক্ত",
    "সড়ক দুর্ঘটনা", "সড়ক দুর্ঘটনা", "মাথায় আঘাত", "মাথায় আঘাত",
    "পুড়ে গেছে", "বিষ খেয়েছে", "বিষ খেয়েছে", "সাপে কেটেছে", "সাপে কামড়েছে",
    "গর্ভাবস্থায় রক্তপাত", "গর্ভাবস্থায় রক্তপাত", "প্রসব বেদনা", "প্রসব ব্যথা",
)

VAGUE_SYMPTOM_CUES = (
    "feel sick", "feeling sick", "feel unwell", "feeling unwell",
    "not feeling well", "i am sick", "i'm sick", "not well",
    "having pain", "in pain", "health issue", "health problem",
    "which department", "what department", "which doctor",
    "শরীর খারাপ", "শরীর ভালো নেই", "শরীর ভাল নেই",
    "ভালো লাগছে না", "ভাল লাগছে না", "অসুস্থ বোধ", "অসুস্থ লাগছে",
    "আমি অসুস্থ", "খুব অসুস্থ", "ব্যথা হচ্ছে", "ব্যাথা হচ্ছে",
    "সমস্যা হচ্ছে", "কোন বিভাগে", "কোন ডাক্তার",
)


@dataclass(frozen=True)
class SymptomMapping:
    department: str
    label_bn: str
    db_terms: tuple[str, ...]
    cues: tuple[str, ...]


SYMPTOM_MAPPINGS: tuple[SymptomMapping, ...] = (
    SymptomMapping(
        department="Cardiology",
        label_bn="হৃদরোগ বিভাগ",
        db_terms=("Cardiology", "Cardiac", "Heart"),
        cues=(
            "chest pain", "chest tightness", "chest pressure", "palpitation",
            "palpitations", "fast heartbeat", "irregular heartbeat",
            "heart problem", "heart pain", "high blood pressure", "hypertension",
            "বুকে ব্যথা", "বুক ব্যথা", "বুকে ব্যাথা", "বুক ব্যাথা",
            "বুকে চাপ", "বুক ধড়ফড়", "বুক ধড়ফড়", "হৃদরোগ",
            "হার্টের সমস্যা", "হার্ট ব্যথা", "উচ্চ রক্তচাপ", "প্রেসার বেড়ে", "প্রেসার বেড়ে",
        ),
    ),
    SymptomMapping(
        department="Diabetes & Endocrinology",
        label_bn="ডায়াবেটিস ও হরমোন বিভাগ",
        db_terms=("Diabetes & Endocrinology", "Endocrinology", "Diabetes", "Diabetology"),
        cues=(
            "diabetes", "blood sugar", "high sugar", "diabetic", "thyroid", "hormone",
            "ডায়াবেটিস", "ডায়াবেটিস", "সুগার বেড়ে", "সুগার বেড়ে",
            "রক্তে সুগার", "রক্তে শর্করা", "থাইরয়েড", "থাইরয়েড", "হরমোন",
        ),
    ),
    SymptomMapping(
        department="Ophthalmology",
        label_bn="চক্ষু বিভাগ",
        db_terms=("Ophthalmology", "Eye"),
        cues=(
            "eye pain", "eye problem", "eye problems", "blurry vision",
            "blurred vision", "vision loss", "red eye", "itchy eye",
            "eye infection", "cataract", "watery eye",
            "চোখের সমস্যা", "চোখে ব্যথা", "চোখ ব্যথা", "চোখ ব্যাথা",
            "চোখে ঝাপসা", "ঝাপসা দেখা", "ঝাপসা দেখছি", "চোখ লাল",
            "চোখে জ্বালাপোড়া", "চোখ জ্বালা", "চোখ দিয়ে পানি", "চোখ দিয়ে পানি",
            "চোখে কম দেখি", "ছানি",
        ),
    ),
    SymptomMapping(
        department="ENT & Head Neck Surgery",
        label_bn="নাক, কান ও গলা বিভাগ",
        db_terms=("ENT & Head Neck Surgery", "ENT", "Ear Nose Throat"),
        cues=(
            "ear pain", "earache", "hearing loss", "ear infection",
            "sore throat", "throat pain", "tonsil", "tonsillitis",
            "sinus", "sinusitis", "blocked nose", "nasal congestion", "hoarse voice",
            "কানে ব্যথা", "কান ব্যথা", "কান ব্যাথা", "কানে কম শুনি", "কান পাকা",
            "গলা ব্যথা", "গলা ব্যাথা", "গলায় ব্যথা", "টন্সিল", "টনসিল",
            "নাক বন্ধ", "সাইনাস", "সাইনোসাইটিস",
        ),
    ),
    SymptomMapping(
        department="Gynecology & Obstetrics",
        label_bn="স্ত্রী ও প্রসূতি বিভাগ",
        db_terms=("Gynecology & Obstetrics", "Gynecology", "Obstetrics", "Gynae", "Maternity"),
        cues=(
            "pregnancy", "pregnant", "antenatal", "maternity", "period pain",
            "irregular period", "menstrual", "pelvic pain", "gynecological",
            "গর্ভাবস্থা", "গর্ভবতী", "প্রসূতি", "মাতৃত্বকালীন",
            "মাসিকের সমস্যা", "অনিয়মিত মাসিক", "অনিয়মিত মাসিক",
            "মাসিকে ব্যথা", "তলপেটে ব্যথা", "সাদা স্রাব", "নারী রোগ",
        ),
    ),
    SymptomMapping(
        department="Pediatrics",
        label_bn="শিশু বিভাগ",
        db_terms=("Pediatrics", "Paediatrics", "Child Care", "Neonatology"),
        cues=(
            "child fever", "baby fever", "infant", "newborn",
            "child sick", "baby crying", "child cough", "child diarrhea",
            "বাচ্চার জ্বর", "শিশুর জ্বর", "বাচ্চার কাশি", "শিশুর কাশি",
            "বাচ্চার ঠান্ডা", "শিশুর অসুখ", "নবজাতক", "বাচ্চা অসুস্থ",
            "শিশু রোগ", "বাচ্চার ডায়রিয়া", "বাচ্চার ডায়রিয়া",
        ),
    ),
    SymptomMapping(
        department="Orthopedics",
        label_bn="হাড় ও অর্থোপেডিক বিভাগ",
        db_terms=("Orthopedics", "Orthopaedics", "Orthopedic", "Bone"),
        cues=(
            "bone pain", "fracture", "broken bone", "joint pain",
            "knee pain", "back pain", "sprain", "neck pain", "arthritis",
            "হাড় ভাঙা", "হাড় ভাঙা", "হাড়ের ব্যথা", "হাড়ে ব্যথা",
            "জয়েন্টে ব্যথা", "হাঁটু ব্যথা", "হাঁটুতে ব্যথা",
            "কোমর ব্যথা", "কোমরে ব্যথা", "পিঠে ব্যথা", "মচকে গেছে", "বাত ব্যথা",
        ),
    ),
    SymptomMapping(
        department="Dermatology",
        label_bn="চর্মরোগ বিভাগ",
        db_terms=("Dermatology", "Skin"),
        cues=(
            "skin rash", "rash", "itching", "skin allergy", "eczema",
            "fungal infection", "ringworm", "acne", "skin problem",
            "চর্মরোগ", "ত্বকের সমস্যা", "চুলকানি", "দাদ", "একজিমা",
            "র‍্যাশ", "ঘামাচি", "অ্যালার্জি", "এলার্জি", "ফুসকুড়ি", "ফুসকুড়ি",
        ),
    ),
    SymptomMapping(
        department="Gastroenterology",
        label_bn="পরিপাকতন্ত্র ও লিভার বিভাগ",
        db_terms=("Gastroenterology", "Gastro", "Hepatology"),
        cues=(
            "stomach pain", "abdominal pain", "acidity", "gastritis",
            "heartburn", "ulcer", "vomiting", "diarrhea", "constipation",
            "jaundice", "liver problem",
            "পেটে ব্যথা", "পেট ব্যথা", "পেট ব্যাথা", "গ্যাস্ট্রিক", "এসিডিটি",
            "বুক জ্বালাপোড়া", "বুক জ্বালাপোড়া", "বমি হচ্ছে", "বমি বমি ভাব",
            "পাতলা পায়খানা", "পাতলা পায়খানা", "ডায়রিয়া", "ডায়রিয়া",
            "কোষ্ঠকাঠিন্য", "জন্ডিস", "লিভারের সমস্যা",
        ),
    ),
    SymptomMapping(
        department="Pulmonology",
        label_bn="বক্ষব্যাধি ও শ্বাসতন্ত্র বিভাগ",
        db_terms=("Pulmonology", "Respiratory", "Chest Medicine"),
        cues=(
            "asthma", "chronic cough", "wheezing", "bronchitis",
            "pneumonia", "tuberculosis",
            "হাঁপানি", "অ্যাজমা", "এজমা", "দীর্ঘদিনের কাশি",
            "নিউমোনিয়া", "নিউমোনিয়া", "যক্ষ্মা",
        ),
    ),
    SymptomMapping(
        department="Neurology",
        label_bn="স্নায়ুরোগ বিভাগ",
        db_terms=("Neurology", "Neuro"),
        cues=(
            "migraine", "severe headache", "dizziness", "vertigo",
            "numbness", "tingling", "nerve pain", "epilepsy",
            "মাইগ্রেন", "তীব্র মাথাব্যথা", "মাথা ঘোরা", "মাথা ঘুরছে",
            "হাত পা ঝিনঝিন", "অবশ লাগা", "স্নায়ুর সমস্যা", "মৃগী",
        ),
    ),
    SymptomMapping(
        department="Dental",
        label_bn="দন্ত বিভাগ",
        db_terms=("Dental", "Dentistry"),
        cues=(
            "toothache", "tooth pain", "dental", "gum bleeding", "gum pain", "cavity",
            "দাঁতে ব্যথা", "দাঁত ব্যথা", "দাঁত ব্যাথা",
            "মাড়ি দিয়ে রক্ত", "মাড়ি ফুলে", "দাঁতের সমস্যা",
        ),
    ),
    SymptomMapping(
        department="Oncology",
        label_bn="ক্যানসার বিভাগ",
        db_terms=("Oncology", "Cancer"),
        cues=(
            "cancer", "tumor", "chemotherapy", "radiotherapy",
            "ক্যানসার", "ক্যান্সার", "টিউমার", "কেমোথেরাপি",
        ),
    ),
    SymptomMapping(
        department="General Medicine",
        label_bn="সাধারণ চিকিৎসা (মেডিসিন / বহির্বিভাগ)",
        db_terms=("General Medicine", "Medicine", "OPD"),
        cues=(
            "mild fever", "fever", "cold", "flu", "cough", "runny nose",
            "body ache", "weakness", "headache", "general checkup",
            "সাধারণ জ্বর", "জ্বর", "সর্দি-কাশি", "সর্দি কাশি", "সর্দি",
            "ঠান্ডা লেগেছে", "গায়ে ব্যথা", "শরীর দুর্বল", "মাথাব্যথা", "মাথা ব্যথা",
        ),
    ),
)


@dataclass(frozen=True)
class FacilityIntent:
    is_facility_request: bool
    location: str | None = None
    service: str | None = None
    needs_location: bool = False
    service_was_recognized: bool = False
    service_search_requested: bool = False
    needs_service_clarification: bool = False
    is_emergency: bool = False
    needs_symptom_clarification: bool = False
    matched_department: str | None = None
    matched_department_bn: str | None = None
    service_search_terms: tuple[str, ...] = ()


def split_question_segments(question: str) -> list[str]:
    """Split clear sentence/conjunction boundaries for safe mixed routing."""
    segments = re.split(r"(?<=[?!.\u0964])\s+|\s+(?:and|also)\s+", question.strip(), flags=re.IGNORECASE)
    for conjunction in BANGLA_CONJUNCTIONS:
        segments = [
            part
            for segment in segments
            for part in re.split(
                rf"\s+{re.escape(conjunction)}\s+",
                segment,
                flags=re.IGNORECASE,
            )
        ]
    return [part.strip(" ,;:") for part in segments if part.strip(" ,;:")]


def _normalize(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def _contains_term(question: str, term: str) -> bool:
    normalized_question = _normalize(question)
    normalized_term = _normalize(term)
    if not normalized_term:
        return False

    # Bangla words may have attached postpositions, e.g. "সাভারে" for "সাভার".
    if any("\u0980" <= char <= "\u09ff" for char in normalized_term):
        return normalized_term in normalized_question

    return re.search(
        rf"(?<![\w]){re.escape(normalized_term)}(?![\w])",
        normalized_question,
        flags=re.UNICODE,
    ) is not None


def _has_any(question: str, terms: tuple[str, ...]) -> bool:
    return any(_contains_term(question, term) for term in terms)


def _normalize_symptom_text(value: str) -> str:
    cleaned = re.sub(r"[^\w\u0980-\u09ff]+", " ", value.casefold(), flags=re.UNICODE)
    return " ".join(cleaned.split())


def _symptom_cue_matches(question: str, cue: str) -> bool:
    norm_q = _normalize_symptom_text(question)
    norm_cue = _normalize_symptom_text(cue)
    if not norm_cue:
        return False
    if any("\u0980" <= ch <= "\u09ff" for ch in norm_cue):
        return (
            re.search(
                rf"(?<![\w\u0980-\u09ff]){re.escape(norm_cue)}",
                norm_q,
                flags=re.UNICODE,
            )
            is not None
        )
    return (
        re.search(
            rf"(?<![\w]){re.escape(norm_cue)}(?![\w])",
            norm_q,
            flags=re.UNICODE,
        )
        is not None
    )


def _match_symptom_mapping(question: str) -> SymptomMapping | None:
    best: tuple[int, int, SymptomMapping] | None = None
    for mapping in SYMPTOM_MAPPINGS:
        for cue in mapping.cues:
            if _symptom_cue_matches(question, cue):
                is_specialist = 1 if mapping.department != "General Medicine" else 0
                score = (is_specialist, len(_normalize_symptom_text(cue)))
                if best is None or score > (best[0], best[1]):
                    best = (is_specialist, len(_normalize_symptom_text(cue)), mapping)
    return best[2] if best is not None else None


def _extract_known_location(question: str, db: Session) -> str | None:
    facilities = (
        db.query(HealthcareFacility)
        .filter(HealthcareFacility.is_searchable.is_(True))
        .all()
    )
    # More specific locality fields take precedence over district and names.
    location_candidates: list[tuple[int, str]] = []
    for facility in facilities:
        for priority, value in (
            (0, facility.area_name),
            (1, facility.upazila),
            (2, facility.district),
            (3, facility.name),
            (3, facility.name_bangla),
        ):
            if value and len(_normalize(value)) >= 3:
                location_candidates.append((priority, value.strip()))

    known_location_values = {_normalize(value) for _, value in location_candidates}
    for canonical, aliases in VERIFIED_LOCATION_ALIASES.items():
        if _normalize(canonical) in known_location_values:
            location_candidates.extend((1, alias) for alias in aliases)

    matched_locations = [
        (priority, value)
        for priority, value in location_candidates
        if _contains_term(question, value)
    ]
    if not matched_locations:
        return None

    matched_locations.sort(
        key=lambda item: (item[0], -len(_normalize(item[1])))
    )
    selected = matched_locations[0][1]
    return next(
        (
            canonical
            for canonical, aliases in VERIFIED_LOCATION_ALIASES.items()
            if any(_normalize(selected) == _normalize(alias) for alias in aliases)
        ),
        selected,
    )


def detect_facility_intent(question: str, db: Session) -> FacilityIntent:
    """Extract known location/service/symptom terms without inferring unlisted capabilities."""
    has_facility_cue = _has_any(question, FACILITY_CUES)
    has_navigation_cue = _has_any(question, NAVIGATION_CUES)
    has_offering_cue = _has_any(question, HEALTHCARE_OFFERING_CUES)
    matched_aliases = [
        (alias, service_name)
        for alias, service_name in VERIFIED_SERVICE_ALIASES.items()
        if _contains_term(question, alias)
    ]
    alias_services = {service_name for _, service_name in matched_aliases}
    is_informational = (
        _has_any(question, INFORMATIONAL_QUERY_CUES)
        and not has_facility_cue
        and not _has_any(question, PERSONAL_SYMPTOM_CUES)
    )
    has_care_context = (
        has_facility_cue
        or has_navigation_cue
        or bool(matched_aliases)
        or _has_any(question, CARE_SEEKING_CUES)
        or _has_any(question, PERSONAL_SYMPTOM_CUES)
    )

    if not is_informational and has_care_context:
        if any(_symptom_cue_matches(question, cue) for cue in EMERGENCY_SYMPTOM_CUES):
            location = _extract_known_location(question, db)
            return FacilityIntent(
                is_facility_request=True,
                location=location,
                service="Emergency",
                needs_location=False,
                service_was_recognized=True,
                service_search_requested=True,
                is_emergency=True,
                matched_department="Emergency",
                matched_department_bn="জরুরি বিভাগ",
                service_search_terms=("Emergency",),
            )

    matched_symptom = (
        _match_symptom_mapping(question)
        if (not is_informational and has_care_context)
        else None
    )
    has_vague_symptom = (
        not is_informational
        and has_care_context
        and matched_symptom is None
        and not matched_aliases
        and any(_symptom_cue_matches(question, cue) for cue in VAGUE_SYMPTOM_CUES)
    )

    if not (
        has_facility_cue
        or has_navigation_cue
        or matched_aliases
        or matched_symptom is not None
        or has_vague_symptom
    ):
        return FacilityIntent(is_facility_request=False)

    location = _extract_known_location(question, db)

    service_rows = (
        db.query(FacilityService.service_name, FacilityService.service_category)
        .join(
            HealthcareFacility,
            HealthcareFacility.id == FacilityService.facility_id,
        )
        .filter(HealthcareFacility.is_searchable.is_(True))
        .all()
    )
    service_candidates = {
        value.strip()
        for row in service_rows
        for value in (row.service_name, row.service_category)
        if value and len(_normalize(value)) >= 3
    }
    matched_services = [
        candidate
        for candidate in service_candidates
        if _contains_term(question, candidate)
    ]
    service = next(iter(alias_services)) if len(alias_services) == 1 else None
    if service is None and not alias_services and matched_services:
        matched_services.sort(
            key=lambda value: (-len(_normalize(value)), value.casefold())
        )
        service = matched_services[0]

    # Prefer a specific symptom-mapped department over generic OPD alias ("ডাক্তার দেখাতে চাই")
    matched_department: str | None = None
    matched_department_bn: str | None = None
    service_search_terms: tuple[str, ...] = ()
    if matched_symptom is not None and (
        service is None or (alias_services == {"OPD"} and matched_symptom.department != "General Medicine")
    ):
        matched_department = matched_symptom.department
        matched_department_bn = matched_symptom.label_bn
        service_search_terms = matched_symptom.db_terms
        service = matched_symptom.department
        alias_services = set()

    if has_vague_symptom and service is None:
        return FacilityIntent(
            is_facility_request=True,
            location=location,
            needs_symptom_clarification=True,
        )

    service_request = (
        bool(matched_aliases)
        or matched_symptom is not None
        or (has_navigation_cue and (has_offering_cue or service is not None))
    )
    is_facility_request = has_facility_cue or service_request
    if not is_facility_request:
        return FacilityIntent(is_facility_request=False)

    needs_location = (
        location is None
        and (
            _has_any(question, NEARBY_CUES)
            or (has_facility_cue and service is None and not service_request)
        )
    )
    return FacilityIntent(
        is_facility_request=True,
        location=location,
        service=service,
        needs_location=needs_location,
        service_was_recognized=service is not None,
        service_search_requested=service_request,
        needs_service_clarification=len(alias_services) > 1,
        matched_department=matched_department,
        matched_department_bn=matched_department_bn,
        service_search_terms=service_search_terms,
    )

