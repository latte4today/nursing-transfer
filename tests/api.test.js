import test from 'node:test';import assert from 'node:assert/strict';import {DatabaseSync} from 'node:sqlite';import {readFileSync} from 'node:fs';import {onRequest} from '../functions/api/[[route]].js';
const db=new DatabaseSync(':memory:');db.exec(readFileSync(new URL('../schema.sql',import.meta.url),'utf8'));
const D1={prepare(sql){return {bind(...a){return {first:async()=>db.prepare(sql).get(...a),all:async()=>({results:db.prepare(sql).all(...a)}),run:async()=>({meta:{changes:Number(db.prepare(sql).run(...a).changes)}})}}}},batch:async a=>Promise.all(a.map(x=>x.run()))};
const env={DB:D1,SITE_URL:'https://test.example',RESEND_API_KEY:'fake',MAIL_FROM:'test@example.com',INGEST_SECRET:'test-secret'};
const mail=[];let fail=false;let rejectedAddress='';globalThis.fetch=async(url,opts)=>{assert.equal(url,'https://api.resend.com/emails');if(fail)return new Response('',{status:500});if(rejectedAddress&&JSON.parse(opts.body).to.includes(rejectedAddress))return new Response('',{status:403});mail.push({...JSON.parse(opts.body),key:opts.headers['Idempotency-Key']});return new Response('{}',{status:200})};
async function call(path,b,opts={}){const method=b===undefined?'GET':'POST';const response=await onRequest({request:new Request(env.SITE_URL+'/api/'+path,{method,headers:{Origin:env.SITE_URL,Authorization:'Bearer test-secret',...opts},...(b===undefined?{}:{body:JSON.stringify(b)})}),env});return {status:response.status,...await response.json()}}
const item=(title,url='https://uni.ac.kr/notice/1')=>({title,url});const scan=(school,items)=>({school,items});
test('registration, consent, confirmation, baseline, scope, retry, dedup, unsubscribe',async()=>{
 assert.equal((await call('subscribe',{email:'person@example.com',consent:false,all:true})).status,400);
 assert.equal((await call('subscribe',{email:'person@example.com',consent:true,all:true},{Origin:'https://evil.example'})).status,403);
 const sub=await call('subscribe',{email:'person@example.com',consent:true,schools:['A']});assert.equal(sub.status,200);assert.equal(mail.length,1);
 const token=mail[0].text.match(/#confirm=([^\n]+)/)[1];
 const again=await call('subscribe',{email:'person@example.com',consent:true,schools:['A']});
 assert.equal(again.message,sub.message);
 assert.equal(mail.length,1);
 assert.equal((await call('ingest',{checks:[scan('A',[item('기존')]),scan('B',[item('기존')])]})).sent,0);
 assert.equal((await call('confirm',{token:'bad'})).status,400);const active=await call('confirm',{token});assert.equal(active.status,200);assert.equal((await call('confirm',{token})).status,400);
 const checks=[scan('A',[item('기존'),item('신규','https://uni.ac.kr/notice/2')]),scan('B',[item('신규','https://uni.ac.kr/notice/3')])];
 assert.equal((await call('ingest',{checks},{Authorization:'bad'})).status,401);
 fail=true;assert.equal((await call('ingest',{checks})).status,502);fail=false;
 assert.equal((await call('ingest',{checks})).sent,1);assert.equal(mail.length,2);assert.match(mail[1].text,/신규/);
 assert.equal((await call('ingest',{checks})).sent,0);assert.equal(mail.length,2);
 const feed=await call('notices');assert.equal(feed.notices.length,2);assert.equal(feed.coverage.length,2);assert.ok(!JSON.stringify(feed).includes('person@example.com'));
 const unsub=active.unsubscribe.split('#unsubscribe=')[1];assert.equal((await call('unsubscribe',{token:unsub})).status,200);assert.equal(db.prepare('SELECT count(*) n FROM subscriptions').get().n,0);
 assert.equal((await call('ingest',{checks:[scan('A',[item('새 공지','https://uni.ac.kr/notice/4')])]})).sent,0);
});

test('public notice ingestion runs without a configured mail provider',async()=>{
 const endpoint=path=>new URL('/api/'+path,env.SITE_URL);
 const read=path=>new Request(endpoint(path));
 const post=(path,key,body)=>new Request(endpoint(path),{
  method:'POST',headers:{Authorization:'Bearer '+key},body:JSON.stringify(body)
 });
 const unconfiguredMail={DB:D1,INGEST_SECRET:env.INGEST_SECRET};
 const response=await onRequest({request:post('ingest',env.INGEST_SECRET,{
  checks:[scan('C',[item('initial')])]
 }),env:unconfiguredMail});
 assert.equal(response.status,200);
 assert.equal((await response.json()).sent,0);
 const feed=await onRequest({request:read('notices'),env:unconfiguredMail});
 assert.equal(feed.status,200);
 assert.ok((await feed.json()).coverage.some(row=>row.school==='C'));
 const unauthenticated=await onRequest({
  request:post('ingest','undefined',{checks:[]}),env:{DB:D1}
 });
 assert.equal(unauthenticated.status,401);
});

test('malformed JSON and non-object payloads return 400',async()=>{
 for(const body of ['{','null','[]']){
  const response=await onRequest({request:new Request(env.SITE_URL+'/api/subscribe',{
   method:'POST',headers:{Origin:env.SITE_URL},body
  }),env});
  assert.equal(response.status,400);
  assert.equal(response.headers.get('Cache-Control'),'no-store');
 }
});
test('subscriptions are limited before invalid codes are checked',async()=>{
 const headers={'CF-Connecting-IP':'192.0.2.20'};
 for(let n=0;n<8;n++)assert.equal((await call('subscribe',{},headers)).status,400);
 const rejected=await call('subscribe',{},headers);
 assert.equal(rejected.status,429);
 assert.equal((await call('subscribe',{},{'CF-Connecting-IP':'192.0.2.21'})).status,400);
});
test('additional configured origins must still be same-origin',async()=>{
 const alternate='https://preview.example';
 const config={...env,ALLOWED_ORIGINS:alternate};
 const post=(target,origin)=>onRequest({request:new Request(target+'/api/subscribe',{
  method:'POST',headers:{Origin:origin,'CF-Connecting-IP':'192.0.2.22'},body:'{}'
 }),env:config});
 const allowed=await post(alternate,alternate);
 assert.equal(allowed.status,400);
 assert.equal((await allowed.json()).error,'이메일, 범위 및 동의를 확인하세요.');
 assert.equal(allowed.headers.get('Cache-Control'),'no-store');
 const mismatch=await post(env.SITE_URL,alternate);
 assert.equal((await mismatch.json()).error,'잘못된 요청 출처');
 const withoutConfig=await onRequest({request:new Request(alternate+'/api/subscribe',{
  method:'POST',headers:{Origin:alternate},body:'{}'
 }),env});
 assert.equal((await withoutConfig.json()).error,'잘못된 요청 출처');
});
test('expired confirmations are rejected and public notice responses are cacheable',async()=>{
 const status=await call('subscribe',{email:'expired@example.com',consent:true,all:true},{'CF-Connecting-IP':'192.0.2.23'});
 assert.equal(status.status,200);
 const expiredToken=mail.at(-1).text.match(/#confirm=([^\n]+)/)[1];
 db.prepare('UPDATE subscriptions SET confirm_until=0 WHERE email=?').run('expired@example.com');
 assert.equal((await call('confirm',{token:expiredToken})).status,400);
 const response=await onRequest({request:new Request(env.SITE_URL+'/api/notices'),env});
 assert.equal(response.headers.get('Cache-Control'),'public, max-age=60');
});

test('a rejected sender test leaves no pending subscription',async()=>{
 rejectedAddress='rejected@example.com';
 try{
  const response=await call('subscribe',{email:rejectedAddress,consent:true,all:true},{'CF-Connecting-IP':'192.0.2.25'});
  assert.equal(response.status,422);
  assert.equal(db.prepare('SELECT count(*) n FROM subscriptions WHERE email=?').get(rejectedAddress).n,0);
 }finally{rejectedAddress=''}
});
