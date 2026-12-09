"""Fast direct official notice scan. No RSS (index delay), no git commits per poll."""
import concurrent.futures as cf, json, os, re, sys, urllib.parse as up
from bs4 import BeautifulSoup
from update import DATA, apply_school_directory, get, notice_links, official
from refresh_guidelines import BOARD, CATHOLIC
from guideline_sources import board_urls
PAT=re.compile(r'편입\s*(?:학|생)?')
TOPIC=re.compile(r'모집|변경|정정|경쟁률|지원|일정|공지|요강|결과|합격|성적|충원|마감|안내')
def parse(html,base,domain):
 soup=BeautifulSoup(html,'html.parser');items={}
 for title,url in notice_links(soup,base):
  p=up.urlsplit(url)
  if p.scheme!='https' or not official(url,domain) or not PAT.search(title) or not TOPIC.search(title) or len(title)>350:continue
  if p.path==up.urlsplit(base).path and p.query==up.urlsplit(base).query:continue
  if p.fragment and not p.query and p.path==up.urlsplit(base).path:continue
  url=up.urlunsplit((p.scheme,p.netloc,p.path,p.query,''));items[(url,title)]={'title':title,'url':url}
 return list(items.values())[:150]
def scan(s):
 items={};good=False;errs=[]
 boards=(BOARD,) if s['id']==CATHOLIC else board_urls(s)
 for url in dict.fromkeys([*boards,*s.get('resultUrls',[])]):
  if not url or not official(url,s.get('domain','')):continue
  try:
   b,final,_=get(url,2*1024*1024)
   if not official(final,s['domain']):raise ValueError('unexpected redirect')
   found=parse(b,final,s['domain'])
   if not found:raise ValueError('no parseable notice links; adapter needed')
   good=True
   for item in found:items[(item['url'],item['title'])]=item
  except Exception as e:errs.append(type(e).__name__)
 return ({'school':s['id'],'items':list(items.values())[:150]} if good else None,errs)
def main():
 import requests
 d=json.loads((DATA/'catalog.json').read_text(encoding='utf-8'))
 apply_school_directory(d)
 schools=[s for s in d['schools'] if board_urls(s) or s.get('resultUrls')];checks=[];failed=0
 with cf.ThreadPoolExecutor(max_workers=4) as ex:
  for s,(r,errs) in zip(schools,ex.map(scan,schools)):
   if r:checks.append(r)
   if not r:failed+=1
   if errs:print(s['id'],errs,file=sys.stderr)
 print(f'Configured {len(schools)} / {len(d["schools"])}; successful {len(checks)}; errors {failed}')
 url=os.environ['SITE_URL'].rstrip('/')+'/api/ingest';secret=os.environ['INGEST_SECRET']
 # POST even when no new notices, so failed email deliveries are retried.
 errors=[]
 for batch in ([ [c] for c in checks] or [[]]):
  try:
   r=requests.post(url,headers={'Authorization':'Bearer '+secret},json={'checks':batch},timeout=120);print('ingest',r.status_code,r.text[:300]);r.raise_for_status()
  except requests.RequestException as e:errors.append(type(e).__name__)
 if errors:raise SystemExit(f'Ingestion failures: {errors}')
 if not checks:raise SystemExit('No official sites successfully checked')
if __name__=='__main__':main()
