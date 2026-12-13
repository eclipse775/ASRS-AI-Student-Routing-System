"""Regression cases for acute injury routing and safe abstention."""
import tempfile
import unittest
from pathlib import Path

from app.database import seed_demo
from app.ml import Classifier
from app.server import Application
from app.urgency import detect_urgency
from tests.test_acceptance import Client

ROOT = Path(__file__).resolve().parents[1]

class InjuryRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Classifier(ROOT / 'data/training.json')

    def test_acute_fractures_route_to_health_in_three_languages(self):
        for message in ('i broke my leg', 'I fractured my wrist', 'My arm is broken',
                        'Я сломал ногу', 'У меня перелом руки', 'Аяғым сынды',
                        'Мен қолымды сындырып алдым'):
            with self.subTest(message=message):
                result = self.model.classify(message)
                self.assertEqual(result['suggested_code'], 'health')
                self.assertFalse(result['review_required'])
                self.assertGreaterEqual(result['confidence'], .65)
                urgency = detect_urgency('Support request', message)
                self.assertTrue(urgency['detected'])
                self.assertEqual(urgency['department'], 'health')

    def test_non_current_and_non_medical_requests_are_not_urgent(self):
        for message in ('I broke my laptop', 'I need my schedule urgently', 'Break a leg!',
                        'I broke my leg last year', 'If I broke my leg, where would I go?',
                        'I never broke my leg', 'Я не сломал ногу', 'Я сломал ногу в прошлом году',
                        'Аяғым былтыр сынды', 'I have a headache'):
            with self.subTest(message=message):
                self.assertFalse(detect_urgency('Support request', message)['detected'])

    def test_no_evidence_returns_review_not_alphabetical_department(self):
        result = self.model.classify('xyzzy qqqqqq')
        self.assertEqual(result['suggested_code'], 'review')
        self.assertTrue(result['review_required'])
        self.assertEqual(result['confidence'], 0.0)

    def test_new_current_injury_after_historical_clause(self):
        result = detect_urgency('', 'I broke my leg last year. Now I fractured my wrist.')
        self.assertTrue(result['detected'])
        self.assertEqual(result['department'], 'health')

    def test_api_creates_urgent_health_request_and_staff_alert(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'test.sqlite3'
            app = Application(db, classifier=self.model)
            seed_demo(db)
            student, support = Client(app), Client(app)
            self.assertEqual(student.login('240103030@sdu.edu.kz', 'Student123!')[0], 200)
            self.assertEqual(support.login('helpdesk@sdu.edu.kz', 'Support123!')[0], 200)
            status, data = student.create('i broke my leg')
            self.assertEqual(status, 201, data)
            r = data['request']
            self.assertEqual((r['department_code'], r['priority'], r['status']), ('health', 'urgent', 'Received'))
            alerts = support.call('GET', '/api/staff/alerts')[1]['alerts']
            self.assertTrue(any(a['request_id'] == r['id'] and a['department_code'] == 'health' for a in alerts))

if __name__ == '__main__':
    unittest.main()
