"""Evaluate offline intake on synthetic development cases; no evaluation training."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ml import Classifier


def evaluate():
    rows = json.loads((ROOT / 'data/intent_ai_evaluation.json').read_text(encoding='utf-8'))
    training = json.loads((ROOT / 'data/training.json').read_text(encoding='utf-8'))
    assert not {r['text'].casefold() for r in rows} & {r['text'].casefold() for r in training}
    model = Classifier(ROOT / 'data/training.json')
    groups = defaultdict(lambda: dict(total=0, clear=0, correct_auto=0, expected_review=0,
                                      correct_review=0, wrong_auto=0, clear_review=0))
    details = []
    for row in rows:
        result = model.classify(row['text'])
        route = result['suggested_code'] if result['confidence'] >= .65 and not result.get('review_required') else None
        for group in (row['group'], 'all'):
            g = groups[group]
            g['total'] += 1
            if row['expected_department'] is None:
                g['expected_review'] += 1
                g['correct_review'] += route is None
                g['wrong_auto'] += route is not None
            else:
                g['clear'] += 1
                g['correct_auto'] += route == row['expected_department']
                g['wrong_auto'] += route is not None and route != row['expected_department']
                g['clear_review'] += route is None
        details.append({**row, 'auto_routed_department': route, 'suggested_code': result['suggested_code'],
                        'confidence': result['confidence'], 'review_required': result.get('review_required', False),
                        'matched_terms': result['matched_terms'], 'reason': result['reason']})
    return {'threshold': .65, 'model_version': model.version,
            'intake_revision': model.status().get('intake_revision', 'v1'), 'groups': dict(groups),
            'results': details, 'scope': 'Synthetic compositional-intent and current-topic development challenge, not independent real-world validation. Routing only; not emergency evaluation.'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    report = evaluate()
    for group, counts in report['groups'].items():
        print(group, json.dumps(counts))
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
