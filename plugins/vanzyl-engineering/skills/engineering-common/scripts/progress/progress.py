"""Live progress page for one job, shown in the Browser pane. Standard library only, serves on 127.0.0.1 only.
  progress.py JOB init "Title"
  progress.py .engineering/now find ...   the same for a small request that has no job folder (find, worker, say, ask)
  progress.py JOB stage 4 busy "note"                       state: done busy wait open
  progress.py JOB worker "Reviewer" --kind agent --task "..." --state busy [--total 8] [--file reviewer.txt] [--count "GLOB::TEXT"]
  progress.py JOB find 12 MAJOR "what the reviewer noticed" --fix "what was corrected" --state fixed      state: open fixed closed
  progress.py JOB say "what is happening now"   |   ask "what the user must do" (empty text clears it)
  progress.py JOB show      make this the job on the panel (init does it too); run from the work folder, writes .engineering/progress-job.txt
  progress.py JOB hide      at close out: no job on the panel any more
  progress.py ROOT snapshot [SESSION]  what the panel reads: the job on the panel, plus the request of that chat and the history
  progress.py JOB serve [port]   the same as a web page, for when there is no panel
Progress is only shown when it is really counted: --count counts TEXT in the files of GLOB; --file is a line "3/8 text" that an agent
writes in JOB/progress/. Without either the page shows the time busy, never an invented percentage."""
import sys,os,json,time,glob,re,argparse,http.server
STAGES=['Programs','Intake','Research','Hand calculation','Simple FEA or CFD','Realistic FEA or CFD','Independent check','Options','Self-check','Report','Close out']
HERE=os.path.dirname(os.path.abspath(__file__))
def path(job): return os.path.join(job,'progress','progress.json')
def load(job):
    for _ in range(5):
        try: return json.load(open(path(job),encoding='utf-8'))
        except json.JSONDecodeError: time.sleep(.05)
class lock:
    """One writer at a time: two chats, or an agent and the main chat, may record at the same moment."""
    def __init__(s,job): s.f=path(job)+'.lock'
    def __enter__(s):
        os.makedirs(os.path.dirname(s.f),exist_ok=True)
        for _ in range(200):
            try: os.close(os.open(s.f,os.O_CREAT|os.O_EXCL)); return
            except (FileExistsError,PermissionError):
                try:
                    if time.time()-os.path.getmtime(s.f)>10: os.remove(s.f)      # left behind by a stopped command
                except OSError: pass
                time.sleep(.05)
        raise SystemExit('progress.json stays locked')
    def __exit__(s,*a): os.remove(s.f)
SESSION=os.environ.get('CLAUDE_CODE_SESSION_ID','')
def save(job,d):
    d['updated']=time.time(); os.makedirs(os.path.dirname(path(job)),exist_ok=True); t=path(job)+f'.{os.getpid()}.tmp'
    json.dump(d,open(t,'w',encoding='utf-8'),indent=1,ensure_ascii=False)
    for _ in range(20):
        try: os.replace(t,path(job)); return
        except PermissionError: time.sleep(.05)
    raise SystemExit('progress.json is locked')
def live(job):
    d=load(job)
    for w in d['workers']:
        if w.get('count'):
            g,s=w['count'].split('::',1); n=0
            for f in glob.glob(g):
                try: n+=open(f,encoding='utf-8',errors='ignore').read().count(s) if s else 1
                except OSError: pass
            w['done']=min(n,w['total']) if w.get('total') else n
            fs=glob.glob(g)                                   # counted work starts and finishes by itself on the page
            if fs and n and w['state']=='open': w.update(state='busy',start=min(os.path.getctime(f) for f in fs))
            if fs and w.get('total') and n>=w['total'] and w['state']=='busy': w.update(state='done',end=max(os.path.getmtime(f) for f in fs))
        if w.get('file'):
            try:
                l=[x for x in open(os.path.join(job,'progress',w['file']),encoding='utf-8',errors='ignore').read().splitlines() if x.strip()][-1]
                m=re.match(r'\s*(\d+)\s*/\s*(\d+)\s*(.*)',l)
                if m: w['done'],w['total'],w['step']=int(m[1]),int(m[2]),m[3][:160]
            except (OSError,IndexError): pass
        w.pop('count',None)
    d['now_time']=time.time(); return d
def show(job):
    os.makedirs('.engineering',exist_ok=True); open('.engineering/progress-job.txt','w',encoding='utf-8').write(job)
def snapshot(root,session=''):
    def get(f):
        try: return live(f())
        except (OSError,TypeError): return None
    d=get(lambda: open(os.path.join(root,'.engineering','progress-job.txt'),encoding='utf-8').read().strip())
    now=get(lambda: os.path.join(root,'.engineering','now'))
    if now:                                                     # shared by all chats of the folder: only what this chat wrote
        for k in('workers','review'): now[k]=[i for i in now[k] if i.get('session') in(None,'',session)]
        if now.get('session') not in(None,'',session): now['say']=now['ask']=''
    sys.stdout.reconfigure(encoding='utf-8'); import chats
    here=os.path.isdir(os.path.join(root,'.engineering')); r,h,u=chats.requests(root,session,here)
    if u and not here: r,h,u=chats.requests(root,session)       # another folder: other chats only when this one uses the plugin
    print(json.dumps(dict(job=d,small=now,request=r,history=h,used=u,now=time.time()),ensure_ascii=False))
def main():
    a=argparse.ArgumentParser(); a.add_argument('job'); a.add_argument('cmd'); a.add_argument('args',nargs='*')
    for o in('kind','task','state','file','count','fix','stage'): a.add_argument('--'+o)
    a.add_argument('--total',type=int); o=a.parse_args(); job=os.path.abspath(o.job); x=o.args
    if o.cmd=='snapshot': return snapshot(job,x[0] if x else '')
    if o.cmd=='show': return show(job)
    if o.cmd=='hide':
        if os.path.exists('.engineering/progress-job.txt'): os.remove('.engineering/progress-job.txt')
        return
    if o.cmd=='init' and os.path.exists(path(job)): raise SystemExit('this job has a record already, its findings would be lost: use show')
    if o.cmd=='init': show(job); return save(job,dict(title=x[0],stages=[dict(name=n,state='open',note='') for n in STAGES],workers=[],review=[],say='',ask=''))
    if o.cmd=='serve': return serve(job,int(x[0]) if x else 8765)
    with lock(job): change(job,o,x)
def change(job,o,x):
    small=os.path.normpath(job).endswith(os.path.join('.engineering','now'))
    if not os.path.exists(path(job)):
        if not small: raise SystemExit('no job record here: run init "<title>" first')
        save(job,dict(title='',stages=[],workers=[],review=[],say='',ask=''))
    d=load(job)
    if small: d['session']=SESSION
    if o.cmd=='stage' and not(x and x[0].isdigit() and int(x[0])<len(d['stages'])): raise SystemExit('no such stage: a small request has none, its steps come from the step list of the chat')
    if o.cmd=='stage': d['stages'][int(x[0])].update(state=x[1],**({'note':x[2]} if len(x)>2 else {}))
    elif o.cmd in('say','ask'): d[o.cmd]=x[0] if x else ''
    elif o.cmd=='worker':
        w=next((w for w in d['workers'] if w['name']==x[0] and (not small or w.get('session','') in('',SESSION))),None)
        if not w: w=dict(name=x[0],kind='agent',state='busy',start=time.time(),session=SESSION); d['workers'].append(w)
        if o.state=='busy' and w['state']!='busy': w.update(start=time.time()); w.pop('end',None)
        for k in('kind','task','state','file','count','total'):
            if getattr(o,k) is not None: w[k]=getattr(o,k)
        if w['state'] in('done','stopped') and 'end' not in w: w['end']=time.time()
    elif o.cmd=='find':
        r=next((r for r in d['review'] if r['id']==x[0] and (not small or r.get('session','') in('',SESSION))),None)
        if not r: r=dict(id=x[0],time=time.time(),state='open',session=SESSION); d['review'].append(r)
        if len(x)>1: r['sev']=x[1]
        if len(x)>2: r['what']=x[2]
        for k in('fix','state','stage'):
            if getattr(o,k) is not None: r[k]=getattr(o,k)
    else: raise SystemExit('unknown command '+o.cmd)
    save(job,d)
def serve(job,port):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            if s.path.split('?')[0]=='/data': b,t=json.dumps(live(job)).encode(),'application/json'
            elif s.path.split('?')[0]=='/': b,t=open(os.path.join(HERE,'progress.html'),'rb').read(),'text/html; charset=utf-8'
            else: s.send_error(404); return
            s.send_response(200); s.send_header('Content-Type',t); s.send_header('Cache-Control','no-store'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
        def log_message(s,*a): pass
    print('http://127.0.0.1:%d'%port,flush=True); http.server.ThreadingHTTPServer(('127.0.0.1',port),H).serve_forever()
if __name__=='__main__': main()
