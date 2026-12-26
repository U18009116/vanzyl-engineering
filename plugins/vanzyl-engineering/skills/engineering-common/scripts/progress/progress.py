"""Live progress page for one job, shown in the Browser pane. Standard library only, serves on 127.0.0.1 only.
  progress.py JOB init "Title"
  progress.py .engineering/now find ...   the same for a small request that has no job folder (find, worker, say, ask)
  progress.py JOB stage 4 busy "note"                       state: done busy wait open
  progress.py JOB worker "Reviewer" --kind agent --task "..." --state busy [--total 8] [--file reviewer.txt] [--count "GLOB::TEXT"]
  progress.py JOB find 12 MAJOR "what the reviewer noticed" --fix "what was corrected" --state fixed      state: open fixed closed accepted
  progress.py JOB stage 4 busy  also prints the rules of that stage (references/stage-rules.md) and refuses while the stages before it are open
  progress.py JOB allow "the user's own words"   the user said to simulate although something is open; ends when that stage is done, or with empty text
  progress.py ROOT gate SESSION [check [PowerShell]]   may this chat start a simulation? used by the plugin; check: is the command on standard input one (solver.py)
  progress.py JOB say "what is happening now"   |   ask "what the user must do" (empty text clears it)
  progress.py JOB show      link this chat to the job and put it on the panel (init does it too); run inside the work folder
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
ALWAYS='Every stage: the reviewer checks it before the result is shown, with a line in review_log.md. Every question is a popup.'
RULES=os.path.join(HERE,'..','..','references','stage-rules.md')
def rules(n):
    m=re.search(r'^## %d .*?$(.*?)(?=^## |\Z)'%n,open(RULES,encoding='utf-8').read(),re.M|re.S)
    return [x[2:].strip() for x in m[1].splitlines() if x.startswith('- ')] if m else []
def intake(job):
    """What is still missing in intake.md, '' when every line has an answer."""
    try: t=open(os.path.join(job,'intake.md'),encoding='utf-8').read()
    except ValueError: return 'intake.md cannot be read: save it as UTF-8 text'
    except OSError: return 'there is no intake.md in the job folder (copy the checklist of intake-questions.md, section D)'
    rows=[[c.strip() for c in l.strip().strip('|').split('|')] for l in t.splitlines() if re.match(r'\s*\|\s*\d+\s*\|',l)]
    if len(rows)<14: return f'intake.md has {len(rows)} of the 14 lines of the checklist'
    empty=[r[0] for r in rows if len(r)<3 or r[2].strip('*_ ').lower() in('','-','?','...','tbd','todo','open')]
    return 'intake.md has no answer in line '+', '.join(empty) if empty else ''
def serious(d): return [r for r in d['review'] if r.get('state')=='open' and r.get('sev') in('CRITICAL','MAJOR')]
def missing(job,d):
    """Why no simulation may start yet."""
    out=[f"stage {i} ({s['name']}) is not done" for i,s in enumerate(d['stages'][:4]) if s['state']!='done']; q=intake(job)
    return out+([q] if q else [])
POPUP='Ask the user everything that is still open (programs first, then the rest) with popup questions (AskUserQuestion), one topic at a time, never as plain text. '
ALLOW='If the user said to simulate anyway, record their words first: progress.py JOB allow "their words".'
def home(d='.'):
    """The work folder: the nearest folder above that has .engineering, else this one."""
    d=os.path.abspath(d); p=d
    while not os.path.isdir(os.path.join(p,'.engineering')):
        if os.path.dirname(p)==p: return d
        p=os.path.dirname(p)
    return p
def linked(root):
    """Which chat works on which job."""
    try: j=json.load(open(os.path.join(root,'.engineering','progress-jobs.json'),encoding='utf-8')); return j if isinstance(j,dict) else {}
    except (OSError,ValueError): return {}
def job_of(root,session):
    """(job folder, is it this chat's own job). A chat without one sees the job shown last in this folder."""
    own=linked(root).get(session) if session else None
    if own: return own,True
    try: return open(os.path.join(root,'.engineering','progress-job.txt'),encoding='utf-8').read().strip(),not session
    except OSError: return None,False
def gate(root,session=''):
    job,own=job_of(root,session)
    try: d=load(job) if job else None
    except OSError: d=None
    if not d or not d.get('stages'): return 'No simulation yet: this chat has no job record. New job: progress.py JOB init "title", then the questions, research and hand calculation. A job that has a record: progress.py JOB show. A self-test or benchmark is free. '+POPUP+ALLOW
    if not own: return f"No simulation yet: this chat is not linked to a job. The last one in this folder is \"{d['title']}\": if this is that job, run progress.py \"{job}\" show. Another job: show or init that one."
    if d.get('allow'): return ''
    m=missing(job,d)
    if m: return f"No simulation yet for \"{d['title']}\": "+'; '.join(m)+'. Do that first. '+POPUP+'Working on another job? progress.py JOB show. '+ALLOW
    if not any(s['state']=='busy' for s in d['stages'][4:9]): return f"This chat is linked to \"{d['title']}\" and none of its stages 4 to 8 is busy. The same job: progress.py JOB stage 4 busy (or 5, 6). Another job: progress.py JOB show, or init. "+ALLOW
    return ''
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
def link(root,job):
    f=os.path.join(root,'.engineering','progress-jobs.json'); j=linked(root); j.pop(SESSION,None)
    if job: j[SESSION]=job
    j=dict(list(j.items())[-50:]); t=f+f'.{os.getpid()}.tmp'; json.dump(j,open(t,'w',encoding='utf-8'),indent=1,ensure_ascii=False); os.replace(t,f)
def show(job):
    root=home(); os.makedirs(os.path.join(root,'.engineering'),exist_ok=True); open(os.path.join(root,'.engineering','progress-job.txt'),'w',encoding='utf-8').write(job)
    if SESSION: link(root,job)
def hide(job):
    root=home(); f=os.path.join(root,'.engineering','progress-job.txt'); same=lambda a: a!='' and os.path.normcase(os.path.abspath(a))==os.path.normcase(job)
    if os.path.exists(f) and same(open(f,encoding='utf-8').read().strip()): os.remove(f)
    if SESSION and same(linked(root).get(SESSION) or ''): link(root,None)
def snapshot(root,session=''):
    def get(f):
        try: return live(f())
        except (OSError,TypeError): return None
    j,own=job_of(root,session); d=get(lambda: j)
    if d and d.get('allow'): d['say']=('Allowed by the user: '+d['allow']+'. '+d.get('say','')).strip()
    now=get(lambda: os.path.join(root,'.engineering','now'))
    if now:                                                     # shared by all chats of the folder: only what this chat wrote
        for k in('workers','review'): now[k]=[i for i in now[k] if i.get('session') in(None,'',session)]
        if now.get('session') not in(None,'',session): now['say']=now['ask']=''
    sys.stdout.reconfigure(encoding='utf-8'); import chats
    here=os.path.isdir(os.path.join(root,'.engineering')); r,h,u=chats.requests(root,session,here)
    if u and not here: r,h,u=chats.requests(root,session)       # another folder: other chats only when this one uses the plugin
    n=next((i for i,s in enumerate(d['stages']) if s['state']=='busy'),None) if d and own and d.get('stages') else None      # the first busy stage
    own=[f for j in(d,now) if j for f in j['review'] if session and f.get('session')==session]
    print(json.dumps(dict(job=d,small=now,request=r,history=h,used=u,now=time.time(),stage=None if n is None else dict(n=n,name=d['stages'][n]['name'],rules=rules(n)+[ALWAYS]),
        open=[f"{f['id']}: {f.get('what','')}"[:160] for f in serious(dict(review=own))],recorded=max([f.get('changed') or f['time'] for f in own],default=0),stale=chats.stale(session)),ensure_ascii=False))
def main():
    a=argparse.ArgumentParser(); a.add_argument('job'); a.add_argument('cmd'); a.add_argument('args',nargs='*')
    for o in('kind','task','state','file','count','fix','stage'): a.add_argument('--'+o)
    a.add_argument('--total',type=int); o=a.parse_args(); job=os.path.abspath(o.job); x=o.args
    if o.cmd=='snapshot': return snapshot(job,x[0] if x else '')
    if o.cmd=='gate':                                          # gate SESSION [check]: with check, the command comes in on standard input
        import solver; name=solver.starts(sys.stdin.buffer.read().decode('utf-8','replace'),job,x[2:]==['PowerShell']) if x[1:2]==['check'] else 'the solver'
        deny=gate(job,x[0] if x else '') if name else ''; sys.stdout.reconfigure(encoding='utf-8'); return print(json.dumps(dict(deny=deny),ensure_ascii=False))
    if o.cmd=='show': return show(job)
    if o.cmd=='hide': return hide(job)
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
    if o.cmd=='stage':
        n,to=int(x[0]),x[1] if len(x)>1 else ''
        if to=='busy' and 4<=n<=7 and not d.get('allow') and missing(job,d): raise SystemExit(f'stage {n} may not start: '+'; '.join(missing(job,d))+'. '+POPUP+ALLOW)
        if to=='done' and serious(d): raise SystemExit(f'stage {n} is not done, serious findings are open: '+', '.join(r['id'] for r in serious(d))+'. Correct them, have the reviewer look again, then record them as fixed or closed. If the user accepts one as it is: find ID --state accepted --fix "their words".')
        if to=='done' and n==1 and intake(job): raise SystemExit('stage 1 is not done: '+intake(job)+'. '+POPUP)
        if to=='done' and n>=4: d['allow']=''                   # a permission lasts for one stage of simulation
    if o.cmd=='stage': d['stages'][int(x[0])].update(state=x[1],**({'note':x[2]} if len(x)>2 else {}))
    elif o.cmd in('say','ask','allow'): d[o.cmd]=x[0] if x else ''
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
        r['changed']=time.time()
        if len(x)>1:
            r['sev']=x[1].upper()
            if r['sev'] not in('CRITICAL','MAJOR','MINOR'): raise SystemExit('severity is CRITICAL, MAJOR or MINOR')
        if o.state=='accepted' and not o.fix: raise SystemExit('accepted needs the words of the user: --fix "their words"')
        if len(x)>2: r['what']=x[2]
        for k in('fix','state','stage'):
            if getattr(o,k) is not None: r[k]=getattr(o,k)
    else: raise SystemExit('unknown command '+o.cmd)
    save(job,d)
    if o.cmd=='stage' and x[1]=='busy': print(f"Rules for stage {x[0]}, {d['stages'][int(x[0])]['name']}:\n"+'\n'.join('- '+r for r in rules(int(x[0]))+[ALWAYS]))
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
