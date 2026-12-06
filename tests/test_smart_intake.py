"""Regression checks for spelling recovery, cautious routing and compatibility."""
import unittest
from pathlib import Path
from app.ml import Classifier
from app.smart_intake import one_edit, clean_word, SmartIntake
from scripts.evaluate_smart_ai import evaluate

ROOT = Path(__file__).resolve().parents[1]

class SmartIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Classifier(ROOT / 'data/training.json')

    def route(self, text):
        result = self.model.classify(text)
        return result['suggested_code'] if result['confidence'] >= .65 and not result['review_required'] else None

    def test_edit_distance_insert_delete_replace_transpose(self):
        for typo in ('pasword', 'passworrd', 'passwurd', 'passwrod'):
            self.assertTrue(one_edit(typo, 'password'), typo)
        self.assertFalse(one_edit('password', 'password'))
        self.assertFalse(one_edit('pazwrd', 'password'))

    def test_confusable_cyrillic_normalization(self):
        self.assertEqual(clean_word('распиcании'), 'расписании')
        self.assertEqual(clean_word('дәрігергe'), 'дәрігерге')
        self.assertEqual(clean_word('password'), 'password')

    def test_exact_known_word_not_replaced(self):
        self.assertIsNone(self.model.smart.recover('course'))
        self.assertIsNone(self.model.smart.recover('error'))
        self.assertIsNone(self.model.smart.recover('wifi'))

    def test_typo_recovery_requires_unique_concept(self):
        helper=SmartIntake(set())
        helper.by_length={4:[],5:[('abcde','wifi'),('abfde','course')],6:[]}
        self.assertIsNone(helper.recover('abzde'))

    def test_typo_routing_english(self):
        self.assertEqual(self.route('The lapotp cannot reach the wireles netwrok.'), 'it')
        self.assertEqual(self.route('My tution invioce shows an extra fee.'), 'finance')
        self.assertEqual(self.route('My transcritp has the wrong credtis and grdaes.'), 'academic')
        self.assertEqual(self.route('I need an appoitment with a doctro for my headahce.'), 'health')

    def test_multilingual_typos(self):
        self.assertEqual(self.route('На ноубтуке не работает принетр, появляется ошыбка.'), 'it')
        self.assertEqual(self.route('Шәкіртақм мен төлемм туралы сұраймын.'), 'finance')

    def test_multiple_departments_require_review(self):
        for text in ('My wifi network is broken and my tuition invoice is wrong.',
                     'Please refund my tuition payment and reset my portal password.',
                     'I need my password reset and a scholarship.'):
            with self.subTest(text=text):
                result=self.model.classify(text)
                self.assertTrue(result['review_required'])
                self.assertLess(result['confidence'], .5)

    def test_explicitly_excluded_topic_and_problem_negation(self):
        self.assertEqual(self.route('I need to appeal my exam grade, not ask about tuition fees.'), 'academic')
        self.assertEqual(self.route('My wifi network does not work on my laptop.'), 'it')
        self.assertEqual(self.route('I paid my tuition, the finance office needs a receipt.'), 'finance')

    def test_unclear_repetition_and_generic_studies(self):
        for text in ('pasword '*20, 'I need assistance with my studies.', 'Көмектесіңізші, түсінбедім.'):
            self.assertIsNone(self.route(text), text)

    def test_result_contract_and_original_foreign_text(self):
        text='На ноубтуке не работает принетр.'
        r=self.model.classify(text)
        self.assertEqual(r['provider'], 'local')
        self.assertEqual(r['language'], 'ru')
        self.assertEqual(r['translated_text'], '')
        self.assertEqual(r['intake_revision'], 'smart-intake-2.2')
        self.assertEqual(r['model_version'], self.model.version)
        self.assertAlmostEqual(sum(r['probabilities'].values()),1,places=5)

    def test_synthetic_development_challenge(self):
        g=evaluate()['groups']['all']
        self.assertGreaterEqual(g['correct_auto'], 34)
        self.assertEqual(g['wrong_auto'],0)
        self.assertEqual(g['correct_review'], g['expected_review'])
