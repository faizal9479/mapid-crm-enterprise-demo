from test_intake import IntakeTest
class TelecallingTest(IntakeTest):
 def test_07_call_workflow(self):
  def sign(email,password='123123'):
   r=self.req('POST','login',{'email':email,'password':password});self.assertEqual(r[0],200,r)
   session=(r[2].split(';')[0],'');return session[0],self.req('GET','me',session=session)[1]['csrf']
  c1=sign('caller.mapid@example.invalid');c2=sign('caller2.mapid@example.invalid');co=sign('counsellor.mapid@example.invalid');a=self.login('mapid')
  self.assertEqual(self.req('GET','me',session=c1)[1]['job'],'caller1')
  self.assertEqual(self.req('GET','me',session=c2)[1]['job'],'caller2')
  self.assertEqual(self.req('GET','me',session=co)[1]['job'],'counsellor')
  self.assertEqual(self.req('POST','telecalling/work-status',{'action':'start'},session=co)[0],200)
  self.assertEqual(self.req('GET','applications/catalog',session=c1)[0],403)
  cat=self.req('GET','telecalling/catalog',session=c1)[1]
  body={'name':'Fictional incoming caller','phone':'9000005501','services':['Study Abroad','Kerala Homes / KHDC'],'interest':'Interested'}
  self.assertEqual(self.req('POST','telecalling/intake',{**body,'services':[]},session=c1)[0],400)
  r=self.req('POST','telecalling/intake',body,session=c1);self.assertEqual(r[0],200,r);id=r[1]['id']
  def detail(session):return self.req('POST','telecalling/detail',{'id':id},session=session)[1]
  def record(session):
   d=detail(session);return self.req('POST','telecalling/record',{'id':id,'profileVersion':d['profileVersion'],'direction':'Incoming','outcome':'Connected','status':cat['statuses'][0],'followup':'','note':'Fictional call','answers':{}},session=session)
  def handoff(session):
   d=detail(session);t=next(x for x in self.req('GET','telecalling/catalog',session=session)[1]['targets'] if x['job']=='counsellor')
   return self.req('POST','telecalling/handoff',{'id':id,'version':d['lead']['version'],'target':t['id'],'reason':'Fictional transfer'},session=session)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=c2)[0],404)
  self.assertEqual(detail(c1)['lead']['source'],'Telecalling Team')
  self.assertEqual(detail(c1)['history'][0]['direction'],'Intake')
  self.assertEqual(self.req('POST','telecalling/intake',{**body,'phone':'9000005502','interest':'Not checked'},session=c1)[0],400)
  n=self.req('POST','telecalling/intake',{**body,'phone':'9000005502','interest':'Not interested','services':[]},session=c1);self.assertEqual(n[0],200,n)
  nlead=self.req('POST','telecalling/detail',{'id':n[1]['id']},session=c1)[1]['lead']
  self.assertEqual(self.req('POST','telecalling/handoff',{'id':nlead['id'],'version':nlead['version']},session=c1)[0],409)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id},session=c1)[0],403)
  self.assertEqual(self.req('POST','telecalling/handoff',{'id':id,'version':detail(c1)['lead']['version']},session=c1)[0],200)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=c1)[0],200)
  self.assertEqual(handoff(c2)[0],409)
  self.assertEqual(record(c2)[0],200)
  d=detail(c2);self.assertFalse(d['review']['missing']);self.assertEqual(d['profile'].get('p.degreeStatus'),None)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id},session=c2)[0],403)
  def verify(session):
   d=detail(session);return self.req('POST','telecalling/verify',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'confirmed':True,'notes':'Confirmed minimum details'},session=session)
  self.assertEqual(verify(c2)[0],200)
  d=detail(c2);self.assertTrue(d['review']['verified']);self.assertEqual(d['review']['results'],[])
  update={**body,'source':d['lead']['source'],'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'services':['Study Abroad']}
  self.assertEqual(self.req('POST','telecalling/intake',update,session=c2)[0],200)
  self.assertEqual(handoff(c2)[0],409)
  self.assertTrue(any(x['key']=='service.services' for x in detail(c2)['review']['changes']))
  self.assertEqual(verify(c2)[0],200)
  self.assertEqual(handoff(c2)[0],200)
  d=detail(co);self.assertEqual(d['service']['services'],['Study Abroad']);self.assertTrue(d['review']['missing']);self.assertEqual(d['completedReview']['results'],[])
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id},session=co)[0],200)
  self.assertEqual(len(detail(a)['history']),5)
  # Admin can add the same minimal form and send directly to Level 2.
  r=self.req('POST','telecalling/intake',{**body,'phone':'9000005503'},session=a);self.assertEqual(r[0],200,r)
  al=self.req('POST','telecalling/detail',{'id':r[1]['id']},session=a)[1]['lead'];self.assertEqual(al['source'],'Source Unknown – To Verify')
  self.assertEqual(self.req('POST','telecalling/handoff',{'id':al['id'],'version':al['version'],'target':self.req('GET','me',session=c2)[1]['id'],'reason':'Admin test transfer'},session=a)[0],200)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':al['id']},session=c2)[0],200)
  partial_id=al['id'];d2=self.req('POST','telecalling/detail',{'id':partial_id},session=c2)[1]
  optional={'p.degreeStatus':'Passed (Completed)','p.mastersStatus':'Passed (Completed)','p.diplomaStatus':'Passed (Completed)','p.gap':'0.','p.workYears':'1.5'}
  request={**body,'id':partial_id,'phone':'9000005503','leadVersion':d2['lead']['version'],'profileVersion':d2['profileVersion'],'basic':optional}
  saved=self.req('POST','telecalling/intake',request,session=c2);self.assertEqual(saved[0],200,saved)
  d2=self.req('POST','telecalling/detail',{'id':partial_id},session=c2)[1];self.assertEqual(d2['profile']['p.gap'],'0');self.assertEqual(d2['profile']['p.workYears'],'1.5');self.assertFalse(d2['review']['verified'])
  request.update(leadVersion=d2['lead']['version'],profileVersion=d2['profileVersion'],send=True)
  sent=self.req('POST','telecalling/intake',request,session=c2);self.assertEqual(sent[0],200,sent);self.assertTrue(sent[1]['sent'])
  d3=self.req('POST','telecalling/detail',{'id':partial_id},session=co)[1];self.assertEqual(d3['profile']['p.degreeStatus'],'Passed (Completed)');self.assertNotIn('p.degreePercent',d3['profile']);self.assertTrue(d3['review']['missing']);self.assertIsNone(d3['completedReview'])
  # New counsellor account can sign in with email only and does not see another's assignments.
  r=self.req('POST','team',{'name':'New counsellor','email':'new.counsellor@example.invalid','role':'staff','job':'counsellor','password':'Demo!1234'},session=a);self.assertEqual(r[0],200,r)
  n=sign('new.counsellor@example.invalid','Demo!1234');self.assertEqual(self.req('GET','me',session=n)[1]['job'],'counsellor');self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=n)[0],404)
  self.assertEqual(self.req('POST','team',{'name':'Duplicate','email':'new.counsellor@example.invalid','role':'staff','password':'Demo!1234'},session=a)[0],409)

 def test_08_workload_and_shared_call_centre(self):
  from concurrent.futures import ThreadPoolExecutor
  def sign(email,password='123123'):
   r=self.req('POST','login',{'email':email,'password':password});self.assertEqual(r[0],200,r)
   session=(r[2].split(';')[0],'');return session[0],self.req('GET','me',session=session)[1]['csrf']
  a=self.login('mapid');c1=sign('caller.mapid@example.invalid');c2=sign('caller2.mapid@example.invalid')
  id1=self.req('GET','me',session=c1)[1]['id'];id2=self.req('GET','me',session=c2)[1]['id']
  # Isolate a two-counsellor workload in this temporary test DB.
  for member in self.req('GET','team',session=a)[1]['members']:
   if member['job']=='counsellor' and member['active']:self.assertEqual(self.req('POST','team/active',{'id':member['id'],'active':False},session=a)[0],200)
  co=[]
  for i in range(2):
   mail='workload'+str(i)+'@example.invalid';r=self.req('POST','team',{'name':'Counsellor '+str(i),'email':mail,'role':'staff','job':'counsellor','password':'Demo!1234'},session=a)
   self.assertEqual(r[0],200,r);co.append((r[1]['id'],sign(mail,'Demo!1234')))
  for _,session in co:self.assertEqual(self.req('POST','telecalling/work-status',{'action':'start'},session=session)[0],200)
  def body(phone):return {'name':'Synthetic lead '+phone,'phone':phone,'interest':'Interested','services':['Study Abroad']}
  # Give one counsellor five works and the other one.
  for i in range(6):
   r=self.req('POST','telecalling/intake',body('90000066'+str(i).zfill(2)),session=a);self.assertEqual(r[0],200,r)
   d=self.req('POST','telecalling/detail',{'id':r[1]['id']},session=a)[1]
   self.assertEqual(self.req('POST','telecalling/handoff',{'id':r[1]['id'],'version':d['lead']['version'],'target':co[0 if i<5 else 1][0],'reason':'Workload fixture'},session=a)[0],200)
  def counts(s):return self.req('GET','telecalling/counts',session=s)[1]
  self.assertEqual([counts(x[1])['pending'] for x in co],[5,1])
  def first(session,phone):
   r=self.req('POST','telecalling/intake',{**body(phone),'send':True,'selfHandle':True},session=session)
   self.assertEqual(r[0],200,r);return r[1]
  f=first(c1,'9000006701');self.assertEqual(f['assignedTo'],id1)
  self.assertEqual(counts(c1)['phases']['second']['new'],1)
  d=self.req('POST','telecalling/detail',{'id':f['id']},session=c1)[1];self.assertEqual(d['work']['phase'],'second');self.assertEqual(counts(c1)['phases']['second']['new'],0)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':f['id']},session=c2)[0],200)
  def send(session,lead_id,phone):
   d=self.req('POST','telecalling/detail',{'id':lead_id},session=session)[1]
   return self.req('POST','telecalling/intake',{**body(phone),'id':lead_id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'basic':{},'send':True},session=session)
  r=send(c2,f['id'],'9000006701');self.assertEqual(r[0],200,r);self.assertEqual(r[1]['assignedTo'],co[1][0])
  self.assertEqual(counts(c1)['phases']['second']['pending'],0)
  self.assertEqual([counts(x[1])['pending'] for x in co],[5,2])
  # Both staff members can create first-call records and process their own second call concurrently.
  with ThreadPoolExecutor(max_workers=2) as pool:
   a1=pool.submit(first,c1,'9000006702');a2=pool.submit(first,c2,'9000006703');f1,f2=a1.result(),a2.result()
   self.assertEqual(f1['assignedTo'],id1);self.assertEqual(f2['assignedTo'],id2)
   z1=pool.submit(send,c1,f1['id'],'9000006702');z2=pool.submit(send,c2,f2['id'],'9000006703')
   results=[z1.result(),z2.result()]
  self.assertEqual([r[0] for r in results],[200,200]);self.assertTrue(all(r[1]['assignedTo']==co[1][0] for r in results))
  self.assertEqual([counts(x[1])['pending'] for x in co],[5,4])
  # Duplicate submissions from separate staff are prevented by the unique phone key.
  with ThreadPoolExecutor(max_workers=2) as pool:
   futures=[pool.submit(self.req,'POST','telecalling/intake',body('9000006777'),s) for s in (c1,c2)]
   self.assertEqual(sorted(x.result()[0] for x in futures),[200,409])
  # Unverified academic completion is blocked; cancellation releases workload without deleting the record.
  cs=co[1][1];before=counts(cs)['new'];d=self.req('POST','telecalling/detail',{'id':f['id']},session=cs)[1];self.assertEqual(counts(cs)['new'],before-1)
  def finish(d,outcome):return self.req('POST','telecalling/complete',{'id':d['lead']['id'],'version':d['lead']['version'],'profileVersion':d['profileVersion'],'outcome':outcome,'note':'Synthetic test'},session=cs)
  self.assertEqual(finish(d,'ready')[0],409);self.assertEqual(counts(cs)['pending'],4);self.assertEqual(finish(d,'cancelled')[0],200);self.assertEqual(counts(cs)['pending'],3);self.assertEqual(finish(d,'cancelled')[0],409)
  closed=self.req('POST','telecalling/detail',{'id':f['id']},session=cs)[1];self.assertEqual(closed['work']['outcome'],'cancelled');self.assertNotEqual(closed['lead']['stage'],'Application')
  d=self.req('POST','telecalling/detail',{'id':f1['id']},session=cs)[1];self.assertEqual(finish(d,'cancelled')[0],200);self.assertEqual(counts(cs)['pending'],2)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':f1['id']},session=cs)[1]['work']['outcome'],'cancelled')
  self.assertEqual(self.req('POST','eligibility/profile',{'id':f['id']},session=c1)[0],403)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':f2['id']},session=co[0][1])[0],404)

 def test_09_admin_staff_controls(self):
  a=self.login('mapid');kh=self.login('khdc')
  def sign(mail,p='Demo!1234'):
   r=self.req('POST','login',{'email':mail,'password':p});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  ids=[]
  for i in range(2):
   r=self.req('POST','team',{'name':'Admin test '+str(i),'email':'admin-test'+str(i)+'@example.invalid','role':'staff','job':'caller1','password':'Demo!1234'},session=a)
   self.assertEqual(r[0],200,r);ids.append(r[1]['id'])
  c1=sign('admin-test0@example.invalid');c2=sign('admin-test1@example.invalid')
  edit={'id':ids[0],'name':'Updated caller','email':'admin-test0@example.invalid','job':'caller1'}
  self.assertEqual(self.req('POST','team/update',edit,session=a)[0],200)
  self.assertEqual(self.req('POST','team/update',edit,session=c1)[0],403)
  self.assertEqual(self.req('POST','team/update',edit,session=kh)[0],404)
  r=self.req('POST','telecalling/intake',{'name':'Synthetic admin transfer','phone':'9000006999','services':['Study Abroad'],'interest':'Interested','send':True,'selfHandle':True},session=c1);self.assertEqual(r[0],200,r);id=r[1]['id']
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1]
  transfer={'id':id,'version':d['lead']['version'],'target':ids[1],'reason':'Balance workload'}
  self.assertEqual(self.req('POST','team/update',{**edit,'job':'counsellor'},session=a)[0],409)
  self.assertEqual(self.req('POST','telecalling/reassign',transfer,session=c1)[0],403)
  r=self.req('POST','telecalling/reassign',transfer,session=a);self.assertEqual(r[0],200,r)
  self.assertEqual(self.req('POST','telecalling/reassign',transfer,session=a)[0],409)
  self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=c1)[0],200)
  d=self.req('POST','telecalling/detail',{'id':id},session=c2)[1];self.assertEqual(d['work']['phase'],'second');self.assertEqual(d['lead']['owner'],ids[1]);self.assertTrue(any(x['outcome']=='Reassigned by admin' for x in d['history']))
  self.assertEqual(self.req('GET','telecalling/counts',session=c1)[1]['pending'],1)
  self.assertEqual(self.req('GET','telecalling/counts',session=c2)[1]['pending'],1)
  r=self.req('POST','team/reset-password',{'id':ids[0],'password':'New!5678','confirm':'New!5678'},session=a);self.assertEqual(r[0],200,r)
  self.assertEqual(self.req('GET','me',session=c1)[0],401)
  self.assertEqual(self.req('POST','login',{'email':'admin-test0@example.invalid','password':'Demo!1234'})[0],401)
  sign('admin-test0@example.invalid','New!5678')

 def test_10_all_services_second_call(self):
  import telecalling as T
  a=self.login('mapid')
  def sign(email):
   r=self.req('POST','login',{'email':email,'password':'123123'});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  caller=sign('caller2.mapid@example.invalid')
  for i,services in enumerate([[x] for x in T.CALL_SERVICES]+[T.CALL_SERVICES]):
   body={'name':'Synthetic service '+str(i),'phone':'90000070'+str(i).zfill(2),'interest':'Interested','services':services}
   r=self.req('POST','telecalling/intake',{**body,'send':True,'selfHandle':True},session=caller);self.assertEqual(r[0],200,r);id=r[1]['id']
   queue=self.req('GET','telecalling/queue',session=caller)[1]['leads'];self.assertTrue(any(l['id']==id and l['work']['phase']=='second' and l['service']['services']==services for l in queue))
   d=self.req('POST','telecalling/detail',{'id':id},session=caller)[1]
   requirements={x:'Synthetic requirement '+x for x in services}
   r=self.req('POST','telecalling/intake',{**body,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'requirements':requirements,'send':True},session=caller);self.assertEqual(r[0],200,r);self.assertTrue(r[1]['sent'])
   d=self.req('POST','telecalling/detail',{'id':id},session=a)[1];self.assertEqual(d['requirements'],requirements);self.assertEqual(d['work']['phase'],'counselling')
   self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=caller)[0],404)

 def test_11_restricted_call_options_and_legacy_records(self):
  import sqlite3,json
  a=self.login('mapid')
  r=self.req('POST','login',{'email':'caller2.mapid@example.invalid','password':'123123'});self.assertEqual(r[0],200,r)
  cookie=r[2].split(';')[0];caller=(cookie,self.req('GET','me',session=(cookie,''))[1]['csrf'])
  approved=['Study Abroad','Overseas Jobs','Kerala Homes / KHDC']
  self.assertEqual(self.req('GET','telecalling/catalog',session=caller)[1]['services'],approved)
  self.assertEqual(self.req('GET','telecalling/catalog',session=a)[1]['services'],approved)
  body={'name':'Synthetic legacy enquiry','phone':'9000007200','interest':'Interested','services':['B2B / Partner Services']}
  self.assertEqual(self.req('POST','telecalling/intake',body,session=caller)[0],400)
  self.assertEqual(self.req('POST','telecalling/intake',body,session=a)[0],400)
  r=self.req('POST','telecalling/intake',{**body,'services':['Study Abroad'],'send':True,'selfHandle':True},session=caller);self.assertEqual(r[0],200,r);id=r[1]['id']
  # Simulate an enquiry saved before call-centre options were restricted.
  with sqlite3.connect(self.path) as db:db.execute('UPDATE lead_service_interest SET services=? WHERE lead_id=?',(json.dumps(body['services']),id))
  d=self.req('POST','telecalling/detail',{'id':id},session=caller)[1];self.assertEqual(d['service']['services'],body['services'])
  r=self.req('POST','telecalling/intake',{**body,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'requirements':{'B2B / Partner Services':'Existing requirement'},'send':True},session=caller);self.assertEqual(r[0],200,r)
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1];self.assertEqual(d['service']['services'],body['services']);self.assertEqual(d['requirements']['B2B / Partner Services'],'Existing requirement')

 def test_12_call_handler_identity(self):
  a=self.login('mapid')
  def sign(mail):
   r=self.req('POST','login',{'email':mail,'password':'123123'});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  c1=sign('caller.mapid@example.invalid');c2=sign('caller2.mapid@example.invalid')
  u1=self.req('GET','me',session=c1)[1];u2=self.req('GET','me',session=c2)[1]
  b={'name':'Synthetic attribution test','phone':'9000007300','interest':'Interested','services':['Kerala Homes / KHDC']}
  r=self.req('POST','telecalling/intake',{**b,'actor':u2['id']},session=c1);self.assertEqual(r[0],200,r);id=r[1]['id']
  d=self.req('POST','telecalling/detail',{'id':id},session=c1)[1];self.assertEqual(d['attribution']['firstCall']['id'],u1['id'])
  r=self.req('POST','telecalling/handoff',{'id':id,'version':d['lead']['version'],'target':u2['id'],'reason':'Second call'},session=c1);self.assertEqual(r[0],200,r)
  q=next(x for x in self.req('GET','telecalling/queue',session=c2)[1]['leads'] if x['id']==id);self.assertEqual(q['attribution']['assigned']['id'],u2['id']);self.assertEqual(q['attribution']['firstCall']['id'],u1['id']);self.assertIsNone(q['attribution']['secondCallSaved'])
  d=self.req('POST','telecalling/detail',{'id':id},session=c2)[1]
  r=self.req('POST','telecalling/intake',{**b,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'actor':u1['id']},session=c2);self.assertEqual(r[0],200,r)
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1];self.assertEqual(d['attribution']['secondCallSaved']['id'],u2['id']);self.assertEqual(d['attribution']['firstCall']['id'],u1['id'])
  r=self.req('POST','telecalling/reassign',{'id':id,'version':d['lead']['version'],'target':u1['id'],'reason':'Reassign for testing'},session=a);self.assertEqual(r[0],200,r)
  d=self.req('POST','telecalling/detail',{'id':id},session=c1)[1];self.assertEqual(d['attribution']['assigned']['id'],u1['id']);self.assertEqual(d['attribution']['secondCallSaved']['id'],u2['id'])
  r=self.req('POST','telecalling/intake',{**b,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'send':True},session=c1);self.assertEqual(r[0],200,r)
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1];self.assertEqual(d['attribution']['firstCall']['id'],u1['id']);self.assertEqual(d['attribution']['secondCallSaved']['id'],u1['id']);self.assertEqual(d['work']['phase'],'counselling')

 def test_13_consecutive_leads_and_assignment_receipts(self):
  a=self.login('mapid')
  def sign(mail):
   r=self.req('POST','login',{'email':mail,'password':'123123'});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  c1=sign('caller.mapid@example.invalid');c2=sign('caller2.mapid@example.invalid')
  accounts={self.req('GET','me',session=x)[1]['id']:x for x in (c1,c2)}
  # Keep only two active call centre receivers in this isolated test database.
  for m in self.req('GET','team',session=a)[1]['members']:
   if m['job'] in ('caller1','caller2') and m['id'] not in accounts and m['active']:self.req('POST','team/active',{'id':m['id'],'active':False},session=a)
  expected={}
  for i in range(10):
   r=self.req('POST','telecalling/intake',{'name':'Consecutive lead '+str(i),'phone':'90000074'+str(i).zfill(2),'interest':'Interested','services':['Study Abroad'],'send':True,'selfHandle':i<3},session=c1)
   self.assertEqual(r[0],200,r);v=r[1];self.assertTrue(v['sent']);self.assertEqual(v['phase'],'second');receiver=accounts[v['assignedTo']]
   self.assertEqual(v['assignedName'],self.req('GET','me',session=receiver)[1]['name'])
   if i<3:self.assertEqual(receiver,c1)
   expected[v['id']]=v['assignedTo']
   q=self.req('GET','telecalling/queue',session=receiver)[1];self.assertTrue(any(x['id']==v['id'] and x['work']['phase']=='second' for x in q['leads']))
  for uid,s in accounts.items():
   q=self.req('GET','telecalling/queue',session=s)[1];actual={x['id'] for x in q['leads'] if x['id'] in expected}
   self.assertEqual(actual,set(expected))
  self.assertEqual(len(expected),10)

 def test_14_second_call_open_tracking(self):
  a=self.login('mapid')
  def sign(mail):
   r=self.req('POST','login',{'email':mail,'password':'123123'});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  c1=sign('caller.mapid@example.invalid');c2=sign('caller2.mapid@example.invalid')
  u1=self.req('GET','me',session=c1)[1];u2=self.req('GET','me',session=c2)[1]
  b={'name':'Synthetic open trace','phone':'9000007500','interest':'Interested','services':['Study Abroad']}
  r=self.req('POST','telecalling/intake',{**b,'send':True,'selfHandle':True},session=c1);self.assertEqual(r[0],200,r);id=r[1]['id']
  d=self.req('POST','telecalling/detail',{'id':id},session=c1)[1];self.assertIsNone(d['attribution']['secondCallOpened'])
  self.assertEqual(self.req('POST','telecalling/opened',{'id':id},session=c2)[0],200)
  self.assertEqual(self.req('POST','telecalling/opened',{'id':id,'actor':u2['id']},session=c1)[0],200)
  q=next(l for l in self.req('GET','telecalling/queue',session=c1)[1]['leads'] if l['id']==id)
  self.assertEqual(q['attribution']['secondCallOpened']['id'],u1['id']);self.assertEqual(q['last_call']['outcome'],'Transferred')
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1]
  self.assertEqual(self.req('POST','telecalling/reassign',{'id':id,'version':d['lead']['version'],'target':u2['id'],'reason':'Open trace test'},session=a)[0],200)
  d=self.req('POST','telecalling/detail',{'id':id},session=c2)[1];self.assertEqual(d['attribution']['secondCallOpened']['id'],u1['id'])
  self.assertEqual(self.req('POST','telecalling/opened',{'id':id},session=c2)[0],200)
  d=self.req('POST','telecalling/detail',{'id':id},session=c2)[1];self.assertEqual(d['attribution']['secondCallOpened']['id'],u2['id'])
  r=self.req('POST','telecalling/intake',{**b,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'send':True},session=c2);self.assertEqual(r[0],200,r)
  d=self.req('POST','telecalling/detail',{'id':id},session=a)[1];self.assertEqual(d['attribution']['firstCall']['id'],u1['id']);self.assertEqual(d['attribution']['secondCallOpened']['id'],u2['id']);self.assertEqual(len([x for x in d['history'] if x['outcome']=='Second Call opened']),3);self.assertEqual(d['work']['phase'],'counselling')
  recipient=next(m for m in self.req('GET','team',session=a)[1]['members'] if m['id']==r[1]['assignedTo'])
  password='123123' if recipient['email']=='counsellor.mapid@example.invalid' else 'Demo!1234'
  logged=self.req('POST','login',{'email':recipient['email'],'password':password});self.assertEqual(logged[0],200,logged)
  cookie=logged[2].split(';')[0];co=(cookie,self.req('GET','me',session=(cookie,''))[1]['csrf'])
  cd=self.req('POST','telecalling/detail',{'id':id},session=co)[1];self.assertEqual(cd['attribution']['firstCall']['id'],u1['id']);self.assertEqual(cd['attribution']['secondCallOpened']['id'],u2['id']);self.assertEqual(cd['attribution']['secondCallSaved']['id'],u2['id'])

 def test_15_shared_second_call_concurrency(self):
  def sign(mail):
   r=self.req('POST','login',{'email':mail,'password':'123123'});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  from concurrent.futures import ThreadPoolExecutor
  sessions=[sign('caller.mapid@example.invalid'),sign('caller2.mapid@example.invalid')]
  ids=set()
  baseline=self.req('GET','telecalling/counts',session=sessions[0])[1]['phases']['second']['pending']
  for i,session in enumerate(sessions):
   for j in range(4):
    b={'name':'Synthetic shared '+str(i)+str(j),'phone':'90000076'+str(i)+str(j),'interest':'Interested','services':['Study Abroad'],'send':True}
    r=self.req('POST','telecalling/intake',b,session=session);self.assertEqual(r[0],200,r);self.assertTrue(r[1]['shared']);ids.add(r[1]['id'])
    for other in sessions:
     q=self.req('GET','telecalling/queue',session=other)[1]['leads'];self.assertEqual({l['id'] for l in q if l['work']['phase']=='second' and l['id'] in ids},ids)
  id=r[1]['id']
  details=[self.req('POST','telecalling/detail',{'id':id},session=x)[1] for x in sessions]
  def payload(d):return {**b,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'send':False}
  with ThreadPoolExecutor(max_workers=2) as pool:
   results=list(pool.map(lambda x:self.req('POST','telecalling/intake',payload(x[1]),session=x[0]),zip(sessions,details)))
  self.assertEqual(sorted(x[0] for x in results),[200,409])
  d=self.req('POST','telecalling/detail',{'id':id},session=sessions[0])[1]
  self.assertEqual(self.req('POST','telecalling/intake',{**payload(d),'send':True},session=sessions[0])[0],200)
  for session in sessions:
   q=self.req('GET','telecalling/queue',session=session)[1];self.assertFalse(any(l['id']==id for l in q['leads']));self.assertEqual(q['counts']['phases']['second']['pending'],baseline+7)
   self.assertEqual(self.req('POST','telecalling/detail',{'id':id},session=session)[0],404)

 def test_16_immediate_counts_and_handoff(self):
  def sign(mail,pw='123123'):
   r=self.req('POST','login',{'email':mail,'password':pw});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  one=sign('caller.mapid@example.invalid');two=sign('caller2.mapid@example.invalid')
  admin=self.login('mapid')
  # Select one active counsellor explicitly through the existing least-workload assignment.
  base=self.req('GET','telecalling/counts',session=one)[1]['phases']['second']
  payload={'name':'Immediate counter regression','phone':'9000007777','services':['Study Abroad'],'interest':'Interested','send':True}
  r=self.req('POST','telecalling/intake',payload,session=one);self.assertEqual(r[0],200,r);id=r[1]['id']
  self.assertEqual(r[1]['counts']['phases']['second']['new'],base['new']+1)
  r=self.req('POST','telecalling/opened',{'id':id},session=two);self.assertEqual(r[0],200,r)
  self.assertEqual(r[1]['counts']['phases']['second']['new'],base['new'])
  self.assertEqual(r[1]['counts']['phases']['second']['pending'],base['pending']+1)
  # Reopening does not decrement twice.
  r=self.req('POST','telecalling/opened',{'id':id},session=one);self.assertEqual(r[1]['counts']['phases']['second']['new'],base['new'])
  d=self.req('POST','telecalling/detail',{'id':id},session=two)[1]
  body={**payload,'id':id,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion']}
  r=self.req('POST','telecalling/intake',{**body,'interest':'Follow up / undecided'},session=two);self.assertEqual(r[0],400,r)
  r=self.req('POST','telecalling/intake',{**body,'send':False},session=two);self.assertEqual(r[0],200,r)
  self.assertEqual(r[1]['counts']['phases']['second']['pending'],base['pending']+1)
  d=self.req('POST','telecalling/detail',{'id':id},session=two)[1]
  r=self.req('POST','telecalling/intake',{**body,'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion']},session=two);self.assertEqual(r[0],200,r);self.assertTrue(r[1]['sent'])
  self.assertEqual(r[1]['counts']['phases']['second']['pending'],base['pending'])
  target=r[1]['assignedTo']
  for s in (one,two):
   q=self.req('GET','telecalling/queue',session=s)[1];self.assertEqual(q['counts']['phases']['second']['pending'],base['pending']);self.assertFalse(any(x['id']==id for x in q['leads']))
  d=self.req('POST','telecalling/detail',{'id':id},session=admin)[1];self.assertEqual(d['lead']['owner'],target);self.assertEqual(d['work']['phase'],'counselling')
  member=next(x for x in self.req('GET','team',session=admin)[1]['members'] if x['id']==target)
  co=sign(member['email'],'123123' if member['email']=='counsellor.mapid@example.invalid' else 'Demo!1234')
  q=self.req('GET','telecalling/queue',session=co)[1];self.assertTrue(any(x['id']==id and x['work']['unread'] for x in q['leads']))
  # Double submit cannot produce another transfer or decrement again.
  self.assertEqual(self.req('POST','telecalling/intake',body,session=two)[0],404)

 def test_17_counsellor_leave(self):
  import sqlite3,datetime
  a=self.login('mapid')
  def sign(mail,pw='Demo!1234'):
   r=self.req('POST','login',{'email':mail,'password':pw});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  caller=sign('caller.mapid@example.invalid','123123')
  def req(method,path,body=None,session=a):
   r=self.req(method,'telecalling/'+path,body,session=session);self.assertEqual(r[0],200,r);return r[1]
  for member in self.req('GET','team',session=a)[1]['members']:
   if member['job']=='counsellor' and member['active']:self.assertEqual(self.req('POST','team/active',{'id':member['id'],'active':False},session=a)[0],200)
  co=[]
  for i in range(2):
   mail='leave-test'+str(i)+'@example.invalid'
   r=self.req('POST','team',{'name':'Leave test '+str(i),'email':mail,'role':'staff','job':'counsellor','password':'Demo!1234'},session=a)
   self.assertEqual(r[0],200,r);co.append((r[1]['id'],sign(mail)))
  for _,session in co:req('POST','work-status',{'action':'start'},session=session)
  first,second=co[0][0],co[1][0]
  date=req('GET','availability')['today'];tomorrow=(datetime.date.fromisoformat(date)+datetime.timedelta(days=1)).isoformat()
  self.assertEqual(self.req('POST','telecalling/availability-update',{'id':first,'status':'leave','returnDate':date},session=a)[0],400)
  self.assertEqual(self.req('POST','telecalling/availability-update',{'id':first,'status':'leave'},session=caller)[0],403)
  def fixture(n,target=None):
   body={'name':'Leave test lead '+str(n),'phone':'90000088'+str(n).zfill(2),'interest':'Interested','services':['Study Abroad']}
   if target:
    id=req('POST','intake',body)['id'];d=req('POST','detail',{'id':id})
    req('POST','handoff',{'id':id,'version':d['lead']['version'],'target':target,'reason':'Fixture'})
    return id
   id=req('POST','intake',{**body,'send':True},session=caller)['id'];return id
  def send(id):
   d=req('POST','detail',{'id':id},session=caller)
   return req('POST','intake',{'id':id,'name':d['lead']['name'],'phone':d['lead']['phone'],'source':d['lead']['source'],'services':['Study Abroad'],'interest':'Interested','leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'send':True},session=caller)
  opened,unopened=fixture(1,first),fixture(2,first)
  req('POST','detail',{'id':opened},session=co[0][1])
  req('POST','availability-update',{'id':first,'status':'leave','returnDate':tomorrow})
  self.assertEqual(self.req('GET','me',session=co[0][1])[0],200)
  self.assertEqual(req('GET','counts',session=caller)['availableCounsellors'],1)
  self.assertNotIn(first,[x['id'] for x in req('GET','catalog',session=caller)['targets']])
  self.assertEqual(send(fixture(3))['assignedTo'],second)
  d=req('POST','detail',{'id':fixture(4,second)})
  self.assertEqual(self.req('POST','telecalling/reassign',{'id':d['lead']['id'],'version':d['lead']['version'],'target':first,'reason':'Blocked'},session=a)[0],409)
  preview=req('GET','balance-preview');self.assertEqual(preview['moveCount'],1)
  self.assertEqual(req('POST','balance-apply',{'token':preview['token']})['moved'],1)
  self.assertEqual(req('POST','detail',{'id':opened})['lead']['owner'],first)
  self.assertEqual(req('POST','detail',{'id':unopened})['lead']['owner'],second)
  req('POST','availability-update',{'id':second,'status':'leave'})
  waiting=fixture(5);r=send(waiting);self.assertTrue(r['waiting']);self.assertFalse(r['sent'])
  self.assertEqual(req('POST','detail',{'id':waiting},session=caller)['work']['phase'],'second')
  # Simulate India-office return day without changing the server clock or production DB.
  with sqlite3.connect(self.path) as db:db.execute('UPDATE counsellor_availability SET return_date=? WHERE user_id=?',(date,first))
  self.assertEqual(req('GET','counts',session=caller)['availableCounsellors'],0)
  req('POST','work-status',{'action':'start'},session=co[0][1])
  self.assertEqual(send(waiting)['assignedTo'],first)
  req('POST','availability-update',{'id':second,'status':'available'})
  req('POST','work-status',{'action':'start'},session=co[1][1])
  self.assertEqual(req('GET','counts',session=caller)['availableCounsellors'],2)

 def test_18_legacy_balance_repair(self):
  import sqlite3
  a=self.login('mapid')
  def req(method,path,body=None,session=a):
   r=self.req(method,'telecalling/'+path,body,session=session);self.assertEqual(r[0],200,r);return r[1]
  for member in self.req('GET','team',session=a)[1]['members']:
   if member['job']=='counsellor' and member['active']:self.assertEqual(self.req('POST','team/active',{'id':member['id'],'active':False},session=a)[0],200)
  co=[]
  for i in range(2):
   mail='balance-repair'+str(i)+'@example.invalid'
   r=self.req('POST','team',{'name':'Balance repair '+str(i),'email':mail,'role':'staff','job':'counsellor','password':'Demo!1234'},session=a)
   self.assertEqual(r[0],200,r)
   login=self.req('POST','login',{'email':mail,'password':'Demo!1234'});self.assertEqual(login[0],200,login)
   cookie=login[2].split(';')[0];co.append((r[1]['id'],(cookie,self.req('GET','me',session=(cookie,''))[1]['csrf'])))
  for _,session in co:req('POST','work-status',{'action':'start'},session=session)
  first,second=co[0][0],co[1][0]
  ids=[]
  for i in range(19):
   id=req('POST','intake',{'name':'Legacy fixture '+str(i),'phone':'90000089'+str(i).zfill(2),'interest':'Interested','services':['Study Abroad']})['id']
   d=req('POST','detail',{'id':id})
   req('POST','handoff',{'id':id,'version':d['lead']['version'],'target':first,'reason':'Fixture'})
   ids.append(id)
  req('POST','detail',{'id':ids[0]},session=co[0][1])
  with sqlite3.connect(self.path) as db:
   db.execute("UPDATE call_work_state SET outcome='ready' WHERE lead_id=?",(ids[18],))
   for i in range(1,18):
    if i%2:db.execute('DELETE FROM call_work_state WHERE lead_id=?',(ids[i],))
    else:db.execute("UPDATE call_work_state SET phase='' WHERE lead_id=?",(ids[i],))
   # Old profile action proves this legacy record has been worked on despite missing state.
   db.execute("INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)",('legacy-action-18','mapid',ids[1],first,'p.degree','null','test',1))
  before=req('GET','balance-preview');self.assertEqual(before['legacyEligible'],16)
  self.assertEqual(before['moveCount'],9)
  self.assertEqual(sorted(x['before'] for x in before['staff']),[0,18])
  self.assertEqual(sorted(x['after'] for x in before['staff']),[9,9])
  out=req('POST','balance-apply',{'token':before['token']});self.assertEqual(out['moved'],9)
  q1=req('GET','queue',session=co[0][1]);q2=req('GET','queue',session=co[1][1])
  self.assertEqual([q1['counts']['pending'],q2['counts']['pending']],[9,9])
  self.assertEqual(q1['counts']['closed'],1)
  self.assertTrue({ids[0],ids[1],ids[18]}<={r['id'] for r in q1['leads']})
  self.assertEqual(req('GET','balance-preview')['moveCount'],0)

 def test_19_work_status(self):
  import sqlite3,datetime
  a=self.login('mapid')
  def sign(mail,pw='Demo!1234'):
   r=self.req('POST','login',{'email':mail,'password':pw});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  caller=sign('caller.mapid@example.invalid','123123')
  def req(method,path,body=None,session=a):
   r=self.req(method,'telecalling/'+path,body,session=session);self.assertEqual(r[0],200,r);return r[1]
  for member in self.req('GET','team',session=a)[1]['members']:
   if member['job']=='counsellor' and member['active']:self.assertEqual(self.req('POST','team/active',{'id':member['id'],'active':False},session=a)[0],200)
  co=[]
  for i in range(2):
   mail='shift-test'+str(i)+'@example.invalid'
   r=self.req('POST','team',{'name':'Shift test '+str(i),'email':mail,'role':'staff','job':'counsellor','password':'Demo!1234'},session=a)
   self.assertEqual(r[0],200,r);co.append((r[1]['id'],sign(mail)))
  one,two=co
  def count():return req('GET','counts',session=caller)['availableCounsellors']
  def admin_status(id):return next(x for x in req('GET','availability')['staff'] if x['id']==id)
  def action(s,action):return req('POST','work-status',{'action':action},session=s)['status']
  def fixture(n):
   body={'name':'Shift fixture '+str(n),'phone':'90000091'+str(n).zfill(2),'interest':'Interested','services':['Study Abroad'],'send':True}
   id=req('POST','intake',body,session=caller)['id']
   d=req('POST','detail',{'id':id},session=caller)
   return req('POST','intake',{**body,'id':id,'source':d['lead']['source'],'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion']},session=caller)
  self.assertEqual(count(),0)
  self.assertEqual(req('GET','work-status',session=one[1])['shiftStatus'],'not_started')
  self.assertEqual(self.req('POST','telecalling/work-status',{'action':'start'},session=caller)[0],403)
  self.assertEqual(self.req('POST','telecalling/work-status',{'action':'start','id':two[0]},session=one[1])[0],400)
  self.assertEqual(self.req('POST','telecalling/work-status',{'action':'resume'},session=one[1])[0],409)
  self.assertEqual(action(one[1],'start'),'available')
  self.assertEqual(fixture(1)['assignedTo'],one[0])
  self.assertEqual(action(one[1],'break'),'break');self.assertEqual(count(),0)
  self.assertEqual(admin_status(one[0])['status'],'break');self.assertEqual(admin_status(one[0])['leaveStatus'],'available');self.assertGreater(admin_status(one[0])['shiftUpdatedAt'],0)
  self.assertTrue(fixture(2)['waiting'])
  self.assertEqual(action(two[1],'start'),'available')
  self.assertEqual(fixture(3)['assignedTo'],two[0])
  self.assertEqual(req('GET','balance-preview')['moveCount'],0)
  self.assertEqual(action(one[1],'resume'),'available');self.assertEqual(count(),2);self.assertEqual(admin_status(one[0])['status'],'available')
  self.assertEqual(action(two[1],'end'),'off_work');self.assertEqual(count(),1);self.assertEqual(admin_status(two[0])['status'],'off_work')
  self.assertEqual(fixture(4)['assignedTo'],one[0])
  today=req('GET','work-status',session=one[1])['officeDay']
  with sqlite3.connect(self.path) as db:
   db.execute('UPDATE counsellor_shift_state SET office_day=? WHERE user_id=?',((datetime.date.fromisoformat(today)-datetime.timedelta(days=1)).isoformat(),one[0]))
  self.assertEqual(count(),0)
  self.assertEqual(req('GET','work-status',session=one[1])['shiftStatus'],'not_started')
  self.assertEqual(action(one[1],'start'),'available')
  req('POST','availability-update',{'id':one[0],'status':'leave'})
  self.assertEqual(count(),0)
  self.assertEqual(self.req('POST','telecalling/work-status',{'action':'start'},session=one[1])[0],409)
  req('POST','availability-update',{'id':one[0],'status':'available'})
  self.assertEqual(count(),0)
  self.assertEqual(action(one[1],'start'),'available')
  self.assertEqual(action(one[1],'start'),'available')
  with sqlite3.connect(self.path) as db:
   self.assertEqual(db.execute("SELECT COUNT(*) FROM counsellor_shift_events WHERE user_id=? AND action='start'",(one[0],)).fetchone()[0],3)

 def test_20_confirmation_and_export(self):
  import eligibility as E,telecalling as T,base64,zipfile,io
  a=self.login('mapid')
  def sign(mail,pw='123123'):
   r=self.req('POST','login',{'email':mail,'password':pw});self.assertEqual(r[0],200,r)
   cookie=r[2].split(';')[0];return cookie,self.req('GET','me',session=(cookie,''))[1]['csrf']
  r=self.req('POST','team',{'name':'Confirmation counsellor','email':'confirmation@example.invalid','role':'staff','job':'counsellor','password':'Demo!1234'},session=a);self.assertEqual(r[0],200,r)
  co=sign('confirmation@example.invalid','Demo!1234');caller=sign('caller.mapid@example.invalid')
  def req(path,body,session=co,status=200):
   r=self.req('POST',path,body,session=session);self.assertEqual(r[0],status,r);return r[1]
  req('telecalling/work-status',{'action':'start'})
  id=req('telecalling/intake',{'name':'Confirmation fixture','phone':'9000009901','services':['Study Abroad'],'interest':'Interested'},a)['id']
  d=req('telecalling/detail',{'id':id},a)
  req('telecalling/handoff',{'id':id,'version':d['lead']['version'],'target':self.req('GET','me',session=co)[1]['id'],'reason':'Test'},a)
  d=req('telecalling/detail',{'id':id})
  req('telecalling/confirmation',{'id':id},status=409)
  req('telecalling/confirmation',{'id':id},caller,status=404)
  req('telecalling/record',{'id':id,'profileVersion':d['profileVersion'],'direction':'Outgoing','outcome':'Connected','status':E.EDIT['c.status']['options'][0],'followup':'','note':'Private call note','answers':{}})
  d=req('telecalling/detail',{'id':id})
  data={**d['profile'],'p.degreeStatus':'Passed (Completed)','p.mastersStatus':'Not Studied','p.diplomaStatus':'Not Studied','p.plusTwoStatus':'Not Passed','p.sslcStatus':'Not Passed','p.gap':'0','p.workYears':'0','p.ielts':'Result Available','p.ieltsBand':E.EDIT['p.ieltsBand']['options'][0],'p.ieltsOverall':7,'p.ieltsLowest':6,'p.germanStatus':'Not Started','p.otherTest':'No Other Test Taken','p.address':'Synthetic street address','p.whatsapp':'+919000009901','c.email':'fixture@example.invalid','p.dob':'1998-01-01'}
  def sample(k):
   f=E.EDIT[k];m=f['mode'];o=f['options']
   return [o[0]] if m=='multi' else o[0] if o else 70 if m=='number' else 'Test detail'
  for k in T.REQUIRED+['c.status','c.category']:
   if k not in data:data[k]=sample(k)
  for k in T.required_keys(data):
   if k not in data:data[k]=sample(k)
  data=E.validate(data)
  checks={k:'confirmed' for k in T.required_keys(data)+['c.name','c.phone','c.source','c.status','c.category','p.address']}
  body={'id':id,'name':d['lead']['name'],'phone':d['lead']['phone'],'source':d['lead']['source'],'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'data':data,'checks':checks}
  req('intake/save',body)
  d=req('telecalling/detail',{'id':id})
  req('telecalling/verify',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'confirmed':True,'notes':'PRIVATE reviewer notes'})
  report=req('telecalling/confirmation',{'id':id})
  self.assertIn('Synthetic street address',report['text'])
  self.assertNotIn('PRIVATE reviewer notes',report['text'])
  self.assertNotIn('Private call note',report['text'])
  self.assertTrue(base64.b64decode(report['pdf']).startswith(b'%PDF-1.4'))
  self.assertIn('manually cross-checked',report['message'])
  today=T.office_today()
  out=req('telecalling/admin-export',{'from':today,'to':today,'phase':'counselling','service':'Study Abroad'},a)
  self.assertGreaterEqual(out['count'],1)
  with zipfile.ZipFile(io.BytesIO(base64.b64decode(out['xlsx']))) as z:
   self.assertIn(b'Confirmation fixture',z.read('xl/worksheets/sheet2.xml'))
   self.assertIn(b'Synthetic street address',z.read('xl/worksheets/sheet3.xml'))
  req('telecalling/admin-export',{},caller,status=403)
  req('telecalling/admin-export',{'from':'2026-01-02','to':'2026-01-01'},a,status=400)
  self.assertEqual(req('telecalling/admin-export',{'from':'2000-01-01','to':'2000-01-02'},a)['count'],0)
  self.assertTrue(req('telecalling/detail',{'id':id},a)['verifiedFields'])
  # Remove unrelated profile fields, retain only configured eligibility inputs.
  d=req('telecalling/detail',{'id':id})
  minimum=set(d['review']['required']);self.assertIn('p.degreePercent',minimum);self.assertNotIn('p.nationality',minimum);self.assertNotIn('p.plusTwoEnglish',minimum)
  reduced={k:v for k,v in d['profile'].items() if k in minimum or k in ('c.status','c.category','c.initialServices','c.initialCountries')}
  req('intake/save',{'id':id,'name':d['lead']['name'],'phone':d['lead']['phone'],'source':d['lead']['source'],'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'data':reduced,'checks':{k:'confirmed' for k in minimum}})
  d=req('telecalling/detail',{'id':id});self.assertFalse(d['review']['missing']);self.assertFalse(d['review']['unchecked']);self.assertTrue(d['review']['profileMissing'])
  req('telecalling/verify',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'confirmed':True,'notes':'Minimum inputs confirmed'})
  d=req('telecalling/detail',{'id':id});self.assertTrue(d['review']['verified']);report=req('telecalling/confirmation',{'id':id});self.assertTrue(report['partial'])
  req('telecalling/complete',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'outcome':'ready'})
  self.assertEqual(req('telecalling/confirmation',{'id':id})['reference'],report['reference'])

 def test_21_partial_review_sharing_and_handoff(self):
  import base64,eligibility as E
  a=self.login('mapid')
  r=self.req('POST','team',{'name':'Partial test counsellor','email':'partial-review@example.invalid','role':'staff','job':'counsellor','password':'Demo!1234'},session=a);self.assertEqual(r[0],200,r)
  r=self.req('POST','login',{'email':'partial-review@example.invalid','password':'Demo!1234'});self.assertEqual(r[0],200,r)
  cookie=r[2].split(';')[0];co=(cookie,self.req('GET','me',session=(cookie,''))[1]['csrf'])
  def req(path,body,session=co,status=200):
   r=self.req('POST',path,body,session=session);self.assertEqual(r[0],status,r);return r[1]
  req('telecalling/work-status',{'action':'start'})
  id=req('telecalling/intake',{'name':'Partial fixture','phone':'9000009908','services':['Study Abroad'],'interest':'Interested'},a)['id']
  d=req('telecalling/detail',{'id':id},a)
  req('telecalling/handoff',{'id':id,'version':d['lead']['version'],'target':self.req('GET','me',session=co)[1]['id'],'reason':'Test'},a)
  d=req('telecalling/detail',{'id':id})
  data={**d['profile'],'c.status':E.EDIT['c.status']['options'][0],'c.category':E.EDIT['c.category']['options'][0],'p.degreeStatus':'Passed (Completed)','p.degree':'BCom','p.address':'Example partial address','p.whatsapp':'+919000009908'}
  req('intake/save',{'id':id,'name':d['lead']['name'],'phone':d['lead']['phone'],'source':d['lead']['source'],'leadVersion':d['lead']['version'],'profileVersion':d['profileVersion'],'data':data,'checks':{'p.degreeStatus':'confirmed','p.degree':'confirmed','p.address':'not_provided'}})
  d=req('telecalling/detail',{'id':id})
  review={'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'confirmed':True,'notes':'Private internal note'}
  blocked=req('telecalling/verify',review,status=409);self.assertEqual(blocked['field'],'p.degreePercent')
  invalid=req('eligibility/evaluate',{'id':id,'data':{'p.ieltsOverall':5,'p.ieltsLowest':7}},status=400);self.assertEqual(invalid['field'],'p.ieltsLowest')
  req('telecalling/confirmation',{'id':id},status=409)
  req('telecalling/verify',{**review,'mode':'partial','confirmed':False},status=400)
  checked=req('telecalling/verify',{**review,'mode':'auto'})
  self.assertTrue(checked['partial']);self.assertEqual(len(checked['results']),len(E.DEMO_RULES))
  self.assertTrue(all(x['partial'] and x.get('checks') for x in checked['results']))
  self.assertTrue(any(x['trainingStatus']=='Insufficient information' for x in checked['results']))
  d=req('telecalling/detail',{'id':id});self.assertTrue(d['review']['partial']);self.assertFalse(d['review']['verified'])
  self.assertTrue(d['review']['missing']);self.assertTrue(d['review']['profileUnchecked']);self.assertEqual(d['review']['results'],checked['results'])
  report=req('telecalling/confirmation',{'id':id});self.assertTrue(report['partial']);self.assertIn('BCom',report['text']);self.assertIn('Example partial address',report['text']);self.assertIn('Pending',report['message'].title());self.assertTrue(report['pending'])
  self.assertEqual(report['recipient'],'+919000009908');self.assertNotIn('Private internal note',report['text']);self.assertTrue(base64.b64decode(report['pdf']).startswith(b'%PDF-1.4'))
  self.assertTrue(req('telecalling/complete',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'outcome':'ready'})['partial'])
  self.assertTrue(req('telecalling/confirmation',{'id':id})['partial'])
  d=req('telecalling/detail',{'id':id},a);self.assertEqual(d['lead']['stage'],'Application');self.assertTrue(d['completedReview']['results'][0]['partial'])
 def test_22_application_desk(self):
  import base64
  from applications import sample_pdf
  a=self.login('mapid')
  def post(path,b,session=a,status=200):
   r=self.req('POST',path,b,session=session);self.assertEqual(r[0],status,r);return r[1]
  def make(name,job):
   email=name+'@example.invalid';r=post('team',{'name':name,'email':email,'role':'staff','job':job,'password':'Demo!1234'})
   login=self.req('POST','login',{'email':email,'password':'Demo!1234'});self.assertEqual(login[0],200,login)
   cookie=login[2].split(';')[0];me=self.req('GET','me',session=(cookie,''))[1];self.assertEqual(me['job'],job)
   return r['id'],(cookie,me['csrf'])
  x,s1=make('application-one','application');y,s2=make('application-two','application');co,sc=make('application-counsellor','counsellor')
  post('telecalling/work-status',{'action':'start'},sc)
  ids=[]
  for i in range(2):
   loads={r['id']:r['pending'] for r in self.req('GET','application-desk/queue',session=a)[1]['staff']}
   least=min(loads.values())
   id=post('telecalling/intake',{'name':'Application fixture '+str(i),'phone':'900000998'+str(i),'services':['Study Abroad'],'interest':'Interested'})['id'];ids.append(id)
   d=post('telecalling/detail',{'id':id})
   post('telecalling/handoff',{'id':id,'version':d['lead']['version'],'target':co,'reason':'Test'})
   d=post('telecalling/detail',{'id':id},sc)
   post('telecalling/verify',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'confirmed':True,'mode':'partial','notes':'Partial'},sc)
   d=post('telecalling/detail',{'id':id},sc)
   post('telecalling/complete',{'id':id,'version':d['lead']['version'],'profileVersion':d['profileVersion'],'outcome':'ready'},sc)
   row=next(r for r in self.req('GET','application-desk/queue',session=a)[1]['cases'] if r['lead_id']==id)
   self.assertEqual(loads[row['assignee']],least)
  def queue(session):return self.req('GET','application-desk/queue',session=session)[1]['cases']
  q1=[r for r in queue(s1) if r['lead_id'] in ids];q2=[r for r in queue(s2) if r['lead_id'] in ids]
  self.assertEqual(len(q1)+len(q2),2)
  if not q1:s1,s2=s2,s1;q1,q2=q2,q1
  id=q1[0]['lead_id']
  post('application-desk/detail',{'id':id},s2,404)
  self.assertEqual(self.req('GET','telecalling/queue',session=s1)[0],403)
  self.assertEqual(self.req('GET','applications/catalog',session=s1)[0],403)
  def detail(session=s1):return post('application-desk/detail',{'id':id},session)
  d=detail();self.assertEqual(d['case']['status'],'in_progress')
  post('application-desk/profile',{'id':id,'version':d['case']['version'],'profileVersion':d['profileVersion'],'data':{'p.address':'Fictional address'}},s1)
  d=detail();self.assertEqual(d['profile']['p.address'],'Fictional address')
  post('application-desk/save',{'id':id,'version':d['case']['version'],'status':'ready'},s1,409)
  for key in ['passport','qualification','marksheets']:
   d=detail();post('application-desk/upload',{'id':id,'version':d['case']['version'],'doc':key,'filename':'fixture.pdf','content':base64.b64encode(sample_pdf('Fictional')).decode()},s1)
   d=detail();b={'id':id,'version':d['case']['version'],'doc':key,'status':'Verified'}
   post('application-desk/review',b,s1,403)
   post('application-desk/review',b,a)
   self.assertTrue(post('application-desk/download',{'id':id,'doc':key},s1)['content'])
   post('application-desk/download',{'id':id,'doc':key},s2,404)
  d=detail();post('application-desk/save',{'id':id,'version':d['case']['version'],'status':'ready'},s1,409)
  post('application-desk/collection-complete',{'id':id,'version':d['case']['version']},s1)
  d=detail();self.assertEqual(d['collection']['completed'],1)
  # Use a collected transcript for the later country checklist, no duplicate.
  post('application-desk/upload',{'id':id,'version':d['case']['version'],'doc':'transcript','filename':'transcript.pdf','content':base64.b64encode(sample_pdf('Fictional transcript')).decode()},s1)
  d=detail();self.assertEqual(d['collection']['completed'],0)
  post('application-desk/destination',{'id':id,'version':d['case']['version'],'country':'USA','institution':'Fictional University','source':'Fictional checklist 2027','confirmed':False},s1)
  d=detail();transcripts=[x for x in d['documents'] if x['label']=='Official academic transcript' and x['checklist']]
  self.assertEqual(len(transcripts),1);self.assertEqual(transcripts[0]['status'],'Received')
  from PIL import Image
  import io
  image=io.BytesIO();Image.new('RGB',(100,60),'white').save(image,format='PNG');image_raw=image.getvalue()
  post('application-desk/upload',{'id':id,'version':d['case']['version'],'doc':'photo','filename':'photo.png','content':base64.b64encode(image_raw).decode()},s1)
  post('application-desk/download',{'id':id,'doc':'photo','reviewedCopy':True},s1,409)
  d=detail();post('application-desk/review',{'id':id,'version':d['case']['version'],'doc':'photo','status':'Verified'},a)
  copy=post('application-desk/download',{'id':id,'doc':'photo','reviewedCopy':True},s1);self.assertTrue(copy['filename'].startswith('MAPID-reviewed-'))
  self.assertGreater(Image.open(io.BytesIO(base64.b64decode(copy['content']))).height,60)
  self.assertEqual(base64.b64decode(post('application-desk/download',{'id':id,'doc':'photo'},s1)['content']),image_raw)
  d=detail();self.assertEqual(d['destination']['country'],'USA');self.assertTrue(any('I-20' in x['label'] for x in d['documents']))
  self.assertEqual(next(x for x in d['documents'] if x['doc_key']=='passport')['status'],'Verified')
  post('application-desk/add-document',{'id':id,'version':d['case']['version'],'label':'Professional licence','required':True},s1)
  d=detail();key=next(x['doc_key'] for x in d['documents'] if x['label']=='Professional licence')
  post('application-desk/request',{'id':id,'version':d['case']['version'],'doc':key},s1,400)
  post('application-desk/request',{'id':id,'version':d['case']['version'],'doc':key,'sent':True},s1)
  self.assertEqual(next(r for r in queue(a) if r['lead_id']==id)['requested'],1)
  d=detail();post('application-desk/upload',{'id':id,'version':d['case']['version'],'doc':key,'filename':'licence.pdf','content':base64.b64encode(sample_pdf('Fictional')).decode()},s1)
  d=detail();post('application-desk/review',{'id':id,'version':d['case']['version'],'doc':key,'status':'Verified'},a)
  d=detail();post('application-desk/destination',{'id':id,'version':d['case']['version'],'country':'USA','confirmed':True},s1)
  post('application-desk/share',{'id':id,'documents':[key],'consent':True},s2,404)
  shared=post('application-desk/share',{'id':id,'documents':[key,'photo'],'consent':True},s1)
  self.assertTrue(shared['combined'],shared.get('warning'));self.assertIn('Professional licence',shared['text'])
  from pypdf import PdfReader
  import io
  self.assertGreaterEqual(len(PdfReader(io.BytesIO(base64.b64decode(shared['pdf']))).pages),2)
  d=detail();post('application-desk/save',{'id':id,'version':d['case']['version'],'status':'ready'},s1);self.assertEqual(detail()['case']['status'],'ready')
  post('application-desk/sync',{});self.assertEqual(len([r for r in queue(a) if r['lead_id'] in ids]),2)
