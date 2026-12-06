"""Conservative chat-language normalization for offline student intake.

Romanized Russian/Kazakh support is a curated vocabulary, not a translator.
Context phrases add only learned feature tokens; the classifier still applies
its ordinary evidence threshold and cross-department review policy.
"""
import re

ROMANIZED = {
    'password': 'parol parolya parolem qupiyasoz qupiyasozi qupiyasozim qupiyasozimdi kupiyasoz kupiyasozim',
    'email': 'pochta pochtu pochte pochty poshta poshtam poshtama poshtamdy poshtany',
    'login': 'voiti voyti vkhod vhod kiru kiremyn kire',
    'account': 'akkaunt akkaunta akkaunte tirkelgi tirkelgim',
    'laptop': 'noutbuk noutbuke noutbuka',
    'printer': 'printera printere printerom',
    'network': 'setyu seti zheli zhelige zhelim',
    'internet': 'interneta internetom internetke internetten',
    'scholarship': 'stipendiya stipendiyu stipendii stipendia stipendiyam shakirtaqy shakirtaqym shakirtaqyny shakirtaky shakirtakym',
    'payment': 'oplata oplatu oplaty oplatit tolem tolemim tolemdi tolemin',
    'tuition': 'oquaqysy oquaqysyn okuakysy',
    'refund': 'vozvrat vozvrata vozvratu qaitarym qaitaru',
    'receipt': 'kvitantsiya kvitanciya tubirtek tubirtekti',
    'bank': 'bankovskiy bankovskaya bankovskuyu bankovskoi bankovskoy bankke bankten',
    'grade': 'otsenka otsenki otsenku otsenok ocenka ocenki bagalar bagalary bagam bagalarim',
    'exam': 'ekzamen ekzameny ekzamena emtihan emtihanga emtikhan emtikhanga',
    'transcript': 'transkript transkripte transkripta transkriptte transkriptim transkriptimde',
    'credits': 'kredity kreditov kreditter kreditterim',
    'schedule': 'raspisanie raspisaniya raspisanii kestem kestesi kestede',
    'course': 'predmet predmety predmetov pander pange',
    'advisor': 'edvaizer edvayzer edvaizerge',
    'doctor': 'vrach vrachu vracha vrachom dariger darigerge darigerden darigerim',
    'clinic': 'klinika kliniku klinike emhana emhanaga emkhana emkhanaga',
    'hospital': 'bolnitsa bolnitse bolnitsu auruhana auruhanaga',
    'cough': 'kashel kashlya jotel jotely zhotel',
    'fever': 'temperatura temperaturu lihoradka',
    'headache': 'migren migrenyu',
    'psychologist': 'psiholog psihologu psikholog psikhologu',
    'appointment': 'priem priemu qabyldau qabyldauga',
    'anxiety': 'trevoga trevozhnost mazasyzdyq',
}
# Multiword context features for indirect problem descriptions. Matching a
# phrase adds its meaning as a single feature (not an automatic department).
CONTEXT = {
    'overpayment': ('money was taken twice', 'money was taken from my card twice', 'debited twice', 'charged me twice', 'double charge', 'двойное списание', 'списали деньги дважды', 'дважды списали деньги'),
    'tuition': ('for my studies', 'fees for my degree', 'cost of studying', 'оплата учебы'),
    'grade': ('my mark', 'final mark', 'assessment mark', 'қорытынды баллым', 'қорытынды балл'),
    'exam': ('final assessment', 'final examination'),
    'record': ('academic record', 'в ведомости', 'ведомоста'),
    'portal': ('student dashboard', 'электронный дневник'),
    'forgot': ('забыл код', 'забыла код', 'umytyp qaldym', 'zabyl parol', 'zabyla parol'),
    'headache': ('basym auyryp', 'basym auyrady', 'болит голова'),
    'stomach': ('ішім ауырып', 'ішім ауырады', 'болит живот'),
    'nausea': ('жүрегім айнып', 'жүрегім айнуда', 'меня тошнит'),
    'appointment': ('запись к врачу', 'zapis k vrachu', 'darigerge jazylu'),
    'pain': ('stomach hurts', 'басым ауырады'),
}
_WORD = re.compile(r'[^\W\d_]+', re.UNICODE)
_MAP = {word: feature for feature, words in ROMANIZED.items() for word in words.split()}
_PATTERNS = [(feature, re.compile(r'(?<!\w)' + r'\s+'.join(map(re.escape, phrase.split())) + r'(?!\w)'))
             for feature, phrases in CONTEXT.items() for phrase in phrases]

def context_features(text, vocabulary):
    """No fuzzy romanization, no language claims; ignore normal known English words."""
    words = _WORD.findall(text)
    mapped = {_MAP[w] for w in words if w not in vocabulary and w in _MAP}
    phrases = {feature for feature, pattern in _PATTERNS if pattern.search(text)}
    return sorted((mapped | phrases) & vocabulary)
