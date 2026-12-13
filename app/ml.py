"""Supervised multinomial Naive Bayes text classifier with safe abstention."""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
from app.language import detect_language, english_features
from app.smart_intake import SmartIntake, conflicting_departments, separate_topic_conflict, CLAUSE_SPLIT, REVISION
from app.intent_intake import focus_current, _CONTRAST

STOPWORDS = set("a an the i my me we our you your it is are was were be been to of in on at for with and or but this that have has had can could would should please help need want how what when where why do does did not no get am about from as will out so some any just into cannot after before student request issue problem support university school today yesterday tomorrow".split())


def tokenize(text):
    normalized = text.lower().replace("wi-fi", "wifi").replace("wi fi", "wifi")
    words = re.findall(r"[a-z]+", normalized) + english_features(normalized)
    words = [w for w in words if w not in STOPWORDS and len(w) > 1]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]


class Classifier:
    """Learn token likelihoods from labels; never fit on evaluation examples."""
    provider = "local"

    def __init__(self, training_path):
        self.training_path = Path(training_path)
        raw = self.training_path.read_bytes()
        rows = json.loads(raw)
        self.version = "nb-" + hashlib.sha256(raw).hexdigest()[:12]
        self.counts = defaultdict(Counter)
        self.documents = Counter()
        self.vocabulary = set()
        for row in rows:
            features = tokenize(row["text"])
            self.counts[row["label"]].update(features)
            self.documents[row["label"]] += 1
            self.vocabulary.update(features)
        self.labels = sorted(self.documents)
        self.totals = {k: sum(v.values()) for k, v in self.counts.items()}
        # Features occurring across every department carry little routing evidence.
        self.informative = {w for w in self.vocabulary
                            if sum(w in self.counts[k] for k in self.labels) < len(self.labels)}
        self.training_size = len(rows)
        self.smart = SmartIntake(self.vocabulary)

    def status(self):
        return {"provider": "local", "model": self.version, "configured": True,
                "connection_verified": False, "last_error": None,
                "training_examples": self.training_size, "intake_revision": REVISION}

    def classify(self, text):
        language = detect_language(text)
        normalized, recovered, corrections, excluded = self.smart.analyze(text)
        base = tokenize(normalized)
        # Add each recovered concept once, never inflate existing evidence.
        base += sorted(set(recovered) - set(base))
        features = Counter(w for w in base if w in self.vocabulary)
        scores = {}
        size = len(self.vocabulary)
        for label in self.labels:
            score = math.log(self.documents[label] / self.training_size)
            for word, frequency in features.items():
                score += frequency * math.log((self.counts[label][word] + 1) /
                                               (self.totals[label] + size))
            scores[label] = score
        # Temperature reduces excessive certainty from repeated correlated words.
        maximum = max(scores.values())
        exp_scores = {k: math.exp((v - maximum) / 1.5) for k, v in scores.items()}
        denominator = sum(exp_scores.values())
        probabilities = {k: v / denominator for k, v in exp_scores.items()}
        label = max(probabilities, key=probabilities.get)
        matched = sorted(w for w in features if w in self.informative and "_" not in w)
        confidence = probabilities[label]
        reason = "Classification based on labeled support examples."
        if len(matched) < 2:
            confidence = min(confidence, 0.49)
            reason = "Too little known topic evidence. A staff member should review this request."
        if language != "en" and len(matched) >= 2:
            reason = "Language detected. Offline multilingual topic terms support this route; the original text is preserved."
        elif language != "en":
            confidence = min(confidence, 0.49)
            reason = "Language detected, but this offline model found too little multilingual topic evidence. Staff review is required."
        conflicts = conflicting_departments(matched)
        # Only check independent clauses when the whole request contains more
        # than one distinct topic; keep the original threshold policy intact.
        clauses = []
        parts = [p for chunk in CLAUSE_SPLIT.split(normalized) for p in _CONTRAST.split(chunk)]
        if len(parts) > 1:
            for part in parts:
                _, additions, _, _ = self.smart.analyze(part)
                clauses.append(set(tokenize(part) + additions) & self.vocabulary)
        conflict = len(conflicts) > 1 or separate_topic_conflict(clauses)
        review_required = len(matched) < 2 or conflict
        if conflict:
            confidence = min(confidence, 0.49)
            reason = "Several departments have strong topic evidence. Staff review is required to determine the main issue."
        elif corrections and not review_required:
            reason += " Possible spelling variations recognized."
        if excluded and not review_required:
            reason += (" An explicitly resolved earlier issue was ignored." if focus_current(text)[1]
                       else " An explicitly excluded topic was ignored.")
        # Do not expose an arbitrary alphabetical department when all the
        # evidence is missing. The request still follows the review policy.
        return {"suggested_code": label if matched else "review", "confidence": round(confidence if matched else 0.0, 6),
                "review_required": review_required, "intake_revision": REVISION,
                "probabilities": {k: round(v, 6) for k, v in probabilities.items()},
                "matched_terms": matched[:12], "reason": reason,
                "model_version": self.version, "provider": "local", "provider_result": "local",
                "language": language, "translated_text": text if language == "en" else ""}
