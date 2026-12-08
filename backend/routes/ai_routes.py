
import difflib
import logging
import re
import unicodedata
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    UploadFile,
    File
)
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from assistant_facility_intent import (
    detect_facility_intent,
    split_question_segments,
    _has_any,
    FACILITY_CUES,
    NAVIGATION_CUES,
    _normalize,
    HEALTHCARE_OFFERING_CUES,
    VERIFIED_LOCATION_ALIASES,
    VERIFIED_SERVICE_ALIASES,
)
from ai_service import generate_healthcare_response
from facility_search_service import search_facilities as search_facility_records
from voice_service import transcribe_audio, generate_speech

from database import get_db
from dependencies import get_current_user
from models import Conversation, ConversationMessage, User, HealthcareFacility, FacilityService
from schemas import (
    ConversationDeleteResponse,
    ConversationDetail,
    ConversationListResponse,
    FacilitySearchResponse,
)


router = APIRouter(
    prefix="/api/assistant",
    tags=["Healthcare Assistant"]
)
logger = logging.getLogger(__name__)

FACILITY_SECTION_MARKER = "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0\u09c7\u09b0 \u09a1\u09be\u099f\u09be\u09ac\u09c7\u09b8\u09ad\u09bf\u09a4\u09cd\u09a4\u09bf\u0995 \u09a4\u09a5\u09cd\u09af:"

_SERVICE_LABELS_BN = {
    "cardiology": "হৃদরোগ বিভাগ",
    "emergency": "জরুরি চিকিৎসা",
    "opd": "বহির্বিভাগে ডাক্তার দেখানো",
    "pharmacy": "ওষুধের সেবা",
    "pathology": "পরীক্ষা-নিরীক্ষা",
    "ambulance": "অ্যাম্বুলেন্স",
    "ophthalmology": "চক্ষু বিভাগ",
    "oncology": "ক্যানসার বিভাগ",
    "diabetes & endocrinology": "ডায়াবেটিস ও হরমোন বিভাগ",
    "endocrinology": "হরমোন ও ডায়াবেটিস বিভাগ",
    "ent & head neck surgery": "নাক, কান ও গলা বিভাগ",
    "gynecology & obstetrics": "স্ত্রী ও প্রসূতি বিভাগ",
    "pediatrics": "শিশু বিভাগ",
    "orthopedics": "হাড় ও অর্থোপেডিক বিভাগ",
    "dermatology": "চর্মরোগ বিভাগ",
    "gastroenterology": "পরিপাকতন্ত্র ও লিভার বিভাগ",
    "pulmonology": "বক্ষব্যাধি ও শ্বাসতন্ত্র বিভাগ",
    "neurology": "স্নায়ুরোগ বিভাগ",
    "dental": "দন্ত বিভাগ",
    "general medicine": "সাধারণ চিকিৎসা",
}

_LOCATION_PROMPT_MARKER = "কোন এলাকা বা উপজেলার হাসপাতাল/স্বাস্থ্যকেন্দ্র খুঁজছেন"
_SYMPTOM_PROMPT_MARKER = "আপনার ঠিক কী ধরনের লক্ষণ বা সমস্যা হচ্ছে"


def _has_facility_cue(question: str) -> bool:
    return _has_any(question, FACILITY_CUES)


def _bangla_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def _facility_location(facility: FacilitySearchResponse) -> str:
    values = []
    for value in (facility.address, facility.area_name, facility.upazila, facility.district):
        if value:
            values.extend(part.strip() for part in value.replace(";", ",").replace("|", ",").split(","))
    unique_values = list(dict.fromkeys(value for value in values if value))
    return ", ".join(unique_values[:3])


# =====================================
# Request / Response Models
# =====================================

class ChatRequest(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=2000
    )

    conversation_id: int | None = Field(default=None, gt=0)


class ChatResponse(BaseModel):
    answer: str
    conversation_id: int
    facilities: list[FacilitySearchResponse] = Field(default_factory=list)


class FAQResponse(BaseModel):
    answer: str
    sources: list[dict] = Field(default_factory=list)


class TranscriptResponse(BaseModel):
    transcript: str


class SpeechRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=5000
    )


def _format_facility_answer(
    facilities: list[FacilitySearchResponse],
    *,
    needs_location: bool = False,
    no_verified_service: bool = False,
    needs_service_clarification: bool = False,
    is_emergency: bool = False,
    needs_symptom_clarification: bool = False,
    matched_department: str | None = None,
    matched_department_bn: str | None = None,
) -> str:
    """Create text from database records only; no facility facts go to Gemini."""
    if is_emergency:
        lines = [
            FACILITY_SECTION_MARKER,
            "⚠️ আপনার বর্ণিত লক্ষণগুলোতে দ্রুত জরুরি চিকিৎসার প্রয়োজন হতে পারে। দয়া করে দেরি না করে এখনই নিকটস্থ হাসপাতালের জরুরি বিভাগে (Emergency) যান অথবা জাতীয় জরুরি সেবা ৯৯৯-এ কল করুন।",
        ]
        if facilities:
            lines.append(
                f"ডাটাবেসে {_bangla_number(len(facilities))}টি যাচাইকৃত জরুরি সেবা প্রদানকারী হাসপাতাল পাওয়া গেছে:"
            )
            for facility in facilities:
                name = facility.name_bangla or facility.name
                lines.extend(("", name))
                address = _facility_location(facility)
                if address:
                    lines.append(f"📍 ঠিকানা: {address}")
                if facility.contact_number:
                    lines.append(f"📞 ফোন: {facility.contact_number}")
        else:
            lines.append(
                "এই মুহূর্তে সংশ্লিষ্ট এলাকার জন্য ডাটাবেসে যাচাইকৃত জরুরি সেবার বিস্তারিত তথ্য পাওয়া যায়নি, তবে অনুগ্রহ করে অবিলম্বে নিকটস্থ হাসপাতালের জরুরি বিভাগে যোগাযোগ করুন।"
            )
        return "\n".join(lines)

    if needs_symptom_clarification:
        return (
            FACILITY_SECTION_MARKER
            + "\n"
            + f"{_SYMPTOM_PROMPT_MARKER} তা একটু বলুন (যেমন: জ্বর, বুকে ব্যথা, শ্বাসকষ্ট, চোখে সমস্যা, পেটে ব্যথা, হাড়ের ব্যথা, বা গর্ভকালীন সেবা) — তাহলে উপযুক্ত বিভাগ ও হাসপাতাল খুঁজে দিতে পারব।"
        )

    if needs_service_clarification:
        return FACILITY_SECTION_MARKER + "\n" + "\u0995\u09cb\u09a8 \u09b8\u09c7\u09ac\u09be\u099f\u09bf \u0996\u09c1\u0981\u099c\u099b\u09c7\u09a8\u2014\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb, \u0993\u09b7\u09c1\u09a7, \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be, \u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8, \u09a8\u09be\u0995\u09bf \u099c\u09b0\u09c1\u09b0\u09bf \u09b8\u09c7\u09ac\u09be?"

    if needs_location:
        return FACILITY_SECTION_MARKER + "\n" + "\u0995\u09cb\u09a8 \u098f\u09b2\u09be\u0995\u09be \u09ac\u09be \u0989\u09aa\u099c\u09c7\u09b2\u09be\u09b0 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2/\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0 \u0996\u09c1\u0981\u099c\u099b\u09c7\u09a8? \u098f\u09b2\u09be\u0995\u09be\u09b0 \u09a8\u09be\u09ae \u09ac\u09b2\u09c1\u09a8\u0964"

    dept_label = (
        f"{matched_department_bn} ({matched_department})"
        if matched_department and matched_department_bn
        else matched_department
    )

    if not facilities:
        if dept_label:
            return (
                FACILITY_SECTION_MARKER
                + "\n"
                + f"আপনার লক্ষণ অনুযায়ী সংশ্লিষ্ট বিভাগ: {dept_label}।\n"
                + "দুঃখিত, এই বিভাগ বা সেবার জন্য ডাটাবেসে কোনো যাচাইকৃত হাসপাতালের তথ্য এখন পাওয়া যায়নি।"
            )
        if no_verified_service:
            return FACILITY_SECTION_MARKER + "\n" + "দুঃখিত, এই সেবা বা বিভাগের কোনো যাচাইকৃত তথ্য এখন পাওয়া যায়নি।"
        return FACILITY_SECTION_MARKER + "\n" + "\u09a6\u09c1\u0983\u0996\u09bf\u09a4, \u09a1\u09be\u099f\u09be\u09ac\u09c7\u09b8\u09c7 \u09ae\u09c7\u09b2\u09c7 \u098f\u09ae\u09a8 \u0995\u09cb\u09a8\u09cb \u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0 \u09aa\u09be\u0993\u09af\u09bc\u09be \u09af\u09be\u09af\u09bc\u09a8\u09bf\u0964"

    lines = [FACILITY_SECTION_MARKER]
    if dept_label:
        lines.append(f"আপনার লক্ষণ অনুযায়ী সংশ্লিষ্ট বিভাগ: {dept_label}।")
    lines.append(f"আপনার খোঁজ অনুযায়ী {_bangla_number(len(facilities))}টি হাসপাতাল বা স্বাস্থ্যকেন্দ্র পাওয়া গেছে।")
    for facility in facilities:
        name = facility.name_bangla or facility.name
        lines.extend(("", name))
        address = _facility_location(facility)
        if address:
            lines.append(f"📍 ঠিকানা: {address}")
        if facility.contact_number:
            lines.append(f"📞 ফোন: {facility.contact_number}")
        if facility.matched_services:
            services = []
            for item in facility.matched_services:
                service_name = item.service_name.strip()
                label = _SERVICE_LABELS_BN.get(service_name.casefold())
                services.append(f"{label} ({service_name})" if label else service_name)
            lines.append(f"🏥 সেবার বিভাগ: {', '.join(services)}")
    lines.extend(("", "যাওয়ার আগে সেবাটি চালু আছে কি না নিশ্চিত হয়ে নিন।"))
    return "\n".join(lines)

def _merge_facility_results(
    groups: list[list[FacilitySearchResponse]],
) -> list[FacilitySearchResponse]:
    merged: dict[int, dict] = {}
    for group in groups:
        for facility in group:
            data = facility.model_dump()
            existing = merged.get(facility.id)
            if existing is None:
                merged[facility.id] = data
                continue
            services = {
                (item["service_name"], item["service_category"]): item
                for item in existing["matched_services"]
            }
            services.update({
                (item["service_name"], item["service_category"]): item
                for item in data["matched_services"]
            })
            existing["matched_services"] = list(services.values())
    return [FacilitySearchResponse(**data) for data in merged.values()]


def _merge_facilities_by_name(
    facilities: list[FacilitySearchResponse],
    *,
    include_location: bool = False,
) -> list[FacilitySearchResponse]:
    """Merge facilities with the same name (case-insensitive) to handle duplicate DB records."""
    if not facilities:
        return facilities
    merged: dict[tuple[str, ...], dict] = {}
    for facility in facilities:
        name_key = (facility.name or facility.name_bangla or "").strip().casefold()
        if not name_key:
            key: tuple[str, ...] = (f"id_{facility.id}",)
        elif include_location:
            key = (
                name_key,
                (facility.upazila or "").strip().casefold(),
                (facility.area_name or "").strip().casefold(),
            )
        else:
            key = (name_key,)
        data = facility.model_dump()
        existing = merged.get(key)
        if existing is None:
            merged[key] = data
            continue
        # Merge services, deduplicating by (service_name, service_category)
        services = {
            (item["service_name"], item["service_category"]): item
            for item in existing["matched_services"]
        }
        services.update({
            (item["service_name"], item["service_category"]): item
            for item in data["matched_services"]
        })
        existing["matched_services"] = list(services.values())
    return [FacilitySearchResponse(**data) for data in merged.values()]


_BN_CONSONANTS = {
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng",
    "চ": "ch", "ছ": "ch", "জ": "j", "ঝ": "jh", "ঞ": "n",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n",
    "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "f", "ব": "b", "ভ": "v", "ম": "m",
    "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
    "স": "s", "হ": "h",
    "ড়": "r", "ঢ়": "rh", "য়": "y", "ৎ": "t",
}
_BN_VOWELS = {
    "অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u",
    "ঋ": "ri", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou",
}
_BN_KARS = {
    "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ৃ": "ri",
    "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou",
}
_BN_MODIFIERS = {"ং": "ng", "ঃ": "h", "ঁ": ""}


def _transliterate_bangla_to_latin(word: str) -> str:
    """Convert a Bangla word into a phonetic Latin approximation for name matching."""
    text = unicodedata.normalize("NFC", word.strip())
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        cons = None
        step = 1
        if text.startswith("ক্ষ", i):
            cons = "ksh"
            step = 3
        elif text.startswith("জ্ঞ", i):
            cons = "g"
            step = 3
        elif text[i] in _BN_CONSONANTS:
            cons = _BN_CONSONANTS[text[i]]

        if cons is not None:
            out.append(cons)
            j = i + step
            if j < n and text[j:j + 2] == "\u09cd\u09af":
                if j + 2 < n and text[j + 2] == "\u09be":
                    out.append("e")
                    i = j + 3
                else:
                    out.append("y")
                    i = j + 2
            elif j < n and text[j] == "\u09cd":
                i = j + 1
            elif j < n and text[j] in _BN_KARS:
                out.append(_BN_KARS[text[j]])
                i = j + 1
            else:
                if (
                    j < n
                    and text[j] not in _BN_MODIFIERS
                    and text[j] not in _BN_VOWELS
                    and not text[j].isspace()
                ):
                    out.append("o")
                i = j
        elif text[i] in _BN_VOWELS:
            out.append(_BN_VOWELS[text[i]])
            i += 1
        elif text[i] in _BN_KARS:
            out.append(_BN_KARS[text[i]])
            i += 1
        elif text[i] in _BN_MODIFIERS:
            out.append(_BN_MODIFIERS[text[i]])
            i += 1
        else:
            if text[i].isalnum():
                out.append(text[i].lower())
            i += 1
    return "".join(out)


def _phonetic_norm(word: str) -> str:
    s = word.casefold()
    if s.startswith("iu"):
        s = "u" + s[2:]
    s = s.replace("ph", "f").replace("bh", "v").replace("gh", "g")
    s = re.sub(r"d?ge$", "j", s)
    s = re.sub(r"c(?=[eiy])", "s", s)
    s = s.replace("c", "k").replace("q", "k").replace("w", "v").replace("z", "j")
    s = s.replace("ee", "i").replace("oo", "u")
    if len(s) >= 4 and s.endswith("e") and not s.endswith(("ee", "ie")):
        s = s[:-1]
    return re.sub(r"(.)\1+", r"\1", s)


def _latin_words_match(translit_norm: str, eng_norm: str) -> bool:
    if not translit_norm or not eng_norm:
        return False
    if translit_norm == eng_norm:
        return True
    if len(translit_norm) < 3 or len(eng_norm) < 3:
        return False
    vowels = {"a", "e", "i", "o", "u"}
    if translit_norm[0] != eng_norm[0] and not (
        translit_norm[0] in vowels and eng_norm[0] in vowels
    ):
        return False
    if len(translit_norm) >= 4 and eng_norm.startswith(translit_norm):
        return True
    return difflib.SequenceMatcher(None, translit_norm, eng_norm).ratio() >= 0.75


def _facility_matches_token(
    facility: FacilitySearchResponse,
    token: str,
) -> bool:
    norm_token = token.casefold().strip()
    if not norm_token:
        return True
    name_norm = _normalize(facility.name or "")
    name_bn_norm = _normalize(facility.name_bangla or "")
    eng_words = name_norm.split()

    if any("\u0980" <= char <= "\u09ff" for char in norm_token):
        if norm_token in name_bn_norm:
            return True
        translit_norm = _phonetic_norm(_transliterate_bangla_to_latin(norm_token))
        return any(
            _latin_words_match(translit_norm, _phonetic_norm(word))
            for word in eng_words
        )

    if any(
        word == norm_token
        or (len(norm_token) >= 4 and word.startswith(norm_token))
        for word in eng_words
    ):
        return True
    return bool(name_bn_norm and norm_token in name_bn_norm)


_NAME_STOP_WORDS = {
    "what", "which", "where", "who", "when", "how", "why",
    "is", "are", "was", "were", "do", "does", "did", "can", "could",
    "will", "would", "should", "has", "have", "had",
    "any", "some", "all", "many", "much", "the", "a", "an",
    "in", "at", "on", "of", "for", "to", "from", "by", "with", "about",
    "near", "around", "nearby", "there", "here", "this", "that", "these", "those",
    "i", "me", "my", "we", "you", "your",
    "want", "need", "find", "search", "show", "list", "tell", "give", "get",
    "know", "see", "visit", "go", "available", "open",
    "best", "good", "top", "nearest", "closest",
    "department", "departments", "service", "services", "facility", "facilities",
    "কী", "কি", "কোন", "কোনটি", "কোনগুলো", "কোনো", "কোথায়", "কোথায়",
    "যে", "যেটা", "যেগুলো", "যদি", "আর", "এবং", "ও", "বা",
    "এই", "সেই", "ওই", "এ", "এমন", "মতো", "মত", "ধরনের",
    "আমি", "আমার", "আমরা", "আপনি", "আপনার", "তুমি", "তোমার",
    "সব", "সকল", "অন্য", "কিছু", "ভালো", "সেরা", "কাছাকাছি", "নিকটস্থ",
    "অবস্থিত", "কাছে", "আশেপাশে", "পাশে", "মধ্যে", "ভিতরে", "থেকে",
    "জন্য", "সম্পর্কে", "বিষয়ে", "বিষয়ে",
    "আছে", "হয়", "হয়", "যায়", "যায়", "পাব", "পাওয়া", "পাওয়া", "যাবে",
    "দাও", "দিন", "করুন", "বলুন", "দেখান", "খুঁজে", "খুঁজছি", "খুঁজছেন",
    "যেতে", "চাই", "দরকার", "প্রয়োজন", "প্রয়োজন",
    "বিভাগ", "বিভাগে", "বিভাগগুলো", "সেবা", "সেবাগুলো", "ডাক্তার", "চিকিৎসা",
    "এলাকা", "এলাকার", "এলাকায়", "এলাকায়", "উপজেলা", "উপজেলার", "জেলা", "জেলার",
}


def _filter_facilities_by_name_tokens(
    facilities: list[FacilitySearchResponse],
    tokens: list[str],
) -> list[FacilitySearchResponse]:
    if not tokens:
        return facilities
    return [
        f for f in facilities
        if all(_facility_matches_token(f, word) for word in tokens)
    ]


def _filter_facilities_by_name_hint(
    facilities: list[FacilitySearchResponse],
    facility_name_hint: str,
) -> list[FacilitySearchResponse]:
    """Filter facilities so all hint words match name or name_bangla."""
    if not facility_name_hint:
        return facilities

    hint_words = [w for w in re.split(r"[\s,.-]+", facility_name_hint.strip()) if w]
    return _filter_facilities_by_name_tokens(facilities, hint_words)


def _is_location_token(token: str, known_locations: list[str]) -> bool:
    norm_tok = _normalize(token)
    if not norm_tok:
        return False
    has_bangla = any("\u0980" <= ch <= "\u09ff" for ch in norm_tok)
    for loc in known_locations:
        norm_loc = _normalize(loc)
        if len(norm_loc) < 3:
            continue
        if has_bangla:
            if any("\u0980" <= ch <= "\u09ff" for ch in norm_loc) and norm_tok.startswith(norm_loc):
                return True
        else:
            if norm_tok == norm_loc or (norm_tok.endswith("e") and norm_tok[:-1] == norm_loc):
                return True
    return False


def _extract_facility_name_tokens(
    question: str,
    known_locations: list[str],
    excluded_service_words: set[str] | None = None,
) -> tuple[list[str], list[str]] | None:
    match = re.search(
        r"([\w\u0980-\u09ff\s.'-]+?)\s*(?:hospitals?|clinics?|হাসপাতাল(?:ে|ের|গুলো)?|ক্লিনিক(?:ে|ের|গুলো)?)(?![\w\u0980-\u09ff])",
        question,
        re.IGNORECASE,
    )
    if not match:
        return None
    candidate = match.group(1).strip()
    clause_parts = re.split(
        r"\b(?:is|are|was|were|have|has|had|do|does|did|about|at|in|near|around|visit|show|find)\b|\s+জন্য\s+",
        candidate,
        flags=re.IGNORECASE,
    )
    tail = clause_parts[-1].strip()
    if tail:
        candidate = tail

    raw_tokens = [tok for tok in re.split(r"[\s,.-]+", candidate) if tok]
    excluded = excluded_service_words or set()
    all_tokens = [
        tok
        for tok in raw_tokens
        if tok.casefold() not in _NAME_STOP_WORDS
        and tok.casefold() not in excluded
    ]
    if not all_tokens:
        return None
    non_location_tokens = [
        tok for tok in all_tokens if not _is_location_token(tok, known_locations)
    ]
    if not non_location_tokens:
        return None
    return all_tokens, non_location_tokens


def _search_facilities_by_name(
    db: Session,
    name_hint: str,
    location: str | None = None,
) -> list[FacilitySearchResponse]:
    """Search facilities by name (and optionally location)."""
    from sqlalchemy import or_
    from models import HealthcareFacility, FacilityService
    from schemas import FacilitySearchResponse

    query = db.query(HealthcareFacility).filter(
        HealthcareFacility.is_searchable.is_(True)
    )

    # Search by name (both English and Bangla)
    name_term = f"%{name_hint.strip()}%"
    query = query.filter(
        or_(
            HealthcareFacility.name.ilike(name_term),
            HealthcareFacility.name_bangla.ilike(name_term),
        )
    )

    # Optionally filter by location
    if location and location.strip():
        loc_term = f"%{location.strip()}%"
        query = query.filter(
            or_(
                HealthcareFacility.area_name.ilike(loc_term),
                HealthcareFacility.upazila.ilike(loc_term),
                HealthcareFacility.district.ilike(loc_term),
                HealthcareFacility.address.ilike(loc_term),
            )
        )

    facilities = query.distinct().order_by(HealthcareFacility.name).all()
    facility_ids = [f.id for f in facilities]

    # Get all services for matched facilities
    matching_services = (
        db.query(FacilityService)
        .filter(FacilityService.facility_id.in_(facility_ids))
        .order_by(FacilityService.service_name)
        .all()
    )

    services_by_facility: dict[int, list[FacilityService]] = {}
    for item in matching_services:
        services_by_facility.setdefault(item.facility_id, []).append(item)

    return [
        FacilitySearchResponse(
            **{
                column.name: getattr(facility, column.name)
                for column in HealthcareFacility.__table__.columns
            },
            matched_services=services_by_facility.get(facility.id, []),
        )
        for facility in facilities
    ]


def _history_without_facility_facts(
    history: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Keep DB result text in saved history, but never feed it to Gemini."""
    filtered = []
    for message in history:
        content = message.get("content", "")
        if message.get("role") == "assistant" and FACILITY_SECTION_MARKER in content:
            content = content.split(FACILITY_SECTION_MARKER, 1)[0].rstrip()
            if not content:
                continue
        filtered.append({**message, "content": content})
    return filtered


def _generate_general_answer(
    question: str,
    history: list[dict[str, str]],
) -> str:
    try:
        if history:
            return generate_healthcare_response(
                question,
                conversation_history=history,
            )
        return generate_healthcare_response(question)
    except Exception as error:
        logger.exception("CHAT ERROR: response generation failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to generate a response. Please try again later.",
        ) from error


# =====================================
# Text Chat Endpoint
# =====================================

@router.post("/faq", response_model=FAQResponse)
def answer_faq_question(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Answer a suggested FAQ using the same approved-source RAG pipeline."""
    del current_user  # Authentication is required; FAQ turns are not saved as chat history.
    try:
        result = generate_healthcare_response(data.question, include_sources=True)
        return FAQResponse(**result)
    except Exception as error:
        print("FAQ ERROR: response generation failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve a verified answer right now.",
        ) from error

@router.post("/chat", response_model=ChatResponse)
def chat_with_assistant(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = None
    if data.conversation_id is not None:
        try:
            conversation = (
                db.query(Conversation)
                .options(selectinload(Conversation.messages))
                .filter(
                    Conversation.id == data.conversation_id,
                    Conversation.user_id == current_user.id,
                )
                .first()
            )
        except Exception as error:
            db.rollback()
            print("CHAT DATABASE ERROR: conversation lookup failed")
            raise HTTPException(
                status_code=503,
                detail="Conversation history is temporarily unavailable.",
            ) from error

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

    history = []
    if conversation is not None and conversation.messages:
        history = _history_without_facility_facts([
            {"role": message.role, "content": message.content}
            for message in conversation.messages[-10:]
        ])

    # Check if previous assistant message asked for location or symptom clarification
    previous_user_question = None
    if conversation is not None and conversation.messages:
        messages = list(conversation.messages)
        # Inspect only the most recent assistant message before this user turn
        for i in range(len(messages) - 1, -1, -1):
            msg = messages[i]
            if msg.role == "assistant":
                if FACILITY_SECTION_MARKER in msg.content and (
                    _LOCATION_PROMPT_MARKER in msg.content
                    or _SYMPTOM_PROMPT_MARKER in msg.content
                ):
                    for j in range(i - 1, -1, -1):
                        if messages[j].role == "user":
                            previous_user_question = messages[j].content
                            break
                break

    facility_results: list[FacilitySearchResponse] = []
    try:
        facility_intents = []
        general_questions = []
        # Use combined question if we have a pending facility query needing location
        is_combined = bool(previous_user_question and not _has_facility_cue(data.question))
        effective_question = (
            f"{previous_user_question} {data.question}"
            if is_combined
            else data.question
        )
        # If we combined a previous facility query with a location follow-up,
        # treat as a single segment to avoid splitting at sentence boundaries
        if is_combined:
            segments = [effective_question]
        else:
            segments = split_question_segments(effective_question)
        for segment in segments:
            intent = detect_facility_intent(segment, db)
            symptom_guidance_request = (
                intent.matched_department is not None
                or intent.needs_symptom_clarification
            )
            explicit_facility_search = _has_any(
                segment,
                FACILITY_CUES + NAVIGATION_CUES,
            )
            if symptom_guidance_request and not explicit_facility_search:
                # Send symptom questions to the verified RAG path instead of
                # treating them as facility searches or asking for clarification.
                general_questions.append(segment)
                if intent.is_emergency:
                    # Preserve the existing emergency facility guidance as well.
                    facility_intents.append(intent)
                continue

            if intent.is_facility_request:
                facility_intents.append(intent)
            else:
                general_questions.append(segment)

        if facility_intents:
            # Check if any intent needs location, symptom, or service clarification
            any_emergency = any(item.is_emergency for item in facility_intents)
            any_needs_location = any(item.needs_location for item in facility_intents)
            any_needs_service_clarification = any(item.needs_service_clarification for item in facility_intents)
            any_needs_symptom_clarification = any(item.needs_symptom_clarification for item in facility_intents)
            any_no_verified_service = any(
                item.service_search_requested and not item.service_was_recognized
                for item in facility_intents
            )
            matched_department, matched_department_bn = next(
                (
                    (item.matched_department, item.matched_department_bn)
                    for item in facility_intents
                    if item.matched_department
                ),
                (None, None),
            )

            location_rows = (
                db.query(
                    HealthcareFacility.area_name,
                    HealthcareFacility.upazila,
                    HealthcareFacility.district,
                )
                .filter(HealthcareFacility.is_searchable.is_(True))
                .all()
            )
            known_locations: list[str] = []
            for row in location_rows:
                for val in (row.area_name, row.upazila, row.district):
                    if val and val.strip():
                        known_locations.append(val.strip())
            for canonical, aliases in VERIFIED_LOCATION_ALIASES.items():
                known_locations.append(canonical)
                known_locations.extend(aliases)
            for item in facility_intents:
                if item.location:
                    known_locations.append(item.location)

            excluded_service_words: set[str] = set()
            for item in facility_intents:
                if item.service:
                    excluded_service_words.update(item.service.casefold().split())
                    for alias, svc_name in VERIFIED_SERVICE_ALIASES.items():
                        if svc_name.casefold() == item.service.casefold():
                            excluded_service_words.update(alias.casefold().split())

            hint_source_question = previous_user_question if is_combined else data.question
            name_tokens = _extract_facility_name_tokens(
                hint_source_question,
                known_locations,
                excluded_service_words,
            )
            is_location_followup = bool(is_combined)

            if name_tokens:
                any_needs_symptom_clarification = False
                all_tokens, non_location_tokens = name_tokens
                search_location = next((item.location for item in facility_intents if item.location), None)

                if any_needs_location or any_needs_service_clarification:
                    facility_results = []
                else:
                    result_groups = []
                    for intent in facility_intents:
                        if intent.needs_location or intent.needs_service_clarification:
                            continue
                        if intent.service_search_requested and not intent.service_was_recognized:
                            continue
                        result_groups.append(
                            search_facility_records(
                                db,
                                location=intent.location,
                                service=intent.service,
                                service_terms=intent.service_search_terms or None,
                            )
                        )
                    candidates = _merge_facility_results(result_groups)

                    # Match full tokens first (preserves names containing a place name),
                    # then fall back to non-location tokens (handles "savar এনাম মেডিকেল").
                    facility_results = _filter_facilities_by_name_tokens(candidates, all_tokens)
                    if not facility_results and non_location_tokens != all_tokens:
                        facility_results = _filter_facilities_by_name_tokens(candidates, non_location_tokens)

                    facility_results = _merge_facilities_by_name(
                        facility_results,
                        include_location=True,
                    )

                    unique_names = {
                        (f.name or f.name_bangla or "").strip().casefold()
                        for f in facility_results
                        if (f.name or f.name_bangla)
                    }

                    if len(unique_names) == 1 and len(facility_results) > 1:
                        if not search_location and not is_location_followup:
                            facility_results = []
                            any_needs_location = True
                        else:
                            facility_results = _merge_facilities_by_name(
                                facility_results,
                                include_location=False,
                            )
            elif any_needs_symptom_clarification:
                facility_results = []
            else:
                # No facility name hint - use generic location/service/symptom search
                result_groups = []
                for intent in facility_intents:
                    if intent.needs_location or intent.needs_service_clarification or intent.needs_symptom_clarification:
                        continue
                    if intent.service_search_requested and not intent.service_was_recognized:
                        continue
                    if intent.is_emergency and not intent.location:
                        continue
                    result_groups.append(
                        search_facility_records(
                            db,
                            location=intent.location,
                            service=intent.service,
                            service_terms=intent.service_search_terms or None,
                        )
                    )
                facility_results = _merge_facility_results(result_groups)
                facility_results = _merge_facilities_by_name(facility_results)

            facility_answer = _format_facility_answer(
                facility_results,
                needs_location=any_needs_location,
                no_verified_service=any_no_verified_service,
                needs_service_clarification=any_needs_service_clarification,
                is_emergency=any_emergency,
                needs_symptom_clarification=any_needs_symptom_clarification,
                matched_department=matched_department,
                matched_department_bn=matched_department_bn,
            )

            # For clearly separated mixed questions, Gemini receives only the
            # general healthcare clauses; facility facts remain database-only.
            if general_questions:
                medical_answer = _generate_general_answer(
                    "\n".join(general_questions), history
                )
                answer = f"{medical_answer}\n\n{facility_answer}"
            else:
                answer = facility_answer
        else:
            answer = _generate_general_answer(effective_question, history)
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        print("CHAT ERROR: intent routing or response generation failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to search facility information right now.",
        ) from error

    try:
        if conversation is None:
            title = next(
                (line.strip() for line in data.question.splitlines() if line.strip()),
                "New conversation",
            )
            if len(title) > 117:
                title = title[:117].rstrip() + "..."
            conversation = Conversation(
                user_id=current_user.id,
                title=title,
            )
            db.add(conversation)
            db.flush()
        else:
            conversation.updated_at = datetime.now(timezone.utc)

        db.add_all(
            [
                ConversationMessage(
                    conversation_id=conversation.id,
                    role="user",
                    content=data.question,
                ),
                ConversationMessage(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=answer,
                ),
            ]
        )
        saved_conversation_id = conversation.id
        db.commit()
    except Exception as error:
        db.rollback()
        print("CHAT DATABASE ERROR: conversation save failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to save this conversation. Please try again.",
        ) from error

    return {
        "answer": answer,
        "conversation_id": saved_conversation_id,
        "facilities": facility_results,
    }


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
    offset: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if offset < 0 or limit < 1 or limit > 100:
        raise HTTPException(
            status_code=422,
            detail="offset must be non-negative and limit must be between 1 and 100.",
        )

    try:
        query = db.query(Conversation).filter(
            Conversation.user_id == current_user.id
        )
        total = query.count()
        conversations = (
            query.order_by(
                Conversation.updated_at.desc(),
                Conversation.id.desc(),
            )
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {
            "conversations": conversations,
            "total": total,
            "offset": offset,
            "limit": limit,
        }
    except HTTPException:
        raise
    except Exception as error:
        print("CHAT DATABASE ERROR: conversation list failed")
        raise HTTPException(
            status_code=503,
            detail="Conversation history is temporarily unavailable.",
        ) from error


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        conversation = (
            db.query(Conversation)
            .options(selectinload(Conversation.messages))
            .filter(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
    except Exception as error:
        print("CHAT DATABASE ERROR: conversation retrieval failed")
        raise HTTPException(
            status_code=503,
            detail="Conversation history is temporarily unavailable.",
        ) from error

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.delete(
    "/conversations/{conversation_id}",
    response_model=ConversationDeleteResponse,
)
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        db.delete(conversation)
        db.commit()
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        print("CHAT DATABASE ERROR: conversation deletion failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to delete this conversation. Please try again.",
        ) from error

    return {
        "message": "Conversation deleted successfully.",
        "conversation_id": conversation_id,
    }


# =====================================
# Speech-to-Text Endpoint
# =====================================

@router.post(
    "/transcribe",
    response_model=TranscriptResponse
)
async def transcribe_voice(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    try:
        audio_bytes = await audio.read()

        print("Audio filename:", audio.filename)
        print("Audio content type:", audio.content_type)
        print("Audio size:", len(audio_bytes), "bytes")

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="Audio file is empty."
            )

        transcript = transcribe_audio(
            audio_bytes,
            audio.content_type or "audio/webm"
        )

        if not transcript or not transcript.strip():
            raise ValueError("No speech detected in the audio.")

        return {
            "transcript": transcript
        }

    except HTTPException:
        raise

    except ValueError as error:
        print("STT VALUE ERROR:", repr(error))

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("STT ERROR:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to transcribe audio. Please try again."
        )

    finally:
        await audio.close()


# =====================================
# Text-to-Speech Endpoint
# =====================================

@router.post("/speech")
def generate_voice_response(
    data: SpeechRequest,
    current_user: User = Depends(get_current_user)
):
    try:
        audio_bytes, mime_type = generate_speech(
            data.text
        )

        return Response(
            content=audio_bytes,
            media_type=mime_type,
            headers={
                "Content-Disposition":
                    'inline; filename="careguide-response.wav"'
            }
        )

    except ValueError as error:
        print("TTS VALUE ERROR:", repr(error))

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("TTS ERROR:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to generate speech. Please try again."
        )
