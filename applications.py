"""Synthetic application workflow, isolated SQLite; no real applicant records."""
import json,base64,hashlib,datetime,io,zipfile
from xml.sax.saxutils import escape
import eligibility as E
SCHEMA="""
CREATE TABLE IF NOT EXISTS doc_master(company_id TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL, instructions TEXT NOT NULL, PRIMARY KEY(company_id,id));
CREATE TABLE IF NOT EXISTS doc_policy(company_id TEXT NOT NULL,rule_id TEXT NOT NULL,template_id TEXT NOT NULL,required INTEGER NOT NULL CHECK(required IN(0,1)),PRIMARY KEY(company_id,rule_id,template_id));
CREATE TABLE IF NOT EXISTS training_apps(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,lead_id TEXT NOT NULL REFERENCES leads(id),rule_id TEXT NOT NULL,created_by TEXT NOT NULL,created INTEGER NOT NULL,version INTEGER NOT NULL DEFAULT 1,registration TEXT NOT NULL DEFAULT '',agreement TEXT NOT NULL DEFAULT '',profile_version INTEGER,profile_l1 TEXT,profile_l2 TEXT,approved_by TEXT,approved_at INTEGER,approved_snapshot TEXT,UNIQUE(company_id,lead_id,rule_id));
CREATE TABLE IF NOT EXISTS app_docs(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,app_id TEXT NOT NULL REFERENCES training_apps(id),template_id TEXT NOT NULL,name TEXT NOT NULL,required INTEGER NOT NULL, instructions TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Pending',version INTEGER NOT NULL DEFAULT 1,file BLOB,sha TEXT,uploaded_by TEXT,reviewer1 TEXT,reviewer2 TEXT,note TEXT NOT NULL DEFAULT '',UNIQUE(app_id,template_id));
CREATE TABLE IF NOT EXISTS app_events(id TEXT PRIMARY KEY,company_id TEXT NOT NULL,app_id TEXT NOT NULL,actor TEXT NOT NULL,action TEXT NOT NULL,detail TEXT NOT NULL,created INTEGER NOT NULL);
"""
TEMPLATES={x['id']:x for x in E.CAT['reference']['templates']}
RULES={x['Rule ID']:x for x in E.DEMO_RULES}
DEFAULT=[('TPL-001',1),('TPL-002',1),('TPL-003',1),('TPL-004',0)]
def sample_pdf(name):
 # Always a generated fictional document; not a real passport/certificate.
 content='BT /F1 18 Tf 45 770 Td (MAPID TRAINING ONLY - NOT A REAL DOCUMENT) Tj 0 -30 Td /F1 12 Tf (Synthetic checklist attachment) Tj ET'
 objs=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',('<< /Length %d >>\nstream\n%s\nendstream'%(len(content),content)).encode()]
 out=bytearray(b'%PDF-1.4\n');offset=[0]
 for i,o in enumerate(objs,1):offset.append(len(out));out.extend(('%d 0 obj\n'%i).encode()+o+b'\nendobj\n')
 x=len(out);out.extend(('xref\n0 6\n0000000000 65535 f \n'+''.join('%010d 00000 n \n'%o for o in offset[1:])+'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'%x).encode());return bytes(out)
def workbook(sheets):
 def cell(x):
  v='Not provided' if x is None or x=='' else str(x)
  v=''.join(c for c in v if ord(c)>=32 or c in '\n\t\r')
  return '<c t="inlineStr"><is><t xml:space="preserve">'+escape(v[:32000])+'</t></is></c>'
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
  n=len(sheets)
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,n+1))+'</Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
  z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i,name in enumerate(sheets,1))+'</sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,n+1))+'</Relationships>')
  for i,rows in enumerate(sheets.values(),1):
   z.writestr(f'xl/worksheets/sheet{i}.xml','<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+''.join(f'<row r="{r}">'+''.join(cell(x) for x in row)+'</row>' for r,row in enumerate(rows,1))+'</sheetData></worksheet>')
 return b.getvalue()
def route(s,u,method,action,b,need,strval,uid,now):
 c=u['company_id'];s.access(u,'leads');s.access(u,'applications');s.access(u,'documents');s.access(u,'eligibility')
 need(s.company(c)['template']=='education',403,'Education workspace required')
 admin=u['role']=='admin'
 def event(a,kind,detail):
  s.db.execute('INSERT INTO app_events VALUES(?,?,?,?,?,?,?)',(uid(),c,a,u['id'],kind,detail,now()));s.log(u,kind,a)
 def masters():
  return {**TEMPLATES,**{r['id']:{**dict(r),'source_checklist':'Workspace custom','requirement':'','collection_stage':''} for r in s.all('SELECT * FROM doc_master WHERE company_id=?',(c,))}}
 def policy(rid):
  rows=s.all('SELECT template_id,required FROM doc_policy WHERE company_id=? AND rule_id=?',(c,rid))
  return [(r['template_id'],r['required']) for r in rows] if rows else DEFAULT
 def getapp(id):
  a=s.one('SELECT * FROM training_apps WHERE company_id=? AND id=?',(c,id));need(a,404,'Application not found');lead=s.scopedlead(u,a['lead_id']);return a,lead
 def docrows(a):
  return [dict(r) for r in s.all("""SELECT d.id,d.template_id,d.name,d.required,d.instructions,d.status,d.version,d.sha,d.note, d.uploaded_by,d.reviewer1,d.reviewer2,
  u.name uploader, v.name first_reviewer,w.name second_reviewer FROM app_docs d LEFT JOIN users u ON u.id=d.uploaded_by LEFT JOIN users v ON v.id=d.reviewer1 LEFT JOIN users w ON w.id=d.reviewer2 WHERE d.company_id=? AND d.app_id=? ORDER BY d.required DESC,d.name""",(c,a['id']))]
 def state(a,lead):
  p=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,lead['id']));data=json.loads(p['data']) if p else {};pv=p['version'] if p else 0
  override=s.one('SELECT data,revision FROM rule_overrides WHERE company_id=? AND rule_id=?',(c,a['rule_id']));rule={**RULES[a['rule_id']],**(json.loads(override['data']) if override else {})};result=E.evaluate(data,rule);docs=docrows(a)
  current_profile=bool(pv and a['profile_version']==pv and a['profile_l1'] and a['profile_l2'])
  checks=[('Training pathway meets sample rule',result['status']=='Eligible (test)'),('Current profile reviewed by two distinct admins',current_profile),('Registration reference recorded',bool(a['registration'])),('Agreement reference recorded',bool(a['agreement'])),('Mandatory checklist exists',any(d['required'] for d in docs)),('All mandatory documents verified',all(d['status']=='Verified' for d in docs if d['required'])),('No rejected or pending-review documents',not any(d['status'] in ('Rejected','Received','Level 1 verified') for d in docs))]
  checklist=[{'label':x,'passed':bool(y)} for x,y in checks]
  snap=hashlib.sha256(json.dumps([pv,a['registration'],a['agreement'],a['profile_l1'],a['profile_l2'],override['revision'] if override else 0,lead['version'],[[d['id'],d['version']] for d in docs]],sort_keys=True).encode()).hexdigest()
  approved=bool(a['approved_snapshot']==snap and all(y for _,y in checks));ev=[dict(r) for r in s.all('SELECT e.action,e.detail,e.created,u.name actor FROM app_events e JOIN users u ON u.id=e.actor WHERE e.company_id=? AND e.app_id=? ORDER BY e.created DESC,e.id DESC',(c,a['id']))]
  review_names={r['id']:r['name'] for r in s.all('SELECT id,name FROM users WHERE company_id=?',(c,))}
  history=[dict(r) for r in s.all('SELECT h.field,h.before_value,h.after_value,h.at,u.name actor FROM profile_history h JOIN users u ON u.id=h.actor WHERE h.company_id=? AND h.lead_id=? ORDER BY h.at DESC,h.rowid DESC',(c,lead['id']))]
  return {'review_names':review_names,'profile_history':history,'application':{k:a[k] for k in ('id','lead_id','rule_id','version','registration','agreement','profile_version','profile_l1','profile_l2','approved_by','approved_at')},'candidate':dict(lead),'profile_version':pv,'data':data,'rule':RULES[a['rule_id']]['Programme / pathway'],'result':result,'documents':docs,'checks':checklist,'ready':all(y for _,y in checks),'approved':approved,'snapshot':snap,'events':ev}
 if action=='catalog' and method=='GET':return {'templates':list(masters().values()),'rules':[{'id':k,'name':v['Programme / pathway']} for k,v in RULES.items()],'policies':{k:policy(k) for k in RULES}}
 if action=='list' and method=='GET':
  leads={l['id']:l for l in s.leads(u)};return {'applications':[{'id':a['id'],'candidate':leads[a['lead_id']]['name'],'rule':RULES[a['rule_id']]['Programme / pathway'],'created':a['created'],'lead_id':a['lead_id']} for a in s.all('SELECT * FROM training_apps WHERE company_id=? ORDER BY created DESC',(c,)) if a['lead_id'] in leads]}
 need(method=='POST',405,'Method not allowed')
 if action=='master-add':
  s.admin(u);name=strval(b.get('name'),130);instructions=strval(b.get('instructions'),500);id='CUSTOM-'+uid()[:12];s.db.execute('INSERT INTO doc_master VALUES(?,?,?,?)',(c,id,name,instructions));s.log(u,'Document master added',id);return {'id':id}
 if action=='policy':
  s.admin(u);rid=b.get('rule');need(rid in RULES);items=b.get('items');need(isinstance(items,list) and 1<=len(items)<=50);m=masters();seen=set();parsed=[]
  for x in items:
   need(isinstance(x,dict) and x.get('id') in m and x['id'] not in seen and type(x.get('required')) is bool);seen.add(x['id']);parsed.append((c,rid,x['id'],int(x['required'])))
  need(any(x[3] for x in parsed),400,'At least one mandatory requirement');s.db.execute('DELETE FROM doc_policy WHERE company_id=? AND rule_id=?',(c,rid));s.db.executemany('INSERT INTO doc_policy VALUES(?,?,?,?)',parsed);s.log(u,'Training policy updated',rid);return {'ok':True}
 if action=='create':
  lead=s.scopedlead(u,strval(b.get('lead')));rid=b.get('rule');need(rid in RULES,400,'Select original training rule');id=uid();s.db.execute('INSERT INTO training_apps(id,company_id,lead_id,rule_id,created_by,created) VALUES(?,?,?,?,?,?)',(id,c,lead['id'],rid,u['id'],now()));m=masters()
  for tid,req in policy(rid):
   t=m[tid];s.db.execute('INSERT INTO app_docs(id,company_id,app_id,template_id,name,required,instructions) VALUES(?,?,?,?,?,?,?)',(uid(),c,id,tid,t['name'],req,t.get('instructions','')))
  event(id,'Application created','Training rule '+rid+'; checklist snapshot');return {'id':id}
 a,lead=getapp(strval(b.get('id')));st=state(a,lead)
 if action=='detail':return st
 if action=='export':
  need(st['approved'],409,'Application readiness approval required')
  rows={'Summary':[['TRAINING ONLY - NOT ADMISSION ADVICE'],['Candidate',lead['name']],['Candidate ID',lead['id']],['Phone',lead['phone']],['Application ID',a['id']],['Pathway',st['rule']],['Registration',a['registration']],['Agreement',a['agreement']],['Profile revision',st['profile_version']],['Approval',st['review_names'].get(a['approved_by'])],['Approved at UTC',datetime.datetime.fromtimestamp(a['approved_at'],datetime.timezone.utc).isoformat()]],'Candidate profile':[['Original field','Recorded value']]+[[f['heading'],st['data'].get(k)] for k,f in E.EDIT.items()],'Eligibility':[['Criterion','Required','Actual','Result']]+[[x['label'],x['required'],x['actual'],x['status']] for x in st['result']['checks']],'Document checklist':[['Document','Mandatory','Status','File SHA256','Uploader','First reviewer','Second reviewer','Note']]+[[d['name'],bool(d['required']),d['status'],d['sha'],d['uploader'],d['first_reviewer'],d['second_reviewer'],d['note']] for d in st['documents']],'Readiness':[['Check','Passed']]+[[x['label'],x['passed']] for x in st['checks']],'Activity':[['Actor','Action','Detail','UTC']]+[[x['actor'],x['action'],x['detail'],datetime.datetime.fromtimestamp(x['created'],datetime.timezone.utc).isoformat()] for x in st['events']],'Profile changes':[['Field','Before','After','Actor','UTC']]+[[E.EDIT.get(x['field'],{}).get('heading',x['field']),x['before_value'],x['after_value'],x['actor'],datetime.datetime.fromtimestamp(x['at'],datetime.timezone.utc).isoformat()] for x in st['profile_history']],'Missing information':[['Unprovided profile field']]+[[f['heading']] for k,f in E.EDIT.items() if k not in st['data']]}
  event(a['id'],'Training application exported','Approved snapshot '+st['snapshot'][:12]);return {'xlsx':base64.b64encode(workbook(rows)).decode(),'sheets':list(rows)}
 if action=='download':
  d=s.one('SELECT * FROM app_docs WHERE company_id=? AND app_id=? AND id=?',(c,a['id'],b.get('doc')));need(d and d['file'],404,'Sample attachment not found');event(a['id'],'Sample document downloaded',d['name']);return {'content':base64.b64encode(d['file']).decode(),'filename':'training-'+d['template_id']+'.pdf'}
 need(b.get('version')==a['version'],409,'Application changed; reload')
 if action=='refs':
  reg=strval(b.get('registration'),120);agr=strval(b.get('agreement'),120);s.db.execute('UPDATE training_apps SET registration=?,agreement=?,version=version+1 WHERE id=?',(reg,agr,a['id']));event(a['id'],'Registration and agreement updated','Fictional references recorded')
 elif action=='profile-review':
  s.admin(u);need(st['profile_version']>0,409,'Save candidate profile first');level=b.get('level')
  if level==1:
   last=s.one('SELECT actor FROM profile_history WHERE company_id=? AND lead_id=? ORDER BY at DESC,rowid DESC LIMIT 1',(c,lead['id']));need(not last or last['actor']!=u['id'],403,'A different administrator must review the edited profile')
   s.db.execute('UPDATE training_apps SET profile_version=?,profile_l1=?,profile_l2=NULL,version=version+1 WHERE id=?',(st['profile_version'],u['id'],a['id']))
  else:
   need(level==2 and a['profile_version']==st['profile_version'] and a['profile_l1'] and a['profile_l1']!=u['id'],403,'A distinct administrator must complete level 2 for the current profile')
   last=s.one('SELECT actor FROM profile_history WHERE company_id=? AND lead_id=? ORDER BY at DESC,rowid DESC LIMIT 1',(c,lead['id']));need(not last or last['actor']!=u['id'],403,'Profile editor cannot approve')
   s.db.execute('UPDATE training_apps SET profile_l2=?,version=version+1 WHERE id=?',(u['id'],a['id']))
  event(a['id'],'Profile reviewed level '+str(level),'Profile revision '+str(st['profile_version']))
 elif action in ('attach','review'):
  d=s.one('SELECT * FROM app_docs WHERE company_id=? AND app_id=? AND id=?',(c,a['id'],b.get('doc')));need(d,404,'Document not found');need(d['version']==b.get('docVersion'),409,'Checklist changed; reload')
  if action=='attach':
   raw=sample_pdf(d['name']);s.db.execute("UPDATE app_docs SET file=?,sha=?,uploaded_by=?,reviewer1=NULL,reviewer2=NULL,status='Received',note='',version=version+1 WHERE id=?",(raw,hashlib.sha256(raw).hexdigest(),u['id'],d['id']));event(a['id'],'Synthetic attachment received',d['name'])
  else:
   s.admin(u);decision=b.get('decision');note=strval(b.get('note'),500);need(d['file'] and d['uploaded_by']!=u['id'],403,'Reviewer must differ from uploader')
   if decision=='reject':need(d['status'] in ('Received','Level 1 verified','Verified'),409,'Invalid status');s.db.execute("UPDATE app_docs SET status='Rejected',reviewer1=NULL,reviewer2=NULL,note=?,version=version+1 WHERE id=?",(note,d['id']))
   elif decision=='level1':need(d['status']=='Received',409,'Received document required');s.db.execute("UPDATE app_docs SET status='Level 1 verified',reviewer1=?,note=?,version=version+1 WHERE id=?",(u['id'],note,d['id']))
   elif decision=='level2':need(d['status']=='Level 1 verified' and d['reviewer1']!=u['id'],403,'Distinct second reviewer required');s.db.execute("UPDATE app_docs SET status='Verified',reviewer2=?,note=?,version=version+1 WHERE id=?",(u['id'],note,d['id']))
   else:need(False,400,'Invalid review action')
   event(a['id'],'Document '+decision,d['name']+' · '+note)
  s.db.execute('UPDATE training_apps SET version=version+1 WHERE id=?',(a['id'],))
 elif action=='approve':
  s.admin(u);need(st['ready'],409,'All readiness checks must pass');s.db.execute('UPDATE training_apps SET approved_by=?,approved_at=?,approved_snapshot=?,version=version+1 WHERE id=?',(u['id'],now(),st['snapshot'],a['id']));event(a['id'],'Application readiness approved','Training snapshot '+st['snapshot'][:12])
 else:need(False,404,'Not found')
 return {'ok':True}
