import tempfile,subprocess,sys,time,unittest,json,http.client,socket
from pathlib import Path
from server import Store
class Test(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.dir=tempfile.TemporaryDirectory();cls.path=Path(cls.dir.name)/'sample.sqlite3';s=Store(cls.path);cls.accts=s.init();s.db.close()
  with socket.socket() as sock:sock.bind(('127.0.0.1',0));cls.port=sock.getsockname()[1]
  cls.proc=subprocess.Popen([sys.executable,'server.py','serve','--db',str(cls.path),'--port',str(cls.port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  for i in range(50):
   try:cls.req('GET','workspaces');break
   except OSError:time.sleep(.1)
 @classmethod
 def tearDownClass(cls):cls.proc.terminate();cls.proc.wait();cls.dir.cleanup()
 @classmethod
 def req(cls,m,p,b=None,session=None,csrf=True,origin=True):
  c=http.client.HTTPConnection('127.0.0.1',cls.port,timeout=6);headers={}
  if m=='POST':headers['Content-Type']='application/json';headers['Origin']='http://127.0.0.1:'+str(cls.port) if origin else 'https://bad.invalid'
  if session:headers['Cookie']=session[0];headers.update({'X-CSRF-Token':session[1]} if csrf else {})
  c.request(m,'/api/'+p,json.dumps(b) if b is not None else None,headers);r=c.getresponse();raw=r.read();cookie=r.getheader('Set-Cookie');c.close();return r.status,json.loads(raw),cookie
 def login(self,alias,company=None):
  status,_,cookie=self.req('POST','login',{'company':company or alias.removesuffix('-staff'),**self.accts[alias]});self.assertEqual(status,200);self.assertIn('HttpOnly',cookie);self.assertIn('SameSite=Strict',cookie);session=(cookie.split(';')[0],'');status,d,_=self.req('GET','me',session=session);self.assertEqual(status,200);return session[0],d['csrf']
 def test_01_login_and_isolation(self):
  status,d,_=self.req('GET','workspaces');self.assertEqual(status,200);self.assertGreaterEqual(len(d['companies']),6)
  self.assertEqual(self.req('GET','leads')[0],401)
  self.assertEqual(self.req('POST','login',{'company':'khdc',**self.accts['mapid']})[0],401)
  a=self.login('mapid');b=self.login('khdc');m=self.req('GET','me',session=a)[1];k=self.req('GET','me',session=b)[1]
  self.assertNotEqual(m['company']['hero'],k['company']['hero']);self.assertNotEqual(m['company']['stages'],k['company']['stages'])
  x=self.req('GET','leads',session=a)[1]['leads'][0];y=self.req('GET','leads',session=b)[1]['leads'][0]
  self.assertEqual(x['company_id'],'mapid');self.assertEqual(y['company_id'],'khdc')
  self.assertEqual(self.req('POST','leads/update',{'id':x['id'],'version':1,'stage':k['company']['stages'][0]},session=b)[0],404)
  self.assertEqual(self.req('POST','leads',{'name':'Fiction','phone':'9000000001','source':'Manual'},session=a)[0],409)
  self.assertEqual(self.req('POST','leads',{'name':'Fiction','phone':'9000000010','source':'Manual'},session=a)[0],200)
  self.assertEqual(self.req('POST','leads',{'name':'Fiction','phone':'9000000010','source':'Manual'},session=b)[0],200)
  self.assertEqual(self.req('POST','leads',{'name':'Fiction','phone':'9000000011','source':'Manual'},session=a,csrf=False)[0],403)
  self.assertEqual(self.req('POST','leads',{'name':'Fiction','phone':'9000000011','source':'Manual'},session=a,origin=False)[0],403)
 def test_02_company_create(self):
  p=self.login('platform');a=self.login('mapid');self.assertEqual(self.req('GET','companies',session=a)[0],403);self.assertEqual(self.req('GET','leads',session=p)[0],403)
  state,d,_=self.req('POST','companies',{'name':'Fictional logistics','email':'owner@example.invalid','template':'custom','password':'Demo!1234'},session=p);self.assertEqual(state,200);id=d['id'];self.accts['new']={'email':'owner@example.invalid','password':'Demo!1234'};n=self.login('new',id)
  self.assertEqual(self.req('GET','leads',session=n)[1]['leads'],[])
  self.assertEqual(self.req('POST','config',{'stages':['New','Review','Done'],'modules':['leads','reports','projects']},session=n)[0],200)
  self.assertEqual(self.req('GET','me',session=n)[1]['company']['stages'],['New','Review','Done'])
  self.assertEqual(self.req('POST','leads',{'name':'Demo','phone':'9000000010','source':'Manual'},session=n)[0],200)
  self.assertEqual(self.req('POST','config',{'stages':['Review','Done'],'modules':['leads']},session=n)[0],409)
 def test_03_roles_and_password(self):
  a=self.login('hr');s=self.login('hr-staff');other=self.login('khdc');self.assertEqual(self.req('GET','team',session=s)[0],403)
  self.assertEqual(self.req('GET','reports',session=s)[0],403)
  self.assertEqual(self.req('POST','config',{'stages':['New','Done'],'modules':['leads']},session=s)[0],403)
  members=self.req('GET','team',session=a)[1]['members'];staff=next(x for x in members if x['role']=='staff')
  self.assertEqual(self.req('POST','team/active',{'id':staff['id'],'active':False},session=other)[0],404)
  self.assertEqual(self.req('POST','team',{'name':'Example','email':'new@example.invalid','role':'platform','password':'Demo!1234'},session=a)[0],400)
  self.assertEqual(self.req('POST','team',{'name':'Example','email':'new@example.invalid','role':'staff','password':'weak'},session=a)[0],400)
  self.assertEqual(self.req('POST','team',{'name':'Example','email':'new@example.invalid','role':'staff','password':'Demo!1234'},session=a)[0],200)
  self.assertEqual(self.req('POST','leads',{'name':'Private HR lead','phone':'9000000022','source':'Manual'},session=a)[0],200)
  self.assertFalse(any(x['phone']=='9000000022' for x in self.req('GET','leads',session=s)[1]['leads']))
  lead=next(x for x in self.req('GET','leads',session=a)[1]['leads'] if x['phone']=='9000000022')
  self.assertEqual(self.req('POST','leads/update',{'id':lead['id'],'version':1,'stage':'Screening','owner':staff['id']},session=a)[0],200)
  self.assertTrue(any(x['id']==lead['id'] for x in self.req('GET','leads',session=s)[1]['leads']))
  self.assertEqual(self.req('POST','leads/update',{'id':lead['id'],'version':1,'stage':'Interview'},session=s)[0],409)
  self.assertEqual(self.req('POST','team/active',{'id':staff['id'],'active':False},session=a)[0],200)
  self.assertEqual(self.req('GET','me',session=s)[0],401)
  self.assertEqual(self.req('POST','password',{'old':self.accts['hr']['password'],'password':'New!12345','confirm':'Wrong!234'},session=a)[0],400)
  self.assertEqual(self.req('POST','password',{'old':self.accts['hr']['password'],'password':'New!12345','confirm':'New!12345'},session=a)[0],200)
  self.assertEqual(self.req('GET','me',session=a)[0],401)
if __name__=='__main__':unittest.main(verbosity=2)
