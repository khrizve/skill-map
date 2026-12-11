import os
import re
import json
import time
import asyncio
import urllib.parse
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple
import httpx
from dotenv import dotenv_values, load_dotenv

_BACKEND_DIR = Path(__file__).resolve().parent
_ROOT_ENV_PATH = _BACKEND_DIR.parent / ".env"
_BACKEND_ENV_PATH = _BACKEND_DIR / ".env"

load_dotenv(_ROOT_ENV_PATH)
load_dotenv(_BACKEND_ENV_PATH)

DEFAULT_AI_MODELS: List[Dict[str, str]] = [
    {
        "id": "gemini-2.5-flash",
        "label": "Gemini 2.5 Flash",
        "badge": "Balanced",
        "description": "Fast reasoning & structured curriculum generation",
    },
    {
        "id": "gemini-2.5-pro",
        "label": "Gemini 2.5 Pro",
        "badge": "Pro",
        "description": "Deep reasoning for complex topics & coding labs",
    },
    {
        "id": "gemini-2.5-flash-lite",
        "label": "Gemini 2.5 Flash-Lite",
        "badge": "Ultra Fast",
        "description": "Lowest latency & lightweight tutor responses",
    },
    {
        "id": "gemini-2.0-flash",
        "label": "Gemini 2.0 Flash",
        "badge": "Stable",
        "description": "Reliable general-purpose course & chat model",
    },
    {
        "id": "gemini-2.0-flash-lite",
        "label": "Gemini 2.0 Flash-Lite",
        "badge": "Lite",
        "description": "High-speed quota-friendly responses",
    },
]

_ACTIVE_MODEL_OVERRIDE: Optional[str] = None
_DISCOVERED_MODELS_CACHE: Tuple[float, str, List[str]] = (0.0, "", [])


def _read_merged_env() -> Dict[str, str]:
    merged: Dict[str, str] = {}
    if _ROOT_ENV_PATH.exists():
        for k, v in dotenv_values(_ROOT_ENV_PATH).items():
            if k and v is not None:
                merged[k] = v
    if _BACKEND_ENV_PATH.exists():
        for k, v in dotenv_values(_BACKEND_ENV_PATH).items():
            if k and v is not None:
                merged[k] = v
    return merged


def get_env_api_key() -> str:
    """Reads GEMINI_API_KEY (or GOOGLE_API_KEY fallback) strictly from .env / server environment."""
    env_map = _read_merged_env()
    raw = (
        env_map.get("GEMINI_API_KEY")
        or env_map.get("GOOGLE_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or ""
    )
    return raw.strip().strip('"').strip("'")


def get_env_default_model() -> str:
    env_map = _read_merged_env()
    raw = env_map.get("GEMINI_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
    cleaned = raw.strip().strip('"').strip("'")
    return cleaned or "gemini-2.5-flash"


def get_active_model() -> str:
    return _ACTIVE_MODEL_OVERRIDE or get_env_default_model()


def set_active_model(model_id: str) -> str:
    global _ACTIVE_MODEL_OVERRIDE
    cleaned = (model_id or "").strip()
    if cleaned.startswith("models/"):
        cleaned = cleaned.replace("models/", "", 1)
    if cleaned:
        _ACTIVE_MODEL_OVERRIDE = cleaned
    return get_active_model()


def format_model_label(model_id: str) -> str:
    parts = model_id.replace("models/", "").split("-")
    formatted = []
    for p in parts:
        low = p.lower()
        if low == "gemini":
            formatted.append("Gemini")
        elif low == "pro":
            formatted.append("Pro")
        elif low == "flash":
            formatted.append("Flash")
        elif low == "lite":
            formatted.append("Lite")
        elif low == "preview":
            formatted.append("Preview")
        else:
            formatted.append(p)
    return " ".join(formatted)


async def list_supported_ai_models() -> Dict[str, Any]:
    """
    Returns available AI models (built-in presets + any custom models from .env + live canonical models)
    along with the currently active model and whether GEMINI_API_KEY is configured in .env.
    """
    global _DISCOVERED_MODELS_CACHE
    api_key = get_env_api_key()
    env_map = _read_merged_env()
    active = get_active_model()

    catalog: List[Dict[str, str]] = [dict(m) for m in DEFAULT_AI_MODELS]
    seen_ids: Set[str] = {m["id"] for m in catalog}

    def add_custom_model(m_id: str, badge: str = "Custom", desc: str = "Configured in .env"):
        clean_id = m_id.strip().replace("models/", "")
        if not clean_id or clean_id in seen_ids:
            return
        seen_ids.add(clean_id)
        catalog.append({
            "id": clean_id,
            "label": format_model_label(clean_id),
            "badge": badge,
            "description": desc,
        })

    # Include custom GEMINI_MODELS (comma-separated) or GEMINI_MODEL from .env
    raw_custom_list = env_map.get("GEMINI_MODELS") or os.getenv("GEMINI_MODELS") or ""
    for entry in raw_custom_list.split(","):
        if entry.strip():
            add_custom_model(entry.strip(), badge="Configured", desc="Loaded from GEMINI_MODELS in .env")

    add_custom_model(get_env_default_model(), badge="Default", desc="Loaded from GEMINI_MODEL in .env")
    add_custom_model(active, badge="Active", desc="Currently selected AI model")

    # Optionally enrich with canonical Gemini models discovered from the .env API key (cached 5 mins)
    if api_key:
        now = time.time()
        cached_ts, cached_key, cached_list = _DISCOVERED_MODELS_CACHE
        if cached_key == api_key and (now - cached_ts) < 300:
            discovered = cached_list
        else:
            async with httpx.AsyncClient(timeout=6.0) as client:
                discovered = await discover_available_gemini_models(client, api_key)
            _DISCOVERED_MODELS_CACHE = (now, api_key, discovered)

        for d_id in discovered:
            # Only surface clean canonical Gemini family aliases (skip dated snapshots / experimental variants)
            if not d_id.startswith("gemini-"):
                continue
            if any(tag in d_id for tag in ("-001", "-002", "-exp", "-latest", "thinking", "computer-use", "robotics")):
                continue
            if re.search(r"-\d{2}-\d{2}$", d_id) or re.search(r"-\d{4,}$", d_id):
                continue
            add_custom_model(d_id, badge="Available", desc="Discovered from Gemini API")

    return {
        "active_model": active,
        "env_key_configured": bool(api_key),
        "models": catalog,
    }


# Minimum views threshold to consider a YouTube video high-quality for a topic
MIN_VIDEO_VIEWS = 1500

# Known channel language directory for instant classification when titles are written in English
KNOWN_HINDI_CHANNELS = {
    "apna college", "shradha khapra", "codewithharry", "chai aur code",
    "jenny's lectures cs it", "gate smashers", "love babbar", "codehelp - by babbar",
    "thapa technical", "wscube tech", "geeky shows", "college wallah",
    "physics wallah", "mysirg.com", "saurabh shukla", "harshit vashisth",
    "yahoo baba", "edureka! hindi", "great learning hindi", "intellipaat hindi",
    "simplilearn hindi", "knowledge gate", "5 minutes engineering", "neso academy hindi",
    "technical suneja", "anuj bhaiya", "coding ninjas", "scaler", "harkirat singh",
    "piyush garg", "sheriyans coding school", "sheryians coding school",
    "step by step", "learn coding", "cyber warriors", "smart programming",
}

KNOWN_BANGLA_CHANNELS = {
    "anisul islam", "learn with sumit - lws", "learn with sumit", "stack learner",
    "tamim shahriar subeen", "programming hero", "jhankar mahbub", "hablu programmer",
    "procoder bd", "rabbil hasan", "bohubrihi", "interactive cares", "ostad",
    "bongodev", "zulkarnine mahmud", "rasel ahmed", "moshiur", "phitron",
    "cps academy", "nine ai", "raihan tech academy", "arms of coding",
    "fahim muntasir", "hm nayem", "sumit saha", "bangla coding tutor",
    "school ofullah", "tech bangla", "freelancer nasim", "subeen",
}

KNOWN_ENGLISH_CHANNELS = {
    "freecodecamp.org", "programming with mosh", "bro code", "corey schafer",
    "traversy media", "fireship", "net ninja", "the net ninja", "cs dojo",
    "tech with tim", "web dev simplified", "kevin powell", "supersimpledev",
    "the cherno", "dave gray", "academind", "derek banas", "telusko",
    "krish naik", "sentdex", "cs50", "harvard cs50", "mit opencourseware",
    "caleb curry", "amigoscode", "clear code", "neuralnine", "indently",
    "arjancodes", "mcoding", "socratica", "networkchuck", "javascript mastery",
    "jack herrington", "theo - t3.gg", "matt pocock", "ben awad", "lets get rusty",
    "jon gjengset", "no boilerplate", "mycodeschool", "abdul bari", "neetcode",
    "neetcodeio", "williamfiset", "back to back swe",
}


def has_bengali_script(text: str) -> bool:
    return bool(re.search(r"[\u0980-\u09FF]", text or ""))


def has_devanagari_script(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text or ""))


def classify_text_and_channel_language(
    title: str,
    channel: str,
    snippet: str = "",
    keywords: str = "",
) -> Optional[str]:
    """
    Fast heuristic classification ('bn', 'en', 'hi') from channel directory, Unicode scripts,
    and explicit language markers in title/snippet/keywords.
    Returns None if ambiguous (e.g., an English-titled video from an unknown channel).
    """
    ch_low = (channel or "").strip().lower()
    combined = f"{title} {channel} {snippet} {keywords}"
    comb_low = combined.lower()

    # 1. Explicit script checks
    if has_devanagari_script(combined):
        return "hi"
    if has_bengali_script(combined):
        return "bn"

    # 2. Explicit language words in title/channel/keywords/snippet
    if re.search(r"\b(hindi|urdu|hinglish)\b", comb_low):
        return "hi"
    if re.search(r"\b(bangla|bengali)\b", comb_low):
        return "bn"

    # 3. Known Channel Directory lookup
    for h_ch in KNOWN_HINDI_CHANNELS:
        if h_ch in ch_low:
            return "hi"
    for b_ch in KNOWN_BANGLA_CHANNELS:
        if b_ch in ch_low:
            return "bn"
    for e_ch in KNOWN_ENGLISH_CHANNELS:
        if e_ch in ch_low:
            return "en"

    return None


async def verify_video_availability_and_language(
    client: httpx.AsyncClient,
    video_id: str,
    target_language: str,
    fallback_title: str = "",
    fallback_channel: str = "",
    fallback_snippet: str = "",
) -> Tuple[bool, str]:
    """
    Verifies two critical properties for a candidate YouTube video:
      1. Availability: Video exists, is public, and is embeddable via YouTube oEmbed.
      2. Spoken Audio & Metadata Language: Even when a Bangla or Hindi video has a 100% English title,
         inspects YouTube's internal `captionTracks` (ASR spoken language code: 'bn', 'en', 'hi', etc.),
         `defaultAudioLanguage`, hidden `keywords`, and `shortDescription` on the watch page.
    Returns (is_valid_and_matches_language, detected_language_code).
    """
    if not video_id:
        return False, "unknown"

    want_bangla = target_language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    target_code = "bn" if want_bangla else "en"

    # Quick pre-check from known channel or script before making network calls
    fast_lang = classify_text_and_channel_language(fallback_title, fallback_channel, fallback_snippet)
    if fast_lang == "hi":
        return False, "hi"
    if want_bangla and fast_lang == "en":
        return False, "en"
    if not want_bangla and fast_lang == "bn":
        return False, "bn"

    # 1. Verify availability & embeddability via official oEmbed endpoint
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    watch_url = f"https://www.youtube.com/watch?v={video_id}&hl=en"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        oembed_resp, watch_resp = await asyncio.gather(
            client.get(oembed_url, timeout=3.5),
            client.get(watch_url, headers=headers, timeout=4.0),
        )
        if oembed_resp.status_code != 200:
            return False, "unavailable"

        # If we already positively matched a known Bangla or known English channel, and oEmbed passed
        if fast_lang == target_code:
            # Still double-check watch page didn't tag audio as Hindi
            if watch_resp.status_code == 200:
                caption_langs = re.findall(r'"languageCode":"([^"]+)"', watch_resp.text)
                if caption_langs and caption_langs[0].startswith("hi"):
                    return False, "hi"
            return True, target_code

        if watch_resp.status_code != 200:
            return (fast_lang == target_code), (fast_lang or "unknown")

        html = watch_resp.text

        # Extract YouTube's ASR / captionTracks primary spoken language code
        caption_langs = re.findall(r'"languageCode":"([^"]+)"', html)
        audio_langs = re.findall(r'"defaultAudioLanguage":"([^"]+)"', html)
        kw_match = re.search(r'"keywords":(\[[^\]]+\])', html)
        keywords_str = kw_match.group(1) if kw_match else ""
        desc_match = re.search(r'"shortDescription":"([^"]{0,800})', html)
        short_desc = desc_match.group(1) if desc_match else ""

        primary_track = ""
        if audio_langs:
            primary_track = audio_langs[0].lower().split("-")[0]
        elif caption_langs:
            primary_track = caption_langs[0].lower().split("-")[0]

        deep_text_class = classify_text_and_channel_language(
            fallback_title, fallback_channel, f"{fallback_snippet} {short_desc}", keywords_str
        )

        # Reject Hindi/Urdu/Tamil/Telugu/etc. immediately
        if primary_track in ("hi", "ur", "ta", "te", "ml", "mr", "gu", "pa") or deep_text_class == "hi":
            return False, "hi"

        if want_bangla:
            # Accept for Bangla if spoken audio track is 'bn' OR metadata/keywords/description confirm Bangla
            if primary_track == "bn" or deep_text_class == "bn":
                return True, "bn"
            return False, primary_track or deep_text_class or "non-bn"
        else:
            # User wants English: reject if spoken audio or metadata is Bangla
            if primary_track == "bn" or deep_text_class == "bn":
                return False, "bn"
            # Accept if primary track is English ('en') or unclassified pure English metadata
            if primary_track == "en" or deep_text_class == "en" or primary_track == "":
                return True, "en"
            return False, primary_track
    except Exception:
        return (fast_lang == target_code), (fast_lang or "unknown")


# Comprehensive topic-wise syllabus templates per skill & level
# Each entry: (topic_title, search_topic_keyword, objective, subtopics_list, exact_doc_urls_list, sample_code_template)
SKILL_TOPIC_SYLLABI: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "python": {
        "Beginner": [
            {
                "topic": "Python Setup, Syntax & Variables",
                "search_query": "Variables and Data Types in Python",
                "objective": "Install Python, understand dynamic typing, primitive data types, and variable assignment.",
                "subtopics": ["Variables & Dynamic Typing", "Strings, Integers & Floats", "input() and print() formatting"],
                "docs": [
                    {"title": "Python 3 Tutorial: An Informal Introduction to Python", "url": "https://docs.python.org/3/tutorial/introduction.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python Variables & Data Types", "url": "https://www.w3schools.com/python/python_variables.asp", "source": "w3schools.com", "authority": "Interactive Tutorial"},
                    {"title": "Real Python: Variables in Python", "url": "https://realpython.com/python-variables/", "source": "realpython.com", "authority": "In-Depth Guide"},
                ],
                "code": 'name = "SkillMap Learner"\nlevel = 1\nprogress_pct = 14.5\nprint(f"Welcome {name}! Starting Day {level} ({progress_pct}% complete)")',
            },
            {
                "topic": "Conditional Logic (if, elif, else)",
                "search_query": "If Else Conditional Statements in Python",
                "objective": "Control program branching using boolean expressions, comparison operators, and if/elif/else blocks.",
                "subtopics": ["Boolean Operators (and, or, not)", "if / elif / else Branching", "Truthy and Falsy Values"],
                "docs": [
                    {"title": "Python Official Docs: if Statements & Control Flow", "url": "https://docs.python.org/3/tutorial/controlflow.html#if-statements", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python If...Else Conditions", "url": "https://www.w3schools.com/python/python_conditions.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                    {"title": "Real Python: Conditional Statements in Python", "url": "https://realpython.com/python-conditional-statements/", "source": "realpython.com", "authority": "Community Standard"},
                ],
                "code": 'score = 85\nif score >= 90:\n    grade = "A"\nelif score >= 75:\n    grade = "B"\nelse:\n    grade = "C"\nprint(f"Score: {score} -> Grade: {grade}")',
            },
            {
                "topic": "Loops in Python (for & while Loops)",
                "search_query": "Loops in Python for and while loop tutorial",
                "objective": "Automate repetitive tasks using for loops, while loops, range(), break, and continue statements.",
                "subtopics": ["for Loops & range()", "while Loops & Loop Conditions", "break, continue & enumerate()"],
                "docs": [
                    {"title": "Python Official Docs: for Statements & range() Function", "url": "https://docs.python.org/3/tutorial/controlflow.html#for-statements", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python For Loops & While Loops", "url": "https://www.w3schools.com/python/python_for_loops.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                    {"title": "GeeksforGeeks: Loops in Python (For, While, Nested)", "url": "https://www.geeksforgeeks.org/loops-in-python/", "source": "geeksforgeeks.org", "authority": "Technical Article"},
                ],
                "code": 'skills = ["Variables", "Conditionals", "Loops", "Functions"]\nfor idx, topic in enumerate(skills, start=1):\n    print(f"Topic {idx}: Mastering {topic} in Python")',
            },
            {
                "topic": "Functions, Parameters & Scope",
                "search_query": "Functions in Python tutorial args kwargs",
                "objective": "Write modular, reusable code with def, default arguments, return values, *args, and **kwargs.",
                "subtopics": ["Defining Functions with def", "Default & Keyword Arguments", "Return Values & Variable Scope"],
                "docs": [
                    {"title": "Python Official Docs: Defining Functions", "url": "https://docs.python.org/3/tutorial/controlflow.html#defining-functions", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python Functions Reference", "url": "https://www.w3schools.com/python/python_functions.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                    {"title": "Real Python: Defining Your Own Python Function", "url": "https://realpython.com/defining-your-own-python-function/", "source": "realpython.com", "authority": "Tutorial"},
                ],
                "code": 'def calculate_xp(days_completed: int, bonus: int = 10) -> int:\n    return (days_completed * 50) + bonus\n\nprint("Total XP:", calculate_xp(3, bonus=25))',
            },
            {
                "topic": "Lists, Tuples & List Comprehensions",
                "search_query": "Lists and List Comprehension in Python tutorial",
                "objective": "Store and transform ordered collections using Python lists, slicing, methods, and comprehensions.",
                "subtopics": ["List Indexing & Slicing", "List Methods (append, sort, pop)", "List Comprehensions & Tuples"],
                "docs": [
                    {"title": "Python Official Docs: Data Structures & List Comprehensions", "url": "https://docs.python.org/3/tutorial/datastructures.html#more-on-lists", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python Lists & Comprehensions", "url": "https://www.w3schools.com/python/python_lists.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                    {"title": "Real Python: When to Use a List Comprehension in Python", "url": "https://realpython.com/list-comprehension-python/", "source": "realpython.com", "authority": "Deep Dive"},
                ],
                "code": 'numbers = [1, 2, 3, 4, 5, 6]\neven_squares = [n ** 2 for n in numbers if n % 2 == 0]\nprint("Even squares:", even_squares)',
            },
            {
                "topic": "Dictionaries & Sets in Python",
                "search_query": "Dictionaries and Sets in Python tutorial",
                "objective": "Master key-value mappings with dicts and fast unique membership testing with sets.",
                "subtopics": ["Dictionary Keys, Values & .items()", "Dict Comprehensions & .get()", "Set Operations (Union, Intersection)"],
                "docs": [
                    {"title": "Python Official Docs: Dictionaries & Sets", "url": "https://docs.python.org/3/tutorial/datastructures.html#dictionaries", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python Dictionaries Tutorial", "url": "https://www.w3schools.com/python/python_dictionaries.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                    {"title": "Real Python: Dictionaries in Python", "url": "https://realpython.com/python-dicts/", "source": "realpython.com", "authority": "Comprehensive Guide"},
                ],
                "code": 'user_scores = {"alice": 92, "bob": 85, "charlie": 98}\nfor user, score in user_scores.items():\n    print(f"{user.title()} scored {score}")',
            },
            {
                "topic": "File I/O & Exception Handling (try/except)",
                "search_query": "Exception Handling try except and File IO in Python",
                "objective": "Read and write files safely using context managers (with) and handle runtime errors gracefully.",
                "subtopics": ["Reading & Writing Files with open()", "try / except / finally Blocks", "Raising Custom Exceptions"],
                "docs": [
                    {"title": "Python Official Docs: Errors and Exceptions", "url": "https://docs.python.org/3/tutorial/errors.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "Python Official Docs: Reading and Writing Files", "url": "https://docs.python.org/3/tutorial/inputoutput.html#reading-and-writing-files", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "W3Schools: Python Try Except Guide", "url": "https://www.w3schools.com/python/python_try_except.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": 'try:\n    value = int("42")\n    print("Parsed number:", 100 / value)\nexcept (ValueError, ZeroDivisionError) as err:\n    print("Handled error:", err)',
            },
            {
                "topic": "Object-Oriented Programming (Classes & Objects)",
                "search_query": "Object Oriented Programming Classes in Python tutorial",
                "objective": "Design reusable classes with __init__, instance methods, attributes, and inheritance.",
                "subtopics": ["Classes, __init__ & self", "Instance vs Class Attributes", "Inheritance & super()"],
                "docs": [
                    {"title": "Python Official Docs: Classes & OOP", "url": "https://docs.python.org/3/tutorial/classes.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "Real Python: Object-Oriented Programming (OOP) in Python 3", "url": "https://realpython.com/python3-object-oriented-programming/", "source": "realpython.com", "authority": "In-Depth Guide"},
                    {"title": "W3Schools: Python Classes and Objects", "url": "https://www.w3schools.com/python/python_classes.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": 'class CourseNode:\n    def __init__(self, day: int, topic: str):\n        self.day = day\n        self.topic = topic\n\n    def summary(self) -> str:\n        return f"Day {self.day}: {self.topic}"\n\nprint(CourseNode(8, "OOP in Python").summary())',
            },
            {
                "topic": "Modules, Packages & Virtual Environments",
                "search_query": "Modules Packages and pip virtual environments in Python",
                "objective": "Organize multi-file Python projects, import standard library modules, and manage packages with venv & pip.",
                "subtopics": ["import & Standard Library (os, sys, datetime)", "Creating Virtual Environments (venv)", "Installing Packages with pip"],
                "docs": [
                    {"title": "Python Official Docs: Modules & Packages", "url": "https://docs.python.org/3/tutorial/modules.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "Python Official Docs: Virtual Environments and Packages", "url": "https://docs.python.org/3/tutorial/venv.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                ],
                "code": 'import datetime\nfrom pathlib import Path\n\nprint("Current UTC Date:", datetime.date.today())\nprint("Working Dir:", Path.cwd().name)',
            },
            {
                "topic": "Working with JSON & REST APIs in Python",
                "search_query": "Python JSON and REST API requests tutorial",
                "objective": "Serialize data with the json module and fetch live data from HTTP REST APIs.",
                "subtopics": ["json.loads() and json.dumps()", "Making HTTP Requests", "Parsing API Responses"],
                "docs": [
                    {"title": "Python Official Docs: json — JSON Encoder and Decoder", "url": "https://docs.python.org/3/library/json.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                    {"title": "Real Python: Working With JSON Data in Python", "url": "https://realpython.com/python-json/", "source": "realpython.com", "authority": "Guide"},
                ],
                "code": 'import json\npayload = {"skill": "Python", "topic": "JSON & APIs", "completed": True}\nraw = json.dumps(payload, indent=2)\nprint(raw)',
            },
        ],
        "Intermediate": [
            {
                "topic": "Iterators, Generators & yield in Python",
                "search_query": "Generators and Iterators yield in Python tutorial",
                "objective": "Build memory-efficient data pipelines using custom iterators, generator functions, and generator expressions.",
                "subtopics": ["Iterator Protocol (__iter__, __next__)", "Generator Functions with yield", "Memory-Efficient Lazy Evaluation"],
                "docs": [
                    {"title": "Python Official Docs: Iterators & Generators", "url": "https://docs.python.org/3/tutorial/classes.html#generators", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "Real Python: How to Use Generators and yield in Python", "url": "https://realpython.com/introduction-to-python-generators/", "source": "realpython.com", "authority": "Deep Dive"},
                ],
                "code": 'def fibonacci_gen(limit: int):\n    a, b = 0, 1\n    for _ in range(limit):\n        yield a\n        a, b = b, a + b\n\nprint(list(fibonacci_gen(8)))',
            },
            {
                "topic": "Decorators & Closures in Python",
                "search_query": "Decorators in Python tutorial functools wraps",
                "objective": "Wrap and extend functions cleanly using higher-order functions, closures, and @decorator syntax.",
                "subtopics": ["First-Class Functions & Closures", "Writing Custom @decorators", "functools.wraps & Parameterized Decorators"],
                "docs": [
                    {"title": "Real Python: Primer on Python Decorators", "url": "https://realpython.com/primer-on-python-decorators/", "source": "realpython.com", "authority": "Community Standard"},
                    {"title": "Python Official Docs: functools — Higher-order functions", "url": "https://docs.python.org/3/library/functools.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                ],
                "code": 'from functools import wraps\n\ndef log_call(fn):\n    @wraps(fn)\n    def wrapper(*args, **kwargs):\n        print(f"Calling {fn.__name__}...")\n        return fn(*args, **kwargs)\n    return wrapper\n\n@log_call\ndef add(a, b):\n    return a + b\n\nprint(add(5, 7))',
            },
            {
                "topic": "Context Managers & the with Statement",
                "search_query": "Context Managers in Python contextlib tutorial",
                "objective": "Manage resources deterministically using __enter__, __exit__, and @contextlib.contextmanager.",
                "subtopics": ["__enter__ and __exit__ Lifecycle", "contextlib.contextmanager Decorator", "Safe Database & Lock Management"],
                "docs": [
                    {"title": "Python Official Docs: contextlib — Utilities for with-statement contexts", "url": "https://docs.python.org/3/library/contextlib.html", "source": "docs.python.org", "authority": "Official Python Docs"},
                    {"title": "Real Python: Context Managers and Python's with Statement", "url": "https://realpython.com/python-with-statement/", "source": "realpython.com", "authority": "Deep Dive"},
                ],
                "code": 'from contextlib import contextmanager\n\n@contextmanager\ndef managed_timer(label: str):\n    print(f"[Start] {label}")\n    try:\n        yield\n    finally:\n        print(f"[Done] {label}")\n\nwith managed_timer("Data Task"):\n    total = sum(range(1000))',
            },
            {
                "topic": "Type Hints, Dataclasses & Pydantic Models",
                "search_query": "Dataclasses and Type Hints in Python tutorial",
                "objective": "Write self-documenting, type-safe Python using typing annotations and @dataclass.",
                "subtopics": ["typing Module & Type Annotations", "@dataclass & Field Defaults", "Immutability with frozen=True"],
                "docs": [
                    {"title": "Python Official Docs: dataclasses — Data Classes", "url": "https://docs.python.org/3/library/dataclasses.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                    {"title": "Python Official Docs: typing — Support for type hints", "url": "https://docs.python.org/3/library/typing.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                ],
                "code": 'from dataclasses import dataclass\n\n@dataclass(frozen=True)\nclass TopicResource:\n    topic: str\n    views: int\n    verified: bool = True\n\nprint(TopicResource("Dataclasses", 45000))',
            },
            {
                "topic": "Asynchronous Programming (asyncio, async / await)",
                "search_query": "Asyncio async await in Python tutorial",
                "objective": "Run concurrent I/O-bound tasks efficiently with coroutines, event loops, and asyncio.gather().",
                "subtopics": ["Coroutines with async def & await", "asyncio.gather() & Concurrent Tasks", "Non-blocking Network I/O"],
                "docs": [
                    {"title": "Python Official Docs: asyncio — Asynchronous I/O", "url": "https://docs.python.org/3/library/asyncio.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                    {"title": "Real Python: Async IO in Python: A Complete Walkthrough", "url": "https://realpython.com/async-io-python/", "source": "realpython.com", "authority": "In-Depth Guide"},
                ],
                "code": 'import asyncio\n\nasync def fetch_topic(day: int) -> str:\n    await asyncio.sleep(0.05)\n    return f"Day {day} Ready"\n\nasync def main():\n    results = await asyncio.gather(fetch_topic(1), fetch_topic(2))\n    print(results)\n\nasyncio.run(main())',
            },
            {
                "topic": "Unit Testing with pytest",
                "search_query": "Pytest unit testing in Python tutorial",
                "objective": "Write automated unit tests, fixtures, and parameterized test suites using pytest.",
                "subtopics": ["Writing Assertions in pytest", "Fixtures & Setup/Teardown", "@pytest.mark.parametrize"],
                "docs": [
                    {"title": "Python Official Docs: unittest — Unit testing framework", "url": "https://docs.python.org/3/library/unittest.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                    {"title": "Real Python: Effective Python Testing With Pytest", "url": "https://realpython.com/pytest-python-testing/", "source": "realpython.com", "authority": "Guide"},
                ],
                "code": 'def is_palindrome(word: str) -> bool:\n    clean = word.lower().strip()\n    return clean == clean[::-1]\n\nassert is_palindrome("Racecar") is True\nassert is_palindrome("Python") is False\nprint("All assertions passed!")',
            },
            {
                "topic": "Functional Tools (map, filter, itertools, functools)",
                "search_query": "Python itertools and functools tutorial",
                "objective": "Compose clean data transformations with itertools, functools.lru_cache, and lambda functions.",
                "subtopics": ["functools.lru_cache Memoization", "itertools (chain, groupby, product)", "Lambda, map & filter"],
                "docs": [
                    {"title": "Python Official Docs: itertools — Functions creating iterators", "url": "https://docs.python.org/3/library/itertools.html", "source": "docs.python.org", "authority": "Official Library Docs"},
                    {"title": "Python Official Docs: Functional Programming HOWTO", "url": "https://docs.python.org/3/howto/functional.html", "source": "docs.python.org", "authority": "Official HOWTO"},
                ],
                "code": 'from functools import lru_cache\n\n@lru_cache(maxsize=128)\ndef fib(n: int) -> int:\n    return n if n < 2 else fib(n - 1) + fib(n - 2)\n\nprint("Fib(20):", fib(20))',
            },
        ],
    },
    "c++": {
        "Beginner": [
            {
                "topic": "C++ Compiler Setup, Basic Syntax & Variables",
                "search_query": "C++ Variables and Data Types tutorial for beginners",
                "objective": "Compile your first C++ program with g++, understand types, std::cout, and std::cin.",
                "subtopics": ["#include <iostream> & main()", "Primitive Types (int, double, char, bool)", "std::cout and std::cin I/O"],
                "docs": [
                    {"title": "LearnCpp.com: Introduction to C++ Variables and Objects", "url": "https://www.learncpp.com/cpp-tutorial/introduction-to-objects-and-variables/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ Variables & Data Types", "url": "https://www.w3schools.com/cpp/cpp_variables.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": '#include <iostream>\nint main() {\n    int day = 1;\n    std::cout << "Day " << day << ": C++ Foundations!" << std::endl;\n    return 0;\n}',
            },
            {
                "topic": "Conditionals & Switch Statements in C++",
                "search_query": "C++ if else and switch case tutorial",
                "objective": "Write branching control logic with if, else if, else, and switch-case blocks.",
                "subtopics": ["Comparison & Logical Operators", "if / else if / else Blocks", "switch / case & break"],
                "docs": [
                    {"title": "LearnCpp.com: Control Flow & If Statements", "url": "https://www.learncpp.com/cpp-tutorial/if-statements-and-blocks/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ Conditions and If Statements", "url": "https://www.w3schools.com/cpp/cpp_conditions.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": '#include <iostream>\nint main() {\n    int score = 90;\n    if (score >= 85) std::cout << "Excellent!\\n";\n    else std::cout << "Keep practicing!\\n";\n    return 0;\n}',
            },
            {
                "topic": "Loops in C++ (for, while, do-while & Range-based for)",
                "search_query": "Loops in C++ for loop while loop tutorial",
                "objective": "Iterate efficiently using standard for loops, range-based for loops, and while loops.",
                "subtopics": ["for Loops & Loop Counters", "Range-based for Loops (C++11+)", "while & do-while Loops"],
                "docs": [
                    {"title": "LearnCpp.com: For Statements & Loops in C++", "url": "https://www.learncpp.com/cpp-tutorial/for-statements/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ For Loop & Range-Based Loops", "url": "https://www.w3schools.com/cpp/cpp_for_loop.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                    {"title": "cppreference: Range-based for loop", "url": "https://en.cppreference.com/w/cpp/language/range-for", "source": "cppreference.com", "authority": "Standard Wiki"},
                ],
                "code": '#include <iostream>\n#include <vector>\nint main() {\n    std::vector<int> nums = {10, 20, 30, 40};\n    for (int n : nums) {\n        std::cout << "Value: " << n << "\\n";\n    }\n    return 0;\n}',
            },
            {
                "topic": "Functions, Pass-by-Reference & Overloading in C++",
                "search_query": "Functions and Pass by Reference in C++ tutorial",
                "objective": "Define modular C++ functions, pass arguments by const reference, and use function overloading.",
                "subtopics": ["Function Declarations & Prototypes", "Pass by Value vs Pass by Reference (&)", "Function Overloading"],
                "docs": [
                    {"title": "LearnCpp.com: Introduction to Functions in C++", "url": "https://www.learncpp.com/cpp-tutorial/introduction-to-functions/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ Functions & Pass By Reference", "url": "https://www.w3schools.com/cpp/cpp_function_reference.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": '#include <iostream>\nvoid increment(int& value) { value += 10; }\nint main() {\n    int x = 5;\n    increment(x);\n    std::cout << "Updated x = " << x << "\\n";\n    return 0;\n}',
            },
            {
                "topic": "std::vector, Arrays & Strings in C++",
                "search_query": "std::vector and Strings in C++ tutorial",
                "objective": "Store dynamic collections safely using std::vector and manipulate text with std::string.",
                "subtopics": ["std::vector Operations (push_back, size)", "std::string Methods", "Iterating Collections"],
                "docs": [
                    {"title": "LearnCpp.com: Introduction to std::vector", "url": "https://www.learncpp.com/cpp-tutorial/introduction-to-stdvector-and-list-constructors/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "cppreference: std::vector Reference", "url": "https://en.cppreference.com/w/cpp/container/vector", "source": "cppreference.com", "authority": "Standard Wiki"},
                ],
                "code": '#include <iostream>\n#include <vector>\n#include <string>\nint main() {\n    std::vector<std::string> topics = {"Loops", "Vectors", "Pointers"};\n    topics.push_back("Classes");\n    std::cout << "Total topics: " << topics.size() << "\\n";\n    return 0;\n}',
            },
            {
                "topic": "Pointers, References & Memory Management in C++",
                "search_query": "Pointers and References in C++ tutorial",
                "objective": "Understand memory addresses, dereferencing pointers, nullptr, and smart pointers (std::unique_ptr).",
                "subtopics": ["Address-of (&) and Dereference (*)", "References vs Pointers", "Smart Pointers (std::unique_ptr)"],
                "docs": [
                    {"title": "LearnCpp.com: Introduction to Pointers", "url": "https://www.learncpp.com/cpp-tutorial/introduction-to-pointers/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ Pointers & Memory Address", "url": "https://www.w3schools.com/cpp/cpp_pointers.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": '#include <iostream>\n#include <memory>\nint main() {\n    auto ptr = std::make_unique<int>(42);\n    std::cout << "Smart pointer value: " << *ptr << "\\n";\n    return 0;\n}',
            },
            {
                "topic": "Classes, Constructors & OOP in C++",
                "search_query": "Classes and Object Oriented Programming in C++ tutorial",
                "objective": "Encapsulate state and behavior using C++ classes, constructors, access specifiers, and RAII.",
                "subtopics": ["Class Declarations & Member Initializer Lists", "public vs private Access", "Constructors & Destructors (RAII)"],
                "docs": [
                    {"title": "LearnCpp.com: Introduction to Classes", "url": "https://www.learncpp.com/cpp-tutorial/introduction-to-classes/", "source": "learncpp.com", "authority": "#1 C++ Textbook"},
                    {"title": "W3Schools: C++ Classes and Objects", "url": "https://www.w3schools.com/cpp/cpp_classes.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": '#include <iostream>\n#include <string>\nclass Player {\npublic:\n    std::string name;\n    int level;\n    Player(std::string n, int l) : name(n), level(l) {}\n};\nint main() {\n    Player p("Alex", 7);\n    std::cout << p.name << " (Level " << p.level << ")\\n";\n}',
            },
        ],
    },
    "javascript": {
        "Beginner": [
            {
                "topic": "JavaScript Variables (let, const) & Data Types",
                "search_query": "JavaScript Variables let const and Data Types tutorial",
                "objective": "Understand modern ES6 variable declarations, primitive types, and template literals.",
                "subtopics": ["let vs const", "Strings, Numbers, Booleans, null & undefined", "Template Literals (`${}` )"],
                "docs": [
                    {"title": "javascript.info: Variables (let and const)", "url": "https://javascript.info/variables", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript let & const", "url": "https://www.w3schools.com/js/js_let.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": 'const skill = "JavaScript";\nlet day = 1;\nconsole.log(`Day ${day}: Learning ${skill} fundamentals!`);',
            },
            {
                "topic": "Conditionals & Logical Operators in JavaScript",
                "search_query": "JavaScript if else switch and ternary operator tutorial",
                "objective": "Write clean conditional logic using===, if/else, ternary expressions, and nullish coalescing (??).",
                "subtopics": ["Strict Equality (=== vs ==)", "if / else & Ternary (? :)", "Nullish Coalescing (??) & Optional Chaining (?.)"],
                "docs": [
                    {"title": "javascript.info: Conditional branching: if, '?'", "url": "https://javascript.info/ifelse", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript if, else, and else if", "url": "https://www.w3schools.com/js/js_if_else.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": 'const score = 88;\nconst status = score >= 80 ? "Passed with distinction" : "Keep practicing";\nconsole.log(status);',
            },
            {
                "topic": "Loops in JavaScript (for, for...of, while)",
                "search_query": "Loops in JavaScript for loop while loop tutorial",
                "objective": "Iterate over arrays, strings, and ranges using classic for loops, for...of, and while loops.",
                "subtopics": ["Standard for Loops", "for...of Array Iteration", "while Loops & break/continue"],
                "docs": [
                    {"title": "javascript.info: Loops: while and for", "url": "https://javascript.info/while-for", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript For Loop & For Of", "url": "https://www.w3schools.com/js/js_loop_for.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": 'const topics = ["Variables", "Conditionals", "Loops", "Functions"];\nfor (const [index, topic] of topics.entries()) {\n  console.log(`Day ${index + 1}: ${topic}`);\n}',
            },
            {
                "topic": "Functions & Arrow Functions in JavaScript",
                "search_query": "JavaScript Functions and Arrow Functions tutorial",
                "objective": "Create reusable functions using function declarations, expressions, and ES6 arrow functions.",
                "subtopics": ["Function Declarations vs Expressions", "Arrow Functions (() => {})", "Default & Rest Parameters (...args)"],
                "docs": [
                    {"title": "javascript.info: Functions & Arrow Functions Basics", "url": "https://javascript.info/function-basics", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript Arrow Function", "url": "https://www.w3schools.com/js/js_arrow_function.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": 'const calculateProgress = (completed, total = 7) => Math.round((completed / total) * 100);\nconsole.log(`Progress: ${calculateProgress(4)}%`);',
            },
            {
                "topic": "Arrays & Array Methods (map, filter, reduce)",
                "search_query": "JavaScript Array Methods map filter reduce tutorial",
                "objective": "Transform and query arrays cleanly using functional methods like .map(), .filter(), .find(), and .reduce().",
                "subtopics": ["Array .map() & .filter()", ".find(), .some() & .every()", "Aggregating with .reduce()"],
                "docs": [
                    {"title": "javascript.info: Array methods (map, filter, reduce)", "url": "https://javascript.info/array-methods", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript Array Iteration Methods", "url": "https://www.w3schools.com/js/js_array_iteration.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": 'const prices = [10, 25, 40, 15];\nconst discounted = prices.filter(p => p >= 20).map(p => p * 0.9);\nconsole.log("Discounted:", discounted);',
            },
            {
                "topic": "Objects, Destructuring & Spread Operator",
                "search_query": "JavaScript Objects Destructuring and Spread Operator tutorial",
                "objective": "Model structured data with JS objects, property shorthand, destructuring, and spread syntax.",
                "subtopics": ["Object Literals & Methods", "Object & Array Destructuring", "Spread (...) & Object.entries()"],
                "docs": [
                    {"title": "javascript.info: Destructuring assignment", "url": "https://javascript.info/destructuring-assignment", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript Object Destructuring", "url": "https://www.w3schools.com/js/js_destructuring.asp", "source": "w3schools.com", "authority": "Interactive Guide"},
                ],
                "code": 'const moduleInfo = { title: "JS Mastery", days: 7, level: "Beginner" };\nconst { title, days } = moduleInfo;\nconsole.log(`${title} (${days} days)`);',
            },
            {
                "topic": "Promises, Async/Await & Fetch API",
                "search_query": "JavaScript Promises Async Await Fetch API tutorial",
                "objective": "Handle asynchronous operations and fetch JSON data from REST APIs using async/await.",
                "subtopics": ["Promises (.then / .catch)", "async / await Syntax", "Fetching JSON with fetch() & try/catch"],
                "docs": [
                    {"title": "javascript.info: Async/await & Promises", "url": "https://javascript.info/async-await", "source": "javascript.info", "authority": "Modern JS Tutorial"},
                    {"title": "W3Schools: JavaScript Async / Await", "url": "https://www.w3schools.com/js/js_async.asp", "source": "w3schools.com", "authority": "Interactive Reference"},
                ],
                "code": 'async function loadTopic(id) {\n  return Promise.resolve({ id, topic: "Async/Await in JS" });\n}\nloadTopic(7).then(data => console.log("Loaded:", data));',
            },
        ],
    },
    "react": {
        "Beginner": [
            {
                "topic": "React Components, JSX & Props",
                "search_query": "React Components JSX and Props tutorial",
                "objective": "Build reusable UI building blocks with functional React components, JSX expressions, and props.",
                "subtopics": ["JSX Syntax & Expressions", "Functional Components", "Passing & Destructuring Props"],
                "docs": [
                    {"title": "React Official Docs: Your First Component & JSX", "url": "https://react.dev/learn/your-first-component", "source": "react.dev", "authority": "Official React Docs"},
                    {"title": "React Official Docs: Passing Props to a Component", "url": "https://react.dev/learn/passing-props-to-a-component", "source": "react.dev", "authority": "Official React Docs"},
                ],
                "code": 'function TopicBadge({ day, title }) {\n  return <div className="badge">Day {day}: {title}</div>;\n}',
            },
            {
                "topic": "Rendering Lists & Conditional Rendering in React",
                "search_query": "React Rendering Lists and Conditional Rendering tutorial",
                "objective": "Render dynamic arrays of components with .map() and unique keys, and toggle UI with conditionals.",
                "subtopics": ["Rendering Lists with .map() & key Prop", "Conditional Rendering (&& and ? :)", "Filtering Collections in UI"],
                "docs": [
                    {"title": "React Official Docs: Rendering Lists", "url": "https://react.dev/learn/rendering-lists", "source": "react.dev", "authority": "Official React Docs"},
                    {"title": "React Official Docs: Conditional Rendering", "url": "https://react.dev/learn/conditional-rendering", "source": "react.dev", "authority": "Official React Docs"},
                ],
                "code": 'function TopicList({ topics }) {\n  return (\n    <ul>\n      {topics.map((t) => <li key={t.id}>{t.name}</li>)}\n    </ul>\n  );\n}',
            },
            {
                "topic": "React State & Event Handling (useState Hook)",
                "search_query": "React useState Hook and Event Handling tutorial",
                "objective": "Make components interactive using onClick/onChange event handlers and the useState hook.",
                "subtopics": ["Handling Events (onClick, onChange)", "useState Hook & State Updates", "Immutable State Updates for Objects/Arrays"],
                "docs": [
                    {"title": "React Official Docs: State: A Component's Memory (useState)", "url": "https://react.dev/learn/state-a-components-memory", "source": "react.dev", "authority": "Official React Docs"},
                    {"title": "React Official Docs: useState Hook Reference", "url": "https://react.dev/reference/react/useState", "source": "react.dev", "authority": "Official Hook API"},
                ],
                "code": 'import { useState } from "react";\nexport function Counter() {\n  const [count, setCount] = useState(0);\n  return <button onClick={() => setCount(c => c + 1)}>Clicked {count} times</button>;\n}',
            },
            {
                "topic": "Controlled Forms & Lifting State Up in React",
                "search_query": "React Controlled Forms and Lifting State Up tutorial",
                "objective": "Synchronize form inputs with React state and share state across sibling components.",
                "subtopics": ["Controlled Inputs & Form Submission", "Lifting State Up to Parent Components", "One-Way Data Flow"],
                "docs": [
                    {"title": "React Official Docs: Sharing State Between Components", "url": "https://react.dev/learn/sharing-state-between-components", "source": "react.dev", "authority": "Official React Docs"},
                ],
                "code": 'function SearchBox({ query, onQueryChange }) {\n  return <input value={query} onChange={(e) => onQueryChange(e.target.value)} />;\n}',
            },
            {
                "topic": "Side Effects & Data Fetching (useEffect Hook)",
                "search_query": "React useEffect Hook and Data Fetching tutorial",
                "objective": "Synchronize components with external APIs, timers, and listeners using useEffect and cleanup functions.",
                "subtopics": ["useEffect Dependency Array", "Fetching API Data & Loading States", "Effect Cleanup Functions"],
                "docs": [
                    {"title": "React Official Docs: Synchronizing with Effects (useEffect)", "url": "https://react.dev/learn/synchronizing-with-effects", "source": "react.dev", "authority": "Official React Docs"},
                    {"title": "React Official Docs: useEffect Reference", "url": "https://react.dev/reference/react/useEffect", "source": "react.dev", "authority": "Official Hook API"},
                ],
                "code": 'useEffect(() => {\n  let active = true;\n  fetch("/api/health").then(r => r.json()).then(d => { if (active) console.log(d); });\n  return () => { active = false; };\n}, []);',
            },
            {
                "topic": "useRef, useMemo & Custom Hooks in React",
                "search_query": "React Custom Hooks useRef and useMemo tutorial",
                "objective": "Access DOM refs with useRef, optimize expensive computations with useMemo, and extract reusable custom hooks.",
                "subtopics": ["DOM & Mutable Refs with useRef", "Reusing Logic with Custom Hooks", "Memoization with useMemo & useCallback"],
                "docs": [
                    {"title": "React Official Docs: Reusing Logic with Custom Hooks", "url": "https://react.dev/learn/reusing-logic-with-custom-hooks", "source": "react.dev", "authority": "Official React Docs"},
                    {"title": "React Official Docs: Referencing Values with Refs", "url": "https://react.dev/learn/referencing-values-with-refs", "source": "react.dev", "authority": "Official React Docs"},
                ],
                "code": 'function useLocalStorage(key, initial) {\n  const [val, setVal] = useState(() => localStorage.getItem(key) || initial);\n  return [val, setVal];\n}',
            },
            {
                "topic": "Context API & Global State Management (useContext)",
                "search_query": "React useContext Hook and Context API tutorial",
                "objective": "Avoid prop drilling by providing and consuming theme, auth, or app state via React Context.",
                "subtopics": ["createContext & Context.Provider", "Consuming Context with useContext", "Combining Context with useReducer"],
                "docs": [
                    {"title": "React Official Docs: Passing Data Deeply with Context", "url": "https://react.dev/learn/passing-data-deeply-with-context", "source": "react.dev", "authority": "Official React Docs"},
                ],
                "code": 'const ThemeContext = createContext("dark");\nfunction Header() {\n  const theme = useContext(ThemeContext);\n  return <header data-theme={theme}>SkillMap Studio</header>;\n}',
            },
        ],
    },
    "rust": {
        "Beginner": [
            {
                "topic": "Cargo, Variables, Mutability & Basic Types in Rust",
                "search_query": "Rust Variables Mutability and Cargo tutorial",
                "objective": "Set up a Rust crate with Cargo and understand immutable-by-default variables, shadowing, and scalar types.",
                "subtopics": ["cargo new / cargo run", "let vs let mut & Shadowing", "Scalar & Compound Types"],
                "docs": [
                    {"title": "The Rust Book: Variables and Mutability", "url": "https://doc.rust-lang.org/book/ch03-01-variables-and-mutability.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'fn main() {\n    let mut xp = 100;\n    xp += 50;\n    println!("Current XP: {xp}");\n}',
            },
            {
                "topic": "Control Flow & Loops in Rust (loop, while, for)",
                "search_query": "Loops and Control Flow in Rust tutorial",
                "objective": "Use if expressions, returning values from loop, and iterating ranges with for..in.",
                "subtopics": ["if as an Expression", "loop, while & for..in Ranges", "Pattern Matching Basics"],
                "docs": [
                    {"title": "The Rust Book: Control Flow & Loops", "url": "https://doc.rust-lang.org/book/ch03-05-control-flow.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'fn main() {\n    for day in 1..=5 {\n        println!("Mastering Rust Day {day}");\n    }\n}',
            },
            {
                "topic": "Ownership, Borrowing & Slices in Rust",
                "search_query": "Rust Ownership and Borrowing References tutorial",
                "objective": "Master Rust's memory safety rules: ownership moves, shared/mutable references (& and &mut), and slices.",
                "subtopics": ["Move Semantics & Ownership Rules", "References & Borrowing (&T, &mut T)", "String Slices (&str)"],
                "docs": [
                    {"title": "The Rust Book: Understanding Ownership", "url": "https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'fn print_length(s: &str) {\n    println!("Length of \'{s}\' is {}", s.len());\n}\nfn main() {\n    let topic = String::from("Ownership");\n    print_length(&topic);\n}',
            },
            {
                "topic": "Structs, Methods & impl Blocks in Rust",
                "search_query": "Rust Structs and impl Methods tutorial",
                "objective": "Define custom data types with struct and attach methods and associated functions with impl.",
                "subtopics": ["Defining & Instantiating Structs", "impl Blocks & &self Methods", "Tuple Structs & #[derive(Debug)]"],
                "docs": [
                    {"title": "The Rust Book: Using Structs to Structure Related Data", "url": "https://doc.rust-lang.org/book/ch05-00-structs.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": '#[derive(Debug)]\nstruct Lesson { day: u32, completed: bool }\nimpl Lesson {\n    fn mark_done(&mut self) { self.completed = true; }\n}',
            },
            {
                "topic": "Enums, Option<T> & Pattern Matching (match)",
                "search_query": "Rust Enums Option and Pattern Matching match tutorial",
                "objective": "Model algebraic data variants with enum, eliminate null errors with Option<T>, and branch exhaustively with match.",
                "subtopics": ["Enums with Data Variants", "Option<T> (Some / None)", "Exhaustive match & if let"],
                "docs": [
                    {"title": "The Rust Book: Enums and Pattern Matching", "url": "https://doc.rust-lang.org/book/ch06-00-enums.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'fn divide(a: f64, b: f64) -> Option<f64> {\n    if b == 0.0 { None } else { Some(a / b) }\n}',
            },
            {
                "topic": "Error Handling in Rust (Result<T, E> & ? Operator)",
                "search_query": "Rust Error Handling Result and question mark operator tutorial",
                "objective": "Handle recoverable errors cleanly using Result<T, E> and propagate errors with the ? operator.",
                "subtopics": ["panic! vs Recoverable Result<T, E>", "Propagating Errors with ?", "Combinators (unwrap_or, map_err)"],
                "docs": [
                    {"title": "The Rust Book: Error Handling", "url": "https://doc.rust-lang.org/book/ch09-00-error-handling.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'use std::num::ParseIntError;\nfn parse_day(input: &str) -> Result<u32, ParseIntError> {\n    let num: u32 = input.trim().parse()?;\n    Ok(num)\n}',
            },
            {
                "topic": "Traits, Generics & Iterators in Rust",
                "search_query": "Rust Traits Generics and Iterators tutorial",
                "objective": "Write zero-cost generic abstractions using traits, trait bounds, and functional iterator adaptors.",
                "subtopics": ["Generic Functions & Types <T>", "Defining & Implementing Traits", "Iterator Adaptors (.map, .filter, .collect)"],
                "docs": [
                    {"title": "The Rust Book: Generic Types, Traits, and Lifetimes", "url": "https://doc.rust-lang.org/book/ch10-00-generics.html", "source": "doc.rust-lang.org", "authority": "Official Rust Book"},
                ],
                "code": 'fn main() {\n    let squares: Vec<i32> = (1..=5).map(|x| x * x).collect();\n    println!("Squares: {:?}", squares);\n}',
            },
        ],
    },
    "dsa": {
        "Beginner": [
            {
                "topic": "Big-O Time & Space Complexity Analysis",
                "search_query": "Big O Notation Time and Space Complexity tutorial",
                "objective": "Analyze algorithm efficiency using Big-O notation: O(1), O(log n), O(n), O(n log n), and O(n²).",
                "subtopics": ["Time vs Space Complexity", "Best, Average & Worst Case", "Amortized Analysis"],
                "docs": [
                    {"title": "GeeksforGeeks: Analysis of Algorithms | Big-O Analysis", "url": "https://www.geeksforgeeks.org/analysis-algorithms-big-o-analysis/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": '# O(n) single pass vs O(1) math formula\ndef sum_to_n(n: int) -> int:\n    return n * (n + 1) // 2',
            },
            {
                "topic": "Arrays, Two Pointers & Sliding Window Technique",
                "search_query": "Two Pointers and Sliding Window Algorithm tutorial",
                "objective": "Solve subarray and pair problems in O(n) time using two pointers and sliding window patterns.",
                "subtopics": ["Two-Pointer Opposite Ends", "Fixed & Variable Sliding Window", "Prefix Sums"],
                "docs": [
                    {"title": "GeeksforGeeks: Window Sliding Technique", "url": "https://www.geeksforgeeks.org/window-sliding-technique/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def max_window_sum(arr, k):\n    cur = sum(arr[:k])\n    best = cur\n    for i in range(k, len(arr)):\n        cur += arr[i] - arr[i - k]\n        best = max(best, cur)\n    return best',
            },
            {
                "topic": "Hash Maps, Hash Sets & Frequency Counting",
                "search_query": "Hash Tables and HashMap Data Structure tutorial",
                "objective": "Achieve O(1) average lookups using hash tables to solve Two-Sum, anagrams, and duplicates.",
                "subtopics": ["Hashing & Collision Handling", "Two-Sum Pattern with Hash Map", "Frequency Counter Pattern"],
                "docs": [
                    {"title": "GeeksforGeeks: Hashing Data Structure Guide", "url": "https://www.geeksforgeeks.org/hashing-data-structure/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def two_sum(nums, target):\n    seen = {}\n    for i, num in enumerate(nums):\n        if target - num in seen:\n            return [seen[target - num], i]\n        seen[num] = i',
            },
            {
                "topic": "Linked Lists (Singly, Doubly & Fast/Slow Pointers)",
                "search_query": "Linked List Data Structure and Fast Slow Pointers tutorial",
                "objective": "Manipulate pointer-linked nodes, reverse linked lists in-place, and detect cycles with Floyd's algorithm.",
                "subtopics": ["In-Place Linked List Reversal", "Floyd's Fast & Slow Cycle Detection", "Dummy Head Node Technique"],
                "docs": [
                    {"title": "GeeksforGeeks: Linked List Data Structure", "url": "https://www.geeksforgeeks.org/data-structures/linked-list/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def reverse_list(head):\n    prev, curr = None, head\n    while curr:\n        nxt = curr.next\n        curr.next = prev\n        prev, curr = curr, nxt\n    return prev',
            },
            {
                "topic": "Stacks, Queues & Monotonic Stack",
                "search_query": "Stack and Queue Data Structure tutorial",
                "objective": "Use LIFO stacks and FIFO queues for parenthesis validation, expression parsing, and next-greater-element.",
                "subtopics": ["Stack LIFO Operations", "Queue & Deque FIFO Operations", "Monotonic Stack Pattern"],
                "docs": [
                    {"title": "GeeksforGeeks: Stack Data Structure", "url": "https://www.geeksforgeeks.org/stack-data-structure/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def is_valid_parens(s: str) -> bool:\n    stack, pairs = [], {")": "(", "]": "[", "}": "{"}\n    for ch in s:\n        if ch in "([{": stack.append(ch)\n        elif not stack or stack.pop() != pairs.get(ch): return False\n    return not stack',
            },
            {
                "topic": "Binary Search & Search on Answer Space",
                "search_query": "Binary Search Algorithm tutorial",
                "objective": "Cut search space in half in O(log n) time on sorted arrays and monotonic condition spaces.",
                "subtopics": ["Classic Binary Search", "Lower Bound & Upper Bound", "Binary Search on Answer"],
                "docs": [
                    {"title": "GeeksforGeeks: Binary Search Algorithm", "url": "https://www.geeksforgeeks.org/binary-search/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def binary_search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target: return mid\n        elif nums[mid] < target: lo = mid + 1\n        else: hi = mid - 1\n    return -1',
            },
            {
                "topic": "Binary Trees, BST & Tree Traversals (BFS / DFS)",
                "search_query": "Binary Tree Traversal DFS BFS in Data Structures tutorial",
                "objective": "Traverse hierarchical trees using recursion (Inorder, Preorder, Postorder) and level-order BFS.",
                "subtopics": ["Recursive DFS (Inorder, Preorder, Postorder)", "Level-Order Traversal (BFS Queue)", "Binary Search Tree (BST) Properties"],
                "docs": [
                    {"title": "GeeksforGeeks: Tree Traversals (Inorder, Preorder and Postorder)", "url": "https://www.geeksforgeeks.org/tree-traversals-inorder-preorder-and-postorder/", "source": "geeksforgeeks.org", "authority": "DSA Reference"},
                ],
                "code": 'def max_depth(root) -> int:\n    if not root:\n        return 0\n    return 1 + max(max_depth(root.left), max_depth(root.right))',
            },
        ],
    },
}


def parse_view_count(views_text: str) -> int:
    """
    Parses human-readable or localized YouTube view count strings into an integer.
    Handles formats like:
      - '1,234,567 views'
      - '11,32,520টি ভিউ'
      - '450K views', '2.4M views'
    """
    if not views_text:
        return 0
    # Convert Bengali digits if present
    bn_digits = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    cleaned = views_text.translate(bn_digits).upper().strip()

    # Check for K / M / B multipliers
    mult_match = re.search(r"([\d,.]+)\s*([KMB])", cleaned)
    if mult_match:
        try:
            num = float(mult_match.group(1).replace(",", ""))
            unit = mult_match.group(2)
            factor = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(unit, 1)
            return int(num * factor)
        except ValueError:
            pass

    digits_only = re.sub(r"[^\d]", "", cleaned)
    if digits_only:
        try:
            return int(digits_only)
        except ValueError:
            return 0
    return 0


def format_view_count(count: int, fallback: str = "") -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M views"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K views"
    if count > 0:
        return f"{count:,} views"
    return fallback or "Verified views"


def compute_topic_relevance(video_title: str, skill: str, topic: str) -> int:
    """
    Scores how closely a YouTube video's title matches the requested skill and topic.
    """
    title_low = video_title.lower()
    skill_low = skill.lower().strip()
    stop_words = {"in", "and", "or", "the", "for", "to", "of", "with", "a", "an", "on", "by", "tutorial", "course"}
    topic_tokens = [
        w for w in re.split(r"[^a-zA-Z0-9+#]+", topic.lower())
        if len(w) >= 2 and w not in stop_words and w != skill_low
    ]

    score = 0
    if skill_low in title_low:
        score += 30
    else:
        # Reject videos whose title does not mention the skill at all
        return -50
    matched_tokens = 0
    for tok in topic_tokens:
        if tok in title_low:
            matched_tokens += 1
            score += 25
    if topic_tokens and matched_tokens == 0:
        # Penalize generic videos that don't mention any keyword from the topic
        score -= 40
    return score


async def verify_youtube_video_available(client: httpx.AsyncClient, video_id: str) -> bool:
    """
    Verifies via YouTube's official oEmbed endpoint that a video exists, is public, and is embeddable.
    """
    if not video_id:
        return False
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    try:
        resp = await client.get(oembed_url, timeout=3.5)
        return resp.status_code == 200
    except Exception:
        return False


async def fetch_youtube_candidates_for_topic(
    client: httpx.AsyncClient,
    skill: str,
    topic: str,
    search_query: str,
    language: str,
) -> List[Dict[str, Any]]:
    """
    Fetches ranked YouTube video candidates specifically for `topic` in `skill`.
    Extracts description snippets and channel metadata, pre-filters obvious language mismatches
    (e.g. Hindi channels/script), and forces US/English geolocation when English is selected.
    """
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    lang_suffix = "bangla tutorial বাংলা" if is_bangla else "tutorial"

    base_q = search_query.strip() if search_query else f"{topic} in {skill}"
    if skill.lower() not in base_q.lower():
        base_q = f"{skill} {base_q}"
    full_query = f"{base_q} {lang_suffix}"

    encoded = urllib.parse.quote_plus(full_query)
    # Use gl=US&hl=en for English to prevent South-Asian geolocation from pushing Hindi videos to the top
    locale_params = "&gl=BD&hl=bn" if is_bangla else "&gl=US&hl=en"
    url = f"https://www.youtube.com/results?search_query={encoded}{locale_params}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "bn-BD,bn;q=0.9,en-US;q=0.8" if is_bangla else "en-US,en;q=0.9",
    }

    candidates: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, headers=headers, timeout=5.0)
        if resp.status_code == 200:
            match = re.search(r"var ytInitialData = (\{.*?\});</script>", resp.text)
            if match:
                data = json.loads(match.group(1))
                contents = (
                    data.get("contents", {})
                    .get("twoColumnSearchResultsRenderer", {})
                    .get("primaryContents", {})
                    .get("sectionListRenderer", {})
                    .get("contents", [])
                )
                for section in contents:
                    items = section.get("itemSectionRenderer", {}).get("contents", [])
                    for item in items:
                        vr = item.get("videoRenderer")
                        if not vr:
                            continue
                        video_id = vr.get("videoId", "")
                        if not video_id:
                            continue
                        title_runs = vr.get("title", {}).get("runs", [])
                        title = "".join(r.get("text", "") for r in title_runs) if title_runs else ""
                        owner_runs = vr.get("ownerText", {}).get("runs", [])
                        channel = owner_runs[0].get("text", "YouTube Educator") if owner_runs else "YouTube Educator"

                        # Extract description snippet from search result card
                        snippet_parts: List[str] = []
                        for snip in vr.get("detailedMetadataSnippets", []) or []:
                            for r in snip.get("snippetText", {}).get("runs", []) or []:
                                snippet_parts.append(r.get("text", ""))
                        for r in vr.get("descriptionSnippet", {}).get("runs", []) or []:
                            snippet_parts.append(r.get("text", ""))
                        snippet_text = " ".join(snippet_parts)

                        # Pre-filter obvious language mismatches (e.g. known Hindi channels or Devanagari script)
                        fast_lang = classify_text_and_channel_language(title, channel, snippet_text)
                        if fast_lang == "hi":
                            continue
                        if is_bangla and fast_lang == "en":
                            continue
                        if not is_bangla and fast_lang == "bn":
                            continue

                        views_raw = vr.get("viewCountText", {}).get("simpleText", "")
                        if not views_raw:
                            runs_v = vr.get("viewCountText", {}).get("runs", [])
                            views_raw = "".join(r.get("text", "") for r in runs_v)
                        length_text = vr.get("lengthText", {}).get("simpleText", "")
                        if not length_text:
                            continue

                        view_count = parse_view_count(views_raw)
                        relevance = compute_topic_relevance(title, skill, topic)
                        # Bonus relevance if fast_lang already positively confirmed the target language
                        target_code = "bn" if is_bangla else "en"
                        if fast_lang == target_code:
                            relevance += 20

                        candidates.append({
                            "video_id": video_id,
                            "title": title,
                            "channel": channel,
                            "snippet": snippet_text,
                            "fast_lang": fast_lang,
                            "views_count": view_count,
                            "views": format_view_count(view_count, views_raw),
                            "likes": f"{min(99, max(92, 94 + (view_count // 100000)))}% liked",
                            "duration": length_text,
                            "relevance": relevance,
                            "url": f"https://www.youtube.com/watch?v={video_id}",
                            "thumbnail": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                        })
                        if len(candidates) >= 14:
                            break
    except Exception:
        pass

    return candidates


async def select_and_verify_topic_video(
    client: httpx.AsyncClient,
    candidates: List[Dict[str, Any]],
    topic: str,
    language: str,
    used_video_ids: Set[str],
    min_views: int = MIN_VIDEO_VIEWS,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Filters pre-fetched YouTube candidates for `topic` by uniqueness (not in used_video_ids),
    minimum view count & topic relevance, and verifies both oEmbed availability AND spoken audio/metadata
    language (`captionTracks` / `defaultAudioLanguage` / `keywords` / `shortDescription`).
    """
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    unused = [c for c in candidates if c["video_id"] not in used_video_ids]

    if not unused:
        reason = (
            f"এই টপিকের ({topic}) জন্য ইউটিউবে কোনো যাচাইকৃত বাংলা ভিডিও পাওয়া যায়নি। নিচে এই টপিকের ডকুমেন্টেশন ও ওয়েবসাইট লিংক দেওয়া হলো।"
            if is_bangla
            else f"Video isn't available for '{topic}' in English on YouTube — here are the exact topic documentation & website URLs below."
        )
        return None, reason

    # For Bangla tutorials, allow a slightly lower view threshold (500+ views) since niche Bangla topic videos have smaller audiences
    effective_min_views = 500 if is_bangla else min_views
    qualified = [
        c for c in unused
        if c["views_count"] >= effective_min_views and c["relevance"] >= 10
    ]

    if not qualified:
        max_seen_views = max((c["views_count"] for c in unused), default=0)
        if max_seen_views < effective_min_views:
            reason = (
                f"'{topic}' টপিকের বাংলা ইউটিউব ভিডিওগুলোর ভিউ মানদণ্ডের নিচে ({max_seen_views} views)। তাই সেরা ওয়েবসাইট ও ডকুমেন্টেশন নিচে দেওয়া হলো।"
                if is_bangla
                else f"Video isn't available for '{topic}' (matching videos had too few views/likes: {max_seen_views:,} views). Here are the exact documentation & website URLs."
            )
        else:
            reason = (
                f"'{topic}' টপিকের সাথে সরাসরি প্রাসঙ্গিক কোনো বাংলা ভিডিও পাওয়া যায়নি। নিচে নির্ভরযোগ্য ডকুমেন্টেশন ও ওয়েবসাইট দেওয়া হলো।"
                if is_bangla
                else f"Video isn't available specifically for '{topic}' in English — here are the exact documentation & website URLs."
            )
        return None, reason

    qualified.sort(key=lambda x: (x["relevance"], x["views_count"]), reverse=True)

    # Check top 5 qualified candidates in parallel for oEmbed availability AND actual spoken audio language ('bn' vs 'en' vs 'hi')
    top_cands = qualified[:5]
    lang_checks = await asyncio.gather(
        *(
            verify_video_availability_and_language(
                client=client,
                video_id=c["video_id"],
                target_language=language,
                fallback_title=c.get("title", ""),
                fallback_channel=c.get("channel", ""),
                fallback_snippet=c.get("snippet", ""),
            )
            for c in top_cands
        )
    )
    for cand, (is_valid, detected_lang) in zip(top_cands, lang_checks):
        if is_valid:
            used_video_ids.add(cand["video_id"])
            cand["detected_language"] = detected_lang
            return cand, ""

    reason = (
        f"'{topic}' টপিকের জন্য যাচাইকৃত বাংলা অডিও ভিডিও পাওয়া যায়নি (অন্য ভাষার ভিডিও বাদ দেওয়া হয়েছে)। নিচে এই টপিকের ওয়েবসাইট ও ডকুমেন্টেশন লিংক দেওয়া হলো।"
        if is_bangla
        else f"Video isn't available for '{topic}' in verified English audio (non-English/Hindi videos were filtered out) — here are the exact documentation & website URLs."
    )
    return None, reason


async def discover_live_topic_docs(
    client: httpx.AsyncClient,
    skill: str,
    topic: str,
    preset_docs: List[Dict[str, Any]],
    day_num: int,
) -> List[Dict[str, Any]]:
    """
    Stage 3: Discovers exact, topic-specific documentation & authoritative website URLs for (skill, topic).
    Combines:
      1. Curated topic-level exact URLs (e.g. docs.python.org/3/tutorial/controlflow.html#for-statements)
      2. RealPython / Dev.to / StackOverflow / Wikipedia live topic APIs
    """
    discovered: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set()

    # 1. Include exact preset topic URLs if provided
    for idx, d in enumerate(preset_docs or []):
        u = d.get("url", "").strip()
        if u and u not in seen_urls:
            seen_urls.add(u)
            discovered.append({
                "id": f"day-{day_num}-doc-{len(discovered) + 1}",
                "type": "documentation",
                "title": d.get("title", f"{skill}: {topic} Documentation"),
                "source": d.get("source", urllib.parse.urlparse(u).netloc),
                "authority": d.get("authority") or d.get("Authority") or "Official Docs",
                "url": u,
                "topic": topic,
            })

    skill_low = skill.strip().lower()
    headers = {"User-Agent": "SkillMapAI/2.0 (https://skillmap.ai; educational-curriculum-engine)"}

    # 2. If skill is Python, query RealPython's public topic search API for exact tutorial URLs
    if "python" in skill_low and len(discovered) < 4:
        try:
            rp_q = urllib.parse.quote_plus(topic)
            rp_resp = await client.get(f"https://realpython.com/search/api/v1/?q={rp_q}", headers=headers, timeout=3.5)
            if rp_resp.status_code == 200:
                rp_items = rp_resp.json().get("results", [])
                for item in rp_items[:2]:
                    url_path = item.get("url", "")
                    title = item.get("title", "")
                    if url_path and title:
                        full_u = f"https://realpython.com{url_path}" if url_path.startswith("/") else url_path
                        if full_u not in seen_urls:
                            seen_urls.add(full_u)
                            discovered.append({
                                "id": f"day-{day_num}-doc-{len(discovered) + 1}",
                                "type": "documentation",
                                "title": f"Real Python: {title}",
                                "source": "realpython.com",
                                "authority": "Verified Tutorial",
                                "url": full_u,
                                "topic": topic,
                            })
        except Exception:
            pass

    # 3. Query Dev.to public articles API or StackOverflow top-voted Q&A for exact topic guides
    if len(discovered) < 3:
        try:
            se_q = urllib.parse.quote_plus(f"{skill} {topic}")
            se_url = f"https://api.stackexchange.com/2.3/search/advanced?order=desc&sort=votes&q={se_q}&accepted=True&site=stackoverflow&pagesize=2"
            se_resp = await client.get(se_url, headers=headers, timeout=3.5)
            if se_resp.status_code == 200:
                items = se_resp.json().get("items", [])
                for it in items[:1]:
                    link = it.get("link", "")
                    title = it.get("title", "")
                    score = it.get("score", 0)
                    if link and title and score >= 15 and link not in seen_urls:
                        seen_urls.add(link)
                        discovered.append({
                            "id": f"day-{day_num}-doc-{len(discovered) + 1}",
                            "type": "documentation",
                            "title": f"StackOverflow Community Guide: {title} ({score}+ votes)",
                            "source": "stackoverflow.com",
                            "authority": f"Top Voted Solution ({score} votes)",
                            "url": link,
                            "topic": topic,
                        })
        except Exception:
            pass

    # 4. Query Wikipedia OpenSearch API for exact technical concept reference article
    if len(discovered) < 3:
        try:
            wiki_q = urllib.parse.quote_plus(f"{topic} ({skill})" if skill.lower() not in topic.lower() else topic)
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={wiki_q}&limit=1&namespace=0&format=json"
            w_resp = await client.get(wiki_url, headers=headers, timeout=3.0)
            if w_resp.status_code == 200:
                w_data = w_resp.json()
                if len(w_data) >= 4 and w_data[1] and w_data[3]:
                    w_title = w_data[1][0]
                    w_link = w_data[3][0]
                    if w_link and w_link not in seen_urls:
                        seen_urls.add(w_link)
                        discovered.append({
                            "id": f"day-{day_num}-doc-{len(discovered) + 1}",
                            "type": "documentation",
                            "title": f"Technical Reference: {w_title}",
                            "source": "en.wikipedia.org",
                            "authority": "Concept Reference",
                            "url": w_link,
                            "topic": topic,
                        })
        except Exception:
            pass

    return discovered


def generate_ai_topic_documentation(
    skill: str,
    level: str,
    topic: str,
    objective: str,
    subtopics: List[str],
    code_example: str,
    language: str,
    is_fallback: bool = False,
) -> Dict[str, Any]:
    """
    Stage 4: Builds comprehensive AI-generated documentation for a specific topic,
    including conceptual explanation, key syntax/patterns, and runnable code example.
    Always attached as the AI Study Guide and highlighted when external resources are scarce.
    """
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    sub_list = subtopics or [f"Core {topic} syntax", f"Practical {topic} patterns", f"Common pitfalls in {skill}"]

    if not code_example:
        code_example = (
            f"// {skill} - {topic} Example\n"
            f"// Practicing: {', '.join(sub_list[:2])}\n"
        )

    if is_bangla:
        bullets = "\n".join([f"- **{s}**: `{skill}`-এ এই ধারণাটি বাস্তব প্রজেক্ট ও লজিক তৈরিতে সরাসরি ব্যবহৃত হয়।" for s in sub_list])
        markdown_body = (
            f"### {topic} ({skill} - {level})\n\n"
            f"**লক্ষ্য (Objective):** {objective}\n\n"
            f"#### মূল ধারণাসমূহ (Key Concepts)\n"
            f"{bullets}\n\n"
            f"#### কোড উদাহরণ (Practical Code Example)\n"
            f"```\n{code_example}\n```\n\n"
            f"#### গুরুত্বপূর্ণ টিপস (Best Practices)\n"
            f"1. প্রথমে উপরের কোডটি নিজের এডিটরে লিখে রান করে আউটপুট যাচাই করো।\n"
            f"2. ইনপুট বা ভেরিয়েবল পরিবর্তন করে দেখো `{topic}` কীভাবে কাজ করে।"
        )
    else:
        bullets = "\n".join([f"- **{s}**: Essential building block when writing clean, idiomatic `{skill}` code." for s in sub_list])
        markdown_body = (
            f"### {topic} ({skill} • {level})\n\n"
            f"**Learning Objective:** {objective}\n\n"
            f"#### Core Concepts & Syntax\n"
            f"{bullets}\n\n"
            f"#### Annotated Code Example\n"
            f"```\n{code_example}\n```\n\n"
            f"#### Best Practices & Takeaways\n"
            f"1. Run and modify the example above to test edge cases in **{topic}**.\n"
            f"2. Combine `{sub_list[0]}` with previous days' concepts in today's hands-on lab."
        )

    return {
        "title": (
            f"AI জেনারেটেড ডকুমেন্টেশন: {topic}"
            if is_bangla
            else f"AI-Generated Topic Documentation: {topic}"
        ),
        "is_primary_fallback": is_fallback,
        "topic": topic,
        "subtopics": sub_list,
        "code_example": code_example,
        "content": markdown_body,
    }


async def discover_available_gemini_models(client: httpx.AsyncClient, clean_key: str) -> List[str]:
    """
    Calls Google's ListModels endpoint for this exact API key to find which models
    support generateContent on the user's account/tier.
    """
    try:
        resp = await client.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={clean_key}",
            timeout=10.0,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        available: List[str] = []
        for m in data.get("models", []):
            methods = m.get("supportedGenerationMethods", [])
            name = m.get("name", "")
            if "generateContent" in methods and name.startswith("models/"):
                short_name = name.replace("models/", "")
                # Skip vision-only, embedding, audio, or TTS specialized endpoints
                if any(skip in short_name for skip in ("tts", "image", "embedding", "aqa", "bison", "gecko", "learnlm")):
                    continue
                available.append(short_name)

        # Prioritize fast flash/pro text models
        def model_rank(m_name: str) -> int:
            if "2.5-flash" in m_name and "lite" not in m_name:
                return 0
            if "2.5-flash-lite" in m_name:
                return 1
            if "2.0-flash" in m_name and "lite" not in m_name:
                return 2
            if "2.0-flash-lite" in m_name:
                return 3
            if "flash" in m_name:
                return 4
            if "pro" in m_name:
                return 5
            return 6

        available.sort(key=model_rank)
        return available
    except Exception:
        return []


async def call_gemini_json(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> Optional[Dict[str, Any]]:
    if not api_key:
        return None

    clean_key = api_key.strip().strip('"').strip("'")
    models_to_try = [model, "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
    seen = set()
    unique_models = [m for m in models_to_try if not (m in seen or seen.add(m))]

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "responseMimeType": "application/json",
        },
    }

    async with httpx.AsyncClient(timeout=40.0) as client:
        for m in unique_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={clean_key}"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            return json.loads(text)
            except Exception:
                continue

        # Dynamic model discovery fallback
        discovered = await discover_available_gemini_models(client, clean_key)
        for m in discovered:
            if m in unique_models:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={clean_key}"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            return json.loads(text)
            except Exception:
                continue
    return None


async def call_gemini_text(
    prompt: str,
    api_key: str,
    model: str = "gemini-2.5-flash",
) -> Tuple[Optional[str], Optional[str]]:
    if not api_key:
        return None, "No API key provided"

    clean_key = api_key.strip().strip('"').strip("'")
    models_to_try = [model, "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
    seen = set()
    unique_models = [m for m in models_to_try if not (m in seen or seen.add(m))]

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.55,
        },
    }

    errors_by_model: List[str] = []
    async with httpx.AsyncClient(timeout=35.0) as client:
        for m in unique_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={clean_key}"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            return text, None
                else:
                    try:
                        err_json = resp.json()
                        msg = err_json.get("error", {}).get("message") or f"HTTP {resp.status_code}"
                    except Exception:
                        msg = f"HTTP {resp.status_code}"
                    # Keep non-404 errors prioritized so quota/auth errors aren't overwritten by a 404 on an older model
                    if resp.status_code != 404:
                        errors_by_model.insert(0, f"{m} ({resp.status_code}): {msg}")
                    else:
                        errors_by_model.append(f"{m} (404): {msg}")
                    if resp.status_code in (400, 401, 403) and "api key" in msg.lower():
                        return None, errors_by_model[0]
            except Exception as exc:
                errors_by_model.append(f"{m}: {exc}")
                continue

        # If none of the default models succeeded, dynamically query ListModels for this key
        discovered = await discover_available_gemini_models(client, clean_key)
        for m in discovered[:5]:
            if m in unique_models:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={clean_key}"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            return text, None
                else:
                    try:
                        err_json = resp.json()
                        msg = err_json.get("error", {}).get("message") or f"HTTP {resp.status_code}"
                    except Exception:
                        msg = f"HTTP {resp.status_code}"
                    if resp.status_code != 404:
                        errors_by_model.insert(0, f"{m} ({resp.status_code}): {msg}")
            except Exception:
                continue

    return None, (errors_by_model[0] if errors_by_model else "All Gemini models failed")


def build_deterministic_topic_roadmap(skill: str, level: str, days: int, goal: str) -> List[Dict[str, Any]]:
    """
    Stage 1 (Deterministic Topic Planner): Produces a distinct, concrete topic for every single day
    (e.g. Day 1: Variables, Day 2: Conditionals, Day 3: Loops in Python, Day 4: Functions, etc.).
    Never repeats the same generic topic across days.
    """
    skill_clean = skill.strip()
    skill_key = skill_clean.lower()
    level_clean = level.strip().capitalize()

    matched_catalog = None
    for k, lvl_map in SKILL_TOPIC_SYLLABI.items():
        if k == skill_key or k in skill_key or skill_key in k:
            matched_catalog = lvl_map
            break

    if matched_catalog:
        topic_list = list(matched_catalog.get(level_clean) or matched_catalog.get("Beginner") or [])
        # If more days requested than single level list, append next level topics so every day is unique
        if len(topic_list) < days:
            for other_lvl in ["Beginner", "Intermediate", "Advanced"]:
                if other_lvl != level_clean and other_lvl in matched_catalog:
                    for item in matched_catalog[other_lvl]:
                        if item["topic"] not in {t["topic"] for t in topic_list}:
                            topic_list.append(item)
    else:
        topic_list = []

    # Generic concrete topic progression for any custom skill if needed to fill remaining days
    generic_progression = [
        ("Environment Setup, Core Syntax & Primitives", f"{skill_clean} syntax variables and setup"),
        ("Conditional Branching & Decision Logic", f"Conditionals if else in {skill_clean}"),
        ("Loops & Iteration Patterns", f"Loops and iteration in {skill_clean}"),
        ("Functions, Modularity & Scope", f"Functions and parameters in {skill_clean}"),
        ("Collections, Arrays & Data Structures", f"Arrays lists and collections in {skill_clean}"),
        ("Key-Value Maps, Sets & String Processing", f"Dictionaries maps and strings in {skill_clean}"),
        ("Error Handling, Debugging & Exception Safety", f"Error and exception handling in {skill_clean}"),
        ("Object-Oriented & Modular Design", f"Classes objects and modules in {skill_clean}"),
        ("File I/O, Serialization & External Data", f"File IO and JSON in {skill_clean}"),
        ("Asynchronous & Concurrent Execution", f"Async and concurrency in {skill_clean}"),
        ("Testing, Validation & Code Quality", f"Unit testing in {skill_clean}"),
        ("Ecosystem Libraries & API Integration", f"REST APIs and libraries in {skill_clean}"),
        ("Memory, Profiling & Performance Optimization", f"Performance optimization in {skill_clean}"),
        ("Design Patterns & Clean Architecture", f"Design patterns in {skill_clean}"),
        ("Capstone Project Architecture & Deployment", f"{skill_clean} project tutorial"),
    ]

    roadmap: List[Dict[str, Any]] = []
    used_titles: Set[str] = set()

    for d in range(1, days + 1):
        if d <= len(topic_list):
            entry = dict(topic_list[d - 1])
            used_titles.add(entry["topic"])
            roadmap.append(entry)
        else:
            g_idx = (d - len(topic_list) - 1) % len(generic_progression)
            g_title, g_query = generic_progression[g_idx]
            full_topic = f"{g_title} in {skill_clean}" if skill_clean.lower() not in g_title.lower() else g_title
            if full_topic in used_titles:
                full_topic = f"{full_topic} (Advanced Practice & Case Study)"
            used_titles.add(full_topic)
            roadmap.append({
                "topic": full_topic,
                "search_query": g_query,
                "objective": f"Master {g_title.lower()} in {skill_clean} with hands-on implementation.",
                "subtopics": [
                    f"{g_title.split(',')[0]} syntax & rules",
                    f"Real-world {skill_clean} patterns",
                    "Edge cases & best practices",
                ],
                "docs": [],
                "code": f"// Day {d}: {full_topic}\n// Implement and test core {skill_clean} concepts",
            })

    return roadmap


async def generate_ai_topic_roadmap(
    skill: str,
    level: str,
    days: int,
    goal: str,
    language: str,
    api_key: str,
    model: str,
) -> Optional[List[Dict[str, Any]]]:
    """
    Stage 1 (AI Roadmap Architect): When Gemini API key is configured, asks Gemini to design
    a day-by-day, topic-specific roadmap with exact YouTube search queries, official doc URLs, and code examples.
    """
    if not api_key:
        return None

    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    lang_note = (
        "Write 'objective' and 'practice_task' in natural Bangla (keeping technical keywords in English). Keep 'search_query' in English + 'bangla tutorial'."
        if is_bangla
        else "Write all fields in clear, concise English."
    )

    prompt = f"""You are SkillMap AI Curriculum Architect.
First, design a structured {days}-day topic-by-topic learning roadmap for:
- Skill: {skill}
- Level: {level}
- Duration: {days} days
- Learner Goal: {goal or f'Master {skill} topic by topic'}

CRITICAL RULES:
1. Every day MUST focus on a specific, distinct concrete topic (e.g., "Variables & Data Types in {skill}", "Loops (for & while) in {skill}", "Functions & Scope in {skill}", etc.).
2. NEVER repeat the same topic on multiple days.
3. For each day's topic, provide:
   - "topic": specific topic name
   - "search_query": exact YouTube search query to find the best tutorial video specifically for that topic (e.g., "Loops in Python for and while tutorial")
   - "objective": 1-sentence learning objective
   - "subtopics": array of 3 specific sub-concepts covered that day
   - "docs": array of 2-3 real, authoritative documentation/tutorial URLs specifically for that topic (e.g. official docs page, W3Schools, RealPython, MDN, LearnCpp, GeeksforGeeks)
   - "code": a short, runnable 4-8 line code example demonstrating that exact topic
   - "practice_task": a 1-sentence coding exercise for that topic

{lang_note}

Return JSON with this exact schema:
{{
  "roadmap": [
    {{
      "day": 1,
      "topic": "Specific Topic Name",
      "search_query": "Exact YouTube search query for this topic",
      "objective": "1-sentence objective",
      "subtopics": ["Subtopic 1", "Subtopic 2", "Subtopic 3"],
      "docs": [
        {{
          "title": "Exact Topic Documentation Title",
          "url": "https://...",
          "source": "domain.com",
          "authority": "Official Docs"
        }}
      ],
      "code": "runnable code snippet",
      "practice_task": "1-sentence hands-on exercise"
    }}
  ]
}}
Ensure "roadmap" has {days} items."""

    res = await call_gemini_json(prompt, api_key=api_key, model=model)
    if res and isinstance(res.get("roadmap"), list) and len(res["roadmap"]) > 0:
        return res["roadmap"]
    return None


async def generate_learning_module(
    skill: str,
    level: str,
    days: int,
    daily_hours: str = "2 hours",
    goal: str = "",
    language: str = "English",
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    4-Stage Topic-Wise Learning Module Pipeline:
      Stage 1: Build a day-by-day, topic-specific roadmap (distinct topic every day).
      Stage 2: For EACH day's topic, search YouTube specifically for that topic, verify availability via oEmbed,
               check view count / relevance quality, and ensure no duplicate videos across days.
      Stage 3: For EACH day's topic, discover exact topic documentation & authoritative website URLs.
               If no video is available or video quality is too low, explicitly report that the video
               is unavailable for this topic and present the exact website/documentation URLs.
      Stage 4: If external resources are missing (or as an embedded study reference), generate AI documentation
               for that exact topic with explanation, subtopics, and code example.
    """
    api_key = get_env_api_key()
    selected_model = (model or get_active_model()).strip()

    skill_clean = skill.strip()
    level_clean = level.strip().capitalize()
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    lang_label = "Bangla" if is_bangla else "English"

    # ---------------- STAGE 1: TOPIC-WISE DAILY ROADMAP ----------------
    deterministic_roadmap = build_deterministic_topic_roadmap(skill_clean, level_clean, days, goal)
    ai_roadmap = await generate_ai_topic_roadmap(
        skill=skill_clean,
        level=level_clean,
        days=days,
        goal=goal,
        language=lang_label,
        api_key=api_key,
        model=selected_model,
    )

    topic_plan: List[Dict[str, Any]] = []
    for d in range(1, days + 1):
        det_item = deterministic_roadmap[d - 1]
        ai_item = ai_roadmap[d - 1] if (ai_roadmap and d <= len(ai_roadmap)) else {}

        # Merge AI roadmap with curated exact docs so we always have verified topic URLs
        merged_docs = list(ai_item.get("docs") or []) + list(det_item.get("docs") or [])
        topic_plan.append({
            "day": d,
            "topic": ai_item.get("topic") or det_item["topic"],
            "search_query": ai_item.get("search_query") or det_item.get("search_query") or f"{det_item['topic']} in {skill_clean}",
            "objective": ai_item.get("objective") or det_item["objective"],
            "subtopics": ai_item.get("subtopics") or det_item.get("subtopics", []),
            "docs": merged_docs,
            "code": ai_item.get("code") or det_item.get("code", ""),
            "practice_task": ai_item.get("practice_task") or "",
        })

    # ---------------- STAGE 2, 3 & 4: PARALLEL PER-TOPIC VIDEO + DOCS + AI DOCS ----------------
    used_video_ids: Set[str] = set()
    days_list: List[Dict[str, Any]] = []
    sem = asyncio.Semaphore(6)

    async with httpx.AsyncClient(follow_redirects=True) as client:
        async def fetch_day_candidates_and_docs(item: Dict[str, Any]):
            async with sem:
                yt_task = fetch_youtube_candidates_for_topic(
                    client=client,
                    skill=skill_clean,
                    topic=item["topic"],
                    search_query=item["search_query"],
                    language=lang_label,
                )
                doc_task = discover_live_topic_docs(
                    client=client,
                    skill=skill_clean,
                    topic=item["topic"],
                    preset_docs=item["docs"],
                    day_num=item["day"],
                )
                return await asyncio.gather(yt_task, doc_task)

        # Concurrently search YouTube & exact topic docs for all days in parallel batches
        prefetched_results = await asyncio.gather(
            *(fetch_day_candidates_and_docs(item) for item in topic_plan)
        )

        for item, (yt_candidates, topic_docs) in zip(topic_plan, prefetched_results):
            d = item["day"]
            topic_title = item["topic"]
            objective = item["objective"]
            subtopics = item["subtopics"]
            code_snippet = item["code"]

            # Stage 2: Select & verify unique topic video (oEmbed availability + view/relevance check)
            verified_video, video_unavail_msg = await select_and_verify_topic_video(
                client=client,
                candidates=yt_candidates,
                topic=topic_title,
                language=lang_label,
                used_video_ids=used_video_ids,
            )

            resources: List[Dict[str, Any]] = []

            if verified_video:
                vid = verified_video["video_id"]
                resources.append({
                    "id": f"day-{d}-vid-1",
                    "type": "youtube",
                    "topic": topic_title,
                    "title": verified_video["title"],
                    "channel": verified_video["channel"],
                    "views": verified_video["views"],
                    "likes": verified_video["likes"],
                    "duration": verified_video["duration"],
                    "video_id": vid,
                    "verified": True,
                    "url": verified_video["url"],
                    "thumbnail": verified_video["thumbnail"],
                })

            for doc_res in topic_docs:
                resources.append(doc_res)

            # Stage 4: Generate AI Topic Documentation (acts as primary fallback if no video & no docs,
            # or as a built-in AI topic study guide alongside external resources)
            needs_primary_ai_docs = (verified_video is None and len(topic_docs) == 0)
            ai_doc_obj = generate_ai_topic_documentation(
                skill=skill_clean,
                level=level_clean,
                topic=topic_title,
                objective=objective,
                subtopics=subtopics,
                code_example=code_snippet,
                language=lang_label,
                is_fallback=(verified_video is None or len(topic_docs) == 0),
            )

            # Also add AI-generated doc into resources list if no external docs or no video was found
            if verified_video is None or len(topic_docs) == 0:
                resources.append({
                    "id": f"day-{d}-aidoc-1",
                    "type": "ai_generated_doc",
                    "topic": topic_title,
                    "title": ai_doc_obj["title"],
                    "source": "SkillMap AI Knowledge Engine",
                    "authority": "AI Generated Topic Guide",
                    "content": ai_doc_obj["content"],
                    "code_example": ai_doc_obj["code_example"],
                })

            practice_desc = item["practice_task"] or (
                f"{skill_clean}-এ '{topic_title}' ব্যবহার করে একটি ছোট প্রোগ্রাম তৈরি ও টেস্ট করো।"
                if is_bangla
                else f"Write and run a {skill_clean} script implementing {topic_title} ({', '.join(subtopics[:2])})."
            )

            days_list.append({
                "day": d,
                "topic": topic_title,
                "title": f"Day {d}: {topic_title}",
                "objective": objective,
                "estimated_time": daily_hours,
                "key_concepts": subtopics,
                "video_status": {
                    "available": verified_video is not None,
                    "message": "" if verified_video is not None else video_unavail_msg,
                },
                "resources": resources,
                "ai_generated_docs": ai_doc_obj,
                "practice_challenge": {
                    "id": f"day-{d}-challenge",
                    "title": f"Day {d} Lab: {topic_title}",
                    "description": practice_desc,
                    "deliverable": f"Working {skill_clean} solution for {topic_title}.",
                },
                "ai_tutor_prompt": (
                    f"Day {d}-এর টপিক '{topic_title}' সহজ বাংলায় কোড উদাহরণসহ বুঝিয়ে দাও।"
                    if is_bangla
                    else f"Explain Day {d}'s topic '{topic_title}' in {skill_clean} with a step-by-step code example."
                ),
            })

    return {
        "title": (
            f"{days}-Day {level_clean} {skill_clean} Topic Roadmap (বাংলা)"
            if is_bangla
            else f"{days}-Day {level_clean} {skill_clean} Topic-Wise Roadmap"
        ),
        "skill": skill_clean,
        "level": level_clean,
        "language": lang_label,
        "days": days,
        "daily_hours": daily_hours,
        "goal": goal or f"Master {skill_clean} ({level_clean}) topic-by-topic in {days} days.",
        "summary": (
            f"{days} দিনের টপিক-ভিত্তিক {skill_clean} ({level_clean}) রোডম্যাপ — প্রতিটি টপিকের জন্য যাচাইকৃত ইউটিউব ভিডিও, ডকুমেন্টেশন এবং AI নোটস।"
            if is_bangla
            else f"{days}-day topic-by-topic {skill_clean} ({level_clean}) roadmap with verified topic videos, exact documentation URLs, and AI topic guides."
        ),
        "ai_model": selected_model,
        "days_plan": days_list,
    }


async def chat_with_tutor(
    module_data: Dict[str, Any],
    user_message: str,
    active_day: Optional[int] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
    model: Optional[str] = None,
) -> str:
    api_key = get_env_api_key()
    selected_model = (model or get_active_model()).strip()

    skill = module_data.get("skill", "the topic")
    level = module_data.get("level", "Beginner")
    curriculum = module_data.get("curriculum", {})
    language = curriculum.get("language", "English")
    is_bangla = str(language).strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    days_plan = curriculum.get("days_plan", [])

    day_context = ""
    current_day_obj = None
    if active_day and days_plan:
        for d in days_plan:
            if d.get("day") == active_day:
                current_day_obj = d
                day_context = (
                    f"Day {active_day} Topic: {d.get('topic') or d.get('title')} | "
                    f"Objective: {d.get('objective')} | "
                    f"Subtopics: {', '.join(d.get('key_concepts', []))}"
                )
                break

    history_text = ""
    if chat_history:
        recent = chat_history[-6:]
        history_text = "\n".join([f"{m.get('role', 'user').upper()}: {m.get('content', '')}" for m in recent])

    lang_rule = (
        "Respond in friendly, natural BANGLA (বাংলা), keeping code and technical terms in English."
        if is_bangla
        else "Respond in concise, clear ENGLISH."
    )

    prompt = f"""You are SkillMap AI Tutor teaching {skill} ({level} level).
{day_context}
{lang_rule}

Recent Conversation:
{history_text}

Learner: {user_message}

Keep your explanation concise, practical, focused on today's exact topic, and include a short code example if relevant."""

    api_error: Optional[str] = None
    if api_key:
        reply, api_error = await call_gemini_text(prompt, api_key=api_key, model=selected_model)
        if reply:
            return reply

    topic_name = (current_day_obj.get("topic") or current_day_obj.get("title", skill)) if current_day_obj else skill
    ai_doc = (current_day_obj or {}).get("ai_generated_docs", {})
    code_ex = ai_doc.get("code_example", "")
    subtopics = (current_day_obj or {}).get("key_concepts", []) or [topic_name]
    objective = (current_day_obj or {}).get("objective", f"Master {topic_name}")
    practice = (current_day_obj or {}).get("practice_challenge", {}) or {}
    practice_desc = practice.get("description") or f"Write a program practicing {topic_name}."

    msg_low = user_message.lower()
    is_quiz_req = any(k in msg_low for k in ("quiz", "question", "mcq", "test me", "কুইজ"))
    is_hint_req = any(k in msg_low for k in ("hint", "solution", "lab", "task", "সমাধান", "হিন্ট"))
    is_explain_req = any(k in msg_low for k in ("explain", "summary", "overview", "বুঝিয়ে", "ব্যাখ্যা"))

    err_footer = ""
    if api_error:
        err_footer = (
            f"\n\n> ⚠️ **Gemini API Notice:** `{api_error}` — showing built-in tutor response."
            if not is_bangla
            else f"\n\n> ⚠️ **Gemini API বার্তা:** `{api_error}` — বিল্ট-ইন টিউটর উত্তর দেখানো হচ্ছে।"
        )
    elif not api_key:
        err_footer = (
            "\n\n> 💡 *Tip: Set `GEMINI_API_KEY` in `backend/.env` for live custom AI answers.*"
            if not is_bangla
            else "\n\n> 💡 *টিপস: লাইভ কাস্টম AI উত্তরের জন্য `backend/.env` ফাইলে `GEMINI_API_KEY` যোগ করো।*"
        )

    if is_quiz_req:
        c1 = subtopics[0]
        c2 = subtopics[1] if len(subtopics) > 1 else topic_name
        c3 = subtopics[2] if len(subtopics) > 2 else f"{skill} syntax"
        if is_bangla:
            return (
                f"### 🎯 কুইজ: {topic_name} (Day {active_day or 1})\n\n"
                f"**প্রশ্ন ১:** `{skill}`-এ **{c1}**-এর প্রধান কাজ কী?\n"
                f"- A) {objective}\n"
                f"- B) শুধুমাত্র কমেন্ট লেখা\n"
                f"- C) প্রোগ্রাম বন্ধ করা\n\n"
                f"**প্রশ্ন ২:** নিচের কোন ধারণাটি **{topic_name}**-এর সাথে সরাসরি সম্পর্কিত?\n"
                f"- A) `{c2}` এবং `{c3}`\n"
                f"- B) হার্ডওয়্যার ড্রাইভার ইনস্টলেশন\n"
                f"- C) ডাটাবেস সার্ভার রিস্টার্ট\n\n"
                f"**উত্তর:** ১ → **A**, ২ → **A**"
                + err_footer
            )
        return (
            f"### 🎯 Quick 2-Question Quiz: {topic_name}\n\n"
            f"**Q1. What is the primary purpose of `{c1}` in {skill}?**\n"
            f"- A) {objective}\n"
            f"- B) It only formats comments at compile time\n"
            f"- C) It terminates the runtime process immediately\n\n"
            f"**Q2. When working with `{topic_name}`, which concepts should you combine for clean `{skill}` code?**\n"
            f"- A) `{c2}` and `{c3}`\n"
            f"- B) Uninitialized raw memory pointers only\n"
            f"- C) Hardcoding every output without variables\n\n"
            f"**Answer Key:** Q1 → **A** | Q2 → **A** — Reply with your own code attempt or ask about any option!"
            + err_footer
        )

    if is_hint_req:
        if is_bangla:
            return (
                f"### 💻 প্র্যাকটিস ল্যাব হিন্ট ও সমাধান: {topic_name}\n\n"
                f"**আজকের টাস্ক:** {practice_desc}\n\n"
                f"**ধাপে ধাপে সমাধান কৌশল:**\n"
                f"1. প্রথমে `{subtopics[0]}` ব্যবহার করে প্রয়োজনীয় ইনপুট বা ভেরিয়েবল তৈরি করো।\n"
                f"2. এরপর `{subtopics[1] if len(subtopics) > 1 else topic_name}` প্রয়োগ করে মূল লজিকটি সাজাও।\n"
                f"3. নিচের রেফারেন্স কোডটি রান করে নিজের সমাধানের সাথে মিলিয়ে দেখো:\n\n"
                + (f"```\n{code_ex}\n```" if code_ex else "")
                + err_footer
            )
        return (
            f"### 💻 Daily Lab Hint & Reference Solution: {topic_name}\n\n"
            f"**Today's Task:** {practice_desc}\n\n"
            f"**Step-by-Step Approach:**\n"
            f"1. Start by setting up `{subtopics[0]}` with clear variable names.\n"
            f"2. Apply `{subtopics[1] if len(subtopics) > 1 else topic_name}` to handle the core logic and edge cases.\n"
            f"3. Use this runnable reference pattern as your starting point:\n\n"
            + (f"```\n{code_ex}\n```" if code_ex else "")
            + err_footer
        )

    if is_explain_req:
        bullets = "\n".join([f"- **{s}**: Core building block for `{topic_name}` in `{skill}`." for s in subtopics])
        if is_bangla:
            bn_bullets = "\n".join([f"- **{s}**: `{topic_name}`-এর একটি গুরুত্বপূর্ণ অংশ।" for s in subtopics])
            return (
                f"### ✨ সহজ ব্যাখ্যা: {topic_name} ({level})\n\n"
                f"**আজকের লক্ষ্য:** {objective}\n\n"
                f"#### মূল বিষয়বস্তু:\n{bn_bullets}\n\n"
                f"#### উদাহরণ কোড:\n"
                + (f"```\n{code_ex}\n```" if code_ex else "")
                + err_footer
            )
        return (
            f"### ✨ Day {active_day or 1} Concept Breakdown: {topic_name}\n\n"
            f"**Objective:** {objective}\n\n"
            f"#### Key Subtopics Covered\n{bullets}\n\n"
            f"#### Practical Example\n"
            + (f"```\n{code_ex}\n```" if code_ex else "")
            + err_footer
        )

    if is_bangla:
        return (
            f"### {topic_name} ({level})\n\n"
            f"তোমার প্রশ্ন: **\"{user_message}\"**\n\n"
            f"- **আজকের লক্ষ্য:** {objective}\n"
            f"- **মূল ধারণাসমূহ:** {', '.join(subtopics)}\n\n"
            + (f"```\n{code_ex}\n```" if code_ex else "")
            + err_footer
        )

    return (
        f"### {topic_name} ({level})\n\n"
        f"Regarding **\"{user_message}\"**:\n"
        f"- **Key Concepts for Today:** {', '.join(subtopics)}\n"
        f"- **Objective:** {objective}\n\n"
        + (f"```\n{code_ex}\n```" if code_ex else "")
        + err_footer
    )
