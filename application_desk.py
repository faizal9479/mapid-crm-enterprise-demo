"""Private operational handoff, independent of training application approvals."""
import base64, datetime, hashlib, json, re
import eligibility as E
import telecalling as T

SCHEMA="""
CREATE TABLE IF NOT EXISTS application_staff(user_id TEXT PRIMARY KEY REFERENCES users(id),company_id TEXT NOT NULL REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS application_cases(lead_id TEXT PRIMARY KEY REFERENCES leads(id),company_id TEXT NOT NULL REFERENCES companies(id),assignee TEXT REFERENCES users(id),status TEXT NOT NULL DEFAULT 'pending',created INTEGER NOT NULL,opened INTEGER,version INTEGER NOT NULL DEFAULT 1,followup TEXT NOT NULL DEFAULT '',note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS application_case_docs(lead_id TEXT NOT NULL REFERENCES application_cases(lead_id),doc_key TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Pending',filename TEXT,mime TEXT,content BLOB,sha TEXT,uploader TEXT,reviewer TEXT,note TEXT NOT NULL DEFAULT '',PRIMARY KEY(lead_id,doc_key));
CREATE TABLE IF NOT EXISTS application_case_events(id INTEGER PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES application_cases(lead_id),actor TEXT NOT NULL,action TEXT NOT NULL,created INTEGER NOT NULL);
"""
DOCS={'passport':('Passport / identity proof',True),'qualification':('Highest qualification certificate',True),'marksheets':('Academic marksheets',True),'language':('Language test evidence',False),'cv':('CV / resume',False)}
OPEN=('pending','in_progress')
FIELDS={k:f for k,f in E.EDIT.items() if f['mode']!='staff' and ((k.startswith('p.') and k not in ('p.afterCountry','p.afterService','p.remarks')) or k in ('c.email','c.initialCountries','c.initialPrograms','e.mobile2'))}
def event(s,id,actor,action,now):
 s.db.execute('INSERT INTO application_case_events(lead_id,actor,action,created) VALUES(?,?,?,?)',(id,actor,action,now()))
def staff(s,c):
 return [dict(r) for r in s.all("""SELECT u.id,u.name,u.active,count(a.lead_id) pending FROM application_staff j JOIN users u ON u.id=j.user_id AND u.company_id=j.company_id LEFT JOIN application_cases a ON a.assignee=u.id AND a.company_id=j.company_id AND a.status IN ('pending','in_progress') WHERE j.company_id=? GROUP BY u.id ORDER BY pending,u.id""",(c,))]
def fill(s,c,actor,now):
 for row in s.all("SELECT lead_id FROM application_cases WHERE company_id=? AND assignee IS NULL AND status IN ('pending','in_progress') ORDER BY created,lead_id",(c,)):
  available=[x for x in staff(s,c) if x['active']]
  if not available:break
  s.db.execute('UPDATE application_cases SET assignee=?,version=version+1 WHERE lead_id=?',(available[0]['id'],row['lead_id']))
  event(s,row['lead_id'],actor,'Assigned to '+available[0]['name'],now)
def enqueue(s,c,id,actor,now):
 if 'applications' not in json.loads(s.company(c)['modules']):return
 if 'Study Abroad' not in T.service_interest(s,c,id,json.loads)['services']:return
 cur=s.db.execute("INSERT OR IGNORE INTO application_cases(lead_id,company_id,created) VALUES(?,?,?)",(id,c,now()))
 if cur.rowcount:
  s.db.executemany('INSERT INTO application_case_docs(lead_id,doc_key) VALUES(?,?)',[(id,k) for k in DOCS])
  event(s,id,actor,'Counselling handoff received',now)
 fill(s,c,actor,now)
def sync(s,c,actor,now):
 for r in s.all("SELECT lead_id FROM call_work_state WHERE company_id=? AND phase='counselling' AND outcome='ready'",(c,)):enqueue(s,c,r['lead_id'],actor,now)
def pending(s,c,id):return s.one("SELECT 1 FROM application_cases WHERE company_id=? AND assignee=? AND status IN ('pending','in_progress')",(c,id))
def route(s,u,method,action,b,need,now):
 c=u['company_id'];admin=u['role']=='admin';actor=u['id']
 s.access(u,'applications');need(s.company(c)['template']=='education' and (admin or T.job(s,u)=='application'),403,'Application desk access required')
 if action=='queue' and method=='GET':
  q="""SELECT a.*,l.name,l.phone,l.source,u.name assignee_name FROM application_cases a JOIN leads l ON l.id=a.lead_id AND l.company_id=a.company_id LEFT JOIN users u ON u.id=a.assignee WHERE a.company_id=?"""
  args=[c]
  if not admin:q+=' AND a.assignee=?';args.append(actor)
  return {'cases':[dict(r) for r in s.all(q+' ORDER BY a.created DESC,a.lead_id',args)],'staff':staff(s,c) if admin else []}
 need(method=='POST',405,'Method not allowed')
 if action=='sync':
  need(admin,403,'Admin required');sync(s,c,actor,now);return {'ok':True}
 id=b.get('id');a=s.one('SELECT * FROM application_cases WHERE company_id=? AND lead_id=?',(c,id));need(a and (admin or a['assignee']==actor),404,'Application not found')
 lead=s.one('SELECT * FROM leads WHERE company_id=? AND id=?',(c,id));p=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,id));data=json.loads(p['data']) if p else {};pv=p['version'] if p else 0
 docs=[dict(r) for r in s.all('SELECT doc_key,status,filename,mime,sha,uploader,reviewer,note FROM application_case_docs WHERE lead_id=? ORDER BY rowid',(id,))]
 if action=='detail':
  if not admin and a['status']=='pending':
   s.db.execute("UPDATE application_cases SET status='in_progress',opened=?,version=version+1 WHERE lead_id=?",(now(),id));event(s,id,actor,'Opened application',now);a=s.one('SELECT * FROM application_cases WHERE lead_id=?',(id,))
  return {'case':dict(a),'lead':dict(lead),'profile':{k:v for k,v in data.items() if k in FIELDS},'profileVersion':pv,'missing':T.missing_fields(data),'fields':FIELDS,'documents':[{**d,'label':DOCS[d['doc_key']][0],'required':DOCS[d['doc_key']][1]} for d in docs],'handlers':T.call_attribution(s,c,lead),'history':[dict(r) for r in s.all('SELECT e.action,e.created,u.name FROM application_case_events e JOIN users u ON u.id=e.actor WHERE e.lead_id=? ORDER BY e.id DESC',(id,))],'staff':staff(s,c) if admin else []}
 if action=='download':
  r=s.one('SELECT filename,mime,content FROM application_case_docs WHERE lead_id=? AND doc_key=?',(id,b.get('doc')));need(r and r['content'],404,'Document not uploaded');event(s,id,actor,'Downloaded '+str(b.get('doc')),now);return {'filename':r['filename'],'mime':r['mime'],'content':base64.b64encode(r['content']).decode()}
 need(a['status'] in OPEN,409,'Application is closed');need(type(b.get('version')) is int and b['version']==a['version'],409,'Application changed; reopen it')
 if action=='assign':
  need(admin,403,'Admin required');target=b.get('target');need(any(x['id']==target and x['active'] for x in staff(s,c)),400,'Select active application staff');s.db.execute('UPDATE application_cases SET assignee=? WHERE lead_id=?',(target,id));event(s,id,actor,'Admin reassigned application',now)
 elif action=='profile':
  values=b.get('data');need(isinstance(values,dict) and set(values)<=set(FIELDS),400,'Invalid candidate fields');need(type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Profile changed; reopen it')
  new=E.validate({**data,**values})
  for k in values:
   if data.get(k)!=new.get(k):
    import uuid
    s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,c,id,actor,k,json.dumps(data.get(k)),json.dumps(new.get(k)),now()))
  T.invalidate_checks(s,c,id,[k for k in values if data.get(k)!=new.get(k)])
  s.db.execute('INSERT INTO profiles VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data,version=excluded.version',(id,c,json.dumps(new),pv+1));event(s,id,actor,'Candidate details updated',now)
 elif action=='upload':
  key=b.get('doc');need(key in DOCS,400,'Select document');name=b.get('filename','');need(isinstance(name,str) and re.fullmatch(r'[^/\\\x00-\x1f]{1,120}',name),400,'Invalid filename')
  try:raw=base64.b64decode(b.get('content',''),validate=True)
  except Exception:need(False,400,'Invalid document')
  mime='application/pdf' if raw.startswith(b'%PDF-') and b'%%EOF' in raw[-1024:] else 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9') else ''
  need(mime and 0<len(raw)<=3*1024*1024,400,'Use PDF, PNG or JPEG, up to 3 MB')
  s.db.execute("UPDATE application_case_docs SET status='Received',filename=?,mime=?,content=?,sha=?,uploader=?,reviewer=NULL,note='' WHERE lead_id=? AND doc_key=?",(name,mime,raw,hashlib.sha256(raw).hexdigest(),actor,id,key));event(s,id,actor,'Uploaded '+DOCS[key][0],now)
 elif action=='review':
  need(admin,403,'Admin review required');key=b.get('doc');status=b.get('status');r=next((x for x in docs if x['doc_key']==key),None);need(r and r['filename'] and r['uploader']!=actor,409,'A different administrator must review an uploaded document');need(status in ('Verified','Rejected'),400,'Choose document review status');note=b.get('note','');need(isinstance(note,str) and len(note)<=500 and (status!='Rejected' or note.strip()),400,'Enter reason for rejection')
  s.db.execute('UPDATE application_case_docs SET status=?,reviewer=?,note=? WHERE lead_id=? AND doc_key=?',(status,actor,note,id,key));event(s,id,actor,status+' '+DOCS[key][0],now)
 elif action=='save':
  status=b.get('status');note=b.get('note','');follow=b.get('followup','');need(status in ('in_progress','ready','cancelled') and isinstance(note,str) and len(note)<=2000 and isinstance(follow,str),400,'Invalid application update')
  if follow:datetime.date.fromisoformat(follow)
  if status=='ready':need(all(d['status']=='Verified' for d in docs if DOCS[d['doc_key']][1]),409,'Required checklist documents must be reviewed first')
  s.db.execute('UPDATE application_cases SET status=?,note=?,followup=? WHERE lead_id=?',(status,note,follow,id));event(s,id,actor,'Application '+status,now)
 else:need(False,404,'Action not found')
 s.db.execute('UPDATE application_cases SET version=version+1 WHERE lead_id=?',(id,));return {'ok':True}
