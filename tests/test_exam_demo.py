"""Exam fixture smoke checks; isolated databases and no external services."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import os
from app.database import connection, seed_demo, seed_demo_average_ratings
from app.demo_exam import seed_exam_data, SAMPLE
from app.demo_sla import seed_exam_sla
from app.scheduler import run_sla_reminders
from app.delivery import gateway_status
from app.server import Application
from app.ml import Classifier
from app.audit import verify_chain
from tests.test_acceptance import Client

ROOT = Path(__file__).resolve().parents[1]

class ExamDemoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'exam.db'
        self.model = Classifier(ROOT / 'data/training.json')
        self.app = Application(self.path, classifier=self.model)
        self.app.show_demo_accounts = True
        self.app.show_exam_accounts = True
        self.env = patch.dict(os.environ, {'CAMPUS_ROUTE_DEMO_NO_EMAIL':'1'})
        self.env.start(); self.addCleanup(self.env.stop)
        seed_demo(self.path)
        seed_demo_average_ratings(self.path, self.model)
        seed_exam_sla(self.path, self.model)
        seed_exam_data(self.path, self.model)
        run_sla_reminders(self.path)
        self.student, self.staff, self.admin, self.disposable = [Client(self.app) for _ in range(4)]
        for c,e,p in [(self.student,'240103030@sdu.edu.kz','Student123!'),(self.staff,'helpdesk@sdu.edu.kz','Support123!'),(self.admin,'admin@sdu.edu.kz','Admin12345!'),(self.disposable,'250103031@sdu.edu.kz','Student123!')]:
            self.assertEqual(c.login(e,p)[0],200)

    def request(self, title, client=None):
        return next(r for r in (client or self.student).call('GET','/api/requests')[1]['requests'] if r['title']==title)

    def test_initial_data_and_idempotence(self):
        with connection(self.path) as db:
            count=db.execute('SELECT count(*) FROM requests').fetchone()[0]
            self.assertEqual(count,21)
            self.assertTrue(verify_chain(db))
        seed_exam_data(self.path,self.model); seed_exam_sla(self.path,self.model)
        with connection(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM requests').fetchone()[0],count)
        self.assertEqual(len(Client(self.app).call('GET','/api/session')[1]['demo_accounts']),4)
        self.app.show_demo_accounts=False
        self.assertEqual(Client(self.app).call('GET','/api/session')[1]['demo_accounts'],[])

    def test_sla_and_manual_routing(self):
        overdue=self.request('Exam SLA Overdue'); ontime=self.request('Exam SLA On Time')
        self.assertEqual(overdue['sla_state'],'overdue')
        self.assertEqual(ontime['sla_state'],'on_track')
        self.assertTrue(any(n['request_id']==overdue['id'] for n in self.staff.call('GET','/api/staff/notifications')[1]['notifications']))
        r=self.request('Exam Demo Manual Review A'); self.assertEqual(r['status'],'Escalated')
        code,data=self.staff.call('POST',f"/api/requests/{r['id']}/route",{'version':r['version'],'department_code':'academic'})
        self.assertEqual(code,200,data)
        self.assertEqual(data['request']['department_code'],'academic')
        seed_exam_data(self.path,self.model)
        self.assertEqual(self.request('Exam Demo Manual Review A')['status'],'Received')

    def test_communication_attachment_and_feedback(self):
        r=self.request('Exam Demo Conversation')
        code, data=self.student.call('GET',f"/api/requests/{r['id']}/messages")
        self.assertEqual(code,200); self.assertEqual(len(data['messages']),2)
        r=self.request('Exam Demo Attachment')
        a=self.staff.call('GET',f"/api/requests/{r['id']}/attachments")[1]['attachments'][0]
        self.assertEqual(self.staff.call('GET',f"/api/attachments/{a['id']}"),(200,SAMPLE.read_bytes()))
        self.assertEqual(self.disposable.call('GET',f"/api/attachments/{a['id']}")[0],404)
        self.assertEqual(self.admin.call('GET',f"/api/attachments/{a['id']}")[0],403)
        r=self.request('Exam Demo Feedback A'); self.assertEqual(r['status'],'Resolved')
        self.assertEqual(self.student.call('POST',f"/api/requests/{r['id']}/feedback",{'rating':4,'comment':'Clear and helpful response.'})[0],201)
        seed_exam_data(self.path,self.model)
        self.assertEqual(self.student.call('GET',f"/api/requests/{r['id']}/feedback")[1]['feedback']['rating'],4)

    def test_analytics_and_audit(self):
        code,data=self.admin.call('GET','/api/admin/analytics')
        self.assertEqual(code,200)
        self.assertTrue({'IT Helpdesk','Financial Aid','Academic Advising','Health Services','Campus Security'} <= {r['department'] for r in data['by_department']})
        self.assertTrue(any(r['department']=='Financial Aid' for r in data['response_times']))
        self.assertTrue(any(r['department']=='Financial Aid' for r in data['feedback']))
        self.assertTrue(self.admin.call('GET','/api/admin/audit')[1]['chain_valid'])
        self.assertEqual(self.admin.call('GET','/api/admin/audit/export')[0],200)

    def test_disposable_deletion_and_recreation(self):
        r=self.request('Exam Demo Privacy',self.disposable)
        d=self.disposable.call('POST','/api/privacy/deletion',{})[1]['deletion_request']['id']
        self.assertEqual(self.admin.call('POST',f'/api/admin/deletions/{d}/approve',{})[0],200)
        self.assertEqual(self.disposable.call('GET','/api/requests')[0],401)
        self.assertEqual(self.student.call('GET','/api/requests')[0],200)
        with connection(self.path) as db:
            self.assertIsNotNone(db.execute('SELECT anonymized_at FROM requests WHERE id=?',(r['id'],)).fetchone()[0])
            self.assertTrue(verify_chain(db))
        seed_demo(self.path); seed_exam_data(self.path,self.model)
        fresh=Client(self.app); self.assertEqual(fresh.login('250103031@sdu.edu.kz','Student123!')[0],200)
        self.assertNotEqual(self.request('Exam Demo Privacy',fresh)['id'],r['id'])

    def test_followup_emergency_and_no_email(self):
        r=self.request('Exam Follow-up 05'); self.assertEqual(r['priority'],'normal')
        code,data=self.student.call('POST',f"/api/requests/{r['id']}/emergency",{'version':r['version'],'note':'Synthetic exam test.'})
        self.assertEqual(code,200,data); self.assertEqual(data['request']['priority'],'urgent')
        self.assertFalse(gateway_status()['email_configured'])
        with connection(self.path) as db:
            self.assertTrue(db.execute('SELECT 1 FROM urgent_alerts WHERE request_id=?',(r['id'],)).fetchone())

if __name__=='__main__': unittest.main()
