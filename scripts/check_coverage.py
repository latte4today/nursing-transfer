"""Check public admissions routes and retain an outcome for each campus."""
import argparse
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from time import monotonic
from urllib.parse import urldefrag, urlsplit

from guideline_sources import DEFERRED_QUOTAS, PLANNED_GUIDELINES, board_urls, guide_urls
from refresh_guidelines import is_guide, public_url
from update import DATA, NOW, ROOT, apply_school_directory, attachment_extension, fetch_bytes, notice_links, write, year_of

SEED = ROOT / 'scripts' / 'coverage_seed.json'
ADMISSION = re.compile(r'^(?:대학)?입학(?:처|안내|정보|홈페이지|종합정보|지원센터)(?:바로가기)?$')
TRANSFER = re.compile(r'^편입(?:학|생)?(?:모집|안내|학안내|공지사항|모집요강)?$')
EXCLUDED = re.compile(r'외국인|군위탁|전공심화|연계과정|재외국민|시간제|입학상담|질문|문의')


def public_page(url, domain):
    import requests
    from bs4 import BeautifulSoup

    body, final, content_type = fetch_bytes(requests, url, 2 * 1024 * 1024, (2.5, 4))
    if not public_url(final, domain) or 'html' not in content_type.lower():
        raise ValueError('not an official HTML page')
    soup = BeautifulSoup(body, 'html.parser')
    heading = soup.title.get_text(strip=True) if soup.title else ''
    if heading.lower() in ('sorry page','access denied') or '요청하신 페이지가 차단되었거나 없습니다' in soup.get_text():
        raise ValueError('official site returned a blocked-page notice')
    return soup, final


def walk(school, year, shared_domain):
    domain = school.get('domain', '')
    outcome = {'attempted': NOW.isoformat(timespec='minutes'), 'state': '공식 주소 확인 필요'}
    if not domain:
        return outcome

    seen = set()
    pending = {}
    home = school.get('universityHomepage') or f'https://www.{domain}'
    known = {*board_urls(school), *guide_urls(school), school.get('admissionUrl')}
    known.discard(None)
    known.discard('')
    route = {}
    reached = False
    admissions = False

    def enqueue(url, priority, kind):
        if not url or not public_url(url, domain):
            return
        clean = urldefrag(url).url
        if clean not in seen and (clean not in pending or priority > pending[clean][0]):
            pending[clean] = (priority, kind)

    for url in board_urls(school):
        enqueue(url, 20, 'board')
    for url in guide_urls(school):
        enqueue(url, 19, 'guide')
    enqueue(school.get('admissionUrl'), 17, 'admission')
    enqueue(home, 12, 'home')
    if not shared_domain:
        for host in ('ipsi', 'iphak', 'admission', 'ibsi', 'ent', 'enter', 'ipsi1', 'exam', 'go'):
            enqueue(f'https://{host}.{domain}/', 5, 'guess')
    enqueue(f'https://{domain}/', 4, 'home')

    started = monotonic()
    while pending and len(seen) < 18 and monotonic() - started < 38:
        url = max(pending, key=lambda target: pending[target][0])
        _, kind = pending.pop(url)
        seen.add(url)
        try:
            page, final = public_page(url, domain)
        except Exception:
            continue
        reached = True
        if kind in ('guess', 'admission', 'board', 'guide', 'transfer'):
            title = page.title.get_text(' ', strip=True) if page.title else ''
            if kind != 'guess' or re.search(r'입학|대입|admissions?', title, re.I):
                route.setdefault('admission', final)
                admissions = True

        links = []
        for title, target in notice_links(page, final):
            if target == final or not public_url(target, domain) or not title or len(title) > 180:
                continue
            target = urldefrag(target).url
            if target == urldefrag(final).url:
                continue
            normalized = re.sub(r'\s+', '', title)
            links.append((title, normalized, target))

        posts = [(title, target) for title, key, target in links
                 if year_of(title) and '편입' in key and re.search('공지|모집|요강|합격|경쟁률|일정|전형', key)
                 and not EXCLUDED.search(key)]
        if posts and (not shared_domain or url in known):
            if kind == 'board' or len({target for _, target in posts if not attachment_extension(target)}) >= 2:
                route.setdefault('board', final)
            current = [(title, target) for title, target in posts if is_guide(title, year)]
            current.sort(key=lambda row: (not re.search('수정|정정|변경', row[0]), len(row[0])))
            for title, target in current[:2]:
                notice = {'title': title, 'url': target}
                if not attachment_extension(target):
                    try:
                        public_page(target, domain)
                    except Exception:
                        route['candidateNotice'] = notice
                        continue
                route['notice'] = notice
                if kind == 'guide':
                    route['guide'] = final
                break
            if 'notice' in route and ('board' in route or kind == 'guide'):
                break

        for _, title, target in links:
            if shared_domain and url not in known:
                continue
            if year_of(title) or EXCLUDED.search(title) or attachment_extension(target):
                continue
            if ADMISSION.fullmatch(title):
                enqueue(target, 16, 'admission')
            elif '편입' in title and '공지' in title:
                enqueue(target, 18, 'board')
            elif '편입' in title and '모집요강' in title and len(title) <= 15:
                enqueue(target, 17, 'guide')
            elif TRANSFER.fullmatch(title):
                enqueue(target, 16, 'transfer')
            elif kind in ('transfer', 'board', 'guide') and title in ('공지사항', '모집요강', '모집안내'):
                enqueue(target, 15, 'board' if title == '공지사항' else 'guide')

    if 'notice' in route:
        state = '해당 학년도 요강 링크 확인'
    elif 'candidateNotice' in route:
        state = '공지 링크 발견 · 공식 원문 재확인 필요'
    elif 'board' in route:
        state = '편입 공지 확인 · 새 요강 미감지'
    elif admissions:
        state = '입학처 확인 · 편입 공지 경로 재탐색'
    elif reached:
        state = '대학 사이트 확인 · 입학처 경로 재탐색'
    else:
        state = '공식 사이트 재접속 필요'
    return dict(outcome, state=state, **route)


def active_schools(data):
    return [school for school in data['schools'] if not school.get('archived')]


def current_year(data):
    return max(data['year'], NOW.year + (NOW.month >= 7))


def apply_coverage(data):
    year = str(current_year(data))
    coverage = data.setdefault('nationalCoverage', {}).setdefault(year, {})
    if SEED.exists():
        seed = json.loads(SEED.read_text(encoding='utf-8'))
        for school in active_schools(data):
            sid = school['id']
            row = seed.get(year, {}).get(sid)
            if row and row['attempted'] > coverage.get(sid, {}).get('attempted', ''):
                coverage[sid] = row
    guides = data.setdefault('officialGuidelines', {}).setdefault(year, {})
    for school in active_schools(data):
        sid = school['id']
        domain = school.get('domain', '')
        row = coverage.get(sid, {})
        deferred = DEFERRED_QUOTAS.get((sid, int(year)), '')
        if public_url(deferred, domain):
            school.setdefault('admissionsStatus', {})[year] = {
                'status': '요강 공고 · 모집인원 추후 발표', 'source': deferred,
            }
        planned = PLANNED_GUIDELINES.get((sid, int(year)), '')
        if public_url(planned, domain):
            school.setdefault('admissionsStatus', {})[year] = {
                'status': '최종 요강 공고 예정', 'source': planned,
            }
            current = guides.get(sid, {})
            if urlsplit(current.get('url', '')).path == '/guide/recruit.htm' and not current.get('attachment'):
                guides.pop(sid, None)
        for key, field in (('board', 'noticeUrl'), ('admission', 'admissionUrl'), ('guide', 'guideUrl')):
            if public_url(row.get(key, ''), domain) and not school.get(field):
                school[field] = row[key]
        notice = row.get('notice', {})
        if (sid not in guides and public_url(notice.get('url', ''), domain)
                and not (planned and urlsplit(notice['url']).path == '/guide/recruit.htm')):
            guides[sid] = dict(notice, status='모집인원 확인 필요')


def due_schools(data, max_age_hours=None):
    coverage = data.get('nationalCoverage', {}).get(str(current_year(data)), {})
    cutoff = NOW - timedelta(hours=max_age_hours) if max_age_hours is not None else None

    def checked_at(school):
        try:
            return datetime.fromisoformat(coverage[school['id']]['attempted']).astimezone(NOW.tzinfo)
        except (KeyError, TypeError, ValueError):
            return datetime.min.replace(tzinfo=NOW.tzinfo)

    schools = sorted(active_schools(data), key=lambda school: (checked_at(school), school['id']))
    return [school for school in schools if cutoff is None or checked_at(school) <= cutoff]


def scan(data, batch, max_age_hours=None):
    year = current_year(data)
    coverage = data.setdefault('nationalCoverage', {}).setdefault(str(year), {})
    domains = Counter(school.get('domain') for school in active_schools(data))
    schools = due_schools(data, max_age_hours)
    selected = schools[:batch] if batch else schools
    print(f'Nationwide rechecks: {len(selected)} of {len(schools)} due, {len(active_schools(data))} active', flush=True)
    with ThreadPoolExecutor(max_workers=12) as workers:
        results = workers.map(lambda school: walk(school, year, domains[school.get('domain')] > 1), selected)
        for school, row in zip(selected, results):
            previous = coverage.get(school['id'], {})
            for key in ('board', 'admission', 'guide', 'notice'):
                if key in previous:
                    row.setdefault(key, previous[key])
            coverage[school['id']] = row
            print(school['id'], row['state'], flush=True)
    apply_coverage(data)
    return coverage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch', type=int, default=0)
    parser.add_argument('--max-age-hours', type=int)
    parser.add_argument('--snapshot', type=Path)
    parser.add_argument('--import-only', action='store_true')
    options = parser.parse_args()
    data = json.loads((DATA / 'catalog.json').read_text(encoding='utf-8'))
    apply_school_directory(data)
    apply_coverage(data)
    rows = (data['nationalCoverage'][str(current_year(data))] if options.import_only
            else scan(data, options.batch, options.max_age_hours))
    if options.snapshot:
        options.snapshot.write_text(json.dumps({str(current_year(data)): rows}, ensure_ascii=False, indent=2) + '\n',
                                    encoding='utf-8')
    else:
        write(data)
    print(json.dumps(Counter(row['state'] for row in rows.values()), ensure_ascii=False))


if __name__ == '__main__':
    main()
