// Cloudflare Pages Function. No email addresses are committed to GitHub.
const json=(o,status=200,headers={})=>new Response(JSON.stringify(o),{status,headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',...headers}});
const now=()=>Math.floor(Date.now()/1000);
const token=()=>crypto.randomUUID()+crypto.randomUUID();
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
const q=(e,sql,...args)=>e.DB.prepare(sql).bind(...args);
const first=(e,sql,...args)=>q(e,sql,...args).first();
const all=async(e,sql,...args)=>(await q(e,sql,...args).all()).results;
const run=(e,sql,...args)=>q(e,sql,...args).run();
const eq=async(a,b)=>!!a&&!!b&&(await hash(a))===(await hash(b));
const validURL=s=>{try{return new URL(s).protocol==='https:'}catch{return false}};
const origin=e=>String(e.SITE_URL||'').replace(/\/$/,'');
async function mail(e,to,subject,body,key){
 const r=await fetch('https://api.resend.com/emails',{method:'POST',headers:{Authorization:`Bearer ${e.RESEND_API_KEY}`,'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify({from:e.MAIL_FROM,to:[to],subject,text:body})});
 if(!r.ok){
  const error=new Error('mail provider '+r.status);
  error.providerStatus=r.status;
  throw error;
 }
}
function allowedBrowserOrigin(request,e){
 const caller=request.headers.get('Origin');
 const permitted=[origin(e),...String(e.ALLOWED_ORIGINS||'').split(',').map(value=>value.trim())];
 return caller===new URL(request.url).origin&&permitted.some(value=>validURL(value)&&new URL(value).origin===caller);
}
const subscribeWindow=300;
const subscribeAttempts=8;
async function allowSubscribe(request,e,t){
 const client=request.headers.get('CF-Connecting-IP')||'unknown';
 const period=Math.floor(t/subscribeWindow);
 const key=await hash(e.INGEST_SECRET+':subscribe:'+period+':'+client);
 // Existing Pages deployments provision this table on the first subscription request.
 await run(e,'CREATE TABLE IF NOT EXISTS subscribe_limits (id TEXT PRIMARY KEY, period INTEGER NOT NULL, hits INTEGER NOT NULL)');
 await run(e,'DELETE FROM subscribe_limits WHERE period < ?',period);
 const row=await first(e,`INSERT INTO subscribe_limits(id,period,hits) VALUES(?,?,1)
   ON CONFLICT(id) DO UPDATE SET hits=subscribe_limits.hits+1 WHERE subscribe_limits.hits<?
   RETURNING hits`,key,period,subscribeAttempts);
 return Boolean(row);
}
async function noticeFeed(request,e,context){
 const cache=globalThis.caches?.default;
 const key=new URL('/api/notices',request.url).href;
 if(cache){
  const hit=await cache.match(key);
  if(hit)return hit;
 }
 const result=json({notices:await all(e,'SELECT school,title,url,seen FROM notices WHERE notify=1 ORDER BY seen DESC LIMIT 100'),coverage:await all(e,'SELECT school,checked FROM baselines ORDER BY school')},200,{'Cache-Control':'public, max-age=60'});
 if(cache&&context?.waitUntil)context.waitUntil(cache.put(key,result.clone()).catch(error=>console.warn('Notice cache:',error.message)));
 return result;
}
export async function onRequest(context){
 const {request,env:e}=context;
 const path=new URL(request.url).pathname.replace(/\/$/,'');
 if(!e.DB)return json({error:'공지 데이터베이스 미설정'},503);
 const mailReady=Boolean(e.RESEND_API_KEY&&e.MAIL_FROM&&validURL(origin(e))&&e.INGEST_SECRET);
 try{
 if(request.method==='GET'&&path==='/api/notices'){
  return await noticeFeed(request,e,context);
 }
 if(request.method!=='POST')return json({error:'허용되지 않는 요청'},405);
 if(path!=='/api/ingest'&&!mailReady)return json({error:'메일 서비스 미설정'},503);
 // Server-to-server ingestion is authenticated; browser writes are same-origin only.
 if(path!=='/api/ingest'&&!allowedBrowserOrigin(request,e))return json({error:'잘못된 요청 출처'},403);
 if(Number(request.headers.get('Content-Length')||0)>500000)return json({error:'요청 크기 초과'},413);
 const raw=await request.text();if(raw.length>500000)return json({error:'요청 크기 초과'},413);
 let b;
 try{b=JSON.parse(raw)}catch{return json({error:'잘못된 요청 형식'},400)}
 if(!b||typeof b!=='object'||Array.isArray(b))return json({error:'잘못된 요청 형식'},400);
 const t=now();
 if(path==='/api/subscribe'){
  if(!await allowSubscribe(request,e,t))return json({error:'요청이 너무 많습니다. 잠시 뒤 다시 시도하세요.'},429,{'Retry-After':String(subscribeWindow-t%subscribeWindow)});
  const email=String(b.email||'').trim().toLowerCase(),scope=Array.isArray(b.schools)?[...new Set(b.schools.filter(x=>typeof x==='string'&&x.length<100))].slice(0,250):[];
  if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)||email.length>254||b.consent!==true||(!scope.length&&b.all!==true))return json({error:'이메일, 범위 및 동의를 확인하세요.'},400);
  const old=await first(e,'SELECT * FROM subscriptions WHERE email=?',email);
  const accepted={message:'요청을 확인했습니다. 인증이 필요한 경우 가입 이메일의 메일함을 확인해 주세요.'};
  if(old?.state==='active'||(old&&t-old.last_request<300))return json(accepted);
  if(!old&&(await first(e,'SELECT count(*) AS n FROM subscriptions')).n>=20)return json({error:'등록 한도 초과'},429);
  const code=token(),id=old?.id||crypto.randomUUID(),ch=await hash(code);
  const saved=await run(e,`INSERT INTO subscriptions(id,email,scope,state,confirm_hash,confirm_until,created,last_request)
   VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(email) DO UPDATE SET scope=excluded.scope,state=excluded.state,
   confirm_hash=excluded.confirm_hash,confirm_until=excluded.confirm_until,last_request=excluded.last_request
   WHERE subscriptions.state='pending' AND subscriptions.last_request<=excluded.last_request-300`,id,email,JSON.stringify(b.all===true?[]:scope),'pending',ch,t+86400,t,t);
  if(!saved.meta.changes)return json(accepted);
  try{await mail(e,email,'간호편입 공지 알림 구독 확인',`아래 주소를 열어 구독을 확인하세요 (24시간 이내).\n${origin(e)}/subscription.html#confirm=${code}\n요청하지 않았다면 무시하세요.`,`confirm-${ch}`)}catch(err){
   if([400,401,403,422].includes(err.providerStatus)){
    await run(e,'DELETE FROM subscriptions WHERE id=? AND state=? AND confirm_hash=?',id,'pending',ch);
    if(err.providerStatus===403||err.providerStatus===422)return json({error:'현재 발신 서비스에서 이 주소로 인증 메일을 보낼 수 없습니다.'},422);
   }
   throw err;
  }
  return json(accepted);
 }
 if(path==='/api/confirm'){
  const ch=await hash(String(b.token||'')),s=await first(e,'SELECT * FROM subscriptions WHERE confirm_hash=? AND state=? AND confirm_until>=?',ch,'pending',t);
  if(!s)return json({error:'만료되었거나 이미 사용한 인증 링크입니다.'},400);
  const uh=await hash(e.INGEST_SECRET+':unsub:'+s.id);
  // Only an explicit POST confirms, not a link scanner's GET.
  const result=await run(e,'UPDATE subscriptions SET state=?,active_at=?,confirm_hash=NULL,unsub_hash=? WHERE id=? AND state=? AND confirm_hash=?','active',t,uh,s.id,'pending',ch);
  if(!result.meta.changes)return json({error:'이미 처리된 요청'},409);
  // Delivery links derive from a server-side secret and subscription id, never store raw tokens.
  return json({message:'구독이 활성화되었습니다.',unsubscribe:`${origin(e)}/subscription.html#unsubscribe=${await hash(e.INGEST_SECRET+':unsub:'+s.id)}`});
 }
 if(path==='/api/unsubscribe'){
  const active=await first(e,'SELECT id FROM subscriptions WHERE state=? AND unsub_hash=?','active',String(b.token||''));
  const id=active?.id;
  if(!id)return json({message:'이미 해지되었거나 유효하지 않은 링크입니다.'});
  await e.DB.batch([q(e,'DELETE FROM deliveries WHERE subscription=?',id),q(e,'DELETE FROM subscriptions WHERE id=?',id)]);return json({message:'구독 해지 및 이메일 삭제가 완료되었습니다.'});
 }
 if(path==='/api/ingest'){
  if(!e.INGEST_SECRET||!await eq(request.headers.get('Authorization'),`Bearer ${e.INGEST_SECRET}`))return json({error:'인증 실패'},401);
  if(!Array.isArray(b.checks)||b.checks.length>300)return json({error:'잘못된 수집 데이터'},400);
  let added=0,sent=0,failed=0;
  for(const c of b.checks){
   if(!c||typeof c.school!=='string'||c.school.length>100||!Array.isArray(c.items)||c.items.length>150)continue;
   const prior=await first(e,'SELECT school FROM baselines WHERE school=?',c.school);
   // First successful crawl is baseline, never send old announcements as new.
   const rows=[];for(const x of c.items){if(!x||typeof x.title!=='string'||x.title.length>350||typeof x.url!=='string'||x.url.length>2000||!validURL(x.url))continue;
    const id=await hash(c.school+'\n'+x.url+'\n'+x.title+'\n'+(x.revision||''));
    rows.push([id,c.school,x.title,x.url,t,prior?1:0]);
   }
   for(let i=0;i<rows.length;i+=15){const chunk=rows.slice(i,i+15);const r=await run(e,'INSERT OR IGNORE INTO notices(id,school,title,url,seen,notify) VALUES '+chunk.map(()=>'(?,?,?,?,?,?)').join(','),...chunk.flat());added+=r.meta.changes;}
   await run(e,'INSERT INTO baselines(school,checked) VALUES(?,?) ON CONFLICT(school) DO UPDATE SET checked=excluded.checked',c.school,t);
  }
  const subs=mailReady?await all(e,'SELECT * FROM subscriptions WHERE state=?','active'):[];
  for(const s of subs){const scope=JSON.parse(s.scope),pending=await all(e,'SELECT n.* FROM notices n WHERE n.notify=1 AND n.seen>=? AND (json_array_length(?)=0 OR n.school IN (SELECT value FROM json_each(?))) AND NOT EXISTS(SELECT 1 FROM deliveries d WHERE d.subscription=? AND d.notice=n.id) ORDER BY n.seen,n.id LIMIT 300',s.active_at,s.scope,s.scope,s.id);
   for(const n of pending.filter(x=>!scope.length||scope.includes(x.school)).slice(0,15)){
    const link=`${origin(e)}/subscription.html#unsubscribe=${await hash(e.INGEST_SECRET+':unsub:'+s.id)}`;
    try{await mail(e,s.email,`[간호편입] ${n.school} 신규·변경 공지`,`${n.title}\n${n.url}\n\n간호학과 포함 여부 및 세부 내용은 원문을 확인하세요.\n구독 해지: ${link}`,`notice-${s.id}-${n.id}`);await run(e,'INSERT OR IGNORE INTO deliveries(subscription,notice,sent) VALUES(?,?,?)',s.id,n.id,t);sent++}catch{failed++}
   }
  }
  await run(e,'DELETE FROM subscriptions WHERE state=? AND confirm_until<?','pending',t);
  return json({added,sent,failed},failed?502:200);
 }
 return json({error:'없는 경로'},404);
 }catch(err){console.error('API failure:',err.message);return json({error:'서비스 처리 실패. 잠시 후 다시 시도하세요.'},503)}
}
