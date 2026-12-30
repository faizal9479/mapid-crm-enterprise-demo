'use strict';
let intakeId=null,intakeInfo=null,intakeCatalog=null,intakeTarget=null;
const leadGroups=[['Lead identification & assignment',0,13],['Call handling & enquiry history',13,38],['Study preferences & personal information',38,52],['School qualifications',52,61],['Degree qualifications',61,70],['Masters qualifications',70,79],['Diploma / other qualifications',79,86],['Study gap, work & language',86,99],['Follow-up remarks & budget',99,109]];
const allLeadGroups=[...leadGroups,['Additional eligibility inputs',109,115]];
function leadSectionLinks(id,inline=false){
 return '<div class="lead-section-links">'+allLeadGroups.map(([name,start,end],i)=>'<button type="button" class="lead-section-link" data-action="'+(inline?'intake-jump':'intake-edit')+'" data-group="'+i+'" data-id="'+e(id||'')+'"><span>'+e(name)+'</span><small><span class="tracker-caption">'+(end-start)+' fields</span><span class="section-status">→</span></small></button>').join('')+'</div>'
}
const stageBase=['c.name','c.phone','c.source','c.status','c.category'];
const isFullReview=()=>me?.job==='counsellor';
const filled=v=>Array.isArray(v)?v.length>0:v!==undefined&&v!==null&&String(v).trim()!=='';
function trackerRequired(data,policy,full){
 const keys=[...stageBase];if(full&&policy){keys.push(...policy.base);for(const c of policy.conditions)if(c.positive?filled(data[c.field])&&Number(data[c.field])>0:data[c.field]===c.value)keys.push(...c.keys)}return new Set(keys);
}
function trackerMissing(k,data,policy,full){return !filled(data[k])||(full&&policy?.unknownBlockers.includes(k)&&String(data[k]).toLowerCase().includes('unknown'))}
function trackerEqual(a,b,mode){if(!filled(a)&&!filled(b))return true;if(mode==='number'&&filled(a)&&filled(b))return Number(a)===Number(b);if(Array.isArray(a)&&Array.isArray(b))return JSON.stringify([...a].sort())===JSON.stringify([...b].sort());return String(a??'')===String(b??'')}
function fieldCheckControl(key,mode,status){
 if(['readonly','owner'].includes(mode))return '';
 return '<div class="field-check-row"><label for="check-'+e(key)+'">Verification</label><select id="check-'+e(key)+'" data-check-key="'+e(key)+'" data-check-status="'+e(status||'not_checked')+'" aria-label="Verification for '+e(key)+'">'+opt([['not_checked','Not checked'],['confirmed','Confirmed'],['not_applicable','Not applicable'],['not_provided','Not provided']],status||'not_checked')+'</select></div>'
}
function readFieldChecks(form){return Object.fromEntries([...form.querySelectorAll('[data-check-key]')].map(x=>[x.dataset.checkKey,x.value]))}
function paintFieldCheck(x){x.dataset.checkStatus=x.value}
function fieldCheckChange(ev){
 const form=ev.target.closest('#original-lead-form,#candidate-profile');if(!form)return;
 const x=ev.target;if(x.matches('[data-check-key]')){
  if(x.value==='confirmed'&&!filled(trackerDataFromForm(form)[x.dataset.checkKey])){x.value='not_checked';alert('Enter or select the field value before confirming. Choose Not provided or Not applicable when appropriate.')}
  paintFieldCheck(x);workspaceDirty=true;return;
 }
 if(x.name){const status=[...form.querySelectorAll('[data-check-key]')].find(y=>y.dataset.checkKey===x.name);if(status&&status.value!=='not_checked'){status.value='not_checked';paintFieldCheck(status)}}
}
root.addEventListener('input',fieldCheckChange);root.addEventListener('change',ev=>{if(ev.target.matches('[data-check-key]'))fieldCheckChange(ev)});
function trackerDataFromForm(form){const d={};for(const x of form.elements){if(x.name)d[x.name]=x.multiple?[...x.selectedOptions].map(o=>o.value):x.value}return d}
function trackerSavedData(lead,data){return {...data,'c.name':lead?.name,'c.phone':lead?.phone,'c.source':lead?.source,'c.owner':lead?.owner}}
function trackerStates(fields,data,policy,review,full,savedData){
 const required=trackerRequired(data,policy,full),byKey=new Map(fields.map(f=>[f.canonical_key,f])),baseline=review?.baselineValues||{},mismatches=new Set();
 for(const [k,v] of Object.entries(baseline)){if(!trackerEqual(v,data[k],byKey.get(k)?.mode)&&!(review?.verified&&trackerEqual(data[k],savedData?.[k],byKey.get(k)?.mode)))mismatches.add(k)}
 const states=allLeadGroups.map(([name,start,end],i)=>{
  const editable=fields.slice(start,end).filter(f=>!['readonly','owner'].includes(f.mode)),keys=editable.map(f=>f.canonical_key),req=keys.filter(k=>required.has(k)),missing=req.filter(k=>trackerMissing(k,data,policy,full)),count=keys.filter(k=>filled(data[k])).length,changed=keys.filter(k=>mismatches.has(k)).length;
  let state='idle',label='Optional · not entered';
  const qualification=[null,null,null,null,'p.degreeStatus','p.mastersStatus','p.diplomaStatus'][i];
  if(changed){state='mismatch';label=changed+' mismatch'+(changed===1?'':'es')}
  else if(missing.length){state='pending';label=missing.length+' required pending'}
  else if(qualification&&data[qualification]==='Not Studied'){state='na';label='Not applicable'}
  else if(req.length){state='complete';label='Required complete'}
  else if(count){state=count===keys.length?'complete':'inprogress';label=count===keys.length?'Completed':'Optional · '+count+' entered'}
  return {state,label,count,total:keys.length,missing:missing.length,required:req.length,changed};
 });
 const total=required.size,missing=[...required].filter(k=>trackerMissing(k,data,policy,full)).length;
 return {states,required,mismatches,missing,total,percent:total?Math.round((total-missing)*100/total):0};
}
function trackerMarkup(){return '<div class="tracker-overall" data-tracker-overall><div><b class="tracker-progress-label">Required fields</b><small class="tracker-progress-text"></small></div><div class="tracker-meter"><div></div></div><b class="tracker-percent"></b></div>'}
function paintTracker(container,result){
 if(!container)return;
 const overall=container.querySelector('[data-tracker-overall]');if(overall){overall.querySelector('.tracker-progress-text').textContent=(result.total-result.missing)+' of '+result.total+' required fields entered';overall.querySelector('.tracker-percent').textContent=result.percent+'%';overall.querySelector('.tracker-meter>div').style.width=result.percent+'%'}
 container.querySelectorAll('.lead-section-link').forEach((b,i)=>{const r=result.states[Number(b.dataset.group)];if(!r)return;b.dataset.state=r.state;b.querySelector('.tracker-caption').textContent=r.count+' / '+r.total+' editable fields entered';b.querySelector('.section-status').textContent=r.label});
}
function updateIntakeTracker(){
 const form=document.querySelector('#original-lead-form');if(!form||!intakeCatalog)return;
 const values=trackerDataFromForm(form),fields=[...intakeCatalog.fields,...intakeCatalog.extra],result=trackerStates(fields,values,intakeCatalog.reviewPolicy,intakeInfo?.review,isFullReview(),trackerSavedData(intakeInfo?.lead,intakeInfo?.data));
 paintTracker(form,result);
 const checks=readFieldChecks(form),checked=[...result.required].filter(k=>checks[k]==='confirmed').length;
 const text=form.querySelector('.tracker-progress-text');if(text)text.textContent+=' · '+checked+' / '+result.total+' manually confirmed';
 form.querySelectorAll('.lead-section-link').forEach(b=>{const group=allLeadGroups[Number(b.dataset.group)],keys=fields.slice(group[1],group[2]).map(f=>f.canonical_key),needed=keys.filter(k=>result.required.has(k)&&checks[k]!=='confirmed');if(needed.length&&b.dataset.state==='complete'){b.dataset.state='inprogress';b.querySelector('.section-status').textContent=needed.length+' confirmation pending'}});
 form.querySelectorAll('[data-field-key]').forEach(node=>{
  const key=node.dataset.fieldKey,mark=node.querySelector('.required-mark'),required=result.required.has(key);
  const control=node.querySelector('.multi-trigger')||node.querySelector('input:not([type=hidden]),select:not([hidden]),textarea');
  const missing=required&&trackerMissing(key,values,intakeCatalog.reviewPolicy,isFullReview());
  const invalid=required&&!!control?.validity&&!control.validity.valid;
  node.classList.toggle('required-missing',missing||invalid);
  if(mark){mark.hidden=!required;mark.textContent=missing?'* Required':invalid?'* Invalid':'*'}
  if(control){if(missing||invalid)control.setAttribute('aria-invalid','true');else control.removeAttribute('aria-invalid');}
  const mismatch=result.mismatches.has(key);node.classList.toggle('review-mismatch',mismatch);let note=node.querySelector('.review-old');
  if(mismatch){if(!note){note=document.createElement('small');note.className='review-old';node.append(note)}note.textContent='Mismatch · First call: '+valueText(intakeInfo?.review?.baselineValues?.[key])}else if(note)note.remove();
 });
}
function savedTrackers(lead,data,catalog,review){const result=trackerStates([...catalog.fields,...catalog.extra],trackerSavedData(lead,data),catalog.reviewPolicy,review,isFullReview(),trackerSavedData(lead,data));document.querySelectorAll('.saved-section-tracker').forEach(el=>paintTracker(el,result))}
function jumpLeadSection(i){const target=document.getElementById('lead-section-'+i);if(target){target.open=true;target.scrollIntoView({block:'start',behavior:'instant'});target.querySelector('summary')?.focus({preventScroll:true})}}
const intakeEnabled=()=>me?.company.template==='education'&&me.company.modules.includes('leads')&&me.company.modules.includes('eligibility');
const valueText=(v)=>Array.isArray(v)?v.join(', '):String(v??'');
function intakeStaffOptions(v){return '<option value="">Not provided</option>'+intakeCatalog.staff.filter(x=>x.active||x.id===v).map(x=>'<option value="'+e(x.id)+'" '+(x.id===v?'selected':'')+'>'+e(x.name)+'</option>').join('')}
function intakeField(f,i){
 const k=f.canonical_key,mode=['p.gap','p.workYears'].includes(k)?'number':f.mode,lead=intakeInfo?.lead,data=intakeInfo?.data||{},admin=me.role==='admin',key=e(k),label=e(f.heading),id='source-list-'+i;
 let v=data[k]??'',html='',req=['c.name','c.phone','c.source','c.status','c.category'].includes(k)?' required':'';
 if(['p.gap','p.workYears'].includes(k)&&v!==''&&Number.isFinite(Number(v)))v=String(Number(v));
 if(k==='c.name')v=lead?.name||'';
 if(k==='c.phone')v=lead?.phone||'';
 if(k==='c.source')v=lead?.source||'';
 if(k==='c.owner')v=lead?.owner||me.id;
 if(k==='c.status'&&!v)v=f.options[0];
 if(k==='c.category'&&!v)v=f.options[0];
 if(k==='c.created'&&!v&&lead?.created)v=new Date(lead.created*1000).toISOString().slice(0,10);
 if(mode==='readonly'){
  if(k==='c.id')v=lead?.id||'Generated when saved';
  else if(k==='c.nextAction')v=intakeCatalog.actions[data['c.status']||intakeCatalog.fields.find(x=>x.canonical_key==='c.status').options[0]]||'Not set';
  else if(k==='c.age'){v=ageFromDate(data['p.dob'])}
  else v=intakeInfo?.derived?.[k]||'Generated when saved';
  html='<input readonly data-derived="'+key+'" value="'+e(v)+'" tabindex="-1">';
 }else if(mode==='owner'){
  html=admin?'<select name="'+key+'" required>'+intakeStaffOptions(v)+'</select>':'<input readonly value="'+e(intakeCatalog.staff.find(x=>x.id===v)?.name||me.name)+'"><input type="hidden" name="'+key+'" value="'+e(v)+'">';
 }else if(mode==='multi')html=multiPicker(f.options,v,k,id,label);
 else if(mode==='staff')html='<select name="'+key+'">'+intakeStaffOptions(v)+'</select>';
 else if(mode==='select'){
  const values=f.options.slice();const legacy=k==='c.source'&&v&&!values.includes(v);
  html='<select name="'+key+'"'+req+(mode==='multi'?' multiple size="5"':'')+'>'+ (mode==='select'?'<option value="">Select / not provided</option>':'')+(legacy?'<option selected value="'+e(v)+'">Existing value: '+e(v)+'</option>':'')+values.map(x=>'<option value="'+e(x)+'" '+((Array.isArray(v)?v.includes(x):v===x)?'selected':'')+'>'+e(x)+'</option>').join('')+'</select>'+(mode==='multi'?'<small class="doc-sub">Ctrl / Cmd + click to select multiple options.</small>':'');
 }else if(mode==='textarea')html='<textarea name="'+key+'" rows="3" maxlength="2000">'+e(v)+'</textarea>';
 else{
  const type=k==='c.phone'?'tel':['date','email','url','datetime-local','number'].includes(mode)?mode:'text';
  html='<input name="'+key+'" type="'+type+'" value="'+e(v)+'"'+req+(type==='number'?' step="any"'+(['p.gap','p.workYears'].includes(k)?' min="0" max="100" inputmode="decimal"':'')+(typeof f.min==='number'?' min="'+f.min+'"':'')+(typeof f.max==='number'?' max="'+f.max+'"':''):' maxlength="2000"')+(mode==='combo'?' list="'+id+'"':'')+' placeholder="Not provided">'+(mode==='combo'?'<datalist id="'+id+'">'+f.options.map(x=>'<option value="'+e(x)+'"></option>').join('')+'</datalist>':'');
 }
 if(mode!=='multi')html=html.replace(/<(input|select|textarea)(?=[ >])/, '<$1 id="'+id+'-control"');
 const targetRequired=me.job==='counsellor'&&(intakeInfo?.review?.required||intakeCatalog.level2Required||[]).includes(k);
 const mismatch=intakeInfo?.review?.changes?.find(x=>x.key===k);
 return '<div data-field-key="'+key+'" class="profile-field aligned-field '+(mismatch?'review-mismatch':'')+'"><label class="field-caption" for="'+id+'-control">'+label+(' <span class="required-mark" '+(req||targetRequired?'':'hidden')+'>*</span>')+'</label>'+html+fieldCheckControl(k,mode,intakeInfo?.checks?.[k])+(mismatch?'<small class="review-old">Mismatch · First call: '+e(valueText(mismatch.before))+'</small>':'')+'</div>'
}
function ageFromDate(v){if(!v)return '';const d=new Date(v+'T00:00:00'),n=new Date();if(Number.isNaN(+d)||d>n)return '';let a=n.getFullYear()-d.getFullYear();if(n.getMonth()<d.getMonth()||(n.getMonth()===d.getMonth()&&n.getDate()<d.getDate()))a--;return a>=0&&a<=120?a:''}
async function intakeView(){
 intakeCatalog=await api('intake/catalog');intakeInfo=intakeId?await api('intake/detail',{id:intakeId}):{lead:null,data:{},profileVersion:0};
 const editing=!!intakeInfo.lead,all=intakeCatalog.fields,level2=me.job==='counsellor';
 shell(h(editing?'Edit original lead form':'Create new lead','Complete the original client lead fields now, or save available information and return later.')+
 '<div class="candidate-head"><div><button class="secondary" data-action="intake-back">← Lead register</button><h2>'+e(editing?intakeInfo.lead.name:'New candidate')+'</h2><span>109 original headings · exact source option lists · 6 additional eligibility fields</span></div><span class="pill ready">Client source catalog</span></div>'+
 '<div class="training-note">Synthetic data only. Original status is retained separately from the Enterprise pipeline stage. '+(level2?'Counsellor: * fields are mandatory for applicable final verification. Save incomplete work as a draft.':'First call: only essential fields are mandatory. Other details may be entered when available.')+'</div>'+
 '<form id="original-lead-form"><div class="intake-toolbar"><div><b>Original lead entry</b><small>'+(level2?'Manually confirm each applicable field, correct mismatches and complete required fields.':'Enter available details and mark each field verification manually.')+'</small></div><div class="doc-actions"><button type="button" class="secondary" data-action="intake-expand">Expand all</button><button type="button" class="secondary" data-action="intake-collapse">Collapse all</button><button type="submit" class="primary">'+(level2?'Save & review →':'Save & continue →')+'</button></div></div>'+
 '<section class="card lead-section-index"><h2>Candidate profile progress</h2>'+trackerMarkup()+leadSectionLinks(intakeId,true)+'</section>'+
 leadGroups.map(([name,start,end],i)=>'<details id="lead-section-'+i+'" class="card intake-section" '+(intakeTarget===null||i===intakeTarget?'open':'')+'><summary><b>'+e(name)+'</b><span>'+ (end-start)+' fields</span></summary><div class="profile-grid">'+all.slice(start,end).map((f,j)=>intakeField(f,start+j)).join('')+'</div></details>').join('')+
 '<details id="lead-section-9" class="card intake-section" '+(intakeTarget===null||intakeTarget===9?'open':'')+'><summary><b>Additional eligibility inputs</b><span>'+intakeCatalog.extra.length+' fields</span></summary><div class="profile-grid">'+intakeCatalog.extra.map((f,i)=>intakeField(f,109+i)).join('')+'</div></details><div class="doc-actions"><button class="primary" type="submit">'+(level2?'Save & review →':'Save & continue →')+'</button><button class="secondary" type="button" data-action="intake-back">Cancel</button></div></form>');
 updateIntakeTracker();
 if(intakeTarget!==null)jumpLeadSection(intakeTarget);
}
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action]');if(!b)return;const a=b.dataset.action;
 if(a==='intake-new')run(async()=>{intakeId=null;intakeTarget=null;view='intake'});
 if(a==='intake-edit')run(async()=>{intakeId=b.dataset.id;intakeTarget=b.dataset.group===undefined?null:Number(b.dataset.group);view='intake'});
 if(a==='intake-back'&&confirmWorkspaceLeave())run(async()=>{const id=intakeId;intakeId=null;intakeTarget=null;if(callerJob()&&id){callId=id;view='call-detail'}else view=callerJob()?'dashboard':'leads'});
 if(a==='intake-expand')document.querySelectorAll('.intake-section').forEach(x=>x.open=true);
 if(a==='intake-collapse')document.querySelectorAll('.intake-section').forEach(x=>x.open=false);
 if(a==='intake-jump')jumpLeadSection(Number(b.dataset.group))
});
root.addEventListener('input',ev=>{if(!ev.target.closest('#original-lead-form'))return;if(ev.target.name==='c.status'){const x=document.querySelector('[data-derived="c.nextAction"]');if(x)x.value=intakeCatalog.actions[ev.target.value]||'Not set'}if(ev.target.name==='p.dob'){const x=document.querySelector('[data-derived="c.age"]');if(x)x.value=ageFromDate(ev.target.value)}updateIntakeTracker()});
root.addEventListener('change',ev=>{if(ev.target.closest('#original-lead-form'))updateIntakeTracker()});
root.addEventListener('invalid',ev=>{if(!ev.target.closest('#original-lead-form'))return;const section=ev.target.closest('.intake-section');if(section)section.open=true;updateIntakeTracker()},true);
root.addEventListener('submit',ev=>{if(ev.target.id!=='original-lead-form')return;ev.preventDefault();const f=ev.target;
 const data={};for(const x of f.elements){if(!x.name||['c.name','c.phone','c.source','c.owner'].includes(x.name))continue;const v=x.multiple?[...x.selectedOptions].map(o=>o.value):x.value;if(v!==''&&(!Array.isArray(v)||v.length))data[x.name]=v}
 const body={name:f.elements.namedItem('c.name').value,phone:f.elements.namedItem('c.phone').value,source:f.elements.namedItem('c.source').value,owner:f.elements.namedItem('c.owner').value,data,checks:readFieldChecks(f)};
 if(intakeId)Object.assign(body,{id:intakeId,leadVersion:intakeInfo.lead.version,profileVersion:intakeInfo.profileVersion});
 run(async()=>{const result=await api('intake/save',body);intakeTarget=null;if(callerJob()){callId=result.id;view='call-detail';msg='Original lead form saved. Record the call.'}else{await openProfile(result.id);msg='Original lead form saved. Continue with eligibility.'}})
});
