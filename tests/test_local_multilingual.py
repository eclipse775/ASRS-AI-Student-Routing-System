"""Regression tests for the expanded offline multilingual vocabulary."""
import unittest
from pathlib import Path
from app.language import english_features
from app.ml import Classifier
from scripts.evaluate_local_multilingual import evaluate

ROOT = Path(__file__).resolve().parents[1]


class LocalMultilingualTests(unittest.TestCase):
    def test_russian_inflections(self):
        self.assertEqual(english_features('пароля принтером расписании врачу'),
                         ['password', 'printer', 'schedule', 'doctor'])

    def test_kazakh_inflections(self):
        self.assertEqual(english_features('құпиясөзін шәкіртақының кредиттерді дәрігерге'),
                         ['password', 'scholarship', 'credits', 'doctor'])

    def test_phrase_consumed_once(self):
        self.assertEqual(english_features('оқу ақысын'), ['tuition'])
        self.assertEqual(english_features('таңдау пәніне'), ['elective'])
        self.assertEqual(english_features('Электрондық поштамның'), ['email'])

    def test_whole_word_matching(self):
        self.assertEqual(english_features('интернетизация непароля'), [])

    def test_single_phrase_and_repetitions_still_abstain(self):
        model = Classifier(ROOT / 'data/training.json')
        for text in ('оқу ақысын оқу ақысын', 'пароля пароля пароля', 'интернету'):
            with self.subTest(text=text):
                self.assertLess(model.classify(text)['confidence'], .5)

    def test_original_foreign_message_is_not_claimed_as_translation(self):
        result = Classifier(ROOT / 'data/training.json').classify('Құпиясөзін ұмытып, порталға кіре алмаймын.')
        self.assertEqual(result['language'], 'kk')
        self.assertEqual(result['translated_text'], '')
        self.assertEqual(result['provider'], 'local')

    def test_synthetic_multilingual_challenge(self):
        report = evaluate()['groups']
        self.assertGreaterEqual(report['targeted']['correct_auto'], 21)
        self.assertGreaterEqual(report['supplemental']['correct_auto'], 11)
        self.assertEqual(report['all']['wrong_auto'], 0)
        self.assertEqual(report['all']['unclear_review'], report['all']['unclear'])
