"""Conservative collector: public official notices + search RSS + review queue.
Never infer final seats from arbitrary PDF number columns. A reviewed record is immutable
until replaced with a new reviewed record. No personal data is collected.
"""
import argparse, concurrent.futures as cf, csv, datetime as dt, hashlib, io, json, pathlib, re, urllib.parse as up
from zoneinfo import ZoneInfo
ROOT=pathlib.Path(__file__).resolve().parents[1]; DATA=ROOT/'site/data'; NOW=dt.datetime.now(ZoneInfo('Asia/Seoul')); CHECK=NOW.strftime('%Y-%m-%d %H:%M KST'); UA='NursingTransferDirectory/1.0 (public admission notices; low frequency)'; LIMIT=8*1024*1024


def get(url,limit=LIMIT):
 import requests
 from time import sleep
 parts=up.urlsplit(url)
 if limit==LIMIT and parts.hostname=='admission.cau.ac.kr' and (
  parts.path=='/file/pdfDown.pdf' or
  (parts.path=='/file/download.do' and up.parse_qs(parts.query).get('sfn',[''])[0].lower().endswith('.pdf'))
 ):
  limit=40*1024*1024
 educational=parts.scheme=='https' and (parts.hostname or '').endswith(('.ac.kr','.edu'))
 try:
  return fetch_bytes(requests,url,limit,(6,12))
 except requests.exceptions.SSLError:
  if not educational:raise
  return fetch_with_system_https(url,limit)
 except requests.exceptions.HTTPError as error:
  if not educational or error.response is None or error.response.status_code not in (408,500,502,503,504):
   raise
 except (requests.exceptions.Timeout,requests.exceptions.ChunkedEncodingError,requests.exceptions.ConnectionError):
  if not educational:raise
 sleep(0.6)
 return fetch_bytes(requests,url,limit,(8,14))

def fetch_with_system_https(url,limit):
 # Use the system trust store when Requests cannot negotiate. TLS verification stays enabled.
 import subprocess
 response=subprocess.run([
  'curl','--disable','--fail','--location','--max-redirs','4','--silent','--show-error',
  '--proto','=https','--proto-redir','=https','--connect-timeout','8','--max-time','20',
  '--max-filesize',str(limit),'--user-agent',UA,'--write-out','\\n%{content_type}\\n%{url_effective}',url
 ],capture_output=True,check=True,timeout=24).stdout
 body,content_type,final=response.rsplit(b'\n',2)
 final_url=final.decode('utf-8')
 if len(body)>limit or up.urlsplit(final_url).hostname!=up.urlsplit(url).hostname:
  raise ValueError('Unexpected official response from curl')
 return body,final_url,content_type.decode('ascii',errors='replace')

def fetch_bytes(client,url,limit,timeout):
 with client.get(url,headers={'User-Agent':UA},timeout=timeout,stream=True) as r:
  r.raise_for_status(); buf=bytearray()
  for chunk in r.iter_content(65536):
   buf.extend(chunk)
   if len(buf)>limit: raise ValueError('file too large')
  return bytes(buf),r.url,r.headers.get('Content-Type','')
def rss(q):
 from defusedxml.ElementTree import fromstring
 url='https://news.google.com/rss/search?'+up.urlencode({'q':q,'hl':'ko','gl':'KR','ceid':'KR:ko'})
 b,_,_=get(url,2*1024*1024); root=fromstring(b)
 return [{'title':i.findtext('title',''),'url':i.findtext('link',''),'date':i.findtext('pubDate',''),'source':i.findtext('source','')} for i in root.findall('.//item')]
def official(url,domain):
 host=(up.urlsplit(url).hostname or '').lower(); return bool(domain) and (host==domain or host.endswith('.'+domain)) and up.urlsplit(url).scheme in ('https','http')
def year_of(text):
 m=re.search(r'(20\d{2})\s*학년도',text)
 if m:return int(m.group(1))
 short=re.match(r"['’](\d{2})\s*학년도",text)
 return 2000+int(short.group(1)) if short else None
def useful(text):return bool(re.search(r'편입\s*학|편입학|편입생',text)) and bool(re.search(r'모집|변경|정정|경쟁률|지원|일정|공지|요강|입시결과|입학결과|합격|성적|충원',text))
def extract_pdf(url):
 import fitz
 b,_,_=get(url);doc=fitz.open(stream=b,filetype='pdf'); out=[]
 for index,page in enumerate(doc):
  if index>80:break
  text=page.get_text(); lines=text.splitlines()
  for i,line in enumerate(lines):
   if re.search(r'간호학과|간호학부|간호학전공|글로벌건강간호|간호대학',line):
    snippet=' '.join(lines[max(0,i-2):min(len(lines),i+5)])
    if len(out)<8:out.append({'page':index+1,'text':snippet[:300]})
 return out


def spreadsheet_evidence(b,legacy=False):
 """Collect nursing rows and nearby context; never label an average as a cutoff."""
 if legacy:
  import xlrd
  book=xlrd.open_workbook(file_contents=b)
  sheets=((sh.name,(sh.row_values(i) for i in range(min(sh.nrows,5000)))) for sh in book.sheets())
 else:
  import openpyxl
  book=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
  sheets=((sh.title,sh.iter_rows(max_row=min(sh.max_row or 5000,5000),max_col=min(sh.max_column or 100,100),values_only=True)) for sh in book.worksheets)
 out=[]
 for name,rows in sheets:
  previous=[]
  for i,row in enumerate(rows,1):
   text=' | '.join(str(v)[:150] for v in row if v is not None and v!='')
   if re.search(r'간호학과|간호학부|간호학전공|글로벌건강간호',text):
    out.append({'sheet':name,'row':i,'text':(' / '.join(previous+[text]))[:900]})
    if len(out)>=10:return out
   if text:previous=(previous+[text])[-4:]
 return out


def attachment_extension(url):
 parts=up.urlsplit(url)
 filenames=[parts.path]
 if parts.path.endswith('/download.do'):
  params=up.parse_qs(parts.query)
  filenames.extend(params.get(key,[''])[0] for key in ('ofn','sfn'))
 for filename in filenames:
  match=re.search(r'\.(pdf|xlsx?)$',filename,re.I)
  if match:return match[1].lower()
 return None


def extract_attachment(url):
 extension=attachment_extension(url)
 if extension in ('xls','xlsx'):
  b,_,_=get(url);return spreadsheet_evidence(b,extension=='xls')
 return extract_pdf(url)


def evidence_summary(evidence):
 return ' / '.join((f'{x["page"]}쪽' if 'page' in x else f'{x["sheet"]} {x["row"]}행')+': '+x['text'] for x in evidence)[:700]


def quota_from_rows(rows):
 """Strict simple table parser. Never infer a zero from absence or a dash."""
 clean=lambda v:re.sub(r'\s+','',str(v or ''))
 for hi,h in enumerate(rows[:4]):
  cols=[i for i,v in enumerate(h) if re.fullmatch(r'일반편입(?:학)?(?:모집인원|\((?:[234]학년(?:편입)?|정원내)\))?',clean(v))
        and not re.search(r'2학년|4학년',clean(v))]
  if len(cols)!=1:continue
  col=cols[0]; found=[]
  for row in rows[hi+1:]:
   if col>=len(row):continue
   names=[clean(v) for v in row[:col]]
   if not any(re.fullmatch(r'간호학과(?:\(4년제\))?|간호학전공|글로벌건강간호학전공|간호학부',n) for n in names):continue
   v=clean(row[col]);
   if not re.fullmatch(r'[0-9]{1,3}',v):return None
   found.append(int(v))
  if len(found)==1:return found[0]
  # Multiple nursing programs or campuses: no automatic aggregate.
 return None


def pdf_quota(url,expected_year):
 import fitz
 b,_,_=get(url);doc=fitz.open(stream=b,filetype='pdf'); results=[]
 if not expected_year or str(expected_year) not in ''.join(doc[i].get_text() for i in range(min(2,len(doc)))):return None
 for idx in range(min(12,len(doc))):
  page=doc[idx]
  if '간호' not in page.get_text():continue
  try:
   for table in page.find_tables().tables:
    q=quota_from_rows(table.extract())
    if q is not None:results.append((q,idx+1))
  except Exception:continue
 return results[0] if len(results)==1 else None


def notice_links(soup,base):
 """Resolve direct links and public posts opened by supported admissions boards."""
 parsed=up.urlsplit(base)
 menu=up.parse_qs(parsed.query).get('menuurl', [''])[0]
 categorized=parsed.hostname in ('ipsi.catholic.ac.kr','iphak.khu.ac.kr') and parsed.path=='/submenu.do'
 detail=soup.select_one('form[action="/detail.do"]') if categorized else None
 category=detail.select_one('input[name="categoryid"]') if detail else None
 page=detail.select_one('input[name="pageNo"]') if detail else None
 for anchor in soup.select('a[href]'):
  title=' '.join(' '.join(anchor.stripped_strings).split()) or anchor.get('title','')
  href=anchor['href']
  if (parsed.hostname=='admission.cau.ac.kr' or categorized) and parsed.path=='/submenu.do' and menu and href=='javascript:':
   public=re.fullmatch(r"pop_pass_open\('([0-9]+)'\s*,\s*'N'\);?", anchor.get('onclick','').strip())
   if public:
    query={'board_seq':public[1],'menuurl':menu,'pageNo':page.get('value','1') if page else 1}
    if categorized:
     if not category or not category.get('value','').isdigit():continue
     query.update(categoryid=category['value'],userpwd='')
    href='/detail.do?'+up.urlencode(query)
  if parsed.hostname=='admission.ewha.ac.kr' and parsed.path=='/admission/html/transfer/notice.asp' and href=='#':
   public=re.fullmatch(r"viewData\('([0-9]+)'\);\s*return false;",anchor.get('onclick','').strip())
   if public:href='noticeView.asp?idx='+public[1]
  if parsed.hostname=='ibsi.cu.ac.kr' and re.search(r'/bbs/BBSMSTR_0000000000(?:72|90)/',parsed.path) and href=='#':
   public=re.fullmatch(r"bbsMstrView\('([0-9]+)'\);\s*return false;",anchor.get('onclick','').strip())
   if public and not anchor.select_one('[alt="비밀글"],[alt="secret"]'):
    board=parsed.path.split('/')[-2]
    href=f'/kor/{board}/{public[1]}/view.do'
  if parsed.hostname=='new.gnu.ac.kr' and parsed.path=='/new/na/ntt/selectNttList.do' and href=='javascript:':
   post=anchor.get('data-id','')
   if 'nttInfoBtn' in anchor.get('class',[]) and post.isdigit():
    params=up.parse_qs(parsed.query)
    query={key:params[key][0] for key in ('mi','bbsId') if key in params and params[key][0].isdigit()}
    href='/new/na/ntt/selectNttInfo.do?'+up.urlencode(dict(query,nttSn=post))
  yield title,up.urljoin(base,href)
 if parsed.hostname=='go.hanyang.ac.kr' and parsed.path=='/web/notice/notice_list.do':
  for row in soup.select('li[onclick]'):
   public=re.fullmatch(r"js_encode_view\('(notice_view\.do\?bn=[0-9]+&m_type=PYEONIP&nPage=[0-9]+)'\);?",row['onclick'].strip())
   if public:
    yield ' '.join(row.stripped_strings),up.urljoin(base,public[1])


def discover_notice_board(domain,homepage=None):
 """Find a transfer board via links on the official university and admissions sites."""
 from bs4 import BeautifulSoup

 def page_links(url):
  body,final,kind=get(url,2*1024*1024)
  if not official(final,domain) or not final.startswith('https://') or 'html' not in kind.lower():
   return []
  return [(re.sub(r'\s+','',title),link) for title,link in notice_links(BeautifulSoup(body,'html.parser'),final)
          if official(link,domain) and link.startswith('https://') and link!=final and not attachment_extension(link)]

 def unique_links(links,predicate):
  return list(dict.fromkeys(url for title,url in links if predicate(title,url)))

 home=page_links(homepage or 'https://www.'+domain)
 admissions=unique_links(home,lambda title,url: bool(re.fullmatch('입학(?:처|안내|정보|홈페이지|종합정보)|대학입학',title)))
 for admission in admissions[:2]:
  links=page_links(admission)
  candidates=unique_links(links,lambda title,url: '편입' in title and '공지' in title and not year_of(title))
  transfers=unique_links(links,lambda title,url: bool(re.fullmatch('편입(?:학|모집|학모집)?',title)))
  for transfer in transfers[:1]:
   candidates.extend(unique_links(page_links(transfer),lambda title,url: title in ('공지사항','편입학공지사항')))
  for candidate in dict.fromkeys(candidates[:3]):
   if any(year_of(title) and useful(title) for title,_ in page_links(candidate)):
    return candidate
 return None


def collect_school(s,year,deep=False):
 from bs4 import BeautifulSoup
 from guideline_sources import board_urls
 candidates=[]; errors=[]; search_errors=[]; official_checked=False
 start=s.get('noticeUrl',''); domain=s.get('domain',''); sid=s['id']
 if deep and domain and not start and '(' not in sid:
  try:
   start=discover_notice_board(domain,s.get('universityHomepage'))
   if start:s['noticeUrl']=start
  except Exception as e:errors.append(f'{sid} 입학처 경로: {type(e).__name__}')
 # Broad discovery uses RSS, but those links are never promoted to official records.
 try:
  for item in rss(f'"{s["name"].split("(")[0]}" "편입학" "모집요강"')[:5]:
   if useful(item['title']): candidates.append(dict(item,school=sid,year=year_of(item['title']),checked=CHECK,kind='검색 발견',official=False))
 except Exception as e:search_errors.append(f'{sid} 검색: {type(e).__name__}')
 notices=[]
 for start in dict.fromkeys([*board_urls(s),*s.get('resultUrls',[])]):
  if not start or not official(start,domain):continue
  try:
   b,final,_=get(start); soup=BeautifulSoup(b,'html.parser',from_encoding=None)
   if not official(final,domain):raise ValueError('unexpected redirect')
   found=False
   for title,href in notice_links(soup,final):
    y=year_of(title)
    if up.urldefrag(href).url==up.urldefrag(final).url or not official(href,domain) or not useful(title) or len(title)>300:continue
    found=True
    c={'school':sid,'title':title,'url':href,'year':y,'checked':CHECK,'kind':'공식 공지','official':True}
    if deep and attachment_extension(href):
     try:
      c['evidence']=extract_attachment(href);c['snippet']=evidence_summary(c['evidence'])
     except Exception as e:c['snippet']='PDF 추출 실패: '+type(e).__name__
    candidates.append(c)
   if found:official_checked=True
   else:notices.append(f'{sid} 공식 공지: 편입 공지 링크 미인식')
  except Exception as e:notices.append(f'{sid} 공식 공지: {type(e).__name__}')
 if not official_checked:errors.extend(notices)
 if deep and official_checked:
    details=[x for x in candidates if x.get('official') and not attachment_extension(x['url'])
             and re.search(r'모집\s*요강|입시결과|입학결과|성적|커트라인',x['title'])]
    details=list({entry['url']:entry for entry in details}.values())
    for c in sorted(details,key=lambda x:x.get('year')==year,reverse=True)[:5]:
     try:
      bb,fu,_=get(c['url']);
      if not official(fu,domain):continue
      page=BeautifulSoup(bb,'html.parser')
      for a in page.select('a[href]'):
       href=up.urljoin(fu,a['href']);title=' '.join(a.stripped_strings)
       if not official(href,domain) or not attachment_extension(href):continue
       if not re.search('편입|모집요강|입시결과|입학결과|성적|결과|다운로드|첨부',title+' '+href):continue
       try:evidence=extract_attachment(href)
       except Exception as e:
        errors.append(f'{sid} 첨부 자료: {type(e).__name__}')
        continue
       candidates.append(dict(c,title=c['title']+' · 첨부 자료',url=href,evidence=evidence,snippet=evidence_summary(evidence)))
     except Exception as e:errors.append(f'{sid} 공지 상세: {type(e).__name__}')
 # Official website icon (not necessarily the university emblem).
 if domain and not s.get('logo'):
  try:
   b,final,_=get('https://www.'+domain,1024*1024)
   if official(final,domain):
    page=BeautifulSoup(b,'html.parser'); icon=next((t.get('href') for t in page.select('link[href]') if 'icon' in ' '.join(t.get('rel',[])).lower()),None)
    if icon:
     u=up.urljoin(final,icon)
     if official(u,domain):s['logo']=u;s['logoType']='공식 홈페이지 아이콘'
  except Exception:pass
 # Only simple, unambiguous official PDF tables are eligible for a provisional count.
 if deep and '(' not in s['name']:
  for c in [x for x in candidates if x.get('official') and x.get('year') and attachment_extension(x['url'])=='pdf' and re.search(r'모집\s*요강',x['title']) and not re.search('예정|계획|추가|변경|정정',x['title'])][:3]:
   try:
    q=pdf_quota(c['url'],c['year'])
    if q is not None:c['provisionalSeats']=q[0];c['provisionalPage']=q[1]
   except Exception:pass
 return candidates,errors,search_errors,official_checked


def import_catalog(csv_path,school_path=None):
 """Import official data.go.kr CSV exports; keep historical IDs by matching names/campus/region."""
 def read(p):
  b=pathlib.Path(p).read_bytes()
  for enc in ('utf-8-sig','cp949'):
   try:return list(csv.DictReader(io.StringIO(b.decode(enc))))
   except UnicodeDecodeError:pass
  raise ValueError('Unsupported CSV encoding')
 def norm(s):return re.sub(r'\s+','',s).replace('대학교','대').replace('대학','대').replace('국립','')
 def region(s):return {'서울특별시':'서울','경기도':'경기','인천광역시':'인천','부산광역시':'부산','대구광역시':'대구','대전광역시':'대전','울산광역시':'울산','광주광역시':'광주','강원특별자치도':'강원','강원도':'강원','충청북도':'충북','충청남도':'충남','전북특별자치도':'전북','전라북도':'전북','전라남도':'전남','경상북도':'경북','경상남도':'경남','제주특별자치도':'제주','세종특별자치시':'세종'}.get(s,s)
 d=json.loads((DATA/'catalog.json').read_text(encoding='utf-8')); old=d['schools']; rows=read(csv_path); websites={}
 if school_path:
  for x in read(school_path):
   u=x.get('홈페이지주소',''); host=up.urlsplit(u if '://' in u else 'https://'+u).hostname
   if host:websites[norm(x.get('학교명',''))]=host.removeprefix('www.')
 latest=max(int(x.get('연도','0') or 0) for x in rows); added=0; seen=set()
 for x in rows:
  if int(x.get('연도','0') or 0)!=latest:continue
  name=x.get('학교명',''); dep=x.get('학과명',''); st=x.get('학과상태명',''); program=' '.join(str(x.get(k,'')) for k in ['학위과정명','학교학과특성명','주야과정명']); r=region(x.get('시도명',''))
  if not name or not r or not re.search(r'간호(학과|학부|과|전공|학전공|학)',dep) or re.search(r'폐과|폐지',st) or re.search(r'대학원|전공심화|특별과정|계약학과',program):continue
  if not ('학사' in program or '4' in x.get('수업연한','')):continue
  candidates=[s for s in old if s['region']==r and norm(s['name'])==norm(name)]
  if len(candidates)!=1:
   # Avoid silently merging campuses; city used where available.
   base=norm(name).split('(')[0]; matches=[s for s in old if s['region']==r and norm(s['name']).split('(')[0]==base]
   if len(matches)==1:candidates=matches
  if len(candidates)==1:s=candidates[0]
  else:
   sid=f'{name}|{r}|{x.get("시군구명","")}'
   s=next((a for a in old if a['id']==sid),None)
   if s is None:
    s={'id':sid,'name':name,'region':r,'type':'전문대학' if '전문' in x.get('학교구분명','') else '대학교','hospitalType':'확인 필요','hospital':'','domain':'','logo':'','noticeUrl':'','history':{},'methods':[],'methodYear':None,'eligibility':'확인 필요','notes':''};old.append(s);added+=1
  s['catalogStatus']=f'{latest} 공공데이터 학과 목록 확인';s['catalogSource']='https://www.data.go.kr/data/15107737/standard.do';s['domain']=s.get('domain') or websites.get(norm(name),'');seen.add(s['id'])
 d['catalogStatus']=f'{latest} 공공데이터 대조 {len(seen)}곳 · 초기 후보 포함';write(d);print(f'added {added}; matched {len(seen)}')


def write(d):
 (DATA/'catalog.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');(DATA/'catalog.js').write_text('window.CATALOG='+json.dumps(d,ensure_ascii=False).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n',encoding='utf-8')


def apply_school_directory(data):
 """Seed official homepage domains without changing established source mappings."""
 directory=ROOT/'scripts/school_domains.json'
 if not directory.exists():return
 records=json.loads(directory.read_text(encoding='utf-8'))
 for school in data['schools']:
  record=records['schools'].get(school['id'])
  if not record:continue
  if not school.get('domain'):
   school.update(domain=record['domain'],universityHomepage=record['homepage'],domainSource=records['source'])
  if not school.get('noticeUrl') and official(record.get('noticeUrl',''),school['domain']):
   school['noticeUrl']=record['noticeUrl']
  if not school.get('admissionUrl') and official(record.get('admissionUrl',''),school['domain']):
   school['admissionUrl']=record['admissionUrl']

def apply_review(d):
 path=ROOT/'reviewed.json'
 if not path.exists():return
 by={s['id']:s for s in d['schools']}
 for r in json.loads(path.read_text(encoding='utf-8')):
  s=by[r['school']];year=str(r['year']);v=r['seats'];source=r['source'];
  if type(v) is not int or v<0 or not official(source,s.get('domain','')) or not r.get('evidence'):raise ValueError(f'Invalid review: {r}')
  old=s['history'].get(year)
  new={'seats':v,'status':'공식 확인','source':source,'checked':r.get('checked',CHECK),'note':r['evidence'],'applicants':r.get('applicants'),'competition':r.get('competition')}
  for key in ('methods','eligibility','eligibilityNote','nursingStudent','schedule','scheduleSource','scheduleSources','scheduleNotes','scheduleChecked','track','schoolName','campus','sourceType','sourcePage','sourcePrintedPage','sourceSection','officialListing','supplementalSource','documentUrl','explicitZero','seatsByEntryYear'):
   if key in r:new[key]=r[key]
  if old and old.get('status')=='공식 확인' and any(old.get(k)!=new.get(k) for k in ('seats','applicants','competition')):
   s.setdefault('revisions',[]).append({'year':year,'previous':old,'current':new,'replaced':CHECK})
  s['history'][year]=new
  if 'methods' in r:s['methods']=r['methods'];s['methodYear']=int(year)
  if 'eligibility' in r:s['eligibility']=r['eligibility']
  if 'logo' in r and official(r['logo'],s.get('domain','')) and official(r.get('logoSource',''),s.get('domain','')):
   s.update(logo=r['logo'],logoType='공식 교표',logoSource=r['logoSource'],logoChecked=r['checked'])


def apply_results(d):
 path=ROOT/'reviewed_results.json'
 if not path.exists():return
 by={s['id']:s for s in d['schools']}
 for r in json.loads(path.read_text(encoding='utf-8')):
  s=by[r['school']];y=str(r['year']);metric=r['metric'];stat=r['statistic'];v=r['value']
  if r.get('track')!='일반편입' or not official(r['source'],s.get('domain','')) or not r.get('evidence') or not isinstance(v,(int,float)) or isinstance(v,bool) or not 0<=v<=100000 or stat not in ['평균','최저','최고','50%컷','70%컷','원문 커트라인','충원순위'] or not r.get('unit') or not r.get('population'):raise ValueError('Invalid reviewed result')
  row={k:r[k] for k in ('metric','statistic','value','unit','population','source','evidence')};row['status']='공식 확인';row['checked']=r.get('checked',CHECK)
  records=s.setdefault('results',{}).setdefault(y,[])
  key=lambda a:(a['metric'],a['statistic'],a['unit'],a['population'])
  old=next((x for x in records if key(x)==key(row)),None)
  if old and old.get('value')!=row['value']:
   s.setdefault('resultRevisions',[]).append({'year':y,'previous':old,'current':row,'replaced':CHECK})
  records[:]=[a for a in records if key(a)!=key(row)]+[row]


def apply_submissions(data):
 """Publish verified submission instructions independently of the seat count."""
 path=ROOT/'reviewed_submissions.json'
 if not path.exists():return
 schools={school['id']:school for school in data['schools']}
 by_year={}
 for row in json.loads(path.read_text(encoding='utf-8')):
  sid,year=row['school'],str(row['year'])
  school=schools[sid]
  entries=by_year.setdefault(year,{})
  if sid in entries:raise ValueError(f'Duplicate submission review: {sid} {year}')
  instructions=row['instructions']
  if not instructions or any(not item.get('stage') or not item.get('method') or
                             not item.get('source','').startswith('https://') or
                             not official(item['source'],school.get('domain','')) for item in instructions):
   raise ValueError(f'Invalid submission review: {sid} {year}')
  entries[sid]=instructions
 data['documentSubmissions']=by_year


def main():
 from check_coverage import apply_coverage, scan as scan_national_coverage
 p=argparse.ArgumentParser();p.add_argument('--catalog-csv');p.add_argument('--school-csv');p.add_argument('--deep',action='store_true');p.add_argument('--all',action='store_true');p.add_argument('--offline',action='store_true');args=p.parse_args()
 if args.catalog_csv:import_catalog(args.catalog_csv,args.school_csv)
 d=json.loads((DATA/'catalog.json').read_text(encoding='utf-8'));apply_school_directory(d);apply_review(d);apply_results(d);apply_submissions(d)
 apply_coverage(d)
 if args.offline:write(d);return
 if args.deep and args.all:scan_national_coverage(d,0)
 # Keep the next shard in the catalog so a delayed scheduler does not skip schools.
 year=NOW.year+(NOW.month>=7);d['year']=max(d.get('year',year),year)
 bucket=d.get('crawl',{}).get('nextBucket',int(NOW.timestamp()//21600)%4)
 todo=[s for s in d['schools'] if args.all or s.get('noticeUrl') or int(hashlib.sha256(s['id'].encode()).hexdigest(),16)%4==bucket]
 candidates={(c['school'],c['url'],c['title']):c for c in d.get('candidates',[])};errors=[];search_errors=[];success=0;official_checks=0
 with cf.ThreadPoolExecutor(max_workers=4) as pool:
  for cs,es,search_es,checked in pool.map(lambda s:collect_school(s,year,args.deep),todo):
   if not es:success+=1
   if checked:official_checks+=1
   errors.extend(es)
   search_errors.extend(search_es)
   for c in cs:candidates[(c['school'],c['url'],c['title'])]=c
 # Parser candidates stay in the review queue. Only reviewed records enter admissions history.
 d['candidates']=sorted(candidates.values(),key=lambda c:(c.get('checked',''),c.get('year') or 0),reverse=True)[:1200]
 news={n['url']:n for n in d.get('news',[])}
 for q in ['간호학과 편입 모집인원','간호대학 정원 교육부 보건복지부','간호학과 편입학 제도 변경']:
  try:
   for n in rss(q)[:25]:
    if re.search(r'간호|편입',n['title']):news[n['url']]=n
  except Exception as e:search_errors.append('뉴스: '+type(e).__name__)
 from email.utils import parsedate_to_datetime
 def stamp(n):
  try:return parsedate_to_datetime(n['date']).timestamp()
  except:return 0
 d['news']=sorted(news.values(),key=stamp,reverse=True)[:100];d['crawl']={'state':'일부 원문 재점검 필요' if errors else '수집 완료','checked':CHECK,'attempted':len(todo),'success':success,'officialChecked':official_checks,'errors':errors[:100],'searchErrors':search_errors[:100],'nextBucket':(bucket+1)%4 if success else bucket};write(d);print(json.dumps(d['crawl'],ensure_ascii=False))
 if success==0 and errors:raise SystemExit('All school checks failed; investigate network/search provider.')
if __name__=='__main__':main()
