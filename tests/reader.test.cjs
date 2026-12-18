'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
require('../assets/reader-utils.js');
require('../app/reader-cache.js');
require('../app/bookmarks.js');
const {RadarReader:reader, RadarCache:cache, RadarSaved:bookmarks}=globalThis;
test('reader links can only open public web pages without embedded logins',()=>{
  assert.equal(reader.link('https://example.org/link'),'https://example.org/link');
  for(const x of ['data:,sample','file:///preview','mailto:example','https://name@example.org/','//example.org',null]){
    assert.equal(reader.link(x),'');
  }
});
test('reader distinguishes publication, discovery, uncertain and retained records',()=>{
  const t='2026-12-18T00:00:00Z';
  assert.equal(reader.kind({published_at:t},t),'published');
  assert.equal(reader.kind({first_seen_at:t},t),'discovered');
  assert.equal(reader.kind({published_at:'2027-01-01T00:00:00Z',first_seen_at:t},t),'unverified');
  assert.match(reader.when({retained_at:t},t,x=>x),/上次收录/);
  assert.match(reader.freshness(new Date(Date.now()-86401000).toISOString(),['项目指南']),/24 小时.*项目指南/);
  assert.match(reader.source('Hugging Face Blog'),/官方博客/);
});
test('one broken data response will not be eligible for offline storage',()=>{
  const k='/data/latest-24h.json';
  const x={items:[{url:'https://example.org/',title:'测试'}],generated_at:new Date().toISOString(),total_items:1};
  assert.ok(cache.valid(k,x));
  for(const wrong of [{total_items:0},{items:[]},{generated_at:'bad date'},{items:[{title:'标题',url:'file:///x'}]}]){
    assert.equal(cache.valid(k,{...x,...wrong}),false);
  }
  assert.equal(cache.valid('/data/model-scores.json',{items:[],research_metrics:[{}]}),false);
});
test('portable bookmarks remove extra fields and only append new usable stories',async()=>{
  const first={id:'a',url:'https://example.org/1',title:'第一条',localNotes:'local-only'};
  const second={id:'b',url:'https://example.org/2',title:'第二条'};
  const file=bookmarks.pack([first,second]);
  const doc=JSON.parse(await file.text());
  assert.equal(doc.items[0].localNotes,undefined);
  doc.items.push({id:'c',url:'file:///unknown',title:'无效'});
  const result=bookmarks.merge(doc,[first],v=>v.id);
  assert.equal(result.invalid,1);
  assert.equal(result.duplicates,1);
  assert.deepEqual(result.rows,[second]);
  assert.throws(()=>bookmarks.merge({},[first],v=>v.id));
});
test('exact saved headlines gain Chinese display without changing the private original',()=>{
  const row=Object.freeze({id:'a',site_id:'official_ai',url:'https://example.org/article',title:'Original version',summary:'old'});
  const match={...row,title_en:row.title,title_zh:'中文原题',summary:'other'};
  const render=bookmarks.headlines([match]);
  assert.deepEqual(render(row),{...row,title_en:row.title,title_zh:'中文原题'});
  assert.equal(row.title_zh,undefined);
  for(const k of ['id','title','url','site_id']){
    const different={...row,[k]:'different'};
    assert.equal(render(different),different);
  }
  assert.equal(bookmarks.headlines([match,{...match,title_zh:'翻译有歧义'}])(row),row);
  assert.equal(bookmarks.headlines([{...match,title_en:'different article'}])(row),row);
});
