'use strict';
let ep=null,ec=null,er=[],chosen=new Set(),timer=null,requestSeq=0,editSeq=0,ruleData=[],evaluationReady=false,eligibilityProfileCatalog=null,eligibilityProfileDetail=null;
const shortId=id=>id.slice(0,8).toUpperCase();
const quick=['p.degreeStatus','p.degreePercent','p.dob','p.ieltsOverall','p.ieltsLowest','p.maxBudgetINR','p.maxTuitionINR','p.whatsapp','p.residence','p.course','c.initialCountries'];
function profileInput(f,i){
 const k=f.canonical_key,years=['p.gap','p.workYears'].includes(k),raw=ep.data[k]??'',v=years&&raw!==''&&Number.isFinite(Number(raw))?String(Number(raw)):raw,mode=years?'number':f.mode,id='options-'+i,name=e(k),label=e(f.heading);
 let inp;
 if(mode==='staff')inp='<select name="'+name+'"><option value="">Not provided</option>'+ (ep.staff||[]).filter(x=>x.active||x.id===v).map(x=>'<option value="'+e(x.id)+'" '+(x.id===v?'selected':'')+'>'+e(x.name)+'</option>').join('')+'</select>';
 else if(mode==='multi')inp=multiPicker(f.options,v,k,id,label);
 else if(mode==='select')inp='<select name="'+name+'" '+(mode==='multi'?'multiple size="4"':'')+'>'+ (mode==='select'?'<option value="">Not provided</option>':'')+f.options.map(x=>'<option value="'+e(x)+'" '+((Array.isArray(v)?v.includes(x):v===x)?'selected':'')+'>'+e(x)+'</option>').join('')+'</select>';
 else if(mode==='textarea')inp='<textarea name="'+name+'" rows="2" maxlength="2000">'+e(v)+'</textarea>';
 else {const t=['date','email','url','datetime-local','number'].includes(mode)?mode:'text';inp='<input name="'+name+'" type="'+t+'" value="'+e(v)+'" '+(t==='number'?'step="any" '+(years?'min="0" max="100" inputmode="decimal" ':'')+(typeof f.min==='number'?'min="'+f.min+'" ':'')+(typeof f.max==='number'?'max="'+f.max+'" ':''):'maxlength="2000"')+(mode==='combo'?' list="'+id+'"':'')+' placeholder="Not provided">'+(mode==='combo'?'<datalist id="'+id+'">'+f.options.map(x=>'<option value="'+e(x)+'"></option>').join('')+'</datalist>':'')}
 if(mode!=='multi')inp=inp.replace(/<(input|select|textarea)(?=[ >])/, '<$1 id="'+id+'-control"');
 return '<div data-field-key="'+name+'" class="profile-field aligned-field"><label class="field-caption" for="'+id+'-control">'+label+' <span class="required-mark" hidden>*</span></label>'+inp+fieldCheckControl(k,mode,ep.checks?.[k])+'</div>';
}
function readProfile(){
 const f=document.querySelector('#candidate-profile'),out={};if(!f)return out;
 for(const x of f.elements){if(!x.name)continue;const v=x.multiple?[...x.selectedOptions].map(o=>o.value):x.value;if(v!==''&&(!Array.isArray(v)||v.length))out[x.name]=v}
 return out
}
function liveEligibilityProgress(){
 const form=document.querySelector('#candidate-profile');if(!form||!eligibilityProfileCatalog||!ep)return;
 const values=trackerSavedData(ep.lead,readProfile()),cat=eligibilityProfileCatalog,checks={...ep.checks,...readFieldChecks(form)},full=isFullReview(),result=trackerStates([...cat.fields,...cat.extra],values,cat.reviewPolicy,eligibilityProfileDetail?.review,full,trackerSavedData(ep.lead,ep.data));
 const finalRequired=trackerRequired(values,cat.reviewPolicy,true);result.reportMissing=[...finalRequired].filter(k=>trackerMissing(k,values,cat.reviewPolicy,true)).length;result.reportUnconfirmed=[...finalRequired].filter(k=>checks[k]!=='confirmed').length;
 const confirmed=[...result.required].filter(k=>checks[k]==='confirmed').length;
 document.querySelectorAll('.saved-section-tracker').forEach(el=>{paintTracker(el,result);const text=el.querySelector('.tracker-progress-text');if(text)text.textContent+=' · '+confirmed+' / '+result.total+' manually confirmed';el.querySelectorAll('.lead-section-link').forEach(b=>{const group=allLeadGroups[Number(b.dataset.group)],keys=[...cat.fields,...cat.extra].slice(group[1],group[2]).map(f=>f.canonical_key),pending=keys.filter(k=>result.required.has(k)&&checks[k]!=='confirmed').length;if(pending&&b.dataset.state==='complete'){b.dataset.state='inprogress';b.querySelector('.section-status').textContent=pending+' confirmation pending'}})});
 result.unconfirmed=result.total-confirmed;
 for(const node of form.querySelectorAll('[data-field-key]')){const key=node.dataset.fieldKey,required=result.required.has(key),missing=required&&trackerMissing(key,values,cat.reviewPolicy,full),mark=node.querySelector('.required-mark');mark.hidden=!required;mark.textContent=missing?'* Required':'*';node.classList.toggle('required-missing',missing);node.classList.toggle('review-mismatch',result.mismatches.has(key));}
 return result;
}
function clearEligibility(message){er=[];chosen.clear();evaluationReady=false;const t=document.querySelector('#eligibility-results');if(t)t.innerHTML='<div class="empty">'+e(message)+'</div>';const count=document.querySelector('#selection-count');if(count)count.textContent='0 selected';const panel=document.querySelector('#report-panel');if(panel)panel.innerHTML='';const btn=document.querySelector('[data-action="prepare-result"]');if(btn)btn.disabled=true}
async function refreshEligibility(){
 const id=ep?.lead.id;if(!id||view!=='eligibility')return;const seq=++requestSeq;clearEligibility('Checking current candidate profile…');
 const state=document.querySelector('#evaluation-state');if(state)state.textContent='Checking…';
 try{const r=await api('eligibility/evaluate',{id,data:readProfile()});if(seq!==requestSeq||view!=='eligibility'||ep?.lead.id!==id)return;er=r.results;evaluationReady=true;updateResults();const btn=document.querySelector('[data-action="prepare-result"]');const progress=liveEligibilityProgress();if(btn)btn.disabled=!!(progress?.reportMissing||progress?.reportUnconfirmed);if(state)state.textContent=progress?.reportMissing||progress?.reportUnconfirmed?'Preview · complete and confirm applicable fields before sharing':'Live · training rules';}
 catch(err){if(seq===requestSeq&&state){state.textContent='Check input: '+err.message;clearEligibility('Correct the form to see updated results.')}}
}
function updateResults(){
 const target=document.querySelector('#eligibility-results');if(!target||!evaluationReady)return;
 const q=document.querySelector('#result-search')?.value.toLowerCase()||'',s=document.querySelector('#result-status')?.value||'',byBudget=document.querySelector('#cost-filter')?.checked;
 const rows=er.filter(r=>(!q||(r.country+' '+r.programme+' '+r.id).toLowerCase().includes(q))&&(!s||r.status===s)&&(!byBudget||(r.budget!=null&&r.tuition!=null&&!r.checks.some(c=>['Total budget INR','Annual tuition INR'].includes(c.label)&&c.status!=='Passed'))));
 target.innerHTML=rows.length?rows.map(r=>'<article class="result"><div class="result-top"><label class="pick"><input type="checkbox" data-select-result="'+e(r.id)+'" '+(chosen.has(r.id)?'checked':'')+'> <span><strong>'+e(r.programme)+'</strong><small>'+e(r.id)+' · '+e(r.country)+'</small><small>Budget: '+e(r.budget??'Not configured')+' · Tuition: '+e(r.tuition??'Not configured')+' INR</small></span></label><span class="result-badge '+(r.status.startsWith('Eligible')?'pass':r.status==='Not eligible'?'fail':'review')+'">'+e(r.status)+'</span></div><details><summary>View '+r.checks.length+' checks</summary>'+r.checks.map(c=>'<div class="checkline"><span>'+e(c.label)+'</span><b class="'+(c.status==='Passed'?'good':c.status==='Failed'?'danger-text':'')+'">'+e(c.status)+'</b><small>Required: '+e(c.required)+' · Actual: '+e(c.actual??'Not provided')+'</small></div>').join('')+'</details></article>').join(''):empty('No matching training results.');
 document.querySelector('#selection-count').textContent=chosen.size+' selected';
}
async function eligibilityView(){
 if(!ec)ec=await api('eligibility/catalog');
 const ls=(await api('leads')).leads;
 if(!ep||!ls.some(l=>l.id===ep.lead.id)){shell(h('Candidate & eligibility workspace','Open a candidate to complete their profile and review live training results.')+ '<div class="training-note">Training only · Original ZIP rule rows are not approved for real admission decisions.</div>'+card('Choose candidate',ls.length?table(['Candidate','Stage','Action'],ls.map(l=>[e(l.name),e(l.stage),'<button class="secondary" data-action="open-profile" data-id="'+e(l.id)+'">Open profile →</button>'])):empty('Create a lead first.')));return}
 const profileCatalog=await api('intake/catalog'),profileDetail=await api('intake/detail',{id:ep.lead.id});eligibilityProfileCatalog=profileCatalog;eligibilityProfileDetail=profileDetail;ep.data=profileDetail.data;ep.version=profileDetail.profileVersion;ep.checks=profileDetail.checks||{};
 const fields=ec.fields,primary=quick.map(k=>fields.find(f=>f.canonical_key===k)).filter(Boolean);
 let other=fields.filter(f=>!quick.includes(f.canonical_key));
 shell(h('Candidate & eligibility','Build the original candidate profile and review results while you enter information.')+
 '<div class="candidate-head"><div>'+(callerJob()?'<button class="secondary" data-action="call-open" data-id="'+e(ep.lead.id)+'">← Call / verification workspace</button>':'<button class="secondary" data-action="choose-profile">← Candidate list</button>')+' <button class="secondary" data-action="intake-edit" data-id="'+e(ep.lead.id)+'">Open complete lead form</button><h2>'+e(ep.lead.name)+'</h2><span>'+shortId(ep.lead.id)+' · '+e(ep.lead.stage)+'</span></div><div><span class="pill planned">Synthetic data only</span><p id="save-state">Saved profile v'+ep.version+'</p></div></div>'+
 '<div class="training-note"><strong>TRAINING ONLY</strong> · 5 original test rules; 55 draft and 90 reserved rows are not evaluated. No real country admissions decision.</div>'+
 card('Candidate profile progress','<div class="saved-section-tracker">'+trackerMarkup()+leadSectionLinks(ep.lead.id)+'</div>')+
 '<div class="elig-grid"><section class="card profile-pane"><div class="panel-title"><div><h2>Candidate profile</h2><p>Enter available details and save at any time. The counsellor completes applicable qualification requirements.</p></div><button class="primary" form="candidate-profile" type="submit">Save profile</button></div><form id="candidate-profile"><h3>Eligibility essentials</h3><div class="profile-grid">'+primary.map(profileInput).join('')+'</div><details class="field-section"><summary>Original lead fields · '+other.length+' editable fields</summary><div class="profile-grid">'+other.map((f,i)=>profileInput(f,i+100)).join('')+'</div></details></form></section>'+
 '<section class="card result-pane"><div class="panel-title"><div><h2>Live eligibility</h2><p id="evaluation-state">Checking…</p></div><span class="pill ready">Rule engine</span></div><div class="result-filters"><input id="result-search" placeholder="Search pathway / country"><select id="result-status"><option value="">All outcomes</option>'+['Eligible (test)','Not eligible','Insufficient information','Manual review required'].map(x=>'<option>'+e(x)+'</option>').join('')+'</select><label class="pick"><input type="checkbox" id="cost-filter"> Exclude failed / unknown cost checks</label></div><div id="eligibility-results"></div><div class="result-footer"><b id="selection-count">0 selected</b><button class="primary" data-action="prepare-result" disabled>Prepare selected</button></div><div id="report-panel"></div></section></div>');
 liveEligibilityProgress();
 await refreshEligibility()
}
async function rulesView(){
 const data=await api('eligibility/rules');ruleData=data.rules;
 shell(h('Eligibility Rule Master','Source references retained for authorized company review.')+
 '<div class="metrics"><div><small>Imported rows</small><b>150</b></div><div><small>Draft</small><b>55</b></div><div><small>Reserved</small><b>90</b></div><div><small>Training tests</small><b>5</b></div></div>'+
 '<div class="training-note">Only original TRAINING ONLY rules are executable. Draft rows remain read-only pending company-approved criteria.</div>'+
 card('Test cost settings','<form data-form="rule-cost" class="formgrid"><label>Original training rule<select name="id">'+ruleData.filter(r=>r.status==='Test').map(x=>'<option value="'+e(x.id)+'">'+e(x.id+' · '+x.programme)+'</option>').join('')+'</select></label><label>Minimum budget INR (optional)<input name="budget" type="number" min="0" step="1"></label><label>Demo annual tuition INR (optional)<input name="tuition" type="number" min="0" step="1"></label><button class="primary">Save test costs</button></form>')+
 card('Original source rules','<input id="search" placeholder="Search rule, country, programme, status">'+table(['Rule ID','Country','Programme','Status','Criteria'],ruleData.map(r=>[e(r.id),e(r.country||'—'),e(r.programme||'—'),e(r.status),'<details><summary>View source criteria</summary>'+Object.entries(r.criteria).map(([k,v])=>'<p><b>'+e(k)+':</b> '+e(v)+'</p>').join('')+'</details>']))))
}
async function openProfile(id){evaluationReady=false;requestSeq++;ep=await api('eligibility/profile',{id});er=[];chosen.clear();view='eligibility';}
function reportContent(){
 return er.filter(r=>chosen.has(r.id)).map(r=>r.programme+' — '+r.status+'\n'+r.checks.map(c=>c.label+': '+c.status+' (required '+c.required+', actual '+(c.actual??'not provided')+')').join('\n')).join('\n\n')
}
root.addEventListener('input',ev=>{if(ev.target.closest('#candidate-profile')){editSeq++;requestSeq++;clearEligibility('Checking updated profile…');document.querySelector('#report-panel').innerHTML='';document.querySelector('#save-state').textContent='Unsaved changes';clearTimeout(timer);timer=setTimeout(()=>{liveEligibilityProgress();refreshEligibility()},300)}else if(ev.target.id==='result-search')updateResults()});
root.addEventListener('change',ev=>{if(ev.target.matches('[data-check-key]')&&ev.target.closest('#candidate-profile')){liveEligibilityProgress()}else if(ev.target.matches('[data-select-result]')){ev.target.checked?chosen.add(ev.target.dataset.selectResult):chosen.delete(ev.target.dataset.selectResult);document.querySelector('#selection-count').textContent=chosen.size+' selected';document.querySelector('#report-panel').innerHTML=''}else if(['result-status','cost-filter'].includes(ev.target.id))updateResults()});
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action]');if(!b)return;const a=b.dataset.action;
 if(a==='open-profile')run(async()=>openProfile(b.dataset.id));
 if(a==='choose-profile')run(async()=>{ep=null;chosen.clear()});
 if(a==='prepare-result'){if(!evaluationReady){alert('Wait for live checking to complete.');return}if(!chosen.size){alert('Select at least one test result.');return}const text='TRAINING ONLY — NOT ADMISSION ADVICE\nCandidate: '+ep.lead.name+' · '+shortId(ep.lead.id)+'\n\n'+reportContent();document.querySelector('#report-panel').innerHTML='<div class="report-block"><h3>Selected-result preview</h3><textarea readonly id="report-text" rows="10">'+e(text)+'</textarea><pre class="print-text">'+e(text)+'</pre><div class="report-actions"><button data-action="copy-report" class="secondary">Copy text</button><button data-action="print-report" class="secondary">Print / PDF</button><button data-action="excel-report" class="primary">Export XLSX</button></div><small>Excel exports the latest saved profile; save current changes first.</small></div>'}
 if(a==='copy-report'){const text=document.querySelector('#report-text');text.select();navigator.clipboard.writeText(text.value).catch(()=>document.execCommand('copy'))}
 if(a==='print-report'){window.print()}
 if(a==='excel-report'){(async()=>{try{if(document.querySelector('#save-state')?.textContent==='Unsaved changes')throw Error('Save the profile first and reselect results.');const x=await api('eligibility/export',{id:ep.lead.id,selected:[...chosen]});const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(x.xlsx),c=>c.charCodeAt(0))],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));const a=document.createElement('a');a.href=url;a.download='MAPID-training-eligibility.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(err){alert(err.message)}})()}
});
root.addEventListener('submit',ev=>{if(ev.target.id==='candidate-profile'){ev.preventDefault();const data=readProfile();run(async()=>{const r=await api('eligibility/save',{id:ep.lead.id,version:ep.version,data,checks:readFieldChecks(ev.target)});ep.data=data;ep.version=r.version;ep.checks=r.checks;msg='Candidate profile saved.'})}else if(ev.target.dataset.form==='rule-cost'){ev.preventDefault();const d=Object.fromEntries(new FormData(ev.target));run(async()=>{await api('eligibility/rule-save',d);msg='Training costs updated.'})}});
