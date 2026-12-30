"""Vercel WSGI entrypoint. Same CRM request router; no local web server."""
import os, io, http, re
from types import SimpleNamespace
from email.message import Message
from urllib.parse import quote
from server import Handler

class Request(Handler):
 def __init__(self,env,db,hosts,cloud=True):
  self.server=SimpleNamespace(db=db,server_port=8776,cloud=cloud,allowed_hosts=hosts)
  self.path=quote(env.get('PATH_INFO','/'),safe='/')
  self.headers=Message()
  for k,v in env.items():
   if k.startswith('HTTP_'):self.headers[k[5:].replace('_','-')]=v
  for key in ('CONTENT_LENGTH','CONTENT_TYPE'):
   if env.get(key):self.headers[key.replace('_','-')]=env[key]
  self.rfile=env['wsgi.input'];self.wfile=io.BytesIO();self.response_headers=[];self.status=500
 def send_response(self,code,message=None):self.status=code
 def send_header(self,k,v):self.response_headers.append((k,v))
 def end_headers(self):pass

def app(environ,start_response):
 db=os.environ.get('DATABASE_URL','')
 secret=os.environ.get('MAPID_DEMO_SECRET','')
 hosts={x.lower() for x in (os.environ.get('VERCEL_URL',''),os.environ.get('VERCEL_PROJECT_PRODUCTION_URL',''),os.environ.get('MAPID_DEMO_HOST','')) if x}
 if not db.startswith(('postgresql://','postgres://')) or len(secret)<32 or not hosts:
  start_response('503 Service Unavailable',[('Content-Type','text/plain'),('Cache-Control','no-store')]);return [b'Demo configuration pending. Contact the administrator.']
 method=environ.get('REQUEST_METHOD','GET')
 if method not in ('GET','POST'):
  start_response('405 Method Not Allowed',[('Content-Type','text/plain')]);return [b'Method not allowed']
 r=Request(environ,db,hosts);r.handle_request(method)
 headers=r.response_headers+[('X-Robots-Tag','noindex, nofollow, noarchive'),('Referrer-Policy','no-referrer'),('Strict-Transport-Security','max-age=31536000')]
 start_response(str(r.status)+' '+http.HTTPStatus(r.status).phrase,headers)
 return [r.wfile.getvalue()]
