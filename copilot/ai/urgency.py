"""How urgent is a complaint? Simple written rules, each with a reason a person can read.

These rules have NOT been measured: nobody has labelled the true urgency yet.
They look for words, so they can miss things or be fooled. They help to sort the
queue. They must never be the only reason to ignore a complaint.
"""
import re

NOT = r"(?:can'?t|cannot|can not|could ?n'?t|could not|unable to|not able to|no way to|won'?t let me|not allowed to)"
SOON = r"(?:fac(?:e|ing)|threat\w*|about to|going to|will|trying to|notice|schedul\w*|start\w*|pending|risk\w*|avoid|" \
       r"stop|prevent|now in|active|currently)"

# (level, reason, pattern, can_be_denied)
# can_be_denied: "they did NOT garnish my wages" must not count. Some patterns contain
# "cannot" on purpose, so for them this check is off.
RULES = [
    ("high", "mentions self-harm", r"suicid\w*|kill(?:ing)? myself|end my life|self[- ]harm", False),
    ("high", "home at risk: foreclosure",
     rf"{SOON}\b.{{0,40}}\bforeclos\w*|foreclosure (?:sale|notice|proceeding|date|process)|foreclos\w+ on (?:my|our)", True),
    ("high", "home at risk: eviction",
     rf"{SOON}\b.{{0,40}}\bevict\w*|eviction notice|(?:be|become|being|am|are|left) homeless", True),
    ("high", "wages or bank money being taken", rf"{SOON}\b.{{0,30}}\bgarnish\w*|garnish\w* (?:my|our) \w+", True),
    ("high", "vehicle about to be taken", rf"{SOON}\b.{{0,30}}\brepossess\w*", True),
    ("high", "no access to own money",
     rf"(?:{NOT}|no|without|denied|lost)(?: \w+)? access (?:to )?(?:any of )?(?:my|our)(?: \w+){{0,2}} (?:money|funds|accounts?|paycheck|wages|savings)\b"
     r"|locked out of my (?:\w+ )?account", False),
    ("high", "account or money is frozen",
     r"\b(?:froze|frozen|freezing|locked|holding|withheld|withholding)\b.{0,20}\b(?:my|our) (?:\w+ ){0,2}(?:account|accounts|funds|money|paycheck|wages|savings)\b"
     r"|\bmy (?:\w+ ){0,2}(?:account|accounts|funds|money) (?:is|are|was|were|has been|have been|remains?) (?:\w+ )?(?:frozen|locked|withheld)", True),
    ("high", "cannot pay for basic needs",
     rf"(?:{NOT}|no money (?:to|for)).{{0,30}}\b(?:food|groceries|rent(?! an?y?\b)|medicine|medications?|prescriptions?|insulin|utilities|electricity|diapers)\b", False),
    ("high", "urgent medical need",
     r"\b(?:need|needs|require|requires|waiting for|schedul\w*)\b.{0,25}\b(?:surgery|medication|medicine|insulin|chemo\w*|dialysis|life[- ]saving)\b", True),
    ("high", "fraud still going on",
     # "keep disputing the fraud" is about the dispute, so those words may not stand in between.
     r"\b(?:still|keeps?|continu\w+|ongoing|right now)\b(?:(?!disput|report|fail|refus|investigat|den[iy]|collect).){0,40}\b(?:unauthorized|fraudulent|stealing|hack\w*|fraudsters?|scammers?)\b", True),
    ("medium", "being sued or a court case",
     r"\b(?:sued|suing|sue) (?:me|us)\b|\bsummons\b|court date|served with|(?:lawsuit|judgment) (?:\w+ )?against me", True),
    ("medium", "fraud or stolen identity",
     r"\b(?:unauthorized|fraudulent|scammed|hacked|stolen)\b|\b(?:victim of|due to|result of) (?:identity theft|fraud)", True),
    ("medium", "repeated contact or harassment",
     r"\bharass\w*|\b(?:call|text|contact)\w*\b.{0,30}\b(?:every ?day|daily|times a day|non-?stop|constantly)\b", True),
    ("medium", "lost a home, job or loan chance",
     r"\b(?:denied|turned down|declined|refused)\b.{0,30}\b(?:mortgage|apartment|housing|job|employment|home loan)\b", True),
    ("medium", "money hardship", r"financial hardship|lost my job|laid off|fixed income|shut[- ]?off notice", True),
]
RULES = [(level, reason, re.compile(pattern), denied) for level, reason, pattern, denied in RULES]

DENIED = re.compile(r"\b(?:no|not|never|without|nor|\w+n't)\b(?! only)")
# "They did not STOP the foreclosure": here the danger is real, although "not" is there.
STILL_REAL = re.compile(r"\b(?:stop|avoid|prevent|halt|cancel|postpone|remove|resolve)\w*\b")
# An old eviction or repossession that is only a line on a credit report is not happening now.
OLD_NEWS = re.compile(r"years ago|credit (?:report|file|bureau|history)|consumer report")
OLD_NEWS_REASONS = ("home at risk", "vehicle about", "wages or bank")


def is_denied(before: str, match) -> bool:
    """True for sentences like 'I am not facing foreclosure'."""
    words_before = " ".join(before.split()[-4:])
    nearby = f"{words_before} {match.group()}"
    no = DENIED.search(nearby)
    return bool(no) and not STILL_REAL.search(nearby, no.end())


def find_urgency(text: str) -> tuple[str, str]:
    """Return (urgency, reason). The first rule that fits wins, and high rules come first."""
    clean = text.lower().replace("\u2019", "'")
    # One sentence per line. In a pattern "." never crosses a line, so a rule stays in one sentence.
    lines = "\n".join(" ".join(part.split()) for part in re.split(r"[.!?;\n]+", clean))
    for level, reason, pattern, can_be_denied in RULES:
        for match in pattern.finditer(lines):
            start = lines.rfind("\n", 0, match.start()) + 1
            sentence = lines[start:].split("\n", 1)[0]
            if reason.startswith(OLD_NEWS_REASONS) and OLD_NEWS.search(sentence):
                continue
            if not (can_be_denied and is_denied(lines[start:match.start()], match)):
                return level, reason
    return "low", "no urgent sign found"
