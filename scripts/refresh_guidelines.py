"""Refresh published nursing quotas from explicitly supported official boards."""
import json
import re
import urllib.parse as up

from update import DATA, NOW, attachment_extension, get, notice_links, official, quota_from_rows, write, year_of

CATHOLIC = '가톨릭대'
BOARD = 'https://ipsi.catholic.ac.kr/submenu.do?menuurl=shTyaGgSAy79vI5n2yB%2FhA%3D%3D'
DOMAIN = 'ipsi.catholic.ac.kr'


def catholic_quota(pdf, year):
    import pymupdf

    def compact(value):
        return re.sub(r'\s+', '', value or '')

    with pymupdf.open(stream=pdf, filetype='pdf') as document:
        cover = compact(document[0].get_text())
        if f'{year}학년도' not in cover or '가톨릭대학교편입학모집요강' not in cover:
            return None
        matches = []
        for index in range(1, min(12, len(document))):
            page = document[index]
            if '전형별모집인원' not in compact(page.get_text()) or '간호학과' not in compact(page.get_text()):
                continue
            for table in page.find_tables().tables:
                rows = table.extract()
                if not rows or [compact(value) for value in rows[0][:3]] != ['교정', '모집단위', '']:
                    continue
                nursing = [row for row in rows[1:] if compact(row[1]) == '간호학과']
                if len(nursing) != 1 or compact(nursing[0][0]) != '성의':
                    continue
                seats = quota_from_rows(rows)
                if seats is not None:
                    matches.append((seats, index + 1))
        return matches[0] if len(matches) == 1 else None


def public_page(url):
    from bs4 import BeautifulSoup

    body, final, kind = get(url, 2 * 1024 * 1024)
    if not official(final, DOMAIN) or not final.startswith('https://') or 'html' not in kind.lower():
        raise ValueError('Unexpected admission page response')
    return BeautifulSoup(body, 'html.parser'), final


def catholic_notice(year):
    page, base = public_page(BOARD)
    eligible = []
    for title, url in notice_links(page, base):
        parts = up.urlsplit(url)
        number = up.parse_qs(parts.query).get('board_seq', [''])[0]
        normalized = re.sub(r'\s+', '', title)
        if (parts.hostname == DOMAIN and parts.scheme == 'https' and parts.path == '/detail.do'
                and number.isdigit() and year_of(title) == year and '편입학모집요강' in normalized
                and not re.search('사전|예정|계획|추가모집|수시|정시', normalized)):
            eligible.append((int(number), title, url))
    return max(eligible)[1:] if eligible else None


def catholic_record(url, year):
    page, final = public_page(url)
    links = {up.urljoin(final, anchor['href']) for anchor in page.select('a[href]')}
    attachments = [link for link in links if up.urlsplit(link).hostname == DOMAIN
                   and up.urlsplit(link).path == '/file/download.do'
                   and attachment_extension(link) == 'pdf'
                   and '편입학' in up.unquote_plus(link) and '모집요강' in up.unquote_plus(link)]
    if len(attachments) != 1:
        return None
    pdf, source, _ = get(attachments[0])
    if not official(source, DOMAIN) or not source.startswith('https://') or not pdf.startswith(b'%PDF-'):
        return None
    quota = catholic_quota(pdf, year)
    if quota is None:
        return None
    seats, page_number = quota
    return {
        'seats': seats, 'status': '공식 확인', 'source': f'{source}#page={page_number}',
        'checked': NOW.date().isoformat(), 'applicants': None, 'competition': None,
        'note': f'공식 모집요강 PDF {page_number}쪽 전형별 모집인원 표의 성의교정 간호학과 일반편입학 {seats}명.',
        'track': '정원 내 일반편입', 'schoolName': '가톨릭대학교', 'campus': '성의교정',
        'sourceType': '대학 공식 모집요강 PDF', 'sourcePage': page_number,
        'sourceSection': '전형별 모집인원', 'officialListing': url, 'automaticQuota': True,
    }


def refresh(data):
    year = max(data['year'], NOW.year + (NOW.month >= 7))
    school = next(school for school in data['schools'] if school['id'] == CATHOLIC)
    school['noticeUrl'] = BOARD
    current = school['history'].get(str(year))
    status = data.setdefault('guidelineMonitor', {}).setdefault(str(year), {})
    notice = catholic_notice(year)
    if not notice:
        status[CATHOLIC] = '공식 모집요강 미감지'
        return
    title, url = notice
    candidates = data.setdefault('candidates', [])
    if not any(candidate['school'] == CATHOLIC and candidate['url'] == url for candidate in candidates):
        candidates.insert(0, {'school': CATHOLIC, 'title': title, 'url': url, 'year': year,
                              'checked': NOW.strftime('%Y-%m-%d %H:%M KST'), 'kind': '공식 공지', 'official': True})
    record = catholic_record(url, year)
    if record is None:
        status[CATHOLIC] = '공식 모집요강 확인 필요'
        return
    if current and current['status'] == '공식 확인':
        if not current.get('automaticQuota'):
            status[CATHOLIC] = ('공식 모집요강 확인' if current['seats'] == record['seats']
                                and current.get('officialListing') == url else '정정 여부 확인 필요')
            return
        previous = up.parse_qs(up.urlsplit(current['officialListing']).query)['board_seq'][0]
        latest = up.parse_qs(up.urlsplit(url).query)['board_seq'][0]
        if int(latest) < int(previous):
            status[CATHOLIC] = '직전 모집요강 재확인 필요'
            return
        if all(current.get(key) == record[key] for key in ('officialListing', 'source', 'seats')):
            status[CATHOLIC] = '공식 모집요강 확인'
            return
        school.setdefault('revisions', []).append({'year': str(year), 'previous': current, 'current': record,
                                                   'replaced': NOW.isoformat(timespec='minutes')})
    school['history'][str(year)] = record
    status[CATHOLIC] = '공식 모집요강 확인'


def main():
    data = json.loads((DATA / 'catalog.json').read_text(encoding='utf-8'))
    try:
        refresh(data)
    except Exception:
        year = max(data['year'], NOW.year + (NOW.month >= 7))
        data.setdefault('guidelineMonitor', {}).setdefault(str(year), {})[CATHOLIC] = '공식 사이트 점검 실패'
        raise
    finally:
        write(data)
    print(json.dumps(data['guidelineMonitor'], ensure_ascii=False))


if __name__ == '__main__':
    main()
