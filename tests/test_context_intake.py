"""Regression tests for Latin-script topic aliases and indirect context."""
import unittest
from pathlib import Path
from app.ml import Classifier
from app.context_intake import context_features
from scripts.evaluate_context_ai import evaluate
ROOT=Path(__file__).resolve().parents[1]
class ContextIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=Classifier(ROOT/'data/training.json')
    def route(self,text):
        r=self.model.classify(text)
        return r['suggested_code'] if r['confidence']>=.65 and not r.get('review_required') else None
    def test_latin_script_russian(self):
        self.assertEqual(self.route('Ne mogu voiti v pochtu, zabyl parol.'),'it')
        self.assertEqual(self.route('Stipendiya ne prishla na bankovskuyu kartu.'),'finance')
    def test_latin_script_kazakh(self):
        self.assertEqual(self.route('emtihan bagalary transkriptte qate'),'academic')
        self.assertEqual(self.route('darigerge jazylu kerek, basym auyryp tur'),'health')
    def test_indirect_description(self):
        self.assertEqual(self.route('The money was taken from my card twice for my studies.'),'finance')
        self.assertEqual(self.route('My mark for the final assessment was recorded incorrectly.'),'academic')
    def test_cross_language_conflict(self):
        self.assertIsNone(self.route('Ne mogu voiti v pochtu, zabyl parol. I also need a tuition refund.'))
        self.assertIsNone(self.route('shakirtaqym bank kartama tuspedi zhane emtihan bagalary transkriptte qate'))
    def test_abstain_from_generic_or_single_term(self):
        for text in ('Salem, komektesinizshi','Moy parol','parol '*20,'I need advice about a bus ticket.'):
            self.assertIsNone(self.route(text), text)
    def test_exact_aliases_no_substring_and_no_duplicate_feature(self):
        v=self.model.vocabulary
        self.assertEqual(context_features('parol parol parol',v),['password'])
        self.assertEqual(context_features('parole',v),[])
        self.assertEqual(context_features('password',v),[])
    def test_context_development_challenge(self):
        g=evaluate()['groups']['all']
        self.assertGreaterEqual(g['correct_auto'],13)
        self.assertEqual(g['wrong_auto'],0)
        self.assertEqual(g['correct_review'],8)
