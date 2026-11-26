import os
import re
import json
import urllib.parse
from typing import List, Dict, Any, Optional
import httpx


# Curated high-authority English official documentation & top free YouTube resources by skill domain
CURATED_SKILL_RESOURCES: Dict[str, Dict[str, Any]] = {
    "python": {
        "docs": [
            {"title": "Official Python 3 Documentation & Tutorial", "url": "https://docs.python.org/3/tutorial/index.html", "source": "docs.python.org", "Authority": "Official Docs"},
            {"title": "Real Python - Free Tutorials & Guides", "url": "https://realpython.com/", "source": "realpython.com", "Authority": "Community Standard"},
            {"title": "W3Schools Python Interactive Reference", "url": "https://www.w3schools.com/python/", "source": "w3schools.com", "Authority": "Interactive Reference"},
            {"title": "Full Stack Python Open Book", "url": "https://www.fullstackpython.com/", "source": "fullstackpython.com", "Authority": "Open Guide"},
        ],
        "videos": [
            {"video_id": "rfscVS0vtbw", "title": "Learn Python - Full Course for Beginners [Tutorial]", "channel": "freeCodeCamp.org", "views": "45M+ views", "likes": "1.1M likes", "duration": "4:26:52", "rating_score": 99},
            {"video_id": "_uQrJ0TkZlc", "title": "Python Tutorial - Python Full Course for Beginners", "channel": "Programming with Mosh", "views": "41M+ views", "likes": "1.05M likes", "duration": "6:14:07", "rating_score": 98},
            {"video_id": "nLRL_NcnK-4", "title": "Harvard CS50's Introduction to Programming with Python", "channel": "freeCodeCamp.org", "views": "6.8M+ views", "likes": "210K likes", "duration": "15:57:47", "rating_score": 99},
            {"video_id": "HGOBQPFzWKo", "title": "Intermediate Python Programming Course", "channel": "freeCodeCamp.org", "views": "3.1M+ views", "likes": "95K likes", "duration": "5:55:46", "rating_score": 96},
            {"video_id": "Ej_02ICOIgs", "title": "Object Oriented Programming with Python - Full Course", "channel": "freeCodeCamp.org", "views": "2.4M+ views", "likes": "72K likes", "duration": "2:12:35", "rating_score": 95},
            {"video_id": "pkYVOmU3MgA", "title": "Data Structures and Algorithms in Python - Full Course", "channel": "freeCodeCamp.org", "views": "2.9M+ views", "likes": "84K likes", "duration": "12:30:50", "rating_score": 97},
        ],
    },
    "c++": {
        "docs": [
            {"title": "LearnCpp.com - Free C++ Programming Tutorials", "url": "https://www.learncpp.com/", "source": "learncpp.com", "Authority": "#1 Free C++ Textbook"},
            {"title": "cppreference.com - Standard C++ Library Reference", "url": "https://en.cppreference.com/w/", "source": "cppreference.com", "Authority": "Official Standard Wiki"},
            {"title": "ISO C++ Core Guidelines", "url": "https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines", "source": "isocpp.org", "Authority": "Language Creators"},
            {"title": "CPlusPlus.com Language Tutorial", "url": "https://cplusplus.com/doc/tutorial/", "source": "cplusplus.com", "Authority": "Reference Guide"},
        ],
        "videos": [
            {"video_id": "vLnPwxZdW4Y", "title": "C++ Tutorial for Beginners - Full Course", "channel": "freeCodeCamp.org", "views": "13.5M+ views", "likes": "340K likes", "duration": "4:01:19", "rating_score": 98},
            {"video_id": "8jLOx1hD3_o", "title": "C++ Programming Course - Beginner to Advanced (C++20)", "channel": "freeCodeCamp.org", "views": "7.2M+ views", "likes": "220K likes", "duration": "31:07:30", "rating_score": 99},
            {"video_id": "ZzaPdXTrSb8", "title": "C++ Tutorial for Beginners - Learn C++ in 1 Hour", "channel": "Programming with Mosh", "views": "4.9M+ views", "likes": "135K likes", "duration": "1:22:50", "rating_score": 96},
            {"video_id": "18c3MTX0PK0", "title": "The Cherno C++ Complete Series", "channel": "The Cherno", "views": "3.8M+ views", "likes": "140K likes", "duration": "Deep Dive", "rating_score": 99},
            {"video_id": "wN0x9eZLix4", "title": "Object Oriented Programming (OOP) in C++ Course", "channel": "freeCodeCamp.org", "views": "2.6M+ views", "likes": "82K likes", "duration": "1:31:08", "rating_score": 97},
        ],
    },
    "javascript": {
        "docs": [
            {"title": "MDN Web Docs - JavaScript Guide & Reference", "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "source": "developer.mozilla.org", "Authority": "Official Web Standard"},
            {"title": "The Modern JavaScript Tutorial (javascript.info)", "url": "https://javascript.info/", "source": "javascript.info", "Authority": "Open Book"},
            {"title": "Eloquent JavaScript (Free Digital Textbook)", "url": "https://eloquentjavascript.net/", "source": "eloquentjavascript.net", "Authority": "Classic Book"},
        ],
        "videos": [
            {"video_id": "PkZNo7MFNFg", "title": "Learn JavaScript - Full Course for Beginners", "channel": "freeCodeCamp.org", "views": "18M+ views", "likes": "390K likes", "duration": "3:26:42", "rating_score": 98},
            {"video_id": "EerdGm-ehJQ", "title": "JavaScript Tutorial Full Course - Beginner to Pro", "channel": "SuperSimpleDev", "views": "4.8M+ views", "likes": "145K likes", "duration": "22:15:57", "rating_score": 99},
            {"video_id": "hdI2bqOjy3c", "title": "JavaScript Crash Course For Beginners", "channel": "Traversy Media", "views": "4.1M+ views", "likes": "110K likes", "duration": "1:40:29", "rating_score": 96},
        ],
    },
    "react": {
        "docs": [
            {"title": "React Official Documentation (react.dev)", "url": "https://react.dev/learn", "source": "react.dev", "Authority": "Official React Docs"},
            {"title": "Patterns.dev - Modern Web App Design Patterns", "url": "https://www.patterns.dev/", "source": "patterns.dev", "Authority": "Architecture Guide"},
            {"title": "Full Stack Open - Modern Web Development", "url": "https://fullstackopen.com/en/", "source": "fullstackopen.com", "Authority": "University of Helsinki"},
        ],
        "videos": [
            {"video_id": "bMknfKXIFA8", "title": "React Course - Beginner's Tutorial for React JavaScript Library", "channel": "freeCodeCamp.org", "views": "4.6M+ views", "likes": "115K likes", "duration": "11:55:27", "rating_score": 98},
            {"video_id": "SqcY0GlETPk", "title": "React Tutorial for Beginners", "channel": "Programming with Mosh", "views": "3.1M+ views", "likes": "78K likes", "duration": "1:20:03", "rating_score": 97},
            {"video_id": "LDB4uaJ87e0", "title": "React Crash Course", "channel": "Traversy Media", "views": "950K+ views", "likes": "29K likes", "duration": "3:03:54", "rating_score": 96},
        ],
    },
    "rust": {
        "docs": [
            {"title": "The Rust Programming Language Book (Official)", "url": "https://doc.rust-lang.org/book/", "source": "doc.rust-lang.org", "Authority": "Official Rust Book"},
            {"title": "Rust by Example - Runnable Code Walkthroughs", "url": "https://doc.rust-lang.org/rust-by-example/", "source": "doc.rust-lang.org", "Authority": "Official Examples"},
        ],
        "videos": [
            {"video_id": "BpPEoZW5IiY", "title": "Learn Rust Programming - Complete Course", "channel": "freeCodeCamp.org", "views": "1.8M+ views", "likes": "54K likes", "duration": "13:46:42", "rating_score": 98},
            {"video_id": "zF34dRivLOw", "title": "Rust Crash Course | Rustlang", "channel": "Traversy Media", "views": "1.1M+ views", "likes": "32K likes", "duration": "1:50:43", "rating_score": 95},
        ],
    },
}


# Curated high-authority Bangla (বাংলা) free YouTube courses & Bangla documentation/books
CURATED_BANGLA_SKILL_RESOURCES: Dict[str, Dict[str, Any]] = {
    "python": {
        "docs": [
            {"title": "সহজ ভাষায় পাইথন ৩ (Python Bangla Open Book - Maateen)", "url": "https://python.maateen.me/", "source": "python.maateen.me", "Authority": "জনপ্রিয় বাংলা বই"},
            {"title": "পাইথন দিয়ে প্রোগ্রামিং শেখা - তামিম শাহরিয়ার সুবিন", "url": "http://pybook.subeen.com/", "source": "pybook.subeen.com", "Authority": "বাংলা প্রোগ্রামিং বই"},
            {"title": "Official Python 3 Documentation (Reference)", "url": "https://docs.python.org/3/tutorial/index.html", "source": "docs.python.org", "Authority": "Official Docs"},
        ],
        "videos": [
            {"video_id": "u51Zjlnui4Y", "title": "Python Bangla Tutorial Full Course | পাইথন বাংলা টিউটোরিয়াল", "channel": "Anisul Islam", "views": "2.4M+ views", "likes": "65K likes", "duration": "Full Playlist", "rating_score": 99},
            {"video_id": "bJzb-RuUcMU", "title": "Python Basic to Advanced Bangla Tutorial", "channel": "Tamim Shahriar Subeen", "views": "1.2M+ views", "likes": "38K likes", "duration": "Full Course", "rating_score": 98},
            {"video_id": "3dy_PYF9xOI", "title": "Python Programming Full Course in Bangla", "channel": "Stack Learner", "views": "850K+ views", "likes": "29K likes", "duration": "Complete Series", "rating_score": 97},
        ],
    },
    "c++": {
        "docs": [
            {"title": "কম্পিউটার প্রোগ্রামিং (C/C++ বাংলা বই - তামিম শাহরিয়ার সুবিন)", "url": "http://cpbook.subeen.com/", "source": "cpbook.subeen.com", "Authority": "বাংলা বই"},
            {"title": "LearnCpp & C++ Standard Reference", "url": "https://www.learncpp.com/", "source": "learncpp.com", "Authority": "Standard Reference"},
            {"title": "বাংলায় ডাটা স্ট্রাকচার ও অ্যালগরিদম (শাফায়েতের ব্লগ)", "url": "http://www.shafaetsplanet.com/", "source": "shafaetsplanet.com", "Authority": "#1 বাংলা অ্যালগরিদম ব্লগ"},
        ],
        "videos": [
            {"video_id": "oW2r0r_i5Ps", "title": "C++ Bangla Tutorial Full Course | সি প্লাস প্লাস বাংলা টিউটোরিয়াল", "channel": "Anisul Islam", "views": "3.1M+ views", "likes": "88K likes", "duration": "Complete Series", "rating_score": 99},
            {"video_id": "K5WxmFfIWbo", "title": "C / C++ Programming Bangla Tutorial for Beginners", "channel": "Tamim Shahriar Subeen", "views": "1.5M+ views", "likes": "44K likes", "duration": "Full Course", "rating_score": 98},
        ],
    },
    "javascript": {
        "docs": [
            {"title": "হাতেকলমে জাভাস্ক্রিপ্ট (JavaScript Bangla Book - Junayed Ahmed)", "url": "https://js.zonayed.me/", "source": "js.zonayed.me", "Authority": "জনপ্রিয় বাংলা জাভাস্ক্রিপ্ট বই"},
            {"title": "MDN JavaScript Reference & Guide", "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "source": "developer.mozilla.org", "Authority": "Official Docs"},
        ],
        "videos": [
            {"video_id": "rePN-VFo1Eo", "title": "Think in a JavaScript Way | JavaScript Bangla Tutorial Series", "channel": "Learn with Sumit - LWS", "views": "4.5M+ views", "likes": "140K likes", "duration": "Full Series", "rating_score": 99},
            {"video_id": "Hr5iLG7sUa0", "title": "JavaScript All You Need to Know | Bangla Full Course", "channel": "Stack Learner", "views": "3.8M+ views", "likes": "115K likes", "duration": "Complete Course", "rating_score": 99},
            {"video_id": "xpZLS6R91rQ", "title": "JavaScript Bangla Tutorial Complete Course", "channel": "Anisul Islam", "views": "2.2M+ views", "likes": "68K likes", "duration": "Full Playlist", "rating_score": 98},
        ],
    },
    "react": {
        "docs": [
            {"title": "React Official Documentation (react.dev)", "url": "https://react.dev/learn", "source": "react.dev", "Authority": "Official React Docs"},
            {"title": "হাতেকলমে রিয়্যাক্ট ও জাভাস্ক্রিপ্ট গাইড", "url": "https://js.zonayed.me/", "source": "js.zonayed.me", "Authority": "বাংলা গাইড"},
        ],
        "videos": [
            {"video_id": "5Xy-t8k_M4A", "title": "Think in a React Way | React JS Bangla Tutorial Series", "channel": "Learn with Sumit - LWS", "views": "2.6M+ views", "likes": "85K likes", "duration": "Complete Series", "rating_score": 99},
            {"video_id": "4UZrsTqkcW4", "title": "React JS Full Course in Bangla", "channel": "Anisul Islam", "views": "1.1M+ views", "likes": "36K likes", "duration": "Full Course", "rating_score": 98},
            {"video_id": "F18Rxw6ftcM", "title": "Understand ReactJS Core Features in Bangla", "channel": "Stack Learner", "views": "900K+ views", "likes": "31K likes", "duration": "Deep Dive", "rating_score": 97},
        ],
    },
    "dsa": {
        "docs": [
            {"title": "শাফায়েতের ব্লগ - বাংলায় ডাটা স্ট্রাকচার ও অ্যালগরিদম", "url": "http://www.shafaetsplanet.com/", "source": "shafaetsplanet.com", "Authority": "#1 বাংলা অ্যালগরিদম রিসোর্স"},
            {"title": "কম্পিউটার প্রোগ্রামিং ও ডাটা স্ট্রাকচার - তামিম শাহরিয়ার সুবিন", "url": "http://cpbook.subeen.com/", "source": "cpbook.subeen.com", "Authority": "বাংলা বই"},
        ],
        "videos": [
            {"video_id": "0IAPZzGSbME", "title": "Data Structures & Algorithms Bangla Tutorial", "channel": "Tamim Shahriar Subeen", "views": "1.3M+ views", "likes": "45K likes", "duration": "Full Series", "rating_score": 99},
            {"video_id": "oW2r0r_i5Ps", "title": "C++ & Data Structures Bangla Course", "channel": "Anisul Islam", "views": "2.1M+ views", "likes": "62K likes", "duration": "Complete Playlist", "rating_score": 98},
        ],
    },
}


async def search_youtube_live(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Performs a lightweight search against YouTube's public search page to discover
    real, high-view videos matching the topic & language query.
    """
    encoded = urllib.parse.quote_plus(query)
    url = f"https://www.youtube.com/results?search_query={encoded}&sp=CAMSAhAB"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9,bn;q=0.8",
    }
    results: List[Dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return []
            match = re.search(r"var ytInitialData = (\{.*?\});</script>", resp.text)
            if not match:
                return []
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
                    video_id = vr.get("videoId")
                    title_runs = vr.get("title", {}).get("runs", [])
                    title = title_runs[0].get("text", "") if title_runs else ""
                    owner_runs = vr.get("ownerText", {}).get("runs", [])
                    channel = owner_runs[0].get("text", "YouTube Creator") if owner_runs else "YouTube Creator"
                    views_text = vr.get("viewCountText", {}).get("simpleText", "High views")
                    length_text = vr.get("lengthText", {}).get("simpleText", "Tutorial")
                    if video_id and title:
                        results.append({
                            "video_id": video_id,
                            "title": title,
                            "channel": channel,
                            "views": views_text,
                            "likes": "97% liked",
                            "duration": length_text,
                            "url": f"https://www.youtube.com/watch?v={video_id}",
                            "thumbnail": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                            "rating_score": 96,
                        })
                    if len(results) >= max_results:
                        return results
    except Exception:
        return []
    return results


def get_curated_for_skill(skill: str, language: str = "English") -> Dict[str, Any]:
    key = skill.strip().lower()
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")

    catalog = CURATED_BANGLA_SKILL_RESOURCES if is_bangla else CURATED_SKILL_RESOURCES
    for k, val in catalog.items():
        if k in key or key in k:
            return val

    encoded = urllib.parse.quote_plus(skill)
    if is_bangla:
        encoded_bn = urllib.parse.quote_plus(f"{skill} bangla tutorial")
        return {
            "docs": [
                {
                    "title": f"{skill} বাংলা টিউটোরিয়াল ও গাইড (Google Search)",
                    "url": f"https://www.google.com/search?q={encoded_bn}+bangla+guide+documentation",
                    "source": "Bangla Web Docs",
                    "Authority": "বাংলা রিসোর্স",
                },
                {
                    "title": f"{skill} Official Documentation & Reference (DevDocs)",
                    "url": f"https://devdocs.io/#q={encoded}",
                    "source": "devdocs.io",
                    "Authority": "Official Docs",
                },
                {
                    "title": "শাফায়েতের ব্লগ ও বাংলা প্রোগ্রামিং রিসোর্স",
                    "url": "http://www.shafaetsplanet.com/",
                    "source": "shafaetsplanet.com",
                    "Authority": "বাংলা ব্লগ",
                },
            ],
            "videos": [],
        }

    return {
        "docs": [
            {
                "title": f"{skill} Official Documentation & Guides (DevDocs)",
                "url": f"https://devdocs.io/#q={encoded}",
                "source": "devdocs.io",
                "Authority": "Official API Docs",
            },
            {
                "title": f"freeCodeCamp - {skill} Tutorials & Articles",
                "url": f"https://www.freecodecamp.org/news/search/?query={encoded}",
                "source": "freecodecamp.org",
                "Authority": "Open Curriculum",
            },
            {
                "title": f"GitHub Awesome {skill} - Open-Source Resources",
                "url": f"https://github.com/search?q=awesome+{encoded}&type=repositories",
                "source": "github.com",
                "Authority": "Open Source",
            },
        ],
        "videos": [],
    }


async def call_gemini_json(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> Optional[Dict[str, Any]]:
    if not api_key:
        return None

    models_to_try = [model, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = set()
    unique_models = [m for m in models_to_try if not (m in seen or seen.add(m))]

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }

    async with httpx.AsyncClient(timeout=45.0) as client:
        for m in unique_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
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


async def call_gemini_text(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> Optional[str]:
    if not api_key:
        return None

    models_to_try = [model, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = set()
    unique_models = [m for m in models_to_try if not (m in seen or seen.add(m))]

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.6,
        },
    }

    async with httpx.AsyncClient(timeout=35.0) as client:
        for m in unique_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            return text
            except Exception:
                continue
    return None


def build_fallback_curriculum(
    skill: str,
    level: str,
    days: int,
    daily_hours: str,
    goal: str,
    language: str,
    discovered_videos: List[Dict[str, Any]],
    curated_docs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    skill_clean = skill.strip()
    level_clean = level.strip().capitalize()
    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    lang_label = "Bangla" if is_bangla else "English"

    topic_templates_by_level = {
        "Beginner": [
            ("Core Foundations & Setup", "Set up environment and write your first program."),
            ("Variables, Types & Control Flow", "Master primitives, conditionals, and loops."),
            ("Functions & Modular Code", "Structure reusable logic and parameters."),
            ("Collections & Data Structures", "Work with arrays/lists, maps, and strings."),
            ("Error Handling & File I/O", "Handle exceptions and standard library modules."),
            ("Object-Oriented Concepts", "Design classes, structs, and clean abstractions."),
            ("Capstone Mini-Project", "Build and test a complete working project."),
        ],
        "Intermediate": [
            ("Execution & Memory Model", "Understand references, memory, and runtime behavior."),
            ("Design Patterns & Architecture", "Apply clean architecture and scalable modules."),
            ("Concurrency & Async Programming", "Write non-blocking, parallel routines."),
            ("Testing & Type Safety", "Build automated unit tests and static checks."),
            ("Ecosystem Tooling & APIs", "Integrate third-party libraries and network clients."),
            ("Data Persistence & Security", "Connect with databases safely."),
            ("Production Capstone Project", "Architect and package an end-to-end project."),
        ],
        "Advanced": [
            ("Internals & Runtime Profiling", "Analyze low-level layout and optimizations."),
            ("High-Concurrency Pipelines", "Architect high-throughput concurrent systems."),
            ("Metaprogramming & Generics", "Build extensible type-safe abstractions."),
            ("Distributed Systems & Resilience", "Design services with retries and observability."),
            ("Security Auditing & Fuzzing", "Harden critical code paths."),
            ("Performance Benchmarking", "Optimize allocations and critical hot loops."),
            ("Mastery Capstone System", "Deliver a benchmarked flagship project."),
        ],
    }

    base_topics = topic_templates_by_level.get(level_clean, topic_templates_by_level["Beginner"])

    days_list = []
    for d in range(1, days + 1):
        idx = min(len(base_topics) - 1, int((d - 1) * len(base_topics) / max(days, 1)))
        base_title, base_desc = base_topics[idx]
        if days > len(base_topics):
            part_num = ((d - 1) % max(1, (days // len(base_topics)))) + 1
            day_title = f"{skill_clean}: {base_title}" if part_num == 1 else f"{skill_clean}: {base_title} (Part {part_num})"
        else:
            day_title = f"{skill_clean}: {base_title}"

        lang_query_suffix = "bangla tutorial" if is_bangla else "tutorial"

        if discovered_videos:
            v = discovered_videos[(d - 1) % len(discovered_videos)]
            vid = v.get("video_id", "")
            video_res = {
                "id": f"day-{d}-vid-1",
                "type": "youtube",
                "title": v.get("title", f"{skill_clean} {base_title} ({lang_label})"),
                "channel": v.get("channel", "Top Educator"),
                "views": v.get("views", "1M+ views"),
                "likes": v.get("likes", "98% liked"),
                "duration": v.get("duration", "45 mins"),
                "video_id": vid,
                "url": v.get("url") or (
                    f"https://www.youtube.com/watch?v={vid}"
                    if vid
                    else f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(skill_clean + ' ' + base_title + ' ' + lang_query_suffix)}"
                ),
                "thumbnail": v.get("thumbnail") or (f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else ""),
            }
        else:
            query_enc = urllib.parse.quote_plus(f"{skill_clean} {base_title} {lang_query_suffix}")
            video_res = {
                "id": f"day-{d}-vid-1",
                "type": "youtube",
                "title": f"{skill_clean} - {base_title} ({'বাংলা টিউটোরিয়াল' if is_bangla else 'Video Lecture'})",
                "channel": "Top Bangla Channel" if is_bangla else "freeCodeCamp / Top Channel",
                "views": "Top Views",
                "likes": "98% Liked",
                "duration": "45 mins",
                "video_id": "",
                "url": f"https://www.youtube.com/results?search_query={query_enc}",
                "thumbnail": "",
            }

        practice_query = urllib.parse.quote_plus(f"{skill_clean} {base_title} {lang_query_suffix}")
        video_res_2 = {
            "id": f"day-{d}-vid-2",
            "type": "youtube_search",
            "title": (
                f"প্র্যাকটিস টিউটোরিয়াল: {base_title} ({skill_clean} Bangla)"
                if is_bangla
                else f"Hands-on Walkthrough: {base_title} in {skill_clean}"
            ),
            "channel": "YouTube Bangla Search" if is_bangla else "Curated YouTube Search",
            "views": "Top Views",
            "likes": "High Likes",
            "duration": "30 mins",
            "url": f"https://www.youtube.com/results?search_query={practice_query}&sp=CAMSAhAB",
        }

        doc = curated_docs[(d - 1) % len(curated_docs)]
        doc_res = {
            "id": f"day-{d}-doc-1",
            "type": "documentation",
            "title": f"{doc['title']} - {base_title}",
            "source": doc.get("source", "Official Docs"),
            "authority": doc.get("Authority", "Reference"),
            "url": doc["url"],
            "reading_time": "20 mins",
        }

        days_list.append({
            "day": d,
            "title": day_title,
            "objective": base_desc,
            "estimated_time": daily_hours,
            "key_concepts": [
                f"{skill_clean} {base_title.split(',')[0]}",
                f"{level_clean} {skill_clean} practice",
            ],
            "resources": [video_res, doc_res, video_res_2],
            "practice_challenge": {
                "id": f"day-{d}-challenge",
                "title": f"Day {d} Lab: {base_title.split('&')[0].strip()}",
                "description": (
                    f"{skill_clean}-এ {base_title} ব্যবহার করে একটি ছোট প্রোগ্রাম তৈরি করো।"
                    if is_bangla
                    else f"Build a small {skill_clean} script practicing {base_title.lower()}."
                ),
                "deliverable": f"Working {skill_clean} solution.",
            },
            "ai_tutor_prompt": (
                f"Day {d} ({day_title}) সহজ বাংলায় উদাহরণসহ বুঝিয়ে দাও।"
                if is_bangla
                else f"Explain Day {d} ({day_title}) with a short code example."
            ),
        })

    return {
        "title": (
            f"{days}-Day {level_clean} {skill_clean} Path (বাংলা)"
            if is_bangla
            else f"{days}-Day {level_clean} {skill_clean} Mastery Path"
        ),
        "skill": skill_clean,
        "level": level_clean,
        "language": lang_label,
        "days": days,
        "daily_hours": daily_hours,
        "goal": goal or f"Master {skill_clean} ({level_clean}) in {days} days ({lang_label}).",
        "summary": (
            f"{days} দিনের {skill_clean} ({level_clean}) কোর্স - সেরা বাংলা ইউটিউব ভিডিও এবং ডকুমেন্টেশন দিয়ে সাজানো।"
            if is_bangla
            else f"{days}-day {skill_clean} ({level_clean}) roadmap with top free YouTube lectures and official docs."
        ),
        "days_plan": days_list,
    }


async def generate_learning_module(
    skill: str,
    level: str,
    days: int,
    daily_hours: str = "2 hours",
    goal: str = "",
    language: str = "English",
    user_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    api_key = (user_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    is_bangla = language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    lang_label = "Bangla" if is_bangla else "English"

    curated = get_curated_for_skill(skill, language=lang_label)
    curated_videos = list(curated.get("videos", []))
    curated_docs = list(curated.get("docs", []))

    search_q = (
        f"{skill} bangla tutorial full course"
        if is_bangla
        else f"{skill} {level} full course tutorial"
    )
    live_videos = await search_youtube_live(search_q, max_results=6)

    seen_ids = set()
    merged_videos: List[Dict[str, Any]] = []
    # Put live discovered videos first for custom skills, and curated high-view videos first for core skills
    video_pool = (curated_videos + live_videos) if curated_videos else live_videos
    for v in video_pool:
        vid = v.get("video_id")
        if vid and vid not in seen_ids:
            seen_ids.add(vid)
            v_copy = dict(v)
            v_copy["url"] = f"https://www.youtube.com/watch?v={vid}"
            v_copy["thumbnail"] = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            merged_videos.append(v_copy)

    fallback_plan = build_fallback_curriculum(
        skill=skill,
        level=level,
        days=days,
        daily_hours=daily_hours,
        goal=goal,
        language=lang_label,
        discovered_videos=merged_videos,
        curated_docs=curated_docs,
    )

    if not api_key:
        return fallback_plan

    lang_instruction = (
        "The user selected BANGLA (বাংলা) language. You MUST select Bangla YouTube videos/tutorials and Bangla documentation/guides (plus official reference docs), and write descriptions/objectives in clear Bangla (using English for technical keywords)."
        if is_bangla
        else "The user selected ENGLISH language. Select top English YouTube tutorials and official English documentation."
    )

    prompt = f"""You are SkillMap AI, a curriculum architect.
Create a concise {days}-day learning module for:
- Skill: {skill}
- Level: {level}
- Content Language: {lang_label}
- Daily Time: {daily_hours}
- Goal: {goal or 'Practical mastery'}

{lang_instruction}

Available Discovered {lang_label} YouTube Videos (use these exact video_id and url values when applicable):
{json.dumps(merged_videos[:8], indent=2, ensure_ascii=False)}

Available {lang_label} Documentation References:
{json.dumps(curated_docs, indent=2, ensure_ascii=False)}

Return a JSON object with this schema:
{{
  "title": "Short Course Title",
  "summary": "1-sentence summary",
  "days_plan": [
    {{
      "day": 1,
      "title": "Short Day 1 Topic Title",
      "objective": "Short 1-sentence objective",
      "estimated_time": "{daily_hours}",
      "key_concepts": ["Concept 1", "Concept 2"],
      "resources": [
        {{
          "id": "day-1-vid-1",
          "type": "youtube",
          "title": "Video Title",
          "channel": "Channel Name",
          "views": "e.g. 2.4M+ views",
          "likes": "e.g. 65K likes",
          "duration": "45 mins",
          "video_id": "exact YouTube video_id from list above or empty string",
          "url": "https://www.youtube.com/watch?v=..."
        }},
        {{
          "id": "day-1-doc-1",
          "type": "documentation",
          "title": "Documentation Title",
          "source": "Domain name",
          "url": "https://..."
        }}
      ],
      "practice_challenge": {{
        "id": "day-1-challenge",
        "title": "Short Lab Title",
        "description": "1-sentence coding exercise"
      }}
    }}
  ]
}}
Ensure there are {days} items in "days_plan"."""

    gemini_result = await call_gemini_json(prompt, api_key=api_key, model=model)
    if gemini_result and isinstance(gemini_result.get("days_plan"), list) and len(gemini_result["days_plan"]) > 0:
        fallback_plan["title"] = gemini_result.get("title") or fallback_plan["title"]
        fallback_plan["summary"] = gemini_result.get("summary") or fallback_plan["summary"]
        fallback_plan["days_plan"] = gemini_result["days_plan"]
        return fallback_plan

    return fallback_plan


async def chat_with_tutor(
    module_data: Dict[str, Any],
    user_message: str,
    active_day: Optional[int] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
    user_api_key: Optional[str] = None,
) -> str:
    api_key = (user_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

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
                day_context = f"Day {active_day}: {d.get('title')} ({d.get('objective')})"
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

Keep your explanation concise, practical, and include a short code example if relevant."""

    if api_key:
        reply = await call_gemini_text(prompt, api_key=api_key, model=model)
        if reply:
            return reply

    day_title = current_day_obj.get("title", skill) if current_day_obj else skill
    if is_bangla:
        return (
            f"**{day_title} ({level})**\n\n"
            f"তোমার প্রশ্ন: *\"{user_message}\"*\n\n"
            f"১. **মূল ধারণা**: **{skill}** শেখার সময় আজকের টপিকের বেসিক সিনট্যাক্স ও লজিক ভালোভাবে অনুশীলন করো।\n"
            f"২. **পরামর্শ**: আজকের বাংলা ইউটিউব ভিডিওটি দেখে নিজে কোড লিখে রান করে দেখো।\n\n"
            f"> লাইভ AI উত্তরের জন্য উপরে **API Key** বাটনে তোমার API Key যোগ করো।"
        )

    return (
        f"**{day_title} ({level})**\n\n"
        f"Regarding **\"{user_message}\"**:\n"
        f"1. Focus on today's core **{skill}** syntax and test small code snippets.\n"
        f"2. Watch today's video lecture and complete the daily lab task.\n\n"
        f"> Add your **AI API Key** in the top bar for live AI code generation & quizzes!"
    )
