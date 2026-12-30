"""Enterprise foundation, sample-only, local loopback. No Stage 19 database touched."""
import eligibility as E, applications as A, intake as I, telecalling as T, application_desk as D, base64
import argparse,hashlib,hmac,json,re,secrets,sqlite3,time,uuid,os
from pathlib import Path
import smtplib,ssl
from email.message import EmailMessage
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
DEV_MODE=os.getenv('MAPID_DEV_MODE')=='1'
def source_signature(paths):
 h=hashlib.sha256()
 for p in sorted(paths):
  h.update(p.name.encode());h.update(p.read_bytes())
 return h.hexdigest()
DEV_BACKEND_SIGNATURE=source_signature([ROOT/n for n in ('server.py','eligibility.py','applications.py','intake.py','telecalling.py','application_desk.py')]) if DEV_MODE else ''
MODULES={'leads':'Lead management','reports':'Reports','team':'Staff management','workflow':'Workflow settings','telecalling':'Telecalling','counselling':'Counselling','eligibility':'Eligibility engine','applications':'Applications','documents':'Documents','ocr':'OCR','projects':'Projects','quotations':'Quotation & estimation','recruitment':'Recruitment','marketing':'Marketing','b2b':'Partner & commissions','finance':'Finance'}
IMPLEMENTED={'leads','reports','team','workflow','eligibility','applications','documents','telecalling'}
TEMPLATES={
 'education':('Education / study abroad','study.webp','brand-study.webp','#244987',['New enquiry','Contacted','Qualified','Counselling','Eligibility review','Application','Admission'],['telecalling','counselling','eligibility','applications','documents','ocr','marketing']),
 'international':('International services','international.webp','brand-international.webp','#175b79',['New enquiry','Contacted','Consultation','Documentation','Service processing','Completed'],['telecalling','applications','documents','marketing']),
 'construction':('Architecture & construction','homes.webp','','#28665a',['Enquiry','Site visit','Design','Estimation','Quotation','Construction','Handover'],['projects','quotations','documents','marketing']),
 'hr':('HR & recruitment','hr.webp','brand-corporate.webp','#385574',['New candidate','Screening','Interview','Selection','Placement'],['recruitment','telecalling','documents','marketing']),
 'partner':('B2B partner','partner.webp','brand-corporate.webp','#6f5429',['Referral','Contacted','In review','Service processing','Completed'],['b2b','documents']),
 'custom':('Custom business','partner.webp','','#425b77',['New','Contacted','In progress','Completed'],['marketing','documents'])}
SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY,name TEXT NOT NULL,template TEXT NOT NULL,modules TEXT NOT NULL,stages TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,email TEXT NOT NULL,name TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('platform','admin','staff')),salt BLOB NOT NULL,hash BLOB NOT NULL,active INTEGER NOT NULL DEFAULT 1,UNIQUE(company_id,email),UNIQUE(company_id,id),FOREIGN KEY(company_id) REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS password_recovery(identity TEXT PRIMARY KEY,user_id TEXT NOT NULL,code_hash TEXT NOT NULL,issued INTEGER NOT NULL,expires INTEGER NOT NULL,attempts INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires INTEGER NOT NULL,tab_scope TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS attempts(identity TEXT PRIMARY KEY,window INTEGER NOT NULL,count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,name TEXT NOT NULL,phone TEXT NOT NULL,source TEXT NOT NULL,stage TEXT NOT NULL,owner TEXT NOT NULL,created INTEGER NOT NULL,version INTEGER NOT NULL DEFAULT 1,UNIQUE(company_id,phone),FOREIGN KEY(company_id,owner) REFERENCES users(company_id,id));
CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,actor TEXT NOT NULL,action TEXT NOT NULL,record_id TEXT NOT NULL,created INTEGER NOT NULL,FOREIGN KEY(company_id) REFERENCES companies(id));
"""
def uid():return uuid.uuid4().hex
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def hashpw(p,s):return hashlib.scrypt(p.encode(),salt=s,n=2**14,r=8,p=1,dklen=32)
RECOVERY_SECRET=hashlib.sha256(os.environ["MAPID_DEMO_SECRET"].encode()).digest() if os.environ.get("MAPID_DEMO_SECRET") else secrets.token_bytes(32)
def recovery_hash(identity,code):return hmac.new(RECOVERY_SECRET,(identity+":"+code).encode(),hashlib.sha256).hexdigest()
def mail_ready():return bool(os.getenv("MAPID_SMTP_HOST") and os.getenv("MAPID_SMTP_FROM"))
def send_recovery_mail(recipient,code):
 host=os.environ["MAPID_SMTP_HOST"];sender=os.environ["MAPID_SMTP_FROM"];mode=os.getenv("MAPID_SMTP_MODE","starttls")
 if mode not in ("starttls","ssl"):raise ValueError("SMTP TLS required")
 port=int(os.getenv("MAPID_SMTP_PORT","465" if mode=="ssl" else "587"));context=ssl.create_default_context()
 message=EmailMessage();message["From"]=sender;message["To"]=recipient;message["Subject"]="MAPID password reset code";message.set_content("Your MAPID password reset code is "+code+". It expires in 10 minutes. If you did not request this, ignore this email.")
 client=smtplib.SMTP_SSL(host,port,timeout=10,context=context) if mode=="ssl" else smtplib.SMTP(host,port,timeout=10)
 with client as smtp:
  if mode=="starttls":smtp.starttls(context=context)
  username=os.getenv("MAPID_SMTP_USER");secret=os.getenv("MAPID_SMTP_PASSWORD")
  if username:smtp.login(username,secret or "")
  smtp.send_message(message)
def now():return int(time.time())
class Error(Exception):
 def __init__(self,status,msg,field=None):self.status=status;self.msg=msg;self.field=field
def need(c,s=400,m='Invalid request',field=None):
 if not c:raise Error(s,m,field)
def strval(v,n=100):
 need(isinstance(v,str) and 0<len(v.strip())<=n and not any(ord(c)<32 for c in v),400,'Invalid text');return v.strip()
def password(v):
 v=strval(v,128);need(len(v)>=8 and all(re.search(p,v) for p in [r'[A-Z]',r'[a-z]',r'[0-9]',r'[^\w\s]']),400,'Use 8+ characters, uppercase, lowercase, number and symbol');return v
def phone(v):
 if not isinstance(v,str) or not v.strip():raise Error(400,'Mobile number is required.','phone')
 v=v.strip()
 if len(v)>40 or not re.fullmatch(r'[+0-9() -]+',v):raise Error(400,'Mobile number: enter digits, optionally with +, spaces, hyphens or parentheses.','phone')
 p=re.sub(r'\D','',v)
 if not 10<=len(p)<=15:raise Error(400,f'Mobile number must contain 10–15 digits. You entered {len(p)} digits.','phone')
 return p
def email(v):
 v=strval(v,254).lower();need(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',v),400,'Invalid email');return v
def j(x):return json.dumps(x,ensure_ascii=False)
def dec(x):return json.loads(x)
class Store:
 def __init__(self,db,write=True):
  if isinstance(db,str) and db.startswith(('postgresql://','postgres://')):
   from cloud_store import CloudConnection
   self.db=CloudConnection(db,write=write)
  else:self.db=sqlite3.connect(db,timeout=8);self.db.row_factory=sqlite3.Row;self.db.execute('PRAGMA foreign_keys=ON')
 def one(self,q,args=()):return self.db.execute(q,args).fetchone()
 def all(self,q,args=()):return self.db.execute(q,args).fetchall()
 def addcompany(self,id,name,t):
  need(t in TEMPLATES,400,'Unknown business template');st=TEMPLATES[t][4];mods=list(IMPLEMENTED-{'eligibility','applications','documents','telecalling'})+TEMPLATES[t][5];self.db.execute('INSERT INTO companies(id,name,template,modules,stages) VALUES(?,?,?,?,?)',(id,name,t,j(sorted(mods)),j(st)))
 def adduser(self,c,n,e,role,p=None):
  need(not self.one('SELECT 1 FROM users WHERE email=?',(e,)),409,'Email already belongs to an account');p=p or 'Demo!'+secrets.token_urlsafe(12)+'A1';s=secrets.token_bytes(16);id=uid()
  self.db.execute('INSERT INTO users(id,company_id,email,name,role,salt,hash) VALUES(?,?,?,?,?,?,?)',(id,c,e,n,role,s,hashpw(p,s)));return id,p
 def init(self):
  self.db.executescript(SCHEMA+E.SCHEMA+A.SCHEMA+T.SCHEMA+D.SCHEMA);need(not self.one('SELECT 1 FROM users'),409,'Already initialized; preserve existing database')
  self.addcompany('platform','MAPID Platform','custom')
  accounts={}
  _,p=self.adduser('platform','Platform Administrator','superadmin@example.invalid','platform');accounts['platform']={'email':'superadmin@example.invalid','password':p}
  for c,n,t in [('mapid','MAPID Study Abroad','education'),('international','MAPID International','international'),('khdc','Kerala Homes · KHDC','construction'),('hr','HR & Recruitment','hr'),('b2b','B2B Partner Workspace','partner')]:
   self.addcompany(c,n,t);a='admin.'+c+'@example.invalid';u,p=self.adduser(c,n+' Admin',a,'admin');accounts[c]={'email':a,'password':p}
   s='staff.'+c+'@example.invalid';su,sp=self.adduser(c,'Demo staff',s,'staff');accounts[c+'-staff']={'email':s,'password':sp}
   self.db.execute('INSERT INTO leads(id,company_id,name,phone,source,stage,owner,created) VALUES(?,?,?,?,?,?,?,?)',(uid(),c,'Sample candidate' if t=='education' else 'Sample enquiry','9000000001','Manual',TEMPLATES[t][4][0],su,now()))
  review_id,review_pw=self.adduser("mapid","Demo second reviewer","review.mapid@example.invalid","admin");accounts["mapid-review"]={"email":"review.mapid@example.invalid","password":review_pw}
  # Original training rules are preserved verbatim; these candidate fixtures are new fictional data.
  for ix,(name,profile) in enumerate([
   ('Training Candidate A',{'p.degreeStatus':'Passed (Completed)','p.degreePercent':68,'p.ieltsOverall':6.5,'p.ieltsLowest':6,'p.maxBudgetINR':2500000,'p.maxTuitionINR':1200000}),
   ('Training Candidate B',{'p.degreeStatus':'Passed (Completed)','p.degreePercent':82,'p.dob':'2003-06-15','p.ieltsOverall':7,'p.ieltsLowest':6.5,'p.maxBudgetINR':1500000}),
   ('Training Candidate C',{'p.degreeStatus':'Passed (Completed)','p.degreePercent':55})]):
   owner=self.one("SELECT id FROM users WHERE company_id='mapid' AND role='staff'")['id'];id=uid()
   self.db.execute('INSERT INTO leads(id,company_id,name,phone,source,stage,owner,created) VALUES(?,?,?,?,?,?,?,?)',(id,'mapid',name,'900000200'+str(ix),'Training fixture','Counselling',owner,now()))
   self.db.execute('INSERT INTO profiles(lead_id,company_id,data) VALUES(?,?,?)',(id,'mapid',j(profile)))
  self.db.commit();return accounts
 def company(self,id):return self.one('SELECT * FROM companies WHERE id=?',(id,))
 def public(self,c):
  t=TEMPLATES[c['template']];return {'id':c['id'],'name':c['name'],'type':t[0],'hero':t[1],'logo':t[2],'accent':t[3],'active':bool(c['active'])}
 def detail(self,c):return {**self.public(c),'modules':dec(c['modules']),'stages':dec(c['stages']),'template':c['template']}
 def login(self,b,tab_scope=''):
  c=b.get('company');e=email(b.get('email'));p=strval(b.get('password'),128);ident=digest(e);at=self.one('SELECT * FROM attempts WHERE identity=?',(ident,));t=now()
  need(not at or t-at['window']>=60 or at['count']<5,429,'Too many attempts; wait 60 seconds')
  self.db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(ident,t if not at or t-at['window']>=60 else at['window'],1 if not at or t-at['window']>=60 else at['count']+1));self.db.commit()
  candidates=self.all('SELECT u.*,c.active company_active FROM users u JOIN companies c ON c.id=u.company_id WHERE u.email=?',(e,))
  matches=[u for u in candidates if hmac.compare_digest(hashpw(p,u['salt']),u['hash']) and u['active'] and u['company_active']]
  if not candidates:hashpw(p,b'\x00'*16)
  need(len(matches)==1 and (not c or matches[0]['company_id']==c),401,'Invalid email or password')
  u=matches[0]
  token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(24)
  self.db.execute('DELETE FROM attempts WHERE identity=?',(ident,));self.db.execute('INSERT INTO sessions(digest,user_id,csrf,expires,tab_scope) VALUES(?,?,?,?,?)',(digest(token),u['id'],csrf,t+3600,tab_scope));self.log(u,'login',u['id']);return token,csrf
 def recover(self,b,action):
  e=email(b.get('email'));identity=digest('recovery:'+e);t=now()
  row=self.one('SELECT * FROM password_recovery WHERE identity=?',(identity,))
  account=self.one('SELECT u.* FROM users u JOIN companies c ON c.id=u.company_id WHERE u.email=? AND u.active=1 AND c.active=1',(e,))
  if action=='request':
   need(mail_ready(),503,'Email recovery is not configured. Contact your administrator.')
   if row and t-row['issued']<60:return {'ok':True}
   self.db.execute('DELETE FROM password_recovery WHERE issued<?',(t-86400,))
   need(self.one('SELECT COUNT(*) n FROM password_recovery WHERE issued>?',(t-600,))['n']<100,429,'Too many recovery requests. Wait and try again.')
   # Use an indistinguishable recovery record even for unknown addresses.
   code=str(secrets.randbelow(1000000)).zfill(6)
   self.db.execute('INSERT OR REPLACE INTO password_recovery VALUES(?,?,?,?,?,0)',(identity,account['id'] if account else '',recovery_hash(identity,code),t,t+600))
   if account:
    try:send_recovery_mail(e,code)
    except (OSError,smtplib.SMTPException,ValueError):
     self.db.execute('UPDATE password_recovery SET expires=0 WHERE identity=?',(identity,))
   return {'ok':True}
  code=b.get('otp');need(isinstance(code,str) and re.fullmatch(r'[0-9]{6}',code),400,'Enter the six-digit email code')
  p=password(b.get('password'));need(p==b.get('confirm'),400,'Passwords do not match')
  valid=row and row['expires']>t and row['attempts']<5
  if valid:self.db.execute('UPDATE password_recovery SET attempts=attempts+1 WHERE identity=?',(identity,))
  matched=valid and account and row['user_id']==account['id'] and hmac.compare_digest(row['code_hash'],recovery_hash(identity,code))
  if not matched:
   self.db.commit();need(False,400,'Invalid or expired code. Request another code if needed.')
  salt=secrets.token_bytes(16);self.db.execute('UPDATE users SET salt=?,hash=? WHERE id=?',(salt,hashpw(p,salt),account['id']))
  self.db.execute('DELETE FROM sessions WHERE user_id=?',(account['id'],));self.db.execute('DELETE FROM attempts WHERE identity=?',(digest(e),))
  self.db.execute('UPDATE password_recovery SET expires=0 WHERE identity=?',(identity,));self.log(account,'password recovered by email',account['id'])
  return {'ok':True}
 def actor(self,token,tab_scope=''):
  need(token,401,'Sign in first');u=self.one('SELECT u.*,s.csrf FROM sessions s JOIN users u ON u.id=s.user_id JOIN companies c ON c.id=u.company_id WHERE s.digest=? AND s.expires>? AND s.tab_scope=? AND u.active=1 AND c.active=1',(digest(token),now(),tab_scope));need(u,401,'Session expired');return u
 def log(self,u,action,record,c=None):self.db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?)',(uid(),c or u['company_id'],u['id'],action,record,now()))
 def admin(self,u):need(u['role']=='admin',403,'Company admin required')
 def platform(self,u):need(u['role']=='platform',403,'Platform admin required')
 def scopedlead(self,u,id):
  l=self.one('SELECT * FROM leads WHERE company_id=? AND id=?',(u['company_id'],id));need(l and (u['role']=='admin' or l['owner']==u['id'] or T.shared_second(self,u,l)),404,'Lead not found');return l
 def access(self,u,module):
  need(u['role'] in ('admin','staff') and module in dec(self.company(u['company_id'])['modules']),403,'Module not enabled')
  if T.job(self,u)=='application':need(module=='applications',403,'Department access restricted')
  elif T.job(self,u):need(module in ('leads','eligibility','telecalling'),403,'Department access restricted')
 def members(self,c):return [dict(r) for r in self.all('SELECT u.id,u.name,u.email,u.role,u.active,CASE WHEN a.user_id IS NOT NULL THEN "application" ELSE j.job END job FROM users u LEFT JOIN application_staff a ON a.user_id=u.id AND a.company_id=u.company_id LEFT JOIN staff_jobs j ON j.user_id=u.id AND j.company_id=u.company_id WHERE u.company_id=? ORDER BY u.name',(c,))]
 def leads(self,u):
  self.access(u,'leads');q='SELECT l.*,u.name owner_name FROM leads l JOIN users u ON u.id=l.owner AND u.company_id=l.company_id WHERE l.company_id=?';args=[u['company_id']]
  if u['role']!='admin':q+=' AND l.owner=?';args.append(u['id'])
  return [dict(r) for r in self.all(q+' ORDER BY l.created DESC',args)]
 def route(self,method,path,b,u,token):
  if path=='/api/workspaces' and method=='GET':return {'companies':[self.public(c) for c in self.all('SELECT * FROM companies WHERE active=1 ORDER BY CASE WHEN id="mapid" THEN 0 WHEN id="platform" THEN 2 ELSE 1 END,name')],'templates':{k:v[0] for k,v in TEMPLATES.items()}}
  if path=='/api/login' and method=='POST':return self.login(b)
  if path in ('/api/recovery/request','/api/recovery/reset') and method=='POST':return self.recover(b,path.split('/')[-1])
  need(u is not None,401,'Sign in first')
  c=u['company_id'];co=self.company(c)
  if path=='/api/me' and method=='GET':return {'id':u['id'],'name':u['name'],'role':u['role'],'job':T.job(self,u),'company':self.detail(co),'csrf':u['csrf'],'modules':MODULES,'implemented':sorted(IMPLEMENTED)}
  if path=='/api/logout' and method=='POST':self.db.execute('DELETE FROM sessions WHERE digest=?',(digest(token),));return {'ok':True}
  if path=='/api/password' and method=='POST':
   old=strval(b.get('old'),128);need(hmac.compare_digest(hashpw(old,u['salt']),u['hash']),403,'Incorrect current password');p=password(b.get('password'));need(p==b.get('confirm'),400,'Passwords do not match');s=secrets.token_bytes(16);self.db.execute('UPDATE users SET salt=?,hash=? WHERE id=?',(s,hashpw(p,s),u['id']));self.db.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],));self.db.execute('DELETE FROM password_recovery WHERE user_id=?',(u['id'],));self.log(u,'password changed',u['id']);return {'ok':True}
  if path=='/api/companies':
   self.platform(u)
   if method=='GET':return {'companies':[self.detail(x) for x in self.all('SELECT * FROM companies WHERE id!="platform" ORDER BY name')]}
   if method=='POST':
    n=strval(b.get('name'));t=strval(b.get('template'));e=email(b.get('email'));id='co-'+uid()[:12];self.addcompany(id,n,t);_,p=self.adduser(id,n+' Administrator',e,'admin',password(b.get('password')));self.log(u,'company created',id,id);return {'id':id}
  if path=='/api/config' and method=='POST':
   self.admin(u);self.access(u,'workflow');st=b.get('stages');mods=b.get('modules')
   need(isinstance(st,list) and 2<=len(st)<=25,400,'Use 2–25 stages');st=[strval(x,65) for x in st];need(len(set(x.casefold() for x in st))==len(st),400,'Duplicate stage')
   need(isinstance(mods,list) and all(isinstance(x,str) and x in MODULES for x in mods),400,'Invalid module');mods=sorted(set(mods)|{'team','workflow'})
   used={x['stage'] for x in self.all('SELECT DISTINCT stage FROM leads WHERE company_id=?',(c,))};need(used<=set(st),409,'A stage with existing leads cannot be removed')
   self.db.execute('UPDATE companies SET modules=?,stages=? WHERE id=?',(j(mods),j(st),c));self.log(u,'configuration updated',c);return {'ok':True}
  if path=='/api/team':
   if method=='GET':
    self.access(u,'team');self.admin(u);return {'members':self.members(c)}
   if method=='POST':
    self.access(u,'team');self.admin(u);n=strval(b.get('name'));e=email(b.get('email'));role=b.get('role');job=b.get('job','');need(role in ('admin','staff') and (not job or (role=='staff' and co['template']=='education' and job in T.JOBS)),400,'Invalid role or department');id,_=self.adduser(c,n,e,role,password(b.get('password')));
    if job=='application':
     self.db.execute('INSERT INTO application_staff VALUES(?,?)',(id,c));D.fill(self,c,u['id'],now)
    elif job:self.db.execute('INSERT INTO staff_jobs VALUES(?,?,?)',(id,c,job))
    self.log(u,'staff created',id);return {'id':id}
  if path in ('/api/team/update','/api/team/reset-password') and method=='POST':
   self.admin(u);self.access(u,'team');id=strval(b.get('id'));need(id!=u['id'],400,'Use your own account settings')
   target=self.one('SELECT * FROM users WHERE company_id=? AND id=?',(c,id));need(target,404,'Staff not found');need(target['role']=='staff',403,'Manage staff accounts only')
   if path.endswith('reset-password'):
    p=password(b.get('password'));need(p==b.get('confirm'),400,'Passwords do not match');salt=secrets.token_bytes(16);self.db.execute('UPDATE users SET salt=?,hash=? WHERE company_id=? AND id=?',(salt,hashpw(p,salt),c,id));self.db.execute('DELETE FROM sessions WHERE user_id=?',(id,));self.db.execute('DELETE FROM password_recovery WHERE user_id=?',(id,));self.log(u,'Staff password reset',id);return {'ok':True}
   n=strval(b.get('name'));e=email(b.get('email'));oldjob=T.job(self,target);newjob=b.get('job','')
   need(newjob=='' or (co['template']=='education' and newjob in T.JOBS),400,'Invalid staff department')
   need(not self.one('SELECT 1 FROM users WHERE email=? AND id<>?',(e,id)),409,'Email already belongs to an account')
   if oldjob!=newjob:
    oldgroup='callcentre' if oldjob in ('caller1','caller2') else oldjob;newgroup='callcentre' if newjob in ('caller1','caller2') else newjob
    if oldgroup!=newgroup:need(not D.pending(self,c,id) and not T.work_summary(T.work_rows(self,c,id))['pending'],409,'Reassign pending works before changing department')
    self.db.execute('DELETE FROM staff_jobs WHERE company_id=? AND user_id=?',(c,id))
    self.db.execute('DELETE FROM application_staff WHERE company_id=? AND user_id=?',(c,id))
    if newjob=='application':self.db.execute('INSERT INTO application_staff VALUES(?,?)',(id,c));D.fill(self,c,u['id'],now)
    elif newjob:self.db.execute('INSERT INTO staff_jobs VALUES(?,?,?)',(id,c,newjob))
   self.db.execute('UPDATE users SET name=?,email=? WHERE company_id=? AND id=?',(n,e,c,id))
   if e!=target['email'] or oldjob!=newjob:self.db.execute('DELETE FROM sessions WHERE user_id=?',(id,));self.db.execute('DELETE FROM password_recovery WHERE user_id=?',(id,))
   self.log(u,'Staff account updated',id);return {'ok':True}
  if path=='/api/team/active' and method=='POST':
   self.admin(u);self.access(u,'team');id=strval(b.get('id'));need(id!=u['id'],400,'Cannot disable your own account');row=self.one('SELECT * FROM users WHERE company_id=? AND id=?',(c,id));need(row,404,'Staff not found');need(type(b.get('active')) is bool);self.db.execute('UPDATE users SET active=? WHERE company_id=? AND id=?',(b['active'],c,id));self.db.execute('DELETE FROM sessions WHERE user_id=?',(id,));self.db.execute('DELETE FROM password_recovery WHERE user_id=?',(id,));
   if T.job(self,row)=='application':
    if not b['active']:
     for case in self.all("SELECT lead_id FROM application_cases WHERE company_id=? AND assignee=? AND status='pending'",(c,id)):
      self.db.execute('UPDATE application_cases SET assignee=NULL,version=version+1 WHERE lead_id=?',(case['lead_id'],));D.event(self,case['lead_id'],u['id'],'Unopened case returned to queue',now)
    D.fill(self,c,u['id'],now)
   self.log(u,'staff activation changed',id);return {'ok':True}
  if path=='/api/leads':
   self.access(u,'leads')
   if method=='GET':return {'leads':self.leads(u),'owners':self.members(c) if u['role']=='admin' else []}
   if method=='POST':
    need(not T.job(self,u),403,'Use original intake form');n=strval(b.get('name'));ph=phone(b.get('phone'));src=strval(b.get('source'),60);need(not self.one('SELECT 1 FROM leads WHERE company_id=? AND phone=?',(c,ph)),409,'Possible duplicate phone in this workspace; ask an administrator to review');id=uid();self.db.execute('INSERT INTO leads(id,company_id,name,phone,source,stage,owner,created) VALUES(?,?,?,?,?,?,?,?)',(id,c,n,ph,src,dec(co['stages'])[0],u['id'],now()));self.log(u,'lead created',id);return {'id':id}
  if path=='/api/leads/update' and method=='POST':
   self.access(u,'leads');need(not T.job(self,u),403,'Use department call workflow for transfers');id=strval(b.get('id'));l=self.scopedlead(u,id);need(type(b.get('version')) is int and b['version']==l['version'],409,'Record changed; reload');st=b.get('stage');need(st in dec(co['stages']),400,'Invalid stage');owner=b.get('owner',l['owner'])
   if owner!=l['owner']:self.admin(u);need(self.one('SELECT 1 FROM users WHERE company_id=? AND id=? AND active=1',(c,owner)),400,'Invalid staff');need(T.can_receive(self,c,owner),409,'Counsellor is not available; choose staff who have started work')
   oldphase=T.work_for(self,c,l)['phase'] if owner!=l['owner'] else '';self.db.execute('UPDATE leads SET stage=?,owner=?,version=version+1 WHERE company_id=? AND id=?',(st,owner,c,id));
   if owner!=l['owner']:
    newjob=self.one('SELECT job FROM staff_jobs WHERE user_id=? AND company_id=?',(owner,c));T.assign_work(self,c,id,owner,now,phase=oldphase if newjob and newjob['job'] in ('caller1','caller2') and oldphase in ('first','second') else '')
   self.log(u,'lead stage/owner updated',id);return {'ok':True}
  if path.startswith('/api/telecalling/'):
   result=T.route(self,u,method,path.split('/')[-1],b,need,strval,uid,now,j,dec,phone)
   if method=='POST' and T.job(self,u) in ('caller1','caller2','counsellor') and isinstance(result,dict):result['counts']=T.visible_counts(self,u)
   return result
  if path.startswith('/api/intake/'):
   need(not (T.job(self,u) in ('caller1','caller2') and path.endswith('/save')),403,'Use call intake')
   return I.route(self,u,method,path.split('/')[-1],b,need,strval,phone,uid,now,j,dec)
  if path.startswith('/api/application-desk/'):
   return D.route(self,u,method,path.split('/')[-1],b,need,now)
  if path.startswith('/api/applications/'):
   need(T.job(self,u)!='application',403,'Use application desk')
   return A.route(self,u,method,path.split('/')[-1],b,need,strval,uid,now)
  if path.startswith('/api/eligibility/'):
   need(T.job(self,u) not in ('caller1','caller2'),403,'Counsellor eligibility only')
   self.access(u,'eligibility');self.access(u,'leads')
   need(co['template']=='education',403,'Education workspace required')
   action=path.split('/')[-1]
   if action=='catalog' and method=='GET':
    return {'fields':list(E.EDIT.values()),'source_fields':len(E.CAT['fields']),'lead_fields':len(E.FIELDS),'document_templates':len(E.CAT['reference']['templates']),'rules_count':len(E.RULES),'test_count':len(E.DEMO_RULES)}
   if action=='rules' and method=='GET':
    self.admin(u);return {'rules':[{'id':r.get('Rule ID'),'status':r.get('Rule status') or 'Reserved','country':r.get('Country'),'programme':r.get('Programme / pathway'),'criteria':{k:v for k,v in r.items() if v and k not in ('Internal notes / legacy source',)}} for r in E.RULES]}
   if action=='rule-save' and method=='POST':
    self.admin(u);rid=strval(b.get('id'));need(any(r.get('Rule ID')==rid for r in E.DEMO_RULES),403,'Only training rules can be configured')
    budget=E.finite(b.get('budget'));tuition=E.finite(b.get('tuition'));need(all(v is None or 0<=v<=1000000000 for v in (budget,tuition)),400,'Invalid training cost')
    self.db.execute('INSERT INTO rule_overrides(company_id,rule_id,data) VALUES(?,?,?) ON CONFLICT(company_id,rule_id) DO UPDATE SET data=excluded.data,revision=revision+1',(c,rid,j({'Minimum budget INR':budget,'Demo annual tuition INR':tuition})));self.log(u,'Training rule costs updated',rid);return {'ok':True}
   need(method=='POST',405,'Method not allowed')
   id=strval(b.get('id'));lead=self.scopedlead(u,id);row=self.one('SELECT * FROM profiles WHERE lead_id=? AND company_id=?',(id,c));data=dec(row['data']) if row else {};version=row['version'] if row else 0
   if action=='profile':return {'lead':dict(lead),'data':data,'version':version,'staff':I.staff_list(self,c),'checks':T.field_checks(self,u,lead,data,dec)}
   if action=='save':
    if T.job(self,u)=='counsellor':need(T.work_for(self,c,lead)['active'],409,'Counselling already submitted')
    need(type(b.get('version')) is int and b['version']==version,409,'Profile changed; reload');new=I.checked_profile(self,c,b.get('data'),need,data)
    T.invalidate_checks(self,c,id,[k for k in set(data)|set(new) if data.get(k)!=new.get(k)])
    for k in set(data)|set(new):
     if data.get(k)!=new.get(k):self.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],k,j(data.get(k)),j(new.get(k)),now()))
    self.db.execute('INSERT INTO profiles VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data,version=excluded.version',(id,c,j(new),version+1));T.save_checks(self,u,lead,new,b.get('checks'),need,uid,now,j,dec);self.log(u,'Candidate profile saved',id);return {'version':version+1,'checks':T.field_checks(self,u,lead,new,dec)}
   if action in ('evaluate','export'):
    if action=='evaluate' and 'data' in b:data=I.checked_profile(self,c,b['data'],need,data)
    overrides={z['rule_id']:dec(z['data']) for z in self.all('SELECT * FROM rule_overrides WHERE company_id=?',(c,))}
    results=[]
    for original in E.DEMO_RULES:
     r={**original,**overrides.get(original['Rule ID'],{})};results.append(dict(id=r['Rule ID'],country=r['Country'],programme=r['Programme / pathway'],budget=r.get('Minimum budget INR'),tuition=r.get('Demo annual tuition INR'),**E.evaluate(data,r)))
    if action=='evaluate':return {'results':results,'disclaimer':'TRAINING ONLY — no approved country criteria in the client ZIP.'}
    ids=b.get('selected');need(isinstance(ids,list) and ids and all(isinstance(i,str) for i in ids),400,'Select test results');rows=[['TRAINING ONLY — not admission advice'],['Candidate',lead['name']],['Lead ID',id],['Rule','Pathway','Status','Check','Required','Actual','Outcome']]
    for r in results:
     if r['id'] in ids:
      for check in r['checks']:rows.append([r['id'],r['programme'],r['status'],check['label'],check['required'],check['actual'],check['status']])
    need(len(rows)>4,400,'No matching test results');self.log(u,'Training eligibility exported',id);return {'xlsx':base64.b64encode(E.xlsx(rows)).decode()}
   raise Error(404,'Not found')
  if path=='/api/reports' and method=='GET':
   self.access(u,'reports');need(u['role']=='admin',403,'Company admin required');rows=self.all('SELECT stage,count(*) n FROM leads WHERE company_id=? GROUP BY stage',(c,));return {'counts':{r['stage']:r['n'] for r in rows},'audit':[dict(r) for r in self.all('SELECT action,record_id,created FROM audit WHERE company_id=? ORDER BY created DESC LIMIT 30',(c,))]}
  raise Error(404,'Not found')

class Handler(BaseHTTPRequestHandler):
 timeout=10
 def log_message(self,*args):pass
 def send(self,status,data,cookie=None):
  body=j(data).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'");self.send_header('Content-Length',str(len(body)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(body)
 def handle_request(self,method):
  host=self.headers.get('Host','').lower();port=str(self.server.server_port)
  cloud=getattr(self.server,'cloud',False)
  origin=('https://' if cloud else 'http://')+host
  try:
   need(host in (self.server.allowed_hosts if cloud else ('127.0.0.1:'+port,'localhost:'+port)),403,'Invalid host')
   path=urlsplit(self.path).path
   if path=='/api/dev-version':
    need(not cloud and DEV_MODE and method=='GET',404,'Not found')
    self.send(200,{'version':DEV_BACKEND_SIGNATURE+':'+source_signature([p for p in (ROOT/'web').iterdir() if p.suffix in ('.js','.css','.html')]),'development':True});return
   tab_scope=''
   scoped=re.fullmatch(r'/api/t/([a-f0-9]{32})/(.+)',path)
   if path.startswith('/api/t/'):
    need(scoped,404,'Invalid tab session');tab_scope=scoped[1];path='/api/'+scoped[2]
   cookie_name='mapid_tab_session' if tab_scope else 'mapid_enterprise_session'
   cookie_path='/api/t/'+tab_scope+'/' if tab_scope else '/'
   if not path.startswith('/api/'):
    need(method=='GET',405,'Method not allowed');rel='index.html' if path=='/' else path.lstrip('/');file=(ROOT/'web'/rel).resolve();need(file.is_relative_to(ROOT/'web') and file.is_file() and rel.split('/')[0] in ('index.html','app.js','eligibility-ui.js','applications-ui.js','intake-ui.js','telecalling-ui.js','dropdown-ui.js','application-desk-ui.js','style.css','assets'),404,'Not found')
    import mimetypes
    raw=file.read_bytes();self.send_response(200);self.send_header('Cache-Control','no-store' if rel=='index.html' else 'public, max-age=3600' if rel.startswith('assets/') else 'public, max-age=300');self.send_header('Content-Type',mimetypes.guess_type(file.name)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(raw)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(raw);return
   if method=='POST':
    need(self.headers.get('Origin')==origin,403,'Same origin required');need(self.headers.get('Content-Type','').split(';')[0]=='application/json',415,'JSON required');n=int(self.headers.get('Content-Length',0));need(0<n<=(4400000 if path=='/api/application-desk/upload' else 65536),400,'Invalid request size');b=json.loads(self.rfile.read(n));need(isinstance(b,dict))
   else:b={}
   cookie=SimpleCookie(self.headers.get('Cookie',''));token=cookie.get(cookie_name);token=token.value if token else ''
   public=path in ('/api/workspaces','/api/login','/api/recovery/request','/api/recovery/reset')
   if not public:need(token,401,'Sign in first')
   store=Store(self.server.db,write=method=='POST')
   try:
    store.db.execute('BEGIN IMMEDIATE' if method=='POST' else 'BEGIN')
    u=None if public else store.actor(token,tab_scope)
    if method=='POST' and not public:need(hmac.compare_digest(self.headers.get('X-CSRF-Token',''),u['csrf']),403,'Invalid CSRF token')
    if path=='/api/login' and method=='POST':
     result=store.login(b,tab_scope)
     if token:store.db.execute('DELETE FROM sessions WHERE digest=? AND tab_scope=?',(digest(token),tab_scope))
    else:result=store.route(method,path,b,u,token)
    store.db.commit()
    if cloud and hasattr(store.db,'finish'):store.db.finish()
    if path=='/api/login' and method=='POST':self.send(200,{'ok':True},cookie_name+'='+result[0]+'; Path='+cookie_path+'; HttpOnly; SameSite=Strict; Max-Age=3600'+('; Secure' if cloud else ''))
    elif path in ('/api/logout','/api/password') and method=='POST':self.send(200,result,cookie_name+'=; Path='+cookie_path+'; HttpOnly; SameSite=Strict; Max-Age=0'+('; Secure' if cloud else ''))
    else:self.send(200,result)
   finally:store.db.close()
  except Error as e:self.send(e.status,{'error':e.msg,**({'field':e.field} if e.field else {})})
  except sqlite3.OperationalError as ex:
   self.send(409 if 'locked' in str(ex).lower() else 500,{'error':'Database busy; retry safely' if 'locked' in str(ex).lower() else 'Local database error'})
  except sqlite3.IntegrityError:self.send(409,{'error':'Duplicate or conflicting record'})
  except E.ProfileValueError as e:self.send(400,{'error':str(e),**({'field':e.field} if e.field else {})})
  except (ValueError,TypeError,KeyError):self.send(400,{'error':'Invalid request or profile field value'})
  except Exception:self.send(500,{'error':'Local server error'})
 def do_GET(self):self.handle_request('GET')
 def do_POST(self):self.handle_request('POST')
def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=['init','serve']);p.add_argument('--db',default='enterprise-phase3-sample.sqlite3');p.add_argument('--port',type=int,default=8776);a=p.parse_args()
 if a.action=='init':
  s=Store(a.db);print(j(s.init()));s.db.close()
 else:
  if not Path(a.db).exists():raise SystemExit('Initialize sample database first.')
  store=Store(a.db);store.db.executescript(SCHEMA+D.SCHEMA);
  if not any(r['name']=='tab_scope' for r in store.db.execute('PRAGMA table_info(sessions)')):store.db.execute("ALTER TABLE sessions ADD COLUMN tab_scope TEXT NOT NULL DEFAULT ''")
  store.db.commit();T.setup(store);store.db.close()
  server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);server.db=a.db;print(f'Enterprise sample CRM: http://localhost:{a.port} — fictional records only',flush=True);
  try:server.serve_forever()
  except KeyboardInterrupt:pass
  finally:server.server_close()
if __name__=='__main__':main()
