"""Deterministic offline text recovery and conflict detection, no external services.

Only curated topic words are eligible for one-edit spelling recovery. Never
replace a known word or choose between ambiguous corrections. The request
itself is never rewritten or stored in its normalized form.
"""
import re
import unicodedata
from collections import defaultdict
from app.language import LEXICON
from app.injury import current_fracture
from app.context_intake import context_features
from app.intent_intake import PROTECTED, intent_features, focus_current

REVISION = 'smart-intake-2.2'
ANCHORS = {
    'it': set('wifi wireless internet network password login email mailbox computer laptop printer printing projector keyboard vpn software hardware server portal'.split()),
    'finance': set('tuition scholarship stipend refund overpayment invoice receipt bank fee fees payment billing grant installments discount'.split()),
    'academic': set('exam grade grades course courses credits transcript curriculum elective registration enrollment registrar schedule timetable advisor advising major graduation prerequisite lecture lectures gpa'.split()),
    'health': set('doctor nurse clinic hospital medical health fever cough headache anxiety stress psychologist counseling counselor vaccination medication injury allergy depression therapy appointment checkup nausea'.split()),
}
# Topic words and spelling variants, not general-purpose translations.
EXTRA = {
    'mail':'email', 'notebook':'laptop', 'adviser':'advisor', 'physician':'doctor',
    'counsellor':'counselor', 'counselling':'counseling', 'unwell':'sick',
    'instalment':'installments', 'anxious':'anxiety', 'instalments':'installments',
    'специальность':'major', 'специальности':'major', 'терапевт':'doctor', 'терапевту':'doctor',
    'поштамды':'email', 'құпиясөзімді':'password', 'транскриптімде':'transcript',
    'эдвайзермен':'advisor', 'мамандық':'major', 'ақшамды':'payment', 'қайтарып':'refund',
    'поштама':'email', 'қабылдауына':'appointment', 'прием':'appointment',
    'регистрацией':'registration', 'құпиясөзім':'password', 'шәкіртақым':'scholarship',
}
# Each phrase adds one topic feature, rather than fabricating multiple signals.
EXTRA_PHRASES = {
    'locked out':'login', 'sign in':'login', 'study fees':'tuition',
    'charged twice':'overpayment', 'charged twice for my studies':'tuition', 'get my study fees back':'refund',
    'mental wellbeing':'mental', 'личный кабинет':'account',
    'код доступа':'password', 'за учебу':'tuition',
    'электронды хат':'email', 'құпия сөзімді':'password', 'құпия сөзім':'password',
    'ақшамды қайтарып':'refund', 'өзімді нашар сезініп':'sick',
    'мне нехорошо':'sick',
}
# Explicitly disclaimed topics in English only. Ordinary problem negations
# ("wifi does not work") are never removed. Limit to a short trailing clause.
_EXCLUSION = re.compile(r'[,;]\s*(?:not (?:ask(?:ing)? about|help with|a)|rather than)\s+[^,;.!?]{1,80}(?=[.!?]?$)', re.I)
_WORD = re.compile(r'[^\W\d_]+', re.UNICODE)
# Correct only visual confusables in predominantly Cyrillic tokens.
_CYR_MAP = str.maketrans({'a':'а','c':'с','e':'е','o':'о','p':'р','x':'х','y':'у','k':'к','m':'м','b':'в','h':'н','t':'т'})

def clean_word(w):
    w = unicodedata.normalize('NFKC', w).casefold().replace('ё','е')
    c = sum('а' <= ch <= 'я' or ch in 'әғқңөұүһі' for ch in w)
    if c > len(w)/2:
        w = w.translate(_CYR_MAP)
    return w


def one_edit(a,b):
    """Single insertion, deletion, replacement or adjacent transposition."""
    if a == b or abs(len(a)-len(b)) > 1:
        return False
    if len(a)==len(b):
        mismatches=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
        return len(mismatches)==1 or (len(mismatches)==2 and mismatches[1]==mismatches[0]+1 and a[mismatches[0]]==b[mismatches[1]] and a[mismatches[1]]==b[mismatches[0]])
    if len(a)>len(b): a,b=b,a
    i=0
    while i<len(a) and a[i]==b[i]: i+=1
    return a[i:]==b[i+1:]


class SmartIntake:
    def __init__(self, vocabulary):
        anchors=set().union(*ANCHORS.values())
        aliases={clean_word(w):f for w,f in {**LEXICON,**EXTRA}.items() if f in anchors}
        aliases.update({w:w for w in anchors})
        self.vocabulary=set(vocabulary)
        self.known=set(vocabulary)|set(LEXICON)|set(EXTRA)|set(aliases)|PROTECTED
        self.aliases=aliases
        self.by_length=defaultdict(list)
        for w,f in sorted(aliases.items()):
            if len(w)>=5:
                self.by_length[len(w)].append((w,f))
        self.phrases={tuple(clean_word(w) for w in p.split()):f for p,f in EXTRA_PHRASES.items()}
        self.max_phrase=max(map(len,self.phrases))
        self._cache = {}

    def recover(self, w):
        # Per-instance bounded cache avoids retaining replaced model objects.
        if w in self._cache:
            return self._cache[w]
        result = self._recover(w)
        if len(self._cache) < 2048:
            self._cache[w] = result
        return result

    def _recover(self, w):
        if w in self.known or len(w)<5 or len(w)>30:
            return None
        candidates=[(a,f) for n in (len(w)-1,len(w),len(w)+1) for a,f in self.by_length[n] if one_edit(w,a)]
        concepts={f for a,f in candidates}
        if len(concepts)!=1:
            return None
        return next(iter(concepts))

    def analyze(self,text):
        text=unicodedata.normalize('NFKC',text or '')
        current,_=focus_current(text)
        focused=_EXCLUSION.sub(lambda m: m.group() if re.search(r'\b(?:and|or|but|also)\b', m.group(), re.I) else '',current)
        excluded=focused!=text
        # Preserve punctuation and whitespace so existing tokenization still works.
        normalized=_WORD.sub(lambda m:clean_word(m.group()),focused)
        words=_WORD.findall(normalized)
        extra=[]; corrected=[]
        i=0
        while i<len(words):
            w=words[i]
            for n in range(min(self.max_phrase,len(words)-i),1,-1):
                phrase=tuple(words[i:i+n]); f=self.phrases.get(phrase)
                if f is not None:
                    extra.append(f); i+=n; break
            else:
                f=EXTRA.get(w)
                if f:
                    extra.append(f)
                elif w not in self.known:
                    f=self.recover(w)
                    if f:
                        extra.append(f); corrected.append(f)
                i+=1
        # A reported acute fracture carries both injury and medical context.
        # Use existing learned features; works with previously deployed models.
        if current_fracture(normalized):
            extra.extend(f for f in ("injury", "medical", "health") if f in self.vocabulary)
        extra.extend(context_features(normalized, self.vocabulary))
        extra.extend(intent_features(normalized, self.vocabulary))
        return normalized,extra,sorted(set(corrected)),excluded


CLAUSE_SPLIT = re.compile(r'[;.!?]+|\b(?:and also|and|also|и еще|а также|сонымен бірге|сондай-ақ|және|zhane|jane)\b', re.I)

def topic_departments(matched, minimum=1):
    """Identify strong topic evidence, not generic words such as 'error'."""
    matched=set(matched)
    # A portal alone is often only the channel for an academic/finance issue.
    if 'portal' in matched and not matched.intersection({'password','login','wifi','internet','network','email','software','server'}):
        matched.remove('portal')
    if 'password' in matched and 'reset' in matched:
        matched.add('login')
    if 'medical' in matched and 'certificate' in matched:
        matched.add('health')
    return {label for label,terms in ANCHORS.items() if len(matched & terms)>=minimum}

def conflicting_departments(matched):
    return topic_departments(matched, minimum=2)

def separate_topic_conflict(clauses):
    # Only disjoint, single-department clauses count. This avoids treating
    # a portal mention or a shared topic as a second independent request.
    topics = [topic_departments(c) for c in clauses]
    single = {next(iter(t)) for t in topics if len(t) == 1}
    return len(single) > 1
