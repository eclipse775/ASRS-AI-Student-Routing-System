"""Lightweight compositional intent cues and explicit resolved-topic handling.

Rules require nearby complementary cues in the same clause, not a keyword
anywhere in the message. The original text is preserved by the caller. These
are curated domain patterns, not general semantic embeddings or translation.
"""
import re

# Do not autocorrect common words into domain words (e.g. never -> fever).
PROTECTED = set('never ever clever lever severe seven several however whenever forever whether wherever whoever whatever whichever river driver drive driven deliver delivery lawyer layer player prayer later latter letter better matter motor voter water winter writer written waiter waiting waited walking talking taking making looking working morning evening during something anything nothing someone everyone anyone nobody everybody anybody somewhere anywhere everywhere neither either rather further another other order orders older owner owned house horse mouse mouth worth world words would could should shall still while since until again already always almost along alone above below across around through though thought enough tough laugh rough bought brought fought sought caught taught right night light sight might tight flight bright slight quite quiet quote price prize pride place plane plate plant plain print point paint saint stain start smart small smell spell skill still style smile file fill final finally really ready reach reached reason receive received recent return result resolved solved fixed forgot forget follow following normal formal former format choose choice chose chosen close closed open opening opened number member remember summer dinner inner manner mannered money monthly allowance amount card cards swipe wiped wireless access classes lesson lessons subjects subject swallow throat painful note notes noteable phone ticket tickets table tables times twice same slot parts part page pages queue queues job jobs field fields studies studying verify verification prove proving identity'.split())

_WORD = re.compile(r'[^\W\d_]+',re.UNICODE)
# A clause is treated as historical ONLY when explicitly declared resolved at
# the end, followed by a contrast with non-empty content. Negative qualifiers
# or uncertainty anywhere in the prefix defeat the suppression.
_RESOLVED = re.compile(r'(?P<old>^[^.!?;]{1,180}?\b(?:was|is|has been|have been|were|are)\s+(?:fully\s+|already\s+)?(?:fixed|resolved|solved)\s*)[,.;]\s*(?:but|however|now)\b\s*[, ]*(?P<new>.+)$',re.I|re.S)
_BLOCK = re.compile(r'\b(?:not|never|still|hardly|barely|maybe|perhaps|apparently|supposedly|if|when|whether|unless|should|could|might|would|hope|think|thought|said|says|claimed|almost|again|except|without|isn|wasn|hasn|haven|aren|weren)\b|[?\"“”]',re.I)
_CONTRAST = re.compile(r'\b(?:but|however|although|yet|однако|но|бірақ|алайда)\b',re.I)


def focus_current(text):
    m=_RESOLVED.match(text)
    if m and not _BLOCK.search(m['old']) and not _CONTRAST.search(m['old']):
        # A correction to the old issue is not a new independent request.
        if not re.match(r'\s*(?:it|that|this|they|the same)\b',m['new'],re.I) and not re.search(r'\b(?:again|still broken|not (?:really )?(?:fixed|resolved|solved))\b',m['new'],re.I):
            return m['new'],True
    return text,False

# Pair patterns are bounded by punctuation and a maximum token gap. Each
# pair contributes a distinct concept from each side of the relation.
# No single term can activate a pair, nor can isolated clauses be combined.
PAIRS = (
 (('pay','paid','paying'),('semester','studies','studying','tuition'),('payment','tuition'),7),
 (('cost','fees','price'),('studies','studying','degree'),('tuition','fee'),4),
 (('pay','cost','tuition','fees'),('parts','installments','instalments'),('tuition','installments'),8),
 (('study','student','studying','monthly'),('allowance','stipend'),('scholarship','stipend'),4),
 (('sign in','login','log in'),('verification','authentication','security code'),('login','authenticate'),8),
 (('print','printing'),('job','queue','pages'),('printer','printing'),5),
 (('classes','lessons','lectures','subjects'),('overlap','clash','same slot','same time'),('schedule','conflict'),6),
 (('mark','marks','grade','grades'),('official record','academic record','record of my studies'),('grade','transcript'),8),
 (('registered','enrolled'),('subjects','subject','classes','courses'),('registration','course'),3),
 (('remove','drop','withdraw'),('registered subject','registered subjects','course','classes'),('drop','course'),5),
 (('throat','горло','тамағым','тамақ'),('swallow','глотать','глотании','жұтыну','жұту'),('pain','illness'),6),
 (('mental','emotional'),('wellbeing','well being','health','distress'),('mental','psychological'),3),
 (('talk','speak','see'),('mental wellbeing','mental health','emotional distress'),('counseling','mental'),8),
 (('note','certificate','letter'),('physician','doctor','nurse'),('medical','certificate'),6),
 (('занятия','уроки','пары','лекции'),('одно и то же время','одновременно','совпадают'),('schedule','conflict','course'),6),
 (('сабағым','сабақтар','сабақтарым','дәрістер'),('бір уақытта','қатар','қабаттасып'),('schedule','conflict'),6),
 )
# Standalone verification is not enough for a route.
# Scope installment inference to educational payments, not other purchases.
EDUCATION = {'studies','studying','tuition','semester','degree','university','academic','fees'}

def _locations(words, phrases):
    for phrase in phrases:
        p=phrase.split(); n=len(p)
        for i in range(len(words)-n+1):
            if words[i:i+n]==p:
                yield i,i+n


def intent_features(text,vocabulary):
    out=set()
    if re.search(r'["“”]', text):
        return []
    for clause in re.split(r'[.!?;\n]+|\b(?:but|however|although|однако|но|бірақ|алайда)\b',text):
        words=_WORD.findall(clause)
        # Do not apply rules across very long clauses or infer from a quote.
        if len(words)>120 or re.search(r'["“”]',clause):
            continue
        for left,right,features,gap in PAIRS:
            if features in (('tuition','installments'),('scholarship','stipend')) and not set(words)&(EDUCATION | {'student','study'}):
                continue
            a=list(_locations(words,left)); b=list(_locations(words,right))
            if any((j<=k and k-j<=gap) or (l<=i and i-l<=gap) for i,j in a for k,l in b):
                out.update(features)
    return sorted(out & vocabulary)
