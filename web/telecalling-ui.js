'use strict';
let callId=null,callData=null,callCatalog=null,callRows=[],workCounts={pending:0,new:0,closed:0},workAccount='',workRefreshing=false,workEpoch=0,workRefreshPending=false;
const queueChannel=typeof BroadcastChannel==='function'?new BroadcastChannel('mapid-queue-updates-v1'):null;
function notifyQueueChanged(){queueChannel?.postMessage({changed:true});}
if(queueChannel)queueChannel.onmessage=()=>{refreshWork();refreshAvailability()};
window.addEventListener('focus',()=>refreshWork());
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshWork()});
function acceptWorkCounts(counts){if(counts&&callerJob()){workAccount=me.id;workCounts=counts;paintWorkCounts()}}
function invalidateWorkRefresh(){workEpoch++}
function paintWorkCounts(){
 if(!callerJob())return;
 if(workAccount!==me.id){workAccount=me.id;workCounts={pending:0,new:0,closed:0}}
 if(me.job==='counsellor')paintShiftStatus();
 if(!loading)root.querySelector('form[data-form="call-level2"]')?.dispatchEvent(new Event('availabilitychange'));
 const phase=workCounts.phases?.[currentQueuePhase()]||workCounts;
 const mobileCount=Math.max(0,Number(workCounts.phases?.[isCallStaff()?'second':'counselling']?.new||0));
 const mobile=document.getElementById('mobile-queue-new');
 if(mobile){const value=String(mobileCount);if(mobile.textContent!==value)mobile.textContent=value;mobile.hidden=mobileCount===0;const button=mobile.closest('button');if(button){button.classList.toggle('has-new',mobileCount>0);button.setAttribute('aria-label',(isCallStaff()?'Open Second Call queue':'Open counselling queue')+' · '+value+' new leads')}}
 for(const [id,val] of [['work-new-dashboard',workCounts.phases?.[isCallStaff()?'first':'counselling']?.new||0],['work-new-second-queue',workCounts.phases?.second?.new||0],['work-pending-count',workCounts.pending],['work-new-count',workCounts.new],['queue-pending-total',phase.pending],['queue-new-total',phase.new],['queue-closed-total',phase.closed]]){const x=document.getElementById(id);if(x){x.textContent=String(val);if(id.startsWith('work-new-')){x.hidden=Number(val)<=0;x.title=val+' new / unopened entries'}}}
}
async function refreshWork(){
 if(!callerJob())return;
 if(loading||workRefreshing){workRefreshPending=true;return;}
 workRefreshPending=false;
 const account=me.id,epoch=workEpoch,queueView=view;workRefreshing=true;
 try{
  const inQueue=activeQueueView()&&!!document.getElementById('caller-table');
  const data=await api(inQueue?'telecalling/queue':'telecalling/counts');
  if(me?.id!==account||loading||epoch!==workEpoch||view!==queueView)return;
  workAccount=account;workCounts=inQueue?data.counts:data;paintWorkCounts();
  if(inQueue&&activeQueueView()&&document.getElementById('caller-table')){if(JSON.stringify(callRows)!==JSON.stringify(data.leads)){callRows=data.leads;callTable()}const state=document.getElementById('queue-refresh-state');if(state)state.textContent='Updated · '+new Date().toLocaleTimeString()}
 }catch(err){if(epoch!==workEpoch||view!==queueView)return;const x=document.getElementById('queue-refresh-state');if(x)x.textContent='Refresh failed; retry.'}finally{workRefreshing=false;if(workRefreshPending&&!loading)queueMicrotask(refreshWork)}
}
// Poll shared server on every logged-in tab, including background tabs.
setInterval(()=>{if(!document.hidden)refreshWork()},10000);

const callerJob=()=>['caller1','caller2','counsellor'].includes(me?.job);
const isCallStaff=()=>['caller1','caller2'].includes(me?.job);
const currentQueuePhase=()=>me?.job==='counsellor'?'counselling':view==='second-queue'?'second':'first';
const activeQueueView=()=>view==='dashboard'||view==='second-queue';
const jobLabel=()=>({caller1:'Call Centre Staff',caller2:'Call Centre Staff',counsellor:'Counsellor'}[me?.job]||'Call Centre');
const callEnabled=()=>callerJob()&&me.company.modules.includes('telecalling')&&me.company.modules.includes('leads');
const localDate=()=>new Date().toLocaleDateString('en-CA');
function firstCallerOptions(){
 const people=new Map();for(const x of callRows){const a=x.attribution?.firstCall;if(a)people.set(a.id,a.name)}
 const active=callCatalog?.targets||[];for(const a of active)if(['caller1','caller2'].includes(a.job))people.set(a.id,a.name);
 return [...people].sort((a,b)=>a[1].localeCompare(b[1]));
}
// Compact, readable category and staff badges. Staff names are supplied by the API.
function serviceBadges(services,emptyLabel='—'){
 const colors={'Study Abroad':'study','Overseas Jobs':'jobs','Kerala Homes / KHDC':'homes','HR & Recruitment':'hr','B2B / Partner Services':'partner','MAPID International':'international','Marketing / Business Services':'marketing'};
 return services?.length?'<span class="queue-tag-group">'+services.map(name=>'<span class="queue-tag service-tag service-'+(colors[name]||'other')+'">'+e(name)+'</span>').join('')+'</span>':'<span class="queue-unset">'+e(emptyLabel)+'</span>'
}
function staffBadge(person,emptyLabel='Not recorded'){
 if(!person?.name)return '<span class="queue-unset">'+e(emptyLabel)+'</span>';
 const key=String(person.id||person.name);let hash=0;for(const ch of key)hash=(Math.imul(hash,31)+ch.charCodeAt(0))>>>0;
 return '<span class="queue-tag staff-tag staff-tone-'+(hash%6)+'">'+e(person.name)+'</span>'
}
function callTable(){
 const target=document.querySelector('#caller-table');if(!target)return;
 const filter=document.querySelector('#queue-origin-filter');if(filter){const value=filter.value;filter.innerHTML='<option value="">All staff</option>'+opt(firstCallerOptions(),value);filter.value=[...filter.options].some(x=>x.value===value)?value:''}
 const query=document.querySelector('#call-search').value.toLowerCase(),mode=document.querySelector('#call-filter')?.value||'',sort=document.querySelector('#call-sort')?.value||'recent',today=new Date().toISOString().slice(0,10);
 const scope=document.querySelector('#work-scope')?.value||'active',serviceFilter=document.querySelector('#queue-service-filter')?.value||'',originFilter=document.querySelector('#queue-origin-filter')?.value||'';
 let rows=callRows.filter(l=>l.work.phase===currentQueuePhase()&&(!originFilter||l.attribution?.firstCall?.id===originFilter)&&(!serviceFilter||l.service?.services.includes(serviceFilter))&&(scope==='all'||(scope==='closed'?!l.work.active:l.work.active))&&(l.name+' '+l.phone+' '+l.source+' '+(l.service?.services||[]).join(' ')).toLowerCase().includes(query)&&(!mode||(mode==='new'?!l.last_call:mode==='due'?!!l.followup&&l.followup<=today:l.last_call?.outcome===mode)));
 rows.sort((a,b)=>(sort==='name'?a.name.localeCompare(b.name):sort==='followup'?(a.followup||'9999').localeCompare(b.followup||'9999'):b.created-a.created));
 if(currentQueuePhase()==='first'){target.innerHTML=rows.length?table(['Name','Phone / source','Interest','Service','First call by','Action'],rows.map(l=>[e(l.name)+(l.work.unread?' <span class="pill ready">New</span>':''),e(l.phone)+'<small class="doc-sub">'+e(l.source)+'</small>',e(l.service?.interest||'Not checked'),serviceBadges(l.service?.services),staffBadge(l.attribution?.firstCall),'<button class="primary" data-action="call-open" data-id="'+e(l.id)+'">Open</button>'])):empty('No enquiries.');return}
 target.innerHTML=rows.length?table(['Candidate','Phone / source','Service interest','First call by','Second call opened by','Call status','Follow-up','Action'],rows.map(l=>[e(l.name)+(l.work.unread?' <span class="pill ready">New</span>':'')+'<small class="doc-sub">'+e(l.id.slice(0,8).toUpperCase())+'</small>',e(l.phone)+'<small class="doc-sub">'+e(l.source)+'</small>',e(l.service?.interest||'Not checked')+serviceBadges(l.service?.services),staffBadge(l.attribution?.firstCall),staffBadge(l.attribution?.secondCallOpened,'Not opened')+(l.attribution?.secondCallOpened?'<small class="doc-sub">'+e(fmtDate(l.attribution.secondCallOpened.created))+'</small>':'')+(l.attribution?.secondCallSaved?'<small class="doc-sub">Saved by:</small>'+staffBadge(l.attribution.secondCallSaved):''),e(l.work.active?(l.last_call?.outcome||'New enquiry'):workOutcome(l.work.outcome))+'<small class="doc-sub">'+e(l.original_status||'Not updated')+'</small>',e(l.followup||'Not scheduled'),'<button class="primary" data-action="call-open" data-id="'+e(l.id)+'">'+(l.work.unread?'Open lead →':l.work.active?'Continue lead →':'View record →')+'</button>'])):empty('No matching leads.')
}
function shiftStatusMarkup(status){
 if(!status)return '<p class="muted">Checking work status…</p>';
 const state=status.shiftStatus,onLeave=status.leaveStatus==='leave',tone=onLeave?'leave':state==='working'?'working':state==='break'?'break':'idle';
 const label=onLeave?'On leave':state==='working'?'Available · Working':state==='break'?'On break':state==='ended'?'Work ended':'Not started';
 const action=(value,label)=>'<button type="button" class="shift-action shift-action-'+value+'" data-action="shift-action" data-shift-action="'+value+'"><span class="shift-action-icon" aria-hidden="true"></span><span>'+label+'</span></button>';
 const actions=onLeave?'':state==='working'?action('break','Take break')+action('end','End work'):state==='break'?action('resume','Resume work')+action('end','End work'):action('start','Start work');
 const description=onLeave?'Approved leave is managed by Admin.':state==='working'?'Receiving new enquiries.':state==='break'?'New enquiries paused until you resume.':'Start work to receive new enquiries.';
 const since=onLeave?status.updatedAt:status.shiftUpdatedAt;
 const time=since?new Date(since*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'';
 return '<div class="shift-summary" data-shift-tone="'+tone+'"><div class="shift-info"><span class="shift-state-icon" aria-hidden="true"><i></i></span><div class="shift-copy"><div class="shift-title">Work status</div><div class="shift-status-line" role="status" aria-live="polite"><span class="shift-state-badge"><i aria-hidden="true"></i>'+e(label)+'</span>'+(time?'<span class="shift-time">Since '+e(time)+'</span>':'')+'</div><div class="shift-description">'+e(description)+'</div></div></div>'+(actions?'<div class="shift-buttons">'+actions+'</div>':'')+'</div>';
}
function paintShiftStatus(){
 const el=document.getElementById('counsellor-shift');if(!el)return;
 const data=workCounts.myWorkStatus;const key=JSON.stringify(data||null);
 if(el.dataset.statusKey!==key){el.innerHTML=shiftStatusMarkup(data);el.dataset.statusKey=key}
}
root.addEventListener('click',ev=>{
 const b=ev.target.closest('[data-action="shift-action"]');if(!b||me?.job!=='counsellor'||loading)return;
 const action=b.dataset.shiftAction;
 if(action==='end'&&!window.confirm('End work? New lead assignments will pause until you start again.'))return;
 run(async()=>{await api('telecalling/work-status',{action});msg=({start:'Work started. You can receive new enquiries.',break:'Break started. New enquiry assignments paused.',resume:'Work resumed. You can receive new enquiries.',end:'Work ended. New enquiry assignments paused.'})[action]});
});
function workOutcome(outcome){return ({ready:'Ready for next department',cancelled:'Cancelled',not_interested:'Not interested'})[outcome]||'Pending'}
async function callQueue(){
 invalidateWorkRefresh();const d=await api('telecalling/queue');callRows=d.leads;callCatalog=await api('telecalling/catalog');workAccount=me.id;workCounts=d.counts;
 const phase=currentQueuePhase(),counts=d.counts.phases?.[phase]||d.counts;const title=phase==='first'?'Leads · First Call':phase==='second'?'Candidate & eligibility · Second Call':'My counselling queue';
 shell(h(title,'Welcome, '+me.name)+(me.job==='counsellor'?'<section class="card shift-card" id="counsellor-shift">'+shiftStatusMarkup(workCounts.myWorkStatus)+'</section>':'')+
 '<div class="metrics work-metrics"><div><small>Pending works</small><b id="queue-pending-total">'+counts.pending+'</b></div><div><small>New entries</small><b id="queue-new-total">'+counts.new+'</b></div><div><small>Closed records retained</small><b id="queue-closed-total">'+counts.closed+'</b></div></div>'+
 card(phase==='second'?'Shared Second Call queue':'My work queue',(phase==='second'?'<p class="muted">All interested leads are visible to every call centre staff member. First-call handler and last opener are recorded for tracking.</p>':'')+'<div class="call-filters"><input id="call-search" placeholder="Search name, phone or service"><select id="work-scope"><option value="active">Pending works</option><option value="closed">Closed records</option><option value="all">All records</option></select><button class="secondary" data-action="work-refresh">↻ Refresh</button>'+(phase!=='first'?'<select id="queue-service-filter" aria-label="Filter by service"><option value="">All services</option>'+opt([...new Set([...callCatalog.services,...callRows.flatMap(l=>l.service?.services||[])])].map(x=>[x,x]),'')+'</select>':'')+(phase!=='first'?'<select id="queue-origin-filter" aria-label="Filter first call handler"><option value="">All staff</option>'+opt(firstCallerOptions(),'')+'</select>':'')+(isCallStaff()?'<button class="primary" data-action="call-new">+ Create lead</button>':'')+'</div><small id="queue-refresh-state" class="muted">Updates automatically across staff accounts.</small><div id="caller-table"></div>'));callTable()
}
function reviewPanel(d){
 const r=d.review;if(!r){const a=d.completedReview;if(!a)return '';return card('Level 2 verification received','<p><strong>'+e(a.reviewer)+'</strong> · '+e(fmtDate(a.at))+'</p><p>'+e(a.notes)+'</p><p class="muted">'+(a.profileChanged?'Profile was updated after this verification; recheck eligibility.':'Saved training eligibility snapshot')+'</p>'+table(['Programme','Outcome'],a.results.map(x=>[e(x.programme),e(x.status)]))+(a.changes.length?'<h3>Verified corrections</h3>'+table(['Field','Before','After'],a.changes.map(x=>[e(x.label),e(Array.isArray(x.before)?x.before.join(', '):x.before),e(Array.isArray(x.after)?x.after.join(', '):x.after)])):'')+'<p class="muted">Training results only.</p>')}
 const show=v=>e(v==null?'Not provided':Array.isArray(v)?v.join(', '):v);
 return card('Counsellor · Detailed validation & eligibility',
 '<div class="review-summary"><span class="pill '+(r.baseline?'ready':'planned')+'">'+(r.baseline?'First-call snapshot available':'No first-call snapshot · manual cross-check required')+'</span><span class="pill '+(r.missing.length?'planned':'ready')+'">'+r.missing.length+' minimum eligibility inputs pending</span><span class="pill '+(r.verified?'ready':'planned')+'">'+(r.verified?'Verified · eligibility tested':r.partial?'Provisional review saved':'Verification pending')+'</span></div>'+
 '<p>Only inputs used by the configured eligibility rules are needed for a full check. Other profile details are optional. Confirm the inputs you actually checked.</p>'+
 (r.changes.length?'<h3>Mismatch / correction review</h3>'+table(['Field','First call value','Current value','Status'],r.changes.map(x=>[e(x.label),show(x.before),show(x.after),'<span class="review-old">'+e(x.kind)+'</span>'])):'<p class="muted">'+(r.baseline?'No differences against the saved first-call snapshot.':'Earlier snapshot is not available; confirm all details manually.')+'</p>')+
 (r.added.length?'<details><summary>'+r.added.length+' new fields completed after first call</summary>'+table(['Field','New value'],r.added.map(x=>[e(x.label),show(x.after)]))+'</details>':'')+
 (r.missing.length?'<details open class="review-missing"><summary>Minimum eligibility information missing ('+r.missing.length+')</summary><ul>'+r.missing.map(x=>'<li><button type="button" class="profile-error-link" data-action="eligibility-fix" data-key="'+e(x.key)+'">'+e(x.label)+' · missing →</button></li>').join('')+'</ul></details>':'')+
 (r.unchecked?.length?'<details class="review-missing"><summary>Minimum input confirmations pending ('+r.unchecked.length+')</summary><ul>'+r.unchecked.map(x=>'<li><button type="button" class="profile-error-link" data-action="eligibility-fix" data-key="'+e(x.key)+'">'+e(x.label)+' · confirm →</button></li>').join('')+'</ul></details>':'')+
 (r.profileMissing?.length?'<details><summary>Other profile information pending ('+r.profileMissing.filter(x=>!r.required.includes(x.key)).length+')</summary><ul>'+r.profileMissing.filter(x=>!r.required.includes(x.key)).map(x=>'<li>'+e(x.label)+'</li>').join('')+'</ul></details>':'')+
 '<div class="doc-actions"><button class="secondary" data-action="intake-edit" data-id="'+e(d.lead.id)+'">Edit available information</button></div>'+
 (r.partial?'<h3>Available-information eligibility results</h3><p class="muted">Provisional training results only. Unverified values and missing information may change the result. These rules are not official admission criteria for the selected destination.</p>'+table(['Country','Programme','Outcome','Checks'],r.results.map(x=>[e(x.country),e(x.programme),e(x.status),(x.checks?.length?'<details><summary>View '+x.checks.length+' checks</summary>'+x.checks.map(c=>'<p>'+e(c.label)+': <b>'+e(c.status)+'</b> · actual: '+e(c.actual??'Not provided')+' · criterion: '+e(c.required??'Not configured')+'</p>').join('')+'</details>':'—')])):'')+
 (r.verified?'<h3>Saved training eligibility results</h3>'+table(['Country','Programme','Outcome'],r.results.map(x=>[e(x.country),e(x.programme),e(x.status)]))+'<p class="muted">Training rules only. Review detail: '+e(r.notes)+'</p>':'<form data-form="call-verify" class="review-form"><label class="check"><input type="checkbox" name="confirmed" required> I reviewed the available information. Missing or unverified details will remain pending.</label><label>Verification notes (optional for partial review)<textarea name="notes" maxlength="1000" placeholder="Describe confirmations or pending information"></textarea></label><div class="doc-actions"><button type="submit" value="auto" class="primary">Check available eligibility & continue →</button><button type="submit" value="full" class="secondary">Full verification & eligibility test</button></div><p class="muted">Unavailable minimum inputs can remain pending. Optional profile details do not block the full eligibility check; provisional checks and handoff remain available.</p></form>'))
}
function scriptInput(f,p){const k=f.canonical_key,v=p[k]||'';return '<label>'+e(f.heading)+(f.mode==='select'?'<select name="'+e(k)+'"><option value="">Not provided</option>'+opt(f.options.map(x=>[x,x]),v)+'</select>':'<input name="'+e(k)+'" maxlength="2000" value="'+e(v)+'">')+'</label>'}
async function callDetail(){
 if(!callId){view='dashboard';return callQueue()}
 callData=await api('telecalling/detail',{id:callId});callCatalog=await api('telecalling/catalog');const d=callData,p=d.profile,l=d.lead;if(callerJob())acceptWorkCounts(d.counts||await api('telecalling/counts'));if(me.role==='admin'){await adminCallRecord(d);return}if(me.job==='counsellor'&&!d.work.active){shell(h(l.name,'Counselling completed')+callAttributionCard(d)+card('Final outcome','<b>'+e(workOutcome(d.work.outcome))+(d.completedReview?.results?.some(x=>x.partial)?' · Details pending':'')+'</b><p>Record retained for history.</p>')+requirementsCard(d)+confirmationPanel(d)+card('Call history',d.history.length?table(['Time','Handled by','Outcome','Remarks'],d.history.map(x=>[e(fmtDate(x.created)),e(x.actor),e(x.outcome),e(x.note)])):empty('No activity.')));return}if(me.job!=='counsellor'||(d.service.services.length>0&&!d.service.services.some(x=>x==='Study Abroad'||x==='Overseas Jobs'))){return compactDetail(d)} const profileCatalog=await api('intake/catalog');
 shell(h('Call workspace','Candidate details, scripted questions and call history.')+callAttributionCard(d)+
 '<div class="candidate-head"><div><button class="secondary" data-action="call-back">← My call queue</button><h2>'+e(l.name)+'</h2><span>'+e(l.id.slice(0,8).toUpperCase())+' · '+e(l.phone)+'</span></div><div class="doc-actions"><button class="secondary" data-action="intake-edit" data-id="'+e(l.id)+'">Open complete lead form</button><button class="primary" data-action="open-profile" data-id="'+e(l.id)+'">Eligibility test →</button></div></div>'+
 card('Assigned services',e(d.service.services.join(', ')||'Not checked')+' · '+e(d.service.interest))+requirementsCard(d)+card('Complete candidate profile · all 10 sections','<div class="saved-section-tracker"><p class="muted">Saved profile · open any section to edit.</p>'+trackerMarkup()+leadSectionLinks(l.id)+'</div>') +
 '<div class="application-grid"><div>'+card('Record call & script answers','<form data-form="call-record"><div class="profile-grid"><label>Direction<select name="direction"><option>Incoming</option><option>Outgoing</option></select></label><label>Call connection result<select required name="outcome"><option value="">Select outcome</option>'+opt(callCatalog.outcomes.map(x=>[x,x]),p['e.callResult']||'')+'</select></label><label>Original present status<select name="status">'+opt(callCatalog.statuses.map(x=>[x,x]),p['c.status']||callCatalog.statuses[0])+'</select></label><label>Next follow-up date<input name="followup" type="date" value="'+e(p['c.follow']||'')+'"></label>'+callCatalog.questions.map(f=>scriptInput(f,p)).join('')+'</div><label>Call remarks<input name="note" required maxlength="1000" placeholder="Record the conversation outcome"></label><button class="primary">Save call record</button></form>')+'</div><div>'+card(me.job==='caller2'?'Assign counsellor':'Next department','<p>Transfer this same candidate ID. The receiving staff member sees the complete saved profile and call history.</p>'+(me.job==='counsellor'?'<p class="muted">Check available eligibility below, then submit the counselling outcome to proceed. Missing information does not block application handoff.</p>':d.review&&!d.review.verified?'<p class="review-old">Complete cross-check below to enable assignment.</p>':'')+(callCatalog.targets.length?'<form data-form="call-handoff"><label>Assign to<select name="target" required>'+callCatalog.targets.map(x=>'<option value="'+e(x.id)+'">'+e(x.name)+'</option>').join('')+'</select></label><label>Handoff reason<input name="reason" required maxlength="300"></label><button class="primary" '+(d.review&&!d.review.verified?'disabled':'')+'>'+(me.job==='caller2'?'Assign to counsellor':'Transfer to Level 2')+'</button></form>':'<p class="muted">Study Abroad cases go to Application Processing when counselling is submitted.</p>'))+'</div></div>'+
 reviewPanel(d)+confirmationPanel(d)+completionPanel(d)+card('Call history',d.history.length?table(['Time','Handled by','Direction','Outcome','Follow-up','Remarks'],d.history.map(x=>[e(fmtDate(x.created)),e(x.actor),e(x.direction),e(x.outcome),e(x.followup||'—'),e(x.note)])):empty('No calls recorded yet.')))
 savedTrackers(l,p,profileCatalog,d.review);
}
root.addEventListener('input',ev=>{if(ev.target.id==='call-search')callTable()});
root.addEventListener('change',ev=>{if(['call-filter','call-sort','work-scope','queue-service-filter','queue-origin-filter'].includes(ev.target.id))callTable()});
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action]');if(!b)return;if(b.dataset.action==='eligibility-fix'){const items=reviewIssues(callData.review);const key=b.dataset.key;items.sort((a,b)=>Number(b.key===key)-Number(a.key===key));run(async()=>openProfileIssues(callData.lead.id,items));return}if(b.dataset.action==='work-refresh'){refreshWork();return}if(b.dataset.action==='call-new')run(async()=>{callId=null;callData=null;view='call-intake'});if(b.dataset.action==='call-edit')run(async()=>{callId=b.dataset.id;view='call-intake'});if(b.dataset.action==='call-open'&&confirmWorkspaceLeave())run(async()=>{const id=b.dataset.id;if(isCallStaff()&&view==='second-queue'){try{const result=await api('telecalling/opened',{id});acceptWorkCounts(result.counts)}catch(err){if(err.status===404||err.status===409){msg='This lead is no longer available in your queue. The list has been refreshed.';return}throw err}}callId=id;view='call-detail'});if(b.dataset.action==='call-back'&&confirmWorkspaceLeave())run(async()=>{view=isCallStaff()&&callData?.work.phase==='second'?'second-queue':'dashboard';callId=null})});
root.addEventListener('submit',ev=>{const kind=ev.target.dataset.form;if(!kind?.startsWith('call-'))return;ev.preventDefault();if(['call-intake','call-level2'].includes(kind)&&!validateCallForm(ev.target,ev.submitter))return;const fd0=new FormData(ev.target),d=Object.fromEntries(fd0),send=ev.submitter?.value==='send',selfHandle=ev.submitter?.value!=='auto',reviewMode=['partial','auto'].includes(ev.submitter?.value)?ev.submitter.value:'full';
 if(kind==='call-verify'&&reviewMode==='full'&&me.job==='counsellor'){
  const issues=reviewIssues(callData.review);if(issues.length){run(async()=>openProfileIssues(callData.lead.id,issues));return}
 }
 if(kind==='call-export'){downloadAdminExport(ev.target,d);return}
 if(kind==='call-complete'){if(!window.confirm(d.outcome==='cancelled'?'Close this counselling work as cancelled?':'Submit this work to the next department?'))return;run(async()=>{await api('telecalling/complete',{id:callId,version:callData.lead.version,profileVersion:callData.profileVersion,outcome:d.outcome,note:d.note});callId=null;view='dashboard';msg='Counselling outcome saved. Pending workload updated.'});return}
 if(kind==='call-reassign'){run(async()=>{await api('telecalling/reassign',{id:callId,version:callData.lead.version,target:d.target,reason:d.reason});msg='Work reassigned.'});return}
 if(kind==='call-level2'){
  const requirements={};for(const service of fd0.getAll('services')){const input=ev.target.elements.namedItem('requirement:'+service);if(input)requirements[service]=input.value} const basic={};for(const f of callCatalog.basicFields){const x=ev.target.elements.namedItem('basic:'+f.canonical_key);if(x&&!x.disabled)basic[f.canonical_key]=x.multiple?[...x.selectedOptions].map(o=>o.value):x.value}
  run(async()=>{const result=await api('telecalling/intake',{id:callId,leadVersion:callData.lead.version,profileVersion:callData.profileVersion,name:d.name,phone:d.phone,source:d.source,interest:d.interest,services:fd0.getAll('services'),basic,requirements,remarks:d.remarks,send});acceptWorkCounts(result.counts);if(result.sent||result.closed){callId=null;callData=null;view='second-queue';msg=result.sent?assignmentMessage(result,d.name,'Counsellor'):'Not interested · enquiry closed.'}else{view='call-detail';msg=result.waiting?'Saved. No counsellor is currently working. Send later.':'Details saved. Lead remains pending until sent to a counsellor.'}});return
 }
 run(async()=>{if(kind==='call-intake'){const result=await api('telecalling/intake',{...d,send:isCallStaff(),selfHandle,services:fd0.getAll('services'),...(callId?{id:callId,leadVersion:callData.lead.version,profileVersion:callData.profileVersion}:{})});acceptWorkCounts(result.counts);if(result.sent){callId=null;callData=null;view='second-queue';msg=assignmentMessage(result,d.name,'Second Call')}else{callId=result.id;view=callerJob()||!callData||callData.lead.owner===me.id?'call-detail':'service-register';msg=result.waiting?'Lead saved. No active Level 2 caller is available.':'Service enquiry saved.'}}if(kind==='call-record'){const answers={};for(const f of callCatalog.questions)if(f.canonical_key in d)answers[f.canonical_key]=d[f.canonical_key]||'';await api('telecalling/record',{id:callId,profileVersion:callData.profileVersion,direction:d.direction,outcome:d.outcome,status:d.status,followup:d.followup,note:d.note,answers});msg='Call saved and candidate profile updated.'}if(kind==='call-verify'){const result=await api('telecalling/verify',{id:callId,version:callData.lead.version,profileVersion:callData.profileVersion,confirmed:d.confirmed==='on',notes:d.notes||(reviewMode!=='full'?'Reviewed available details; follow-up if pending':'Reviewed and confirmed available profile details'),mode:reviewMode});msg=me.job==='caller2'?'Minimum details confirmed. Assign the counsellor.':result.partial?'Provisional training eligibility saved. Review the results, share available details, or proceed with information pending.':'Detailed validation and training eligibility saved.'}if(kind==='call-send-level2'){const result=await api('telecalling/handoff',{id:callId,version:callData.lead.version,...(isCallStaff()&&selfHandle?{target:me.id,reason:'Handling my own second call'}:{})});const name=callData.lead.name;callId=null;view=callerJob()?'second-queue':'service-register';msg=assignmentMessage(result,name,'Second Call')}if(kind==='call-handoff'){await api('telecalling/handoff',{id:callId,version:callData.lead.version,target:d.target,reason:d.reason});callId=null;view='dashboard';msg='Lead transferred successfully.'}})});

function callSourceField(lead){
 const common=['Direct Call','WhatsApp Call','Direct WhatsApp','Instagram – Chat','Facebook – Messenger','MAPID Website Enquiry','Direct Walk-in – Office','Referral – Friends / Family','Source Unknown – To Verify','Others'];
 const all=[...new Set([...(callCatalog?.sources||[]),...(lead?.source?[lead.source]:[])])];
 const preferred=common.filter(x=>all.includes(x)),rest=all.filter(x=>!preferred.includes(x));
 const label=x=>x==='Direct WhatsApp'?'WhatsApp message / chat':x==='Instagram – Chat'?'Instagram enquiry / chat':x==='Direct Call'?'Direct phone call':x;
 const options=xs=>opt(xs.map(x=>[x,label(x)]),lead?.source||'');
 return '<label>Enquiry source *<select required name="source"><option value="">Select enquiry source</option><optgroup label="Common sources">'+options(preferred)+'</optgroup><optgroup label="Other sources">'+options(rest)+'</optgroup></select></label>'
}
async function compactIntake(){
 callCatalog=await api('telecalling/catalog');callData=callId?await api('telecalling/detail',{id:callId}):null;
 const l=callData?.lead||{},p=callData?.profile||{},svc=callData?.service||{interest:'Not checked',services:[]};
 if(isCallStaff()&&callData?.work.phase==='second'){level2Form(callData);return}
 if(isCallStaff()||me.role==='admin'){
  const interested=svc.interest==='Interested',selected=['Interested','Not interested'].includes(svc.interest)?svc.interest:'';
  shell(h(callId?'Edit enquiry':'New enquiry','First call')+(callData?callAttributionCard(callData):card('Call handler','<strong>'+e(me.name)+'</strong><small class="doc-sub">Recorded automatically when saved</small>'))+card('Customer details','<form data-form="call-intake" novalidate class="firstcall-form"><div class="profile-grid"><label>Full name *<input required name="name" maxlength="100" value="'+e(l.name||'')+'"></label><label>Mobile number *<input required name="phone" type="tel" maxlength="40" value="'+e(l.phone||'')+'"></label>'+callSourceField(l)+'</div><label>Is the customer interested? *<select name="interest" required><option value="">Select interest</option>'+opt([['Interested','Interested'],['Not interested','Not interested']],selected)+'</select></label><div id="firstcall-services" '+(interested?'':'hidden')+'><h3>Interested services *</h3><div class="service-options">'+serviceChoices(svc).map(x=>'<label class="check"><input type="checkbox" name="services" value="'+e(x)+'" '+(svc.services.includes(x)?'checked':'')+' '+(interested?'':'disabled')+'>'+e(x)+'</label>').join('')+'</div></div><button class="primary" type="submit" value="self">'+(isCallStaff()?'Save & open Candidate & eligibility':'Save enquiry')+'</button>'+(isCallStaff()?'<p class="muted">Interested leads go directly to the shared Second Call queue, visible to all call centre staff.</p>':'')+'</form>'));
  const form=root.querySelector('.firstcall-form'),section=form.querySelector('#firstcall-services');form.elements.interest.addEventListener('change',()=>{const on=form.elements.interest.value==='Interested';section.hidden=!on;section.querySelectorAll('input').forEach(x=>{x.disabled=!on})});
  return;
 }
 const sources=[...callCatalog.sources];if(l.source&&!sources.includes(l.source))sources.push(l.source);
 shell(h(callId?'Confirm / correct enquiry':'New service enquiry','Capture the minimum details. Detailed validation belongs to the counsellor.')+card('Contact & service interest','<form data-form="call-intake" novalidate><div class="profile-grid"><label>Full name *<input required name="name" value="'+e(l.name||'')+'"></label><label>Mobile number *<input required name="phone" type="tel" value="'+e(l.phone||'')+'"></label><label>Lead source *<select required name="source"><option value="">Choose source</option>'+opt(sources.map(x=>[x,x]),l.source||'')+'</select></label><label>WhatsApp (optional)<input name="whatsapp" type="tel" value="'+e(p['p.whatsapp']||'')+'"></label></div><h3>Which services are you interested in?</h3><div class="service-options">'+serviceChoices(svc).map(x=>'<label class="check"><input type="checkbox" name="services" value="'+e(x)+'" '+(svc.services.includes(x)?'checked':'')+'>'+e(x)+'</label>').join('')+'</div><div class="profile-grid"><label>Interest status *<select required name="interest">'+opt(callCatalog.interests.map(x=>[x,x]),svc.interest)+'</select></label><label>Follow-up (optional)<input name="followup" type="date" value="'+e(p['c.follow']||'')+'"></label></div><label>Notes (optional)<textarea name="remarks" maxlength="1000">'+e(p['e.remarks']||'')+'</textarea></label><button class="primary">Save enquiry →</button></form>'));
}
function compactDetail(d){
 const l=d.lead,p=d.profile,svc=d.service,r=d.review,level2=isCallStaff()&&d.work.phase==='second',counsellor=me.job==='counsellor',interested=svc.interest==='Interested'&&svc.services.length;
 if(level2){level2Form(d);return}
 if(isCallStaff()||me.role==='admin'){
  const eligible=callCatalog.targets.some(x=>['caller1','caller2'].includes(x.job));
  shell(h('First call enquiry','')+callAttributionCard(d)+card('Customer details','<div class="firstcall-summary"><div><small>Full name</small><strong>'+e(l.name)+'</strong></div><div><small>Mobile number</small><strong>'+e(l.phone)+'</strong></div><div><small>Enquiry source</small><strong>'+e(l.source)+'</strong></div><div><small>Interest</small><strong>'+e(svc.interest)+'</strong></div><div><small>Interested services</small><strong>'+e(svc.services.join(', ')||'—')+'</strong></div></div><div class="doc-actions"><button class="secondary" data-action="call-edit" data-id="'+e(l.id)+'">Edit enquiry</button>'+(interested&&(isCallStaff()||l.owner===me.id)?'<form data-form="call-send-level2"><button class="primary" type="submit" value="self" '+(eligible?'':'disabled')+'>Send to shared Second Call queue →</button></form>':'<button class="secondary" data-action="home">Back to Home</button>')+'</div>'+(interested&&!eligible?'<p class="muted">No active Level 2 caller. Ask the administrator to add an account.</p>':'')));return;
 }
 const cross=level2?card('Level 2 · Confirm minimum details','<p>Confirm name, mobile number, source and selected service interest with the customer. Correct any mismatch above. Academic details are collected by the counsellor.</p>'+(r.changes.length?table(['Field','First call','Current value'],r.changes.map(x=>[e(x.label),e(x.before),e(x.after)])):'')+(r.verified?'<span class="pill ready">Minimum details verified</span>':'<form data-form="call-verify"><label class="check"><input type="checkbox" name="confirmed" required> I have cross-checked the minimum details and service interest.</label><label>Verification notes<textarea name="notes" required maxlength="1000"></textarea></label><button class="primary" '+(!interested?'disabled':'')+'>Confirm minimum details</button></form>')):'';
 const handoff=counsellor?'':card(level2?'Assign counsellor':'Transfer to Level 2','<p>Keep the same candidate ID and all call history.</p>'+(!interested?'<p class="muted">Only interested enquiries may transfer.</p>':'')+(callCatalog.targets.length?'<form data-form="call-handoff"><label>Assign to<select required name="target">'+callCatalog.targets.map(x=>'<option value="'+e(x.id)+'">'+e(x.name)+'</option>').join('')+'</select></label><label>Handoff note<input required name="reason" maxlength="300"></label><button class="primary" '+(!interested||level2&&!r.verified?'disabled':'')+'>'+(level2?'Assign counsellor':'Transfer to Level 2')+'</button></form>':'<p>No active receiving staff account. Ask the admin to add one.</p>'));
 shell(h(counsellor?'Service counselling':level2?'Level 2 verification':'First call · Service interest','')+callAttributionCard(d)+card(l.name,'<div class="candidate-head"><div><b>'+e(l.phone)+'</b><p>'+e(l.source)+' · '+e(l.id.slice(0,8).toUpperCase())+'</p><p>'+e(svc.services.join(', ')||'No service selected')+' · '+e(svc.interest)+'</p></div><button class="secondary" data-action="call-edit" data-id="'+e(l.id)+'">Edit enquiry</button></div>')+
 (counsellor?requirementsCard(d):'')+(counsellor?card('Counselling notes','<p>Review the enquiry and record service-specific requirements. Study Abroad and Overseas Jobs use the full candidate validation workflow.</p>'):'')+
 card('Record call','<form data-form="call-record"><div class="profile-grid"><label>Direction<select name="direction"><option>Incoming</option><option>Outgoing</option></select></label><label>Call result<select required name="outcome"><option value="">Select outcome</option>'+opt(callCatalog.outcomes.map(x=>[x,x]),p['e.callResult']||'')+'</select></label><label>Next follow-up<input type="date" name="followup" value="'+e(p['c.follow']||'')+'"></label></div><input type="hidden" name="status" value="'+e(p['c.status']||callCatalog.statuses[0])+'"><label>Call notes<textarea required name="note" maxlength="1000"></textarea></label><button class="primary">Save call</button></form>')+cross+handoff+(counsellor?completionPanel(d):'')+card('Call history',d.history.length?table(['Time','Handled by','Outcome','Remarks'],d.history.map(x=>[e(fmtDate(x.created)),e(x.actor),e(x.outcome),e(x.note)])):empty('No calls recorded yet.')));
}

async function serviceRegister(){
 const d=await api('telecalling/queue');callCatalog=await api('telecalling/catalog');
 shell(h('Service enquiries','All enquiries within MAPID, grouped by selected service.')+adminExportPanel()+card('Service register','<div class="call-filters"><input id="service-search" placeholder="Search name, phone, service"><select id="service-filter"><option value="">All services</option>'+opt((callCatalog.allServices||callCatalog.services).map(x=>[x,x]),'')+'</select><button class="primary" data-action="call-new">+ New enquiry</button></div><div id="service-rows"></div>'));
 const update=()=>{const term=document.querySelector('#service-search').value.toLowerCase(),service=document.querySelector('#service-filter').value;const rows=d.leads.filter(l=>(!service||l.service.services.includes(service))&&(l.name+' '+l.phone+' '+l.source+' '+l.service.services.join(' ')).toLowerCase().includes(term));document.querySelector('#service-rows').innerHTML=rows.length?table(['Candidate','Service','Interest','Assigned staff','Stage / outcome','Action'],rows.map(l=>[e(l.name)+'<small class="doc-sub">'+e(l.phone)+'</small><small class="doc-sub">'+e(l.source)+'</small>',serviceBadges(l.service.services,'Not selected'),e(l.service.interest),staffBadge({id:l.owner,name:l.owner_name}),e(l.stage)+(l.work.active?'':'<small class="doc-sub">'+e(workOutcome(l.work.outcome))+'</small>'),'<button class="secondary" data-action="call-open" data-id="'+e(l.id)+'">Review</button>'])):empty('No matching enquiries.')};document.querySelector('#service-search').addEventListener('input',update);document.querySelector('#service-filter').addEventListener('change',update);update();
}

function level2Field(f,p,i){
 const k=f.canonical_key,years=['p.gap','p.workYears'].includes(k),raw=p[k]??'',v=years&&raw!==''&&Number.isFinite(Number(raw))?String(Number(raw)):raw,n='basic:'+k,id='level2-basic-'+i,label=e(f.heading);
 let control;
 if(f.mode==='multi')control=multiPicker(f.options,v,n,id,label);
 else if(f.mode==='select')control='<select name="'+e(n)+'"><option value="">Not provided</option>'+opt(f.options.map(x=>[x,x]),v)+'</select>';
 else{const type=years||f.mode==='number'?'number':f.mode==='date'?'date':f.mode==='email'?'email':'text';control='<input type="'+type+'" name="'+e(n)+'" value="'+e(v)+'" placeholder="Not provided" '+(years?'min="0" max="100" step="any" inputmode="decimal"':f.mode==='number'?'min="0" max="1000000000" step="any"':'maxlength="2000"')+'>'}
 return '<label>'+label+control+'</label>'
}
function level2Form(d){
 const l=d.lead,p=d.profile,svc=d.service,receivers=()=>workCounts.availableCounsellors??callCatalog.targets.filter(x=>x.job==='counsellor').length;
 const study=svc.services.some(x=>['Study Abroad','Overseas Jobs'].includes(x)),contact=['p.whatsapp','c.email','p.dob','p.residence'],fields=callCatalog.basicFields||[];
 const changes=(d.review?.changes||[]).filter(x=>['c.name','c.phone','c.source','service.services','service.interest',...fields.map(f=>f.canonical_key)].includes(x.key));
 shell(h('Second Call · Service verification','Confirm the service interest and record available requirements. The counsellor completes detailed validation.')+callAttributionCard(d)+card('Customer details','<form data-form="call-level2" novalidate><div class="profile-grid"><label>Full name *<input required name="name" maxlength="100" value="'+e(l.name)+'"></label><label>Mobile number *<input required name="phone" type="tel" maxlength="40" value="'+e(l.phone)+'"></label>'+callSourceField(l)+'</div><label>Interest status *<select required name="interest">'+opt(callCatalog.interests.map(x=>[x,x]),svc.interest)+'</select></label><h3>Interested services</h3><div class="service-options">'+serviceChoices(svc).map(x=>'<label class="check"><input type="checkbox" name="services" value="'+e(x)+'" '+(svc.services.includes(x)?'checked':'')+'>'+e(x)+'</label>').join('')+'</div><h3>Service requirements (optional)</h3><div id="service-requirements">'+serviceChoices(svc).map(service=>'<label data-requirement-service="'+e(service)+'" '+(svc.services.includes(service)?'':'hidden')+'>'+e(service)+'<textarea name="requirement:'+e(service)+'" maxlength="2000" placeholder="'+e(requirementHint(service))+'">'+e(d.requirements?.[service]||'')+'</textarea></label>').join('')+'</div><h3>Basic information (optional)</h3><div class="profile-grid">'+fields.filter(f=>contact.includes(f.canonical_key)).map((f,i)=>level2Field(f,p,i)).join('')+'</div>'+('<details id="level2-academic" class="field-section" '+(study?'open':'hidden')+'><summary>Education & work (optional)</summary><p class="muted">Only record the qualification status, if known. Marks, university, course and other details are completed by the counsellor.</p><div class="profile-grid">'+fields.filter(f=>!contact.includes(f.canonical_key)).map((f,i)=>level2Field(f,p,i+20)).join('')+'</div></details>')+'<label>Notes (optional)<textarea name="remarks" maxlength="1000">'+e(p['e.remarks']||'')+'</textarea></label><div class="doc-actions"><button class="secondary" type="submit" value="save">Save details</button><button class="primary" type="submit" value="send" '+(!receivers()?'disabled':'')+'>Confirm interest & send to counsellor →</button></div>'+'<p class="muted" id="level2-availability-message"></p>'+'</form>')+(changes.length?card('Updated since first call',table(['Field','First call','Current value'],changes.map(x=>[e(x.label),e(x.before),e(x.after)]))):'')+card('Call history',d.history.length?table(['Time','Handled by','Outcome','Remarks'],d.history.map(x=>[e(fmtDate(x.created)),e(x.actor),e(x.outcome),e(x.note)])) :empty('No saved activity.')));
 const form=root.querySelector('form[data-form="call-level2"]');
 const sync=()=>{const selected=[...form.querySelectorAll('input[name="services"]:checked')].map(x=>x.value);form.querySelector('button[value="send"]').disabled=!receivers()||form.elements.interest.value!=='Interested'||!selected.length;form.querySelector('#level2-availability-message').textContent=receivers()?receivers()+' counsellor(s) available. Incomplete details are allowed.':'No counsellor available right now. Save details and send later.';form.querySelectorAll('[data-requirement-service]').forEach(x=>{x.hidden=!selected.includes(x.dataset.requirementService);x.querySelector('textarea').disabled=x.hidden});const academic=form.querySelector('#level2-academic');academic.hidden=!selected.some(x=>['Study Abroad','Overseas Jobs'].includes(x));academic.querySelectorAll('input,select,textarea').forEach(x=>x.disabled=academic.hidden)};
 form.addEventListener('change',ev=>{if(ev.target.name==='services'||ev.target.name==='interest')sync()});form.addEventListener('availabilitychange',sync);sync();
}

function completionPanel(d){
 if(me.job!=='counsellor'||!d.work.active)return '';
 return card('Submit counselling outcome','<form data-form="call-complete"><label>Outcome<select name="outcome" required><option value="">Choose outcome</option><option value="ready" '+((d.service.services.some(x=>['Study Abroad','Overseas Jobs'].includes(x))||!d.service.services.length)&&!d.review?.verified&&!d.review?.partial?'disabled':'')+'>'+(d.review?.partial?'Proceed · details pending':'Proceed · ready for next department')+'</option><option value="cancelled">Cancelled · not proceeding</option></select></label><label>Notes (optional)<textarea name="note" maxlength="1000"></textarea></label><p class="muted">Submission closes this assignment and frees one work slot. Study Abroad records are handed to the application queue, including pending details. This does not approve admission.</p><button class="primary">Submit & close work</button></form>')
}

async function adminCallRecord(d){
 const l=d.lead,w=d.work,svc=d.service,team=(await api('team')).members;
 const owner=team.find(u=>u.id===l.owner),targets=callCatalog.targets.filter(x=>x.id!==l.owner&&(w.phase==='counselling'?x.job==='counsellor':['caller1','caller2'].includes(x.job)));
 const academic=svc.services.some(x=>x==='Study Abroad'||x==='Overseas Jobs')||!svc.services.length;
 shell(h(l.name,'Admin · enquiry oversight')+'<button class="secondary" data-action="nav" data-id="service-register">← Service register</button>'+callAttributionCard(d)+card('Enquiry overview','<div class="firstcall-summary"><div><small>Candidate ID</small><strong>'+e(l.id.slice(0,8).toUpperCase())+'</strong></div><div><small>Mobile</small><strong>'+e(l.phone)+'</strong></div><div><small>Enquiry source</small><strong>'+e(l.source)+'</strong></div><div><small>Interest</small><strong>'+e(svc.interest)+'</strong></div><div><small>Services</small><strong>'+e(svc.services.join(', ')||'—')+'</strong></div><div><small>Assigned staff</small><strong>'+e(owner?.name||'Unassigned')+'</strong></div><div><small>Work stage</small><strong>'+e(w.phase)+' · '+e(w.active?'Pending':workOutcome(w.outcome))+'</strong></div></div><div class="doc-actions"><button class="secondary" data-action="call-edit" data-id="'+e(l.id)+'">Edit enquiry</button>'+(academic&&me.company.modules.includes('eligibility')?'<button class="secondary" data-action="intake-edit" data-id="'+e(l.id)+'">Complete lead form</button><button class="secondary" data-action="open-profile" data-id="'+e(l.id)+'">Candidate & eligibility</button>':'')+'</div>')+
 (w.active&&w.phase==='first'&&l.owner===me.id&&svc.interest==='Interested'?card('Send to second call','<form data-form="call-send-level2"><button class="primary">Auto-assign to Level 2</button></form>'):'')+
 (w.active?card('Reassign work',targets.length?'<form data-form="call-reassign" class="formgrid"><label>Assign to<select name="target" required>'+opt(targets.map(x=>[x.id,x.name]),'')+'</select></label><label>Reason<input name="reason" required maxlength="300"></label>'+button('Reassign work')+'</form>':empty('No other active staff in this department.')):'')+
 requirementsCard(d)+adminVerificationPanel(d)+confirmationPanel(d)+card('Call and handoff history',d.history.length?table(['Time','Handled by','Direction','Outcome','Remarks'],d.history.map(x=>[e(fmtDate(x.created)),e(x.actor),e(x.direction),e(x.outcome),e(x.note)])):empty('No activity recorded.')));
}

function requirementHint(service){
 return ({'Study Abroad':'Preferred course, country, intake, or study goal','Overseas Jobs':'Job role, industry, destination, or work preference','Kerala Homes / KHDC':'Project type, location, design or construction requirements','HR & Recruitment':'Job vacancy, staffing or recruitment requirement','B2B / Partner Services':'Organisation and partnership requirement','MAPID International':'Service or international business requirement','Marketing / Business Services':'Business, marketing or campaign requirement'})[service]||'Ask what the customer needs and record it here';
}
function requirementsCard(d){
 const services=d.service.services;if(!services.length)return '';
 return card('Second-call service requirements',services.map(service=>'<div class="service-requirement-summary"><b>'+e(service)+'</b><p>'+e(d.requirements?.[service]||'Not provided')+'</p></div>').join(''));
}

function serviceChoices(svc){return [...new Set([...callCatalog.services,...(svc?.services||[])])]}

function callAttributionCard(d){
 const a=d.attribution||{},first=a.firstCall,second=a.secondCallSaved,opened=a.secondCallOpened,owner=a.assigned;
 const field=(label,value,detail='',person=null)=>'<div><small>'+e(label)+'</small><strong>'+(person?staffBadge(person):e(value))+'</strong>'+(detail?'<small class="doc-sub">'+e(detail)+'</small>':'')+'</div>';
 return card('Call handlers','<div class="call-attribution">'+field('First call recorded by',first?.name||'Not recorded',first?fmtDate(first.created):'',first)+field(d.work.phase==='second'?'Second call queue':'Current assigned staff',d.work.phase==='second'?'Shared · all call centre staff':owner?.name||'Unassigned',d.work.phase==='second'?'':owner?.id===me.id?'Your account':'',d.work.phase==='second'?null:owner)+field('Second call opened by',opened?.name||'Not recorded',opened?fmtDate(opened.created):'',opened)+field('Second call last saved by',second?.name||'Not yet saved',second?fmtDate(second.created):'',second)+'</div>');
}

function assignmentMessage(result,name,department){
 if(department==='Second Call'&&result.shared)return name+' · Saved to shared Candidate & eligibility queue. All call centre staff can open this lead.';
 const receiver=result.assignedName||'Assigned staff';
 return name+' · '+department+' assigned to '+receiver+(result.assignedTo===me.id?' (your account). Open your queue to continue.':'. The lead is in their queue, not yours.');
}

// Contact form validation: keep the entered data and identify the exact field.
function callValidationForm(f){return f?.matches('form[data-form="call-intake"],form[data-form="call-level2"]')}
function callErrorTarget(f,key){
 if(key==='services')return f.querySelector('.service-options');
 const input=f.elements.namedItem(key);
 return input?.closest?.('label')||null;
}
function clearCallError(target){
 if(!target)return;
 const message=target.querySelector(':scope > .call-field-error');
 if(message){target.querySelectorAll('input,select,textarea').forEach(x=>{x.removeAttribute('aria-invalid');if(x.getAttribute('aria-describedby')===message.id)x.removeAttribute('aria-describedby')});message.remove()}
 target.classList.remove('call-invalid');
}
function setCallError(f,key,message){
 const target=callErrorTarget(f,key);if(!target)return null;
 clearCallError(target);
 target.classList.add('call-invalid');
 const note=document.createElement('small');note.className='call-field-error';note.id='call-error-'+key.replace(/[^a-z0-9_-]/gi,'-');note.textContent=message;note.setAttribute('role','alert');target.append(note);
 target.querySelectorAll('input,select,textarea').forEach(x=>{x.setAttribute('aria-invalid','true');x.setAttribute('aria-describedby',note.id)});
 return target;
}
function callSummary(f,focus=false){
 const errors=[...f.querySelectorAll('.call-invalid')];
 const old=f.querySelector('.call-error-summary');if(old)old.remove();
 if(!errors.length)return;
 const n=document.createElement('div');n.className='call-error-summary';n.setAttribute('role','alert');n.textContent='Please correct '+errors.length+' highlighted '+(errors.length===1?'field.':'fields.');f.prepend(n);
 if(focus){const first=errors[0].querySelector('input:not([disabled]),select:not([disabled]),textarea:not([disabled])');first?.focus({preventScroll:true});errors[0].scrollIntoView({block:'center',behavior:'smooth'})}
}
function callFieldProblem(f,key,submitter){
 const input=f.elements.namedItem(key);
 if(key==='services'){
  if(f.elements.interest?.value==='Interested'&&![...f.querySelectorAll('input[name="services"]:checked:not([disabled])')].length)return 'Interested services: select at least one service.';
  return '';
 }
 if(!input||input.disabled||input.type==='hidden')return '';
 const v=input.value.trim();
 if(key==='name'&&(!v||v.length>100||/[\x00-\x1f]/.test(v)))return 'Full name: enter a valid name (1–100 characters).';
 if(key==='phone'){
  if(!v)return 'Mobile number is required.';
  if(v.length>40||!/^\+?[0-9() +\-]+$/.test(v))return 'Mobile number: use digits, +, spaces, hyphens or parentheses only.';
  const count=v.replace(/\D/g,'').length;
  if(count<10||count>15)return 'Mobile number must contain 10–15 digits. You entered '+count+' digits.';
 }
 if(key==='interest'&&(!v||(submitter?.value==='send'&&f.dataset.form==='call-level2'&&v!=='Interested')))return 'Interest status: '+(submitter?.value==='send'?'select Interested before sending to the counsellor.':'select whether the customer is interested.');
 if(!input.validity?.valid){const label=input.closest('label')?.childNodes[0]?.textContent?.trim().replace(/\s*\*$/,'')||key;return label+': '+(input.validity.valueMissing?'this field is required.':input.validationMessage)}
 return '';
}
function validateCallForm(f,submitter){
 f.querySelectorAll('.call-invalid').forEach(clearCallError);
 const keys=[...new Set([...f.querySelectorAll('input[name],select[name],textarea[name]')].map(x=>x.name))];
 for(const key of keys){const problem=callFieldProblem(f,key,submitter);if(problem)setCallError(f,key,problem)}
 callSummary(f,true);return !f.querySelector('.call-invalid')
}
function showCallServerError(err){
 const f=root.querySelector('form[data-form="call-intake"],form[data-form="call-level2"]');if(!f)return false;
 let key=err.field,message=err.message;
 if(!key&&/duplicate phone/i.test(message)){key='phone';message='Mobile number already exists in this workspace. Check the existing lead before creating another.'}
 if(!key&&/interested service|available call-centre service/i.test(message))key='services';
 if(!key&&/choose whether the customer/i.test(message))key='interest';
 if(!key&&/original lead source/i.test(message))key='source';
 if(!key||!setCallError(f,key,message))return false;
 root.querySelector('.notice.error')?.remove();callSummary(f,true);return true
}
for(const event of ['input','change'])root.addEventListener(event,ev=>{
 const input=ev.target,f=input.closest('form');if(!callValidationForm(f)||!input.name)return;
 const keys=input.name==='interest'?['interest','services']:[input.name];
 for(const key of keys){const target=callErrorTarget(f,key);if(!target?.classList.contains('call-invalid'))continue;
  const error=callFieldProblem(f,key);if(error)setCallError(f,key,error);else clearCallError(target);
 }
 if(f.querySelector('.call-error-summary'))callSummary(f)
});

function confirmationPanel(d){
 if(!['counsellor'].includes(me.job)&&me.role!=='admin')return '';
 const academic=!d.service.services.length||d.service.services.some(x=>['Study Abroad','Overseas Jobs'].includes(x));
 if(!academic||(!d.work.active&&d.work.outcome!=='ready'))return '';
 const allowed=me.role==='admin'||!d.work.active||d.review?.verified||d.review?.partial;
 return card('Candidate verification confirmation','<p class="muted">Share available profile details with the candidate. Pending details are clearly identified; no admission or eligibility approval is implied.</p><button type="button" class="primary" data-action="confirmation-preview" '+(allowed?'':'disabled')+'>Preview confirmation & share</button>'+(!allowed?'<p class="muted">Save a full or partial counsellor review first.</p>':'')+'<div id="confirmation-preview" aria-live="polite"></div>');
}
function saveTextFile(text,name){
 const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function prepareConfirmation(b){
 const box=document.getElementById('confirmation-preview'),id=callId;if(!box)return;
 b.disabled=true;box.textContent='Preparing profile summary…';
 try{
  const r=await api('telecalling/confirmation',{id});if(!box.isConnected||id!==callId)return;
  const file=r.pdf?new File([Uint8Array.from(atob(r.pdf),c=>c.charCodeAt(0))],r.filename+'.pdf',{type:'application/pdf'}):null;
  const shareable=file&&navigator.canShare&&navigator.canShare({files:[file]});
  const rawPhone=String(r.recipient||'').replace(/[\s()-]/g,'');const suggestedPhone=/^\d{10}$/.test(rawPhone)?'+91'+rawPhone:/^91\d{10}$/.test(rawPhone)?'+'+rawPhone:rawPhone;
  box.innerHTML='<div class="confirmation-document" id="confirmation-document"><div class="confirmation-letterhead"><strong>MAPID</strong><h3>'+(r.partial?'Partial counselling summary':'Counselling confirmation')+'</h3><small>'+e(r.reference)+' · '+e(r.verifiedAt)+'</small></div><p><b>'+e(r.name)+'</b> · Prepared by '+e(r.reviewer)+'</p><p>'+e(r.services.join(', '))+'</p>'+table(['Field','Value','Status'],r.fields.map(x=>[e(x.label),e(x.value),e(x.status)]))+(r.pending?.length?'<details open><summary>Pending details ('+r.pending.length+')</summary><ul>'+r.pending.map(x=>'<li>'+e(x)+'</li>').join('')+'</ul></details>':'')+'<p class="muted">'+e(r.disclaimer)+'</p></div><div class="confirmation-share"><label>WhatsApp recipient (include + country code)<input type="tel" id="confirmation-phone" value="'+e(suggestedPhone)+'" placeholder="+91…"></label><label class="check"><input type="checkbox" id="confirmation-consent"> I checked the recipient and have permission to share this information.</label><label>Message preview<textarea readonly rows="6">'+e(r.message)+'</textarea></label><div class="doc-actions"><button type="button" class="secondary" data-confirm-action="text">Download TXT</button>'+(file?'<button type="button" class="primary" data-confirm-action="pdf">Download PDF</button>':'<button type="button" class="primary" data-confirm-action="print">Print / Save PDF</button>')+'<button type="button" class="secondary" data-confirm-action="copy">Copy WhatsApp text</button><button type="button" class="primary whatsapp-share" data-confirm-action="whatsapp">Share via WhatsApp'+(file?' + download PDF':'')+'</button>'+(shareable?'<button type="button" class="secondary" data-confirm-action="share">Share PDF & text</button>':'')+'</div><p class="muted">'+(file?'Share via WhatsApp opens the candidate chat with the message and downloads the PDF. Attach it manually before sending. India (+91) is suggested for a 10-digit number; verify the country code.':'This report contains non-Western text; use Print / Save PDF for full Unicode support.')+' No message is automatically sent.</p><p id="confirmation-feedback" role="status"></p></div>';
  const feedback=box.querySelector('#confirmation-feedback');
  box.addEventListener('click',async ev=>{
   const a=ev.target.closest('[data-confirm-action]');if(!a)return;
   const action=a.dataset.confirmAction;
   if(action==='pdf'){downloadB64(r.pdf,r.filename+'.pdf','application/pdf');return}
   if(action==='text'){saveTextFile(r.text,r.filename+'.txt');return}
   if(action==='print'){const node=box.querySelector('#confirmation-document').cloneNode(true);node.id='confirmation-print-copy';document.body.append(node);document.body.classList.add('print-confirmation');try{window.print()}finally{document.body.classList.remove('print-confirmation');node.remove()}return}
   if(action==='copy'){try{await navigator.clipboard.writeText(r.message);feedback.textContent='Message copied.'}catch{feedback.textContent='Select and copy the message preview manually.'}return}
   if(!box.querySelector('#confirmation-consent').checked){feedback.textContent='Confirm the recipient and permission before sharing.';return}
   const number=box.querySelector('#confirmation-phone').value.replace(/[\s()-]/g,'');
   if(!/^\+[1-9]\d{7,14}$/.test(number)){feedback.textContent='Enter a valid international WhatsApp number beginning with + and country code.';return}
   if(action==='whatsapp'){window.open('https://wa.me/'+number.slice(1)+'?text='+encodeURIComponent(r.message),'_blank','noopener,noreferrer');if(file)downloadB64(r.pdf,r.filename+'.pdf','application/pdf');feedback.textContent=file?'WhatsApp chat requested; attach the downloaded PDF and send manually.':'WhatsApp chat requested. Print / save PDF and attach it manually.'}
   if(action==='share'&&shareable){try{await navigator.share({files:[file],text:r.message,title:'MAPID counselling confirmation'});feedback.textContent='Share sheet opened; confirm the correct recipient in your app.'}catch(err){if(err.name!=='AbortError')feedback.textContent='Sharing unavailable. Download and attach the PDF manually.'}}
  },{signal:(()=>{box._reportEvents?.abort();box._reportEvents=new AbortController();return box._reportEvents.signal})()});
 }catch(err){if(box.isConnected)box.textContent=err.message}finally{if(b.isConnected)b.disabled=false}
}
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action="confirmation-preview"]');if(b)prepareConfirmation(b)});
function adminExportPanel(){
 if(me?.role!=='admin'||!me.company.modules.includes('reports'))return '';
 return card('Export CRM data','<form data-form="call-export" class="crm-export-form"><div class="doc-actions"><button type="button" class="secondary" data-export-period="today">Today</button><button type="button" class="secondary" data-export-period="month">This month</button><button type="button" class="secondary" data-export-period="all">All dates</button></div><div class="profile-grid"><label>From date<input type="date" name="from"></label><label>To date<input type="date" name="to"></label><label>Date basis<select name="basis"><option value="created">Lead created date</option><option value="activity">Created or updated in range</option></select></label><label>Department<select name="phase"><option value="">All stages</option><option value="first">First call</option><option value="second">Second call</option><option value="counselling">Counselling</option></select></label><label>Service<select name="service"><option value="">All services</option>'+opt(['Study Abroad','Overseas Jobs','Kerala Homes / KHDC','HR & Recruitment','B2B / Partner Services','MAPID International','Marketing / Business Services','Other'].map(x=>[x,x]),'')+'</select></label></div><p class="muted">India office dates. Exports matching enquiries with their complete profiles and history. Contains private candidate data; keep the workbook secure.</p><button type="submit" class="primary">Download Excel (.xlsx)</button><p class="muted" data-export-feedback role="status"></p></form>');
}
root.addEventListener('click',ev=>{
 const b=ev.target.closest('[data-export-period]');if(!b)return;const f=b.closest('form');
 const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const part=k=>today.find(x=>x.type===k).value;const date=part('year')+'-'+part('month')+'-'+part('day');
 f.elements.from.value=b.dataset.exportPeriod==='all'?'':b.dataset.exportPeriod==='month'?date.slice(0,7)+'-01':date;f.elements.to.value=b.dataset.exportPeriod==='all'?'':date;
});
async function downloadAdminExport(form,data){
 const btn=form.querySelector('button[type="submit"]'),feedback=form.querySelector('[data-export-feedback]');btn.disabled=true;feedback.textContent='Preparing workbook…';
 try{const r=await api('telecalling/admin-export',data);if(!form.isConnected)return;downloadB64(r.xlsx,r.filename,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');feedback.textContent=r.count+' enquiries exported.'}catch(err){if(form.isConnected)feedback.textContent=err.message}finally{if(form.isConnected)btn.disabled=false}
}
function adminVerificationPanel(d){
 if(!d.verifiedFields?.length)return card('Field verification history',empty('No manual field confirmations yet.'));
 return card('Field verification history',table(['Field','Verified value','Status','Handled by','Date'],d.verifiedFields.map(v=>[e(v.label),e(v.value),e(v.status)+(v.current?'':' · older value'),e(v.actor),e(fmtDate(v.at))])));
}
