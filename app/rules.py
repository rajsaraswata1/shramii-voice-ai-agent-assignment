"""Keyword rules for English, Hindi (Devanagari) and Hinglish.

Safety rules (urgent, do-not-call, not home, cancel) run on EVERY reply, even when a
real model is used, so a model mistake cannot hide them.
"""
import re
from typing import Optional

from app.models import CustomerDetails


def _has(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text.lower().replace("’", "'")) for p in patterns)


DNC = [r"\b(do not|don't|dont|never|stop) (call|phone|ring)(ing)?( me)?( again| anymore|\s*[.!]|\s*$)",
       r"\bstop calling\b", r"\bremove my number\b", r"\b(call|phone) (mat|na) (karo|karna|kijiye|kariye)\b",
       r"(कॉल|फोन|फ़ोन) (मत|ना) (करो|करना|कीजिए|करें)"]
URGENT = [r"burn(ing|t)?\b", r"\bsmoke\b", r"\bspark", r"\bfire\b(?! (station|brigade|department|office))", r"electric shock|current lag|shock lag",
          r"gas leak|gas ki (smell|badbu)", r"jal(ne)? (ki|raha|rahi|gaya)", r"\bdhu[a]?an\b",
          r"जलने|जल रह|धुआ|धुँआ|चिंगारी|करंट"]
NOT_HOME = [r"\b(not|won't|wont|will not) (going to |gonna )?(be )?(at )?home\b", r"\bnot be there\b", r"\b(nobody|no one) (will be )?(at )?home\b",
            r"ghar (pe|par) (koi )?(nahi|nahin)(?! (chal|ho raha|kar))", r"घर (पर|पे) (कोई )?नहीं(?! चल)"]
CANCEL = [r"\bcancel (it|the|my|this|kar)", r"^\s*cancel\b", r"\bmat (aana|aao|aaiye|bhejna)\b", r"do ?n'?t (come|send)( anyone| the technician)?\s*([.!]|$)", r"कैंसल|रद्द"]
VAGUE = [r"maybe|sometime|around|any ?time|probably|not sure", r"\b(after|before|not)\b.*\d|\d.*\b(nahi|nahin)\b", r"shayad|kabhi bhi|dekhte|pata nahi", r"शायद|कभी भी"]
DAYPART = [r"after lunch|afternoon|morning|evening", r"lunch ke baad|dopahar|subah|shaam|sham", r"दोपहर|सुबह|शाम|लंच के बाद"]
OTHER_DAY = [r"day after|next week|another day|some other day", r"parso|agle|kisi aur din", r"परसों|अगले"]
# Start hour (12-hour clock) -> slot that hour belongs to.
HOUR_TO_SLOT = {9: "09-11", 10: "09-11", 11: "11-13", 12: "11-13", 2: "14-16", 3: "14-16", 4: "16-18", 5: "16-18"}
QUESTION = [r"\?", r"^\s*(how (much|long|do|can)|what (is|are|time|about)|when (will|can|do)|can (i|you)|do (you|i)|does|is there)\b", r"\bkitna\b|\bkitne\b|kya .*(hai|hoga)", r"कितन|क्या"]


def is_do_not_call(text): return _has(text, DNC)
def is_urgent(text): return _has(text, URGENT)
def is_not_home(text): return _has(text, NOT_HOME)
def is_cancel(text): return _has(text, CANCEL)
def is_question(text): return _has(text, QUESTION)


def parse_slot(text: str) -> tuple[Optional[str], str]:
    """Return (slot, certainty). We only name a slot when the customer was clear."""
    t = text.lower()
    hours = [int(h) for h in re.findall(r"\b(\d{1,2})(?::00)?(?=\s|$|[-.,!]|am\b|pm\b|baje\b)", t)]
    hours = [h - 12 if h > 12 else h for h in hours]
    is_range = len(hours) == 2 and re.search(r"\d\s*(am|pm)?\s*(-|to|and|se)\s*\d", t)
    if is_range:                                  # "2 to 4" means the slot starting at 2
        start, end = hours
        hours = [start] if (end - start) % 12 <= 2 else hours
    slots = {HOUR_TO_SLOT.get(h) for h in hours}
    if _has(t, VAGUE + OTHER_DAY):
        return None, "vague"
    if len(hours) == 1 and None not in slots:
        return slots.pop(), "exact"
    if hours or _has(t, DAYPART):
        return None, "vague"
    return None, "none"


def apply_safety_rules(details: CustomerDetails, replies: list[str]) -> CustomerDetails:
    for text in replies:
        details.urgent = details.urgent or is_urgent(text)
        details.do_not_call = details.do_not_call or is_do_not_call(text)
        details.wants_cancel = details.wants_cancel or is_cancel(text)
        if is_not_home(text):
            details.will_be_home = False
    return details
