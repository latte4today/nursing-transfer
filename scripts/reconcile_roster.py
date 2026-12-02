"""Reconcile V3 against KABONE and the archived official department export."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'site/data'
DEPARTMENT_SOURCE = 'https://www.data.go.kr/data/15107737/standard.do'
REGIONS = dict(zip(
    '서울특별시 부산광역시 대구광역시 인천광역시 광주광역시 대전광역시 울산광역시 세종특별자치시 경기도 강원특별자치도 충청북도 충청남도 전북특별자치도 전라남도 경상북도 경상남도 제주특별자치도'.split(),
    '서울 부산 대구 인천 광주 대전 울산 세종 경기 강원 충북 충남 전북 전남 경북 경남 제주'.split(),
))
ALIASES = {
    '공주대': '국립공주대', '성신여대': '성신여자대', '이화여대': '이화여자대',
    '경인여대': '경인여자대', '수원여대': '수원여자대', '부산여대': '부산여자대',
    '광주여대': '광주여자대', '동국대(경주)': '동국대(WISE)',
    '강원대(도계)': '강원대(삼척)', '국립창원대': '국립창원대(창원)',
}
KABONE_CAMPUS = {
    219: '강원대(삼척)', 218: '강원대(원주)', 217: '강원대(춘천)',
    192: '국립창원대(거창)', 191: '국립창원대',
    151: '연세대(미래)', 150: '연세대',
    141: '을지대(성남)', 140: '을지대(의정부)',
    73: '두원공과대(안성)', 72: '두원공과대(파주)',
    61: '서영대(광주)', 60: '서영대(파주)',
}

def norm(name):
    name = re.sub(r'\s+', '', name).replace('대학교', '대').replace('대학', '대')
    return ALIASES.get(name, name)

def base(name):
    return norm(name).split('(')[0]

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def department_rows(path):
    with path.open(encoding='cp949', newline='') as file:
        rows = list(csv.DictReader(file))
    year = max(row['연도'] for row in rows)
    evidence = {}
    for row in rows:
        if (row['연도'] != year or row['학위과정명'] != '학사' or row['수업연한'] != '4년'
                or row['학교학과특성명'] != '일반과정'
                or not re.search(r'간호학과|간호학부|간호학전공|글로벌건강간호학전공|^간호과$', row['학과명'])):
            continue
        result = {field: row[field] for field in ('학교명','학교구분명','시도명','시군구명','학과명','학과상태명')}
        evidence[tuple(result.values())] = result
    return year, len(rows), list(evidence.values())

def reconcile(path):
    catalog = load(DATA / 'catalog.json')
    snapshot = load(ROOT / 'kabone-roster.json')
    year, source_count, departments = department_rows(path)
    initial = [s for s in catalog['schools'] if not s.get('rosterAdded')]
    by_id = {s['id']: s for s in catalog['schools']}
    candidates = [s for s in catalog['schools']]
    rows = snapshot['rows']
    active = [r for r in rows if r['status'] != '기준일 유효기간 외']
    roster_bases = Counter(base(r['name']) for r in active)
    matched = {}
    for row in rows:
        number = row['no']
        name = base(row['name'])
        explicit = KABONE_CAMPUS.get(number)
        options = [s for s in initial if base(s['name']) == name]
        if explicit:
            options = [by_id[explicit]] if explicit in by_id else []
        elif len(options) > 1 or (len(options) == 1 and roster_bases[name] > 1):
            options = [s for s in options if norm(s['name']) == norm(row['name'])]
        if number == 138:
            # KABONE has a single institutional row; the department export lists two locations.
            row['sameInstitutionCandidates'] = [s['id'] for s in initial if base(s['name']) == '인제대']
        elif len(options) == 1:
            school = options[0]
            row['candidateId'] = school['id']
            matched.setdefault(school['id'], []).append(row)
        elif row['status'] != '기준일 유효기간 외':
            row['candidateId'] = explicit or norm(row['name'])
            sid = row['candidateId']
            school = by_id.get(sid)
            if school is None:
                matching_depts = [d for d in departments if base(d['학교명']) == name and d['학과상태명'] != '폐과']
                regions = {REGIONS.get(d['시도명'], d['시도명']) for d in matching_depts}
                special_regions = {'국군간호사관학교':'대전','신구대':'경기','유한대':'경기','연성대':'경기','국립창원대(거창)':'경남','구미대':'경북','대경대(경산)':'경북','원광보건대':'전북'}
                region = special_regions.get(sid) or (next(iter(regions)) if len(regions) == 1 else '확인 필요')
                school = {'id':sid,'name':row['name'],'region':region,
                          'type':'전문대학' if row['type']=='학사 학위(전문대학)' else '대학교',
                          'hospitalType':'확인 필요','hospital':'','domain':'',
                          'logo':'','noticeUrl':'','history':{},'methods':[],
                          'methodYear':None,'eligibility':'확인 필요','notes':'',
                          'rosterAdded':True}
                candidates.append(school)
                by_id[sid] = school
            matched.setdefault(sid, []).append(row)

    for school in candidates:
        sid = school['id']
        entries = matched.get(sid, [])
        current = [r for r in entries if r['status'] != '기준일 유효기간 외']
        if sid.startswith('인제대('):
            status = '인증 명단 기관 일치 · 캠퍼스 단위 확인 필요'
        elif current:
            status = '인증 명단 일치 · ' + current[0]['status']
        elif entries:
            status = '인증 명단 과거 항목 · 운영 여부 확인 필요'
        else:
            status = '인증 명단 미대조 · 운영 여부 확인 필요'
        school['catalogStatus'] = status
        school['catalogSource'] = snapshot['source']
        school['accreditationIds'] = [r['no'] for r in entries]
        name = base(school['name'])
        school['departmentEvidence'] = [
            d for d in departments if base(d['학교명']) == name
            and REGIONS.get(d['시도명'],d['시도명']) == school['region']
        ]
    catalog['schools'] = candidates
    catalog['catalogStatus'] = '평가원 인증 목록 대조 · 입학처 자료 검증 진행 중'
    snapshot['rows'] = rows
    snapshot['departmentData'] = {'source': DEPARTMENT_SOURCE,'year':year,'downloadedRows':source_count,
                                  'selectedRows':len(departments),'exportLimitReached':source_count == 50000}
    snapshot['initialCandidates'] = len(initial)
    snapshot['officialPrograms'] = dict(Counter(r['status'] for r in rows))
    snapshot['candidatesMatchedToCurrentOrFuture'] = sum(bool([r for r in matched.get(s['id'],[]) if r in active]) for s in initial)
    snapshot['newCandidates'] = [s['id'] for s in candidates if s.get('rosterAdded')]
    snapshot['candidateReviewRequired'] = [
        {'id':s['id'],'region':s['region'],'status':s['catalogStatus']} for s in initial
        if not s['catalogStatus'].startswith('인증 명단 일치')
    ]
    save(DATA / 'roster-audit.json', snapshot)
    save(DATA / 'catalog.json', catalog)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('department_csv', type=Path)
    reconcile(parser.parse_args().department_csv)
