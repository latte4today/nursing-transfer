"""Public admissions pages with year-independent addresses."""

BOARDS = {
    '고려대': ('https://oku.korea.ac.kr/oku/index.do',),
    '삼육대': ('https://ipsi.syu.ac.kr/2016_syu/main/main.asp',),
    '성신여대': ('https://ipsi.sungshin.ac.kr/main/',),
    '연세대(미래)': ('https://admission.yonsei.ac.kr/mirae/admission/html/transfer/notice.asp',),
    '한양대': ('https://go.hanyang.ac.kr/web/notice/notice_list.do?m_type=PYEONIP',),
    '단국대(천안)': ('https://ipsi.dankook.ac.kr/jukjeon/notice/list.html?bbsid=juk_info&ctg_cd=05&mode=list&page=1',),
}

# Only publish a numerical value automatically where the campus and PDF identity can be checked.
QUOTA_DOCUMENTS = {
    '삼육대': ('삼육대학교', ''),
    '연세대': ('연세대학교', '서울캠퍼스'),
    '연세대(미래)': ('연세대학교', '미래캠퍼스'),
    '이화여대': ('이화여자대학교', ''),
}


def board_urls(school):
    urls = [*BOARDS.get(school['id'], ()), school.get('noticeUrl')]
    return tuple(dict.fromkeys(url for url in urls if url))
