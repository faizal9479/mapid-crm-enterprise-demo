"""Private operational handoff, independent of training application approvals."""
import base64, datetime, hashlib, json, re, uuid, io
import eligibility as E
import telecalling as T

SCHEMA="""
CREATE TABLE IF NOT EXISTS application_staff(user_id TEXT PRIMARY KEY REFERENCES users(id),company_id TEXT NOT NULL REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS application_cases(lead_id TEXT PRIMARY KEY REFERENCES leads(id),company_id TEXT NOT NULL REFERENCES companies(id),assignee TEXT REFERENCES users(id),status TEXT NOT NULL DEFAULT 'pending',created INTEGER NOT NULL,opened INTEGER,version INTEGER NOT NULL DEFAULT 1,followup TEXT NOT NULL DEFAULT '',note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS application_case_docs(lead_id TEXT NOT NULL REFERENCES application_cases(lead_id),doc_key TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Pending',filename TEXT,mime TEXT,content BLOB,sha TEXT,uploader TEXT,reviewer TEXT,note TEXT NOT NULL DEFAULT '',PRIMARY KEY(lead_id,doc_key));
CREATE TABLE IF NOT EXISTS application_case_events(id INTEGER PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES application_cases(lead_id),actor TEXT NOT NULL,action TEXT NOT NULL,created INTEGER NOT NULL);
"""
EXTRA_SCHEMA=(
 "CREATE TABLE IF NOT EXISTS application_case_collection(lead_id TEXT PRIMARY KEY REFERENCES application_cases(lead_id),completed INTEGER NOT NULL DEFAULT 0,institution TEXT NOT NULL DEFAULT '',source TEXT NOT NULL DEFAULT '')",
 "CREATE TABLE IF NOT EXISTS application_case_destination(lead_id TEXT PRIMARY KEY REFERENCES application_cases(lead_id),country TEXT NOT NULL,confirmed INTEGER NOT NULL DEFAULT 0)",
 "CREATE TABLE IF NOT EXISTS application_case_requirements(lead_id TEXT NOT NULL REFERENCES application_cases(lead_id),doc_key TEXT NOT NULL,label TEXT NOT NULL,required INTEGER NOT NULL DEFAULT 0,country TEXT NOT NULL DEFAULT '',PRIMARY KEY(lead_id,doc_key))",
)
SCHEMA+=";\n".join(EXTRA_SCHEMA)+";\n"
DOCS={'passport':('Passport / identity proof',True),'qualification':('Highest qualification certificate',True),'marksheets':('Academic marksheets',True),'language':('Language test evidence',False),'cv':('CV / resume',False)}
# Operational starter suggestions, never authoritative immigration/admission rules.
SUGGESTIONS={
 'USA': [('transcript','Official academic transcript'),('sop','Statement of purpose'),('recommendation','Letters of recommendation'),('finance','Financial evidence'),('i20','I-20 (if issued)'),('standard_test','Programme-specific test scores')],
 'UK':[('transcript','Official academic transcript'),('sop','Personal statement'),('recommendation','References'),('finance','Financial evidence'),('cas','CAS (if issued)')],
 'Canada':[('transcript','Official academic transcript'),('sop','Study plan'),('finance','Financial evidence'),('offer','Letter of acceptance (if issued)')],
 'Australia':[('transcript','Official academic transcript'),('finance','Financial evidence'),('offer','Offer / CoE (if issued)')],
 'Germany':[('transcript','Official academic transcript'),('language_country','Programme language evidence'),('finance','Financial evidence'),('aps','APS certificate (if applicable)')],
}
# General collection slots are not automatic admission requirements.
COLLECTION={'sslc':'SSLC / 10th certificate & marksheet','plus_two':'Plus Two certificate & marksheet','degree':'Degree certificate','degree_marks':'Degree semester marksheets','masters':'Masters certificate & marksheets','diploma':'Diploma certificate & marksheets','transcript':'Official academic transcript','language':'Language test evidence','moi':'Medium of instruction certificate','work':'Work experience certificate','photo':'Passport-size photo','sop':'Statement of purpose','recommendation':'Letters of recommendation','finance':'Financial evidence','licence':'Professional licence','standard_test':'Programme-specific test scores'}
COLLECTION={k:v for k,v in COLLECTION.items() if k not in DOCS}
def collection_state(s,id):
 r=s.one('SELECT completed,institution,source FROM application_case_collection WHERE lead_id=?',(id,))
 return dict(r) if r else {'completed':0,'institution':'','source':''}
def norm_label(v):
 return re.sub(r'[^a-z0-9]','',v.lower())
def ensure_collection(s,id):
 for key,label in COLLECTION.items():
  if s.one('SELECT count(*) n FROM application_case_docs WHERE lead_id=?',(id,))['n']>=40:break
  if not s.one('SELECT 1 FROM application_case_docs WHERE lead_id=? AND doc_key=?',(id,key)) and not any(norm_label(r['label'])==norm_label(label) for r in s.all('SELECT label FROM application_case_requirements WHERE lead_id=?',(id,))):
   s.db.execute('INSERT OR IGNORE INTO application_case_requirements VALUES(?,?,?,?,?)',(id,key,label,0,''))
   s.db.execute('INSERT OR IGNORE INTO application_case_docs(lead_id,doc_key) VALUES(?,?)',(id,key))
COUNTRIES=E.EDIT['c.initialCountries']['options']
OPEN=('pending','in_progress')
def destination(s,id):
 r=s.one('SELECT country,confirmed FROM application_case_destination WHERE lead_id=?',(id,))
 return dict(r) if r else {'country':'','confirmed':0}
def documents(s,id,country):
 extra={r['doc_key']:dict(r) for r in s.all('SELECT * FROM application_case_requirements WHERE lead_id=?',(id,))}
 out=[]
 for r in s.all('SELECT doc_key,status,filename,mime,sha,uploader,reviewer,note FROM application_case_docs WHERE lead_id=? ORDER BY rowid',(id,)):
  d=dict(r);key=d['doc_key'];x=extra.get(key)
  if key in DOCS:label,required=DOCS[key];scope='';required=bool(x['required']) if x else required
  elif x:label,required,scope=x['label'],bool(x['required']),x['country']
  else:continue
  # Collection slots become checklist rows only when suggested or marked required.
  suggested=any(norm_label(label)==norm_label(t) for _,t in SUGGESTIONS.get(country,[('transcript','Official academic transcript'),('offer','Offer / admission letter (if issued)')])) if country else False
  out.append({**d,'label':label,'required':required,'country':scope,'applicable':not scope or scope==country or suggested,'custom':bool(x) or key in DOCS,'checklist':key in DOCS or (bool(scope) and scope==country) or suggested or (not scope and required)})
 return out
def share_files(s,c,id,lead,data,docs,country,need):
 # Prior customer-facing counselling snapshot is retained; current collected values are labelled separately.
 row=s.one('SELECT snapshot FROM counselling_confirmations WHERE company_id=? AND lead_id=? ORDER BY created DESC,rowid DESC LIMIT 1',(c,id))
 prior=json.loads(row['snapshot']) if row else {}
 fields=[dict(f) for f in prior.get('fields',[])]
 fields.append({'label':'Current contact mobile','value':lead['phone'],'status':'Recorded'})
 allowed={'c.email','c.initialCountries','c.initialPrograms','p.whatsapp','p.address','p.nationality','p.residence','p.dob','p.gender','p.native','p.district','p.course','p.intakeMonths','p.intakeYear','p.university'}
 allowed|={k for k in FIELDS if k.startswith(('p.sslc','p.plusTwo','p.degree','p.masters','p.diploma','p.ielts','p.german'))}
 for k in sorted(allowed):
  if k in data and k in FIELDS and data[k] not in (None,'',[]):
   fields.append({'label':'Current: '+FIELDS[k]['heading'],'value':T.show_value(data[k]),'status':'Recorded; not independently authenticated'})
 fields.append({'label':'Destination','value':country or 'Not selected','status':'Recorded'})
 active=[d for d in docs if d['filename'] or (d['applicable'] and d['checklist'] and country)]
 for d in active:fields.append({'label':'Document: '+d['label'],'value':d['status']+(' / '+d['filename'] if d['filename'] and d['status'] in ('Received','Verified') else ''),'status':'Document checklist'})
 out={'application':True,'reference':id[:8].upper(),'name':lead['name'],'reviewer':prior.get('reviewer','Application desk'),'verifiedAt':prior.get('verifiedAt','Not recorded'),'services':['Study Abroad'],'fields':fields,'partial':True,'pending':[d['label'] for d in active if d['required'] and d['status'] not in ('Received','Verified')],'disclaimer':'Application document collection summary. Received does not mean verified. Requirements must be confirmed against the institution and current official guidance. No admission or visa approval.'}
 files=T.confirmation_files(out)
 return files,active
def reviewed_image(raw,mime):
 # Preserve source bytes; add a footer outside the original image.
 from PIL import Image,ImageOps,ImageDraw,ImageFont
 with Image.open(io.BytesIO(raw)) as original:
  if original.width*original.height>16000000:raise ValueError('Image too large')
  im=ImageOps.exif_transpose(original).convert('RGB')
  im.thumbnail((2400,3200))
  width=max(im.width,720);footer=76
  canvas=Image.new('RGB',(width,im.height+footer),'white');canvas.paste(im,((width-im.width)//2,0))
  draw=ImageDraw.Draw(canvas);draw.rectangle((0,im.height,width,im.height+footer),fill='#163453')
  try:font=ImageFont.load_default(size=19)
  except TypeError:font=ImageFont.load_default()
  draw.text((14,im.height+10),'MAPID | VERIFIED COPY - internal document review',fill='white',font=font)
  draw.text((14,im.height+39),'Not issuer authentication or admission approval',fill='white',font=font)
  buf=io.BytesIO();canvas.save(buf,format='PNG' if mime=='image/png' else 'JPEG',quality=93)
  return buf.getvalue()
def bundle_pdf(report,rows,need):
 from pypdf import PdfReader,PdfWriter
 from PIL import Image,ImageOps
 writer=PdfWriter()
 try:
  writer.append(PdfReader(io.BytesIO(report)),import_outline=False,excluded_fields=['/Annots','/AA','/OpenAction'])
  for r in rows:
   raw=bytes(r['content'])
   if r['status']=='Verified' and r['mime'] in ('image/png','image/jpeg'):raw=reviewed_image(raw,r['mime'])
   if r['mime']=='application/pdf':
    reader=PdfReader(io.BytesIO(raw))
    need(not reader.is_encrypted and len(reader.pages)<=50,400,'Encrypted or large PDF: download original separately')
    for page in reader.pages:writer.add_page(page,excluded_keys=['/Annots','/AA','/OpenAction'])
   else:
    with Image.open(io.BytesIO(raw)) as im:
     need(im.width*im.height<=16000000,400,'Image too large to combine; download separately')
     im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1800,2400));buf=io.BytesIO();im.save(buf,format='PDF',resolution=150.0)
     writer.append(PdfReader(io.BytesIO(buf.getvalue())),import_outline=False)
  buf=io.BytesIO();writer.write(buf);return buf.getvalue()
 finally:writer.close()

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
  cases=[dict(r) for r in s.all(q+' ORDER BY a.created DESC,a.lead_id',args)]
  has_rules=s.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='application_case_destination'")
  for x in cases:
   x['requested']=s.one("SELECT count(*) n FROM application_case_docs WHERE lead_id=? AND status='Requested'",(x['lead_id'],))['n']
   x['destination']=destination(s,x['lead_id'])['country'] if has_rules else ''
   if has_rules:x['requested']=sum(d['status']=='Requested' for d in documents(s,x['lead_id'],x['destination']) if d['applicable'])
  return {'cases':cases,'staff':staff(s,c) if admin else []}
 need(method=='POST',405,'Method not allowed')
 if action=='sync':
  need(admin,403,'Admin required');sync(s,c,actor,now);return {'ok':True}
 id=b.get('id');a=s.one('SELECT * FROM application_cases WHERE company_id=? AND lead_id=?',(c,id));need(a and (admin or a['assignee']==actor),404,'Application not found')
 for ddl in EXTRA_SCHEMA:s.db.execute(ddl)
 lead=s.one('SELECT * FROM leads WHERE company_id=? AND id=?',(c,id));p=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,id));data=json.loads(p['data']) if p else {};pv=p['version'] if p else 0
 dest=destination(s,id);ensure_collection(s,id);docs=documents(s,id,dest['country']);collection=collection_state(s,id)
 if action=='detail':
  if not admin and a['status']=='pending':
   s.db.execute("UPDATE application_cases SET status='in_progress',opened=?,version=version+1 WHERE lead_id=?",(now(),id));event(s,id,actor,'Opened application',now);a=s.one('SELECT * FROM application_cases WHERE lead_id=?',(id,))
  return {'case':dict(a),'lead':dict(lead),'profile':{k:v for k,v in data.items() if k in FIELDS},'profileVersion':pv,'missing':T.missing_fields(data),'fields':FIELDS,'documents':docs,'destination':dest,'collection':collection,'countries':COUNTRIES,'handlers':T.call_attribution(s,c,lead),'history':[dict(r) for r in s.all('SELECT e.action,e.created,u.name FROM application_case_events e JOIN users u ON u.id=e.actor WHERE e.lead_id=? ORDER BY e.id DESC',(id,))],'staff':staff(s,c) if admin else []}
 if action=='download':
  r=s.one('SELECT filename,mime,content,status FROM application_case_docs WHERE lead_id=? AND doc_key=?',(id,b.get('doc')));need(r and r['content'],404,'Document not uploaded')
  raw=bytes(r['content']);name=r['filename']
  if b.get('reviewedCopy') is True:
   need(r['status']=='Verified' and r['mime'] in ('image/png','image/jpeg'),409,'Only reviewed images can receive a verified-copy watermark')
   try:raw=reviewed_image(raw,r['mime'])
   except Exception:need(False,400,'Could not prepare reviewed image; original retained')
   need(len(raw)<=2800000,400,'Reviewed image exceeds demo download limit');name='MAPID-reviewed-'+name.rsplit('.',1)[0]+('.png' if r['mime']=='image/png' else '.jpg')
  event(s,id,actor,'Downloaded '+str(b.get('doc')),now);return {'filename':name,'mime':r['mime'],'content':base64.b64encode(raw).decode()}
 if action=='share':
  need(b.get('consent') is True,400,'Confirm recipient and permission to share')
  files,active=share_files(s,c,id,lead,data,docs,dest['country'],need)
  chosen=b.get('documents',[]);need(isinstance(chosen,list) and len(chosen)<=40 and all(isinstance(k,str) for k in chosen),400,'Invalid selection')
  valid={d['doc_key'] for d in active if d['filename'] and d['status'] in ('Received','Verified')}
  need(set(chosen)<=valid,400,'Only received or verified documents may be shared')
  combined=None;warning=''
  if chosen and files['pdf']:
   rows=[s.one('SELECT mime,content,status FROM application_case_docs WHERE lead_id=? AND doc_key=?',(id,k)) for k in dict.fromkeys(chosen)]
   if sum(len(r['content']) for r in rows)<=2*1024*1024:
    try:
     raw=bundle_pdf(base64.b64decode(files['pdf']),rows,need)
     if len(raw)<=2800000:combined=base64.b64encode(raw).decode()
     else:warning='Combined PDF exceeds demo response limit. Download originals separately.'
    except Exception:warning='Could not combine one or more files. Download originals separately.'
   else:warning='Combined documents exceed demo size limit. Download originals separately.'
  if not files['pdf']:warning='Some profile characters cannot be rendered in the portable PDF. Download exact UTF-8 text and originals.'
  event(s,id,actor,'Prepared candidate sharing package (not sent)',now)
  return {'text':files['text'],'message':files['message']+'\nDocuments prepared: '+(', '.join(d['label'] for d in active if d['doc_key'] in chosen) or 'No files selected')+'.','pdf':combined or files['pdf'],'combined':bool(combined),'warning':warning,'filename':'MAPID-application-'+id[:8].upper()}
 need(a['status'] in OPEN,409,'Application is closed');need(type(b.get('version')) is int and b['version']==a['version'],409,'Application changed; reopen it')
 if action=='assign':
  need(admin,403,'Admin required');target=b.get('target');need(any(x['id']==target and x['active'] for x in staff(s,c)),400,'Select active application staff');s.db.execute('UPDATE application_cases SET assignee=? WHERE lead_id=?',(target,id));event(s,id,actor,'Admin reassigned application',now)
 elif action=='profile':
  values=b.get('data');need(isinstance(values,dict) and set(values)<=set(FIELDS),400,'Invalid candidate fields');need(type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Profile changed; reopen it')
  new=E.validate({**data,**values})
  for k in values:
   if data.get(k)!=new.get(k):
    s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,c,id,actor,k,json.dumps(data.get(k)),json.dumps(new.get(k)),now()))
  T.invalidate_checks(s,c,id,[k for k in values if data.get(k)!=new.get(k)])
  s.db.execute('INSERT INTO profiles VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data,version=excluded.version',(id,c,json.dumps(new),pv+1));event(s,id,actor,'Candidate details updated',now)
 elif action=='collection-complete':
  s.db.execute("INSERT INTO application_case_collection(lead_id,completed) VALUES(?,1) ON CONFLICT(lead_id) DO UPDATE SET completed=1",(id,));event(s,id,actor,'Document collection saved; country / institution cross-check opened',now)
 elif action=='destination':
  country=b.get('country');need(country in COUNTRIES,400,'Choose destination country');need(type(b.get('confirmed')) is bool,400,'Confirm checklist status')
  institution=b.get('institution',collection['institution'] if dest['country']==country else '');source=b.get('source',collection['source'] if dest['country']==country else '')
  need(isinstance(institution,str) and len(institution)<=180 and isinstance(source,str) and len(source)<=500,400,'Invalid institution or checklist reference')
  if b['confirmed']:need(institution.strip() and source.strip() and dest['country']==country and institution.strip()==collection['institution'] and source.strip()==collection['source'],409,'Save the university and its current official checklist reference before confirming')
  s.db.execute('INSERT INTO application_case_collection(lead_id,institution,source) VALUES(?,?,?) ON CONFLICT(lead_id) DO UPDATE SET institution=excluded.institution,source=excluded.source',(id,institution.strip(),source.strip()))
  s.db.execute('INSERT INTO application_case_destination VALUES(?,?,?) ON CONFLICT(lead_id) DO UPDATE SET country=excluded.country,confirmed=excluded.confirmed',(id,country,int(b['confirmed'])))
  for key,label in SUGGESTIONS.get(country,[('transcript','Official academic transcript'),('offer','Offer / admission letter (if issued)')]):
   # Reuse a collected file with the same type; never request a duplicate upload.
   match=next((d for d in docs if d['applicable'] and norm_label(d['label'])==norm_label(label)),None)
   if match:continue
   key='country-'+country.lower().replace(' ','-')+'-'+key
   need(s.one('SELECT count(*) n FROM application_case_docs WHERE lead_id=?',(id,))['n']<40 or any(d['doc_key']==key for d in docs),409,'Document checklist limit reached')
   s.db.execute('INSERT OR IGNORE INTO application_case_requirements VALUES(?,?,?,?,?)',(id,key,label,0,country))
   s.db.execute('INSERT OR IGNORE INTO application_case_docs(lead_id,doc_key) VALUES(?,?)',(id,key))
  event(s,id,actor,'Destination checklist saved: '+country,now)
 elif action=='add-document':
  label=b.get('label','');need(isinstance(label,str) and 1<=len(label.strip())<=100,400,'Enter document name')
  need(type(b.get('required')) is bool,400,'Choose required status')
  collecting=b.get('collection') is True
  match=next((d for d in docs if d['applicable'] and norm_label(d['label'])==norm_label(label)),None)
  if match:
   need(not collecting and match['custom'],409,'Document already exists; use its existing upload')
   s.db.execute('INSERT INTO application_case_requirements VALUES(?,?,?,?,?) ON CONFLICT(lead_id,doc_key) DO UPDATE SET required=excluded.required',(id,match['doc_key'],match['label'],int(b['required']),match['country']))
  else:
   need(len(docs)<40,409,'Document checklist limit reached')
   key='custom-'+uuid.uuid4().hex
   s.db.execute('INSERT INTO application_case_requirements VALUES(?,?,?,?,?)',(id,key,label.strip(),int(b['required'] and not collecting),'' if collecting else dest['country']))
   s.db.execute('INSERT INTO application_case_docs(lead_id,doc_key) VALUES(?,?)',(id,key))
  s.db.execute('UPDATE application_case_destination SET confirmed=0 WHERE lead_id=?',(id,));event(s,id,actor,('Added collected document: ' if collecting else 'Added document requirement: ')+label.strip(),now)
 elif action=='requirement':
  key=b.get('doc');r=next((d for d in docs if d['doc_key']==key and d['applicable'] and d['custom']),None);need(r and type(b.get('required')) is bool,400,'Select configurable requirement')
  s.db.execute('INSERT INTO application_case_requirements VALUES(?,?,?,?,?) ON CONFLICT(lead_id,doc_key) DO UPDATE SET required=excluded.required',(id,key,r['label'],int(b['required']),r['country']));s.db.execute('UPDATE application_case_destination SET confirmed=0 WHERE lead_id=?',(id,));event(s,id,actor,'Updated requirement: '+r['label'],now)
 elif action=='request':
  need(b.get('sent') is True,400,'Confirm the document was requested directly from the candidate')
  key=b.get('doc');r=next((d for d in docs if d['doc_key']==key and d['applicable']),None);need(r and r['status'] in ('Pending','Rejected','Requested'),409,'Only missing or rejected documents can be requested')
  s.db.execute("UPDATE application_case_docs SET status='Requested' WHERE lead_id=? AND doc_key=?",(id,key));event(s,id,actor,'Staff confirmed document requested from candidate: '+r['label'],now)
 elif action=='upload':
  key=b.get('doc');r=next((d for d in docs if d['doc_key']==key),None);need(r,400,'Select document');name=b.get('filename','');need(isinstance(name,str) and re.fullmatch(r'[^/\\\x00-\x1f]{1,120}',name),400,'Invalid filename')
  try:raw=base64.b64decode(b.get('content',''),validate=True)
  except Exception:need(False,400,'Invalid document')
  mime='application/pdf' if raw.startswith(b'%PDF-') and b'%%EOF' in raw[-1024:] else 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9') else ''
  need(mime and 0<len(raw)<=3*1024*1024,400,'Use PDF, PNG or JPEG, up to 3 MB')
  s.db.execute("UPDATE application_case_docs SET status='Received',filename=?,mime=?,content=?,sha=?,uploader=?,reviewer=NULL,note='' WHERE lead_id=? AND doc_key=?",(name,mime,raw,hashlib.sha256(raw).hexdigest(),actor,id,key));s.db.execute('UPDATE application_case_collection SET completed=0 WHERE lead_id=?',(id,));event(s,id,actor,'Uploaded '+r['label'],now)
 elif action=='review':
  need(admin,403,'Admin review required');key=b.get('doc');status=b.get('status');r=next((x for x in docs if x['doc_key']==key),None);need(r and r['filename'] and r['uploader']!=actor,409,'A different administrator must review an uploaded document');need(status in ('Verified','Rejected'),400,'Choose document review status');note=b.get('note','');need(isinstance(note,str) and len(note)<=500 and (status!='Rejected' or note.strip()),400,'Enter reason for rejection')
  s.db.execute('UPDATE application_case_docs SET status=?,reviewer=?,note=? WHERE lead_id=? AND doc_key=?',(status,actor,note,id,key));event(s,id,actor,status+' '+r['label'],now)
 elif action=='save':
  status=b.get('status');note=b.get('note','');follow=b.get('followup','');need(status in ('in_progress','ready','cancelled') and isinstance(note,str) and len(note)<=2000 and isinstance(follow,str),400,'Invalid application update')
  if follow:datetime.date.fromisoformat(follow)
  if status=='ready':
   need(dest['country'] and dest['confirmed'] and collection['institution'] and collection['source'],409,'Choose destination and confirm current institution checklist first')
   need(all(d['status']=='Verified' for d in docs if d['applicable'] and d['checklist'] and d['required']),409,'Required checklist documents must be reviewed first')
  s.db.execute('UPDATE application_cases SET status=?,note=?,followup=? WHERE lead_id=?',(status,note,follow,id));event(s,id,actor,'Application '+status,now)
 else:need(False,404,'Action not found')
 s.db.execute('UPDATE application_cases SET version=version+1 WHERE lead_id=?',(id,));return {'ok':True}
