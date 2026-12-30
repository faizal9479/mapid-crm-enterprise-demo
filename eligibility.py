"""Local sample engine. Only original training-only test rules are executable."""
import json, math, datetime, re
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO
ROOT=Path(__file__).parent
CAT=json.loads((ROOT/'data/source-catalog.json').read_text(encoding='utf-8'))
REF=json.loads((ROOT/'data/rule-reference.json').read_text(encoding='utf-8'))
FIELDS=[f for f in CAT['fields'] if f['stage']=='lead']
EXTRA=[dict(canonical_key=k,heading=h,mode=m,options=[],min=lo,max=hi) for k,h,m,lo,hi in [
 ('p.address','Full contact address (optional)','text',None,None),('p.nationality','Nationality','text',None,None),('p.residence','Country of residence','text',None,None),
 ('p.ieltsOverall','IELTS overall score','number',0,9),('p.ieltsLowest','Lowest IELTS band','number',0,9),
 ('p.maxBudgetINR','Maximum total budget (INR)','number',0,1000000000),('p.maxTuitionINR','Maximum annual tuition (INR)','number',0,1000000000)]]
CORE={'c.id','c.name','c.phone','c.source','c.owner','c.age','c.nextAction'}
EDIT={f['canonical_key']:f for f in FIELDS+EXTRA if f['canonical_key'] not in CORE and f['mode'] not in ('readonly','owner') and not f.get('protected') and not f.get('finance_only')}
RULES=[dict(zip(REF['source_headers'],r['values'])) for r in REF['rows']]
DEMO_RULES=[r for r in RULES if r.get('Rule status')=='Test' and r.get('Country')=='TRAINING ONLY']
SCHEMA="""
CREATE TABLE IF NOT EXISTS profiles(lead_id TEXT PRIMARY KEY REFERENCES leads(id), company_id TEXT NOT NULL REFERENCES companies(id), data TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS profile_history(id TEXT PRIMARY KEY, company_id TEXT NOT NULL, lead_id TEXT NOT NULL, actor TEXT NOT NULL, field TEXT NOT NULL, before_value TEXT, after_value TEXT, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rule_overrides(company_id TEXT NOT NULL, rule_id TEXT NOT NULL, data TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(company_id,rule_id));
"""
def finite(v):
 try:
  n=float(v)
  return n if math.isfinite(n) else None
 except (TypeError,ValueError):return None
class ProfileValueError(ValueError):
 def __init__(self,message,field=None):super().__init__(message);self.field=field
def validate(data):
 if not isinstance(data,dict) or len(data)>len(EDIT):raise ProfileValueError('Invalid candidate profile')
 out={}
 for k,v in data.items():
  if k not in EDIT:raise ProfileValueError('Unknown candidate field')
  f=EDIT[k];mode=f['mode']
  if v is None or v=='' or v==[]:continue
  if mode=='multi':
   if not isinstance(v,list) or len(v)>100 or not all(isinstance(x,str) and x in f['options'] for x in v):raise ProfileValueError(f['heading']+': choose valid options',k)
  elif k in ('p.gap','p.workYears'):
   n=finite(v)
   if n is None or n<0 or n>100:raise ProfileValueError(f['heading']+': enter years between 0 and 100',k)
   v=str(int(n)) if n.is_integer() else str(n)
  elif mode=='number':
   n=finite(v);lo=f.get('min');hi=f.get('max')
   if n is None or isinstance(lo,(int,float)) and n<lo or isinstance(hi,(int,float)) and n>hi:raise ProfileValueError(f['heading']+': enter a valid number within the allowed range',k)
   v=n
  else:
   if not isinstance(v,str) or len(v)>2000:raise ProfileValueError(f['heading']+': enter a valid value',k)
   if mode=='select' and v not in f['options']:raise ProfileValueError(f['heading']+': select an original option',k)
   if mode=='date':
    try:datetime.date.fromisoformat(v)
    except ValueError:raise ProfileValueError(f['heading']+': enter a valid date',k)
  out[k]=v
 if out.get('p.ieltsLowest',0)>out.get('p.ieltsOverall',9):raise ProfileValueError('Lowest IELTS band cannot exceed overall score','p.ieltsLowest')
 return out
def evaluate(data,r):
 # Unapproved reference rows must never be evaluated, even if criteria are populated.
 if r.get('Rule status')!='Test' or r.get('Country')!='TRAINING ONLY':
  return {'status':'Not evaluated','checks':[]}
 checks=[]
 def minimum(label,val,limit,op='min'):
  n=finite(val);t=finite(limit)
  if t is None:return
  status='Missing' if n is None else ('Passed' if (n>=t if op=='min' else n<=t) else 'Failed')
  checks.append(dict(label=label,status=status,required=t,actual=n))
 minimum('Bachelor academic percentage',data.get('p.degreePercent'),r.get('Minimum academic %'))
 # Bachelor completion must be explicitly recorded; never infer graduation from marks.
 degree=data.get('p.degreeStatus')
 checks.append(dict(label='Completed bachelor qualification',status='Missing' if not degree or degree=='Unknown' else ('Passed' if degree=='Passed (Completed)' else 'Failed'),required='Completed',actual=degree))
 minimum('IELTS overall',data.get('p.ieltsOverall'),r.get('Minimum IELTS overall'))
 minimum('Lowest IELTS band',data.get('p.ieltsLowest'),r.get('Minimum IELTS each band'))
 try:
  d=datetime.date.fromisoformat(data.get('p.dob',''));today=datetime.date.today();age=today.year-d.year-((today.month,today.day)<(d.month,d.day))
  if age<0 or age>120:age=None
 except ValueError:age=None
 minimum('Age',age,r.get('Maximum age'),'max')
 minimum('Total budget INR',data.get('p.maxBudgetINR'),r.get('Minimum budget INR'))
 minimum('Annual tuition INR',data.get('p.maxTuitionINR'),r.get('Demo annual tuition INR'))
 s={v['status'] for v in checks}
 status='Not eligible' if 'Failed' in s else 'Insufficient information' if 'Missing' in s else 'Manual review required' if r.get('Other manual checks') not in ('None','',None) else 'Eligible (test)'
 return {'status':status,'checks':checks}
def xlsx(rows):
 # Inline strings avoid spreadsheet formula execution. Minimal open XML workbook.
 def cell(val):return '<c t="inlineStr"><is><t xml:space="preserve">'+escape(str(val if val is not None else '')[:32000])+'</t></is></c>'
 sheet='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+''.join('<row r="%d">'%(i+1)+''.join(cell(v) for v in row)+'</row>' for i,row in enumerate(rows))+'</sheetData></worksheet>'
 b=BytesIO()
 with ZipFile(b,'w',ZIP_DEFLATED) as z:
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
  z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Eligibility test" sheetId="1" r:id="rId1"/></sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
  z.writestr('xl/worksheets/sheet1.xml',sheet)
 return b.getvalue()
