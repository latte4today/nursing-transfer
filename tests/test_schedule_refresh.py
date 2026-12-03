import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import refresh_schedules as refresh


class SchedulePublicationTest(unittest.TestCase):
    school = '호남대'
    year = '2027'
    url = 'https://enter.honam.ac.kr/notice/confirmed-correction'
    old_schedule = {
        '원서접수': '2026-12-24 ~ 2027-01-04 18:00',
        '서류 제출': '2027-01-07 18:00 도착 마감',
    }

    def refresh_fixture(self, payload):
        prior = {'schedule':self.old_schedule,'source':'https://enter.honam.ac.kr/transSchedule',
                 'checked':'2026-12-03T23:14+09:00','notes':{}}
        review = {
            'year':int(self.year), 'schools':[{'id':self.school,'history':{self.year:{'seats':8}}}],
            'automaticSchedules':{self.year:{self.school:prior}},
            'candidates':[{'school':self.school,'year':int(self.year),'title':'2027학년도 편입학 모집요강 정정',
                           'url':self.url,'official':True}]
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'catalog.json'
            path.write_text(json.dumps(review),encoding='utf-8')
            write = lambda data: path.write_text(json.dumps(data),encoding='utf-8')
            with patch.object(refresh,'DATA',Path(folder)), patch.object(refresh,'SOURCES',{self.school:('honam.ac.kr',prior['source'])}), \
                patch.object(refresh,'get',return_value=(payload,self.url,'text/html')), patch.object(refresh,'write',side_effect=write), \
                contextlib.redirect_stdout(io.StringIO()):
                try:
                    refresh.main()
                except SystemExit:
                    pass
            output=json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(output['schools'][0]['history'][self.year]['seats'],8)
        return prior,output

    def test_confirmed_correction_changes_schedule_and_keeps_previous_record(self):
        html = '''<h1>2027학년도 편입학 전형일정</h1><table>
        <tr><th>원서접수</th><td>2026.12.24.(목) ~ 2027.01.05.(화) 18:00</td></tr>
        <tr><th>서류제출</th><td>2027.01.07.(목) 18:00까지 도착분</td></tr>
        <tr><th>면접전형</th><td>2027.01.13.(수) 14:00~20:00(대면 면접) 간호학과</td></tr>
        <tr><th>합격자발표</th><td>2027.01.20.(수) 17:00</td></tr></table>'''
        prior,output=self.refresh_fixture(html)
        replacement=output['automaticSchedules'][self.year][self.school]
        self.assertEqual(replacement['schedule']['원서접수'],'2026-12-24 ~ 2027-01-05 18:00')
        self.assertEqual(output['scheduleRevisions'][self.year][self.school][0]['previous'],prior)
        self.assertEqual(output['scheduleMonitor'][self.year][self.school],'공식 일정 확인')

    def test_incomplete_correction_retains_last_verified_values(self):
        prior,output=self.refresh_fixture('<h1>2027학년도 편입학 전형일정</h1><p>별도 첨부 안내</p>')
        self.assertEqual(output['automaticSchedules'][self.year][self.school],prior)
        self.assertEqual(output['scheduleMonitor'][self.year][self.school],'정정 공지 확인 필요')
        self.assertNotIn('scheduleRevisions',output)
