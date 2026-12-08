"""Read hard requirements out of advert text: minimum years of experience and visa / right-to-work statements."""
import re

NUM = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}
N = r'(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)'
ADJ = r'(?:(?:relevant|professional|commercial|industry|hands-on|proven|demonstrable|working|practical|previous|post-qualification|overall|similar|related)\s+)*'
YEARS = re.compile(
    rf'(?:minimum of|at least|min\.?|over|more than)?\s*{N}\s*\+?\s*(?:(?:-|–|to)\s*{N}\s*\+?\s*)?(?:years?|yrs?)[\'’]?\s*'
    rf'(?:of\s+)?{ADJ}(?:[a-z+#./-]+\s+){{0,4}}?(?:experience|exp\b)', re.I)
NOT_REQ = re.compile(r'\b(we have|our|serving|celebrat|history|established|founded|funding|contract)\b', re.I)
NO_SPONSOR = re.compile(
    r"\b(unable|not able|cannot|can't|can not|won't|will not|do not|don't|are not|is not|aren't|isn't)\s+(?:to\s+)?"
    r"(?:able to\s+)?(?:offer|provide|support|sponsor|consider)\w*\s+(?:any\s+)?(?:visa\s+|work\s+permit\s+)?(?:sponsorship|sponsor)"
    r"|\bsponsorship\s+(?:is\s+)?(?:not|un)\s*(?:available|offered|provided|possible)"
    r"|\bno\s+(?:visa\s+)?sponsorship\b|\bdoes not\s+offer\s+sponsorship", re.I)
RTW = re.compile(r"\b(must|need to|required to|should)\s+(?:already\s+)?(?:have|hold|possess)\s+(?:the\s+|a\s+|full\s+|existing\s+|an?\s+existing\s+)*"
                 r"(?:unrestricted\s+)?right\s+to\s+work\s+in\s+the\s+uk", re.I)
SPONSOR_OK = re.compile(r"\b(?:can|will|able to|happy to|we)\s+(?:offer|provide|consider)\s+(?:visa\s+)?sponsorship|sponsorship\s+(?:is\s+)?available", re.I)


def _num(s):
    return NUM.get(s.lower(), None) if not s.isdigit() else int(s)


def requirements(text):
    t = re.sub(r'\s+', ' ', text or '')
    years = []
    for m in YEARS.finditer(t):
        before = t[max(0, m.start() - 40):m.start()]
        if NOT_REQ.search(before + m.group(0)):
            continue
        n = _num(m.group(1))
        if n is not None and 0 < n <= 12:
            years.append(n)
    no_sponsor = bool(NO_SPONSOR.search(t))
    return {
        'years': max(years) if years else None,
        'no_sponsor': no_sponsor,
        'rtw': bool(RTW.search(t)),
        'sponsor_offered': bool(SPONSOR_OK.search(t)) and not no_sponsor,
    }
