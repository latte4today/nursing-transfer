"""Audit published nursing transfer records and official sources without changing admissions data."""
import concurrent.futures as cf
import json
import os
import re
import urllib.parse as up
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import fitz
import requests
from bs4 import BeautifulSoup

from refresh_schedules import SOURCES, scan as scan_schedule
from update import DATA, get, official, quota_from_rows
from watch import scan as scan_notices

SITE = 'https://nursing-transfer.pages.dev'
PUBLIC_HEADERS = {'Cache-Control': 'no-cache'}
KOREA_NURSING = re.compile(r'간호\s*(?:학과|학전공|학부)|글로벌건강간호')


def public_read(path):
    response = requests.get(SITE + path, params={'audit': datetime.now(timezone.utc).isoformat()},
                            headers=PUBLIC_HEADERS, timeout=24)
    response.raise_for_status()
    return response.text


def record_fields(record):
    return (record.get('seats'), record.get('source'), record.get('schedule') or {}, record.get('track'))


def extract_pdf(url, domain):
    body, final, _ = get(url, limit=40*1024*1024)
    if not official(final, domain):
        return None, final, 'official redirect failed validation'
    if body.startswith(b'%PDF-'):
        return body, final, 'official PDF reached'
    soup = BeautifulSoup(body, 'html.parser')
    for element in soup.select('iframe[src], embed[src], object[data]'):
        src = element.get('src') or element.get('data')
        target = up.urljoin(final, src)
        if official(target, domain) and '.pdf' in target.lower():
            content, target, _ = get(target, limit=40*1024*1024)
            if official(target, domain) and content.startswith(b'%PDF-'):
                return content, target, 'official PDF reached from its viewer'
    return None, final, 'official HTML reached; document viewer or table needs manual review'


def inspected_sources(reviews, school_by_id, active_year):
    grouped = {}
    for row in reviews:
        key = up.urldefrag(row['source']).url
        grouped.setdefault(key, []).append(row)

    def download(item):
        url, rows = item
        try:
            body, final, status = extract_pdf(url, school_by_id[rows[0]['school']]['domain'])
            return url, rows, body, final, status
        except Exception as error:
            return url, rows, None, url, type(error).__name__ + ': official request failed'

    report = []
    with cf.ThreadPoolExecutor(max_workers=5) as workers:
        for _, rows, body, url, status in workers.map(download, grouped.items()):
            for row in rows:
                entry = {'school': row['school'], 'year': row['year'], 'publishedSeats': row['seats'],
                         'source': row['source'], 'finalSource': url, 'sourceCheck': status}
                if body:
                    try:
                        with fitz.open(stream=body, filetype='pdf') as document:
                            anchor = row.get('sourcePage')
                            if anchor:
                                indexes = range(max(0, anchor-3), min(len(document), anchor+2))
                            else:
                                indexes = range(min(len(document), 62))
                            passages = []
                            number_matches = []
                            for index in indexes:
                                page = document[index]
                                lines = page.get_text().splitlines()
                                here = [i for i, line in enumerate(lines) if KOREA_NURSING.search(line)]
                                if not here:
                                    continue
                                if row['year'] == active_year:
                                    for i in here[:3]:
                                        passages.append({'page': index+1,'lines':lines[max(0,i-1):i+14]})
                                if row['year'] != active_year and index >= 17 and index+1 != anchor:
                                    continue
                                try:
                                    for table in page.find_tables().tables:
                                        value = quota_from_rows(table.extract())
                                        if value is not None:
                                            number_matches.append({'page':index+1,'seats':value})
                                except ValueError:
                                    continue
                            entry['strictTableValues'] = number_matches
                            if row['year'] == active_year:
                                entry['nursingPassages'] = passages[:8]
                            values = {x['seats'] for x in number_matches}
                            entry['directTableAgreement'] = ('matched' if values == {row['seats']} else
                                                           'different value needs human review' if values else
                                                           'not machine-validated')
                    except (TypeError, ValueError, RuntimeError) as error:
                        entry['directTableAgreement'] = type(error).__name__
                report.append(entry)
    return report


def scheduler_summary():
    repo, token = os.environ.get('GITHUB_REPOSITORY'), os.environ.get('GITHUB_TOKEN')
    if not repo or not token:
        return {}
    endpoint = 'https://api.github.com/repos/' + repo + '/actions/workflows/collect.yml/runs'
    result = requests.get(endpoint, params={'event':'schedule','per_page':100},
                          headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'}, timeout=20)
    result.raise_for_status()
    runs = result.json()['workflow_runs']
    start = datetime.now(timezone.utc).timestamp() - 86400
    return {'totalReturned':len(runs), 'runsLast24Hours':[
        {'started':r['run_started_at'],'status':r['status'],'conclusion':r['conclusion'],'url':r['html_url']}
        for r in runs if datetime.fromisoformat(r['created_at'].replace('Z','+00:00')).timestamp()>=start]}


def main():
    root = DATA.parent.parent
    expected = json.loads((DATA/'catalog.json').read_text(encoding='utf-8'))
    current = json.loads(public_read('/data/catalog.json'))
    browser = json.loads(public_read('/data/catalog.js').strip().removeprefix('window.CATALOG=').removesuffix(';'))
    feed = json.loads(public_read('/api/notices'))
    current_by_id = {s['id']:s for s in current['schools']}
    expected_by_id = {s['id']:s for s in expected['schools']}
    browser_by_id = {s['id']:s for s in browser['schools']}
    reviews = json.loads((root/'reviewed.json').read_text(encoding='utf-8'))
    checked = []
    for record in reviews:
        sid, year = record['school'], str(record['year'])
        known = expected_by_id[sid]['history'][year]
        live = current_by_id[sid]['history'].get(year, {})
        rendered = browser_by_id[sid]['history'].get(year, {})
        checked.append({'school':sid,'year':year,'seats':record['seats'],
                        'matches':record_fields(known)==record_fields(live)==record_fields(rendered)
                        and record['seats']==live.get('seats') and record['source']==live.get('source')})
    browser_matches = all(row['matches'] for row in checked)
    active = [s for s in current['schools'] if not s.get('archived')]
    catalog_year = str(current['year'])
    enabled = [s for s in active if s.get('noticeUrl') or s.get('resultUrls')]
    baseline = {s['school']:s['checked'] for s in feed['coverage']}
    with cf.ThreadPoolExecutor(max_workers=4) as workers:
        notice_checks = [
            {'school':s['id'],'registration':True,'noticeUrl':s.get('noticeUrl'),
             'retrieved': bool(result),'parseableLinks':len(result['items']) if result else 0,
             'errors':errors,'publicBaseline':baseline.get(s['id'])}
            for s,(result,errors) in zip(enabled,workers.map(scan_notices,enabled))]
    with cf.ThreadPoolExecutor(max_workers=3) as workers:
        schedules = [{'school':s,'source':v['source'] if v else None,'error':e,
                      'matchesPublishedValues':bool(v and
                        current.get('automaticSchedules',{}).get(catalog_year,{}).get(s,{}).get('schedule')==v['schedule'])}
                     for s,v,e in workers.map(lambda sid:scan_schedule(sid,int(catalog_year),current.get('candidates',[])), SOURCES)]
    document_checks = inspected_sources(reviews, expected_by_id, int(catalog_year))
    audit = {
        'checkedAt':datetime.now(timezone.utc).isoformat(), 'publicFilesIdentical':current==browser,
        'allReviewedRowsDeployed':browser_matches,'verifiedRows':checked,'officialSourceChecks':document_checks,
        'noticeChecks':notice_checks,'publishedNotices':len(feed['notices']),'scheduleChecks':schedules,
        'scheduledRuns':scheduler_summary(),'lastPublishedCollection':current.get('crawl'),
        'schoolCoverage':[{'school':s['id'],'officialSeats':s.get('history',{}).get(catalog_year,{}).get('seats')
                                         if s.get('history',{}).get(catalog_year,{}).get('status')=='공식 확인' else None,
                           'hasNoticeMonitor':s in enabled, 'hasScheduleMonitor':s['id'] in SOURCES,
                           'hasMap':bool(s.get('nursingLocation'))} for s in active],
    }
    Path('production-verification.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    summary = {'rowsDeployed':sum(x['matches'] for x in checked),'reviewedRows':len(checked),
               'publicFilesIdentical':audit['publicFilesIdentical'],'activeSchools':len(active),
               'noticeSuccess':sum(x['retrieved'] for x in notice_checks),'noticeConfigured':len(enabled),
               'noticePublishedCount':audit['publishedNotices'],'scheduledRunsLast24Hours':len(audit['scheduledRuns'].get('runsLast24Hours',[])),
               'sources':dict(Counter(x['sourceCheck'] for x in document_checks)),
               'scheduleChecks':schedules}
    print('AUDIT SUMMARY',json.dumps(summary,ensure_ascii=False))
    print('AUDIT NOTICES',json.dumps(notice_checks,ensure_ascii=False))
    for entry in document_checks:
        if entry['year']==int(catalog_year):
            print('AUDIT CURRENT',json.dumps(entry,ensure_ascii=False))
    print('AUDIT RUNS',json.dumps(audit['scheduledRuns'],ensure_ascii=False))
    if not browser_matches or not audit['publicFilesIdentical']:
        raise SystemExit('The reviewed data and public data disagree.')


if __name__ == '__main__':
    main()
