'use strict';
const $=s=>document.querySelector(s), data=window.CATALOG, schools=data.schools.filter(s=>!s.archived), maxYear=data.year;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe=u=>{try{const x=new URL(u);return ['https:','http:'].includes(x.protocol)?esc(x.href):''}catch{return ''}};
const a=(url,label)=>safe(url)?`<a href="${safe(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`:'';
let saved=new Set();try{saved=new Set(JSON.parse(localStorage.getItem('nursing-saved')||'[]'))}catch{};
let picked=new Set();try{picked=new Set(JSON.parse(localStorage.getItem('nursing-picked')||'[]').filter(id=>schools.some(s=>s.id===id)))}catch{};let draftPicked=new Set();
let tab='schools',visible=48,tableMode=false,selected=[];
const fields=['search','year','period','region','type','hospital','method','status','eligibility','includeUnknown','sort'];
const yr=()=>Number($('#year').value);
const rec=(s,y=yr())=>s.history?.[y]?.status==='공식 확인'?s.history[y]:null;
const publicationStatus=(s,y)=> {
  const check=data.nationalCoverage?.[y]?.[s.id];
  const guide=data.officialGuidelines?.[y]?.[s.id];
  if (rec(s,y)) return '모집인원 공식 확인';
  if (s.admissionsStatus?.[y]?.status==='요강 공고 · 모집인원 추후 발표') return s.admissionsStatus[y].status;
  if (guide?.url) return '공고 확인 · 모집인원 미확인';
  if (s.admissionsStatus?.[y]?.status==='최종 요강 공고 예정') return s.admissionsStatus[y].status;
  if (check?.notice?.url) return '공고 확인 · 모집인원 미확인';
  if (s.admissionsStatus?.[y]?.status==='미발표') return '미발표';
  if (check?.state==='편입 공지 확인 · 새 요강 미감지') return '공고 미감지';
  return '공고 확인 필요';
};
const admissionsStatus=(s,y=yr())=>{
  const record=rec(s,y);
  if(record) return record.seats===0?'미선발':'공식 확인';
  const status=publicationStatus(s,y);
  return status==='공고 확인 필요' ? (s.admissionsStatus?.[y]?.status||'미확인') : status;
};
const seat=(s,y=yr())=>rec(s,y)?.seats??null,change=s=>seat(s)!==null&&seat(s,yr()-1)!==null?seat(s)-seat(s,yr()-1):null;
const methods=s=>rec(s)?.methods||[];
function logo(s) {
  const bundled = window.CAMPUS_LOGOS?.[s.id];
  const original = s.logoType === '공식 교표' ? safe(s.logo) : '';
  const src = bundled ? 'assets/campus-logos/' + esc(bundled.file) : original;
  const title = bundled ? (bundled.sourceClass === 'official' ? '대학 홈페이지 이미지' : '학교 교표') : (original ? '공식 교표' : '교표 미확보');
  return `<div class="mark school-icon${src?' has-emblem':''}" title="${title}" aria-hidden="true"><span class="school-icon-placeholder"></span>${src?`<img src="${src}" alt="" loading="lazy" decoding="async" data-school-emblem>`:''}</div>`;
}
const searchLink=(s,y)=>`https://www.google.com/search?q=${encodeURIComponent(`${s.name} ${y}학년도 편입학 모집요강 간호학과${s.domain?' site:'+s.domain:''}`)}`;
const fmt=n=>n===null||n===undefined?'—':n.toLocaleString('ko-KR');const diff=n=>n===null?'전년 비교 불가':n===0?'전년과 동일':`전년 대비 ${n>0?'+':''}${n}명`;
function filter(){let q=$('#search').value.toLowerCase().replace(/\s/g,''),r=$('#region').value,t=$('#type').value,h=$('#hospital').value,m=$('#method').value,z=$('#status').value,e=$('#eligibility').value;return schools.filter(s=>{let v=seat(s),me=methods(s);return (!picked.size||picked.has(s.id))&&(!q||[s.name,s.hospital,s.region,s.nursingLocation?.address].join(' ').toLowerCase().replace(/\s/g,'').includes(q))&&(!r||(r==='capital'?['서울','경기','인천'].includes(s.region):s.region===r))&&(!t||s.type===t)&&(!h||(h==='any'?['대학병원·의료원','동일재단·관계'].includes(s.hospitalType):h===s.hospitalType))&&(!m||(m==='noessay'?(me.length>0&&!me.includes('논술'))||(!me.length&&$('#includeUnknown').checked):m==='unknown'?!me.length:me.includes(m)))&&(!e||(e==='nursingStudent'?rec(s)?.nursingStudent===true:(rec(s)?.eligibility||'확인 필요')===e))&&(!z||(z==='positive'?v>0:z==='zero'?v===0:z==='unknown'?!rec(s):z==='unpublished'?admissionsStatus(s)==='미발표':z==='undetected'?admissionsStatus(s)==='공고 미감지':z==='private'?admissionsStatus(s)==='미공개':z==='failed'?admissionsStatus(s)==='수집 실패':z==='results'?(s.results?.[yr()]||[]).length>0:rec(s)?.status==='공식 확인'))&&(tab!=='saved'||saved.has(s.id))})}
const koreaView = [36.35, 127.8];
let campusMap, campusPins, detailCampusMap, mapLoadFailed = false;
let mappedSchools = '';
const campusMarkers = new Map();

function hasCampusLocation(s) {
  return Number.isFinite(s?.nursingLocation?.lat) && Number.isFinite(s.nursingLocation.lon);
}

function makeCampusMap(container, center, zoom) {
  const map = L.map(container, {scrollWheelZoom:false}).setView(center, zoom);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom:19,
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  }).addTo(map);
  return map;
}

function campusMarker(s) {
  const {lat, lon, campus} = s.nursingLocation;
  const name = s.name + ' · ' + campus;
  return L.marker([lat, lon], {
    alt:name, title:name,
    icon:L.divIcon({className:'campus-pin', iconSize:[28,32], iconAnchor:[14,28], popupAnchor:[0,-27]})
  });
}

function renderCampusMap() {
  if ($('#schoolView').hidden) return;
  const rows = selected.filter(hasCampusLocation);
  const status = $('#campusMapStatus');
  const picker = $('#campusMapSchool');
  status.textContent = `검색 결과 ${selected.length}곳 중 위치 확인 ${rows.length}곳 · 핀은 간호학과 캠퍼스 인근`;
  if (!window.L) {
    status.textContent += mapLoadFailed ? ' · 지도를 불러오지 못했습니다.' : ' · 지도 불러오는 중';
    return;
  }
  if (!campusMap) {
    campusMap = makeCampusMap('campusMap', koreaView, 7);
    campusPins = L.layerGroup().addTo(campusMap);
    campusMap.on('popupclose', () => { picker.value = ''; });
  }
  campusMap.invalidateSize({pan:false});
  const signature = rows.map(s => s.id).sort().join(',');
  if (mappedSchools === signature) return;
  mappedSchools = signature;
  campusPins.clearLayers();
  campusMarkers.clear();
  picker.replaceChildren(new Option('지도에서 학교 선택', ''));
  picker.disabled = !rows.length;
  const points = rows.map(s => {
    const name = s.name + ' · ' + s.nursingLocation.campus;
    const content = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = name;
    const address = document.createElement('p');
    address.textContent = s.nursingLocation.address;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'secondary';
    button.textContent = '학교 상세 보기';
    button.addEventListener('click', () => detail(s));
    content.append(title, address, button);
    const marker = campusMarker(s).bindPopup(content, {autoPanPadding:[18,18]}).addTo(campusPins);
    marker.on('popupopen', () => { picker.value = s.id; });
    campusMarkers.set(s.id, marker);
    return marker.getLatLng();
  });
  rows.slice().sort((a,b) => a.name.localeCompare(b.name,'ko')).forEach(s => {
    picker.add(new Option(s.name + ' · ' + s.nursingLocation.campus, s.id));
  });
  if (points.length) campusMap.fitBounds(points, {padding:[30,30], maxZoom:12});
  else campusMap.setView(koreaView, 7);
}

function focusHomeCampus(id) {
  const marker = campusMarkers.get(id);
  if (!marker) return;
  campusMap.setView(marker.getLatLng(), Math.max(campusMap.getZoom(), 14), {animate:false});
  marker.openPopup();
}

function nursingAddress(s) {
  const location = s.nursingLocation;
  if (!location?.address) return '<p class="muted">간호학과 도로명주소 미확인</p>';
  const map = hasCampusLocation(s) ? '<div id="detailCampusMap" class="campus-map detail-campus-map" aria-label="간호학과 캠퍼스 지도"></div>' : '';
  return `<div class="detail-campus"><p><strong>${esc(location.campus)}</strong><br>${esc(location.address)}</p>${map}${a(location.source,'대학 주소 안내')}</div>`;
}

function clearDetailCampusMap() {
  detailCampusMap?.remove();
  detailCampusMap = undefined;
}

function renderDetailCampusMap(s) {
  const container = $('#detailCampusMap');
  if (!container || detailCampusMap) return;
  if (!window.L) {
    container.textContent = mapLoadFailed ? '지도를 불러오지 못했습니다.' : '지도 불러오는 중';
    return;
  }
  container.textContent = '';
  detailCampusMap = makeCampusMap(container, [s.nursingLocation.lat,s.nursingLocation.lon], 15);
  campusMarker(s).addTo(detailCampusMap);
}

let detailSchool;
function refreshLoadedMaps() {
  renderCampusMap();
  if ($('#detail').open) renderDetailCampusMap(detailSchool);
}

const documentStage = '서류 제출';

function submissionFor(school, year=yr()) {
  return rec(school, year)?.documentSubmissions ?? data.documentSubmissions?.[year]?.[school.id] ?? [];
}

function renderSubmission(school, year) {
  const rules = submissionFor(school, year);
  if (!rules.length) {
    const notice = data.officialGuidelines?.[year]?.[school.id];
    const fallback = seat(school, year) === 0 ? '일반편입 미선발' : '제출 방법 미확인';
    return `<div class="detail-block"><h3>서류 제출 방법</h3><p class="muted">${fallback} ${a(notice?.url, '입학처 원문')}</p></div>`;
  }
  const schedule = scheduleFor(school, year);
  const rows = rules.map(rule => {
    const period = rule.period ?? (rule.scheduleKey && schedule.find(entry => entry.stage === rule.scheduleKey)?.value);
    return `<div><dt>${esc(rule.stage)}</dt><dd><strong>${esc(rule.method)}</strong>
      ${period ? `<span>${esc(period)}</span>` : ''}
      ${rule.note ? `<small class="schedule-note">${esc(rule.note)}</small>` : ''}
      <small class="schedule-source">${a(rule.source, '입학처 제출 안내')}</small>
    </dd></div>`;
  }).join('');
  return `<div class="detail-block"><h3>서류 제출 방법</h3><dl class="schedule-preview schedule-detail">${rows}</dl></div>`;
}

function scheduleFor(s, year=yr()) {
  const reviewed = rec(s, year);
  const saved = s.scheduleByYear?.[year] ?? {
    schedule:reviewed?.schedule, source:reviewed?.scheduleSource || reviewed?.source,
    reviewedDate:reviewed?.scheduleChecked || reviewed?.checked,
    notes:reviewed?.scheduleNotes, sources:reviewed?.scheduleSources
  };
  const automatic = data.automaticSchedules?.[year]?.[s.id];
  const preferAutomatic = automatic && (!saved.reviewedDate || saved.reviewedDate <= automatic.checked.slice(0,10));
  const dates = {};
  for (const record of preferAutomatic ? [saved, automatic] : [automatic, saved]) {
    for (const [key, value] of Object.entries(record?.schedule || {})) {
      if (!value) continue;
      const stage = /^(?:서류\s*제출|서류\s*접수)$/.test(key) ? documentStage : key;
      const prior = dates[stage];
      const sameValue = prior?.value === value;
      // Keep a verified start date when an update confirms the same submission deadline.
      if (stage === documentStage && record.checked && prior?.value.includes(' ~ ')
          && prior.value.split(' ~ ')[1] + ' 마감' === value) continue;
      dates[stage] = {
        stage, value,
        note:record.notes?.[key] || (sameValue ? prior.note : ''),
        source:record.sources?.[key] || (sameValue ? prior.source : record.source) || record.source,
        checked:record.checked || record.reviewedDate
      };
    }
  }
  return Object.values(dates).sort((a,b) => {
    const aDate = a.value.match(/^\d{4}-\d{2}-\d{2}/)?.[0] || '';
    const bDate = b.value.match(/^\d{4}-\d{2}-\d{2}/)?.[0] || '';
    if (!aDate || !bDate) return Number(!aDate) - Number(!bDate);
    return aDate.localeCompare(bDate);
  });
}

function scheduleValue(full) {
  const match = /^(\d{4})-(\d{2})-(\d{2})(?: (\d{2}:\d{2}))?(?:\s*~\s*(?:(\d{4})-(\d{2})-(\d{2})(?: (\d{2}:\d{2}))?|(\d{2}:\d{2})))?(?:\s+(도착 마감|소인 기준|마감|예정|이후|시작))?$/.exec(full);
  if (!match) return `<span class="schedule-date">${esc(full==='별도 필기·면접 없음'?'별도 고사 없음':full)}</span>`;
  const [, , month, day, startTime, , endMonth, endDay, endTime, sameDayEnd, qualifier] = match;
  const date = month+'/'+day + (endDay ? '–'+endMonth+'/'+endDay : '');
  const clock = endDay
    ? [startTime && startTime+' 시작', endTime && endTime+' 마감'].filter(Boolean).join(' · ')
    : [startTime,sameDayEnd].filter(Boolean).join('–');
  const note = qualifier === '예정' || !clock ? qualifier : '';
  const clockNote = clock && qualifier && qualifier !== '예정' && !(endDay && endTime && qualifier === '마감') ? ' '+qualifier : '';
  return `<span class="schedule-primary"><span class="schedule-date">${date}</span>${note?` <span class="schedule-state">${note}</span>`:''}</span>`+
    (clock?`<span class="schedule-time">${clock}${clockNote}</span>`:'');
}

const summaryScheduleStages = new Set([
  '원서접수', documentStage, '필기고사', '시험', '면접', '1단계 합격 발표', '합격자 발표'
]);

function renderSchedule(s, expanded=false) {
  const schedule = scheduleFor(s);
  const entries = expanded ? schedule : schedule.filter(entry => summaryScheduleStages.has(entry.stage));
  const submission = !expanded && submissionFor(s)[0];
  if (!entries.length) {
    if (!submission) return '<p class="schedule-empty">'+(seat(s)===0?'일반편입 미선발':'전형 일정 미확인')+'</p>';
    entries.push({stage:documentStage,value:submission.period || '일정 미확인'});
  }
  if (!entries.some(entry => entry.stage === documentStage)) {
    const application = entries.findIndex(entry => entry.stage === '원서접수');
    entries.splice(application + 1, 0, {stage:documentStage,value:'일정 미확인'});
  }
  return '<dl class="schedule-preview'+(expanded?' schedule-detail':'')+'" aria-label="전형 일정">'+entries.map(({stage,value,note,source,checked})=>{
    const label = stage === documentStage ? '서류접수' : stage;
    const meta = expanded && source
      ? '<small class="schedule-source">'+a(source,'공식 출처')+(checked?' · '+esc(checked.slice(0,10))+' 확인':'')+'</small>'
      : '';
    const how = stage === documentStage && submission
      ? `<strong class="schedule-note">${esc(submission.method)} · ${esc(submission.stage)}</strong>` : '';
    const displayValue = stage === documentStage && submission?.period ? submission.period : value;
    return `<div><dt>${esc(label)}</dt><dd title="${esc(displayValue)}">${expanded?esc(displayValue):scheduleValue(displayValue)}${how}${note?`<small class="schedule-note">${esc(note)}</small>`:''}${meta}</dd></div>`;
  }).join('')+'</dl>';
}
function render(){renderPicked();selected=filter();const sort=$('#sort').value;const desc=(a,b)=>a===null?b===null?0:1:b===null?-1:b-a;selected.sort((a,b)=>Number(seat(a)===null)-Number(seat(b)===null)||({seats:()=>desc(seat(a),seat(b)),change:()=>desc(change(a),change(b)),last:()=>desc(seat(a,yr()-1),seat(b,yr()-1)),competition:()=>{let x=rec(a)?.competition??null,y=rec(b)?.competition??null;return x===null?(y===null?0:1):y===null?-1:x-y},name:()=>0,region:()=>a.region.localeCompare(b.region,'ko')}[sort]())||a.name.localeCompare(b.name,'ko'));
$('#count').textContent=selected.length;
const checked = schools.filter(s => data.nationalCoverage?.[yr()]?.[s.id]?.attempted).length;
$('#coverageSummary').textContent=`${yr()}학년도 모집인원 공식 확인 ${schools.filter(s=>rec(s)?.status==='공식 확인').length}/${schools.length}곳 · 서류 제출 방법 확인 ${schools.filter(s=>submissionFor(s).length).length}곳 · 공식 모집요강 링크 ${Object.keys(data.officialGuidelines?.[yr()] || {}).length}곳 · 전국 점검 기록 ${checked}/${schools.length}곳`;
$('#savedCount').textContent=saved.size;
$('#admissionChart').hidden=tab!=='schools';
if(tab==='schools'){
 const previous = selected.filter(s=>seat(s,yr()-1)!==null).length;
 $('#priorYearCoverage').textContent = `${yr()-1}학년도 모집 확인 ${previous}/${selected.length}곳`;
 renderSeatChart($('#admissionPlot'),selected);
}
const shown=selected.slice(0,visible);$('#schools').innerHTML=!shown.length?'<div class="empty">해당 조건에 맞는 대학이 없습니다. 미확인 정보가 제외되었을 수 있습니다.</div>':tableMode?'<div class="table-wrap"><table><thead><tr><th>대학</th><th>지역</th><th>병원</th><th>모집인원</th><th>전년</th><th>전형</th><th>전형일정</th><th>상태</th><th>관심</th></tr></thead><tbody>'+shown.map(s=>`<tr><td><button data-open="${esc(s.id)}">${esc(s.name)}</button></td><td>${esc(s.region)}</td><td>${esc(s.hospital||s.hospitalType)}</td><td>${fmt(seat(s))}</td><td>${fmt(seat(s,yr()-1))}</td><td>${esc(methods(s).join(' · ')||'미확인')}</td><td class="table-schedule">${renderSchedule(s)}</td><td>${esc(admissionsStatus(s))}</td><td><button class="star ${saved.has(s.id)?'on':''}" data-save="${esc(s.id)}">${saved.has(s.id)?'★':'☆'}</button></td></tr>`).join('')+'</tbody></table></div>':shown.map(s=>{const v=seat(s),d=change(s),r=rec(s);return `<article class="school-card"><div class="card-top"><span class="tag">${esc(s.region)} · ${s.type==='전문대학'?'전문대':'대학'}</span><button aria-label="관심 대학" class="star ${saved.has(s.id)?'on':''}" data-save="${esc(s.id)}">${saved.has(s.id)?'★':'☆'}</button></div>${renderSchedule(s)}<div><div class="seat">${v===null?'—':fmt(v)} <small>${v===null?'미확인':'명'}</small></div><span class="diff ${d>0?'up':d<0?'down':''}">${diff(d)}</span></div><div class="tags"><span class="tag ${r?.status==='공식 확인'?'confirmed':r?'ref':''}">${esc(admissionsStatus(s))}</span>${methods(s).slice(0,3).map(m=>`<span class="tag">${esc(m)}</span>`).join('')}</div><div class="school-mark">${logo(s)}<button type="button" class="school-name school-detail" data-open="${esc(s.id)}">${esc(s.name)}</button><span class="hospital-text">${esc(s.hospital||s.hospitalType)}</span></div></article>`}).join('');$('#more').hidden=selected.length<=visible;renderCampusMap();renderCompare()}
function renderSeatChart(container, list) {
  const year = yr();
  const missing = [
    { label: `${year - 1}학년도 미확인`, schools: [] },
    { label: `${year}학년도 미확인`, schools: [] },
    { label: '두 학년도 모두 미확인', schools: [] },
  ];
  const records = [];
  for (const school of list) {
    const current = seat(school, year), previous = seat(school, year - 1);
    if (current !== null || previous !== null) records.push({ school, current, previous });
    if (current !== null && previous === null) missing[0].schools.push(school);
    if (current === null && previous !== null) missing[1].schools.push(school);
    if (current === null && previous === null) missing[2].schools.push(school);
  }
  if (!list.length) {
    container.innerHTML = '<p class="muted">조건에 맞는 대학이 없습니다.</p>';
    return;
  }
  const max = Math.max(1, ...records.flatMap(r => [r.current ?? 0, r.previous ?? 0]));
  const bar = (value, type, labelYear) => `<div class="seat-series ${type}"><span class="seat-track" aria-hidden="true">${value === null ? '' : `<i class="${value === 0 ? 'is-zero' : ''}" style="--bar-width:${100 * value / max}%"></i>`}</span><span class="series-number" aria-label="${labelYear}학년도 ${value === null ? '미확인' : value + '명'}">${value === null ? '—' : value}</span></div>`;
  const rows = records.map(({ school, current, previous }) => {
    const delta = current === null || previous === null ? null : current - previous;
    return `<li class="seat-chart-row"><button class="seat-school" data-open="${esc(school.id)}">${logo(school)}<span>${esc(school.name)}</span></button><div class="seat-bars">${bar(current, 'current', year)}${bar(previous, 'previous', year - 1)}</div><span class="seat-delta ${delta > 0 ? 'gain' : delta < 0 ? 'loss' : ''}">${delta === null ? '—' : (delta > 0 ? '+' : '') + delta + '명'}</span></li>`;
  }).join('');
  const gaps = missing.filter(group => group.schools.length);
  const unavailable = gaps.reduce((count, group) => count + group.schools.length, 0);
  const coverage = unavailable ? `<details class="seat-coverage">
    <summary>전년 비교 불가 ${unavailable}곳 <span>비교 가능 ${list.length - unavailable}곳</span></summary>
    ${gaps.map(group => `<details class="seat-gap"><summary>${esc(group.label)} ${group.schools.length}곳</summary><div class="gap-schools">${group.schools.map(school => `<button data-open="${esc(school.id)}">${esc(school.name)}</button>`).join('')}</div></details>`).join('')}
  </details>` : '';
  container.innerHTML = `<div class="seat-chart-legend"><span class="legend-current">${year}학년도</span><span class="legend-previous">${year - 1}학년도</span><span>— 미확인</span><span class="legend-delta">전년 차이</span></div>${rows ? `<ul class="seat-chart-list" aria-label="대학별 일반편입 모집인원, 단위 명">${rows}</ul>` : '<p class="muted">두 학년도 모두 미확인입니다.</p>'}${coverage}`;
}

function renderCompare() {
  $('#comparePanel').hidden = tab !== 'saved' || !selected.length;
  if (tab === 'saved') renderSeatChart($('#comparison'), selected);
}
function renderOfficialGuide(school, year) {
  const guide = data.officialGuidelines?.[year]?.[school.id];
  const verified = rec(school, year);
  const monitoring = data.guidelineMonitor?.[year]?.[school.id] || '';
  const correction = data.scheduleMonitor?.[year]?.[school.id] || '';
  const pending = /접속 실패|링크 미인식|재점검|점검 실패|최신 확인 필요/.test(monitoring) ||
    /정정 공지 확인 필요|대조 실패|공식 일정 충돌/.test(correction) ||
    (/정정|수정|변경/.test(guide?.title || '') && /확인 필요/.test(guide?.status || ''));
  const now = Date.now();
  const upcoming = pending && scheduleFor(school, year).some(entry => {
    if (entry.stage !== '원서접수' && entry.stage !== documentStage && !entry.stage.startsWith('최종 원본')) return false;
    const date = entry.value.match(/\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?/g)?.at(-1);
    if (!date) return false;
    const cutoff = Date.parse(date.includes(' ') ? date.replace(' ', 'T') + ':00+09:00' : date + 'T23:59:59+09:00');
    return cutoff >= now && cutoff - now <= 72 * 3600000;
  });
  const links = guide
    ? `${a(guide.url, '공식 모집요강 공지')}${guide.attachment ? ' ' + a(guide.attachment, '모집요강 PDF') : ''}`
    : a(school.guideUrl || verified?.officialListing, '공식 모집요강');
  return links + (guide?.reference ? " " + a(guide.reference, "입학처 모집요강 페이지") : "") + (guide ? ` <span class="muted">${esc(guide.status)}</span>` : '') +
    (upcoming ? '<p class="warning">마감 임박 · 최신 공지는 입학처 재확인 필요</p>' : '');
}
function renderPublishedGuides() {
  const guides = Object.entries(data.officialGuidelines?.[yr()] || {});
  if (!guides.length) return '';
  return '<h2>공식 모집요강</h2>' + guides.map(([school, guide]) =>
    `<article class="news-item">${a(guide.url, school + ' · ' + guide.title)}
      <small>${esc(guide.status)}${guide.attachment ? ' · ' + a(guide.attachment, 'PDF') : ''}</small>
    </article>`).join('');
}
function detail(s){clearDetailCampusMap();detailSchool=s;const y=yr(),n=Number($('#period').value),years=Array.from({length:n},(_,i)=>y-n+1+i),max=Math.max(1,...years.map(v=>seat(s,v)||0));$('#detailContent').innerHTML=`<div class="detail-top">${logo(s)}<div><h2>${esc(s.name)}</h2><span class="muted">${esc(s.region)} · ${esc(s.type)} · ${esc(s.catalogStatus||'')}</span></div></div><div class="detail-block"><h3>${y}학년도 일반편입</h3><div class="seat">${fmt(seat(s))} <small>명</small></div><p>${esc(admissionsStatus(s))} · ${diff(change(s))}</p><p>${esc(rec(s)?.note||s.notes||'세부 지원자격과 일정은 모집요강 확인 필요')}</p>${a(rec(s)?.source,'모집인원 출처')} ${rec(s)?.checked?'<small>확인 '+esc(rec(s).checked)+'</small>':''} ${renderOfficialGuide(s, y)} ${a(s.admissionUrl,'입학처')} ${a(s.noticeUrl,'입학처 공지')} ${a(searchLink(s,y),'공식 자료 검색')}</div><div class="detail-block"><h3>간호학과 주소</h3>${nursingAddress(s)}</div><div class="detail-block"><h3>병원 및 전형</h3><p>병원: ${esc(s.hospitalType)} ${esc(s.hospital||'')} ${a(s.hospitalSource,'병원 관계 출처')}</p><p>${esc(s.rosterNote||'')} ${a(s.rosterNoteSource,'학교·캠퍼스 출처')}</p><p>전형: ${esc(methods(s).join(' · ')||'해당 학년도 미확인')}<br>지원 자격: ${esc(rec(s)?.eligibility||'미확인')}<br>${esc(rec(s)?.eligibilityNote||'')}</p></div>${renderSubmission(s, y)}<div class="detail-block"><h3>전형일정</h3>${renderSchedule(s,true)}</div><div class="detail-block"><h3>최근 ${n}년 모집인원</h3><div class="trend">${years.map(v=>`<div class="trend-col"><b>${fmt(seat(s,v))}</b><div class="bar ${seat(s,v)===null?'unknown':''}" style="height:${seat(s,v)===null?4:Math.max(3,90*seat(s,v)/max)}px"></div><span>${v}</span></div>`).join('')}</div><div class="table-wrap"><table><thead><tr><th>학년도</th><th>TO</th><th>지원자</th><th>경쟁률</th><th>출처</th></tr></thead><tbody>${years.reverse().map(v=>{let r=rec(s,v);return `<tr><td>${v}</td><td>${fmt(r?.seats)}</td><td>${fmt(r?.applicants)}</td><td>${r?.competition??'—'}</td><td>${a(r?.source,r?.status||'자료')||esc(admissionsStatus(s,v))}</td></tr>`}).join('')}</tbody></table></div></div><div class="detail-block"><h3>공개 합격성적 · 충원</h3><p class="muted">평균은 최저 합격점이 아닙니다. 원문 지표, 단위, 대상 집단을 따로 표시합니다.</p><div class="table-wrap"><table><thead><tr><th>학년도</th><th>지표</th><th>통계</th><th>성적</th><th>대상</th><th>출처</th></tr></thead><tbody>${years.map(v=>(s.results?.[v]||[]).map(r=>`<tr><td>${v}</td><td>${esc(r.metric)}</td><td>${esc(r.statistic)}</td><td>${fmt(r.value)} ${esc(r.unit)}</td><td>${esc(r.population)}</td><td>${a(r.source,r.status)}<br><small>${esc(r.evidence)} · 확인 ${esc(r.checked||'미확인')}</small></td></tr>`).join('')).join('')||'<tr><td colspan="6">공개 성적 미확인 (미공개와 구분)</td></tr>'}</tbody></table></div>${(s.resultUrls||[]).map(u=>a(u,'공식 입시결과')).join(' ')} ${a(searchLink(s,y)+'%20입시결과','입시결과 검색')}</div><div class="detail-block"><h3>수집된 관련 공지</h3>${(data.candidates||[]).filter(c=>c.school===s.id).slice(0,10).map(c=>`<p>${a(c.url,c.title)} <small>검토 대기</small></p>`).join('')||'<p>수집된 공지 없음</p>'}</div>`;if (!$('#detail').open) $('#detail').showModal();renderDetailCampusMap(s)}
function renderNews(){
  const items=data.news||[], c=data.candidates||[];
  const news=items.map(n=>`<article class="news-item">${a(n.url,n.title)}<small>${esc(n.date||'날짜 미확인')} · ${esc(n.source||'기사')} · 자동 수집</small></article>`).join('');
  $('#news').innerHTML=renderPublishedGuides()+(news||'<div class="empty">아직 자동 수집 결과가 없습니다. 배포 후 업데이트됩니다.</div>');
  $('#candidates').innerHTML=c.length?c.slice(0,150).map(n=>`<article class="news-item">${a(n.url,n.title)}<small>${esc(n.school)} · ${esc(n.year||'학년도 미확인')} · ${esc(n.checked)} · 검토 대기</small>${n.snippet?`<p class="muted">${esc(n.snippet)}</p>`:''}</article>`).join(''):'<div class="empty">검토 대기 자료 없음</div>';
}
function save(id){saved.has(id)?saved.delete(id):saved.add(id);try{localStorage.setItem('nursing-saved',JSON.stringify([...saved]))}catch{}render()}
function reset(){picked.clear();persistPicked();for(const id of fields){if(['year','period','sort'].includes(id))continue;const x=$('#'+id);if(x.type==='checkbox')x.checked=false;else x.value=''}visible=48;render()}
function selectTab(t){tab=t;document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===t));$('#schoolView').hidden=t==='news';$('#newsView').hidden=t!=='news';visible=48;render();if(t==='news')renderNews()}
function exportCsv(){let rows=[['대학','지역','학교유형','병원','학년도','일반편입','전년','증감','전형','검증 상태','출처'],...selected.map(s=>[s.name,s.region,s.type,s.hospital||s.hospitalType,yr(),seat(s)??'',seat(s,yr()-1)??'',change(s)??'',methods(s).join(' / '),admissionsStatus(s),rec(s)?.source||''])];let csv='\ufeff'+rows.map(r=>r.map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(',')).join('\n');const l=document.createElement('a');l.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));l.download=`간호편입-${yr()}.csv`;l.click();setTimeout(()=>URL.revokeObjectURL(l.href),1000)}
$('#year').innerHTML=Array.from({length:12},(_,i)=>`<option value="${maxYear-i}">${maxYear-i}학년도</option>`).join('');for(const r of [...new Set(schools.map(s=>s.region))].sort())$('#region').add(new Option(r,r));$('#headlineYear').textContent=`${maxYear}학년도`;$('#dataStatus').textContent=data.catalogStatus;$('#lastCheck').textContent=data.crawl?.checked?`입시자료 최근 점검 ${data.crawl.checked}`:'자동 수집 미실행';
$('#campusMapLibrary').addEventListener('load', refreshLoadedMaps);
$('#campusMapLibrary').addEventListener('error', () => {
  mapLoadFailed = true;
  refreshLoadedMaps();
});
$('#campusMapSchool').addEventListener('change', e => {
  if (e.target.value) focusHomeCampus(e.target.value);
  else campusMap?.closePopup();
});
$('#detail').addEventListener('close', () => {
  if (!$('#detail').open) clearDetailCampusMap();
});
fields.forEach(id=>$('#'+id).addEventListener(id==='search'?'input':'change',()=>{visible=48;render()}));$('#reset').onclick=reset;$('#more').onclick=()=>{visible+=48;render()};$('#viewToggle').onclick=()=>{tableMode=!tableMode;$('#viewToggle').textContent=tableMode?'카드 보기':'표 보기';render()};$('#export').onclick=exportCsv;$('#closeDetail').onclick=()=>$('#detail').close();$('#detail').addEventListener('click',e=>{if(e.target===$('#detail'))$('#detail').close()});$('#clearSaved').onclick=()=>{saved.clear();try{localStorage.removeItem('nursing-saved')}catch{}render()};document.querySelectorAll('nav button[data-tab]').forEach(b=>b.onclick=()=>selectTab(b.dataset.tab));document.addEventListener('click',e=>{let b=e.target.closest('[data-save]');if(b){e.stopPropagation();save(b.dataset.save);return}let o=e.target.closest('[data-open]');if(o)detail(schools.find(s=>s.id===o.dataset.open))});document.addEventListener('error', event => {
  const image = event.target;
  if (!image.matches?.('img[data-school-emblem]')) return;
  image.parentElement.classList.remove('has-emblem');
  image.parentElement.title = '교표 이미지 로드 실패';
  image.remove();
}, true);
render();


function persistPicked(){try{localStorage.setItem('nursing-picked',JSON.stringify([...picked]))}catch{}}
function renderPicked(){ $('#schoolPickerOpen').textContent=`학교 직접 선택 · ${picked.size?picked.size+'곳':'전체'}`; $('#schoolChips').innerHTML=[...picked].slice(0,8).map(id=>{const name=schools.find(s=>s.id===id)?.name||id;return `<button class="pick-chip" data-remove-pick="${esc(id)}" aria-label="${esc(name)} 선택 해제">${esc(name)} ×</button>`}).join('')+(picked.size>8?`<span class="muted">외 ${picked.size-8}곳</span>`:'');}
function matchingPicker(){const q=$('#schoolPickerSearch').value.replace(/\s/g,'').toLowerCase();return schools.filter(s=>!q||`${s.name} ${s.region}`.replace(/\s/g,'').toLowerCase().includes(q)).sort((a,b)=>a.name.localeCompare(b.name,'ko'));}
function renderPicker(){const list=matchingPicker();$('#pickCount').textContent=`${draftPicked.size}곳 선택 · ${list.length}곳 표시`;$('#schoolPickerList').innerHTML=list.map(s=>`<label class="pick-option"><input type="checkbox" data-pick="${esc(s.id)}" ${draftPicked.has(s.id)?'checked':''}><span>${esc(s.name)} <small>${esc(s.region)} · ${esc(s.type)}</small></span></label>`).join('')||'<p>검색 결과가 없습니다.</p>'}
$('#schoolPickerOpen').onclick=()=>{draftPicked=new Set(picked);$('#schoolPickerSearch').value='';renderPicker();$('#schoolPicker').showModal()};$('#schoolPickerSearch').oninput=renderPicker;$('#schoolPickerList').onchange=e=>{const id=e.target.dataset.pick;if(!id)return;e.target.checked?draftPicked.add(id):draftPicked.delete(id);$('#pickCount').textContent=`${draftPicked.size}곳 선택 · ${matchingPicker().length}곳 표시`};$('#pickShown').onclick=()=>{matchingPicker().forEach(s=>draftPicked.add(s.id));renderPicker()};$('#pickNone').onclick=()=>{draftPicked.clear();renderPicker()};$('#pickApply').onclick=()=>{picked=new Set(draftPicked);persistPicked();visible=48;$('#schoolPicker').close();render()};$('#pickCancel').onclick=$('#schoolPickerClose').onclick=()=>$('#schoolPicker').close();$('#schoolChips').onclick=e=>{const id=e.target.dataset.removePick;if(id){picked.delete(id);persistPicked();visible=48;render()}};
const audit=data.audit||{};$('#auditSummary').innerHTML=`<div class="audit-grid"><span>대조 후 후보 <b>${schools.length}곳</b></span><span>공식 TO 확인 (${maxYear}) <b>${schools.filter(s=>s.history?.[maxYear]?.status==='공식 확인').length}곳</b></span><span>공지 URL 등록 <b>${schools.filter(s=>s.noticeUrl||s.resultUrls?.length).length}곳</b></span><span>공개 성적 확인 <b>${schools.filter(s=>Object.values(s.results||{}).some(v=>v.length)).length}곳</b></span></div><p class="muted">전국 공식 명단 대조: ${esc(audit.rosterStatus||'미완료')} · 이메일 실수신: 미검증</p>`;
if (Number.isInteger(data.crawl?.attempted) && Number.isInteger(data.crawl?.success)) {
  const detail = document.createElement('p');
  detail.className = 'muted';
  detail.textContent = `최근 상세 수집 ${data.crawl.attempted}곳 점검 · ${data.crawl.success}곳 오류 없이 처리 · ${data.crawl.checked}`;
  $('#auditSummary').append(detail);
}

const nationalRows = data.nationalCoverage?.[maxYear] || {};
if (Object.keys(nationalRows).length) {
  const panel = document.createElement('details');
  panel.innerHTML = `<summary>${maxYear}학년도 전국 학교별 확인 기록</summary>
    <p class="muted">공고 미감지는 확인한 게시판에서 해당 학년도 요강을 찾지 못한 상태입니다.</p>
    <label>학교 검색 <input type="search" placeholder="대학 또는 캠퍼스명"></label>
    <label>공고 상태 <select>
      <option value="">전체</option><option>모집인원 공식 확인</option>
      <option>공고 확인 · 모집인원 미확인</option><option>요강 공고 · 모집인원 추후 발표</option><option>공고 미감지</option>
      <option>미발표</option><option>최종 요강 공고 예정</option><option>공고 확인 필요</option>
    </select></label>
    <div class="table-wrap"><table>
    <thead><tr><th scope="col">대학·캠퍼스</th><th scope="col">공식 모집인원</th><th scope="col">최근 점검</th><th scope="col">공식 경로</th></tr></thead>
    <tbody></tbody></table></div>`;
  const search = panel.querySelector('input');
  const publication = panel.querySelector('select');
  const rows = panel.querySelector('tbody');
  const ordered = [...schools].sort((left, right) => left.name.localeCompare(right.name, 'ko'));
  function renderNationalRows() {
    const query = search.value.replace(/\s/g, '').toLowerCase();
    rows.innerHTML = ordered.filter(school => school.name.replace(/\s/g, '').toLowerCase().includes(query) &&
        (!publication.value || publicationStatus(school,maxYear)===publication.value))
      .map(school => {
        const check = nationalRows[school.id];
        const record = rec(school, maxYear);
        const link = a(record?.source, '모집인원 출처') ||
          a(school.admissionsStatus?.[maxYear]?.source, '입학처 발표 안내') ||
          a(data.officialGuidelines?.[maxYear]?.[school.id]?.url || check?.notice?.url, '모집요강 공지') ||
          a(school.noticeUrl || check?.board, '편입 공지') || a(school.admissionUrl, '입학처') ||
          a(school.universityHomepage, '대학 홈페이지');
        const quota = record ? (record.seats === 0 ? '미선발 (0명)' : `${record.seats}명`) : esc(publicationStatus(school,maxYear));
        const timestamp = check?.attempted?.slice(0, 16).replace('T', ' ');
        return `<tr><th scope="row">${esc(school.name)}</th><td>${quota}</td>
          <td>${esc(check?.state || '첫 점검 대기')}${timestamp ? '<br><small>' + esc(timestamp) + ' KST</small>' : ''}</td>
          <td>${link || '주소 확인 중'}</td></tr>`;
      }).join('') || '<tr><td colspan="4">검색 결과가 없습니다.</td></tr>';
  }
  search.addEventListener('input', renderNationalRows);
  publication.addEventListener('change', renderNationalRows);
  panel.addEventListener('toggle', () => { if (panel.open && !rows.childElementCount) renderNationalRows(); });
  $('#auditSummary').append(panel);
}
