"""Public admissions pages with year-independent addresses."""

BOARDS = {
    '수원대': ('https://ipsi.suwon.ac.kr/board/notice?cate=%ED%8E%B8%EC%9E%85%ED%95%99&nPage=1',),
    '충북대': ('https://ipsi.chungbuk.ac.kr/kor/bbs/BBSMSTR_000000000021/lst.do',),
    '인하대': ('https://admission.inha.ac.kr/cms/FR_CON/index.do?MENU_ID=210',),
    '상명대(천안)': ('https://admission.smu.ac.kr/_cheonan/board/bbs.html?bbsid=chunan_notice&ctg_cd=pyunip&mode=list',),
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
    '충남대': ('https://ipsi.cnu.ac.kr/html/uadm/sub03/sub03_0303.html',),
    '충북대': ('https://ipsi.chungbuk.ac.kr/kor/transfer/doctrine/view.do',),
    '인하대': ('https://admission.inha.ac.kr/cms/FR_CON/index.do?MENU_ID=620',),
    '상지대': ('https://www.sangji.ac.kr/go/sub03_01.do',),
    '목포가톨릭대': ('https://www.mcu.ac.kr/ipsi/bb/bbBoard.php?boardID=IPSI_PYUNIPMOZIP&pageID=ipsi0301000000',),
    '한림대': ('https://admission.hallym.ac.kr/admission/6051/subview.do',),
    '호서대': ('https://ipsi.hoseo.ac.kr/submenu.do?menuurl=hB8GYKGYSI7BBlNJFDXa%2BQ%3D%3D',),
    '남부대': ('https://ipsi.nambu.ac.kr/content/view.do?menuCd=ipsi003003',),
    '동아대': ('https://ent.donga.ac.kr/admission/html/transfer/guide.asp',),
    '공주대': ('https://ipsi.kongju.ac.kr/kor/59/pdfViewer/CAT077',),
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
    '남부대': ('남부대학교', ''),
    '한양대': ('한양대학교', ''),
    '동아대': ('동아대학교', ''),
    '공주대': ('국립공주대학교', ''),
    '광주여대': ('광주여자대학교', ''),
}

# The schools explicitly defer their final general-transfer headcounts.
DEFERRED_QUOTAS = {
    ('삼육보건대', 2027): 'https://exam.shu.ac.kr/cms/CmnCommonCon/mainLink.do?GBN=BA&TEMP_CODE=IPSI_A&BASE_SITE_NO=4&CONFIG_CD=C1461&CONFIG_SEQ=4&SUB_SEQ=1&SITE_NO=4&BOARD_SEQ=1&BBS_SEQ=36330',
    ('동남보건대', 2027): 'https://ipsi.dongnam.ac.kr/sites/ipsi/files/2027%ED%95%99%EB%85%84%EB%8F%84%20%EC%A0%84%EA%B8%B0%ED%8E%B8%EC%9E%85%ED%95%99%20%EB%AA%A8%EC%A7%91%EC%9A%94%EA%B0%95.pdf#page=4',
}
PLANNED_GUIDELINES = {
    ('성신여대', 2027): 'https://ipsi.sungshin.ac.kr/guide/dataroom.htm?bbsid=notice&bltn_seq=36820&ctg_cd=all&mode=view&page=1',
    ('국립순천대', 2027): 'https://ama.scnu.ac.kr/iphak/na/ntt/selectNttInfo.do?nttSn=281325349',
}


def board_urls(school):
    urls = [*BOARDS.get(school['id'], ()), school.get('noticeUrl')]
    return tuple(dict.fromkeys(url for url in urls if url))


def guide_urls(school):
    urls = [*GUIDE_PAGES.get(school['id'], ()), school.get('guideUrl')]
    return tuple(dict.fromkeys(url for url in urls if url))
