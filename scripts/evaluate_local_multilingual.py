"""Synthetic routing checks at the default 0.65 threshold; no training on these rows."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ml import Classifier


def evaluate():
    model = Classifier(ROOT / 'data/training.json')
    rows = json.loads((ROOT / 'data/multilingual_evaluation.json').read_text(encoding='utf-8'))
    training = json.loads((ROOT / 'data/training.json').read_text(encoding='utf-8'))
    assert not {r['text'].casefold() for r in rows} & {r['text'].casefold() for r in training}
    groups = defaultdict(lambda: dict(clear=0, correct_auto=0, wrong_auto=0, clear_review=0, unclear=0, unclear_review=0))
    details = []
    for row in rows:
        result = model.classify(row['text'])
        routed = result['suggested_code'] if result['confidence'] >= .65 and not result.get('review_required') else None
        for key in (row['group'], 'all'):
            counts = groups[key]
            if row['expected_department'] is None:
                counts['unclear'] += 1
                counts['unclear_review'] += routed is None
            else:
                counts['clear'] += 1
                counts['correct_auto'] += routed == row['expected_department']
                counts['wrong_auto'] += routed is not None and routed != row['expected_department']
                counts['clear_review'] += routed is None
        details.append({**row, 'auto_routed_department': routed, 'suggested_code': result['suggested_code'],
                        'confidence': result['confidence'], 'matched_terms': result['matched_terms']})
    return {'threshold': .65, 'model_version': model.version, 'groups': dict(groups), 'results': details,
            'scope': 'Synthetic examples; targeted group informed vocabulary development, supplemental group authored after changes; neither is independent real-world validation. Emergency rules not evaluated here.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', type=Path, help='Optional destination JSON report')
    args = parser.parse_args()
    report = evaluate()
    for group, counts in report['groups'].items():
        print(group, json.dumps(counts))
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
