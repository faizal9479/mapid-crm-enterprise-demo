import unittest,base64,io,zipfile
from test_enterprise import Test as Base
import eligibility as E
class EligibilityTest(Base):
 def test_04_original_rules(self):
  self.assertEqual(len(E.CAT['fields']),1312)
  self.assertEqual(len(E.CAT['reference']['templates']),224)
  self.assertEqual(len(E.RULES),150)
  self.assertEqual(len(E.DEMO_RULES),5)
  self.assertTrue(all(E.evaluate({},r)['status']=='Not evaluated' for r in E.RULES if r not in E.DEMO_RULES))
  a=self.login('mapid');staff=self.login('mapid-staff');kh=self.login('khdc')
  lead=next(l for l in self.req('GET','leads',session=a)[1]['leads'] if l['name']=='Training Candidate A');id=lead['id']
  status,p,_=self.req('POST','eligibility/profile',{'id':id},session=a);self.assertEqual(status,200)
  self.assertEqual(p['data']['p.degreePercent'],68)
  self.assertEqual(self.req('POST','eligibility/profile',{'id':id},session=kh)[0],403)
  self.assertEqual(self.req('GET','eligibility/rules',session=staff)[0],403)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id},session=staff,csrf=False)[0],403)
  results=self.req('POST','eligibility/evaluate',{'id':id},session=staff)[1]['results'];self.assertEqual([r['status'] for r in results],['Eligible (test)','Eligible (test)','Not eligible','Insufficient information','Manual review required'])
  self.assertEqual(self.req('POST','eligibility/rule-save',{'id':'RULE-001','budget':100},session=a)[0],403)
  self.assertEqual(self.req('POST','eligibility/rule-save',{'id':'TEST-1','budget':'3000000','tuition':'1500000'},session=a)[0],200)
  results=self.req('POST','eligibility/evaluate',{'id':id},session=a)[1]['results'];self.assertEqual(results[0]['status'],'Not eligible')
  data={**p['data'],'p.degreePercent':80,'p.maxBudgetINR':4000000,'p.maxTuitionINR':2000000}
  self.assertEqual(self.req('POST','eligibility/save',{'id':id,'version':p['version'],'data':data},session=a)[0],200)
  self.assertEqual(self.req('POST','eligibility/save',{'id':id,'version':p['version'],'data':data},session=a)[0],409)
  out=self.req('POST','eligibility/export',{'id':id,'selected':['TEST-1']},session=a);self.assertEqual(out[0],200)
  z=zipfile.ZipFile(io.BytesIO(base64.b64decode(out[1]['xlsx'])));sheet=z.read('xl/worksheets/sheet1.xml');self.assertIn(b'TEST-1',sheet);self.assertNotIn(b'TEST-2',sheet);self.assertIn(b'Eligible (test)',sheet)
  self.assertEqual(self.req('POST','eligibility/export',{'id':id,'selected':['RULE-001']},session=a)[0],400)
  self.assertGreaterEqual(self.req('POST','eligibility/profile',{'id':id},session=a)[1]['version'],2)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id,'data':{'p.degreePercent':101}},session=a)[0],400)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id,'data':{'p.ieltsOverall':5,'p.ieltsLowest':6}},session=a)[0],400)
  self.assertEqual(self.req('POST','eligibility/evaluate',{'id':id,'data':{}},session=a)[1]['results'][0]['status'],'Insufficient information')
if __name__=='__main__':unittest.main()
