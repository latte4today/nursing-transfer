import json,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
# Initial directory. Rows are discovery candidates, not verified enrollment or transfer availability.
regions={
'서울':('가톨릭대,강서대,경희대,고려대,삼육대,서울대,성신여대,연세대,이화여대,중앙대,한국성서대,한양대,한국방송통신대','삼육보건대,서울여자간호대,서일대'),
'경기':('대진대,수원대,신한대,아주대,을지대(성남),을지대(의정부),차의과학대,한세대,화성의과학대','경민대,경복대,국제대,동남보건대,두원공과대(안성),두원공과대(파주),부천대,서영대(파주),서정대,수원과학대,수원여대,안산대,여주대,용인예술과학대'),
'인천':('가천대,인천가톨릭대,인하대','경인여대,재능대'),
'부산':('경성대,고신대,국립부경대,동명대,동서대,동아대,동의대,부산가톨릭대,신라대,인제대(부산)','경남정보대,대동대,동의과학대,부산과학기술대,부산여대,부산보건대'),
'대구':('경북대,계명대,대구가톨릭대,대구대','계명문화대,대구과학대,대구보건대,수성대,영남이공대,영진전문대'),
'대전':('건양대,대전대,배재대,우송대,충남대,한남대','대전과학기술대,대전보건대,우송정보대'),
'울산':('울산대','울산과학대,춘해보건대'),
'광주':('광주대,광주여대,남부대,송원대,전남대,조선대,호남대','광주보건대,기독간호대,동강대,서영대(광주),조선간호대'),
'강원':('가톨릭관동대,강원대(춘천),강원대(삼척),강원대(원주),경동대,상지대,연세대(미래),한림대','강릉영동대,세경대,송곡대,송호대,한림성심대'),
'충북':('가톨릭꽃동네대,건국대(글로컬),국립한국교통대,극동대,세명대,유원대,중원대,청주대,충북대','강동대,대원대,충북보건과학대,충청대'),
'충남':('공주대,나사렛대,남서울대,단국대(천안),백석대,선문대,순천향대,중부대,청운대,한서대,호서대','백석문화대,신성대,아산충무? ,혜전대'),
'전북':('국립군산대,우석대,원광대,예수대,전북대,전주대,한일장신대,호원대','군산간호대,군장대,전북과학대,전주비전대'),
'전남':('국립목포대,국립목포해양대?,국립순천대,동신대,목포가톨릭대,세한대,초당대','광양보건대,동아보건대,목포과학대,순천제일대,전남과학대,청암대,한영대'),
'경북':('경운대,경일대,국립경국대,김천대,대구한의대,동국대(WISE),동양대,신경주대,위덕대,영남대','가톨릭상지대,경북과학대,경북보건대,경북전문대,구미대,문경대,선린대,안동과학대,영남외국어대,포항대,호산대'),
'경남':('가야대,경남대,경상국립대,국립창원대,부산대,영산대(양산),인제대(김해)','거제대,경남도립거창대,김해대,동원과학기술대,마산대,진주보건대,창원문성대'),
'제주':('제주대','제주관광대,제주한라대'),
}
# Hospital classifications are working references, not a claim about guaranteed employment/clinical placements.
hosp={ '가톨릭대':'서울성모병원','경희대':'경희대학교병원','고려대':'고려대학교 안암병원','삼육대':'삼육서울병원','서울대':'서울대학교병원','연세대':'세브란스병원','이화여대':'이대목동병원·이대서울병원','중앙대':'중앙대학교병원','한양대':'한양대학교병원','가천대':'가천대 길병원','인하대':'인하대병원','아주대':'아주대학교병원','을지대(성남)':'을지대학교의료원','을지대(의정부)':'의정부을지대학교병원','차의과학대':'차병원','고신대':'고신대학교복음병원','동아대':'동아대학교병원','인제대(부산)':'인제대학교 부산백병원','인제대(김해)':'인제대학교 백병원','경북대':'경북대학교병원','계명대':'계명대학교 동산병원','대구가톨릭대':'대구가톨릭대학교병원','건양대':'건양대학교병원','충남대':'충남대학교병원','울산대':'울산대학교병원','전남대':'전남대학교병원','조선대':'조선대학교병원','가톨릭관동대':'국제성모병원','강원대(춘천)':'강원대학교병원','강원대(삼척)':'강원대학교병원','강원대(원주)':'강원대학교병원','연세대(미래)':'원주세브란스기독병원','한림대':'한림대학교의료원','건국대(글로컬)':'건국대학교 충주병원','충북대':'충북대학교병원','단국대(천안)':'단국대학교병원','순천향대':'순천향대학교 부속병원','원광대':'원광대학교병원','전북대':'전북대학교병원','동국대(WISE)':'동국대학교 경주병원','영남대':'영남대학교병원','경상국립대':'경상국립대학교병원','부산대':'부산대학교병원','제주대':'제주대학교병원'}
# Separate same-foundation hospitals from university medical centers.
related={'삼육대','가천대','차의과학대','인제대(김해)','가톨릭관동대'}
domains={'가톨릭대':'catholic.ac.kr','경희대':'khu.ac.kr','고려대':'korea.ac.kr','삼육대':'syu.ac.kr','서울대':'snu.ac.kr','연세대':'yonsei.ac.kr','이화여대':'ewha.ac.kr','중앙대':'cau.ac.kr','한양대':'hanyang.ac.kr','가천대':'gachon.ac.kr','인하대':'inha.ac.kr','아주대':'ajou.ac.kr','을지대(성남)':'eulji.ac.kr','을지대(의정부)':'eulji.ac.kr','차의과학대':'cha.ac.kr','성신여대':'sungshin.ac.kr','한세대':'hansei.ac.kr','신한대':'shinhan.ac.kr','대진대':'daejin.ac.kr','수원대':'suwon.ac.kr','한국성서대':'bible.ac.kr','강서대':'gangseo.ac.kr','고신대':'kosin.ac.kr','동아대':'donga.ac.kr','경북대':'knu.ac.kr','계명대':'kmu.ac.kr','대구가톨릭대':'cu.ac.kr','건양대':'konyang.ac.kr','충남대':'cnu.ac.kr','울산대':'ulsan.ac.kr','전남대':'jnu.ac.kr','조선대':'chosun.ac.kr','가톨릭관동대':'cku.ac.kr','강원대(춘천)':'kangwon.ac.kr','강원대(삼척)':'kangwon.ac.kr','강원대(원주)':'kangwon.ac.kr','연세대(미래)':'yonsei.ac.kr','한림대':'hallym.ac.kr','건국대(글로컬)':'kku.ac.kr','충북대':'chungbuk.ac.kr','단국대(천안)':'dankook.ac.kr','순천향대':'sch.ac.kr','원광대':'wku.ac.kr','전북대':'jbnu.ac.kr','동국대(WISE)':'dongguk.ac.kr','영남대':'yu.ac.kr','경상국립대':'gnu.ac.kr','부산대':'pusan.ac.kr','제주대':'jejunu.ac.kr','인제대(부산)':'inje.ac.kr','인제대(김해)':'inje.ac.kr'}
notices={'이화여대':'https://admission.ewha.ac.kr/admission/html/transfer/notice.asp','가천대':'https://admission.gachon.ac.kr/admission/html/transfer/notice.asp','연세대':'https://admission.yonsei.ac.kr/seoul/admission/html/transfer/guide.asp','고려대':'https://oku.korea.ac.kr/','가톨릭대':'https://songeui.catholic.ac.kr/nursing/admission/transfer.do'}
# Earlier conversation figures: do not treat as independently verified, even when an admissions homepage exists.
prior={'이화여대':(4,6,['편입영어','서류'],'여성만 지원 · 2027 간호학 4 / 글로벌건강간호 2'),'가천대':(5,5,['편입영어'],'동일전공 제한 확인 필요'),'가톨릭대':(8,4,['편입영어','학점'],'동일전공 제한 확인 필요'),'고려대':(1,0,['전공필기'],'일반편입 미선발 여부 재확인'),'경희대':(0,0,[],'미선발 여부 재확인'),'인하대':(0,0,[],'미선발 여부 재확인'),'중앙대':(14,None,['편입영어'],''),'아주대':(12,None,['편입영어','면접'],''),'을지대(성남)':(9,None,['공인영어','학점','면접'],''),'을지대(의정부)':(6,None,['공인영어','학점','면접'],''),'삼육대':(9,None,['편입영어'],''),'차의과학대':(9,None,['서류','면접'],''),'한양대':(1,None,['편입영어'],''),'연세대':(11,13,['논술'],''),'건국대(글로컬)':(3,15,[],''),'전남대':(11,12,[],''),'한림대':(8,6,[],''),'부산대':(3,3,[],''),'충북대':(7,0,[],''),'연세대(미래)':(None,4,[],''),'가톨릭관동대':(None,7,[],'')}
rows=[]
for region,(regular,junior) in regions.items():
 for kind, names in [('대학교',regular),('전문대학',junior)]:
  for name in names.split(','):
   if '?' in name: continue
   name=name.strip(); r={'id':name,'name':name,'region':region,'type':kind,'catalogStatus':'초기 목록·공식 명단 대조 필요','hospitalType':('동일재단·관계' if name in related else '대학병원·의료원') if name in hosp else '확인 필요','hospital':hosp.get(name,''),'domain':domains.get(name,''),'noticeUrl':notices.get(name,''),'logo':'','history':{},'methods':[],'methodYear':None,'eligibility':'확인 필요','notes':''}
   if name in prior:
    a,b,methods,notes=prior[name];r.update(methods=methods,methodYear=2027 if b is not None else 2026,notes=notes)
    for y,v in [(2026,a),(2027,b)]:
     if v is not None:r['history'][str(y)]={'seats':v,'status':'참고·재검증 필요','source':notices.get(name,''),'applicants':None,'competition':None,'checked':'2026-12-02'}
   if name=='이화여대':r['history']['2027'].update(status='공식 확인',source='https://admission.ewha.ac.kr/upload/GUIDES/20261125164435DWJL58.pdf#page=4',note='PDF 4쪽: 간호학전공 4명, 글로벌건강간호학전공 2명')
   rows.append(r)
meta={'generated':'2026-12-02','catalogSource':'https://www.kabone.or.kr/mainbusin/nurse01perform.do','catalogStatus':'초기 후보 목록 · 공공데이터 및 인증현황 대조 필요','year':2027,'schools':rows,'news':[],'candidates':[],'crawl':{'state':'미실행','checked':None,'errors':[]}}
(root/'site/data/catalog.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(len(rows))
