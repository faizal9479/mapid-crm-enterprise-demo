let deskId=null,deskState=null,deskQueueSignature="";
const deskAdmin=()=>me?.role==='admin';
const deskStatus={pending:'New',in_progress:'In progress',ready:'Prepared for registration',cancelled:'Cancelled'};
const deskName=x=>deskStatus[x]||x;
async function deskQueue(initial){
 const d=initial||await api('application-desk/queue'),cases=d.cases,open=cases.filter(x=>['pending','in_progress'].includes(x.status));
 deskQueueSignature=JSON.stringify(d);
 shell(h(deskAdmin()?'Application processing':'My application queue','Study Abroad · Candidate files and document checklist')+
 '<div class="metrics">'+[['Pending works',open.length],['New entries',open.filter(x=>x.status==='pending').length],['Closed records',cases.length-open.length]].map(([k,v])=>'<div><small>'+e(k)+'</small><b>'+v+'</b></div>').join('')+'</div>'+
 (deskAdmin()?card('Application staff workload',d.staff.length?table(['Staff','Status','Pending'],d.staff.map(x=>[e(x.name),x.active?'Active':'Disabled',String(x.pending)])) :empty('Add application staff under Staff accounts.')):'')+
 card('Application queue','<div class="toolbar"><input id="search" placeholder="Search candidate or number"><button class="secondary" data-action="desk-refresh">Refresh</button>'+(deskAdmin()?'<button class="primary" data-action="desk-sync">Sync earlier counselling handoffs</button>':'')+'</div>'+
 (cases.length?table(['Candidate','Phone / source','Assigned staff','Status','Follow-up','Action'],cases.map(x=>[e(x.name)+'<small class="doc-sub">'+e(x.lead_id.slice(0,8))+'</small>',e(x.phone)+'<small class="doc-sub">'+e(x.source)+'</small>',e(x.assignee_name||'Waiting for assignment'),'<span class="pill">'+e(deskName(x.status))+'</span>',e(x.followup||'Not scheduled'),'<button class="primary" data-action="desk-open" data-id="'+e(x.lead_id)+'">'+(['pending','in_progress'].includes(x.status)?'Open file':'View record')+' →</button>'])):empty('No application files yet.'))));
}
function deskValue(f,k,v){
 if(f.mode==='multi')return multiPicker(f.options,v,k,'desk-'+k,f.heading);
 if(f.mode==='select')return '<select name="'+e(k)+'">'+opt([['','Not provided'],...f.options.map(x=>[x,x])],v||'')+'</select>';
 return '<input name="'+e(k)+'" type="'+(f.mode==='date'?'date':f.mode==='number'?'number':'text')+'" '+(f.mode==='number'?'step="any"':'')+' value="'+e(v??'')+'">';
}
async function deskDetail(){
 const d=deskState=await api('application-desk/detail',{id:deskId}),a=d.case,editable=['pending','in_progress'].includes(a.status),p=d.profile,doc=d.documents;
 const recipient=String(p['p.whatsapp']||d.lead.phone).replace(/\D/g,'');const number=recipient.length===10?'91'+recipient:recipient;
 const pending=doc.filter(x=>x.status!=='Verified').map(x=>x.label+(x.required?'':' (if applicable)'));
 const message='Hello '+d.lead.name+', MAPID Study Abroad here. Please provide the following pending documents through an agreed secure method:\n'+pending.map(x=>'• '+x).join('\n')+'\nThank you.';
 const heads=d.handlers;
 const profileRows=Object.entries(p).filter(([k])=>d.fields[k]).map(([k,v])=>[e(d.fields[k].heading),e(Array.isArray(v)?v.join(', '):String(v))]);
 shell(h(d.lead.name,'Application file · '+deskName(a.status))+'<button class="secondary" data-action="desk-back">← Application queue</button>'+
 card('Candidate & handoff',table(['Field','Details'],[['Mobile',e(d.lead.phone)],['Source',e(d.lead.source)],['First call',e(heads.firstCall?.name||'—')],['Second call saved',e(heads.secondCallSaved?.name||'—')],['Counsellor',e(heads.assigned?.name||'—')],['Status',e(deskName(a.status))]])+(deskAdmin()&&editable?'<form data-form="desk-assign" class="formgrid"><label>Assigned application staff<select required name="target">'+opt([['','Select staff'],...d.staff.filter(x=>x.active).map(x=>[x.id,x.name+' · '+x.pending+' pending'])],a.assignee||'')+'</select></label>'+button('Reassign')+'</form>':''))+
 card('Candidate profile',(profileRows.length?table(['Field','Recorded value'],profileRows):empty('No additional details recorded.'))+(d.missing.length?'<details><summary>'+d.missing.length+' details still pending</summary><ul>'+d.missing.map(x=>'<li>'+e(x.label)+'</li>').join('')+'</ul></details>':'')+(editable?'<details><summary>Collect or correct candidate details</summary><form data-form="desk-profile" class="formgrid"><label>Field<select name="key" id="desk-field">'+opt(Object.entries(d.fields).map(([k,f])=>[k,f.heading]),Object.keys(d.fields)[0])+'</select></label><label>Value<div id="desk-field-value">'+deskValue(d.fields[Object.keys(d.fields)[0]],'value',p[Object.keys(d.fields)[0]])+'</div></label>'+button('Save candidate detail')+'</form></details>':''))+
 card('Document checklist','<p>Provisional checklist only; final requirements depend on the selected institution and programme. Files are private to assigned staff and administrators. Check uploaded documents before opening; no malware scanner is configured.</p>'+doc.map(x=>'<div class="card"><div class="toolbar"><b>'+e(x.label)+(x.required?' *':'')+'</b><span class="pill">'+e(x.status)+'</span></div>'+(x.filename?'<p>'+e(x.filename)+'</p><button class="secondary" data-action="desk-download" data-id="'+e(x.doc_key)+'">Download document</button>':'')+(x.note?'<p>'+e(x.note)+'</p>':'')+(editable?'<form data-form="desk-upload" class="formgrid"><input type="hidden" name="doc" value="'+e(x.doc_key)+'"><label>PDF / PNG / JPEG (max 3 MB)<input name="file" type="file" accept="application/pdf,image/png,image/jpeg" required></label>'+button(x.filename?'Replace file':'Upload file')+'</form>':'')+(deskAdmin()&&editable&&x.filename?'<form data-form="desk-review" class="formgrid"><input type="hidden" name="doc" value="'+e(x.doc_key)+'"><label>Review<select name="status"><option>Verified</option><option>Rejected</option></select></label><label>Review note<input name="note" maxlength="500"></label>'+button('Save review')+'</form>':'')+'</div>').join(''))+
 (editable?card('WhatsApp document reminder','<label>Recipient<input id="desk-recipient" value="'+e(number)+'" inputmode="tel"></label><label>Message<textarea id="desk-message" rows="7">'+e(message)+'</textarea></label><button class="primary" data-action="desk-whatsapp">Open WhatsApp</button><p>Review the recipient and message before sending. WhatsApp opens a draft; nothing is automatically sent.</p>')+card('Follow-up & outcome','<form data-form="desk-save" class="formgrid"><label>Follow-up date<input type="date" name="followup" value="'+e(a.followup)+'"></label><label>Outcome<select name="status">'+opt([['in_progress','In progress'],['ready','Prepared for registration'],['cancelled','Cancelled']],'in_progress')+'</select></label><label>Application notes<textarea name="note" maxlength="2000">'+e(a.note)+'</textarea></label>'+button('Save application')+'</form>'):'')+
 card('Activity history',d.history.length?table(['Action','Staff','Date'],d.history.map(x=>[e(x.action),e(x.name),e(new Date(x.created*1000).toLocaleString())])):empty('No activity.')));
}
root.addEventListener('change',ev=>{if(ev.target.id==='desk-field'){const k=ev.target.value;root.querySelector('#desk-field-value').innerHTML=deskValue(deskState.fields[k],'value',deskState.profile[k])}});
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action^="desk-"]');if(!b)return;const action=b.dataset.action;
 if(action==='desk-whatsapp'){const n=root.querySelector('#desk-recipient').value.replace(/\D/g,''),message=root.querySelector('#desk-message').value;if(!/^\d{10,15}$/.test(n)){alert('Enter a valid international WhatsApp number.');return}if(confirm('Open WhatsApp draft for +'+n+'?'))window.open('https://wa.me/'+n+'?text='+encodeURIComponent(message),'_blank','noopener,noreferrer');return}
 if(action==='desk-open'&&!confirmWorkspaceLeave())return;
 if(action==='desk-back'&&!confirmWorkspaceLeave())return;
 run(async()=>{if(action==='desk-open'){deskId=b.dataset.id;view='application-case'}if(action==='desk-back')view=deskAdmin()?'application-desk':'dashboard';if(action==='desk-sync'){await api('application-desk/sync',{});msg='Previous completed Study Abroad handoffs synchronized.'}if(action==='desk-download'){const r=await api('application-desk/download',{id:deskId,doc:b.dataset.id});downloadB64(r.content,r.filename,r.mime)}});
});
root.addEventListener('submit',ev=>{const f=ev.target,k=f.dataset.form;if(!k?.startsWith('desk-'))return;ev.preventDefault();const form=new FormData(f),b=Object.fromEntries(form),action=k.slice(5),base={id:deskId,version:deskState.case.version};
 if(action==='save'&&b.status!=='in_progress'&&!confirm('Close this application file?'))return;
 run(async()=>{if(action==='upload'){const file=form.get('file');if(file.size>3*1024*1024)throw Error('Document must be 3 MB or smaller');const content=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)});await api('application-desk/upload',{...base,doc:b.doc,filename:file.name,content})}else if(action==='profile'){const key=b.key,fld=deskState.fields[key];await api('application-desk/profile',{...base,profileVersion:deskState.profileVersion,data:{[key]:fld.mode==='multi'?form.getAll('value'):b.value}})}else await api('application-desk/'+action,{...base,...b});workspaceDirty=false;msg='Application updated.';if(action==='save'&&b.status!=='in_progress')view=deskAdmin()?'application-desk':'dashboard'});
});

// Refresh only the queue, never a candidate form or active search.
setInterval(async()=>{
 const account=me?.id,active=()=>me?.id===account&&!loading&&((me?.job==='application'&&view==='dashboard')||(deskAdmin()&&view==='application-desk'))&&!root.querySelector('#search')?.value&&!root.querySelector('.sidebar nav.open');
 if(!account||!active()||document.hidden)return;
 try{const data=await api('application-desk/queue');if(active()&&JSON.stringify(data)!==deskQueueSignature)await deskQueue(data)}catch{}
},10000);
