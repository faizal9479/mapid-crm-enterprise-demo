'use strict';
const root=document.querySelector('#app');
let workspaceDirty=false,adminStaffId=null;
function confirmWorkspaceLeave(){return !workspaceDirty||window.confirm('You have unsaved changes. Leave this page without saving?')}
let recoveryStep='',recoveryEmail='';
let workspaces=[],templates={},me=null,selected='mapid',view='dashboard',msg='',bad=false,loading=false;
const e=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const opt=(arr,val)=>arr.map(([v,n])=>'<option value="'+e(v)+'"'+(v===val?' selected':'')+'>'+e(n)+'</option>').join('');
// Each ordinary browser tab gets its own server-side, HttpOnly cookie scope.
let tabScope='';
async function acquireTabScope(){
 const key='mapid-tab-scope-v1',fresh=()=>crypto.randomUUID().replaceAll('-','');
 let id;try{id=sessionStorage.getItem(key)}catch{}
 if(!/^[a-f0-9]{32}$/.test(id||''))id=fresh();
 // Duplicated tabs can inherit sessionStorage; only one live document may own a scope.
 // Without Web Locks, fail safely with a fresh sign-in on reload.
 if(!navigator.locks)id=fresh();
 else {
  const claim=id=>new Promise((resolve,reject)=>navigator.locks.request('mapid-tab:'+id,{ifAvailable:true},lock=>{resolve(!!lock);if(lock)return new Promise(()=>{})}).catch(reject));
  if(!await claim(id)){await new Promise(r=>setTimeout(r,180));if(!await claim(id)){id=fresh();if(!await claim(id))throw Error('Could not initialize independent tab session')}}
 }
 try{sessionStorage.setItem(key,id)}catch{}
 tabScope=id;
}
async function api(path,data){const options=data===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json',...(me?{'X-CSRF-Token':me.csrf}:{})},body:JSON.stringify(data)};if(!tabScope)throw Error('Tab session not initialized');const r=await fetch('/api/t/'+tabScope+'/'+path,options),v=await r.json();if(!r.ok){const err=Error(v.error||'Request failed');err.status=r.status;err.field=v.field;throw err}if(data!==undefined&&path.startsWith('telecalling/')){if(v.counts)acceptWorkCounts(v.counts);notifyQueueChanged()}return v}
const notice=()=>msg?'<div role="status" class="notice '+(bad?'error':'')+'">'+e(msg)+'</div>':'';
const field=(name,label,type='text',extra='')=>'<label>'+e(label)+'<input name="'+e(name)+'" type="'+type+'" required '+extra+'></label>';
const passwordFields=()=>field('password','Password','password','autocomplete="new-password" minlength="8"')+field('confirm','Retype password','password','autocomplete="new-password" minlength="8"')+'<ul class="rules" aria-live="polite"><li data-rule="length">8 or more characters</li><li data-rule="upper">Uppercase letter</li><li data-rule="lower">Lowercase letter</li><li data-rule="number">Number</li><li data-rule="symbol">Special character</li><li data-rule="match">Passwords match</li></ul>';
const button=(label,cls='primary')=>'<button type="submit" class="'+cls+'">'+e(label)+'</button>';
const brand=c=>c.logo?'<img class="brand" src="/assets/'+e(c.logo)+'" alt="'+e(c.name)+' logo">':'<div class="wordmark">'+e(c.name)+'</div>';
const stageInfo=(c)=>c.id==='platform'?'Manage companies and workspace settings.':c.type+' workspace';
function login(){
 document.title='MAPID CRM · Sign in';
 const c=workspaces.find(x=>x.id==='mapid')||workspaces[0];if(!c){root.innerHTML='<p>No active workspaces.</p>';return}
 const loginForm=recoveryStep==='request'?'<h2>Forgot password?</h2><p class="muted">Enter your registered staff email to receive a six-digit code.</p>'+notice()+'<form data-form="recovery-request">'+field('email','Registered email','email','autocomplete="username" value="'+e(recoveryEmail)+'"')+button('Send email OTP')+'</form><button type="button" class="ghost" data-action="recovery-back">Back to sign in</button>':recoveryStep==='reset'?'<h2>Reset password</h2><p class="muted">Enter the code sent to '+e(recoveryEmail)+'. Valid for 10 minutes.</p>'+notice()+'<form data-form="recovery-reset">'+field('otp','Email verification code','text','inputmode="numeric" autocomplete="one-time-code" minlength="6" maxlength="6" pattern="[0-9]{6}"')+passwordFields()+button('Reset password')+'</form><button type="button" class="ghost" data-action="recovery-resend">Resend code</button> <button type="button" class="ghost" data-action="recovery-back">Back to sign in</button>':'<h2>Sign in to MAPID</h2><p class="muted">Use your assigned staff email and password.</p>'+notice()+'<form data-form="login">'+field('email','Email address','email','autocomplete="username"')+'<label>Password<div class="passwrap"><input name="password" type="password" autocomplete="current-password" required><button type="button" data-action="show-password" class="ghost">Show</button></div></label>'+button('Sign in')+'</form><button type="button" class="ghost" data-action="forgot-password">Forgot password?</button>';
 root.innerHTML='<div class="login" style="--accent:'+e(c.accent)+'"><section class="hero" style="--photo:url(/assets/'+e(c.hero)+')"><div class="hero-shade"></div><div class="hero-top"><span class="platform-mark">MAPID<span> CRM</span></span><span class="sample">CLOUD DEMO</span></div><div class="hero-copy"><h1>MAPID Enterprise CRM</h1><p>One workspace for all your services.</p></div></section><section class="login-side"><div class="login-inner">'+brand(c)+loginForm+'<p class="footnote">Fictional records only · Cloud test workspace</p></div></section></div>';
}
function shell(content){
 workspaceDirty=false;
 document.title='MAPID CRM · '+me.name;
 const c=me.company,platform=me.role==='platform';const nav=me.job==='application'?[['dashboard','My application queue']]:callerJob()?(isCallStaff()?[['dashboard','Leads / First Call'],['second-queue','Candidate & eligibility']]:[['dashboard','My counselling queue']]):platform?[['dashboard','Companies'],['create','Add company']]:[['dashboard','Overview'],...(c.modules.includes('leads')?[['leads','Leads & pipeline']]:[]),...(c.id==='mapid'&&me.role==='admin'?[['service-register','Service enquiries']]:[]),...(c.template==='education'&&c.modules.includes('eligibility')&&c.modules.includes('leads')?[['eligibility','Candidate & eligibility'],...(me.role==='admin'?[['rules','Eligibility Rule Master']]:[])]:[]),...(me.role==='admin'&&c.template==='education'&&c.modules.includes('applications')?[['application-desk','Application processing']]:[]),...(appEnabled()?[['applications','Applications'],...(me.role==='admin'?[['document-master','Document Master']]:[])]:[]),...(me.role==='admin'&&c.modules.includes('team')?[['team','Staff accounts']]:[]),...(me.role==='admin'&&c.modules.includes('workflow')?[['workflow','Workspace settings']]:[]),...(me.role==='admin'&&c.modules.includes('reports')?[['reports','Reports & audit']]:[])];
 const section=nav.find(x=>x[0]===view)?.[1]||(isCallStaff()?(view==='call-intake'?'Leads / First Call':view==='call-detail'?'Candidate & eligibility':'Account'):view==='call-detail'&&callerJob()?'Counselling':'Account');
 const mobileContext=callerJob()?'<div class="mobile-context"><span>'+e(c.name)+'</span><strong>'+e(section)+'</strong></div>':'';
 const mobileNotice=callerJob()?'<button type="button" class="mobile-queue-button" data-action="nav" data-id="'+(isCallStaff()?'second-queue':'dashboard')+'" aria-label="'+(isCallStaff()?'Open Second Call queue':'Open counselling queue')+'"><span class="mobile-bell" aria-hidden="true"></span><span class="mobile-queue-label">'+(isCallStaff()?'Second Call':'Counselling')+'</span><span id="mobile-queue-new" class="queue-badge mobile-queue-count" aria-live="polite" hidden>0</span></button>':'';
 root.innerHTML='<div class="layout" style="--accent:'+e(c.accent)+'"><aside class="sidebar"><div class="side-brand">'+brand(c)+'<small>'+e(me.job==='application'?'Application Staff':callerJob()?jobLabel():'Enterprise workspace')+'</small></div>'+mobileContext+mobileNotice+'<button class="menu-toggle" type="button" data-action="menu" aria-label="Open menu" aria-expanded="false" aria-controls="workspace-nav"><span class="hamburger-lines" aria-hidden="true"><i></i><i></i><i></i></span></button><button class="mobile-menu-backdrop" type="button" data-action="menu-close" aria-label="Close menu" hidden></button><nav id="workspace-nav"><small>WORKSPACE</small>'+nav.map(([k,n])=>'<button type="button" class="nav '+(view===k?'active':'')+'" data-action="nav" data-id="'+k+'">'+e(n)+(callerJob()&&(!isCallStaff()||k!=='dashboard')?'<span class="queue-badge" id="work-new-'+k+'" hidden>0</span>':'')+'</button>').join('')+(callerJob()?'<div class="work-sidebar"><b>'+e(me.name)+'</b><span><strong id="work-pending-count">0</strong> pending works</span><span><strong id="work-new-count">0</strong> new entries</span><button data-action="work-refresh" class="nav work-refresh">↻ Refresh queue</button></div>':'')+'<small>ACCOUNT</small><button class="nav" data-action="logout">Sign out</button></nav><div class="side-end">Client demo · Fictional data only</div></aside><section class="main"><header><div class="header-location'+(callerJob()?' has-mobile-context':'')+'">'+(view!=='dashboard'?'<button type="button" class="secondary home-back" data-action="home">← Back to Home</button>':'')+'<span class="crumb">'+e(c.name)+'</span><span class="line"> / </span><span class="current-section">'+e(section)+'</span></div><div class="identity"><span class="avatar">'+e(me.name[0])+'</span><div><b>'+e(me.name)+'</b><small>'+e(me.job==='application'?'Application Staff':callerJob()?jobLabel():platform?'Platform Super Admin':me.role==='admin'?'Company Admin':'Staff')+'</small></div></div></header><div class="content">'+notice()+content+'</div></section></div>';
 if(callerJob())paintWorkCounts();
}
const h=(s,d='')=>'<div class="heading"><h1>'+e(s)+'</h1>'+(d?'<p>'+e(d)+'</p>':'')+'</div>';
const card=(title,body)=>'<section class="card"><h2>'+e(title)+'</h2>'+body+'</section>';
const empty=txt=>'<div class="empty">'+e(txt)+'</div>';
const table=(headers,rows)=>'<div class="tablewrap"><table><thead><tr>'+headers.map(s=>'<th>'+e(s)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(x=>'<tr>'+x.map((z,i)=>'<td data-label="'+e(headers[i]||'')+'">'+z+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
async function render(){
 if(!me){login();return}
 const c=me.company,admin=me.role==='admin';
 if(view==='password'){shell(h('Change password','Your other sessions will be signed out.')+card('Account security','<form data-form="password">'+field('old','Current password','password','autocomplete="current-password"')+passwordFields()+button('Save password')+'</form>'));return}
 if(me.role==='platform'){
  if(view==='create'){shell(h('Create a company','Start with a business template. Each company has its own records and staff accounts.')+card('Company details','<form data-form="company" class="formgrid">'+field('name','Company name')+'<label>Business template<select name="template">'+opt(Object.entries(templates),'custom')+'</select></label>'+field('email','Company administrator email','email')+passwordFields()+button('Create workspace')+'</form>'));return}
  const data=await api('companies');shell(h('Companies','Manage independent organisations from the platform control panel.')+'<div class="toolbar"><b>'+data.companies.length+' workspaces</b><button class="primary" data-action="nav" data-id="create">+ Add company</button></div><div class="companies">'+data.companies.map(x=>'<article class="company"><img src="/assets/'+e(x.hero)+'" alt=""><div>'+brand(x)+'<h2>'+e(x.name)+'</h2><p>'+e(x.type)+'</p><div class="meta"><span>'+x.stages.length+' stages</span><span>'+x.modules.filter(m=>me.implemented.includes(m)).length+' active modules</span></div></div></article>').join('')+'</div>');return
 }
 if(me.job==='application'||(admin&&['application-desk','application-case'].includes(view))){if(view==='application-case')await deskDetail();else await deskQueue();return}
 if(callerJob()&&(view==='dashboard'||(isCallStaff()&&view==='second-queue'))){await callQueue();return}
 if((callerJob()||(admin&&c.id==='mapid'))&&view==='call-detail'){await callDetail();return}
 if((callerJob()||admin)&&view==='call-intake'){await compactIntake();return}
 if(admin&&c.id==='mapid'&&view==='service-register'){await serviceRegister();return}
 if(view==='dashboard'){
  const ls=c.modules.includes('leads')?(await api('leads')).leads:[];
  const count=s=>ls.filter(x=>x.stage===s).length;const total=ls.length;const serviceOverview=c.id==='mapid'&&admin?await api('telecalling/queue'):null;const workload=serviceOverview?await api('telecalling/counts'):null;const liveStaff=serviceOverview?await api('telecalling/availability'):null;
  shell(h('Overview',c.name+' · '+(admin?'Company overview':'Your assigned records'))+'<div class="hero-banner"><div><span class="eyebrow">'+e(c.type)+'</span><h2>Welcome, '+e(me.name)+'</h2><p>Manage your enquiries and progress in one workspace.</p></div><img src="/assets/'+e(c.hero)+'" alt=""></div><div class="metrics"><div><small>'+ (admin?'All leads':'Your leads')+'</small><b>'+total+'</b></div><div><small>'+e(c.stages[0])+'</small><b>'+count(c.stages[0])+'</b></div><div><small>'+e(c.stages.at(-1))+'</small><b>'+count(c.stages.at(-1))+'</b></div><div><small>Workflow stages</small><b>'+c.stages.length+'</b></div></div>'+(serviceOverview?card('Service enquiries','<div class="service-summary">'+(await api('telecalling/catalog')).allServices.map(v=>'<div><b>'+e(v)+'</b><span>'+serviceOverview.leads.filter(l=>l.service.services.includes(v)).length+' enquiries</span></div>').join('')+'</div><button class="secondary" data-action="call-new">+ New service enquiry</button> <button class="secondary" data-action="nav" data-id="service-register">View service register</button>'):'')+(workload?card('Call centre workload',table(['Staff','Department','Work status','Pending','New','Completed'],workload.staff.map(x=>['<button class="profile-link" data-action="staff-manage" data-id="'+e(x.id)+'">'+e(x.name)+'</button>'+(x.active?'':' (Inactive)'),e(({caller1:'Call Centre',caller2:'Call Centre',counsellor:'Counsellor'})[x.job]),x.job==='counsellor'?liveStaffStatus(x.id,liveStaff?.staff.find(u=>u.id===x.id)):'—',String(x.pending),String(x.new),String(x.closed)]))):'')+card('Lead pipeline','<div class="pipeline">'+c.stages.map(s=>'<div><span>'+e(s)+'</span><b>'+count(s)+'</b><div class="track"><i style="width:'+(total?count(s)/total*100:0)+'%"></i></div></div>').join('')+'</div>')+card('Configured modules','<div class="module-list">'+c.modules.map(m=>'<span class="pill '+(me.implemented.includes(m)?'ready':'planned')+'">'+e(me.modules[m])+' · '+(me.implemented.includes(m)?'Available':'Planned')+'</span>').join('')+'</div>'));return
 }
 if(view==='applications'&&appEnabled()){await appList();return}
 if(view==='app-detail'&&appEnabled()){await appDetail();return}
 if(view==='document-master'&&appEnabled()&&admin){await documentMaster();return}
 if(view==='eligibility'&&(!callerJob()||me.job==='counsellor')&&c.template==='education'&&c.modules.includes('eligibility')){await eligibilityView();return}
 if(view==='rules'&&admin&&c.template==='education'&&c.modules.includes('eligibility')){await rulesView();return}
 if(view==='intake'&&intakeEnabled()&&(!callerJob()||me.job==='counsellor')){await intakeView();return}
 if(view==='leads'){
  const d=await api('leads');const rows=d.leads.map(l=>[e(l.id.slice(0,8).toUpperCase()),(c.template==='education'&&c.modules.includes('eligibility')?'<button class="profile-link" data-action="open-profile" data-id="'+e(l.id)+'">'+e(l.name)+' →</button><small class="doc-sub"><button class="profile-link" data-action="intake-edit" data-id="'+e(l.id)+'">Edit original lead</button></small>':e(l.name)),e(l.phone),e(l.source),'<form data-form="lead-update" class="inline-form"><input type="hidden" name="id" value="'+e(l.id)+'"><input type="hidden" name="version" value="'+l.version+'"><select name="stage" aria-label="Stage">'+opt(c.stages.map(s=>[s,s]),l.stage)+'</select>'+(admin?'<select name="owner" aria-label="Assigned owner">'+opt(d.owners.filter(x=>x.active||x.id===l.owner).map(x=>[x.id,x.name]),l.owner)+'</select>':'<span>'+e(l.owner_name)+'</span>')+button('Save','secondary')+'</form>']);
  shell(h('Leads & pipeline','Search, create and update records in this workspace.')+((c.id==='mapid'&&admin&&c.modules.includes('telecalling'))?card('New lead','<div class="intake-start"><div><h3>New service enquiry</h3><p>Name, mobile and service interest only.</p></div><button class="primary" data-action="call-new">+ Create lead</button></div>'):intakeEnabled()?card('New lead','<div class="intake-start"><div><h3>Original client lead form</h3><p>All 109 source headings and original dropdowns preserved.</p></div><button class="primary" data-action="intake-new">+ Create lead</button></div>'): card('New lead','<form data-form="lead" class="formgrid">'+field('name','Name')+field('phone','Phone','tel')+field('source','Source','text','placeholder="Manual / website / referral"')+button('Create lead')+'</form>'))+card('Lead register','<input id="search" placeholder="Search name, phone or source" aria-label="Search leads">'+(rows.length?table(['Lead ID','Name','Phone','Source','Stage & owner'],rows):empty('No leads yet.'))));return
 }
 if(view==='staff-manage'&&admin){await staffManage();return}
 if(view==='team'&&admin){
  const d=await api('team');const controls=c.id==='mapid'&&c.modules.includes('telecalling'),balance=controls?await api('telecalling/balance-preview'):null,availability=controls?await api('telecalling/availability'):null;shell(h('Staff accounts','Only this company’s accounts are visible. · CRM update 49')+(availability?availabilityPanel(availability):'')+(balance?balancePanel(balance):'')+card('Add staff','<form data-form="staff" class="formgrid">'+field('name','Full name')+field('email','Email','email')+'<label>Role<select name="role">'+opt([['staff','Staff'],['admin','Company Administrator']],'staff')+'</select></label>'+(c.template==='education'?'<label>Department<select name="job">'+opt([['','General staff / admin'],['caller1','Call Centre Staff (First + Second Call)'],['counsellor','Counsellor'],['application','Application Staff']],'')+'</select></label>':'')+passwordFields()+button('Create account')+'</form>')+card('Staff register',table(['Name','Email','Role','Account status','Work status','Action'],d.members.map(u=>[e(u.name),e(u.email),e(u.job?({caller1:'Call Centre Staff',caller2:'Call Centre Staff',counsellor:'Counsellor',application:'Application Staff'}[u.job]):u.role),u.active?'Active':'Disabled',u.job==='counsellor'&&availability?liveStaffStatus(u.id,availability.staff.find(x=>x.id===u.id)):'—',u.id===me.id?'Your account':(u.role==='staff'?'<button class="secondary" data-action="staff-manage" data-id="'+e(u.id)+'">Manage</button> ':'')+'<button class="secondary" data-action="staff-active" data-id="'+e(u.id)+'" data-active="'+(!u.active)+'">'+(u.active?'Deactivate':'Activate')+'</button>']))));return
 }
 if(view==='workflow'&&admin){
  shell(h('Workspace settings','Configure this company’s workflow and selected modules.')+card('Workflow builder','<form data-form="config"><label>Pipeline stages, one per line<textarea name="stages" rows="8" required>'+e(c.stages.join('\n'))+'</textarea></label><h3>Business modules</h3><div class="checks">'+Object.entries(me.modules).map(([m,n])=>'<label class="check"><input type="checkbox" name="module" value="'+e(m)+'" '+(c.modules.includes(m)?'checked':'')+(['team','workflow'].includes(m)?' disabled':'')+'><span>'+e(n)+'<small>'+(me.implemented.includes(m)?'Available now':'Planned implementation')+'</small></span></label>').join('')+'</div>'+button('Save workspace settings')+'</form>'));return
 }
 if(view==='reports'&&admin){
  const r=await api('reports');shell(h('Reports & audit','Company-only pipeline totals and recent activity.')+(c.id==='mapid'&&c.modules.includes('telecalling')?adminExportPanel():'')+card('Stage totals',table(['Stage','Total'],c.stages.map(s=>[e(s),String(r.counts[s]||0)])))+card('Recent activity',r.audit.length?table(['Action','Record','Date'],r.audit.map(a=>[e(a.action),e(a.record_id.slice(0,10)),e(new Date(a.created*1000).toLocaleString())])):empty('No activity.')));return
 }
 view='dashboard';await render();
}
async function boot(){await acquireTabScope();const p=await api('workspaces');workspaces=p.companies;templates=p.templates;try{me=await api('me')}catch{me=null}try{const v=sessionStorage.getItem('mapid-dev-reload-view');sessionStorage.removeItem('mapid-dev-reload-view');if(me&&v==='second-queue'&&isCallStaff())view=v}catch{}await render();}
async function run(fn){
 if(loading)return;
 invalidateWorkRefresh();loading=true;msg='';bad=false;
 const buttons=[...root.querySelectorAll('button[type="submit"],form button:not([type]),button[data-action="call-open"],button[data-action="shift-action"]')].filter(x=>!x.disabled);
 buttons.forEach(x=>x.disabled=true);let completed=false,rendered=false;
 root.setAttribute('aria-busy','true');
 try{await fn();completed=true;try{await render()}catch(err){await render()}rendered=true}
 catch(err){if(!completed&&typeof showProfileServerError==='function'&&await showProfileServerError(err))return;if(!completed&&typeof showCallServerError==='function'&&showCallServerError(err))return;msg=completed?'Action saved, but the page could not refresh. Open the queue again; do not repeat the submission.':err.message;bad=true;const old=root.querySelector('.notice');if(old)old.remove();const target=root.querySelector('.content,.login-inner');if(target)target.insertAdjacentHTML('afterbegin',notice());else root.textContent=msg}
 finally{loading=false;root.removeAttribute('aria-busy');if(!completed||rendered)buttons.forEach(x=>{if(x.isConnected)x.disabled=false});if(callerJob())refreshWork()}
}
for(const type of ['input','change'])root.addEventListener(type,ev=>{const x=ev.target;if(me&&x.closest('form')&&x.name&&!x.readOnly&&x.type!=='hidden')workspaceDirty=true});
root.addEventListener('change',ev=>{if(ev.target.id==='workspace'){selected=ev.target.value;msg='';login()}});
root.addEventListener('input',ev=>{const f=ev.target.closest('form');if(f&&f.querySelector('.rules')){const p=f.elements.password?.value||'',q=f.elements.confirm?.value||'';const valid={length:p.length>=8,upper:/[A-Z]/.test(p),lower:/[a-z]/.test(p),number:/[0-9]/.test(p),symbol:/[^\w\s]/.test(p),match:!!p&&p===q};f.querySelectorAll('[data-rule]').forEach(x=>x.classList.toggle('valid',valid[x.dataset.rule]))}if(ev.target.id==='search'){const q=ev.target.value.toLowerCase();root.querySelectorAll('tbody tr').forEach(tr=>tr.hidden=!tr.textContent.toLowerCase().includes(q))}});
root.addEventListener('click',ev=>{const b=ev.target.closest('[data-action]');if(!b)return;const a=b.dataset.action,id=b.dataset.id;if(a==='forgot-password'){recoveryEmail=root.querySelector('input[name=email]')?.value||'';recoveryStep='request';msg='';login()}else if(a==='recovery-back'){recoveryStep='';recoveryEmail='';msg='';login()}else if(a==='recovery-resend'){run(async()=>{await api('recovery/request',{email:recoveryEmail});msg='If the account exists, a code will be sent. Please wait a minute between requests.'})}else if(a==='workspace'){selected=id;msg='';login()}else if(a==='show-password'){let i=b.parentElement.querySelector('input');i.type=i.type==='password'?'text':'password';b.textContent=i.type==='password'?'Show':'Hide'}else if(a==='menu'){setMobileMenu(!root.querySelector('.sidebar nav')?.classList.contains('open'))}else if(a==='menu-close'){setMobileMenu(false);root.querySelector('.menu-toggle')?.focus()}else if(a==='home'){if(confirmWorkspaceLeave())run(async()=>{view='dashboard';ep=null;intakeId=null;intakeTarget=null;callId=null}).then(()=>window.scrollTo(0,0))}else if(a==='nav'){if(confirmWorkspaceLeave())run(async()=>{view=id}).then(()=>window.scrollTo(0,0))}else if(a==='logout'){if(!confirmWorkspaceLeave())return;run(async()=>{await api('logout',{});selected=me.company.id;me=null;ep=null;ec=null;er=[];chosen.clear();appId=null;appState=null;docCatalog=null;policyItems=[];intakeId=null;intakeInfo=null;intakeCatalog=null;callId=null;callData=null;callCatalog=null;callRows=[];view='dashboard'})}else if(a==='staff-manage'){if(confirmWorkspaceLeave())run(async()=>{adminStaffId=id;view='staff-manage'})}else if(a==='staff-active'){run(async()=>{await api('team/active',{id,active:b.dataset.active==='true'});msg='Account updated.'})}});
root.addEventListener('submit',ev=>{ev.preventDefault();const f=ev.target,d=Object.fromEntries(new FormData(f)),kind=f.dataset.form;if(!kind||kind==='rule-cost'||kind.startsWith('app-')||kind.startsWith('call-')||kind.startsWith('desk-'))return;if(kind==='balance-apply'&&!window.confirm('Reassign the previewed unopened counselling leads? Opened and closed records will remain with their current owners.'))return;run(async()=>{
 if(['company','staff','password'].includes(kind)&&d.password!==d.confirm)throw Error('Passwords do not match');
 if(kind==='recovery-request'){await api('recovery/request',d);recoveryEmail=d.email;recoveryStep='reset';msg='If the account exists, an email code will be sent.'}
 if(kind==='recovery-reset'){await api('recovery/reset',{...d,email:recoveryEmail});recoveryStep='';recoveryEmail='';msg='Password reset. Sign in with your new password.'}
 if(kind==='login'){await api('login',d);me=await api('me');view='dashboard';msg='Signed in.'}
 if(kind==='company'){delete d.confirm;await api('companies',d);const p=await api('workspaces');workspaces=p.companies;view='dashboard';msg='Workspace created.'}
 if(kind==='staff'){delete d.confirm;await api('team',d);msg='Staff account created.'}
 if(kind==='availability-update'){await api('telecalling/availability-update',d);msg='Counsellor availability saved. New assignments updated.'}
 if(kind==='balance-apply'){const r=await api('telecalling/balance-apply',{token:d.token});msg=r.moved+' unopened counselling leads reassigned. Opened and closed records retained.'}
 if(kind==='staff-update'){await api('team/update',{...d,id:adminStaffId});msg='Staff details updated.'}
 if(kind==='staff-reset'){await api('team/reset-password',{...d,id:adminStaffId});msg='Password reset. Previous sessions signed out.'}
 if(kind==='lead'){await api('leads',d);msg='Lead created.'}
 if(kind==='lead-update'){await api('leads/update',{...d,version:Number(d.version)});msg='Stage / owner saved.'}
 if(kind==='config'){await api('config',{stages:d.stages.split('\n').map(x=>x.trim()).filter(Boolean),modules:new FormData(f).getAll('module')});me=await api('me');msg='Workspace settings saved.'}
 if(kind==='password'){await api('password',d);selected=me.company.id;me=null;ep=null;ec=null;er=[];chosen.clear();appId=null;appState=null;docCatalog=null;policyItems=[];intakeId=null;intakeInfo=null;intakeCatalog=null;callId=null;callData=null;callCatalog=null;callRows=[];view='dashboard';msg='Password changed. Sign in again.'}
 })});

// Searchable multi-select: preserve native select values for existing form/API logic.
function multiPicker(values,value,name,id,label){
 const selected=Array.isArray(value)?value:value?[value]:[];
 return '<div class="multi-picker" data-multi><select class="multi-native" name="'+e(name)+'" multiple hidden tabindex="-1" aria-hidden="true">'+values.map(x=>'<option value="'+e(x)+'" '+(selected.includes(x)?'selected':'')+'>'+e(x)+'</option>').join('')+'</select><button type="button" class="multi-trigger" id="'+e(id)+'-control" aria-label="'+label+'" aria-expanded="false" aria-controls="'+e(id)+'-popup"><span class="multi-summary">'+e(selected.length?(selected.length===1?selected[0]:selected.length+' selected'):'Select options')+'</span><span class="multi-chevron" aria-hidden="true"></span></button><div id="'+e(id)+'-popup" class="multi-popup" hidden><div class="multi-search-row"><input type="search" class="multi-search" placeholder="Search options…" aria-label="Search options" autocomplete="off"><button type="button" class="multi-clear">Clear</button></div><div class="multi-options">'+values.map((x,i)=>'<label class="multi-option"><input type="checkbox" data-multi-index="'+i+'" '+(selected.includes(x)?'checked':'')+'><span>'+e(x)+'</span></label>').join('')+'<p class="multi-empty" hidden>No matching options</p></div><div class="multi-footer"><span class="multi-count">'+selected.length+' selected</span><button type="button" class="multi-done">Done</button></div></div></div>';
}
function multiClose(p,focus=false){p.querySelector('.multi-popup').hidden=true;p.querySelector('.multi-trigger').setAttribute('aria-expanded','false');p.classList.remove('multi-open');if(focus)p.querySelector('.multi-trigger').focus()}
function multiSync(p){const s=p.querySelector('.multi-native'),v=[...s.selectedOptions].map(o=>o.value);const summary=p.querySelector('.multi-summary');summary.textContent=v.length?(v.length===1?v[0]:v.length+' selected'):'Select options';summary.title=v.join(', ');p.querySelector('.multi-count').textContent=v.length+' selected';s.dispatchEvent(new Event('input',{bubbles:true}))}
root.addEventListener('click',ev=>{
 const p=ev.target.closest('[data-multi]');document.querySelectorAll('.multi-open').forEach(other=>{if(other!==p)multiClose(other)});
 if(!p)return;
 if(ev.target.closest('.multi-trigger')){const popup=p.querySelector('.multi-popup');if(!popup.hidden){multiClose(p);return}popup.hidden=false;p.classList.add('multi-open');p.querySelector('.multi-trigger').setAttribute('aria-expanded','true');p.querySelector('.multi-search').focus()}
 if(ev.target.closest('.multi-done'))multiClose(p,true);
 if(ev.target.closest('.multi-clear')){p.querySelectorAll('.multi-option input').forEach(x=>x.checked=false);[...p.querySelector('.multi-native').options].forEach(o=>o.selected=false);multiSync(p)}
});
root.addEventListener('input',ev=>{
 const p=ev.target.closest('[data-multi]');if(!p)return;
 if(ev.target.matches('.multi-search')){ev.stopImmediatePropagation();let count=0;const q=ev.target.value.trim().toLowerCase();p.querySelectorAll('.multi-option').forEach(x=>{x.hidden=!x.textContent.toLowerCase().includes(q);if(!x.hidden)count++});p.querySelector('.multi-empty').hidden=!!count}
 if(ev.target.matches('[data-multi-index]')){ev.stopImmediatePropagation();p.querySelector('.multi-native').options[Number(ev.target.dataset.multiIndex)].selected=ev.target.checked;multiSync(p)}
});
root.addEventListener('keydown',ev=>{const p=ev.target.closest('[data-multi]');if(!p)return;if(ev.key==='Escape'){ev.preventDefault();multiClose(p,true)}if(ev.key==='Enter'&&ev.target.matches('.multi-search'))ev.preventDefault()});
document.addEventListener('click',ev=>{if(!ev.target.closest('[data-multi]'))document.querySelectorAll('.multi-open').forEach(p=>multiClose(p))});

window.addEventListener('DOMContentLoaded',()=>{
 if(typeof callerJob!=='function'||typeof intakeView!=='function'||typeof eligibilityView!=='function'||typeof appList!=='function'){root.textContent='CRM interface files did not load. Press Ctrl+F5 to reload the updated workspace.';return}
 boot().catch(err=>{root.textContent='Local CRM could not load: '+err.message});
},{once:true});

async function staffManage(){
 const d=await api('team'),u=d.members.find(x=>x.id===adminStaffId&&x.role==='staff');
 if(!u){view='team';return render()}
 const jobOptions=[['','General staff'],['caller1','Call Centre Staff (First + Second Call)'],['caller2','Call Centre Staff (legacy)'],['counsellor','Counsellor'],['application','Application Staff']];
 const mapid=me.company.id==='mapid'&&me.company.modules.includes('telecalling');
 const liveStaff=mapid&&u.job==='counsellor'?await api('telecalling/availability'):null;
 const jobs=mapid?(await api('telecalling/queue')).leads.filter(l=>l.owner===u.id):[];
 const assigned=mapid?jobs.map(l=>[e(l.name),e(l.service.services.join(', ')||'—'),e(l.work.phase),e(l.work.active?'Pending':workOutcome(l.work.outcome)),'<button class="secondary" data-action="call-open" data-id="'+e(l.id)+'">Open record</button>']):(await api('leads')).leads.filter(l=>l.owner===u.id).map(l=>[e(l.name),e(l.phone),e(l.stage)]);
 shell(h(u.name,'Staff management')+'<button class="secondary" data-action="nav" data-id="team">← Staff accounts</button>'+(liveStaff?card('Current work status',liveStaffStatus(u.id,liveStaff.staff.find(x=>x.id===u.id),true)):'')+card('Account details','<form data-form="staff-update" class="formgrid"><label>Full name<input name="name" required value="'+e(u.name)+'"></label><label>Email<input name="email" type="email" required value="'+e(u.email)+'"></label>'+(me.company.template==='education'?'<label>Department<select name="job">'+opt(jobOptions,u.job||'')+'</select></label>':'')+button('Save account details')+'</form><div class="doc-actions"><span class="pill">'+(u.active?'Active':'Disabled')+'</span><button class="secondary" data-action="staff-active" data-id="'+e(u.id)+'" data-active="'+(!u.active)+'">'+(u.active?'Deactivate':'Activate')+'</button></div>')+card('Assigned records',assigned.length?table(mapid?['Candidate','Services','Department','Work status','Action']:['Candidate','Phone','Stage'],assigned):empty('No assigned records.'))+card('Reset password','<p>This signs the staff member out of all current sessions.</p><form data-form="staff-reset" class="formgrid">'+passwordFields()+button('Reset password')+'</form>'));
}


// Local development only: refresh static changes automatically without losing form edits.
let devVersion='',devRefreshBusy=false;
async function checkDevUpdate(){
 if(devRefreshBusy)return;devRefreshBusy=true;
 try{
  const r=await fetch('/api/dev-version',{cache:'no-store'});if(!r.ok)return;
  const d=await r.json();if(!d.development||!d.version)return;
  if(!devVersion){devVersion=d.version;return}
  if(devVersion===d.version)return;
  const editing=workspaceDirty||loading||(!me&&[...root.querySelectorAll('form input,form textarea')].some(x=>x.value));
  if(editing){if(!document.getElementById('dev-update-notice')){const n=document.createElement('p');n.id='dev-update-notice';n.className='dev-update-notice';n.textContent='Local update ready. Save your changes first; the CRM will refresh automatically.';root.prepend(n)}return}
  // Only simple queue/dashboard views are restored; detailed forms are never auto-reopened.
  if(me&&['dashboard','second-queue'].includes(view))try{sessionStorage.setItem('mapid-dev-reload-view',view)}catch{}
  location.reload()
 }catch{}finally{devRefreshBusy=false}
}
// No local-development polling in the cloud build.

function setMobileMenu(open){
 const nav=root.querySelector('.sidebar nav'),toggle=root.querySelector('.menu-toggle'),backdrop=root.querySelector('.mobile-menu-backdrop');
 if(!nav||!toggle||!backdrop)return;
 nav.classList.toggle('open',open);toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'Close menu':'Open menu');backdrop.hidden=!open;
}
document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&root.querySelector('.sidebar nav.open')){setMobileMenu(false);root.querySelector('.menu-toggle')?.focus()}});
window.matchMedia('(max-width: 700px)').addEventListener('change',ev=>{if(!ev.matches)setMobileMenu(false)});

function staffAvailabilityLabel(status){return ({available:'Available · Working',leave:'On leave',break:'On break',off_work:'Off work'})[status]||'Not started'}
function liveStaffStatusBody(x,details=false){
 if(!x)return '<span class="muted">Checking status…</span>';
 const status=x.active?x.status:'disabled';
 const label=status==='disabled'?'Account disabled':status==='off_work'&&x.shiftStatus==='not_started'?'Not started':staffAvailabilityLabel(status);
 const at=status==='leave'?x.updatedAt:x.shiftUpdatedAt;
 return '<span class="pill live-staff-pill live-status-'+e(status)+'">'+e(label)+'</span>'+(details?'<span class="live-staff-detail">'+x.pending+' pending works</span>'+(at?'<small class="live-staff-time">Since '+e(new Date(at*1000).toLocaleString())+'</small>':''):'');
}
function liveStaffStatus(id,x,details=false){return '<span class="live-staff-status" data-live-staff-id="'+e(id)+'" data-live-detail="'+(details?'yes':'no')+'">'+liveStaffStatusBody(x,details)+'</span>'}
function availabilityPanel(data){
 const tomorrow=new Date(data.today+'T00:00:00Z');tomorrow.setUTCDate(tomorrow.getUTCDate()+1);const min=tomorrow.toISOString().slice(0,10);
 const rows=data.staff.map(x=>'<div class="availability-row"><div><strong>'+e(x.name)+'</strong><div class="availability-meta">'+liveStaffStatus(x.id,x,true)+'</div></div>'+(x.active?'<form data-form="availability-update" class="availability-form"><input type="hidden" name="id" value="'+e(x.id)+'"><label>Admin leave status<select name="status">'+opt([['available','Not on leave'],['leave','On leave']],x.leaveStatus)+'</select></label><label>Return date (optional)<input type="date" name="returnDate" min="'+min+'" value="'+e(x.returnDate)+'" '+(x.leaveStatus==='leave'?'':'disabled')+'></label><button class="primary" type="submit">Save leave status</button></form>':'')+'</div>').join('');
 return '<div id="availability-control">'+card('Counsellor availability','<p class="muted"><span id="availability-sync-state" role="status">Live status · updates automatically</span></p>'+(rows||empty('No counsellors registered.'))+'<p class="muted">Staff control daily work and breaks. Admin manages approved leave. Existing assignments stay in place unless an administrator confirms a transfer.</p>')+'</div>';
}
function balancePanel(plan){
 const rows=plan.staff.map(x=>[e(x.name),liveStaffStatus(x.id,{...x,active:true}),e(x.before),e(x.transferable),e(x.protected),e(x.after)]);
 return '<div id="workload-balance-control">'+card('Counsellor workload balancing',rows.length?table(['Counsellor','Work status','Pending now','Unopened eligible','Protected','After balancing'],rows)+'<p class="muted">'+(plan.moveCount?plan.moveCount+' unopened leads can be reassigned to available counsellors. Opened, closed, off-work and break assignments stay in place.':'No safe transfers pending. Check availability and protected work counts.')+'</p>'+ (plan.availableCount===0?'<p class="review-old">No available counsellors. A counsellor must start or resume work before receiving leads.</p>':'')+'<form data-form="balance-apply"><input type="hidden" name="token" value="'+e(plan.token)+'"><button class="primary" type="submit" '+(!plan.moveCount?'disabled':'')+'>Balance unopened works</button></form>':empty('No active counsellors.'))+'</div>';
}
root.addEventListener('change',ev=>{const form=ev.target.closest('form[data-form="availability-update"]');if(form){form.dataset.leaveDraft='yes';if(ev.target.name==='status'){form.elements.returnDate.disabled=ev.target.value!=='leave';if(form.elements.returnDate.disabled)form.elements.returnDate.value=''}}});
let refreshingAvailability=false;
async function refreshAvailability(){
 if(refreshingAvailability||loading||me?.role!=='admin'||me.company.id!=='mapid'||!['team','dashboard','staff-manage'].includes(view)||(!document.querySelector('[data-live-staff-id]')&&!document.getElementById('availability-control')))return;
 const account=me.id,section=view;refreshingAvailability=true;
 try{
  const data=await api('telecalling/availability');
  if(loading||view!==section||me?.id!==account)return;
  const byId=new Map(data.staff.map(x=>[x.id,x]));
  const paint=()=>{for(const el of document.querySelectorAll('[data-live-staff-id]')){
   const html=liveStaffStatusBody(byId.get(el.dataset.liveStaffId),el.dataset.liveDetail==='yes');if(el.innerHTML!==html)el.innerHTML=html;
  }};
  paint();
  for(const form of document.querySelectorAll('form[data-form="availability-update"]')){
   const x=byId.get(form.elements.id.value);
   if(!x||form.dataset.leaveDraft==='yes'||form.contains(document.activeElement))continue;
   form.elements.status.value=x.leaveStatus;form.elements.returnDate.value=x.returnDate;form.elements.returnDate.disabled=x.leaveStatus!=='leave';
   const tomorrow=new Date(data.today+'T00:00:00Z');tomorrow.setUTCDate(tomorrow.getUTCDate()+1);form.elements.returnDate.min=tomorrow.toISOString().slice(0,10);
  }
  const state=document.getElementById('availability-sync-state');if(state)state.textContent='Live status · updated '+new Date().toLocaleTimeString();
  if(section==='team'&&document.getElementById('workload-balance-control')){
   const plan=await api('telecalling/balance-preview');
   if(loading||view!==section||me?.id!==account)return;
   const node=document.getElementById('workload-balance-control'),html=balancePanel(plan);
   if(node&&node.dataset.refreshMarkup!==html){
    const focused=node.contains(document.activeElement);node.outerHTML=html;const next=document.getElementById('workload-balance-control');next.dataset.refreshMarkup=html;if(focused)next.querySelector('button:not([disabled])')?.focus();
   }
   paint();
  }
 }catch(err){const state=document.getElementById('availability-sync-state');if(state&&me?.id===account&&view===section)state.textContent='Live status refresh failed · retrying automatically';}finally{refreshingAvailability=false}
}
setInterval(()=>{if(!document.hidden)refreshAvailability()},10000);
window.addEventListener('focus',refreshAvailability);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshAvailability()});
