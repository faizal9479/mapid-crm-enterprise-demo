from test_applications import ApplicationTest
import eligibility as E
class IntakeTest(ApplicationTest):
 def test_06_original_intake(self):
  a=self.login('mapid');staff=self.login('mapid-staff');kh=self.login('khdc')
  cat=self.req('GET','intake/catalog',session=a)[1]
  self.assertEqual(cat['fields'],E.FIELDS);self.assertEqual(len(cat['fields']),109)
  self.assertEqual(self.req('GET','intake/catalog',session=kh)[0],403)
  fields={x['canonical_key']:x for x in cat['fields']}
  source=fields['c.source']['options'][0];status=fields['c.status']['options'][0];category=fields['c.category']['options'][0]
  body={'name':'Synthetic intake test','phone':'9000004501','source':source,'data':{'c.status':status,'c.category':category,'c.initialCountries':fields['c.initialCountries']['options'][:2],'p.degreePercent':71,'c.created':'2026-12-29','p.degreeStatus':'Passed (Completed)'}}
  r=self.req('POST','intake/save',body,session=staff);self.assertEqual(r[0],200);id=r[1]['id']
  p=self.req('POST','intake/detail',{'id':id},session=staff)[1];self.assertEqual(p['data'],body['data']);self.assertEqual(p['lead']['source'],source)
  self.assertEqual(self.req('POST','eligibility/profile',{'id':id},session=staff)[1]['data'],body['data'])
  self.assertEqual(self.req('POST','intake/save',body,session=staff)[0],409)
  self.assertEqual(self.req('POST','intake/save',{**body,'phone':'9000004502','source':'not original'},session=staff)[0],400)
  self.assertEqual(self.req('POST','intake/save',{**body,'phone':'9000004502','data':{**body['data'],'e.lastHandledBy':'other-company-id'}},session=staff)[0],400)
  edit={**body,'id':id,'leadVersion':p['lead']['version'],'profileVersion':p['profileVersion'],'data':{**body['data'],'p.degreePercent':75}}
  self.assertEqual(self.req('POST','intake/save',edit,session=staff)[0],200)
  self.assertEqual(self.req('POST','intake/save',edit,session=staff)[0],409)
  legacy=next(x for x in self.req('GET','leads',session=a)[1]['leads'] if x['name']=='Sample candidate');r=self.req('POST','intake/detail',{'id':legacy['id']},session=a)[1]
  self.assertEqual(self.req('POST','intake/save',{'id':legacy['id'],'leadVersion':legacy['version'],'profileVersion':r['profileVersion'],'name':legacy['name'],'phone':legacy['phone'],'source':legacy['source'],'data':{'c.status':status,'c.category':category}},session=a)[0],200)
