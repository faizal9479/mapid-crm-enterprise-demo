'use strict';
// Progressive enhancement: original named controls remain the source of truth.
(()=>{
 const root=document.getElementById('app'),controls=new Map();
 let active=null,frame=0,serial=0,highlight=-1,choosing=false;
 const popup=document.createElement('div');popup.className='crm-dropdown-popup';popup.hidden=true;document.body.append(popup);
 const search=document.createElement('input');search.type='search';search.autocomplete='off';search.placeholder='Search options…';search.setAttribute('aria-label','Search options');search.setAttribute('role','combobox');search.setAttribute('aria-controls','crm-dropdown-options');search.setAttribute('aria-autocomplete','list');
 const searchWrap=document.createElement('div');searchWrap.className='crm-dropdown-search';searchWrap.append(search);
 const list=document.createElement('div');list.id='crm-dropdown-options';list.className='crm-dropdown-options';list.setAttribute('role','listbox');
 const hint=document.createElement('div');hint.className='crm-dropdown-hint';
 popup.append(searchWrap,list,hint);
 const make=(tag,cls)=>{const x=document.createElement(tag);x.className=cls;return x};
 function labelFor(x){const l=x.labels?.[0]?.cloneNode(true);l?.querySelectorAll('input,select,button,textarea,datalist').forEach(y=>y.remove());return x.getAttribute('aria-label')||l?.textContent.trim()||x.name||'Options'}
 function sync(x,entry){
  if(entry.kind!=='select')return;
  const b=entry.anchor,o=x.selectedOptions[0],caption=o?.label||'Select an option';
  if(entry.text.textContent!==caption)entry.text.textContent=caption;
  const disabled=x.disabled||root.getAttribute('aria-busy')==='true';if(b.disabled!==disabled)b.disabled=disabled;if(b.hidden!==x.hidden)b.hidden=x.hidden;
  const accessible=entry.label+': '+caption;if(b.getAttribute('aria-label')!==accessible)b.setAttribute('aria-label',accessible);
  const invalid=x.getAttribute('aria-invalid')==='true'||(CSS.supports('selector(:user-invalid)')&&x.matches(':user-invalid'));
  if(b.getAttribute('aria-invalid')!==String(invalid))b.setAttribute('aria-invalid',String(invalid));
  const state=x.dataset.checkStatus||'';
  if(b.dataset.status!==state)b.dataset.status=state;
  b.title=caption;
 }
 function enhance(x){
  if(controls.has(x))return;
  if(x.matches('select:not([multiple]):not([size]):not([hidden])')){
   const b=make('button','crm-select-trigger'),caption=make('span','crm-select-caption'),arrow=make('span','crm-dropdown-chevron');
   b.type='button';b.setAttribute('role','combobox');b.setAttribute('aria-haspopup','listbox');b.setAttribute('aria-expanded','false');b.setAttribute('aria-controls',list.id);b.setAttribute('aria-label',labelFor(x));arrow.setAttribute('aria-hidden','true');b.append(caption,arrow);
   x.classList.add('crm-native-select');x.tabIndex=-1;x.after(b);
   const entry={kind:'select',anchor:b,text:caption,label:labelFor(x)};controls.set(x,entry);sync(x,entry);
   x.addEventListener('focus',()=>b.focus());x.addEventListener('invalid',()=>{b.setAttribute('aria-invalid','true');b.focus()});
   b.addEventListener('click',()=>{if(active?.control===x)close();else open(x)});
   b.addEventListener('keydown',ev=>{if(['ArrowDown','ArrowUp','Home','End'].includes(ev.key)){ev.preventDefault();if(active?.control!==x)open(x);navigate(ev.key)}else if(active?.control===x&&['Enter',' '].includes(ev.key)){ev.preventDefault();if(highlight>=0)choose(highlight)}});
  }else if(x.matches('input[list]')){
   const id=x.getAttribute('list'),d=document.getElementById(id);if(!d||d.tagName!=='DATALIST')return;
   x.removeAttribute('list');x.setAttribute('autocomplete','off');x.classList.add('crm-combo-input');x.setAttribute('role','combobox');x.setAttribute('aria-autocomplete','list');x.setAttribute('aria-expanded','false');x.setAttribute('aria-controls',list.id);
   controls.set(x,{kind:'combo',anchor:x,datalist:d});
   x.addEventListener('click',()=>{if(active?.control!==x)open(x)});
   x.addEventListener('input',()=>{if(choosing)return;if(active?.control===x)renderOptions(x.value);else if(document.activeElement===x)open(x,x.value)});
   x.addEventListener('keydown',ev=>{
    if(['ArrowDown','ArrowUp'].includes(ev.key)){ev.preventDefault();if(active?.control!==x)open(x);navigate(ev.key)}
    else if(ev.key==='Enter'&&active?.control===x&&highlight>=0){ev.preventDefault();choose(highlight)}
    else if(ev.key==='Escape'&&active?.control===x){ev.preventDefault();close()}
   });
  }
 }
 function scan(){
  for(const [x,e] of controls){if(!x.isConnected){if(active?.control===x)close();controls.delete(x)}else sync(x,e)}
  root.querySelectorAll('select:not([multiple]),input[list]').forEach(enhance);
  if(active)position();
  positionMulti();
 }
 function schedule(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;scan()})}
 function options(){
  const {control:x,entry}=active;
  return entry.kind==='select'?[...x.options].map((o,i)=>({i,label:o.label,value:o.value,disabled:o.disabled||o.parentElement?.disabled,group:o.parentElement?.tagName==='OPTGROUP'?o.parentElement.label:'',selected:o.selected})):
   [...entry.datalist.options].map((o,i)=>({i,label:o.label&&o.label!==o.value?o.label+' · '+o.value:o.value,value:o.value,disabled:o.disabled,group:'',selected:x.value===o.value}));
 }
 let visible=[];
 function renderOptions(query=''){
  if(!active)return;const q=query.trim().toLocaleLowerCase();visible=options().filter(o=>!q||[o.label,o.value,o.group].some(v=>v.toLocaleLowerCase().includes(q)));
  list.replaceChildren();highlight=-1;let group=null;
  for(let i=0;i<visible.length;i++){
   const o=visible[i];if(o.group&&o.group!==group){const g=make('div','crm-dropdown-group');g.textContent=o.group;list.append(g)}group=o.group;
   const b=make('button','crm-dropdown-option');b.type='button';b.tabIndex=-1;b.id='crm-dropdown-option-'+(++serial);b.setAttribute('role','option');b.setAttribute('aria-selected',String(o.selected));b.disabled=!!o.disabled;b.dataset.optionIndex=String(i);
   const label=make('span','crm-option-label');label.textContent=o.label||'Not provided';const check=make('span','crm-option-check');check.textContent=o.selected?'✓':'';check.setAttribute('aria-hidden','true');b.append(label,check);list.append(b);
  }
  if(!visible.length){const empty=make('div','crm-dropdown-empty');empty.textContent=active.entry.kind==='combo'?'No matching options. You can type your own value.':'No matching options';list.append(empty)}
  hint.textContent=active.entry.kind==='combo'?'Select an option or type your own value.':visible.length+' option'+(visible.length===1?'':'s');
  const previous=active.entry.anchor;previous.removeAttribute('aria-activedescendant');search.removeAttribute('aria-activedescendant');
  list.scrollTop=0;if(active.entry.kind==='select'&&!q){const n=visible.findIndex(o=>o.selected&&!o.disabled);if(n>=0){highlight=n;paintHighlight(true)}}
  position();
 }
 function paintHighlight(scroll){
  if(!active)return;const row=list.querySelector('[data-option-index="'+highlight+'"]');
  list.querySelectorAll('.crm-highlight').forEach(x=>x.classList.remove('crm-highlight'));
  for(const node of [active.entry.anchor,search]){if(row)node.setAttribute('aria-activedescendant',row.id);else node.removeAttribute('aria-activedescendant')}
  if(row){row.classList.add('crm-highlight');if(scroll){const top=row.offsetTop,bottom=top+row.offsetHeight;if(top<list.scrollTop)list.scrollTop=top;else if(bottom>list.scrollTop+list.clientHeight)list.scrollTop=bottom-list.clientHeight}}
 }
 function navigate(key){
  const valid=visible.map((o,i)=>o.disabled?-1:i).filter(i=>i>=0);if(!valid.length)return;
  if(key==='Home')highlight=valid[0];else if(key==='End')highlight=valid.at(-1);
  else {const i=valid.indexOf(highlight);highlight=valid[i<0?(key==='ArrowUp'?valid.length-1:0):Math.max(0,Math.min(valid.length-1,i+(key==='ArrowUp'?-1:1)))]}
  paintHighlight(true);
 }
 function choose(i){
  if(!active||!visible[i]||visible[i].disabled)return;
  const {control:x,entry}=active,o=visible[i];close();
  if(entry.kind==='select')x.selectedIndex=o.i;else x.value=o.value;
  choosing=true;try{x.dispatchEvent(new Event('input',{bubbles:true}));x.dispatchEvent(new Event('change',{bubbles:true}))}finally{choosing=false}sync(x,entry);if(entry.anchor.isConnected)entry.anchor.focus({preventScroll:true});schedule();
 }
 function open(x,q=''){
  const entry=controls.get(x);if(!entry||x.disabled||x.readOnly)return;
  close();root.querySelectorAll('.multi-open').forEach(p=>multiClose(p));
  active={control:x,entry};popup.hidden=false;entry.anchor.setAttribute('aria-expanded','true');
  searchWrap.hidden=entry.kind==='combo'||x.options.length<9;
  search.value='';search.setAttribute('aria-expanded',String(!searchWrap.hidden));list.setAttribute('aria-label',labelFor(x));renderOptions(q);
  if(!searchWrap.hidden)search.focus({preventScroll:true});
 }
 function close(){
  if(!active)return;active.entry.anchor.setAttribute('aria-expanded','false');active.entry.anchor.removeAttribute('aria-activedescendant');search.removeAttribute('aria-activedescendant');search.setAttribute('aria-expanded','false');active=null;popup.hidden=true;highlight=-1;
 }
 function bounds(){const v=window.visualViewport;return {left:v?.offsetLeft||0,top:v?.offsetTop||0,width:v?.width||document.documentElement.clientWidth,height:v?.height||innerHeight}}
 function fit(panel,anchor,maxHeight=334){
  const r=anchor.getBoundingClientRect(),v=bounds(),pad=8,gap=5;
  if(r.bottom<v.top||r.top>v.top+v.height||r.width===0)return false;
  const below=Math.max(0,v.top+v.height-r.bottom-pad-gap),above=Math.max(0,r.top-v.top-pad-gap);
  const up=below<Math.min(maxHeight,220)&&above>below,space=up?above:below;
  const width=Math.min(Math.max(r.width,Math.min(220,v.width-pad*2)),v.width-pad*2);
  const left=Math.max(v.left+pad,Math.min(r.left,v.left+v.width-pad-width));
  panel.style.width=width+'px';panel.style.maxHeight=Math.min(maxHeight,Math.max(60,space))+'px';
  panel.style.left=left+'px';const ideal=up?r.top-gap-panel.offsetHeight:r.bottom+gap;panel.style.top=Math.max(v.top+pad,Math.min(ideal,v.top+v.height-pad-panel.offsetHeight))+'px';return true
 }
 function position(){if(active&&!fit(popup,active.entry.anchor))close()}
 function positionMulti(){for(const p of root.querySelectorAll('.multi-open')){const panel=p.querySelector('.multi-popup');if(!panel.hidden&&!fit(panel,p.querySelector('.multi-trigger'),365))multiClose(p)}}
 search.addEventListener('input',()=>renderOptions(search.value));search.addEventListener('keydown',ev=>{
  if(['ArrowDown','ArrowUp','Home','End'].includes(ev.key)){ev.preventDefault();navigate(ev.key)}
  else if(ev.key==='Enter'){ev.preventDefault();if(highlight>=0)choose(highlight)}
 });
 popup.addEventListener('pointerdown',ev=>{if(ev.target.closest('.crm-dropdown-option'))ev.preventDefault()});
 popup.addEventListener('click',ev=>{const b=ev.target.closest('[data-option-index]');if(b)choose(+b.dataset.optionIndex)});
 document.addEventListener('pointerdown',ev=>{if(active&&!popup.contains(ev.target)&&!active.entry.anchor.contains(ev.target))close()});
 document.addEventListener('keydown',ev=>{
  if(!active)return;
  if(ev.key==='Escape'){ev.preventDefault();const a=active.entry.anchor;close();a.focus({preventScroll:true})}
  if(ev.key==='Tab'){const a=active.entry.anchor,wasSearch=document.activeElement===search;close();if(wasSearch)a.focus({preventScroll:true})}
 });
 root.addEventListener('input',schedule);root.addEventListener('change',schedule);
 root.addEventListener('reset',schedule);root.addEventListener('click',schedule);
 window.addEventListener('resize',schedule);window.addEventListener('scroll',schedule,true);
 window.visualViewport?.addEventListener('resize',schedule);window.visualViewport?.addEventListener('scroll',schedule);
 new MutationObserver(schedule).observe(root,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled','selected','aria-invalid','data-check-status','hidden']});
 scan();setInterval(()=>{if(document.visibilityState==='visible')schedule()},1000);
})();
