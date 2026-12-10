"""Refresh published nursing quotas from explicitly supported official boards."""
import json
import re
import urllib.parse as up
from concurrent.futures import ThreadPoolExecutor

from guideline_sources import BOARDS, QUOTA_DOCUMENTS, board_urls, guide_urls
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


def refresh_catholic(data):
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


EXCLUDED = re.compile('외국인|재외국민|수시|정시|연계교육|반도체|군위탁|재직자|기본계획|시행계획|사전|예정|추가모집|지원자격변경')
GUIDE = re.compile(r'편입(?:학|생)?(?:\(일반[·/ㆍ]학사\))?(?:전형|모집)?모집요강')
PDF_LIMIT = 40 * 1024 * 1024


def compact(value):
    return re.sub(r'\s+', '', value or '')


def is_guide(title, year):
    normalized = compact(title)
    return year_of(title) == year and bool(GUIDE.search(normalized)) and not EXCLUDED.search(normalized)


def public_url(url, domain):
    return official(url, domain) and up.urlsplit(url).scheme == 'https'


def link_key(url):
    parts = up.urlsplit(url)
    params = up.parse_qsl(parts.query, keep_blank_values=True)
    return parts.netloc, parts.path, tuple(sorted((k, v) for k, v in params if k.lower() not in
        ('pageno', 'spage', 'npage', 'page', 's_page', 's_code', 's_data', 'userpwd', 'skey', 'keyword')))


def pdf_links(page, final, domain):
    possible, named = {}, {}
    host = up.urlsplit(final).hostname
    for anchor in page.select('a[href],a.kboard-button-download[onclick],iframe[src]'):
        href = anchor.get('href') or anchor.get('src', '')
        title = anchor.get_text(' ', strip=True)
        if host == 'ibsi.cu.ac.kr':
            match = re.fullmatch(r"javascript:fn_egov_downFile\('(FILE_[0-9]+)','([0-9]+)'\);?", href)
            if match:
                href = '/cmm/fms/FileDown.do?' + up.urlencode({'atchFileId':match[1], 'fileSn':match[2]})
        if host == 'admission.iccu.ac.kr':
            match = re.fullmatch(r"javascript:file_download\('([^']+)',\s*'[^']+'\);?", href)
            if match:
                href = match[1]
        if host == 'admission.cha.ac.kr' and not href:
            match = re.fullmatch(r"window.location.href='(/[^']+)'", anchor.get('onclick',''))
            if match and up.parse_qs(up.urlsplit(match[1]).query).get('action') == ['kboard_file_download']:
                href = match[1]
        url = up.urljoin(final, href)
        parts = up.urlsplit(url)
        daegu_attachment = parts.hostname == 'ipsi.daegu.ac.kr' and parts.path.startswith('/attach/') and '모집요강' in title
        if parts.path.endswith('/pdfjs-dist/web/viewer.html') and public_url(url, domain):
            files = up.parse_qs(parts.query).get('file', [])
            if len(files) == 1:
                url = up.urljoin(final, files[0])
        pdf_label = re.search(r'\.pdf(?:\s|\(|$)', title, re.I)
        if not href or not public_url(url, domain) or not (
                attachment_extension(url) == 'pdf' or daegu_attachment or
                (pdf_label and re.search(r'filedown|download', url, re.I))):
            continue
        label = compact(title + up.unquote_plus(url))
        if EXCLUDED.search(label) or re.search('서식|견본|샘플|작성예시|장학금|scholarship', label, re.I):
            continue
        possible[link_key(url)] = url
        if '모집요강' in label:
            named[link_key(url)] = url
    return list((named or possible).values())


def fetch_guide(url, domain, year):
    from bs4 import BeautifulSoup

    # Some published attachments use an extensionless download handler.
    download = attachment_extension(url) == 'pdf' or 'download' in url.lower()
    payload, final, content = get(url, PDF_LIMIT if download else 2 * 1024 * 1024)
    if not public_url(final, domain):
        raise ValueError('Unexpected guideline redirect')
    if payload.startswith(b'%PDF-'):
        return (payload, final) if guide_cover_matches(payload, year, final) else (None, None)
    if 'html' in content.lower():
        links = pdf_links(BeautifulSoup(payload, 'html.parser'), final, domain)
        matches = {}
        for link in links[:4]:
            try:
                pdf, source, _ = get(link, PDF_LIMIT)
                if public_url(source, domain) and pdf.startswith(b'%PDF-') and guide_cover_matches(pdf, year, source):
                    matches[pdf] = source
            except Exception as error:
                if len(links) == 1:
                    raise ValueError('Unable to retrieve guideline attachment') from error
        if len(matches) == 1:
            return next(iter(matches.items()))
    return None, None


def guide_cover_matches(pdf, year, source):
    import pymupdf

    with pymupdf.open(stream=pdf, filetype='pdf') as doc:
        cover = compact(' '.join(doc[index].get_text() for index in range(min(2, len(doc)))))
        if str(year) in cover and GUIDE.search(cover):
            return True
        if up.urlsplit(source).hostname == 'iphak.gwangju.ac.kr' and '편입생모집' in cover:
            return f'{year}학년도편입학' in compact(doc[-1].get_text())
    return False


def syu_seats(page):
    words = page.get_text('words')
    columns = [word for word in words if word[4] in ('일반편입', '일반편입학')]
    departments = [word for word in words if word[4] == '간호학과']
    if len(columns) != 1 or len(departments) != 1:
        return None
    column, department = columns[0], departments[0]
    if department[0] >= column[0] or department[1] <= column[3]:
        return None
    if not any(word[4] in ('학사편입', '학사편입학') and word[0] > column[2]
               and abs(word[1] - column[1]) < 3 for word in words):
        return None
    row = [word for word in words if abs(word[1] - department[1]) < 3]
    if not any(word[4] == '간호대학' and word[2] < department[0] for word in row):
        return None
    cells = [word[4] for word in row if word[0] >= column[0] and word[2] <= column[2]]
    return int(cells[0]) if len(cells) == 1 and re.fullmatch(r'[0-9]{1,3}', cells[0]) else None


def syu_schedule(pdf, year):
    import pymupdf
    from refresh_schedules import dated

    labels = {'원서접수':'원서접수', '서류제출기간':'서류 제출',
              '합격자발표':'합격자 발표', '최초합격자등록':'등록금 납부'}
    with pymupdf.open(stream=pdf, filetype='pdf') as doc:
        for index in range(1, min(len(doc), 24)):
            lines = [line.strip() for line in doc[index].get_text().splitlines() if line.strip()]
            if '전형일정' not in lines or not set(labels).issubset(map(compact, lines)):
                continue
            result = {}
            for label, name in labels.items():
                matches = [i for i, line in enumerate(lines[:-1]) if compact(line) == label]
                if len(matches) == 1:
                    raw = lines[matches[0]+1]
                    value = dated(raw, year, name != '합격자 발표')
                    if value and (' ~ ' in value or name == '합격자 발표'):
                        result[name] = value
            if len(result) == len(labels):
                submission_start = next(i for i, line in enumerate(lines) if compact(line) == '서류제출기간')
                submission_end = next((i for i, line in enumerate(lines) if i > submission_start
                                       and compact(line) == '목회자추천서입력기간'), None)
                instructions = []
                if submission_end is not None:
                    section = compact(' '.join(lines[submission_start:submission_end]))
                    visit = re.search(r'방문제출※입학처.+?까지', section)
                    post = re.search(r'등기우편제출※우체국.+?날짜도장까지인정', section)
                    if visit and post:
                        instructions = [{'stage':'지원자', 'method':'등기우편 또는 방문',
                                         'period':result['서류 제출'],
                                         'note':'우편은 마감일 소인까지 인정합니다. 방문은 오후 5시까지 입학처에 제출합니다.'
                                         if result['서류 제출'].endswith('17:00') else '등기우편은 마감일 소인까지 인정합니다.'}]
                return result, index + 1, instructions
    return {}, None, []


def pdf_quota(pdf, year, identity):
    import pymupdf

    university, campus = identity
    matches = []
    with pymupdf.open(stream=pdf, filetype='pdf') as document:
        cover = compact(''.join(document[index].get_text() for index in range(min(len(document), 2))))
        if (f'{year}학년도' not in cover or not GUIDE.search(cover)
                or university not in cover or campus not in cover):
            return None
        for index in range(1, min(28, len(document))):
            page = document[index]
            body = compact(page.get_text())
            if not re.search('모집인원|선발인원', body) or '간호' not in body:
                continue
            if university == '삼육대학교' and '모집학과(부)및모집인원' in body:
                if (seats := syu_seats(page)) is not None:
                    matches.append((seats, index + 1))
            for table in page.find_tables().tables:
                rows = table.extract()
                if not rows:
                    continue
                rows = [[compact(value) for value in row] for row in rows]
                labeled = any(any(re.fullmatch(r'모집(?:단위|학과)(?:\((?:학과|전공)\))?|학과(?:명)?|학부\(과\)', value)
                                  for value in row) for row in rows[:3])
                if labeled and (seats := quota_from_rows(rows)) is not None:
                    matches.append((seats, index + 1))
    if matches and len({seats for seats, _ in matches}) == 1:
        return matches[0]
    return None


def collect_generic(school, year, known_notice=None):
    from bs4 import BeautifulSoup

    domain = school.get('domain', '')
    discovered = {}
    opened = False
    supported = False
    errors = []
    for board in board_urls(school):
        if not public_url(board, domain):
            continue
        try:
            body, final, kind = get(board, 2 * 1024 * 1024)
            if not public_url(final, domain) or 'html' not in kind.lower():
                raise ValueError('Unexpected admissions board response')
            opened = True
            for title, url in notice_links(BeautifulSoup(body, 'html.parser'), final):
                if not public_url(url, domain) or link_key(url) == link_key(final):
                    continue
                title = re.split(r'\s+(?:작성일\s*:|조회수\s*:|등록일\s*:)', title, maxsplit=1)[0].strip()
                if re.search(r'편입\s*(?:학|생)?', title) and year_of(title):
                    supported = True
                cku_guide = school['id'] == '가톨릭관동대' and year_of(title) == year and '편입학모집안내' in compact(title)
                if len(title) <= 220 and (is_guide(title, year) or cku_guide):
                    key = link_key(url)
                    if key not in discovered or len(title) < len(discovered[key]['title']):
                        discovered[key] = {'title': title, 'url': url}
        except Exception as error:
            errors.append(type(error).__name__)
    items = sorted(discovered.values(), key=lambda item: not bool(re.search('정정|수정|변경', item['title'])))[:4]
    if not items and known_notice and public_url(known_notice.get('url', ''), domain):
        if is_guide(known_notice.get('title', ''), year):
            items.append({key: known_notice[key] for key in ('title','url')})
    for item in items:
        try:
            pdf, source = fetch_guide(item['url'], domain, year)
            if not pdf:
                continue
            params = up.parse_qs(up.urlsplit(source).query)
            if 'kboard-file-download-nonce' in params or 'nonce' in params:
                continue
            item['attachment'] = source
            if identity := QUOTA_DOCUMENTS.get(school['id']):
                quota = pdf_quota(pdf, year, identity)
                if quota is not None:
                    item['quota'] = quota
                    if school['id'] == '삼육대':
                        item['schedule'], item['schedulePage'], item['documentSubmissions'] = syu_schedule(pdf, year)
                        for instruction in item['documentSubmissions']:
                            instruction['source'] = f'{source}#page={item["schedulePage"]}'
        except Exception as error:
            errors.append(type(error).__name__)
    if not items or not any(item.get('attachment') for item in items):
        for url in guide_urls(school):
            if not public_url(url, domain):
                continue
            try:
                pdf, source = fetch_guide(url, domain, year)
                if not pdf:
                    continue
                item = {'title': f'{year}학년도 편입학 모집요강', 'url':url, 'attachment':source}
                params = up.parse_qs(up.urlsplit(source).query)
                if 'kboard-file-download-nonce' in params or 'nonce' in params:
                    item.pop('attachment')
                if items:
                    # A guide page may lag behind a newer correction on the board.
                    items[0]['reference'] = url
                    if not re.search('정정|수정|변경', items[0]['title']) and items[0]['url'] == url:
                        items[0].update(item)
                    break
                if (attachment := item.get('attachment')) and (identity := QUOTA_DOCUMENTS.get(school['id'])):
                    quota = pdf_quota(pdf, year, identity)
                    if quota is not None:
                        item['quota'] = quota
                if not supported:
                    item['boardPending'] = True
                return [item], '공식 모집요강 감지', errors
            except Exception as error:
                errors.append(type(error).__name__)
        if not items:
            state = '새 모집요강 미감지' if supported else ('공지 링크 미인식' if opened else '입학처 접속 실패')
            return [], state, errors
    # Some sites display a generic current-year link even before releasing the file.
    items = [item for item in items if item.get('attachment') or
             (up.urlsplit(item['url']).path != '/guide/recruit.htm' and school['id'] != '삼육대')]
    if not items:
        return [], '공식 문서 게시 확인 필요', errors
    return items, '공식 모집요강 감지', errors


def publish_guidelines(data, school, year, items, state):
    sid = school['id']
    monitor = data.setdefault('guidelineMonitor', {}).setdefault(str(year), {})
    latest = data.setdefault('officialGuidelines', {}).setdefault(str(year), {})
    current = school.setdefault('history', {}).get(str(year), {})
    is_verified = current.get('status') == '공식 확인'
    if not items:
        monitor[sid] = state
        if is_verified and current.get('officialListing') and sid not in latest:
            latest[sid] = {'title': f'{year}학년도 편입학 모집요강', 'url': current['officialListing'],
                           'status': '마지막 확인 자료'}
        return
    primary = items[0]
    documents = {item.get('attachment') for item in items}
    quota = primary.get('quota') if len(documents) == 1 else None
    current_source = current.get('source', '')
    same_document = primary.get('attachment') and (
        current_source.split('#', 1)[0] == primary['attachment'] or
        link_key(current_source) == link_key(primary['attachment']))
    if is_verified and current.get('automaticQuota') and primary.get('attachment') and not same_document:
        prior_documents = {link_key(row['previous']['source']) for row in school.get('revisions', [])
                           if row.get('year') == str(year) and row.get('previous', {}).get('source')}
        if link_key(primary['attachment']) in prior_documents:
            monitor[sid] = '이전 모집요강 재감지 · 최신 확인 필요'
            return
    state = '모집인원 확인' if is_verified and same_document else '모집인원 확인 필요'
    if quota is not None and (not is_verified or current.get('automaticQuota') or current['seats'] == quota[0]):
        state = '모집인원 확인'
        schedule_changed = primary.get('schedule') and primary['schedule'] != current.get('schedule')
        submission_changed = primary.get('documentSubmissions', []) != current.get('documentSubmissions', [])
        if not is_verified or (current.get('automaticQuota') and (not same_document or current['seats'] != quota[0]
                                                                  or schedule_changed or submission_changed)):
            seats, page = quota
            record = {'seats': seats, 'status': '공식 확인', 'source': f'{primary["attachment"]}#page={page}',
                      'officialListing': primary['url'], 'checked': NOW.date().isoformat(), 'automaticQuota': True,
                      'note': f'모집요강 PDF {page}쪽 간호학과 일반편입학 모집인원 {seats}명.',
                      'track': '정원 내 일반편입', 'sourcePage': page, 'sourceType': '대학 공식 모집요강 PDF',
                      'applicants': None, 'competition': None}
            if primary.get('schedule'):
                record.update(schedule=primary['schedule'],
                              scheduleSource=f'{primary["attachment"]}#page={primary["schedulePage"]}',
                              scheduleChecked=record['checked'])
            if primary.get('documentSubmissions'):
                record['documentSubmissions'] = primary['documentSubmissions']
            if is_verified:
                school.setdefault('revisions', []).append({'year': str(year), 'previous': current, 'current': record,
                                                           'replaced': NOW.isoformat(timespec='minutes')})
            school['history'][str(year)] = record
    previous = latest.get(sid, {})
    published = {key: primary[key] for key in ('title', 'url', 'attachment', 'reference') if key in primary}
    published['status'] = state
    if previous.get('url') == primary['url'] and not primary.get('attachment') and previous.get('attachment'):
        published['attachment'] = previous['attachment']
    latest[sid] = published
    monitor[sid] = '공식 요강 확인 · 공지 재점검' if primary.get('boardPending') else state


def refresh(data):
    year = max(data['year'], NOW.year + (NOW.month >= 7))
    data['year'] = year
    known = data.get('nationalCoverage', {}).get(str(year), {})
    schools = [s for s in data['schools'] if not s.get('archived') and s['id'] != CATHOLIC
               and (board_urls(s) or guide_urls(s) or known.get(s['id'], {}).get('notice'))]
    for school in schools:
        if school['id'] in BOARDS:
            school['noticeUrl'] = BOARDS[school['id']][0]
    try:
        refresh_catholic(data)
        catholic = next((s for s in data['schools'] if s['id'] == CATHOLIC), None)
        current = (catholic or {}).get('history', {}).get(str(year), {})
        if current.get('officialListing'):
            data.setdefault('officialGuidelines', {}).setdefault(str(year), {})[CATHOLIC] = {
                'url': current['officialListing'], 'attachment': current['source'].split('#', 1)[0],
                'title': f'{year}학년도 편입학 모집요강', 'status': data['guidelineMonitor'][str(year)][CATHOLIC],
            }
    except Exception as error:
        data.setdefault('guidelineMonitor', {}).setdefault(str(year), {})[CATHOLIC] = '공식 사이트 점검 실패'
        print(f'{CATHOLIC}: {type(error).__name__}')
    with ThreadPoolExecutor(max_workers=6) as pool:
        scans = pool.map(lambda school: collect_generic(school, year, known.get(school['id'], {}).get('notice')), schools)
        for school, (items, state, errors) in zip(schools, scans):
            publish_guidelines(data, school, year, items, state)
            if errors:
                print(f'{school["id"]}: {", ".join(errors)}')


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
