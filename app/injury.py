"""Conservative, multilingual cues for reported physical injuries.

Not clinical triage. A reported fresh fracture is a campus alert; explicit
historical, hypothetical or negated mentions are excluded from this new rule.
"""
import re
import unicodedata

_BODY = r'(?:leg|arm|ankle|wrist|foot|hand|collarbone|hip|bone|rib|ribs|finger|toe)'
_FRACTURE = re.compile(
    rf'\b(?:broke|fractured|broken)\s+(?:(?:my|his|her|their|a|the)\s+)?{_BODY}\b'
    rf'|\b(?:my|his|her|their|the)\s+{_BODY}\s+(?:is|was|has been)\s+(?:broken|fractured)\b'
    rf'|\b(?:have|has|got|suffered)\s+(?:a\s+)?(?:broken|fractured)\s+{_BODY}\b'
    rf'|\b(?:a\s+)?(?:leg|arm|ankle|wrist|hip|bone|rib|finger|toe)\s+fracture\b'
    r'|\bсломал(?:а|и)?\s+(?:(?:свою|себе)\s+)?(?:ногу|руку|лодыжку|запястье|стопу|палец|ребро)\b'
    r'|\bперелом\s+(?:ноги|руки|лодыжки|запястья|стопы|кости|ребра|пальца)\b'
    r'|\b(?:аяғым|қолым|аяғы|қолы|сүйегім|сүйегі|білегім)\s+сынды\b'
    r'|\b(?:аяғымды|қолымды|аяғын|қолын|сүйегімді|білегімді)\s+сындырып\s+ал\w*\b', re.I)
# Keep this scoped to the clause containing the injury. A contrast or a later
# independent sentence with a new injury can still trigger an alert.
_NON_CURRENT = re.compile(
    r"\b(?:if|what if|hypothetical|pretend|example|fictional|no fracture|no broken|never|did not|didn't|not broken|not fractured|last year|last month|years? ago|months? ago|weeks? ago|previously|fully healed|recovered|healed|old fracture)\b"
    r'|\b(?:если|не сломал\w*|нет перелома|не было перелома|в прошлом году|месяц назад|неделю назад|лет назад|зажил\w*|выздоровел\w*)\b'
    r'|\b(?:егер|сынған жоқ|сынбады|былтыр|ай бұрын|жыл бұрын|жазылды)\b', re.I)
_CLAUSE = re.compile(r'[.!?;\n]+|\b(?:but|however|но|однако|бірақ|алайда)\b', re.I)


def current_fracture(text):
    normalized = unicodedata.normalize('NFKC', text or '').casefold().replace('ё','е').replace('’', "'")
    return any(_FRACTURE.search(clause) and not _NON_CURRENT.search(clause)
               for clause in _CLAUSE.split(normalized))
