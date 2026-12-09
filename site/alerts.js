'use strict';
const subDialog=document.getElementById('subscribeDialog');
const coverageSchools=schools.filter(s=>s.noticeUrl||s.resultUrls?.length);
document.getElementById('subscribeOpen').onclick=()=>{document.getElementById('subCoverage').textContent=`현재 공식 주소 등록 ${coverageSchools.length}/${schools.length}곳 · 직접 선택 ${picked.size}곳 · 관심 대학 ${saved.size}곳 · 실제 접속 성공 여부는 빠른 공지 감시에서 확인`;subDialog.showModal()};
document.getElementById('closeSubscribe').onclick=()=>subDialog.close();
document.getElementById('subscribeForm').onsubmit=async e=>{e.preventDefault();let m=document.getElementById('subMessage'),all=document.getElementById('subScope').value==='all',scope=document.getElementById('subScope').value==='selected'?picked:saved,button=e.target.querySelector('button[type=submit]');if(!all&&!scope.size){m.textContent='먼저 받을 대학을 선택하세요.';return}if(location.protocol==='file:'){m.textContent='로컬 미리보기입니다. 실제 이메일 알림은 배포 후 가능합니다.';return}button.disabled=true;m.textContent='인증 메일 요청 중';try{let r=await fetch('/api/subscribe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:document.getElementById('subEmail').value,all,schools:[...scope],consent:document.getElementById('subConsent').checked})});let d=await r.json();m.textContent=d.message||d.error||'응답 확인 필요'}catch{m.textContent='메일 서비스가 연결되지 않았습니다.'}finally{button.disabled=false}};
async function fastFeed() {
  const status = document.getElementById('liveStatus');
  const configured = `공식 주소 등록 ${coverageSchools.length}/${schools.length}곳`;
  status.textContent = configured + ' · 최근 감시 상태 미확인';
  if (location.protocol === 'file:') return;
  try {
    const response = await fetch('/api/notices');
    if (!response.ok) return;
    const {coverage, notices} = await response.json();
    const current = new Set(coverageSchools.map(school => school.id));
    const checked = coverage.filter(entry => current.has(entry.school));
    const now = Date.now() / 1000;
    const latest = Math.max(0, ...checked.map(entry => entry.checked));
    const fresh = checked.filter(entry => now - entry.checked < 3600).length;
    const time = latest ? new Date(latest * 1000).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}) : '없음';
    const delay = latest && now - latest >= 3600 ? ' · 최근 1시간 동안 성공 기록 없음' : '';
    status.textContent = `${configured} · 최근 1시간 내 성공 ${fresh}곳 · 마지막 성공 ${time}${delay}`;
    document.getElementById('liveNotices').innerHTML = notices.slice(0,8).map(notice =>
      `<p>${esc(notice.school)} · ${a(notice.url,notice.title)}
        <small>${new Date(notice.seen*1000).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})}</small></p>`
    ).join('') || '<p>신규 감지 공지 없음</p>';
  } catch {}
}
fastFeed();
if (location.protocol !== 'file:') setInterval(() => { if (!document.hidden) fastFeed(); }, 300000);
