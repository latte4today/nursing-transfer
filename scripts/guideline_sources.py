"""Public admissions pages with year-independent addresses."""

BOARDS = {
    '가천대': ('https://admission.gachon.ac.kr/admission/html/transfer/notice.asp',),
    '경남정보대': ('https://www.kit.ac.kr/iphak/transfer',),
    '광주보건대': ('https://ipsi.ghu.ac.kr/TransferToAnotherSchool',),
    '동아대': ('https://ent.donga.ac.kr/admission/html/transfer/notice.asp',),
    '제주대': ('https://ibsi.jejunu.ac.kr/10000048?mode=list',),
    '전남대': ('https://admission.jnu.ac.kr/WebApp/web/HOM/COM/Board/board.aspx?boardID=393&cate=1569',),
    '대구대': ('https://ipsi.daegu.ac.kr/kor/article/ATCL4?pageIndex=1',),
    '고려대': ('https://oku.korea.ac.kr/oku/index.do',),
    '삼육대': ('https://ipsi.syu.ac.kr/2016_syu/main/main.asp',),
    '성신여대': ('https://ipsi.sungshin.ac.kr/main/',),
    '연세대(미래)': ('https://admission.yonsei.ac.kr/mirae/admission/html/transfer/notice.asp',),
    '한양대': ('https://go.hanyang.ac.kr/web/notice/notice_list.do?m_type=PYEONIP',),
    '단국대(천안)': ('https://ipsi.dankook.ac.kr/jukjeon/notice/list.html?bbsid=juk_info&ctg_cd=05&mode=list&page=1',),
    '가톨릭관동대': ('https://www.cku.ac.kr/iphak/index.do',),
    '대구가톨릭대': ('https://ibsi.cu.ac.kr/kor/bbs/BBSMSTR_000000000072/lst.do',
                'https://ibsi.cu.ac.kr/kor/bbs/BBSMSTR_000000000090/lst.do'),
    '경상국립대': ('https://new.gnu.ac.kr/new/na/ntt/selectNttList.do?bbsId=1953&mi=4966',),
    '국립군산대': ('https://www.kunsan.ac.kr/index.kunsan?menuCd=DOM_000001214005000000',),
    '경북대': ('https://ipsi1.knu.ac.kr/notice/?r=GCgVAF0VXCI4KGImIDQ',),
    '울산대': ('https://iphak.ulsan.ac.kr/main/25',),
}

GUIDE_PAGES = {
    '제주대': ('https://ibsi.jejunu.ac.kr/10000022',),
    '거제대': ('https://enter.koje.ac.kr/enter/content/6',),
    '대구대': ('https://ipsi.daegu.ac.kr/kor/27/pdfViewer/CAT075',),
    '가천대': ('https://admission.gachon.ac.kr/admission/html/transfer/guide.asp',
             'https://admission.gachon.ac.kr/admission/html/transfer/guide2.asp'),
    '광주대': ('https://iphak.gwangju.ac.kr/index?d=transfer01',),
    '연세대': ('https://admission.yonsei.ac.kr/seoul/admission/html/transfer/guide.asp',),
    '연세대(미래)': ('https://admission.yonsei.ac.kr/mirae/admission/html/transfer/guide.asp',),
    '이화여대': ('https://admission.ewha.ac.kr/admission/html/transfer/guide.asp',),
    '울산대': ('https://iphak.ulsan.ac.kr/main/18',),
    '한양대': ('https://go.hanyang.ac.kr/web/mojib/mojib.do?m_type=PYEONIP',),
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


def guide_urls(school):
    urls = [*GUIDE_PAGES.get(school['id'], ()), school.get('guideUrl')]
    return tuple(dict.fromkeys(url for url in urls if url))
