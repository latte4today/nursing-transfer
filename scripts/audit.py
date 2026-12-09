"""Audit completeness separately from integrity. No unknown values promoted to verified."""
import json, sys, argparse, collections
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'site/data'
def audit(d):
 schools=d['schools'];ids=collections.Counter(s['id'] for s in schools);errors=[];rows=[]
 by_id={school['id']:school for school in schools}
 coverage=d.get('nationalCoverage',{}).get(str(d['year']),{})
 for sid, record in coverage.items():
  school=by_id.get(sid)
  if not school or school.get('archived') or not record.get('attempted'):
   errors.append(f'{sid}: invalid national check')
   continue
  domain=school.get('domain','')
  for link in (record.get('board'),record.get('admission'),record.get('guide'),record.get('notice',{}).get('url')):
   if not link:continue
   url=urlsplit(link);host=url.hostname or ''
   if url.scheme!='https' or not domain or not (host==domain or host.endswith('.'+domain)):
    errors.append(f'{sid}: national check has no matching official domain')
 for year,notices in d.get('officialGuidelines',{}).items():
  for sid,notice in notices.items():
   domain=by_id.get(sid,{}).get('domain','')
   for key in ('url','attachment','reference'):
    if key!='url' and key not in notice:continue
    url=urlsplit(notice.get(key,''))
    host=url.hostname or ''
    if url.scheme!='https' or not domain or not (host==domain or host.endswith('.'+domain)):
     errors.append(f'{sid} {year}: guideline {key} has no matching official domain')
 for s in schools:
  sid=s['id'];hist=s.get('history',{});verified=[];refs=[]
  for y,r in hist.items():
   v=r.get('seats');state=r.get('status');src=r.get('source','')
   if type(v) is not int or v<0:errors.append(f'{sid} {y}: invalid seats')
   if state=='공식 확인':
    host=urlsplit(src).hostname or '';dom=s.get('domain','')
    if not dom or not(host==dom or host.endswith('.'+dom)) or not r.get('note'):errors.append(f'{sid} {y}: official evidence missing')
    verified.append(int(y))
   else:refs.append(int(y))
  rows.append({'id':sid,'name':s['name'],'region':s['region'],'catalogStatus':s.get('catalogStatus'),'officialNoticeConfigured':bool(s.get('noticeUrl') or s.get('resultUrls')),'verifiedSeatYears':sorted(verified),'referenceYears':sorted(refs),'officialResultCount':sum(len(v) for v in s.get('results',{}).values()),'hospitalStatus':s.get('hospitalType'),'officialLogo':s.get('logoType')=='공식 교표','nationalCheck':coverage.get(sid), 'archived':bool(s.get('archived'))})
 if any(n!=1 for n in ids.values()):errors.append('Duplicate school IDs')
 return {'rosterStatus': d.get('audit',{}).get('rosterStatus','입학처 전수 대조 미완료'), 'rosterSource':'https://www.kabone.or.kr/mainbusin/nurse01perform.do','officialRosterReference':'2026-11-23 기준 공식 화면 225개 프로그램. 인증·운영·일반편입 모집 여부는 각각 별도 확인.','candidateCount':len(rows),'officialCurrentSeatCount':sum(d['year'] in r['verifiedSeatYears'] for r in rows),'verifiedSeatRecords':sum(len(r['verifiedSeatYears']) for r in rows),'officialNoticeConfigured':sum(r['officialNoticeConfigured'] for r in rows),'officialResultSchools':sum(r['officialResultCount']>0 for r in rows),'officialLogoSchools':sum(r['officialLogo'] for r in rows),'nationalCheckCount':sum(bool(row['nationalCheck']) for row in rows if not row['archived']),'errors':errors,'schools':rows,'productionReady':False,'reviewCoverage':d.get('audit',{}).get('reviewCoverage',{})}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--strict',action='store_true');a=p.parse_args();d=json.loads((DATA/'catalog.json').read_text(encoding='utf-8'));r=audit(d);(DATA/'audit.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='schools'},ensure_ascii=False,indent=2));sys.exit(1 if r['errors'] or (a.strict and not r['productionReady']) else 0)
