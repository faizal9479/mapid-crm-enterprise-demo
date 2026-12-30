import os, io, json, sys, types, unittest
from unittest.mock import patch
from cloud_store import demo_password
from app import app
# Fake PG transaction boundary: checks WSGI and persisted state reload across
# independent invocations. Does not validate real PostgreSQL network or lock semantics.
class FakePG:
 payload=None
 def __init__(self,*a,**kw):self.pending=FakePG.payload
 def execute(self,sql,args=()):
  if sql.startswith('SELECT payload'):return types.SimpleNamespace(fetchone=lambda:(self.pending,) if self.pending else None)
  if sql.startswith('INSERT INTO mapid_demo_state') or sql.startswith('UPDATE mapid_demo_state'):self.pending=args[0]
  return self
 def commit(self):FakePG.payload=self.pending
 def rollback(self):self.pending=FakePG.payload
 def close(self):pass
class CloudTest(unittest.TestCase):
 def test_cloud(self):
  FakePG.payload=None
  secret='fake-secret-for-testing-'+'a'*40
  env={'DATABASE_URL':'postgresql://example.invalid/demo','MAPID_DEMO_SECRET':secret,'MAPID_DEMO_HOST':'crm-demo.example.invalid'}
  cookies={};host=env['MAPID_DEMO_HOST'];scope='1'*32
  def req(method,path,body=None,cookie='',csrf='',origin=None,host_override=None):
   data=json.dumps(body).encode() if body is not None else b''
   h={'REQUEST_METHOD':method,'PATH_INFO':path,'HTTP_HOST':host_override or host,'HTTP_ORIGIN':origin or 'https://'+host,'HTTP_COOKIE':cookie,'HTTP_X_CSRF_TOKEN':csrf,'CONTENT_LENGTH':str(len(data)),'CONTENT_TYPE':'application/json','wsgi.input':io.BytesIO(data)}
   out={}
   def response(status,headers):out.update(status=int(status[:3]),headers=dict(headers))
   raw=b''.join(app(h,response));return out['status'],out['headers'],raw
  with patch.dict(os.environ,env),patch.dict(sys.modules,{'psycopg':types.SimpleNamespace(connect=FakePG)}):
   self.assertEqual(req('GET','/')[0],200)
   self.assertEqual(req('GET','/application-desk-ui.js')[0],200)
   self.assertEqual(req('GET','/',host_override='wrong.invalid')[0],403)
   path='/api/t/'+scope+'/'
   self.assertEqual(req('GET',path+'workspaces')[0],200)
   email='caller1@mapid-demo.example.invalid'
   self.assertEqual(req('POST',path+'login',{'email':email,'password':'123123'})[0],401)
   result=req('POST',path+'login',{'email':email,'password':demo_password(secret,email)})
   self.assertEqual(result[0],200,result);self.assertIn('Secure',result[1]['Set-Cookie']);cookie=result[1]['Set-Cookie'].split(';')[0]
   result=req('GET',path+'me',cookie=cookie);self.assertEqual(result[0],200);me=json.loads(result[2]);self.assertEqual(me['job'],'caller1')
   data={'name':'Fictional Demo','phone':'9000008899','services':['Study Abroad'],'interest':'Interested','source':'Direct Call'}
   self.assertEqual(req('POST',path+'telecalling/intake',data,cookie,me['csrf'],origin='https://wrong.invalid')[0],403)
   result=req('POST',path+'telecalling/intake',data,cookie,me['csrf']);self.assertEqual(result[0],200,result)
   lead=json.loads(result[2])['id']
   result=req('POST',path+'telecalling/detail',{'id':lead},cookie,me['csrf']);self.assertEqual(result[0],200,result)
   self.assertEqual(json.loads(result[2])['lead']['name'],'Fictional Demo')
   self.assertEqual(req('GET',path+'application-desk/queue',cookie=cookie)[0],403)
   self.assertEqual(req('GET','/api/dev-version')[0],404)
if __name__=='__main__':unittest.main()
