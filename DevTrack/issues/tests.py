import json
import tempfile

from django.test import TestCase, override_settings

from issues.models import CriticalIssue, Issue, LowPriorityIssue, Reporter


class ModelTests(TestCase):
    def test_reporter_validation(self):
        Reporter(1, 'Asha', 'asha@example.com', 'backend').validate()
        with self.assertRaisesMessage(ValueError, 'Name cannot be empty'):
            Reporter(1, '', 'asha@example.com', 'backend').validate()
        with self.assertRaisesMessage(ValueError, 'Invalid email'):
            Reporter(1, 'Asha', 'asha.example.com', 'backend').validate()

    def test_issue_validation(self):
        with self.assertRaisesMessage(ValueError, 'Title cannot be empty'):
            Issue(1, '', 'd', 'open', 'low', 1).validate()
        with self.assertRaisesMessage(ValueError, 'Invalid status'):
            Issue(1, 't', 'd', 'done', 'low', 1).validate()
        with self.assertRaisesMessage(ValueError, 'Invalid priority'):
            Issue(1, 't', 'd', 'open', 'urgent', 1).validate()

    def test_describe_overrides(self):
        self.assertEqual(Issue(1, 'Bug', '', 'open', 'high', 1).describe(), 'Bug [high]')
        self.assertTrue(CriticalIssue(1, 'Bug', '', 'open', 'critical', 1).describe().startswith('[URGENT]'))
        self.assertIn('low priority', LowPriorityIssue(1, 'Bug', '', 'open', 'low', 1).describe())


class ApiTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.override = override_settings(DATA_DIR=self.tmp.name)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.tmp.cleanup()

    def post(self, url, payload):
        return self.client.post(url, json.dumps(payload), content_type='application/json')

    def make_reporter(self, id=1):
        return self.post('/api/reporters/', {'id': id, 'name': 'Asha', 'email': 'asha@example.com', 'team': 'backend'})

    def issue_payload(self, **overrides):
        payload = {
            'id': 1,
            'title': 'Login button not working on mobile',
            'description': 'Users on iOS 17 cannot tap the login button',
            'status': 'open',
            'priority': 'critical',
            'reporter_id': 1,
        }
        payload.update(overrides)
        return payload

    # reporters
    def test_reporter_crud(self):
        self.assertEqual(self.make_reporter().status_code, 201)
        self.assertEqual(self.make_reporter().status_code, 409)
        self.assertEqual(len(self.client.get('/api/reporters/').json()), 1)
        self.assertEqual(self.client.get('/api/reporters/?id=1').json()['name'], 'Asha')
        self.assertEqual(self.client.get('/api/reporters/?id=99').json(), {'error': 'Reporter not found'})
        self.assertEqual(self.client.get('/api/reporters/?id=abc').status_code, 400)

    def test_reporter_invalid_email(self):
        res = self.post('/api/reporters/', {'id': 1, 'name': 'A', 'email': 'nope', 'team': 'x'})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {'error': 'Invalid email'})

    # issues
    def test_create_critical_issue_matches_sample(self):
        self.make_reporter()
        res = self.post('/api/issues/', self.issue_payload())
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['message'], '[URGENT] Login button not working on mobile — needs immediate attention')
        self.assertEqual(body['reporter_id'], 1)

    def test_subclass_messages(self):
        self.make_reporter()
        low = self.post('/api/issues/', self.issue_payload(id=2, priority='low')).json()
        med = self.post('/api/issues/', self.issue_payload(id=3, priority='medium')).json()
        self.assertIn('low priority, handle when free', low['message'])
        self.assertEqual(med['message'], 'Login button not working on mobile [medium]')

    def test_issue_errors(self):
        self.make_reporter()
        res = self.post('/api/issues/', self.issue_payload(title=''))
        self.assertEqual((res.status_code, res.json()), (400, {'error': 'Title cannot be empty'}))
        self.assertEqual(self.post('/api/issues/', self.issue_payload(reporter_id=42)).status_code, 400)
        self.assertEqual(self.client.post('/api/issues/', 'not json', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.get('/api/issues/?id=7').json(), {'error': 'Issue not found'})

    def test_filter_by_status(self):
        self.make_reporter()
        self.post('/api/issues/', self.issue_payload(id=1, status='open'))
        self.post('/api/issues/', self.issue_payload(id=2, status='closed'))
        self.assertEqual([i['id'] for i in self.client.get('/api/issues/?status=open').json()], [1])
        self.assertEqual(len(self.client.get('/api/issues/').json()), 2)
        self.assertEqual(self.client.get('/api/issues/?id=2').json()['status'], 'closed')
        self.assertEqual(self.client.get('/api/issues/?status=bogus').status_code, 400)
