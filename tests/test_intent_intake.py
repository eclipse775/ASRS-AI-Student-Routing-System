"""Regression checks for compositional intent and current-topic focus."""
import unittest
from pathlib import Path
from app.ml import Classifier
from app.intent_intake import focus_current, intent_features
from scripts.evaluate_intent_ai import evaluate
ROOT=Path(__file__).resolve().parents[1]
class IntentIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=Classifier(ROOT/'data/training.json')
    def route(self,text):
        r=self.model.classify(text)
        return r['suggested_code'] if r['confidence']>=.65 and not r.get('review_required') else None
    def test_education_payment_intent(self):
        self.assertEqual(self.route('Could I pay the cost of my studies in four separate parts?'),'finance')
    def test_schedule_intent_in_three_languages(self):
        for text in ('My two classes are in the same slot.','Два занятия проходят одновременно.','Екі сабағым бір уақытта өтіп жатыр.'):
            with self.subTest(text=text):
                self.assertEqual(self.route(text),'academic')
    def test_historical_topic_focus(self):
        text='My tuition refund was resolved, but now I cannot sign in to my email account.'
        result=self.model.classify(text)
        self.assertEqual(self.route(text),'it')
        self.assertIn('resolved earlier issue',result['reason'])
        self.assertEqual(result['translated_text'],text)
    def test_unresolved_or_uncertain_history_not_discarded(self):
        for qualifier in ('is not resolved','was supposedly fixed','is still not fixed'):
            text=f'My tuition payment {qualifier}, but my wifi network is broken.'
            self.assertFalse(focus_current(text)[1])
            self.assertIsNone(self.route(text))
    def test_correction_of_previous_topic_not_discarded(self):
        for text in ('The wifi network is fixed, but it is broken again.', 'My tuition refund was resolved, but I need it again.'):
            self.assertFalse(focus_current(text)[1])
    def test_unrelated_current_question_does_not_route_to_old_topic(self):
        self.assertIsNone(self.route('My scholarship payment was fixed, but I have another question.'))
    def test_conflicting_contrast_clauses_require_review(self):
        self.assertIsNone(self.route('The wifi is still not fixed, but I need a refund for tuition.'))
    def test_protect_common_words_from_typo_recovery(self):
        self.assertIsNone(self.model.smart.recover('never'))
        self.assertIsNone(self.model.smart.recover('clever'))
        self.assertNotIn('fever', self.model.classify('The print job is stuck and the pages never come out.')['matched_terms'])
    def test_pair_requires_scope_and_nearby_cues(self):
        v=self.model.vocabulary
        for text in ('pay for a bus ticket in parts','my monthly allowance for groceries','the cost of a bus ticket. my studies','verification code for the bus','remove the subject from my email','"pay for my studies in parts"','pay '+'very '*10+'studies'):
            self.assertEqual(intent_features(text,v),[],text)
    def test_intent_development_challenge(self):
        g=evaluate()['groups']['all']
        self.assertGreaterEqual(g['correct_auto']+g['correct_review'],36)
        self.assertEqual(g['wrong_auto'],0)
        self.assertEqual(g['correct_review'],g['expected_review'])
