"""Ready2Care membership server. Keep its database outside the public site folder."""
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qs
from http.cookies import SimpleCookie
from wsgiref.simple_server import make_server
import os, sqlite3, json, hashlib, hmac, secrets, time, re, mimetypes, argparse, getpass, smtplib, ssl
from email.message import EmailMessage

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('READY2CARE_DB', str(ROOT.parent / 'private' / 'ready2care.sqlite3'))).resolve()
APP_URL = os.environ.get('READY2CARE_URL', 'http://127.0.0.1:8766').rstrip('/')
ADMIN_EMAIL = os.environ.get('READY2CARE_ADMIN_EMAIL', 'mariaritchie1980@outlook.com').strip().lower()
STRIPE_KEY = os.environ.get('STRIPE_RESTRICTED_KEY', '')
WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET', '')
LIVE = os.environ.get('READY2CARE_LIVE_PAYMENTS', 'false').lower() == 'true'
SECURE = APP_URL.startswith('https://')
PUBLIC = {'index.html','join.html','login.html','admin-login.html','admin-setup.html','account.html','admin.html','sources.html','career-center.html','verify-email.html','support.html'}
ALLOWED_SUFFIXES = {'.html','.css','.js','.json','.jpg','.jpeg','.png','.svg','.webp','.ico'}
API_VERSION = '2026-08-26.dahlia'
SITE_SETTINGS=json.loads((ROOT/'site-settings.json').read_text(encoding='utf-8'))
PAYMENT_PROVIDER=SITE_SETTINGS.get('paymentProvider','stripe')

class Error(Exception):
 def __init__(self, status, message): self.status, self.message = status, message

def connection():
 db=sqlite3.connect(DB, timeout=15);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON');return db

def initialize():
 DB.parent.mkdir(parents=True, exist_ok=True)
 with connection() as db:
  db.executescript('''
   CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,name TEXT NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','member')),paid INTEGER NOT NULL DEFAULT 0,created INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS setup(token TEXT PRIMARY KEY,expires INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,count INTEGER NOT NULL,expires INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS purchases(session_id TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),payment_intent TEXT,paid INTEGER NOT NULL DEFAULT 0,created INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,created INTEGER NOT NULL);
  ''')
  columns={r['name'] for r in db.execute('PRAGMA table_info(users)')}
  if 'email_verified' not in columns:
   db.execute('ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0')
   db.execute("UPDATE users SET email_verified=1 WHERE role='admin' OR paid=1")
  db.execute('CREATE TABLE IF NOT EXISTS email_verifications(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),expires INTEGER NOT NULL)')
  db.executescript('''
   CREATE TABLE IF NOT EXISTS support_threads(id TEXT PRIMARY KEY,member_id TEXT NOT NULL REFERENCES users(id),subject TEXT NOT NULL,category TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',created INTEGER NOT NULL,updated INTEGER NOT NULL,member_read INTEGER NOT NULL DEFAULT 0,admin_read INTEGER NOT NULL DEFAULT 0);
   CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY AUTOINCREMENT,thread_id TEXT NOT NULL REFERENCES support_threads(id),sender_id TEXT NOT NULL REFERENCES users(id),body TEXT NOT NULL,created INTEGER NOT NULL);
   CREATE INDEX IF NOT EXISTS support_member ON support_threads(member_id,updated);
   CREATE INDEX IF NOT EXISTS support_conversation ON support_messages(thread_id,id);
  ''')

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def password_hash(password):
 salt=secrets.token_bytes(24);derived=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
 return 'pbkdf2_sha256$600000$'+salt.hex()+'$'+derived.hex()
def password_valid(password, stored):
 try:
  algorithm,rounds,salt,expected=stored.split('$')
  if algorithm!='pbkdf2_sha256':return False
  actual=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(rounds)).hex()
  return hmac.compare_digest(actual,expected)
 except (ValueError,TypeError):return False
def check_password(value):
 if not isinstance(value,str) or not 12<=len(value)<=128:raise Error(400,'Choose a password between 12 and 128 characters.')
def normalize_email(value):
 if not isinstance(value,str):raise Error(400,'Enter a valid email address.')
 value=value.strip().lower()
 if len(value)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value):raise Error(400,'Enter a valid email address.')
 return value
def session(environ):
 try:
  cookie=SimpleCookie(environ.get('HTTP_COOKIE',''));token=cookie['r2c_session'].value
 except Exception:return None
 with connection() as db:
  row=db.execute('SELECT u.*,s.csrf,s.token AS session_hash FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?',(digest(token),int(time.time()))).fetchone()
 return dict(row) if row else None
def require_user(environ, admin=False):
 user=session(environ)
 if not user:raise Error(401,'Please log in to continue.')
 if admin and user['role']!='admin':raise Error(403,'This area is for the Ready2Care administrator.')
 return user
def session_cookie(token, max_age):
 return 'r2c_session='+token+'; Path=/; HttpOnly; SameSite=Lax; Max-Age='+str(max_age)+('; Secure' if SECURE else '')
def create_session(user_id):
 token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(32);now=int(time.time())
 with connection() as db:
  db.execute('DELETE FROM sessions WHERE expires<=?',(now,))
  db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(token),user_id,csrf,now+86400))
 return token,csrf
def limit(key,maximum=12):
 now=int(time.time());key=digest(key)
 with connection() as db:
  row=db.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone()
  if row and row['expires']>now:
   if row['count']>=maximum:raise Error(429,'Too many attempts. Please wait 15 minutes and try again.')
   db.execute('UPDATE attempts SET count=count+1 WHERE key=?',(key,))
  else:db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(key,1,now+900))
  db.execute('DELETE FROM attempts WHERE expires<=?',(now,))
def same_origin(environ):
 if environ.get('HTTP_ORIGIN')!=APP_URL:raise Error(403,'Reload the page and try again from this website.')
 if environ.get('HTTP_SEC_FETCH_SITE')=='cross-site':raise Error(403,'Cross-site requests are not allowed.')
def csrf_check(environ,user):
 if not hmac.compare_digest(environ.get('HTTP_X_CSRF_TOKEN',''),user['csrf']):raise Error(403,'Reload the page before continuing.')
def read_body(environ):
 try:length=int(environ.get('CONTENT_LENGTH','0'))
 except ValueError:raise Error(400,'Invalid request.')
 if not 0<=length<=1000000:raise Error(413,'Request is too large.')
 return environ['wsgi.input'].read(length)
def data_body(environ):
 if environ.get('CONTENT_TYPE','').split(';')[0]!='application/json':raise Error(415,'Use a JSON request.')
 try:data=json.loads(read_body(environ))
 except (ValueError,UnicodeError):raise Error(400,'Invalid request.')
 if not isinstance(data,dict):raise Error(400,'Invalid request.')
 return data
def stripe_module():
 try:import stripe;return stripe
 except (ImportError,PermissionError):return None
def checkout_ready():
 # A reusable Square link alone cannot match a paid transaction to a member.
 # Do not enable paid signup until the selected provider can confirm access.
 if PAYMENT_PROVIDER=='square':return False
 return bool(STRIPE_KEY and WEBHOOK_SECRET and stripe_module())
def public_user(user):return {key:user.get(key,0) for key in ['id','email','name','role','paid','email_verified']}

def email_ready():
 return all(os.environ.get(k) for k in ('READY2CARE_SMTP_HOST','READY2CARE_SMTP_USER','READY2CARE_SMTP_PASSWORD','READY2CARE_EMAIL_FROM'))

def send_verification(user):
 if not email_ready():raise Error(503,'Verification email is not connected yet. Please try again after enrollment opens.')
 token=secrets.token_urlsafe(32);hashed=digest(token);now=int(time.time())
 with connection() as db:db.execute('INSERT INTO email_verifications VALUES(?,?,?)',(hashed,user['id'],now+86400))
 message=EmailMessage();message['Subject']='Verify your Ready2Care email';message['From']=os.environ['READY2CARE_EMAIL_FROM'];message['To']=user['email']
 message.set_content('Welcome to Ready2Care.\n\nVerify your email using this link within 24 hours:\n'+APP_URL+'/verify-email.html#'+token+'\n\nAfter verification, continue to the $80 one-time checkout. Membership starts after payment is confirmed. If you did not request this account, ignore this email.')
 try:
  host=os.environ['READY2CARE_SMTP_HOST'];port=int(os.environ.get('READY2CARE_SMTP_PORT','587'));context=ssl.create_default_context()
  if port==465:client=smtplib.SMTP_SSL(host,port,timeout=15,context=context)
  else:
   client=smtplib.SMTP(host,port,timeout=15);client.ehlo();client.starttls(context=context);client.ehlo()
  with client:
   client.login(os.environ['READY2CARE_SMTP_USER'],os.environ['READY2CARE_SMTP_PASSWORD']);client.send_message(message)
 except Exception:
  with connection() as db:db.execute('DELETE FROM email_verifications WHERE token=?',(hashed,))
  raise Error(502,'We could not send the verification email. Your account is saved; log in and use Resend verification email. No payment has been taken.')
 with connection() as db:db.execute('DELETE FROM email_verifications WHERE user_id=? AND token!=?',(user['id'],hashed));db.execute('DELETE FROM email_verifications WHERE expires<=?',(now,))

SUPPORT_CATEGORIES={'Account & login','Payment & membership','Study materials','Career tools','Technical issue','Other'}
def support_text(data,key,maximum):
 value=data.get(key,'')
 if not isinstance(value,str) or not 1<=len(value.strip())<=maximum:raise Error(400,'Enter '+key+' (up to '+str(maximum)+' characters).')
 return value.strip()

def support_thread(db,user,thread_id):
 if not isinstance(thread_id,str):raise Error(404,'Conversation not found.')
 row=db.execute('SELECT * FROM support_threads WHERE id=?',(thread_id,)).fetchone()
 if not row or (user['role']!='admin' and row['member_id']!=user['id']):raise Error(404,'Conversation not found.')
 return row

def support_api(environ,path):
 user=require_user(environ);method=environ['REQUEST_METHOD']
 if method=='GET':
  query=parse_qs(environ.get('QUERY_STRING',''))
  if path=='/api/support/threads':
   with connection() as db:
    where='' if user['role']=='admin' else ' WHERE t.member_id=?'
    args=() if user['role']=='admin' else (user['id'],)
    read='admin_read' if user['role']=='admin' else 'member_read'
    rows=db.execute('SELECT t.*,u.name AS member_name,(SELECT COUNT(*) FROM support_messages m JOIN users s ON s.id=m.sender_id WHERE m.thread_id=t.id AND m.id>t.'+read+' AND s.role!=?) AS unread FROM support_threads t JOIN users u ON u.id=t.member_id'+where+' ORDER BY t.updated DESC,t.id LIMIT 100',('admin' if user['role']=='admin' else 'member',)+args).fetchall()
   return {'threads':[dict(r) for r in rows],'limit':100},None
  if path=='/api/support/thread':
   thread_id=query.get('id',[''])[0]
   try:after=max(0,int(query.get('after',['0'])[0]))
   except ValueError:raise Error(400,'Invalid message position.')
   with connection() as db:
    thread=support_thread(db,user,thread_id)
    rows=db.execute('SELECT m.id,m.body,m.created,u.name AS sender_name,u.role AS sender_role FROM support_messages m JOIN users u ON u.id=m.sender_id WHERE m.thread_id=? AND m.id>? ORDER BY m.id LIMIT 200',(thread_id,after)).fetchall()
   return {'thread':dict(thread),'messages':[dict(r) for r in rows],'hasMore':len(rows)==200},None
  raise Error(404,'Support action not found.')
 if method!='POST':raise Error(405,'Method not allowed.')
 same_origin(environ);csrf_check(environ,user);data=data_body(environ)
 now=int(time.time())
 if path=='/api/support/new':
  limit(user['id']+'|support-new',10)
  subject=support_text(data,'subject',120);body=support_text(data,'message',4000);category=data.get('category')
  if not isinstance(category,str) or category not in SUPPORT_CATEGORIES:raise Error(400,'Choose a support category.')
  member_id=data.get('memberId') if user['role']=='admin' else user['id']
  if not isinstance(member_id,str):raise Error(400,'Choose a member to message.')
  thread_id=secrets.token_hex(16)
  with connection() as db:
   if not db.execute("SELECT 1 FROM users WHERE id=? AND role='member'",(member_id,)).fetchone():raise Error(400,'Choose a member to message.')
   db.execute('INSERT INTO support_threads(id,member_id,subject,category,created,updated) VALUES(?,?,?,?,?,?)',(thread_id,member_id,subject,category,now,now))
   message_id=db.execute('INSERT INTO support_messages(thread_id,sender_id,body,created) VALUES(?,?,?,?)',(thread_id,user['id'],body,now)).lastrowid
   read='admin_read' if user['role']=='admin' else 'member_read'
   db.execute('UPDATE support_threads SET '+read+'=? WHERE id=?',(message_id,thread_id))
  return {'id':thread_id},None
 if path not in ('/api/support/reply','/api/support/status','/api/support/read'):raise Error(404,'Support action not found.')
 with connection() as db:
  db.execute('BEGIN IMMEDIATE');thread=support_thread(db,user,data.get('id'))
  read='admin_read' if user['role']=='admin' else 'member_read'
  if path=='/api/support/reply':
   if thread['status']!='open':raise Error(409,'Reopen this conversation before replying.')
   body=support_text(data,'message',4000);limit_key=user['id']+'|support-reply'
   # Rate limiting is outside this transaction to avoid taking a second write lock.
   db.rollback()
   limit(limit_key,40)
   db.execute('BEGIN IMMEDIATE');thread=support_thread(db,user,data.get('id'))
   if thread['status']!='open':raise Error(409,'Reopen this conversation before replying.')
   message_id=db.execute('INSERT INTO support_messages(thread_id,sender_id,body,created) VALUES(?,?,?,?)',(thread['id'],user['id'],body,now)).lastrowid
   db.execute('UPDATE support_threads SET updated=?,'+read+'=? WHERE id=?',(now,message_id,thread['id']))
  elif path=='/api/support/status':
   state=data.get('status')
   if state not in ('open','closed'):raise Error(400,'Choose open or closed.')
   db.execute('UPDATE support_threads SET status=?,updated=? WHERE id=?',(state,now,thread['id']))
  else:
   last=db.execute('SELECT COALESCE(MAX(id),0) FROM support_messages WHERE thread_id=?',(thread['id'],)).fetchone()[0]
   seen=data.get('lastId',0)
   if not isinstance(seen,int) or isinstance(seen,bool) or not 0<=seen<=last:raise Error(400,'Invalid read position.')
   db.execute('UPDATE support_threads SET '+read+'=MAX('+read+',?) WHERE id=?',(seen,thread['id']))
 return {'ok':True},None

def handle_webhook(environ):
 stripe=stripe_module()
 if not stripe or not WEBHOOK_SECRET:raise Error(503,'Payment confirmation is not configured.')
 raw=read_body(environ)
 try:event=stripe.Webhook.construct_event(raw,environ.get('HTTP_STRIPE_SIGNATURE',''),WEBHOOK_SECRET)
 except Exception:raise Error(400,'Invalid payment confirmation signature.')
 if not isinstance(event,dict):event=event.to_dict()
 if bool(event.get('livemode'))!=LIVE:raise Error(400,'Payment environment mismatch.')
 now=int(time.time());obj=event['data']['object'];kind=event['type']
 with connection() as db:
  db.execute('BEGIN IMMEDIATE')
  if db.execute('SELECT 1 FROM events WHERE id=?',(event['id'],)).fetchone():return {'received':True}
  if kind in ('checkout.session.completed','checkout.session.async_payment_succeeded') and obj.get('payment_status')=='paid':
   purchase=db.execute('SELECT * FROM purchases WHERE session_id=?',(obj['id'],)).fetchone()
   if not purchase:raise Error(409,'Payment record is not ready; retry confirmation.')
   if obj.get('mode')!='payment' or obj.get('currency')!='usd' or obj.get('amount_total')!=8000 or obj.get('client_reference_id')!=purchase['user_id'] or obj.get('metadata',{}).get('membership')!='ready2care-one-time-v1':raise Error(400,'Payment does not match this membership.')
   if purchase['paid']!=-1:
    db.execute('UPDATE purchases SET paid=1,payment_intent=? WHERE session_id=?',(obj.get('payment_intent'),obj['id']))
    db.execute('UPDATE users SET paid=1 WHERE id=?',(purchase['user_id'],))
  elif kind in ('charge.refunded','charge.dispute.created'):
   # Suspend affected access for a dispute or full refund; partial refunds do not revoke it.
   if kind=='charge.dispute.created' or obj.get('amount_refunded',0)>=obj.get('amount',1):
    payment_intent=obj.get('payment_intent')
    if payment_intent:
     affected=db.execute('SELECT user_id FROM purchases WHERE payment_intent=?',(payment_intent,)).fetchall()
     db.execute('UPDATE purchases SET paid=-1 WHERE payment_intent=?',(payment_intent,))
     for row in affected:
      valid=db.execute('SELECT 1 FROM purchases WHERE user_id=? AND paid=1',(row['user_id'],)).fetchone()
      if not valid:db.execute('UPDATE users SET paid=0 WHERE id=?',(row['user_id'],))
  db.execute('INSERT INTO events VALUES(?,?)',(event['id'],now))
 return {'received':True}

def api(environ,path):
 method=environ['REQUEST_METHOD'];cookie=None
 if path.startswith('/api/support/'):return support_api(environ,path)
 if method=='GET' and path=='/api/status':
  return {'checkoutReady':checkout_ready(),'emailReady':email_ready(),'enrollmentReady':checkout_ready() and email_ready(),'paymentMode':'live' if PAYMENT_PROVIDER=='square' or LIVE else 'test','paymentProvider':PAYMENT_PROVIDER,'websiteDomain':SITE_SETTINGS.get('websiteDomain',''),'squareLinkConfigured':bool(SITE_SETTINGS.get('squarePaymentLink')),'price':80,'currency':'USD'},cookie
 if method=='GET' and path=='/api/admin/payment-settings':
  require_user(environ,True)
  return {'websiteDomain':SITE_SETTINGS.get('websiteDomain',''),'paymentProvider':PAYMENT_PROVIDER,'squarePaymentLink':SITE_SETTINGS.get('squarePaymentLink',''),'automaticActivationReady':checkout_ready()},cookie
 if method=='GET' and path=='/api/admin/readiness':
  require_user(environ,True)
  return {'checks':[
   {'label':'Support and private messaging','state':'Ready','detail':'Saved conversations, private member access, admin replies, and unread counts are available.'},
   {'label':'Verification email','state':'Configured' if email_ready() else 'Needs connection','detail':'A real inbox delivery test is required after the sending service is connected.'},
   {'label':'Square membership activation','state':'Needs connection' if PAYMENT_PROVIDER=='square' else ('Configured' if checkout_ready() else 'Needs connection'),'detail':'Your Square link is saved. Automatic transaction-to-member confirmation is not connected.' if PAYMENT_PROVIDER=='square' else 'Confirm payment notifications before opening enrollment.'},
   {'label':'Public website and HTTPS','state':'Local preview' if urlsplit(APP_URL).hostname in ('localhost','127.0.0.1') else ('HTTPS configured' if SECURE else 'Needs HTTPS'),'detail':'Your domain is saved as '+SITE_SETTINGS.get('websiteDomain','')+'. Public hosting, DNS, and secure access need to be verified.'},
   {'label':'Customer signup','state':'Open' if checkout_ready() and email_ready() else 'Closed until services are connected','detail':'New signup remains closed while verification email or payment confirmation is unavailable.'}
  ]},cookie
 if method=='GET' and path=='/api/me':
  user=session(environ)
  return {'user':public_user(user) if user else None,'csrf':user['csrf'] if user else None},cookie
 if method=='GET' and path=='/api/admin/members':
  require_user(environ,True)
  with connection() as db:rows=db.execute('SELECT id,email,name,paid,created,email_verified FROM users WHERE role=? ORDER BY created DESC',('member',)).fetchall()
  return {'members':[dict(row) for row in rows]},cookie
 if method!='POST':raise Error(404,'This page could not be found.')
 if path=='/api/stripe/webhook':return handle_webhook(environ),cookie
 same_origin(environ);data=data_body(environ)
 if path=='/api/verify-email':
  limit(environ.get('REMOTE_ADDR','local')+'|verify',20)
  token=data.get('token','')
  if not isinstance(token,str) or not 20<=len(token)<=128:raise Error(400,'This verification link is invalid. Request a new email from My Account.')
  with connection() as db:
   db.execute('BEGIN IMMEDIATE')
   row=db.execute('SELECT * FROM email_verifications WHERE token=? AND expires>?',(digest(token),int(time.time()))).fetchone()
   if not row:raise Error(400,'This verification link is expired or already used. Log in to check your account or request a new email.')
   db.execute('UPDATE users SET email_verified=1 WHERE id=?',(row['user_id'],));db.execute('DELETE FROM email_verifications WHERE user_id=?',(row['user_id'],))
  signed_in=session(environ)
  return {'verified':True,'accountMatched':bool(signed_in and signed_in['id']==row['user_id'])},cookie
 if path in ('/api/login','/api/signup','/api/admin/setup'):
  limit(environ.get('REMOTE_ADDR','local')+'|'+path)
  email=normalize_email(data.get('email'));password=data.get('password','');check_password(password)
  limit(email+'|'+path,8)
  if path=='/api/login':
   with connection() as db:row=db.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
   # Do equivalent hashing work even for an unknown account.
   valid=password_valid(password,row['password']) if row else password_valid(password,DUMMY_HASH)
   if not row or not valid:raise Error(401,'The email or password was not recognized.')
   if data.get('admin') is True and row['role']!='admin':raise Error(403,'Use Member Login for this account.')
   user=dict(row)
  else:
   name=data.get('name','').strip() if isinstance(data.get('name'),str) else ''
   if not 1<=len(name)<=100:raise Error(400,'Enter your name (up to 100 characters).')
   if path=='/api/admin/setup':
    if email!=ADMIN_EMAIL:raise Error(403,'Use the designated administrator email.')
    token=data.get('token','')
    if not isinstance(token,str):raise Error(403,'The setup link is invalid.')
    # One-use setup is consumed atomically with account creation.
    with connection() as db:
     db.execute('BEGIN IMMEDIATE')
     invitation=db.execute('SELECT * FROM setup WHERE token=? AND expires>?',(digest(token),int(time.time()))).fetchone()
     if not invitation or db.execute('SELECT 1 FROM users WHERE role=?',('admin',)).fetchone():raise Error(403,'This setup link is invalid, expired, or already used.')
     user={'id':secrets.token_hex(16),'email':email,'name':name,'role':'admin','paid':1,'email_verified':1}
     db.execute('INSERT INTO users(id,email,name,password,role,paid,created,email_verified) VALUES(?,?,?,?,?,?,?,?)',(user['id'],email,name,password_hash(password),'admin',1,int(time.time()),1))
     db.execute('DELETE FROM setup')
   else:
    if email==ADMIN_EMAIL:raise Error(409,'This account must use Admin Login.')
    if not email_ready() or not checkout_ready():raise Error(503,'Enrollment is not open yet. Email verification and payment checkout must both be connected before signup.')
    user={'id':secrets.token_hex(16),'email':email,'name':name,'role':'member','paid':0}
    try:
     with connection() as db:db.execute('INSERT INTO users(id,email,name,password,role,paid,created) VALUES(?,?,?,?,?,?,?)',(user['id'],email,name,password_hash(password),'member',0,int(time.time())))
    except sqlite3.IntegrityError:raise Error(409,'An account with this email already exists. Please log in.')
  token,csrf=create_session(user['id']);cookie=session_cookie(token,86400)
  result={'user':public_user(user),'csrf':csrf}
  if path=='/api/signup':
   try:send_verification(user);result['verificationSent']=True
   except Error as error:result['verificationSent']=False;result['message']=error.message
  return result,cookie
 user=require_user(environ);csrf_check(environ,user)
 if path=='/api/resend-verification':
  if user['email_verified']:return {'alreadyVerified':True},cookie
  limit(user['id']+'|resend',3);send_verification(user);return {'verificationSent':True},cookie
 if path=='/api/logout':
  with connection() as db:db.execute('DELETE FROM sessions WHERE token=?',(user['session_hash'],))
  return {'ok':True},session_cookie('',0)
 if path=='/api/password':
  limit(user['id']+'|password',6);current=data.get('currentPassword','');new=data.get('password','');check_password(new)
  if not isinstance(current,str) or len(current)>128 or not password_valid(current,user['password']):raise Error(401,'Your current password was not recognized.')
  with connection() as db:
   db.execute('UPDATE users SET password=? WHERE id=?',(password_hash(new),user['id']))
   db.execute('DELETE FROM sessions WHERE user_id=?',(user['id'],))
  token,csrf=create_session(user['id']);return {'ok':True,'csrf':csrf},session_cookie(token,86400)
 if path=='/api/checkout':
  if user['role']=='admin' or user['paid']:return {'alreadyMember':True},cookie
  if not checkout_ready():raise Error(503,'Enrollment payments are not available yet. No payment has been taken.')
  if not user['email_verified']:raise Error(403,'Verify your email before continuing to payment. Use Resend verification email in My Account.')
  limit(user['id']+'|checkout',6)
  stripe=stripe_module();client=stripe.StripeClient(STRIPE_KEY,stripe_version=API_VERSION)
  identifier='ready2care-onetime-'+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(8))
  try:
   checkout=client.v1.checkout.sessions.create({'mode':'payment','integration_identifier':identifier,'client_reference_id':user['id'],'customer_email':user['email'],'line_items':[{'price_data':{'currency':'usd','unit_amount':8000,'product_data':{'name':'Ready2Care membership — one-time fee'}},'quantity':1}],'metadata':{'membership':'ready2care-one-time-v1'},'success_url':APP_URL+'/account.html?payment=processing','cancel_url':APP_URL+'/account.html?payment=canceled'})
  except Exception:raise Error(502,'Checkout could not be started. Please try again later; do not enter payment details here.')
  if not isinstance(checkout,dict):checkout=checkout.to_dict()
  if bool(checkout.get('livemode'))!=LIVE:raise Error(503,'Checkout environment needs to be corrected by the administrator.')
  with connection() as db:db.execute('INSERT INTO purchases(session_id,user_id,created) VALUES(?,?,?)',(checkout['id'],user['id'],int(time.time())))
  return {'url':checkout['url']},cookie
 raise Error(404,'This action could not be found.')

DUMMY_HASH=password_hash('not-a-real-account-'+secrets.token_hex(16))
def application(environ,start_response):
 path=unquote(environ.get('PATH_INFO','/'));headers=[('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY'),('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")]
 if SECURE:headers.append(('Strict-Transport-Security','max-age=31536000'))
 try:
  if path.startswith('/api/'):
   payload,cookie=api(environ,path);body=json.dumps(payload).encode();headers.append(('Content-Type','application/json; charset=utf-8'))
   if cookie:headers.append(('Set-Cookie',cookie))
  else:
   if environ['REQUEST_METHOD'] not in ('GET','HEAD'):raise Error(405,'Method not allowed.')
   requested=path.lstrip('/') or 'index.html';file=(ROOT/requested).resolve()
   if file.parent!=ROOT or file.suffix.lower() not in ALLOWED_SUFFIXES or not file.is_file():raise Error(404,'This page could not be found.')
   # Executable scripts are public; private lesson data and HTML require membership.
   protected=(file.suffix=='.html' and file.name not in PUBLIC) or file.name in ('question-bank.json','lesson-catalog.json','skill-guide-catalog.json')
   user=session(environ)
   if protected and (not user or (user['role']!='admin' and not user['paid'])):
    location='/login.html' if not user else '/account.html'
    start_response('303 See Other',headers+[('Location',location)]);return [b'']
   if file.name in ('admin.html','admin-support.html') and (not user or user['role']!='admin'):
    start_response('303 See Other',headers+[('Location','/admin-login.html')]);return [b'']
   if file.name=='account.html' and not user:
    start_response('303 See Other',headers+[('Location','/login.html')]);return [b'']
   body=file.read_bytes();headers.append(('Content-Type',(mimetypes.guess_type(str(file))[0] or 'application/octet-stream')+('; charset=utf-8' if file.suffix in ('.html','.css','.js','.json') else '')))
  headers.append(('Content-Length',str(len(body))));start_response('200 OK',headers);return [b'' if environ['REQUEST_METHOD']=='HEAD' else body]
 except Error as error:
  body=json.dumps({'error':error.message}).encode();start_response(str(error.status)+' Error',headers+[('Content-Type','application/json; charset=utf-8')]);return [body]
 except Exception:
  # Never send keys, SQL details, tracebacks, or passwords to the browser.
  body=b'{"error":"The service could not complete this request. Please try again later."}';start_response('500 Internal Server Error',headers+[('Content-Type','application/json')]);return [body]

def setup_link():
 initialize()
 with connection() as db:
  if db.execute('SELECT 1 FROM users WHERE role=?',('admin',)).fetchone():raise SystemExit('The administrator already exists. Use Admin Login or the local reset-admin command.')
  token=secrets.token_urlsafe(32);db.execute('DELETE FROM setup');db.execute('INSERT INTO setup VALUES(?,?)',(digest(token),int(time.time())+86400))
 return APP_URL+'/admin-setup.html#'+token

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('command',choices=['serve','setup-admin','reset-admin'],nargs='?',default='serve');parser.add_argument('--port',type=int,default=8766);args=parser.parse_args();initialize()
 if args.command=='setup-admin':print(setup_link())
 elif args.command=='reset-admin':
  new=getpass.getpass('New administrator password (12–128 characters): ');check_password(new)
  if new!=getpass.getpass('Confirm new password: '):raise SystemExit('Passwords did not match.')
  with connection() as db:
   if not db.execute('SELECT 1 FROM users WHERE email=? AND role=?',(ADMIN_EMAIL,'admin')).fetchone():raise SystemExit('Administrator not created yet. Use setup-admin first.')
   db.execute('UPDATE users SET password=? WHERE email=?',(password_hash(new),ADMIN_EMAIL));db.execute('DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE role=?)',('admin',))
  print('Administrator password changed; existing admin sessions ended.')
 else:
  if urlsplit(APP_URL).hostname not in ('localhost','127.0.0.1') and not SECURE:raise SystemExit('Public hosting requires an HTTPS website address.')
  print('Ready2Care account server: '+APP_URL,flush=True)
  try:
   from waitress import serve
   serve(application,host='127.0.0.1',port=args.port,threads=4,max_request_body_size=1000000)
  except ImportError:
   print('Local preview only: install server dependencies for production hosting.',flush=True)
   make_server('127.0.0.1',args.port,application).serve_forever()
