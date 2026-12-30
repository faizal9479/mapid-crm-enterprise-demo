"""Original client lead intake; source headings and options remain unchanged."""
import json,datetime
import eligibility as E
import telecalling as T
FIELDS={f['canonical_key']:f for f in E.FIELDS}
SOURCE=T.CALL_SOURCES
ACTIONS=dict(E.CAT['reference']['source_actions'])
def staff_list(s,c):
 return [dict(r) for r in s.all('SELECT id,name,active FROM users WHERE company_id=? ORDER BY name',(c,))]
def checked_profile(s,c,data,need,previous=None):
 clean=E.validate(data)
 for k,v in clean.items():
  if E.EDIT[k]['mode']=='staff':
   need(s.one('SELECT 1 FROM users WHERE company_id=? AND id=? AND (active=1 OR id=?)',(c,v,(previous or {}).get(k,''))),400,'Invalid staff selection')
 return clean
def route(s,u,method,action,b,need,strval,phone,uid,now,j,dec):
 c=u['company_id'];s.access(u,'leads');s.access(u,'eligibility');need(s.company(c)['template']=='education',403,'Education workspace required')
 members=staff_list(s,c)
 if action=='catalog' and method=='GET':
  return {'fields':E.FIELDS,'extra':E.EXTRA,'staff':members,'actions':ACTIONS,'level2Required':T.REQUIRED,'reviewPolicy':{**T.review_policy(),'eligibilityKeys':T.eligibility_keys(s,c,dec)}}
 need(method=='POST',405,'Method not allowed')
 id=b.get('id');lead=s.scopedlead(u,strval(id)) if id else None
 if lead:
  row=s.one('SELECT * FROM profiles WHERE company_id=? AND lead_id=?',(c,id));data=dec(row['data']) if row else {};pv=row['version'] if row else 0
 else:data={};pv=0
 if action=='detail':
  need(lead,404,'Lead not found')
  assigned=s.one("SELECT h.at,u.name FROM profile_history h JOIN users u ON u.id=h.actor WHERE h.company_id=? AND h.lead_id=? AND h.field='c.owner' ORDER BY h.at DESC,h.rowid DESC LIMIT 1",(c,id))
  updated=s.one('SELECT MAX(at) AS at FROM profile_history WHERE company_id=? AND lead_id=?',(c,id))
  date=lambda t:datetime.datetime.fromtimestamp(t,datetime.timezone.utc).date().isoformat()
  derived={'e.assignedDate':date(assigned['at']) if assigned else 'Not recorded','e.assignedBy':assigned['name'] if assigned else 'Not recorded','e.lastUpdated':date(updated['at']) if updated and updated['at'] else 'Not recorded'}
  return {'lead':dict(lead),'data':data,'profileVersion':pv,'derived':derived,'checks':T.field_checks(s,u,lead,data,dec),'review':T.get_review(s,u,lead,data,pv,dec) if T.job(s,u)=='counsellor' else None}
 need(action=='save',404,'Not found')
 name=strval(b.get('name'),100);ph=phone(b.get('phone'));source=strval(b.get('source'),100)
 need(source in SOURCE or (lead and source==lead['source']),400,'Select an original lead source')
 owner=b.get('owner') or (lead['owner'] if lead else u['id'])
 if not lead or owner!=lead['owner']:
  need(owner==u['id'] or u['role']=='admin',403,'Only administrators assign another staff member')
  need(any(x['id']==owner and x['active'] for x in members),400,'Select active staff')
  need(T.can_receive(s,c,owner),409,'Counsellor is not available; choose staff who have started work')
 # Authoritative original status separate from the customizable Enterprise pipeline.
 new=checked_profile(s,c,b.get('data'),need,data)
 need(new.get('c.status') in FIELDS['c.status']['options'],400,'Select original present status')
 need(new.get('c.category') in FIELDS['c.category']['options'],400,'Select original file category')
 need(not s.one('SELECT 1 FROM leads WHERE company_id=? AND phone=? AND id<>?',(c,ph,id or '')),409,'Possible duplicate phone in this workspace')
 if lead:
  if T.job(s,u)=='counsellor':need(T.work_for(s,c,lead)['active'],409,'Counselling already submitted')
  need(type(b.get('leadVersion')) is int and b['leadVersion']==lead['version'] and type(b.get('profileVersion')) is int and b['profileVersion']==pv,409,'Record changed; reload and retry')
  s.db.execute('UPDATE leads SET name=?,phone=?,source=?,owner=?,version=version+1 WHERE company_id=? AND id=?',(name,ph,source,owner,c,id))
  if owner!=lead['owner']:T.assign_work(s,c,id,owner,now)
  changes={**{k:(lead[col],v) for k,col,v in [('c.name','name',name),('c.phone','phone',ph),('c.source','source',source),('c.owner','owner',owner)] if lead[col]!=v}}
 else:
  id=uid();stage=dec(s.company(c)['stages'])[0];s.db.execute('INSERT INTO leads(id,company_id,name,phone,source,stage,owner,created) VALUES(?,?,?,?,?,?,?,?)',(id,c,name,ph,source,stage,owner,now()))
  changes={k:(None,v) for k,v in [('c.name',name),('c.phone',ph),('c.source',source),('c.owner',owner)]}
 for k in set(data)|set(new):
  if data.get(k)!=new.get(k):changes[k]=(data.get(k),new.get(k))
 T.invalidate_checks(s,c,id,changes)
 for k,(before,after) in changes.items():s.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?,?,?,?)',(uid(),c,id,u['id'],k,j(before),j(after),now()))
 s.db.execute('INSERT INTO profiles VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data,version=excluded.version',(id,c,j(new),pv+1));s.log(u,'Original lead form saved',id)
 T.save_checks(s,u,s.scopedlead(u,id) if owner==u['id'] or u['role']=='admin' else lead,new,b.get('checks'),need,uid,now,j,dec)
 return {'id':id}
