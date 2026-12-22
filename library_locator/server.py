import os, json, sqlite3, secrets, hashlib, hmac, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from http.cookies import SimpleCookie
from threading import Lock
BASE=os.path.dirname(__file__); DB=os.path.join(BASE,'library.db')
SEED=[('CS','Introduction to Algorithms','Cormen et al.',1,2,3,2),('CS','Clean Code','Robert C. Martin',1,3,2,2),('CS','Computer Networks','Andrew S. Tanenbaum',2,1,2,0),('CS','Database System Concepts','Silberschatz et al.',2,4,3,1),('ECE','Digital Design','M. Morris Mano',1,1,3,2),('ECE','Signals and Systems','Oppenheim and Willsky',1,3,2,1),('ECE','Microelectronic Circuits','Sedra and Smith',2,2,2,2),('ROBOTICS','Introduction to Robotics','John J. Craig',1,1,2,1),('ROBOTICS','Robotics: Modelling, Planning and Control','Siciliano et al.',1,2,2,2),('ROBOTICS','Modern Robotics','Lynch and Park',2,3,2,0),('MECH','Engineering Mechanics','R. C. Hibbeler',1,2,2,2),('MECH','Thermodynamics','Yunus Cengel',2,1,2,1),('CIVIL','Structural Analysis','R. C. Hibbeler',1,4,2,2),('CIVIL','Surveying','B. C. Punmia',2,2,2,1)]
PASSWORD=os.environ.get('LIBRARY_ADMIN_PASSWORD',''); SESSIONS={}; LOCK=Lock()
def connect():
 c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row;return c
def init():
 with connect() as c:
  c.execute('CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, department TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL, shelf_row INTEGER NOT NULL, shelf_column INTEGER NOT NULL, total_copies INTEGER NOT NULL, available_copies INTEGER NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES books(id), student_name TEXT NOT NULL, student_id TEXT NOT NULL, borrowed_at TEXT DEFAULT CURRENT_TIMESTAMP, returned_at TEXT)')
  if not c.execute('SELECT 1 FROM books LIMIT 1').fetchone():c.executemany('INSERT INTO books (department,title,author,shelf_row,shelf_column,total_copies,available_copies) VALUES (?,?,?,?,?,?,?)',SEED)
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kw):super().__init__(*args,directory=BASE,**kw)
 def json(self,obj,status=200,cookie=None):
  raw=json.dumps(obj).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(raw)
 def session(self):
  try:
   cookie=SimpleCookie();cookie.load(self.headers.get('Cookie',''));token=cookie['library_session'].value
   with LOCK:return SESSIONS.get(token,0)>time.time()
  except (KeyError,ValueError):return False
 def same_origin(self):
  origin=self.headers.get('Origin');return not origin or urlparse(origin).netloc==self.headers.get('Host')
 def do_GET(self):
  path=urlparse(self.path).path
  if path=='/api/books':
   with connect() as c:self.json([dict(r) for r in c.execute('SELECT * FROM books ORDER BY department,title')]);return
  if path=='/api/session':self.json({'authenticated':self.session(),'configured':bool(PASSWORD)});return
  if path=='/api/loans':
   if not self.session():self.json({'error':'Admin login required'},401);return
   with connect() as c:self.json([dict(r) for r in c.execute('SELECT loans.id,books.title,books.department,loans.student_name,loans.student_id,loans.borrowed_at FROM loans JOIN books ON books.id=loans.book_id WHERE returned_at IS NULL ORDER BY borrowed_at DESC')]);return
  if path=='/library.db' or path.endswith('.py') or path.startswith('/.') or '..' in path:self.send_error(404);return
  return super().do_GET()
 def do_POST(self):
  path=urlparse(self.path).path
  if path not in ('/api/login','/api/logout','/api/books','/api/borrow','/api/return'):self.json({'error':'Not found'},404);return
  if not self.same_origin():self.json({'error':'Invalid origin'},403);return
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<=10000:raise ValueError('Invalid request size')
   data=json.loads(self.rfile.read(length))
   if path=='/api/login':
    if not PASSWORD:raise ValueError('Set LIBRARY_ADMIN_PASSWORD before starting the server')
    if not hmac.compare_digest(str(data.get('password','')),PASSWORD):self.json({'error':'Incorrect password'},401);return
    token=secrets.token_urlsafe(32)
    with LOCK:SESSIONS[token]=time.time()+8*3600
    self.json({'ok':True},cookie=f'library_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800');return
   if not self.session():self.json({'error':'Admin login required'},401);return
   if path=='/api/logout':
    try:
     cookie=SimpleCookie();cookie.load(self.headers.get('Cookie',''));token=cookie['library_session'].value
     with LOCK:SESSIONS.pop(token,None)
    except (KeyError,ValueError):pass
    self.json({'ok':True},cookie='library_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0');return
   with connect() as c:
    c.execute('BEGIN IMMEDIATE')
    if path=='/api/books':
     dep=str(data['department']).strip().upper();title=str(data['title']).strip();author=str(data['author']).strip();row=int(data['shelf_row']);col=int(data['shelf_column']);total=int(data['total_copies'])
     if dep not in ('CS','ECE','ROBOTICS','MECH','CIVIL') or not title or not author or len(title)>200 or len(author)>150 or not 1<=row<=999 or not 1<=col<=999 or not 1<=total<=10000:raise ValueError('Invalid book information')
     if data.get('id'):
      bid=int(data['id']);existing=c.execute('SELECT total_copies,available_copies FROM books WHERE id=?',(bid,)).fetchone()
      if not existing:raise ValueError('Book not found')
      borrowed=existing['total_copies']-existing['available_copies']
      if total<borrowed:raise ValueError('Total copies cannot be less than borrowed copies')
      c.execute('UPDATE books SET department=?,title=?,author=?,shelf_row=?,shelf_column=?,total_copies=?,available_copies=? WHERE id=?',(dep,title,author,row,col,total,total-borrowed,bid))
     else:c.execute('INSERT INTO books (department,title,author,shelf_row,shelf_column,total_copies,available_copies) VALUES (?,?,?,?,?,?,?)',(dep,title,author,row,col,total,total))
    elif path=='/api/borrow':
     bid=int(data['book_id']);name=str(data['student_name']).strip();sid=str(data['student_id']).strip()
     if not name or not sid or len(name)>100 or len(sid)>50:raise ValueError('Invalid student information')
     if not c.execute('UPDATE books SET available_copies=available_copies-1 WHERE id=? AND available_copies>0',(bid,)).rowcount:raise ValueError('No available copies')
     c.execute('INSERT INTO loans (book_id,student_name,student_id) VALUES (?,?,?)',(bid,name,sid))
    elif path=='/api/return':
     lid=int(data['loan_id']);loan=c.execute('SELECT book_id FROM loans WHERE id=? AND returned_at IS NULL',(lid,)).fetchone()
     if not loan:raise ValueError('Active loan not found')
     c.execute('UPDATE loans SET returned_at=CURRENT_TIMESTAMP WHERE id=?',(lid,));c.execute('UPDATE books SET available_copies=available_copies+1 WHERE id=?',(loan['book_id'],))
   self.json({'ok':True})
  except (ValueError,KeyError,TypeError,json.JSONDecodeError) as e:self.json({'error':str(e)},400)
if __name__=='__main__':
 init();print('Visit http://localhost:8000');print('Admin login configured:',bool(PASSWORD));ThreadingHTTPServer(('127.0.0.1',8000),Handler).serve_forever()
