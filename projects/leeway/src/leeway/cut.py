"""Keep the sentences that describe the person, drop every sentence that judges the request.

A sentence is kept only if it reads as a statement about the patient AND holds no judgement word.
Both lists are deliberately blunt: losing a fact costs coverage, keeping a judgement leaks the answer."""
import html
import re

END = re.compile(r"(Final\s+Result\b|Credentials\s*/\s*Qualifications)", re.I)
PREAMBLE = re.compile(
    r"^\s*(Findings\s*:|Summary of (the )?(Findings|Case)\s*:|Nature of (the )?Statutory Criteria\s*/\s*Case Summary\s*:"
    r"|Case Summary\s*:|(The |One |Two |Three )?(physician |expert |clinical |professional )?reviewers?( \d)? (found|determined|noted) that\s*:?)\s*",
    re.I)
SPLIT = re.compile(r"(?<=[.!?])(?<![A-Z]\.)(?<!\bDr\.)(?<!\bvs\.)(?<!\be\.g\.)(?<!\bi\.e\.)\s*(?=[A-Z])|(?<=:)\s+(?=(?:A|An|The) )")
LEAD = re.compile(
    r"^(in this (case|instance|patient.s case)|in the case at issue|here|additionally|furthermore|further|moreover|however|also|specifically|notably|in addition|subsequently|currently|of note)\s*,\s*"
    r"|^(per|according to) (the )?(submitted |available )?(patient.s )?(medical |clinical )?(records?|documentation)\s*,\s*"
    r"|^(a )?(review of )?(the )?(submitted |available )?(patient.s )?(medical |clinical )?(records?|documentation|notes?)( submitted| provided)?( for review)?"
    r" (indicates?|shows?|demonstrates?|notes?|documents?|reveals?|reflects?|states?|supports?|establishes|confirms?)( that)?\s+",
    re.I)
ABOUT_PATIENT = re.compile(
    r"^(an?|the|this)?\s*(\d+[- ]year[- ]old\s+)?(adult |adolescent |pediatric )?"
    r"(patient|enrollee|member|child|male|female|woman|man|boy|girl)\b"
    r"|^(he|she|her|his)\b"
    r"|^(on|in)\s+(\d{1,2}/|(january|february|march|april|may|june|july|august|september|october|november|december)\b|(19|20)\d\d)"
    r"|^(past|prior) (medical |surgical |psychiatric )?(history|treatment)"
    r"|^(the |an? )?(physical |mental status |neurological )?(exam|examination|mri|ct|imaging|x-ray|ultrasound|biopsy|labs?|laboratory)\b.{0,40}?\b(showed|revealed|demonstrated|noted|found)",
    re.I)
JUDGEMENT = re.compile(
    r"medically|necess|appropriat|\bindicated\b(?! that)|contraindicat|support|warrant|justif|reasonab|criteri|guidelin"
    r"|literature|\bstudies\b|research|evidence|standard of care|recommend|\bshould\b|\bwould\b|\bcould\b|\bcan\b|\bmight\b"
    r"|likely|expected|\bbenefit(s)?\b|(is|be|are) beneficial|\beffective\b(?! in)|efficac|\bsafe|requir(?!ed authorization)|\bneeds?\b|\bneeded\b|\bmeets?\b|\bmet\b|qualif|candidate|eligib"
    r"|approv|\bden(y|ies|ied|ial)|upheld|uphold|overturn|revers|agree|therefore|thus\b|hence|accordingly|consequently|as such"
    r"|in this (case|instance|regard)|based (up)?on|given (the|this|that|his|her)|overall|in summary|in conclusion|sufficien|adequa"
    r"|\black|document|submitted|provided|\bclear|reviewer|opinion|consider|prudent|essential|crucial|important|concern|risk"
    r"|level of care|correlat|composite|\blevel (i{1,3}|iv|one|two|three|four)\b|recovery goals|there (is|was) no report|normal (structural|part)|24.hour|unable to (cope|be (safely )?managed)|\bmay\b(?! \d)|optimal|proven|investigational|experimental|superior|alternative|reason\b|warranted|not be\b|is not\b|are not\b",
    re.I)
REQUEST = re.compile(r"\b(request(ed|ing|s)?)\b.{0,40}\b(authorization|coverage)\b|\b(authorization|coverage)\b.{0,20}\brequested\b", re.I)


def sentences(rationale: str) -> list[str]:
    text = html.unescape(rationale or "").replace("\xa0", " ")
    m = END.search(text)
    if m:
        text = text[: m.start()]
    out = []
    for s in SPLIT.split(text):
        s = (s or "").strip()
        prev = None
        while prev != s:
            prev, s = s, LEAD.sub("", PREAMBLE.sub("", s)).strip()
        if s:
            out.append(s[0].upper() + s[1:])
    return out


def keep(sentence: str) -> bool:
    if REQUEST.search(sentence):
        head = REQUEST.sub(" ", sentence)
        return not JUDGEMENT.search(head) and len(sentence) < 500
    return bool(ABOUT_PATIENT.search(sentence)) and not JUDGEMENT.search(sentence)


def facts(rationale: str) -> str:
    kept = " ".join(s for s in sentences(rationale) if keep(s))
    return re.sub(r"\s*Findings\s*:\s*$", "", kept)


MIN_FACTS = 200
