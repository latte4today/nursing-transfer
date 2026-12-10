import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_coverage as coverage


class CoverageTests(unittest.TestCase):
    def test_inaccessible_notice_is_not_promoted_to_verified_publication(self):
        board = 'https://example.ac.kr/transfer'
        post = board + '/1'
        school = {'id':'대학', 'domain':'example.ac.kr', 'noticeUrl':board}
        head = type('Page', (), {'title': None})()
        def page(url, domain):
            if url == post:
                raise ValueError('blocked')
            return head, board
        with patch.object(coverage, 'public_page', side_effect=page), \
             patch.object(coverage, 'notice_links', return_value=[('2027학년도 편입학 모집요강', post)]):
            record = coverage.walk(school, 2027, False)
        self.assertEqual(record['state'], '공지 링크 발견 · 공식 원문 재확인 필요')
        self.assertEqual(record['candidateNotice']['url'], post)
        self.assertNotIn('notice', record)

    def test_overdue_schools_are_selected_independently_of_detail_collection(self):
        year = str(coverage.current_year({'year': 2027}))
        fresh = (coverage.NOW - timedelta(hours=1)).isoformat()
        oldest = (coverage.NOW - timedelta(hours=20)).isoformat()
        data = {
            'year': int(year),
            'schools': [{'id': 'fresh'}, {'id': 'oldest'}, {'id': 'missing'}, {'id': 'active without board'},
                        {'id': 'archived', 'archived': True}],
            'nationalCoverage': {year: {'fresh': {'attempted': fresh}, 'oldest': {'attempted': oldest},
                                        'active without board': {'attempted': oldest}}},
            'crawl': {'checked': coverage.NOW.isoformat()},
        }
        self.assertEqual([school['id'] for school in coverage.due_schools(data, 12)],
                         ['missing', 'active without board', 'oldest'])

    def test_old_transfer_posts_do_not_imply_no_recruitment(self):
        board = 'https://example.ac.kr/transfer'
        school = {'id': '대학', 'domain': 'example.ac.kr', 'noticeUrl': board}
        head = type('Page', (), {'title': None})()
        posts = [('2026학년도 편입학 모집요강', board + '/last-year')]
        with patch.object(coverage, 'public_page', return_value=(head, board)), \
             patch.object(coverage, 'notice_links', return_value=posts):
            record = coverage.walk(school, 2027, False)
        self.assertEqual(record['state'], '편입 공지 확인 · 새 요강 미감지')
        self.assertNotIn('notice', record)
        self.assertNotIn('seats', record)

    def test_shared_school_domain_does_not_duplicate_campus_notice(self):
        homepage = 'https://example.ac.kr/'
        school = {'id': '다른 캠퍼스', 'domain': 'example.ac.kr', 'universityHomepage': homepage}
        head = type('Page', (), {'title': None})()
        posts = [('2027학년도 편입학 모집요강', homepage + 'main-campus/notice')]
        with patch.object(coverage, 'public_page', return_value=(head, homepage)), \
             patch.object(coverage, 'notice_links', return_value=posts):
            record = coverage.walk(school, 2027, True)
        self.assertNotIn('notice', record)
        self.assertEqual(record['state'], '대학 사이트 확인 · 입학처 경로 재탐색')

    def test_initial_snapshot_does_not_overwrite_more_recent_check(self):
        year = str(coverage.current_year({'year': 2027}))
        old = {'attempted': '2026-12-10T01:27+09:00', 'state': '처음 점검'}
        latest = {'attempted': '2026-12-10T17:01+09:00', 'state': '재점검'}
        data = {'year': int(year), 'schools': [{'id': '대학'}], 'nationalCoverage': {year: {'대학': latest}}}
        with tempfile.TemporaryDirectory() as tmp:
            seed = Path(tmp) / 'seed.json'
            seed.write_text(json.dumps({year: {'대학': old}}), encoding='utf-8')
            with patch.object(coverage, 'SEED', seed):
                coverage.apply_coverage(data)
        self.assertEqual(data['nationalCoverage'][year]['대학'], latest)
