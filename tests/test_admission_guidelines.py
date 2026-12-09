import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import refresh_guidelines as guidelines
from update import attachment_extension, notice_links


class Tag(dict):
    def __init__(self, text='', **attributes):
        super().__init__(attributes)
        self.stripped_strings = [text]


class GuidelineTests(unittest.TestCase):
    def test_catholic_board_links_only_public_posts(self):
        fields = {'categoryid': Tag(value='4'), 'pageNo': Tag(value='1')}
        anchors = [
            Tag('2027학년도 편입학 모집요강', href='javascript:', onclick="pop_pass_open('39115','N');"),
            Tag('2027학년도 편입학 문의', href='javascript:', onclick="pop_pass_open('39116','Y');"),
        ]
        form = SimpleNamespace(select_one=lambda selector: fields[selector.split('"')[1]])
        soup = SimpleNamespace(select=lambda _: anchors, select_one=lambda _: form)
        public, private = list(notice_links(soup, guidelines.BOARD))
        query = parse_qs(urlsplit(public[1]).query)
        self.assertEqual(urlsplit(public[1]).path, '/detail.do')
        self.assertEqual(query['board_seq'], ['39115'])
        self.assertEqual(query['categoryid'], ['4'])
        self.assertEqual(private[1], 'javascript:')

    def test_download_formats_with_query_parameters(self):
        self.assertEqual(attachment_extension('https://example.com/file/download.do?sfn=1.PDF&ofn=a.pdf&mode=download'), 'pdf')
        self.assertEqual(attachment_extension('https://example.com/file/results.XLSX?v=1'), 'xlsx')
        self.assertIsNone(attachment_extension('https://example.com/view?next=other.pdf'))

    def test_failed_correction_keeps_confirmed_quota(self):
        year = guidelines.NOW.year + (guidelines.NOW.month >= 7)
        previous = {'status': '공식 확인', 'seats': 4}
        history = {str(year): previous}
        data = {'year': year, 'schools': [{'id': guidelines.CATHOLIC, 'history': history}]}
        with patch.object(guidelines, 'catholic_notice', return_value=('편입학 모집요강 정정', 'https://ipsi.catholic.ac.kr/detail.do?board_seq=9')), \
             patch.object(guidelines, 'catholic_record', return_value=None):
            guidelines.refresh(data)
        self.assertEqual(history[str(year)], previous)
        self.assertEqual(data['guidelineMonitor'][str(year)][guidelines.CATHOLIC], '공식 모집요강 확인 필요')

    def test_new_official_notice_is_visible_before_table_is_verified(self):
        school = {'id': '학교', 'history': {}}
        data = {}
        item = {'title': '2027학년도 편입학 모집요강', 'url': 'https://example.ac.kr/notice/1'}
        guidelines.publish_guidelines(data, school, 2027, [item], '공식 모집요강 감지')
        self.assertEqual(data['officialGuidelines']['2027']['학교']['url'], item['url'])
        self.assertEqual(data['officialGuidelines']['2027']['학교']['status'], '모집인원 확인 필요')
        self.assertEqual(school['history'], {})
        item.update(attachment='https://example.ac.kr/guide.pdf', quota=(6, 11))
        guidelines.publish_guidelines(data, school, 2027, [item], '공식 모집요강 감지')
        self.assertEqual(school['history']['2027']['seats'], 6)
        self.assertTrue(school['history']['2027']['automaticQuota'])

    def test_conflicting_document_keeps_previous_verified_record(self):
        school = {'id': '학교', 'history': {'2027': {'seats': 5, 'status': '공식 확인',
                                                    'source': 'https://example.ac.kr/previous.pdf'}}}
        data = {}
        item = {'title': '2027학년도 편입학 모집요강 수정', 'url': 'https://example.ac.kr/notice/2',
                'attachment': 'https://example.ac.kr/corrected.pdf', 'quota': (6, 11)}
        guidelines.publish_guidelines(data, school, 2027, [item], '공식 모집요강 감지')
        self.assertEqual(school['history']['2027']['seats'], 5)
        self.assertEqual(data['officialGuidelines']['2027']['학교']['status'], '모집인원 확인 필요')

    def test_existing_automatic_quota_can_gain_verified_submission_method(self):
        attachment = 'https://example.ac.kr/guide.pdf'
        school = {'id': '학교', 'history': {'2027': {'seats': 6, 'status': '공식 확인',
                                                    'automaticQuota': True, 'source': attachment+'#page=11'}}}
        instructions = [{'stage': '지원자', 'method': '등기우편 또는 방문', 'source': attachment+'#page=12'}]
        item = {'title': '2027학년도 편입학 모집요강', 'url': 'https://example.ac.kr/notice/1',
                'attachment': attachment, 'quota': (6, 11), 'documentSubmissions': instructions}
        guidelines.publish_guidelines({}, school, 2027, [item], '공식 모집요강 감지')
        self.assertEqual(school['history']['2027']['documentSubmissions'], instructions)

    def test_excludes_earlier_year_and_special_programs(self):
        self.assertTrue(guidelines.is_guide('2027학년도 편입학 전형 모집요강(정정)', 2027))
        self.assertFalse(guidelines.is_guide('2026학년도 편입학 모집요강', 2027))
        self.assertFalse(guidelines.is_guide('2027학년도 연계교육과정 편입학 모집요강', 2027))
