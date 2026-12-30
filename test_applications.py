import unittest,io,zipfile,base64
from test_eligibility import EligibilityTest
class ApplicationTest(EligibilityTest):
 def test_05_application_workflow(self):
  a=self.login('mapid'); reviewer=self.login('mapid-review','mapid'); staff=self.login('mapid-staff');kh=self.login('khdc')
  lead=next(l for l in self.req('GET','leads',session=staff)[1]['leads'] if l['name']=='Training Candidate B')
  cat=self.req('GET','applications/catalog',session=a)[1];self.assertEqual(len(cat['templates']),224)
  self.assertEqual(self.req('GET','applications/catalog',session=kh)[0],403)
  self.assertEqual(self.req('POST','applications/master-add',{'name':'Training extra','instructions':'Synthetic'},session=staff)[0],403)
  r=self.req('POST','applications/master-add',{'name':'Training extra','instructions':'Synthetic only'},session=a);self.assertEqual(r[0],200);tid=r[1]['id']
  p=[{'id':'TPL-001','required':True},{'id':'TPL-002','required':True},{'id':tid,'required':False}]
  self.assertEqual(self.req('POST','applications/policy',{'rule':'TEST-3','items':p},session=a)[0],200)
  r=self.req('POST','applications/create',{'lead':lead['id'],'rule':'TEST-3'},session=staff);self.assertEqual(r[0],200);id=r[1]['id']
  def get(session=a):
   r=self.req('POST','applications/detail',{'id':id},session=session);self.assertEqual(r[0],200);return r[1]
  def act(action,session=a,**kw):
   return self.req('POST','applications/'+action,{'id':id,'version':get(session)['application']['version'],**kw},session=session)
  self.assertEqual(len(get()['documents']),3)
  self.assertEqual(self.req('POST','applications/detail',{'id':id},session=kh)[0],403)
  self.assertEqual(act('approve')[0],409);self.assertEqual(act('export')[0],409)
  self.assertEqual(act('refs',staff,registration='TRAIN-REG',agreement='TRAIN-AGR')[0],200)
  self.assertEqual(act('profile-review',staff,level=1)[0],403)
  self.assertEqual(act('profile-review',a,level=1)[0],200)
  self.assertEqual(act('profile-review',a,level=2)[0],403)
  self.assertEqual(act('profile-review',reviewer,level=2)[0],200)
  for d in get()['documents']:
   if not d['required']:continue
   def docact(action,session=a,**kw):
    row=next(x for x in get(session)['documents'] if x['id']==d['id'])
    return act(action,session,doc=d['id'],docVersion=row['version'],**kw)
   self.assertEqual(docact('attach',staff)[0],200)
   self.assertEqual(docact('review',staff,decision='level1',note='Test')[0],403)
   self.assertEqual(docact('review',a,decision='reject',note='Unclear sample')[0],200)
   self.assertEqual(docact('attach',staff)[0],200)
   self.assertEqual(docact('review',a,decision='level1',note='Checked')[0],200)
   self.assertEqual(docact('review',a,decision='level2',note='Checked')[0],403)
   self.assertEqual(docact('review',reviewer,decision='level2',note='Second check')[0],200)
   raw=self.req('POST','applications/download',{'id':id,'doc':d['id']},session=staff);self.assertEqual(raw[0],200);self.assertTrue(base64.b64decode(raw[1]['content']).startswith(b'%PDF-'))
  self.assertTrue(get()['ready']);self.assertEqual(act('approve',staff)[0],403);self.assertEqual(act('approve')[0],200);self.assertTrue(get()['approved'])
  out=act('export');self.assertEqual(out[0],200);z=zipfile.ZipFile(io.BytesIO(base64.b64decode(out[1]['xlsx'])));self.assertEqual(len(out[1]['sheets']),8);self.assertIn(b'TRAINING ONLY',z.read('xl/worksheets/sheet1.xml'))
  profile=self.req('POST','eligibility/profile',{'id':lead['id']},session=staff)[1]
  self.assertEqual(self.req('POST','eligibility/save',{'id':lead['id'],'version':profile['version'],'data':{**profile['data'],'p.degreePercent':81}},session=staff)[0],200)
  self.assertFalse(get()['approved']);self.assertEqual(act('export')[0],409)
if __name__=='__main__':unittest.main()
