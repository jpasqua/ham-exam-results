import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import app as web
import stats_store


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.env = patch.dict(os.environ, {'HAM_RESULTS_STATS_DIR': self.directory.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = web.app.test_client()

    def post(self, query='', filename='result.pdf'):
        return self.client.post('/' + query, data={'pdf_file': (io.BytesIO(b'pdf'), filename)})

    def test_success_aggregates_only_team_class_and_outcome(self):
        results = [
            {'exam_type': 'Technician', 'score': {'status': 'Passed', 'correct': 34}},
            {'exam_type': 'General', 'score': {'status': 'Failed'}},
            {'exam_type': 'Unknown', 'score': None},
        ]
        with patch.object(web.processor, 'parse_exam_pdf', return_value=('Private Name', results)):
            with patch.object(web, 'render_template', return_value='report'):
                self.post('?brand=surf')
                self.post('?team=unknown')
        path = next(Path(self.directory.name).glob('daily-*.json'))
        contents = path.read_text()
        data = json.loads(contents)
        self.assertEqual(data['SURF'], {'reports': 1, 'exams': {'Technician|Passed': 1, 'General|Failed': 1}})
        self.assertEqual(data['KR4ML']['reports'], 1)
        self.assertNotIn('Private Name', contents)
        self.assertNotIn('34', contents)
        self.assertNotIn('Unknown', contents)

    def test_failed_uploads_and_logging_failure(self):
        self.post(filename='result.txt')
        with patch.object(web.processor, 'parse_exam_pdf', return_value=(None, [])):
            self.post()
        self.assertEqual(stats_store.snapshot(self.directory.name), ({}, {}))
        with patch.object(web.processor, 'parse_exam_pdf', return_value=('Name', [{'exam_type': 'Technician', 'score': None}])), \
             patch.object(web, 'render_template', return_value='report'), \
             patch.object(stats_store, 'append', side_effect=OSError('unavailable')):
            self.assertEqual(self.post().data, b'report')

    def test_dashboard_period_and_bad_records(self):
        now = datetime.now(timezone.utc)
        stats_store.append(self.directory.name, 'SURF', [('Technician', 'Passed')], now)
        stats_store.append(self.directory.name, 'KR4ML', [('General', 'Failed')], now - timedelta(days=30))
        path = Path(self.directory.name) / 'requests-2020-01.jsonl'
        path.write_text('bad json\n' + json.dumps({'v': 1, 'at': '2020-01-01T00:00:00+00:00', 'team': 'OLD'}) + '\n')
        all_page = self.client.get('/?view=stats').get_data(as_text=True)
        recent = self.client.get('/?view=stats&period=30').get_data(as_text=True)
        self.assertIn('KR4ML</td>', all_page)
        self.assertNotIn('KR4ML</td>', recent)
        self.assertIn('SURF</td>', recent)
        self.assertIn('Technician</td><td>1</td><td>0</td>', recent)
        self.assertIn('General</td><td>0</td><td>1</td>', all_page)
        self.assertNotIn('General</td><td>0</td><td>1</td>', recent)
        self.assertIn('OLD</td>', all_page)
        self.assertEqual(self.client.get('/?view=stats&period=bad').status_code, 400)


if __name__ == '__main__':
    unittest.main()
