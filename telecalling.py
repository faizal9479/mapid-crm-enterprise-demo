"""Local fictional call-centre workspaces, with shared Second Call and scoped counselling."""
import json,datetime,hashlib
import eligibility as E
SCHEMA="""
CREATE TABLE IF NOT EXISTS call_work_state(lead_id TEXT PRIMARY KEY REFERENCES leads(id),company_id TEXT NOT NULL,owner TEXT NOT NULL,assigned_at INTEGER NOT NULL,opened_at INTEGER,phase TEXT NOT NULL DEFAULT '',outcome TEXT NOT NULL DEFAULT '',completed_at INTEGER);
CREATE INDEX IF NOT EXISTS call_work_owner ON call_work_state(company_id,owner,outcome);
CREATE TABLE IF NOT EXISTS lead_service_interest(company_id TEXT NOT NULL,lead_id TEXT NOT NULL,services TEXT NOT NULL,interest TEXT NOT NULL,PRIMARY KEY(company_id,lead_id));
CREATE TABLE IF NOT EXISTS service_requirements(company_id TEXT NOT NULL,lead_id TEXT NOT NULL REFERENCES leads(id),service TEXT NOT NULL,requirement TEXT NOT NULL,actor TEXT NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(company_id,lead_id,service));
CREATE TABLE IF NOT EXISTS field_verifications(company_id TEXT NOT NULL,lead_id TEXT NOT NULL,actor TEXT NOT NULL,field TEXT NOT NULL,status TEXT NOT NULL,value TEXT NOT NULL,at INTEGER NOT NULL,PRIMARY KEY(company_id,lead_id,actor,field));
CREATE TABLE IF NOT EXISTS call_handoff_snapshots(lead_id TEXT PRIMARY KEY,company_id TEXT NOT NULL,actor TEXT NOT NULL,profile TEXT NOT NULL,at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS call_reviews(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,lead_id TEXT NOT NULL,actor TEXT NOT NULL,lead_version INTEGER NOT NULL,profile_version INTEGER NOT NULL,notes TEXT NOT NULL,differences TEXT NOT NULL,results TEXT NOT NULL,at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS staff_jobs(user_id TEXT PRIMARY KEY REFERENCES users(id),company_id TEXT NOT NULL REFERENCES companies(id),job TEXT NOT NULL CHECK(job IN('caller1','caller2','counsellor')));
CREATE TABLE IF NOT EXISTS call_records(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,lead_id TEXT NOT NULL REFERENCES leads(id),actor TEXT NOT NULL REFERENCES users(id),direction TEXT NOT NULL,outcome TEXT NOT NULL,followup TEXT NOT NULL,note TEXT NOT NULL,answers TEXT NOT NULL,created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS call_record_lead_history ON call_records(company_id,lead_id,created);
CREATE TABLE IF NOT EXISTS counselling_confirmations(company_id TEXT NOT NULL,lead_id TEXT NOT NULL REFERENCES leads(id),lead_version INTEGER NOT NULL,profile_version INTEGER NOT NULL,actor TEXT NOT NULL,snapshot TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(company_id,lead_id,lead_version,profile_version));
CREATE TABLE IF NOT EXISTS call_local_updates(key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS counsellor_shift_state(user_id TEXT PRIMARY KEY REFERENCES users(id),company_id TEXT NOT NULL REFERENCES companies(id),office_day TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN ('working','break','ended')),updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS counsellor_shift_events(id TEXT PRIMARY KEY,company_id TEXT NOT NULL REFERENCES companies(id),user_id TEXT NOT NULL REFERENCES users(id),actor TEXT NOT NULL REFERENCES users(id),office_day TEXT NOT NULL,action TEXT NOT NULL,at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS counsellor_shift_events_day ON counsellor_shift_events(company_id,user_id,office_day,at);
CREATE TABLE IF NOT EXISTS counsellor_availability(user_id TEXT PRIMARY KEY REFERENCES users(id), company_id TEXT NOT NULL REFERENCES companies(id), status TEXT NOT NULL CHECK(status IN ('available','leave')), return_date TEXT NOT NULL DEFAULT '', updated_at INTEGER NOT NULL, updated_by TEXT NOT NULL REFERENCES users(id));
"""
FIELDS={f['canonical_key']:f for f in E.FIELDS}
SERVICES=['Study Abroad','Overseas Jobs','Kerala Homes / KHDC','HR & Recruitment','B2B / Partner Services','MAPID International','Marketing / Business Services','Other']
CALL_SERVICES=SERVICES[:3]
# Retain the client catalog; distinguish a WhatsApp voice call from a message.
CALL_SOURCES=[*FIELDS['c.source']['options'],'WhatsApp Call']
INTEREST=['Interested','Not interested','Follow up / undecided','Not checked']
LEVEL2_FIELDS=['p.whatsapp','c.email','p.dob','p.residence','c.initialCountries','p.sslcStatus','p.plusTwoStatus','p.degreeStatus','p.mastersStatus','p.diplomaStatus','p.gap','p.workYears','p.ielts','p.maxBudgetINR']
QUESTIONS=['e.abroadStudies','e.abroadJob','e.employment','e.jobLocation']
JOBS={'caller1':'Level 1 Telecaller','caller2':'Level 2 Telecaller','counsellor':'Counsellor','application':'Application Staff'}
TRAINING_CALLER_NAMES={'caller1':'Staff Faizal','caller2':'Staff Jamshiya'}
def job(s,u):
 row=s.one('SELECT job FROM staff_jobs WHERE user_id=? AND company_id=?',(u['id'],u['company_id']))
 return row['job'] if row else ('application' if s.one('SELECT 1 FROM application_staff WHERE user_id=? AND company_id=?',(u['id'],u['company_id'])) else '')
def setup(s):
 # Add only fixed fictional training identities. Existing passwords and records unchanged.
 s.db.executescript(SCHEMA)
 if 'phase' not in [r['name'] for r in s.all('PRAGMA table_info(call_work_state)')]:s.db.execute("ALTER TABLE call_work_state ADD COLUMN phase TEXT NOT NULL DEFAULT ''")
 if not s.one("SELECT 1 FROM companies WHERE id='mapid'"):return
 for j,email in [('caller1','caller.mapid@example.invalid'),('caller2','caller2.mapid@example.invalid'),('counsellor','counsellor.mapid@example.invalid')]:
  r=s.one("SELECT id FROM users WHERE company_id='mapid' AND email=?",(email,))
  if not r:
   id,_=s.adduser('mapid',TRAINING_CALLER_NAMES.get(j,'Demo '+JOBS[j]),email,'staff','123123')
   s.db.execute('INSERT INTO staff_jobs VALUES(?,?,?)',(id,'mapid',j))
  elif not s.one('SELECT 1 FROM staff_jobs WHERE user_id=?',(r['id'],)):
   # Do not silently modify an existing unrelated account.
   continue
 # One-time display-name migration: only exact original fictional accounts, never admin-edited names.
 if not s.one("SELECT 1 FROM call_local_updates WHERE key='training-caller-names-v1'"):
  for j,mail in [('caller1','caller.mapid@example.invalid'),('caller2','caller2.mapid@example.invalid')]:
   s.db.execute("UPDATE users SET name=? WHERE company_id='mapid' AND email=? AND name=? AND role='staff' AND EXISTS(SELECT 1 FROM staff_jobs j WHERE j.user_id=users.id AND j.company_id=users.company_id AND j.job=?)",(TRAINING_CALLER_NAMES[j],mail,'Demo '+JOBS[j],j))
  s.db.execute("INSERT INTO call_local_updates VALUES('training-caller-names-v1')")
 s.db.commit()
# Required for counsellor completion, not initial capture. Internal bookkeeping,
# post-eligibility preferences and inapplicable qualifications remain optional.
REQUIRED=['p.whatsapp','c.initialServices','c.initialCountries','e.abroadStudies','e.abroadJob','e.employment','c.email','p.dob','p.nationality','p.residence','p.gender','p.sslcStatus','p.plusTwoStatus','p.degreeStatus','p.mastersStatus','p.diplomaStatus','p.gap','p.workYears','p.ielts','p.germanStatus','p.otherTest','p.budget','p.maxBudgetINR','p.maxTuitionINR']
GROUPS={
 'p.plusTwoStatus':['p.plusTwoBoard','p.plusTwoStream','p.plusTwoYear','p.plusTwoPercent','p.plusTwoEnglish','p.plusTwoMaths'],
 'p.degreeStatus':['p.degree','p.degreeBranch','p.degreeDuration','p.degreeUniversity','p.degreeMode','p.degreeYear','p.degreePercent','p.degreeReported','p.emi','p.moi'],
 'p.mastersStatus':['p.masters','p.mastersBranch','p.mastersDuration','p.mastersUniversity','p.mastersMode','p.mastersYear','p.mastersReported','p.mastersPercent'],
 'p.diplomaStatus':['p.diplomaCourse','p.diplomaDuration','p.diplomaUniversity','p.diplomaYear','p.diplomaReported','p.diplomaPercent']}
FIELDMAP={**FIELDS,**{f['canonical_key']:f for f in E.EXTRA},'service.services':{'heading':'Interested services'},'service.interest':{'heading':'Interest status'}}
UNKNOWN_BLOCKERS=['p.sslcStatus','p.plusTwoStatus','p.degreeStatus','p.mastersStatus','p.diplomaStatus','p.ielts','p.germanStatus','p.budget']
def review_policy():
 conditions=[
  {'field':'e.abroadStudies','value':'Yes','keys':['c.initialPrograms','p.course','p.intakeMonths','p.intakeYear']},
  {'field':'e.abroadJob','value':'Yes','keys':['e.jobLocation']},
  {'field':'p.sslcStatus','value':'Passed','keys':['p.sslcPercent']},
  {'field':'p.gap','positive':True,'keys':['p.gapReason']},
  {'field':'p.workYears','positive':True,'keys':['p.workDetails']},
  {'field':'p.ielts','value':'Result Available','keys':['p.ieltsBand','p.ieltsOverall','p.ieltsLowest']},
  {'field':'p.germanStatus','value':'Result Available','keys':['p.german','p.germanModules']}]
 for k,items in GROUPS.items():
  conditions.append({'field':k,'value':'Passed (Completed)','keys':items})
  conditions.append({'field':k,'value':'Currently Pursuing (Ongoing)','keys':[x for x in items if not x.endswith(('Year','Percent','Reported','English','Maths')) and x not in ('p.emi','p.moi')]})
 return {'base':REQUIRED,'conditions':conditions,'unknownBlockers':UNKNOWN_BLOCKERS}
def required_keys(data):
 policy=review_policy();keys=list(policy['base'])
 for c in policy['conditions']:
  v=data.get(c['field'])
  if (E.finite(v) is not None and E.finite(v)>0) if c.get('positive') else (v==c['value']):keys+=c['keys']
 return list(dict.fromkeys(keys))
# These are the actual inputs read by the executable training rules, not
# a mandatory complete-profile checklist. Cost inputs are conditional.
RULE_INPUTS=[('Minimum academic %','p.degreePercent','Bachelor academic percentage'),('Minimum IELTS overall','p.ieltsOverall','IELTS overall'),('Minimum IELTS each band','p.ieltsLowest','Lowest IELTS band'),('Maximum age','p.dob','Age'),('Minimum budget INR','p.maxBudgetINR','Total budget INR'),('Demo annual tuition INR','p.maxTuitionINR','Annual tuition INR')]
def configured_rules(s,c,dec):
 overrides={r['rule_id']:dec(r['data']) for r in s.all('SELECT * FROM rule_overrides WHERE company_id=?',(c,))}
 return [{**r,**overrides.get(r['Rule ID'],{})} for r in E.DEMO_RULES]
def eligibility_keys(s,c,dec):
 rules=configured_rules(s,c,dec)
 return (['p.degreeStatus'] if rules else [])+[k for criterion,k,label in RULE_INPUTS if any(E.finite(r.get(criterion)) is not None for r in rules)]
def eligibility_missing(s,c,data,dec):
 mapping={label:k for _,k,label in RULE_INPUTS};mapping['Completed bachelor qualification']='p.degreeStatus'
 pending={mapping[x['label']] for r in configured_rules(s,c,dec) for x in E.evaluate(data,r)['checks'] if x['status']=='Missing' and x['label'] in mapping}
 # The original profile may explicitly report an unknown degree outcome.
 if 'unknown' in str(data.get('p.degreeStatus','')).lower():pending.add('p.degreeStatus')
 return [{'key':k,'label':FIELDMAP[k]['heading']} for k in eligibility_keys(s,c,dec) if k in pending]
def missing_fields(data):
 return [{'key':k,'label':FIELDMAP[k]['heading']} for k in required_keys(data) if data.get(k) is None or data.get(k)=='' or data.get(k)==[] or (isinstance(data.get(k),str) and not data[k].strip()) or (k in UNKNOWN_BLOCKERS and 'unknown' in str(data.get(k)).lower())]
CHECKABLE=set(E.EDIT)|{'c.name','c.phone','c.source'}
CHECK_STATES={'not_checked','confirmed','not_applicable','not_provided'}
def values_for_checks(lead,data):
 return {**data,'c.name':lead['name'],'c.phone':lead['phone'],'c.source':lead['source']}
def field_checks(s,u,lead,data,dec):
 values=values_for_checks(lead,data)
 rows=s.all('SELECT * FROM field_verifications WHERE company_id=? AND lead_id=? AND actor=?',(u['company_id'],lead['id'],u['id']))
 return {r['field']:r['status'] for r in rows if r['field'] in CHECKABLE and dec(r['value'])==values.get(r['field'])}
def invalidate_checks(s,c,id,changes):
 for k in changes:
  if k in CHECKABLE:s.db.execute('DELETE FROM field_verifications WHERE company_id=? AND lead_id=? AND field=?',(c,id,k))
def save_checks(s,u,lead,data,checks,need,uid,now,j,dec):
 if checks is None:return
 need(isinstance(checks,dict) and set(checks)<=CHECKABLE and all(isinstance(v,str) and v in CHECK_STATES for v in checks.values()),400,'Invalid manual field verification')
 values=values_for_checks(lead,data);c=u['company_id'];id=lead['id'];prior=field_checks(s,u,lead,data,dec)
 for k,status in checks.items():
  v=values.get(k)
  need(status!='confirmed' or (v is not None and v!='' and v!=[] and (not isinstance(v,str) or bool(v.strip()))),400,'Enter a value before confirming '+FIELDMAP[k]['heading'],k)
  if status==prior.get(k,'not_checked'):continue
  if status=='not_checked':s.db.execute('DELETE FROM field_verifications WHERE company_id=? AND lead_id=? AND actor=? AND field=?',(c,id,u['id'],k))
  else:s.db.execute('INSERT INTO field_verifications VALUES(?,?,?,?,?,?,?) ON CONFLICT(company_id,lead_id,actor,field) DO UPDATE SET status=excluded.status,value=excluded.value,at=excluded.at',(c,id,u['id'],k,status,j(v),now()))
  s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'verification:'+k,j(prior.get(k,'not_checked')),j(status),now()))
def unchecked_required(s,u,lead,data,dec):
 checks=field_checks(s,u,lead,data,dec)
 return [{'key':k,'label':FIELDMAP[k]['heading']} for k in dict.fromkeys(['c.name','c.phone','c.source','c.status','c.category']+required_keys(data)) if checks.get(k)!='confirmed']
def snapshot(lead,data):
 # Only candidate information, not operational statuses or staff metadata.
 return {**{k:v for k,v in data.items() if k.startswith('p.') and k not in ('p.afterCountry','p.afterService','p.remarks') or k in ('c.initialServices','c.initialCountries','c.initialPrograms','c.email','c.category','e.abroadStudies','e.abroadJob','e.employment','e.jobLocation','e.mobile2')},'c.name':lead['name'],'c.phone':lead['phone'],'c.source':lead['source']}
def service_interest(s,c,id,dec):
 row=s.one('SELECT services,interest FROM lead_service_interest WHERE company_id=? AND lead_id=?',(c,id))
 return {'services':dec(row['services']),'interest':row['interest']} if row else {'services':[],'interest':'Not checked'}
def call_attribution(s,c,lead):
 # Staff identity comes only from authenticated call history and current ownership.
 base="SELECT r.actor AS id,u.name,r.created FROM call_records r JOIN users u ON u.id=r.actor AND u.company_id=r.company_id WHERE r.company_id=? AND r.lead_id=?"
 first=s.one(base+" AND r.direction='Intake' AND r.note='First-call interest captured' ORDER BY r.created,r.rowid LIMIT 1",(c,lead['id']))
 second=s.one(base+" AND r.direction='Intake' AND r.note='Level 2: available information saved; detailed validation pending' ORDER BY r.created DESC,r.rowid DESC LIMIT 1",(c,lead['id']))
 opened=s.one(base+" AND r.direction='Opened' AND r.outcome='Second Call opened' ORDER BY r.created DESC,r.rowid DESC LIMIT 1",(c,lead['id']))
 owner=s.one('SELECT id,name FROM users WHERE company_id=? AND id=?',(c,lead['owner']))
 return {'firstCall':dict(first) if first else None,'secondCallSaved':dict(second) if second else None,'secondCallOpened':dict(opened) if opened else None,'assigned':dict(owner) if owner else None}
def service_requirements(s,c,id):
 return {r['service']:r['requirement'] for r in s.all('SELECT service,requirement FROM service_requirements WHERE company_id=? AND lead_id=?',(c,id))}
def get_review(s,u,lead,data,pv,dec):
 c=u['company_id'];id=lead['id'];row=s.one('SELECT * FROM call_handoff_snapshots WHERE company_id=? AND lead_id=?',(c,id));base=dec(row['profile']) if row else {};current=snapshot(lead,data);svc=service_interest(s,c,id,dec);current.update({'service.services':svc['services'],'service.interest':svc['interest']})
 changes=[{'key':k,'label':FIELDMAP[k]['heading'],'before':base[k],'after':current.get(k),'kind':'Mismatch' if k in current else 'Removed'} for k in base if base[k]!=current.get(k)]
 added=[{'key':k,'label':FIELDMAP[k]['heading'],'after':current[k]} for k in current if k not in base] if row else []
 saved=s.one('SELECT * FROM call_reviews WHERE company_id=? AND lead_id=? AND actor=? AND lead_version=? AND profile_version=? ORDER BY at DESC,rowid DESC LIMIT 1',(c,id,u['id'],lead['version'],pv))
 minimal=job(s,u) in ('caller1','caller2') and work_for(s,c,lead)['phase']=='second'
 service=service_interest(s,c,id,dec)
 profile_missing=[] if minimal else missing_fields(data)
 profile_unchecked=[] if minimal else unchecked_required(s,u,lead,data,dec)
 keys=[] if minimal else eligibility_keys(s,c,dec)
 missing=([{'key':'service','label':'Interested service(s)'}] if service['interest']!='Interested' or not service['services'] else []) if minimal else eligibility_missing(s,c,data,dec)
 checked=field_checks(s,u,lead,data,dec) if not minimal else {}
 unchecked=[{'key':k,'label':FIELDMAP[k]['heading']} for k in keys if checked.get(k)!='confirmed' and k not in {x['key'] for x in missing}]
 partial=bool(saved and not minimal and any(x.get('partial') is True for x in dec(saved['results'])))
 saved=saved if partial or (not unchecked and not missing) else None
 return {'baseline':bool(row),'baselineValues':base,'unchecked':unchecked,'changes':changes,'added':added,'missing':missing,'required':['c.name','c.phone','c.source','service'] if minimal else keys,'profileMissing':profile_missing,'profileUnchecked':profile_unchecked,'verified':bool(saved) and not partial,'partial':partial,'results':dec(saved['results']) if saved else [],'notes':saved['notes'] if saved else ''}
def work_rows(s,c,owner=None):
 # Ownership is retained for bookkeeping; active Second Calls are shared by call staff.
 query="""SELECT l.id,l.owner,l.stage,j.job,w.opened_at,w.assigned_at, CASE WHEN COALESCE(w.phase,'')<>'' THEN w.phase WHEN j.job='counsellor' THEN 'counselling' WHEN j.job='caller2' OR l.stage='Qualified' THEN 'second' ELSE 'first' END phase,
 CASE WHEN COALESCE(w.outcome,'')<>'' THEN w.outcome
 WHEN l.stage IN ('Application','Admission') THEN 'ready'
 WHEN j.job IN ('caller1','caller2') AND i.interest='Not interested' THEN 'not_interested'
 ELSE '' END outcome
 FROM leads l LEFT JOIN staff_jobs j ON j.user_id=l.owner AND j.company_id=l.company_id
 LEFT JOIN call_work_state w ON w.lead_id=l.id AND w.company_id=l.company_id AND w.owner=l.owner
 LEFT JOIN lead_service_interest i ON i.lead_id=l.id AND i.company_id=l.company_id WHERE l.company_id=?"""
 args=[c]
 if owner is not None:query+=' AND l.owner=?';args.append(owner)
 return [dict(r) for r in s.all(query,args)]
def shared_second(s,u,lead):
 return job(s,u) in ('caller1','caller2') and lead['company_id']==u['company_id'] and any(r['id']==lead['id'] and r['phase']=='second' and r['job'] in ('caller1','caller2') and not r['outcome'] for r in work_rows(s,u['company_id'],lead['owner']))
def visible_work(s,u):
 rows=work_rows(s,u['company_id'])
 if u['role']=='admin':return rows
 shared=job(s,u) in ('caller1','caller2')
 return [r for r in rows if r['owner']==u['id'] or (shared and r['phase']=='second' and r['job'] in ('caller1','caller2') and not r['outcome'])]
def work_info(row):
 state=row.get('outcome','')
 return {'active':not state,'unread':not state and row.get('opened_at') is None,'outcome':state,'assignedAt':row.get('assigned_at'),'phase':row.get('phase','first')}
def work_summary(rows):
 return {'pending':sum(not x['outcome'] for x in rows),'new':sum(not x['outcome'] and x['opened_at'] is None for x in rows),'closed':sum(bool(x['outcome']) for x in rows)}
def visible_counts(s,u):
 rows=visible_work(s,u)
 return queue_counts(s,u['company_id'],rows,u)
def assign_work(s,c,id,owner,now,seen=False,phase=''):
 t=now()
 s.db.execute("INSERT INTO call_work_state(lead_id,company_id,owner,assigned_at,opened_at,phase,outcome,completed_at) VALUES(?,?,?,?,?,?,'',NULL) ON CONFLICT(lead_id) DO UPDATE SET owner=excluded.owner,assigned_at=excluded.assigned_at,opened_at=excluded.opened_at,phase=excluded.phase,outcome='',completed_at=NULL",(id,c,owner,t,t if seen else None,phase))
def mark_open(s,c,lead,now):
 row=s.one('SELECT owner FROM call_work_state WHERE company_id=? AND lead_id=?',(c,lead['id']))
 if not row or row['owner']!=lead['owner']:assign_work(s,c,lead['id'],lead['owner'],now,True)
 else:s.db.execute('UPDATE call_work_state SET opened_at=COALESCE(opened_at,?) WHERE company_id=? AND lead_id=? AND owner=?',(now(),c,lead['id'],lead['owner']))
def work_for(s,c,lead):
 return work_info(next((r for r in work_rows(s,c,lead['owner']) if r['id']==lead['id']),{}))
def office_today():
 # MAPID India office calendar; independent of server or browser timezone.
 return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5,minutes=30))).date().isoformat()
def counsellor_staff(s,c):
 today=office_today()
 staff=[]
 for row in s.all("""SELECT u.id,u.name,u.active,a.status,a.return_date,a.updated_at,actor.name updated_by,sh.office_day,sh.state,sh.updated_at shift_updated FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id LEFT JOIN counsellor_availability a ON a.user_id=u.id AND a.company_id=u.company_id LEFT JOIN users actor ON actor.id=a.updated_by LEFT JOIN counsellor_shift_state sh ON sh.user_id=u.id AND sh.company_id=u.company_id WHERE u.company_id=? AND j.job='counsellor' ORDER BY u.id""",(c,)):
  leave=row['status']=='leave' and (not row['return_date'] or row['return_date']>today)
  shift=row['state'] if row['office_day']==today else 'not_started'
  status='leave' if leave else {'working':'available','break':'break','ended':'off_work','not_started':'off_work'}[shift]
  staff.append({'id':row['id'],'name':row['name'],'active':bool(row['active']),'status':status,'leaveStatus':'leave' if leave else 'available','shiftStatus':shift,'shiftUpdatedAt':row['shift_updated'] if row['office_day']==today else None,'officeDay':today,'returnDate':row['return_date'] if leave else '', 'updatedAt':row['updated_at'],'updatedBy':row['updated_by']})
 return staff
def available_counsellors(s,c):
 return [r for r in counsellor_staff(s,c) if r['active'] and r['status']=='available']
def can_receive(s,c,id):
 return not any(r['id']==id and (not r['active'] or r['status']!='available') for r in counsellor_staff(s,c))
def shift_state(s,u):
 return next((r for r in counsellor_staff(s,u['company_id']) if r['id']==u['id']),None)
def queue_counts(s,c,rows,u=None):
 return {**work_summary(rows),'phases':{p:work_summary([r for r in rows if r['phase']==p]) for p in ('first','second','counselling')},'availableCounsellors':len(available_counsellors(s,c)),**({'myWorkStatus':shift_state(s,u)} if u and job(s,u)=='counsellor' else {})}
def set_shift(s,c,id,actor,day,state,action,now,uid):
 t=now()
 s.db.execute("INSERT INTO counsellor_shift_state VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET office_day=excluded.office_day,state=excluded.state,updated_at=excluded.updated_at",(id,c,day,state,t))
 s.db.execute("INSERT INTO counsellor_shift_events VALUES(?,?,?,?,?,?,?)",(uid(),c,id,actor,day,action,t))
def choose_staff(s,c,job):
 # Called only inside the BEGIN IMMEDIATE write transaction. Ranking and owner change are atomic.
 rows=work_rows(s,c);counts={}
 for r in rows:
  if not r['outcome']:counts[r['owner']]=counts.get(r['owner'],0)+1
 receivers=s.all("SELECT u.id,u.name FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? AND u.active=1 AND (j.job=? OR (?='callcentre' AND j.job IN ('caller1','caller2')))",(c,job,job))
 if job=='counsellor':receivers=available_counsellors(s,c)
 return min(receivers,key=lambda r:(counts.get(r['id'],0),r['id'])) if receivers else None
def counsellor_balance_plan(s,c):
 # Existing opened/closed work is immutable in this bulk operation.
 staff=[r for r in counsellor_staff(s,c) if r['active']]
 rows=[r for r in work_rows(s,c) if r['phase']=='counselling' and not r['outcome']]
 loads={x['id']:sum(r['owner']==x['id'] for r in rows) for x in staff}
 candidates={x['id']:[] for x in staff}
 # Align the preview with the queue's effective phase and unread state.
 # Legacy assignments may have no work-state row or an empty phase; use positive
 # handoff evidence and exclude any recorded counselling activity for these rows.
 by_id={r['id']:r for r in rows}
 legacy_count=0
 for raw in s.all("""SELECT l.id,l.owner,l.version,l.stage,l.created,
 w.phase,w.opened_at,w.assigned_at,w.outcome,
 EXISTS(SELECT 1 FROM call_records r WHERE r.company_id=l.company_id AND r.lead_id=l.id AND r.direction='Handoff' AND r.outcome='Transferred') transferred,
 (EXISTS(SELECT 1 FROM call_records r WHERE r.company_id=l.company_id AND r.lead_id=l.id AND r.actor=l.owner)
 OR EXISTS(SELECT 1 FROM profile_history h WHERE h.company_id=l.company_id AND h.lead_id=l.id AND h.actor=l.owner)
 OR EXISTS(SELECT 1 FROM call_reviews r WHERE r.company_id=l.company_id AND r.lead_id=l.id AND r.actor=l.owner)
 OR EXISTS(SELECT 1 FROM field_verifications f WHERE f.company_id=l.company_id AND f.lead_id=l.id AND f.actor=l.owner)) counselling_activity
 FROM leads l LEFT JOIN call_work_state w ON w.company_id=l.company_id AND w.lead_id=l.id AND w.owner=l.owner
 WHERE l.company_id=? ORDER BY COALESCE(w.assigned_at,l.created) DESC,l.id""",(c,)):
  r=dict(raw);work=by_id.get(r['id'])
  if not work or r['owner'] not in candidates or work['opened_at'] is not None or r['stage'] in ('Application','Admission'):continue
  if r['phase']!='counselling':
   if r['counselling_activity'] or not (r['stage']=='Counselling' or r['transferred']):continue
   legacy_count+=1
  candidates[r['owner']].append(r)
 transferable={i:len(v) for i,v in candidates.items()}
 before=loads.copy();moves=[]
 receivers=[r['id'] for r in staff if r['status']=='available']
 def move(donor,target):
  row=candidates[donor].pop(0)
  moves.append({'id':row['id'],'version':row['version'],'from':donor,'target':target})
  loads[donor]-=1;loads[target]+=1
 if receivers:
  for donor in loads:
   if any(r['id']==donor and r['status']=='leave' for r in staff):
    while candidates[donor]:move(donor,min(receivers,key=lambda i:(loads[i],i)))
  while len(receivers)>1:
   target=min(receivers,key=lambda i:(loads[i],i))
   donors=[i for i in receivers if i!=target and candidates[i] and loads[i]-loads[target]>1]
   if not donors:break
   move(min(donors,key=lambda i:(-loads[i],i)),target)
 summary=[{'id':r['id'],'name':r['name'],'status':r['status'],'returnDate':r['returnDate'],'before':before[r['id']],'after':loads[r['id']],'transferable':transferable[r['id']],'protected':before[r['id']]-transferable[r['id']]} for r in staff]
 token=hashlib.sha256(json.dumps({'staff':summary,'moves':moves},sort_keys=True).encode()).hexdigest()
 return {'staff':summary,'moves':moves,'moveCount':len(moves),'legacyEligible':legacy_count,'availableCount':len(receivers),'token':token}
def academic_service(s,c,id,dec):
 services=service_interest(s,c,id,dec)['services']
 return not services or any(x in ('Study Abroad','Overseas Jobs') for x in services)
def india_stamp(timestamp):
 return datetime.datetime.fromtimestamp(timestamp,datetime.timezone(datetime.timedelta(hours=5,minutes=30))).strftime('%Y-%m-%d %H:%M:%S IST') if timestamp else ''
def show_value(v):
 return ', '.join(str(x) for x in v) if isinstance(v,list) else json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else '' if v is None else str(v)
def confirmation_snapshot(s,u,lead,data,pv,dec,need,now):
 c=u['company_id'];id=lead['id'];owner=lead['owner']
 reviewer=s.one("SELECT u.id,u.name,u.company_id,u.role FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? AND u.id=? AND j.job='counsellor'",(c,owner))
 need(reviewer and academic_service(s,c,id,dec),409,'Academic counselling confirmation is not available for this service')
 current=work_for(s,c,lead)
 if not current['active']:
  saved=s.one("SELECT snapshot FROM counselling_confirmations WHERE company_id=? AND lead_id=? AND actor=? AND profile_version=? AND lead_version=?",(c,id,owner,pv,lead['version']-1))
  need(current['outcome']=='ready' and saved,409,'No current confirmed counselling snapshot available')
  return dec(saved['snapshot'])
 review=get_review(s,reviewer,lead,data,pv,dec);need(review['verified'] or review['partial'],409,'Save full or partial counsellor verification first')
 sr=s.one('SELECT * FROM call_reviews WHERE company_id=? AND lead_id=? AND actor=? AND lead_version=? AND profile_version=? ORDER BY at DESC,rowid DESC LIMIT 1',(c,id,owner,lead['version'],pv))
 checks=field_checks(s,reviewer,lead,data,dec);values=values_for_checks(lead,data)
 # Explicit customer-facing allowlist; no internal notes, finances, staff remarks or document IDs.
 permitted={'c.name','c.phone','c.email','c.initialCountries','c.initialPrograms','p.whatsapp','p.native','p.district','p.residence','p.address','p.nationality','p.dob','p.gender'}
 permitted|={k for k in FIELDMAP if k.startswith(('p.sslc','p.plusTwo','p.degree','p.masters','p.diploma','p.ielts','p.german'))}
 permitted|={'p.gap','p.gapReason','p.workYears','p.workDetails','p.emi','p.moi','p.otherTest','p.course','p.intakeMonths','p.intakeYear','p.university','c.initialServices','e.abroadStudies','e.abroadJob','e.employment','e.jobLocation'}
 partial=review['partial'] or bool(review.get('profileMissing') or review.get('profileUnchecked'))
 fields=[{'label':FIELDMAP[k]['heading'],'value':show_value(values[k]),'status':'Confirmed by counsellor' if checks.get(k)=='confirmed' else 'Provided · not verified'} for k in FIELDMAP if k in permitted and k in values and values[k] not in (None,'',[]) and (partial or checks.get(k)=='confirmed')]
 pending=list(dict.fromkeys([r['label'] for r in review['missing']+review['unchecked']+review.get('profileMissing',[])+review.get('profileUnchecked',[])])) if partial else []
 # Phone target is never inferred from country of residence.
 out={'reference':id[:8].upper()+'-V'+str(pv),'name':lead['name'],'reviewer':reviewer['name'],'verifiedAt':india_stamp(sr['at']),'services':service_interest(s,c,id,dec)['services'],'recipient':data.get('p.whatsapp') or lead['phone'],'fields':fields,'partial':partial,'pending':pending,'disclaimer':('Partial counselling record. Unverified or unavailable details remain pending; training eligibility results are not an admission decision. ' if partial else 'Candidate-provided details manually cross-checked during counselling. ')+'This does not authenticate certificates, approve admission, eligibility or visas. Please report corrections before proceeding.'}
 s.db.execute('INSERT INTO counselling_confirmations VALUES(?,?,?,?,?,?,?) ON CONFLICT(company_id,lead_id,lead_version,profile_version) DO UPDATE SET actor=excluded.actor,snapshot=excluded.snapshot,created=excluded.created',(c,id,lead['version'],pv,owner,json.dumps(out,ensure_ascii=False),now()))
 return out
def confirmation_files(out):
 import base64,textwrap
 partial=out.get('partial',False);title='Application document summary' if out.get('application') else 'Partial counselling summary' if partial else 'Counselling confirmation'
 message='MAPID | '+title+'\nDear '+out['name']+',\n'+('Here are the available details collected so far. Some information is still pending verification.' if partial else 'We have cross-checked the details you shared.')+'\nReference: '+out['reference']+'\nServices: '+', '.join(out['services'])+'\nPrepared by: '+out['reviewer']+'\n'+out['verifiedAt']+'\n'
 for f in out['fields']:
  detail=f['label']+': '+f['value']+(' ('+f['status']+')' if partial else '')+'\n'
  if len(message)+len(detail)>1400:
   message+='See the PDF for remaining details.\n';break
  message+=detail
 message+='Please review the PDF and tell us about any corrections.\n'+out['disclaimer']
 lines=['MAPID | '+title.upper(),'Reference: '+out['reference'],'Candidate: '+out['name'],'Prepared by: '+out['reviewer'],'Date: '+out['verifiedAt'],'Services: '+', '.join(out['services']),'','AVAILABLE PROFILE DETAILS' if partial else 'CONFIRMED PROFILE DETAILS']
 for f in out['fields']:lines.extend(textwrap.wrap(f['label']+': '+f['value']+(' ['+f['status']+']' if partial else ''),width=72,replace_whitespace=True) or [''])
 if out.get('pending'):
  lines+=['','PENDING INFORMATION / VERIFICATION']
  for label in out['pending']:lines.extend(textwrap.wrap('- '+label,width=72))
 lines+=['']+textwrap.wrap(out['disclaimer'],width=72)
 txt='\n'.join(lines)+'\n'
 # Portable PDF using PDF standard font. Non-Western scripts retain exact text in
 # TXT and on-screen print preview, rather than replacing characters with question marks.
 normalize=lambda v:v.replace('–','-').replace('—','-').replace('’',"'").replace('·',' / ')
 lines=[normalize(v) for v in lines]
 try:encoded=[v.encode('cp1252') for v in lines]
 except UnicodeEncodeError:pdf=None
 else:
  objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
  kids=[]
  for start in range(0,len(encoded),43):
   page=4+len(kids)*2;stream=page+1;kids.append(str(page)+' 0 R')
   commands=[b'0.06 0.15 0.27 rg 0 804 595 38 re f',(b'BT /F1 12 Tf 1 1 1 rg 40 816 Td (MAPID - APPLICATION SUMMARY) Tj ET' if out.get('application') else b'BT /F1 12 Tf 1 1 1 rg 40 816 Td (MAPID - COUNSELLING SUMMARY) Tj ET'),b'BT /F1 10 Tf 0.1 0.18 0.27 rg 40 778 Td 16 TL']
   for line in encoded[start:start+43]:
    safe=line.replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')
    commands.append(b'('+safe+b') Tj T*')
   commands.append(b'ET');raw=b'\n'.join(commands)
   objects.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {stream} 0 R >>'.encode(),b'<< /Length '+str(len(raw)).encode()+b' >>\nstream\n'+raw+b'\nendstream'])
  objects[1]=('<< /Type /Pages /Kids ['+' '.join(kids)+'] /Count '+str(len(kids))+' >>').encode()
  blob=bytearray(b'%PDF-1.4\n');offset=[0]
  for i,obj in enumerate(objects,1):offset.append(len(blob));blob.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
  x=len(blob);blob.extend(('xref\n0 '+str(len(offset))+'\n0000000000 65535 f \n'+''.join('%010d 00000 n \n'%n for n in offset[1:])+'trailer\n<< /Size '+str(len(offset))+' /Root 1 0 R >>\nstartxref\n'+str(x)+'\n%%EOF\n').encode())
  pdf=base64.b64encode(blob).decode()
 return {**out,'message':message,'text':txt,'pdf':pdf,'filename':'MAPID-confirmation-'+out['reference']}
def admin_export(s,c,b,need,dec):
 import applications as A,base64
 zone=datetime.timezone(datetime.timedelta(hours=5,minutes=30))
 def date(v):
  need(isinstance(v,str),400,'Invalid date')
  if not v:return None
  try:d=datetime.date.fromisoformat(v)
  except ValueError:need(False,400,'Invalid date')
  need(d.isoformat()==v,400,'Use YYYY-MM-DD')
  return d
 start=date(b.get('from',''));end=date(b.get('to',''));need(not start or not end or start<=end,400,'From date must not be after To date')
 basis=b.get('basis','created');need(basis in ('created','activity'),400,'Invalid date basis')
 phase=b.get('phase','');need(phase in ('','first','second','counselling'),400,'Invalid department')
 service=b.get('service','');need(service in ('',*SERVICES),400,'Invalid service')
 def in_range(ts):
  if not ts:return False
  d=datetime.datetime.fromtimestamp(ts,zone).date()
  return (not start or d>=start) and (not end or d<=end)
 work={r['id']:r for r in work_rows(s,c)};members={r['id']:r['name'] for r in s.all('SELECT id,name FROM users WHERE company_id=?',(c,))}
 calls=[dict(r) for r in s.all('SELECT * FROM call_records WHERE company_id=? ORDER BY created',(c,))]
 reviews=[dict(r) for r in s.all('SELECT * FROM call_reviews WHERE company_id=? ORDER BY at',(c,))]
 history=[dict(r) for r in s.all('SELECT * FROM profile_history WHERE company_id=? ORDER BY at',(c,))]
 checks=[dict(r) for r in s.all('SELECT * FROM field_verifications WHERE company_id=? ORDER BY at',(c,))]
 activity={r['lead_id'] for r in calls if in_range(r['created'])}|{r['lead_id'] for r in reviews+history+checks if in_range(r['at'])}|{r['lead_id'] for r in s.all('SELECT lead_id,updated FROM service_requirements WHERE company_id=?',(c,)) if in_range(r['updated'])}
 fields=list(E.EDIT)
 sheets={'Summary':[['Filter','Value'],['Date basis',basis],['From',str(start or 'All')],['To',str(end or 'All')],['Department',phase or 'All'],['Service',service or 'All']],
 'Leads':[['Candidate ID','Name','Mobile','Source','Created (IST)','Services','Interest','Stage','Work phase','Outcome','Assigned staff','First call by','Second call opened by','Second call saved by','Counsellor review by']],
 'Profiles':[['Candidate ID','Name','Profile version']+[FIELDMAP[k]['heading']+' ['+k+']' for k in fields]],
 'Call history':[['Candidate ID','Staff','Direction','Outcome','Follow up','Notes','Answers','Date (IST)']],
 'Field verifications':[['Candidate ID','Staff','Field','Status','Value','Date (IST)']],
 'Counsellor reviews':[['Candidate ID','Staff','Lead version','Profile version','Notes','Differences','Training results','Date (IST)']],
 'Profile history':[['Candidate ID','Staff','Field','Previous','New','Date (IST)']],
 'Service requirements':[['Candidate ID','Service','Requirement','Staff','Date (IST)']]}
 selected=set();owner_job={r['user_id']:r['job'] for r in s.all('SELECT user_id,job FROM staff_jobs WHERE company_id=?',(c,))}
 for lead in s.all('SELECT * FROM leads WHERE company_id=? ORDER BY created DESC',(c,)):
  id=lead['id'];w=work[id];svc=service_interest(s,c,id,dec)
  if phase and w['phase']!=phase or service and service not in svc['services']:continue
  if (start or end) and not (in_range(lead['created']) or basis=='activity' and id in activity):continue
  selected.add(id);a=call_attribution(s,c,lead);name=lambda k:(a.get(k) or {}).get('name','')
  prior=next((r for r in reversed(reviews) if r['lead_id']==id and owner_job.get(r['actor'])=='counsellor'),None)
  sheets['Leads'].append([id,lead['name'],lead['phone'],lead['source'],india_stamp(lead['created']),', '.join(svc['services']),svc['interest'],lead['stage'],w['phase'],w['outcome'] or 'Pending',members.get(lead['owner'],'') ,name('firstCall'),name('secondCallOpened'),name('secondCallSaved'),members.get(prior['actor'],'') if prior else ''])
  p=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,id));data=dec(p['data']) if p else {}
  sheets['Profiles'].append([id,lead['name'],p['version'] if p else 0]+[show_value(data.get(k)) for k in fields])
 for r in calls:
  if r['lead_id'] in selected:sheets['Call history'].append([r['lead_id'],members.get(r['actor'],'Unknown'),r['direction'],r['outcome'],r['followup'],r['note'],r['answers'],india_stamp(r['created'])])
 for r in checks:
  if r['lead_id'] in selected:sheets['Field verifications'].append([r['lead_id'],members.get(r['actor'],'Unknown'),FIELDMAP.get(r['field'],{}).get('heading',r['field']),r['status'],r['value'],india_stamp(r['at'])])
 for r in reviews:
  if r['lead_id'] in selected and owner_job.get(r['actor'])=='counsellor':sheets['Counsellor reviews'].append([r['lead_id'],members.get(r['actor'],'Unknown'),r['lead_version'],r['profile_version'],r['notes'],r['differences'],r['results'],india_stamp(r['at'])])
 for r in history:
  if r['lead_id'] in selected:sheets['Profile history'].append([r['lead_id'],members.get(r['actor'],'Unknown'),r['field'],r['before_value'],r['after_value'],india_stamp(r['at'])])
 for r in s.all('SELECT * FROM service_requirements WHERE company_id=?',(c,)):
  if r['lead_id'] in selected:sheets['Service requirements'].append([r['lead_id'],r['service'],r['requirement'],members.get(r['actor'],'Unknown'),india_stamp(r['updated'])])
 sheets['Summary'].append(['Matching enquiries',len(selected)])
 return {'xlsx':base64.b64encode(A.workbook(sheets)).decode(),'count':len(selected),'filename':'MAPID-CRM-'+(str(start) if start else 'all')+'-to-'+(str(end) if end else 'all')+'.xlsx'}

def route(s,u,method,action,b,need,strval,uid,now,j,dec,phone):
 c=u['company_id'];s.access(u,'telecalling');s.access(u,'leads');need(s.company(c)['template']=='education',403,'Study abroad workspace required')
 role=job(s,u);callstaff=role in ('caller1','caller2');need(role or u['role']=='admin',403,'Telecalling account required')
 if action=='catalog' and method=='GET':
  return {'services':CALL_SERVICES,**({'allServices':SERVICES} if u['role']=='admin' else {}),'interests':INTEREST,'basicFields':[E.EDIT[k] for k in LEVEL2_FIELDS] if callstaff else [],'sources':CALL_SOURCES,'outcomes':FIELDS['e.callResult']['options'],'statuses':FIELDS['c.status']['options'],'questions':[FIELDS[k] for k in QUESTIONS] if role=='counsellor' else [],'targets':[dict(x) for x in s.all('SELECT u.id,u.name,j.job FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? AND u.active=1 ORDER BY u.name',(c,)) if (callstaff or u['role']=='admin') and (x['job']!='counsellor' or can_receive(s,c,x['id']))]}
 if action=='counts' and method=='GET':
  rows=visible_work(s,u)
  result=visible_counts(s,u)
  if u['role']=='admin':
   result['staff']=[{**dict(x),**work_summary([r for r in rows if r['owner']==x['id']])} for x in s.all('SELECT u.id,u.name,j.job,u.active FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? ORDER BY j.job,u.name',(c,))]
  return result
 if action=='queue' and method=='GET':
  rows=[];work=visible_work(s,u);by_id={r['id']:work_info(r) for r in work}
  for lead in s.all('SELECT l.*,u.name owner_name FROM leads l JOIN users u ON u.id=l.owner AND u.company_id=l.company_id WHERE l.company_id=? ORDER BY l.created DESC',(c,)):
   if lead['id'] not in by_id:continue
   p=s.one('SELECT data FROM profiles WHERE lead_id=? AND company_id=?',(lead['id'],c));data=dec(p['data']) if p else {}
   last=s.one('SELECT outcome,followup,created FROM call_records WHERE company_id=? AND lead_id=? AND direction<>? ORDER BY created DESC,rowid DESC LIMIT 1',(c,lead['id'],'Opened'))
   rows.append({**dict(lead),'original_status':data.get('c.status',''),'last_call':dict(last) if last else None,'followup':data.get('c.follow',''),'service':service_interest(s,c,lead['id'],dec),'attribution':call_attribution(s,c,lead),'work':by_id[lead['id']]})
  return {'leads':rows,'counts':queue_counts(s,c,work,u)}
 if action=='admin-export':
  need(u['role']=='admin' and method=='POST',403,'Company administrator required');s.access(u,'reports')
  result=admin_export(s,c,b,need,dec);s.log(u,'Filtered CRM Excel exported ('+str(result['count'])+' enquiries)',c);return result
 if action=='work-status':
  need(role=='counsellor',403,'Counsellor account required')
  current=shift_state(s,u);need(current and current['active'],403,'Active counsellor account required')
  if method=='GET':return current
  need(method=='POST',405,'Method not allowed')
  need(set(b)=={'action'},400,'Only your own work status may be changed')
  action=b.get('action');need(isinstance(action,str) and action in ('start','break','resume','end'),400,'Invalid work action')
  need(current['leaveStatus']!='leave',409,'You are on approved leave; contact your administrator')
  before=current['shiftStatus'];target={'start':'working','resume':'working','break':'break','end':'ended'}[action]
  allowed={'start':('not_started','ended'),'break':('working',),'resume':('break',),'end':('working','break')}[action]
  if before==target:return current
  need(before in allowed,409,'Your work status changed. Refresh and select the correct action.')
  set_shift(s,c,u['id'],u['id'],current['officeDay'],target,action,now,uid)
  s.log(u,'Counsellor work status: '+action,u['id'])
  return shift_state(s,u)
 if action in ('availability','availability-update'):
  need(u['role']=='admin',403,'Company admin required');s.access(u,'team')
  if action=='availability':
   need(method=='GET',405,'Method not allowed')
   rows=work_rows(s,c)
   return {'today':office_today(),'staff':[{**r,'pending':sum(x['owner']==r['id'] and not x['outcome'] for x in rows)} for r in counsellor_staff(s,c)]}
  need(method=='POST',405,'Method not allowed')
  id=b.get('id');status=b.get('status');date=b.get('returnDate','')
  need(any(r['id']==id and r['active'] for r in counsellor_staff(s,c)),404,'Active counsellor not found')
  need(status in ('available','leave') and isinstance(date,str),400,'Select a valid availability status')
  if status=='available':date=''
  if date:
   try:parsed=datetime.date.fromisoformat(date).isoformat()
   except ValueError:parsed=''
   need(parsed==date and date>office_today(),400,'Return date must be after today (India office time)')
  s.db.execute("INSERT INTO counsellor_availability VALUES(?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET status=excluded.status,return_date=excluded.return_date,updated_at=excluded.updated_at,updated_by=excluded.updated_by",(id,c,status,date,now(),u['id']))
  if status=='leave':
   current=next(r for r in counsellor_staff(s,c) if r['id']==id)
   if current['shiftStatus'] in ('working','break'):set_shift(s,c,id,u['id'],current['officeDay'],'ended','admin_leave',now,uid)
  s.log(u,'Counsellor availability: '+status+(' until '+date if date else ''),id)
  return {'ok':True}
 if action in ('balance-preview','balance-apply'):
  need(u['role']=='admin',403,'Company admin required');s.access(u,'team')
  plan=counsellor_balance_plan(s,c)
  if action=='balance-preview':
   need(method=='GET',405,'Method not allowed');return {k:v for k,v in plan.items() if k!='moves'}
  need(method=='POST',405,'Method not allowed')
  need(b.get('token')==plan['token'],409,'Workload changed. Reopen Staff accounts to preview again.')
  for move in plan['moves']:
   route(s,u,'POST','reassign',{'id':move['id'],'version':move['version'],'target':move['target'],'reason':'Admin balanced unopened counselling workload'},need,strval,uid,now,j,dec,phone)
  return {'moved':plan['moveCount'],'staff':plan['staff']}
 need(method=='POST',405,'Method not allowed')
 if action=='intake':
  import intake as I
  need(role in ('caller1','caller2','counsellor') or u['role']=='admin',403,'Call role required')
  id=b.get('id');lead=s.scopedlead(u,strval(id)) if id else None
  if callstaff:role='caller2' if lead and work_for(s,c,lead)['phase']=='second' else 'caller1'
  need(lead or role=='caller1' or u['role']=='admin',403,'Only first call creates new enquiries')
  if lead and role=='counsellor':need(work_for(s,c,lead)['active'],409,'Counselling already submitted')
  services=b.get('services');interest=b.get('interest')
  allowed=set(CALL_SERVICES)|set(service_interest(s,c,id,dec)['services'] if lead else [])
  need(isinstance(services,list) and all(isinstance(x,str) and x in allowed for x in services) and len(set(services))==len(services),400,'Select an available call-centre service')
  minimal=role=='caller1' or u['role']=='admin'
  need(interest in INTEREST and (interest!='Interested' or services),400,'Choose at least one interested service')
  if minimal:need(interest in ('Interested','Not interested'),400,'Choose whether the customer is interested')
  if role=='caller2' and b.get('send') is True:need(interest=='Interested' and services,400,'Select Interested and at least one service before sending to counsellor')
  p=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,id)) if lead else None
  data=dec(p['data']) if p else {}
  data.setdefault('c.status',FIELDS['c.status']['options'][0]);data.setdefault('c.category',FIELDS['c.category']['options'][0])
  for k,field in [('p.whatsapp','whatsapp'),('c.follow','followup'),('e.remarks','remarks')]:
   if not minimal and field in b and k in E.EDIT:data[k]=b[field]
  if role=='caller2':
   basic=b.get('basic',{});need(isinstance(basic,dict) and set(basic)<=set(LEVEL2_FIELDS),400,'Invalid basic profile fields');data.update(basic)
  # Older callers that omit source remain compatible. The new UI always asks explicitly.
  source=b.get('source',lead['source'] if lead else ('Telecalling Team' if role=='caller1' else 'Source Unknown – To Verify'))
  need(isinstance(source,str) and (source in CALL_SOURCES or (lead and source==lead['source'])),400,'Select a valid original lead source')
  out=I.route(s,u,'POST','save',{'id':id,'name':b.get('name'),'phone':b.get('phone'),'source':source,'leadVersion':b.get('leadVersion'),'profileVersion':b.get('profileVersion'),'data':data},need,strval,phone,uid,now,j,dec)
  savedlead=s.scopedlead(u,out['id']);
  if not lead:assign_work(s,c,out['id'],savedlead['owner'],now,True,'first')
  elif role:mark_open(s,c,savedlead,now)
  prev=service_interest(s,c,out['id'],dec);new={'services':services,'interest':interest}
  s.db.execute('INSERT INTO lead_service_interest VALUES(?,?,?,?) ON CONFLICT(company_id,lead_id) DO UPDATE SET services=excluded.services,interest=excluded.interest',(c,out['id'],j(services),interest))
  if new!=prev:s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,out['id'],u['id'],'service_interest',j(prev),j(new),now()))
  if 'requirements' in b:
   need(role=='caller2',403,'Second-call staff only')
   req=b['requirements'];need(isinstance(req,dict) and set(req)<=set(services) and all(isinstance(v,str) and len(v)<=2000 for v in req.values()),400,'Invalid service requirements')
   old=service_requirements(s,c,out['id'])
   for key,value in req.items():
    value=value.strip()
    if old.get(key,'')!=value:
     s.db.execute('INSERT INTO service_requirements VALUES(?,?,?,?,?,?) ON CONFLICT(company_id,lead_id,service) DO UPDATE SET requirement=excluded.requirement,actor=excluded.actor,updated=excluded.updated',(c,out['id'],key,value,u['id'],now()))
     s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,out['id'],u['id'],'requirement:'+key,j(old.get(key,'')),j(value),now()))
  if minimal:s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,out['id'],u['id'],'Intake',interest,'','First-call interest captured',j({'services':services}),now()))
  if role=='caller2':s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,out['id'],u['id'],'Intake',interest,'','Level 2: available information saved; detailed validation pending',j({}),now()))
  s.log(u,'Service interest saved',out['id'])
  if role=='caller1' and b.get('send') is True and interest=='Interested':
   if not choose_staff(s,c,'callcentre'):return {**out,'sent':False,'waiting':True}
   updated=s.scopedlead(u,out['id']);return {**out,**route(s,u,'POST','handoff',{'id':out['id'],'version':updated['version'],**({'target':u['id'],'reason':'First call completed; handling second call personally'} if callstaff else {})},need,strval,uid,now,j,dec,phone),'sent':True}
  if role=='caller2' and b.get('send') is True and interest=='Interested':
   if not choose_staff(s,c,'counsellor'):return {**out,'sent':False,'waiting':True}
   updated=s.scopedlead(u,out['id']);profile=s.one('SELECT version FROM profiles WHERE company_id=? AND lead_id=?',(c,out['id']))
   return {**out,**route(s,u,'POST','handoff',{'id':out['id'],'version':updated['version'],'profileVersion':profile['version'],'target':b.get('target'),'availableOnly':True},need,strval,uid,now,j,dec,phone),'sent':True}
  return {**out,'closed':role in ('caller1','caller2') and interest=='Not interested'}
 id=strval(b.get('id'));lead=s.scopedlead(u,id)
 if callstaff:role='caller2' if work_for(s,c,lead)['phase']=='second' else 'caller1'
 p=s.one('SELECT * FROM profiles WHERE lead_id=? AND company_id=?',(id,c));data=dec(p['data']) if p else {};pv=p['version'] if p else 0
 if action=='confirmation':
  need(role=='counsellor' or u['role']=='admin',403,'Counsellor or administrator required')
  result=confirmation_files(confirmation_snapshot(s,u,lead,data,pv,dec,need,now));s.log(u,'Counselling confirmation prepared',id);return result
 if action=='detail':
  if role:mark_open(s,c,lead,now)
  history=[dict(r) for r in s.all('SELECT r.direction,r.outcome,r.followup,r.note,r.answers,r.created,u.name actor FROM call_records r JOIN users u ON u.id=r.actor WHERE r.company_id=? AND r.lead_id=? ORDER BY r.created DESC,r.rowid DESC',(c,id))]
  prior=s.one('SELECT r.*,u.name reviewer FROM call_reviews r JOIN users u ON u.id=r.actor WHERE r.company_id=? AND r.lead_id=? ORDER BY r.at DESC,r.rowid DESC LIMIT 1',(c,id))
  completed={'reviewer':prior['reviewer'],'at':prior['at'],'notes':prior['notes'],'changes':dec(prior['differences']),'results':dec(prior['results']),'profileChanged':prior['profile_version']!=pv} if prior else None
  verified_fields=[{**dict(r),'label':FIELDMAP.get(r['field'],{}).get('heading',r['field']),'current':dec(r['value'])==values_for_checks(lead,data).get(r['field'])} for r in s.all('SELECT f.field,f.status,f.value,f.at,u.name actor FROM field_verifications f JOIN users u ON u.id=f.actor WHERE f.company_id=? AND f.lead_id=? ORDER BY f.at DESC',(c,id))] if u['role']=='admin' else []
  return {'verifiedFields':verified_fields,'lead':dict(lead),'profile':data,'profileVersion':pv,'history':history,'service':service_interest(s,c,id,dec),'review':get_review(s,u,lead,data,pv,dec) if role in ('caller2','counsellor') else None,'requirements':service_requirements(s,c,id),'attribution':call_attribution(s,c,lead),'completedReview':completed,'work':work_for(s,c,lead)}
 if action=='reassign':
  need(u['role']=='admin',403,'Company admin required');work=work_for(s,c,lead);need(work['active'],409,'Completed work cannot be reassigned')
  need(type(b.get('version')) is int and b['version']==lead['version'],409,'Record changed; reload')
  target=b.get('target');t=s.one('SELECT u.id,u.name,j.job FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? AND u.id=? AND u.active=1',(c,target))
  need(t and ((work['phase']=='counselling' and t['job']=='counsellor') or (work['phase'] in ('first','second') and t['job'] in ('caller1','caller2'))),403,'Select active staff for this department')
  need(can_receive(s,c,target),409,'Counsellor is not available; choose staff who have started work')
  need(target!=lead['owner'],400,'Already assigned to this staff member')
  s.db.execute('UPDATE leads SET owner=?,version=version+1 WHERE company_id=? AND id=?',(target,c,id));assign_work(s,c,id,target,now,phase=work['phase'])
  s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'c.owner',j(lead['owner']),j(target),now()))
  s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'Handoff','Reassigned by admin','',strval(b.get('reason'),300),j({}),now()));s.log(u,'Admin reassigned work',id);return {'ok':True}
 if action=='opened':
  need(role,403,'Staff account required');work=work_for(s,c,lead);mark_open(s,c,lead,now)
  if work['phase']=='second' and work['active'] and callstaff:
   s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'Opened','Second Call opened','','Opened lead from shared queue',j({}),now()))
   s.log(u,'Second call opened',id)
  return {'ok':True}
 if action=='complete':
  need(role=='counsellor',403,'Counsellor required');need(work_for(s,c,lead)['active'],409,'Counselling already submitted')
  need(type(b.get('version')) is int and b['version']==lead['version'] and type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Record changed; reload')
  outcome=b.get('outcome');need(outcome in ('ready','cancelled'),400,'Choose counselling outcome')
  partial=False
  if outcome=='ready' and academic_service(s,c,id,dec):partial=confirmation_snapshot(s,u,lead,data,pv,dec,need,now).get('partial',False)
  note=b.get('note','');need(isinstance(note,str) and len(note)<=1000,400,'Invalid notes')
  mark_open(s,c,lead,now)
  s.db.execute('UPDATE call_work_state SET outcome=?,completed_at=? WHERE company_id=? AND lead_id=? AND owner=?',(outcome,now(),c,id,u['id']))
  stages=dec(s.company(c)['stages']);service=service_interest(s,c,id,dec)
  stage='Application' if outcome=='ready' and ('Study Abroad' in service['services'] or 'Overseas Jobs' in service['services']) and 'Application' in stages else lead['stage']
  s.db.execute('UPDATE leads SET stage=?,version=version+1 WHERE company_id=? AND id=? AND owner=?',(stage,c,id,u['id']))
  s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'Counselling',('Ready for next department · details pending' if partial else 'Ready for next department') if outcome=='ready' else 'Cancelled','',note,j({}),now()))
  if outcome=='ready':
   import application_desk as D
   D.enqueue(s,c,id,u['id'],now)
  s.log(u,'Counselling '+outcome+(' · details pending' if partial else ''),id);return {'ok':True,'partial':partial}
 if role=='counsellor':need(work_for(s,c,lead)['active'],409,'Counselling already submitted')
 if action=='record':
  need(type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Profile changed; reopen lead')
  direction=b.get('direction');outcome=b.get('outcome');status=b.get('status');need(direction in ('Incoming','Outgoing') and outcome in FIELDS['e.callResult']['options'] and status in FIELDS['c.status']['options'],400,'Choose original call outcome and status')
  follow=b.get('followup','');need(isinstance(follow,str));date=datetime.date.fromisoformat(follow) if follow else None
  note=strval(b.get('note'),1000);answers=b.get('answers');need(isinstance(answers,dict) and set(answers)<=set(QUESTIONS),400,'Invalid script answers')
  new=E.validate({**data,**answers,'e.callResult':outcome,'c.status':status,'c.follow':follow,'e.callRemarks':note,'e.lastCallDate':datetime.date.today().isoformat()})
  invalidate_checks(s,c,id,[k for k in set(data)|set(new) if data.get(k)!=new.get(k)])
  for k in set(data)|set(new):
   if data.get(k)!=new.get(k):s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],k,j(data.get(k)),j(new.get(k)),now()))
  s.db.execute('INSERT INTO profiles VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data,version=excluded.version',(id,c,j(new),pv+1))
  s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],direction,outcome,follow,note,j(answers),now()));s.log(u,'Call outcome recorded',id);return {'ok':True}
 if action=='verify':
  need(role in ('caller2','counsellor'),403,'Reviewer required');need(role=='caller2' or not service_interest(s,c,id,dec)['services'] or any(x in ('Study Abroad','Overseas Jobs') for x in service_interest(s,c,id,dec)['services']),409,'Academic validation does not apply to this service')
  need(type(b.get('version')) is int and b['version']==lead['version'] and type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Record changed; reload')
  review=get_review(s,u,lead,data,pv,dec)
  mode=b.get('mode','full');need(mode in ('full','partial','auto'),400,'Choose full, partial or available-information review')
  need(mode=='full' or role=='counsellor',403,'Only counsellors can save partial verification')
  if mode=='auto':
   has_call=s.one("SELECT 1 FROM call_records WHERE company_id=? AND lead_id=? AND actor=? AND direction IN('Incoming','Outgoing')",(c,id,u['id']))
   mode='partial' if review['missing'] or review['unchecked'] or not has_call else 'full'
  if mode=='full':
   need(not review['missing'],409,'Provide the minimum information used by the configured eligibility rules, or use the available-information check',review['missing'][0]['key'] if review['missing'] else None)
   need(not review['unchecked'],409,'Confirm the available eligibility inputs, or use the available-information check',review['unchecked'][0]['key'] if review['unchecked'] else None)
  need(b.get('confirmed') is True,400,'Confirm candidate cross-check','confirmed')
  if mode=='full':need(s.one("SELECT 1 FROM call_records WHERE company_id=? AND lead_id=? AND actor=? AND direction IN('Incoming','Outgoing')",(c,id,u['id'])),409,'Record your call first','call-record')
  notes=strval(b.get('notes'),1000)
  if role=='caller2':
   save_checks(s,u,lead,data,{k:'confirmed' for k in ('c.name','c.phone','c.source')},need,uid,now,j,dec)
   s.db.execute('INSERT INTO call_reviews VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],lead['version'],pv,notes,j(review['changes']),j([]),now()));s.log(u,'Level 2 minimum cross-check completed',id);return {'ok':True}
  # Partial and full reviews use the same approved-for-training-only rules.
  # A provisional result NEVER changes individual field verification or claims admission.
  overrides={r['rule_id']:dec(r['data']) for r in s.all('SELECT * FROM rule_overrides WHERE company_id=?',(c,))}
  results=[]
  for original in E.DEMO_RULES:
   r={**original,**overrides.get(original['Rule ID'],{})};result=dict(id=r['Rule ID'],country=r['Country'],programme=r['Programme / pathway'],**E.evaluate(data,r))
   if mode=='partial':
    result['partial']=True;result['trainingStatus']=result['status']
    result['status']={'Eligible (test)':'Provisional · criteria met (unverified)','Not eligible':'Provisional · criterion not met','Insufficient information':'Insufficient information · pending','Manual review required':'Provisional · manual review required'}.get(result['status'],'Provisional · pending verification')
   results.append(result)
  if mode=='partial':
   if not results:results=[{'partial':True,'country':'—','programme':'No configured training rules','status':'Pending verification','checks':[]}]
   s.db.execute('INSERT INTO call_reviews VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],lead['version'],pv,notes,j(review['changes']),j(results),now()))
   s.log(u,'Partial counselling review saved; provisional training eligibility evaluated',id);return {'ok':True,'partial':True,'results':results}
  s.db.execute('INSERT INTO call_reviews VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],lead['version'],pv,notes,j(review['changes']),j(results),now()));s.log(u,'Counsellor cross-check and training eligibility completed',id)
  return {'ok':True}
 if action=='handoff':
  target=b.get('target')
  available=role=='caller2' and b.get('availableOnly') is True
  automatic=not target and (role=='caller1' or available or (u['role']=='admin' and lead['owner']==u['id']))
  if automatic:
   nextstaff=choose_staff(s,c,'counsellor' if available else 'callcentre')
   need(nextstaff,409,'No active receiving staff account; save and ask your administrator');target=nextstaff['id']
  t=s.one('SELECT u.id,u.name,j.job FROM users u JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? AND u.id=? AND u.active=1',(c,target))
  need(t and ((role=='caller1' and t['job'] in ('caller1','caller2')) or (role=='caller2' and t['job']=='counsellor') or u['role']=='admin'),403,'Invalid next department')
  need(can_receive(s,c,target),409,'Counsellor is not available; choose staff who have started work')
  need(type(b.get('version')) is int and b['version']==lead['version'],409,'Lead changed; reload')
  need(s.one("SELECT 1 FROM call_records WHERE company_id=? AND lead_id=? AND actor=? AND (direction IN('Incoming','Outgoing') OR (? IN ('caller1','caller2') AND direction='Intake'))",(c,id,u['id'],role if available or role=='caller1' else '')) or u['role']=='admin',409,'Save your enquiry or call first')
  if role in ('caller1','caller2') or automatic:
   service=service_interest(s,c,id,dec);need(service['interest']=='Interested' and service['services'],409,'Confirm interested service before transfer')
  if available:
   need(type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Profile changed; reload')
  elif role=='caller2':
   need(get_review(s,u,lead,data,pv,dec)['verified'],409,'Complete Level 2 minimum cross-check before assigning counsellor')
  if t['job'] in ('caller1','caller2'):
   s.db.execute('INSERT INTO call_handoff_snapshots VALUES(?,?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET actor=excluded.actor,profile=excluded.profile,at=excluded.at',(id,c,u['id'],j({**snapshot(lead,data),'service.services':service_interest(s,c,id,dec)['services'],'service.interest':service_interest(s,c,id,dec)['interest']}),now()))
  reason='Level 2: available information transferred; detailed verification pending' if available else 'First call: interested enquiry sent to Level 2' if automatic else strval(b.get('reason'),300)
  stages=dec(s.company(c)['stages']);stage='Counselling' if t['job']=='counsellor' else 'Qualified';stage=stage if stage in stages else lead['stage']
  s.db.execute('UPDATE leads SET owner=?,stage=?,version=version+1 WHERE company_id=? AND id=?',(target,stage,c,id));assign_work(s,c,id,target,now,phase='counselling' if t['job']=='counsellor' else 'second')
  s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'c.owner',j(lead['owner']),j(target),now()));s.log(u,'Lead transferred: '+('counselling' if t['job']=='counsellor' else 'second call'),id)
  s.db.execute('INSERT INTO call_records VALUES(?,?,?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],'Handoff','Transferred','',reason,j({}),now()));return {'ok':True,'assignedTo':target,'assignedName':t['name'],'phase':'counselling' if t['job']=='counsellor' else 'second','shared':t['job'] in ('caller1','caller2')}
 need(False,404,'Not found')
