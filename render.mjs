import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const checkOnly=process.argv[2]==='--check';
const [src, out, indexFile, version] = checkOnly?[process.argv[3],null,null,null]:process.argv.slice(2);
const rows = checkOnly?[]:JSON.parse(fs.readFileSync(indexFile));
const input = path.join(src, 'Contents/Resources/Documents/std');
const dest = checkOnly?null:path.join(out, 'std');
if(dest)fs.mkdirSync(dest, {recursive:true});
let w;
const decoder = new TextDecoder();
const encoder = new TextEncoder();
const str = n => {
  const len = Number(n >> 32n), ptr = Number(n & 0xffffffffn);
  return len ? decoder.decode(new Uint8Array(w.memory.buffer, ptr, len)) : '';
};
const slice = (n, Type = Uint32Array) => {
  const len = Number(n >> 32n), ptr = Number(n & 0xffffffffn);
  return len ? Array.from(new Type(w.memory.buffer, ptr, len)) : [];
};
const setInput = s => {
  const b=encoder.encode(s), p=w.set_input_string(b.length);
  new Uint8Array(w.memory.buffer,p,b.length).set(b);
};
const find = s => {setInput(s); return w.find_decl();};
const {instance} = await WebAssembly.instantiate(fs.readFileSync(path.join(input,'main.wasm')), {
  js: {log(level,ptr,len) {
    const msg = decoder.decode(new Uint8Array(w.memory.buffer,ptr,len));
    if (level===0) throw new Error(msg);
  }}
});
w=instance.exports;
const requiredExports=['memory','alloc','unpack','set_input_string','find_decl','categorize_decl','get_aliasee','decl_docs_html','decl_file_path','decl_params','decl_param_html','decl_doctest_html','decl_fn_proto_html','type_fn_members','namespace_members','type_fn_fields','decl_fields','decl_field_html','decl_name','decl_fqn','decl_error_set','error_html','decl_source_html','find_file_root'];
for(const name of requiredExports)if(!(name in w))throw new Error('Autodoc ABI changed: missing '+name);
if(checkOnly) {console.log('WASM autodoc ABI validated');process.exit(0);}
const archive=fs.readFileSync(path.join(input,'sources.tar'));
const ptr=w.alloc(archive.length);
new Uint8Array(w.memory.buffer,ptr,archive.length).set(archive);
w.unpack(ptr,archive.length);

const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const filename = s => crypto.createHash('sha256').update(s).digest('hex').slice(0,24)+'.html';
const anchor = (type,name,id) => `<a class="dashAnchor" name="//apple_ref/cpp/${type}/${encodeURIComponent(name)}" id="${id}"></a>`;
const heading = (title,id) => `${anchor('Section',title,id)}<h2>${esc(title)}</h2>`;
const queue=[], symbols=new Map(), sources=new Map(), missing=new Set();
function symbol(fqn, knownIndex=null) {
  if (!symbols.has(fqn)) {
    const i=knownIndex===null?find(fqn):knownIndex;
    if(i===-1) {missing.add(fqn);return null;}
    missing.delete(fqn);
    symbols.set(fqn,{i,file:fqn==='std'?'index.html':filename(fqn)});
    queue.push(fqn);
  }
  return symbols.get(fqn).file;
}
function source(file) {
  if(!sources.has(file)) sources.set(file,'source-'+filename(file));
  return sources.get(file);
}
function links(html) {
  return html.replace(/href="(#[^"]*)"/g,(all,hash)=>{
    let f=hash.slice(1);
    if(f.startsWith('src/')) return `href="${source(f.slice(4))}"`;
    f=f.split('?')[0];
    // builtin/root are compiler/application namespaces absent from this archive.
    if(!f.startsWith('std')) return `title="External declaration: ${esc(f)}"`;
    symbol(f);
    return `href="symbol-ref:${encodeURIComponent(f)}"`;
  });
}
const css=`:root{color-scheme:light dark}body{font:15px/1.6 -apple-system,BlinkMacSystemFont,sans-serif;margin:0 auto;padding:26px 36px;max-width:1040px;color:light-dark(#20252b,#ddd);background:light-dark(#fff,#1d1f22)}a{color:light-dark(#1464ac,#8dc5ff);text-decoration:none}a:hover{text-decoration:underline}nav{font-size:13px;border-bottom:1px solid #8885;padding-bottom:14px}h1{font-size:30px;line-height:1.2;margin:24px 0 10px}h2{font-size:20px;border-bottom:1px solid #8885;margin-top:30px}h3{font-size:16px;margin:0}code,pre{font:13px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace}pre{overflow:auto;background:#8881;border:1px solid #8883;border-radius:6px;padding:15px;white-space:pre-wrap;overflow-wrap:anywhere}.member{padding:15px 0;border-bottom:1px solid #8883}.member p{margin:7px 0}.badge{font-size:12px;color:light-dark(#57606a,#adb6c0)}.contents{display:flex;flex-wrap:wrap;gap:8px 20px;padding:12px 0}.tok-kw{color:light-dark(#8a2695,#daa1ea)}.tok-str{color:light-dark(#24743a,#a8d59a)}.tok-comment{color:#888}.dashAnchor{scroll-margin-top:20px}`;
fs.writeFileSync(path.join(dest,'style.css'),css);
function page(title,body) {
  const parts=title.split('.');
  const crumbs=parts.map((p,i)=>{
    const full=parts.slice(0,i+1).join('.'), f=title.startsWith('std')?symbol(full):null;
    return f?`<a href="${f}">${esc(p)}</a>`:esc(p);
  }).join(' / ');
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${esc(title)} — Zig ${esc(version)}</title><link rel="stylesheet" href="style.css"></head><body><nav>Zig ${esc(version)} · ${crumbs} · <a href="../Zig%20Language%20Reference.html">Language reference</a></nav><h1>${esc(title)}</h1>${body}</body></html>`;
}
const categories=['Namespace','Struct','Variable','Function','Type','Error','Constant','Alias','Type','Type','Type'];
const mapped=rows.filter(r=>!r.path.startsWith('std/'));
for(const r of rows.filter(r=>r.path.startsWith('std/'))) {
  const fqn=r.path.split('#')[1];
  const file=symbol(fqn);
  if(file) mapped.push({...r,path:'std/'+file});
}
symbol('std');
let completed=0, q=0;
const renderedSources=new Set();
do {
for(;q<queue.length;q++) {
  const fqn=queue[q], {i,file}=symbols.get(fqn);
  let d=i,cat=w.categorize_decl(d,0), seen=new Set();
  while(cat===7 && !seen.has(d)) {seen.add(d); d=w.get_aliasee(); cat=w.categorize_decl(d,0);}
  const fullDocs=links(str(w.decl_docs_html(d,false)));
  const srcFile=str(w.decl_file_path(d));
  let body=`<p class="badge">${categories[cat]||'Declaration'} · <a href="${source(srcFile)}">View source</a></p>${fullDocs}`;
  const sections=[];
  function section(title,content) {if(content)sections.push({title,id:'section-'+sections.length,content});}
  if(cat===3) section('Signature',`<pre>${links(str(w.decl_fn_proto_html(d,false)))}</pre>`);
  if(cat===3||cat===10) {
    const params=slice(w.decl_params(d));
    section('Parameters',params.map(p=>links(str(w.decl_param_html(d,p)))).join(''));
  }
  const tests=links(str(w.decl_doctest_html(d)));
  if(tests)section('Examples',`<pre>${tests}</pre>`);
  if(cat===0||cat===1||cat===10) {
    const members=slice(cat===10?w.type_fn_members(d,false):w.namespace_members(d,false));
    const fields=slice(cat===10?w.type_fn_fields(d):w.decl_fields(d));
    section('Fields',fields.map(p=>links(str(w.decl_field_html(d,p)))).join(''));
    const groups=new Map();
    for(const m of members) {
      const name=str(w.decl_name(m)), mfqn=str(w.decl_fqn(m));
      const mc=w.categorize_decl(m,0), type=categories[mc]||'Declaration';
      const group=type==='Function'?'Functions':type==='Namespace'?'Namespaces':type==='Variable'?'Variables':type==='Constant'?'Constants':type==='Error'?'Errors':'Types';
      const target=symbol(mfqn,m);
      const docs=links(str(w.decl_docs_html(m,true)));
      const sig=mc===3?`<pre>${links(str(w.decl_fn_proto_html(m,false)))}</pre>`:'';
      if(!groups.has(group))groups.set(group,[]);
      groups.get(group).push({name,html:`<article class="member">${anchor(type,name,'member-'+m)}<h3><a href="${target||'index.html'}">${esc(name)}</a></h3>${sig}${docs}</article>`});
    }
    for(const group of ['Namespaces','Types','Fields','Functions','Variables','Constants','Errors']) {
      const members=groups.get(group);
      if(members)section(group,members.sort((a,b)=>a.name.localeCompare(b.name)).map(x=>x.html).join(''));
    }
  }
  if(cat===5) section('Errors',slice(w.decl_error_set(d),BigUint64Array).map(e=>links(str(w.error_html(d,e)))).join(''));
  if(cat!==0&&cat!==1) section('Source',`<pre>${links(str(w.decl_source_html(d)))}</pre>`);
  body+=`<div class="contents">${sections.map(s=>`<a href="#${s.id}">${esc(s.title)}</a>`).join('')}</div>`;
  body+=sections.map(s=>heading(s.title,s.id)+s.content).join('');
  fs.writeFileSync(path.join(dest,file),page(fqn,body));
  if(!mapped.some(r=>r.name===fqn)) mapped.push({name:fqn,type:categories[cat]||'Type',path:'std/'+file});
  completed++;
  if(completed%2000===0) console.log('Rendered',completed,'of',queue.length);
}
for(const [file,target] of sources) {
  if(renderedSources.has(file))continue;
  setInput(file);const i=w.find_file_root();
  if(i===-1)throw new Error('Missing source '+file);
  fs.writeFileSync(path.join(dest,target),page('Source: '+file,heading('Source','source')+`<pre>${links(str(w.decl_source_html(i)))}</pre>`));
  renderedSources.add(file);
}
} while(q<queue.length);
// Do not silently ship links to pages that were not rendered.
const unwritten=[...symbols].filter(([f,s])=>!fs.existsSync(path.join(dest,s.file)));
if(unwritten.length) throw new Error('Unrendered declarations discovered by source pages: '+unwritten.length);
// Resolve cross-references only after enumeration, including declarations whose
// canonical names cannot be looked up directly by the autodoc engine.
let unavailableReferences=0;
for(const file of fs.readdirSync(dest).filter(f=>f.endsWith('.html'))) {
  const p=path.join(dest,file);
  const html=fs.readFileSync(p,'utf8').replace(/href="symbol-ref:([^"]*)"/g,(_,encoded)=>{
    const fqn=decodeURIComponent(encoded), entry=symbols.get(fqn);
    if(entry)return `href="${entry.file}"`;
    unavailableReferences++;
    return `title="Declaration unavailable in source archive: ${esc(fqn)}"`;
  });
  fs.writeFileSync(p,html);
}
const excludedOriginalEntries=rows.filter(r=>r.path.startsWith('std/')&&!symbols.has(r.path.split('#')[1]));
// Include newly resolved original spellings, while excluding stale upstream names.
for(const r of rows.filter(r=>r.path.startsWith('std/'))) {
  const entry=symbols.get(r.path.split('#')[1]);
  if(entry&&!mapped.some(x=>x.name===r.name&&x.type===r.type))mapped.push({...r,path:'std/'+entry.file});
}
const report={version,symbolPages:completed,sourcePages:sources.size,indexEntries:mapped.length,unavailableReferences,excludedOriginalEntries,unresolvedSymbols:[...missing].filter(f=>!symbols.has(f))};
fs.writeFileSync(path.join(out,'render-report.json'),JSON.stringify(report,null,2));
fs.writeFileSync(indexFile,JSON.stringify({entries:mapped,report}));
