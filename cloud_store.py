"""Bounded demo-only persisted SQLite image in a private PostgreSQL row.

Each invocation uses an in-memory SQLite connection. PostgreSQL row locking
serializes updates across instances; this is NOT the production database design.
"""
import sqlite3, os, hashlib, hmac, secrets
MAX_BYTES=32*1024*1024
def demo_password(secret,email):
 return 'Demo!'+hmac.new(secret.encode(),email.encode(),hashlib.sha256).hexdigest()[:24]+'A1'
def seed():
 import server as S
 db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON')
 store=S.Store.__new__(S.Store);store.db=db
 store.init()
 # Remove all generated login secrets; explicitly rotate every seeded account.
 secret=os.environ['MAPID_DEMO_SECRET']
 if len(secret)<32:raise RuntimeError('MAPID_DEMO_SECRET must be 32+ chars')
 for row in store.all('SELECT id,email FROM users'):
  salt=secrets.token_bytes(16);db.execute('UPDATE users SET salt=?,hash=? WHERE id=?',(salt,S.hashpw(demo_password(secret,row['email']),salt),row['id']))
 for i,(label,job) in enumerate([('Staff Faizal','caller1'),('Staff Jamshiya','caller2'),('Demo Counsellor 1','counsellor'),('Demo Counsellor 2','counsellor'),('Application Staff 1','application'),('Application Staff 2','application')]):
  mail=['caller1','caller2','counsellor1','counsellor2','application1','application2'][i]+'@mapid-demo.example.invalid'
  user,_=store.adduser('mapid',label,mail,'staff',demo_password(secret,mail))
  if job=='application':db.execute('INSERT INTO application_staff VALUES(?,?)',(user,'mapid'))
  else:db.execute('INSERT INTO staff_jobs VALUES(?,?,?)',(user,'mapid',job))
 db.commit();data=db.serialize();db.close();return data
class CloudConnection:
 def __init__(self,url,write=True):
  import psycopg
  self.pg=psycopg.connect(url,connect_timeout=8,sslmode="require")
  self.db=None
  self.write=write
  try:
   # Read-only requests take a consistent committed snapshot without blocking writers.
   query='SELECT payload FROM mapid_demo_state WHERE id=1'+(' FOR UPDATE' if write else '')
   try:
    if write:self.pg.execute("SET LOCAL lock_timeout = '8s'")
    row=self.pg.execute(query).fetchone()
   except Exception as exc:
    if getattr(exc,'sqlstate',None)!='42P01':raise
    self.pg.rollback();row=None
   if row is None:
    # Only initial setup needs the advisory lock and schema creation.
    self.pg.rollback()
    self.pg.execute("SET LOCAL lock_timeout = '8s'")
    self.pg.execute('SELECT pg_advisory_xact_lock(914043)')
    self.pg.execute('CREATE TABLE IF NOT EXISTS mapid_demo_state (id INTEGER PRIMARY KEY CHECK(id=1), payload BYTEA NOT NULL)')
    row=self.pg.execute('SELECT payload FROM mapid_demo_state WHERE id=1 FOR UPDATE').fetchone()
    if row is None:
     payload=seed();self.pg.execute('INSERT INTO mapid_demo_state(id,payload) VALUES(1,%s)',(payload,))
    else:payload=bytes(row[0])
    self.write=True
   else:payload=bytes(row[0])
   self.db=sqlite3.connect(':memory:');self.db.deserialize(payload);self.db.row_factory=sqlite3.Row
   self.db.execute('PRAGMA foreign_keys=ON')
   if not self.write:self.db.execute('PRAGMA query_only=ON')
   self.base_changes=self.db.total_changes
   self.initial=row is None
  except BaseException:
   if self.db:self.db.close()
   self.pg.close();raise
 def execute(self,*args):return self.db.execute(*args)
 def executemany(self,*args):return self.db.executemany(*args)
 def executescript(self,*args):return self.db.executescript(*args)
 def commit(self):
  # Preserve SQLite handler's deliberate intermediate commits (login throttle)
  # while retaining the global DB lock until the request completes.
  self.db.commit()
  if self.db.total_changes!=self.base_changes:
   if not self.write:raise sqlite3.OperationalError('Read-only request attempted to modify database')
   payload=self.db.serialize()
   if len(payload)>MAX_BYTES:raise sqlite3.OperationalError('Demo database storage limit exceeded')
   self.pg.execute('UPDATE mapid_demo_state SET payload=%s WHERE id=1',(payload,))
   self.base_changes=self.db.total_changes;self.initial=False
  self.committed=True
 def finish(self):
  self.pg.commit();self.finished=True
 def close(self):
  # Last explicitly committed state, never uncommitted SQLite changes.
  try:
   if getattr(self,'finished',False):pass
   elif getattr(self,'committed',False):self.pg.commit()
   else:self.pg.rollback()
  finally:
   self.db.close();self.pg.close()
