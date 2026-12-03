"""Refresh nursing transfer schedules from scoped, official HTML sources."""
import datetime as dt
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from update import DATA, NOW, get, official, write

HONAM_NOTICES = (
    'https://nursing.honam.ac.kr/AdmissionNotice/1/read/328',
    'https://enter.honam.ac.kr/notice/category28/1/read/328',
    'https://com.honam.ac.kr/AdmissionNotice/category0/1/read/328',
)
SOURCES = {
    '호남대': ('honam.ac.kr', 'https://enter.honam.ac.kr/transSchedule'),
    '아주대': ('iajou.ac.kr', 'https://www.iajou.ac.kr/notice/view.php?bn=79047'),
    '전주대': ('jj.ac.kr', 'https://free.jj.ac.kr/iphak/transfer/notice.do?article.offset=40&articleLimit=10&articleNo=536246&mode=view'),
}
STAMP = re.compile(r'(?:(20\d\d)[.\s]+)?(?:(\d{1,2})\.\s*(\d{1,2})\.?\s*(?:\([월화수목금토일]\)\s*)?(?:(\d{1,2}):(\d{2}))?)|(\d{1,2}):(\d{2})')
NURSING = r'간호\s*(?:학과|학부|대학)'
HEADER = re.compile(r'(20\d{2})\s*학년도\s*(?:[가-힣대학교 ]{0,22}\s+)?편입\s*(?:학|생)?\s*(?:전형일정|모집요강)')

def dated(raw, year, ranged=False):
    if ranged:
        # Some official tables omit the month on the second date of a range.
        start = STAMP.search(raw)
        if start and start[2]:
            tail = raw[start.end():]
            tail = re.sub(r'^(\s*[~∼–-]\s*)(\d{1,2})\.(?=\s*(?:\([월화수목금토일]\)|$))',
                          lambda match: f'{match[1]}{start[2]}.{match[2]}.', tail)
            raw = raw[:start.end()] + tail
    matches = list(STAMP.finditer(raw))
    if not matches or len(matches) > (2 if ranged else 1):
        return None
    if len(matches) == 2 and not re.fullmatch(r'\s*[~∼–-]\s*', raw[matches[0].end():matches[1].start()]):
        return None
    if not matches[0][2]:
        return None
    output = []
    previous = None
    try:
        for y, month, day, hour, minute, only_hour, only_minute in (m.groups() for m in matches):
            if month:
                m = int(month)
                actual_year = int(y) if y else (year - 1 if m >= 7 else year)
                previous = dt.date(actual_year, m, int(day))
                if not dt.date(year-1, 7, 1) <= previous <= dt.date(year, 6, 30):
                    return None
                value = previous.isoformat()
                if hour:
                    value += ' ' + dt.time(int(hour), int(minute)).strftime('%H:%M')
            else:
                value = dt.time(int(only_hour), int(only_minute)).strftime('%H:%M')
            output.append(value)
    except (TypeError, ValueError):
        return None
    if len(output) == 2 and len(output[1]) >= 10 and output[1][:10] < output[0][:10]:
        return None
    tail = raw[matches[-1].end():]
    qualifier = re.match(r'\s*(예정|이후|시작)', tail)
    cutoff = re.match(r'\s*까지(\s*도착분)?', tail)
    suffix = qualifier[1] if qualifier else ''
    if cutoff and not ranged:
        suffix = '도착 마감' if cutoff[1] else '마감'
    return ' ~ '.join(output) + (f' {suffix}' if suffix else '')

def fields(text, schema, year, *, required=True):
    output = {}
    for name, rule, ranged in schema:
        hits = {dated(m[1], year, ranged) for m in re.finditer(rule, text)}
        hits.discard(None)
        if len(hits) == 1:
            output[name] = hits.pop()
        elif required:
            return None
    return output

class ScheduleHTML(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.text = []
        self.tables = []
        self.row = self.cell = self.table = None
        self.ignored = False
        self.feed(html.decode('utf-8', errors='replace') if isinstance(html, bytes) else html)

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.ignored = True
        if tag == 'table':
            self.table = []
        elif tag == 'tr' and self.table is not None:
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.ignored = False
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(self.cell))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == 'table' and self.table is not None:
            self.tables.append(self.table)
            self.table = self.row = self.cell = None

    def handle_data(self, data):
        if self.ignored or not (clean := ' '.join(data.split())):
            return
        self.text.append(clean)
        if self.cell is not None:
            self.cell.append(clean)


def document(school, html, year):
    page = ScheduleHTML(html)
    text = ' '.join(page.text)
    if not any(int(hit[1]) == year for hit in HEADER.finditer(text)):
        return None
    if school == '호남대':
        for rows in page.tables:
            rows = {re.sub(r'\s+', '', r[0]):' '.join(r[1:]) for r in rows if len(r) >= 2}
            if not re.search(NURSING, rows.get('면접전형', '')):
                continue
            result = {label:dated(rows.get(key, '').split('(대면')[0], year, ranged) for label,key,ranged in (
                ('원서접수','원서접수',True), ('면접','면접전형',True), ('합격자 발표','합격자발표',False))}
            if all(result.values()) and ' ~ ' in result['원서접수']:
                for label, key, ranged in (
                    ('서류 제출', '서류제출', False),
                    ('등록금 납부', '등록기간', True),
                    ('추가모집 합격 통보', '추가모집합격통보마감', False),
                    ('추가모집 합격 등록', '추가모집합격등록마감', False),
                ):
                    if value := dated(rows.get(key, ''), year, ranged):
                        result[label] = value
                if not result.get('서류 제출'):
                    continue
                return result
        body = re.search(r'편입\s*전형일정(.{0,1450}?)(?=미충원|$)', text)
        if not body:
            return None
        return fields(body[1], [
            ('원서접수', r'원서\s*접수\s*[:：]\s*(.{1,110}?)(?=\s*[-–]?\s*서류\s*제출)', True),
            ('서류 제출', r'서류\s*제출\s*[:：]\s*(.{1,100}?)(?=\s*[-–]?\s*면\s*접)', False),
            ('면접', r'면\s*접\s*[:：]\s*(.{1,100}?)(?=\(?대면\s*면접).{0,220}?' + NURSING, True),
            ('합격자 발표', r'합격자\s*발표\s*[:：]\s*(.{1,85}?)(?=\s*[-–]?\s*등록\s*기간)', False),
            ('등록금 납부', r'등록\s*기간\s*[:：]\s*(.{1,100})', True),
        ], year)
    if school == '아주대':
        body = re.search(r'주요\s*일정(.{0,1600}?)(?=※\s*점심시간|$)', text)
        if not body or not re.search(r'면접전형\s*:.{0,160}?' + NURSING, body[1]):
            return None
        schema = [
            ('원서접수', r'원서접수\s*기간\s*:\s*([^◎]{1,90})', True),
            ('필기고사', r'수강능력시험\s*:\s*([^◎-]{1,45})', False),
            ('면접', r'면접전형\s*:\s*([^※◎]{1,45})', False),
            ('합격자 발표', r'최초합격자\s*발표\s*:\s*([^※◎]{1,45})', False),
        ]
        result = fields(body[1], schema, year)
        if result:
            result.update(fields(body[1], [
                ('고사장 안내', r'수강능력시험\s*고사장\s*조회\s*:\s*([^◎]{1,45})', False),
                ('1단계 합격 발표', r'1단계\s*합격자\s*발표\s*:\s*([^※◎]{1,45})', False),
            ], year, required=False))
        return result
    if school == '전주대':
        if not re.search(r'일반편입학\s*:\s*' + NURSING, text):
            return None
        schema = [
            ('원서접수', r'1\.\s*원서접수\s*기간\s*:\s*(.{1,105}?)\s*2\.\s*서류제출', True),
            ('서류 제출', r'2\.\s*서류제출\s*기간\s*:\s*(.{1,90}?)\s*3\.\s*원서접수', False),
            ('면접', r'4\.\s*면접고사\s*.{0,100}?일정\s*:\s*(.{1,75}?)(?=\s*(?:●|※|대상|장소))', True),
            ('합격자 발표', r'5\.\s*합격자\s*발표\s*:\s*((?:20\d\d)[^※●]{1,40})', False),
        ]
        return fields(text, schema, year)
    return None

def scan(school, year, candidates):
    domain, seed = SOURCES[school]
    recent = []
    for item in candidates:
        title = re.sub(r'\s+', '', item.get('title',''))
        url = item.get('url','')
        if item.get('school') != school or item.get('year') != year or not item.get('official') or not official(url,domain):
            continue
        if '모집요강' not in title or not re.search('변경|정정|수정',title) or re.search('수시|정시|외국인|추가모집|첨부자료',title):
            continue
        recent.append(url)
    latest = list(dict.fromkeys(recent))[:3]
    found = []
    seeds = [seed, *HONAM_NOTICES] if school == '호남대' else [seed]
    for url in latest or seeds:
        try:
            html, final, content_type = get(url, 2 * 1024 * 1024)
            schedule = document(school, html, year) if official(final, domain) and 'html' in content_type.lower() else None
        except Exception as error:
            print(f'{school}: {url}: {type(error).__name__}: {error}')
            schedule = None
        else:
            if not schedule:
                print(f'{school}: {final}: official schedule not matched ({content_type})')
        if schedule and ' ~ ' in schedule['원서접수']:
            found.append((schedule, final))
            if not latest:
                break
        elif latest:
            return school, None, '정정 공지 확인 필요'
    if not found:
        return school, None, '공식 페이지 대조 실패'
    if any(sch != found[0][0] for sch, _ in found[1:]):
        return school, None, '공식 일정 충돌'
    schedule, final = found[0]
    now = NOW.isoformat(timespec='minutes')
    notes = {}
    if school == '호남대':
        notes = {key: '미충원 발생 시' for key in schedule if key.startswith('추가모집 ')}
    return school, {'schedule':schedule,'source':final,'checked':now, 'notes':notes}, None

def main():
    data = json.loads((DATA/'catalog.json').read_text(encoding='utf-8'))
    year = data['year']
    records = data.setdefault('automaticSchedules', {}).setdefault(str(year), {})
    result = data.setdefault('scheduleMonitor', {}).setdefault(str(year), {})
    with ThreadPoolExecutor(max_workers=3) as pool:
        scans = list(pool.map(lambda school:scan(school, year, data.get('candidates',[])), SOURCES))
    changed = []
    schools = {s['id']:s for s in data['schools']}
    for school, info, error in scans:
        if error:
            result[school] = error
            continue
        result[school] = '공식 일정 확인'
        prior = records.get(school)
        if prior and all(info.get(k) == prior.get(k) for k in ('schedule','source','notes')):
            continue
        saved = schools[school].get('scheduleByYear',{}).get(str(year)) or schools[school].get('history',{}).get(str(year),{})
        previous = prior or {k:saved.get(k) for k in ('schedule','source') if saved.get(k)}
        if saved.get('scheduleSource') and not prior:
            previous['source'] = saved['scheduleSource']
        if previous.get('schedule') and previous['schedule'] != info['schedule']:
            revisions = data.setdefault('scheduleRevisions', {}).setdefault(str(year), {}).setdefault(school,[])
            revisions.append({'previous':previous,'replacement':info,'changed':info['checked']})
        records[school] = info
        changed.append(school)
    write(data)
    print(json.dumps({'changed':changed, 'schools':result}, ensure_ascii=False))
    if all(error for _,_,error in scans):
        raise SystemExit('No supported official schedule could be verified')

if __name__ == '__main__':
    main()
