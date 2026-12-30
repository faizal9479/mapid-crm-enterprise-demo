let deskId=null,deskState=null,deskQueueSignature="",deskStep=1,deskShare=null;
const deskAdmin=()=>me?.role==='admin';
const deskStatus={pending:'New',in_progress:'In progress',ready:'Ready for office / payment',cancelled:'Cancelled'};
const deskName=x=>deskStatus[x]||x;
async function deskQueue(initial){
 const d=initial||await api('application-desk/queue'),cases=d.cases,open=cases.filter(x=>['pending','in_progress'].includes(x.status));
 deskQueueSignature=JSON.stringify(d);
 shell(h(deskAdmin()?'Application processing':'My application queue','Study Abroad · Candidate files and document checklist')+
 '<div class="metrics">'+[['Pending works',open.length],['New entries',open.filter(x=>x.status==='pending').length],['Ready / closed',cases.length-open.length],['Requested documents',cases.reduce((n,x)=>n+(x.requested||0),0)]].map(([k,v])=>'<div><small>'+e(k)+'</small><b>'+v+'</b></div>').join('')+'</div>'+
 (deskAdmin()?card('Application staff workload',d.staff.length?table(['Staff','Status','Pending'],d.staff.map(x=>[e(x.name),x.active?'Active':'Disabled',String(x.pending)])) :empty('Add application staff under Staff accounts.')):'')+
 card('Application queue','<div class="toolbar"><input id="search" placeholder="Search candidate or number"><button class="secondary" data-action="desk-refresh">Refresh</button>'+(deskAdmin()?'<button class="primary" data-action="desk-sync">Sync earlier counselling handoffs</button>':'')+'</div>'+
 (cases.length?table(['Candidate','Phone / source','Assigned staff','Destination','Status','Follow-up','Action'],cases.map(x=>[e(x.name)+'<small class="doc-sub">'+e(x.lead_id.slice(0,8))+'</small>',e(x.phone)+'<small class="doc-sub">'+e(x.source)+'</small>',e(x.assignee_name||'Waiting for assignment'),e(x.destination||'Not selected'),'<span class="pill">'+e(deskName(x.status))+'</span>'+(x.requested?'<small class="doc-sub desk-warn">'+x.requested+' document(s) requested</small>':''),e(x.followup||'Not scheduled'),'<button class="primary" data-action="desk-open" data-id="'+e(x.lead_id)+'">'+(['pending','in_progress'].includes(x.status)?'Open file':'View record')+' →</button>'])):empty('No application files yet.'))));
}
function deskValue(f,k,v){
 if(f.mode==='multi')return multiPicker(f.options,v,k,'desk-'+k,f.heading);
 if(f.mode==='select')return '<select name="'+e(k)+'">'+opt([['','Not provided'],...f.options.map(x=>[x,x])],v||'')+'</select>';
 return '<input name="'+e(k)+'" type="'+(f.mode==='date'?'date':f.mode==='number'?'number':'text')+'" '+(f.mode==='number'?'step="any"':'')+' value="'+e(v??'')+'">';
}
function deskAdd(editable){return editable?'<details class="desk-add"><summary>+ Add document requirement</summary><form data-form="desk-add-document" class="formgrid"><label>Document name<input name="label" maxlength="100" required placeholder="e.g. Licence"></label><label class="desk-consent"><input type="checkbox" name="required" checked> Required for this case</label>'+button('Add document')+'</form></details>':''}
function deskDocList(doc,editable,checklist){return '<div class="desk-docs">'+doc.map(x=>{
 const good=['Received','Verified'].includes(x.status),missing=['Pending','Rejected','Requested'].includes(x.status);
 return '<article class="desk-doc '+(good?'desk-present':'')+'"><div class="desk-doc-head"><div><strong>'+e(x.label)+'</strong><small class="doc-sub">'+(x.required?'Required':'Optional / if applicable')+(x.country?' · '+e(x.country):'')+'</small></div><span class="desk-state '+(good?'desk-good':missing?'desk-warn':'')+'">'+e(x.status)+'</span></div>'+
 (x.filename?'<p class="desk-filename">'+e(x.filename)+'</p><button class="secondary" data-action="desk-download" data-id="'+e(x.doc_key)+'">Download original</button>':'')+
 (x.note?'<p>'+e(x.note)+'</p>':'')+
 (editable?'<form data-form="desk-upload" class="desk-upload"><input type="hidden" name="doc" value="'+e(x.doc_key)+'"><label>Choose file<input name="file" type="file" accept="application/pdf,image/png,image/jpeg" required></label>'+button(x.filename?'Replace file':'Upload file')+'</form>':'')+
 (checklist&&editable&&x.custom?'<form data-form="desk-requirement" class="desk-actions"><input type="hidden" name="doc" value="'+e(x.doc_key)+'"><label class="desk-consent"><input type="checkbox" name="required" '+(x.required?'checked':'')+'> Required</label>'+button('Save requirement')+'</form>':'')+
 (checklist&&editable&&missing?'<div class="desk-actions"><button class="secondary" data-action="desk-request-draft" data-id="'+e(x.doc_key)+'">Request via WhatsApp</button><button class="secondary" data-action="desk-request" data-id="'+e(x.doc_key)+'">Mark requested after sending</button></div>':'')+
 (deskAdmin()&&editable&&x.filename&&['Received','Verified','Rejected'].includes(x.status)?'<form data-form="desk-review" class="formgrid"><input type="hidden" name="doc" value="'+e(x.doc_key)+'"><label>Review<select name="status"><option>Verified</option><option>Rejected</option></select></label><label>Review note<input name="note" maxlength="500"></label>'+button('Save review')+'</form>':'')+'</article>'
 }).join('')+'</div>'}
async function deskDetail(){
 deskShare=null;
 const d=deskState=await api('application-desk/detail',{id:deskId}),a=d.case,editable=['pending','in_progress'].includes(a.status),p=d.profile,doc=d.documents.filter(x=>x.applicable);
 const recipient=String(p['p.whatsapp']||d.lead.phone).replace(/\D/g,'');const number=recipient.length===10?'91'+recipient:recipient;
 const pending=doc.filter(x=>!['Received','Verified'].includes(x.status)).map(x=>x.label+(x.required?'':' (if applicable)'));
 const message='Hello '+d.lead.name+', MAPID Study Abroad here. Please provide the following pending documents through an agreed secure method:\n'+pending.map(x=>'• '+x).join('\n')+'\nThank you.';
 const heads=d.handlers;
 const profileRows=Object.entries(p).filter(([k])=>d.fields[k]).map(([k,v])=>[e(d.fields[k].heading),e(Array.isArray(v)?v.join(', '):String(v))]);
 shell(h(d.lead.name,'Application file · '+deskName(a.status))+'<button class="secondary" data-action="desk-back">← Application queue</button>'+
 '<div class="desk-steps"><button class="'+(deskStep===1?'primary':'secondary')+'" data-action="desk-step1">1 · Collect documents</button><button class="'+(deskStep===2?'primary':'secondary')+'" data-action="desk-step2">2 · Country checklist</button></div>'+
 (deskStep===1?
 card('Candidate & handoff',table(['Field','Details'],[['Mobile',e(d.lead.phone)],['Source',e(d.lead.source)],['First call',e(heads.firstCall?.name||'—')],['Second call saved',e(heads.secondCallSaved?.name||'—')],['Counsellor',e(heads.assigned?.name||'—')],['Status',e(deskName(a.status))]])+(deskAdmin()&&editable?'<form data-form="desk-assign" class="formgrid"><label>Assigned application staff<select required name="target">'+opt([['','Select staff'],...d.staff.filter(x=>x.active).map(x=>[x.id,x.name+' · '+x.pending+' pending'])],a.assignee||'')+'</select></label>'+button('Reassign')+'</form>':''))+
 card('Candidate profile',(profileRows.length?table(['Field','Recorded value'],profileRows):empty('No additional details recorded.'))+(d.missing.length?'<details><summary>'+d.missing.length+' details still pending</summary><ul>'+d.missing.map(x=>'<li>'+e(x.label)+'</li>').join('')+'</ul></details>':'')+(editable?'<details><summary>Collect or correct candidate details</summary><form data-form="desk-profile" class="formgrid"><label>Field<select name="key" id="desk-field">'+opt(Object.entries(d.fields).map(([k,f])=>[k,f.heading]),Object.keys(d.fields)[0])+'</select></label><label>Value<div id="desk-field-value">'+deskValue(d.fields[Object.keys(d.fields)[0]],'value',p[Object.keys(d.fields)[0]])+'</div></label>'+button('Save candidate detail')+'</form></details>':''))+
 card('Private candidate folder','<p class="doc-sub">Client ID: '+e(a.lead_id)+' · PDF / PNG / JPEG up to 3 MB each. Fictional files only in this demo. No malware scanner.</p>'+deskDocList(doc,editable,false)+deskAdd(editable))+
 card('Candidate confirmation & WhatsApp','<label>WhatsApp number<input id="desk-recipient" value="'+e(number)+'" inputmode="tel"></label><label>Message<textarea id="desk-message" rows="5">'+e(message)+'</textarea></label>'+
 '<p>Select the received files to include with the profile summary.</p><div class="desk-share-files">'+doc.filter(x=>x.filename&&['Received','Verified'].includes(x.status)).map(x=>'<label><input type="checkbox" name="desk-share-file" value="'+e(x.doc_key)+'"> '+e(x.label)+' · '+e(x.filename)+'</label>').join('')+'</div><label class="desk-consent"><input id="desk-consent" type="checkbox"> I have confirmed the recipient and permission to share the selected personal details and files.</label><div class="desk-actions"><button class="primary" data-action="desk-prepare">Prepare PDF & text</button><button class="secondary" data-action="desk-whatsapp">Open WhatsApp chat</button></div><div id="desk-share-result"></div><p class="doc-sub">Download the combined PDF and attach it in the opened chat. WhatsApp links cannot attach files automatically; no message is sent by the CRM.</p>')+
 '<div class="desk-actions"><button class="primary" data-action="desk-step2">Continue → Country checklist</button></div>'
 :
 card('Destination requirements','<p>Choose the actual country. Suggested documents are a provisional starting list, not official visa or university requirements. Save the country first, mark the applicable suggestions as required, then confirm the institution’s current checklist and save again.</p>'+
 (editable?'<form data-form="desk-destination" class="formgrid"><label>Destination country<select name="country" required>'+opt([['','Select country'],...d.countries.map(x=>[x,x])],d.destination.country||((p['c.initialCountries']||[]).length===1?p['c.initialCountries'][0]:''))+'</select></label><label class="desk-consent"><input name="confirmed" type="checkbox" '+(d.destination.confirmed?'checked':'')+'> Current institution requirements reviewed and confirmed</label>'+button('Save destination checklist')+'</form>':'<p>'+e(d.destination.country||'Not selected')+'</p>')+
 (d.destination.country?'<div class="desk-overview"><span class="desk-good">'+doc.filter(x=>['Received','Verified'].includes(x.status)).length+' received</span><span class="desk-warn">'+doc.filter(x=>x.required&&!['Received','Verified'].includes(x.status)).length+' required missing</span><span>'+doc.filter(x=>x.status==='Verified').length+' verified</span></div>'+deskDocList(doc,editable,true)+deskAdd(editable):empty('Save a destination to load its checklist.')))+
 (editable?card('Follow-up & office handoff','<p>Required documents must be verified by an administrator before sending the file to the office / payment stage.</p><form data-form="desk-save" class="formgrid"><label>Follow-up date<input type="date" name="followup" value="'+e(a.followup)+'"></label><label>Outcome<select name="status">'+opt([['in_progress','In progress'],['ready','Ready for office / payment'],['cancelled','Cancelled']],'in_progress')+'</select></label><label>Application notes<textarea name="note" maxlength="2000">'+e(a.note)+'</textarea></label>'+button('Save application')+'</form>'):'')+
 '<div class="desk-actions"><button class="secondary" data-action="desk-step1">← Documents & sharing</button></div>')+
 card('Activity history',d.history.length?table(['Action','Staff','Date'],d.history.map(x=>[e(x.action),e(x.name),e(new Date(x.created*1000).toLocaleString())])):empty('No activity.')));
}
root.addEventListener('change',ev=>{if(ev.target.id==='desk-field'){const k=ev.target.value;root.querySelector('#desk-field-value').innerHTML=deskValue(deskState.fields[k],'value',deskState.profile[k])}});
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action^="desk-"]');if(!b)return;const action=b.dataset.action;
 if(action==='desk-whatsapp'){if(!root.querySelector('#desk-consent')?.checked){alert('Confirm recipient and permission first.');return}const n=root.querySelector('#desk-recipient').value.replace(/\D/g,''),message=root.querySelector('#desk-message').value;if(!/^\d{10,15}$/.test(n)){alert('Enter a valid international WhatsApp number.');return}if(confirm('Open WhatsApp draft for +'+n+'?'))window.open('https://wa.me/'+n+'?text='+encodeURIComponent(message),'_blank','noopener,noreferrer');return}
 if(action==='desk-request-draft'){
  const d=deskState,doc=d.documents.find(x=>x.doc_key===b.dataset.id);if(!doc)return;
  let n=String(d.profile['p.whatsapp']||d.lead.phone).replace(/\D/g,'');if(n.length===10)n='91'+n;
  if(!/^\d{10,15}$/.test(n)){alert('Add a valid candidate WhatsApp number first.');return}
  const message='Hello '+d.lead.name+', MAPID Study Abroad here. Please provide '+doc.label+' through our agreed secure method. Thank you.';
  if(confirm('Open the candidate WhatsApp chat at +'+n+'? Verify recipient first. Send the draft yourself, then mark the document requested.'))window.open('https://wa.me/'+n+'?text='+encodeURIComponent(message),'_blank','noopener,noreferrer');
  return;
 }
 if(action==='desk-request'&&!confirm('Confirm that you have already requested this document directly from the candidate.'))return;
 if(action==='desk-prepare'){
  if(!root.querySelector('#desk-consent')?.checked){alert('Confirm recipient and permission first.');return}
  const n=root.querySelector('#desk-recipient').value.replace(/\D/g,'');if(!/^\d{10,15}$/.test(n)){alert('Enter a valid WhatsApp number.');return}
  if(loading)return;const box=root.querySelector('#desk-share-result');b.disabled=true;box.textContent='Preparing files…';
  (async()=>{try{deskShare=await api('application-desk/share',{id:deskId,consent:true,documents:[...root.querySelectorAll('[name="desk-share-file"]:checked')].map(x=>x.value)});if(!box.isConnected)return;box.innerHTML='<p>'+e(deskShare.warning||'Package prepared. Review before sending.')+'</p><div class="desk-actions">'+(deskShare.pdf?'<button class="primary" data-action="desk-pdf">Download '+(deskShare.combined?'combined PDF':'summary PDF')+'</button>':'')+'<button class="secondary" data-action="desk-text">Download text</button></div>';root.querySelector('#desk-message').value=deskShare.message}catch(err){box.textContent=err.message}finally{b.disabled=false}})();return
 }
 if(action==='desk-pdf'&&deskShare?.pdf){downloadB64(deskShare.pdf,deskShare.filename+'.pdf','application/pdf');return}
 if(action==='desk-text'&&deskShare){const url=URL.createObjectURL(new Blob([deskShare.text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=deskShare.filename+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return}
 if(['desk-step1','desk-step2'].includes(action)&&!confirmWorkspaceLeave())return;
 if(action==='desk-open'&&!confirmWorkspaceLeave())return;
 if(action==='desk-back'&&!confirmWorkspaceLeave())return;
 run(async()=>{if(action==='desk-step1'||action==='desk-step2'){deskStep=action==='desk-step1'?1:2;deskShare=null;workspaceDirty=false}if(action==='desk-request'){await api('application-desk/request',{id:deskId,version:deskState.case.version,doc:b.dataset.id,sent:true});msg='Candidate document request recorded. Admin can track its status.'}if(action==='desk-open'){deskId=b.dataset.id;deskStep=1;deskShare=null;view='application-case'}if(action==='desk-back')view=deskAdmin()?'application-desk':'dashboard';if(action==='desk-sync'){await api('application-desk/sync',{});msg='Previous completed Study Abroad handoffs synchronized.'}if(action==='desk-download'){const r=await api('application-desk/download',{id:deskId,doc:b.dataset.id});downloadB64(r.content,r.filename,r.mime)}});
});
root.addEventListener('submit',ev=>{const f=ev.target,k=f.dataset.form;if(!k?.startsWith('desk-'))return;ev.preventDefault();const form=new FormData(f),b=Object.fromEntries(form),action=k.slice(5),base={id:deskId,version:deskState.case.version};
 if(action==='save'&&b.status!=='in_progress'&&!confirm('Close this application file?'))return;
 run(async()=>{if(action==='upload'){const file=form.get('file');if(file.size>3*1024*1024)throw Error('Document must be 3 MB or smaller');const content=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)});await api('application-desk/upload',{...base,doc:b.doc,filename:file.name,content})}else if(action==='profile'){const key=b.key,fld=deskState.fields[key];await api('application-desk/profile',{...base,profileVersion:deskState.profileVersion,data:{[key]:fld.mode==='multi'?form.getAll('value'):b.value}})}else {if(action==='destination')b.confirmed=form.has('confirmed');if(['add-document','requirement'].includes(action))b.required=form.has('required');await api('application-desk/'+action,{...base,...b})};deskShare=null;workspaceDirty=false;msg='Application updated.';if(action==='save'&&b.status!=='in_progress')view=deskAdmin()?'application-desk':'dashboard'});
});

// Refresh only the queue, never a candidate form or active search.
setInterval(async()=>{
 const account=me?.id,active=()=>me?.id===account&&!loading&&((me?.job==='application'&&view==='dashboard')||(deskAdmin()&&view==='application-desk'))&&!root.querySelector('#search')?.value&&!root.querySelector('.sidebar nav.open');
 if(!account||!active()||document.hidden)return;
 try{const data=await api('application-desk/queue');if(active()&&JSON.stringify(data)!==deskQueueSignature)await deskQueue(data)}catch{}
},10000);
