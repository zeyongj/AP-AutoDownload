import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {assetURL,loadAsset,onceReady} from './assets.js';

const base='https://app.example/pilot/?lang=test#ignored';
const bytes=Uint8Array.of(4,8,15,16,23,42);
const hash=createHash('sha256').update(bytes).digest('hex');
const spec={size:bytes.length, hash};
const noChange=()=>{};
const get=(progress=noChange)=>loadAsset(base,'engine',spec,progress);
function useCache(t){
  const data=new Map();
  const cache={
    match:async url=>data.get(url)?.clone(),
    put:async (url,response)=>data.set(url,response),
    keys:async()=>[...data.keys()].map(url=>({url})),
    delete:async url=>data.delete(url)
  };
  const old=Object.getOwnPropertyDescriptor(globalThis,'caches');
  Object.defineProperty(globalThis,'caches',{configurable:true,value:{open:async()=>cache}});
  t.after(()=>{if(old)Object.defineProperty(globalThis,'caches',old);else delete globalThis.caches});
  return {cache,data};
}

test('Only fixed asset paths without query, cookies, referrer, redirects or reporting credentials',async t=>{
  const seen=[];
  assert.throws(()=>assetURL(base,'../mail',hash));
  assert.throws(()=>assetURL(base,'engine','file'));
  t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(url,'https://app.example/pilot/assets/engine-'+hash+'.bin');
    assert.equal(options.mode,'same-origin');
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.redirect,'error');
    assert.equal(options.body,undefined);
    assert.equal(options.headers,undefined);
    return new Response(new ReadableStream({start(c){
      c.enqueue(bytes.slice(0,3));c.enqueue(bytes.slice(3));c.close();
    }}));
  });
  assert.deepEqual(await get(n=>seen.push(n)),bytes);
  assert.deepEqual(seen,[50,99]);
});

test('Reject HTTP errors, truncated, oversized and corrupt transfers without caching them',async t=>{
  const {data}=useCache(t);
  const cases=[new Response(null,{status:404}),new Response(bytes.slice(1)),
    new Response(Uint8Array.of(...bytes,0)),new Response(bytes.slice().reverse())];
  t.mock.method(globalThis,'fetch',async()=>cases.shift());
  while(cases.length)await assert.rejects(get());
  assert.equal(data.size,0);
});

test('Verified ciphertext survives reload. Replace a bad entry and leave unrelated caches alone',async t=>{
  const {data}=useCache(t);
  const target=assetURL(base,'engine',hash);
  const retired=assetURL(base,'engine','a'.repeat(64));
  const other=assetURL(base,'pdf','b'.repeat(64));
  const unrelated=assetURL('https://app.example/other/','engine','c'.repeat(64));
  for(const key of [retired,other,unrelated])data.set(key,new Response(bytes));
  const request=t.mock.method(globalThis,'fetch',async()=>new Response(bytes));
  assert.deepEqual(await get(),bytes);
  assert.deepEqual(await get(),bytes);
  assert.equal(request.mock.callCount(),1);
  assert.equal(data.has(retired),false);
  assert(data.has(other)&&data.has(unrelated));
  data.set(target,new Response(bytes.slice().reverse()));
  assert.deepEqual(await get(),bytes);
  assert.equal(request.mock.callCount(),2);
});

test('Storage failures never block a verified download',async t=>{
  const {cache}=useCache(t);
  cache.put=async()=>{throw Error('quota')};
  t.mock.method(globalThis,'fetch',async()=>new Response(bytes));
  assert.deepEqual(await get(),bytes);
  cache.match=async()=>{throw Error('storage unavailable')};
  assert.deepEqual(await get(),bytes);
});

test('Overlapping warm-up and import share one promise, failure allows a clean retry',async()=>{
  let n=0;
  const run=onceReady(async()=>{
    if(++n===1)throw Error('offline');
    return 42;
  });
  const first=run();
  assert.equal(run(),first);
  await assert.rejects(first);
  assert.deepEqual(await Promise.all([run(),run()]),[42,42]);
  assert.equal(n,2);
});

test('OCR is a named component with the same verified cache rules and no user path',async t=>{
  const {data}=useCache(t);
  const url=assetURL(base,'ocr',hash);
  assert.equal(url,'https://app.example/pilot/assets/ocr-'+hash+'.bin');
  const request=t.mock.method(globalThis,'fetch',async()=>new Response(bytes));
  await loadAsset(base,'ocr',spec,noChange);
  assert(data.has(url));
  await loadAsset(base,'ocr',spec,noChange);
  assert.equal(request.mock.callCount(),1);
});

test('Office password tools use a pinned same-site asset and survive a failed first request',async t=>{
  const {data}=useCache(t);
  const url=assetURL(base,'office',hash);
  assert.equal(url,'https://app.example/pilot/assets/office-'+hash+'.bin');
  let attempt=0;
  t.mock.method(globalThis,'fetch',async (target,options)=>{
    assert.equal(target,url);
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.mode,'same-origin');
    assert.equal(options.headers,undefined);
    assert.equal(options.body,undefined);
    return ++attempt===1?new Response(null,{status:503}):new Response(bytes);
  });
  const load=onceReady(()=>loadAsset(base,'office',spec,noChange));
  assert.equal(attempt,0);
  await assert.rejects(load());
  assert.equal(data.size,0);
  assert.deepEqual(await load(),bytes);
  assert.deepEqual(await loadAsset(base,'office',spec,noChange),bytes);
  assert.equal(attempt,2);
});
