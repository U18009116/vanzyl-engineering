"""What the user asked and how far it got, read from the saved chats of this folder (nobody has to record anything).
progress.py ROOT snapshot SESSION uses it. First read of old chats takes seconds; after that only the new end of a chat is read.
The cache is ~/.claude/vanzyl-progress/ on this PC; it can be deleted at any time."""
import os,re,json,glob
from datetime import datetime
KEEP=200; VERSION=4                                # raise VERSION when the record changes: it is in the cache's name, so two versions of the plugin can run side by side
def when(s):
    try: return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
    except (AttributeError,ValueError): return None
def text(m):
    c=m.get('content') if isinstance(m,dict) else None
    if isinstance(c,str): return c
    return '\n'.join(b.get('text','') for b in c or [] if isinstance(b,dict) and b.get('type')=='text')
def asked(d):
    """The user's own words, or None for tool results, notices and hidden rows."""
    if d.get('isMeta') or d.get('isCompactSummary') or 'toolUseResult' in d: return None
    if (d.get('origin') or {}).get('kind','human')!='human': return None
    t=re.sub(r'<(system-reminder|ide_[a-z_]+)[^>]*>.*?</\1>','',text(d.get('message')),flags=re.S).strip()
    return t if t and not t.startswith(('<','Tool loaded.','This session is being continued','Caveat:')) else None
def plan(r,name,x):
    s=r['steps']
    if name=='TodoWrite': s[:]=[dict(name=str(i.get('content',''))[:120],state=i.get('status','pending')) for i in x.get('todos') or [] if isinstance(i,dict)]; return
    if x.get('items'):
        s[:]=[dict(name=str(i.get('content',''))[:120],state=i.get('status','pending')) for i in x['items'] if isinstance(i,dict)]
        if x.get('intro'): r['title']=str(x['intro'])[:200]
    if x.get('advance'):
        i=next((i for i,v in enumerate(s) if v['state']=='in_progress'),None)
        if i is not None: s[i]['state']='completed'
        n=next((v for v in s if v['state']=='pending'),None)
        if n: n['state']='in_progress'
    for i in x.get('done') or []:
        if isinstance(i,int) and 0<i<=len(s): s[i-1]['state']='completed'
    i=x.get('start')
    if isinstance(i,int) and 0<i<=len(s): s[i-1]['state']='in_progress'
def fresh(a,t): return dict(asked=a[:400],title='',start=t,end=t,state='busy',steps=[],spent=0,reviewer=False,plugin=False,calls=0,seen=[],also=[])
def add(rs,a,t):
    # Said while the work was still going, or right after an interruption: the same request goes on.
    if rs and rs[-1]['state']!='done' and (t or 0)-(rs[-1]['end'] or 0)<43200: rs[-1]['also'].append(a[:400]); rs[-1]['state']='busy'
    else: rs.append(fresh(a,t))
def task(c,r,n,x):
    # The step list of other versions of Claude Code. Its numbers run on through the whole chat.
    if n=='TaskCreate': c['tasks']=c.get('tasks',0)+1; r['steps'].append(dict(name=str(x.get('subject',''))[:120],state='pending',id=str(c['tasks'])))
    else:
        for s in r['steps']:
            if s.get('id')==str(x.get('taskId')) and x.get('status') in('pending','in_progress','completed'): s['state']=x['status']
def line(c,d):
    rs=c['rs']
    if d.get('isSidechain'): return
    u=d.get('toolUseResult')
    if isinstance(u,dict) and u.get('agentId'):                 # which agent is the reviewer, to know it again when it is called later
        if any(b.get('tool_use_id') in c['asked'] for b in (d.get('message') or {}).get('content') or [] if isinstance(b,dict)): c['reviewers'].append(u['agentId'])
        return
    k,t=d.get('type'),when(d.get('timestamp'))
    if k=='user' and d.get('isMeta'):                           # which version of the common rules this chat has read last
        m=re.match(r'(?:\(Re-invocation[^\n]*\n)?Base directory for this skill: (.+?)[\\/]skills[\\/]engineering-common\s',text(d.get('message')))
        if m: c['rules']=m[1]
    if k=='user':
        w=text(d.get('message'))
        if w.startswith('[Request interrupted') and rs: rs[-1].update(state='stopped'); return
        a=asked(d)
        if a: add(rs,a,t)
    elif k=='attachment':
        q=d.get('attachment') or {}
        if q.get('type')=='queued_command' and isinstance(q.get('prompt'),str) and (q.get('origin') or {}).get('kind','human')=='human' and q.get('commandMode','prompt')=='prompt':
            a=asked(dict(message=dict(content=q['prompt'])))
            if a: add(rs,a,t)
    elif k=='assistant' and rs:
        r,m=rs[-1],d.get('message') or {}
        if t: r['spent']+=min(max(0,t-(r['end'] or t)),900); r['end']=t      # working time: long waits do not count
        for b in m.get('content') or []:
            if not isinstance(b,dict) or b.get('type')!='tool_use' or b.get('id') in r['seen']: continue
            r['seen'].append(b.get('id')); r['calls']+=1; n,x=b.get('name',''),b.get('input') or {}
            if n in('TaskCreate','TaskUpdate'): task(c,r,n,x)
            if n in('mcp__ccd_turn__update_plan','TodoWrite'):
                new={str(i.get('content',''))[:120] for i in x.get('items') or [] if isinstance(i,dict)}
                if new and r['also'] and r['steps'] and not new&{s['name'] for s in r['steps']}:   # other work after all
                    r['state']='stopped'; seen=r['seen']; r=fresh(r['also'].pop(),t); r['seen']=seen; rs.append(r)
                elif not new and not r['steps'] and len(rs)>1 and x.get('scope') is None and n!='TodoWrite': r['steps']=[dict(s) for s in rs[-2]['steps']]
                plan(r,n,x)
            if n=='Skill' and 'vanzyl-engineering' in str(x.get('skill','')): r['plugin']=True
            if n in('Agent','Task') and 'review' in (str(x.get('subagent_type',''))+str(x.get('description',''))).lower(): r['reviewer']=True; c['asked'].append(b.get('id'))
            if n=='SendMessage' and x.get('to') in c['reviewers']: r['reviewer']=True
        r['seen']=r['seen'][-60:]
        if m.get('stop_reason')=='end_turn':
            r['state']='done'                       # as the app does: the last step counts as finished when the turn ends
            for v in r['steps']:
                if v['state']=='in_progress': v['state']='completed'
        elif m.get('stop_reason'): r['state']='busy'
def chat(path,cache):
    new=lambda: dict(at=0,rs=[],asked=[],reviewers=[],v=VERSION); c=new(); f=os.path.join(cache,os.path.basename(path)[:-6]+f'.v{VERSION}.json')
    try: c=json.load(open(f,encoding='utf-8'))
    except (OSError,ValueError): pass
    n=os.path.getsize(path)
    if n<c['at'] or c.get('v')!=VERSION: c=new()
    if n==c['at']: return c['rs']
    with open(path,'rb') as h:
        h.seek(c['at'])
        for b in h:
            if not b.endswith(b'\n'): break         # still being written
            c['at']+=len(b)
            if b'"tool_result"' in b and not(b'"agentId"' in b and b'"toolUseResult"' in b) or not(b'"type":"user"' in b or b'"type":"assistant"' in b or b'"queued_command"' in b): continue
            try: line(c,json.loads(b))
            except (ValueError,AttributeError,TypeError): pass
    for r in c['rs'][:-1]: r['seen']=[]
    os.makedirs(cache,exist_ok=True); t=f+f'.{os.getpid()}.tmp'; json.dump(c,open(t,'w',encoding='utf-8'),ensure_ascii=False)
    try: os.replace(t,f)
    except OSError: os.remove(t)
    return c['rs']
def stale(session):
    """True when this chat still works with the rules of an older version of the installed plugin."""
    home=os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'),'.claude')
    try: old=json.load(open(os.path.join(home,'vanzyl-progress',session+f'.v{VERSION}.json'),encoding='utf-8')).get('rules')
    except (OSError,ValueError): return False
    mine=os.path.normcase(os.path.abspath(os.path.join(os.path.dirname(__file__),*['..']*4))); old=old and os.path.normcase(os.path.abspath(old))
    return bool(old) and old!=mine and os.path.dirname(old)==os.path.dirname(mine)       # another version folder of the same plugin
def requests(root,session,everything=True):
    """(the request of this chat, earlier requests of every chat of this folder, newest first, did this chat use the plugin)"""
    home=os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'),'.claude')
    own=glob.glob(os.path.join(home,'projects','*',session+'.jsonl')) if re.fullmatch(r'[\w-]+',session or '') else []
    # Claude Code keeps the chats of a folder under the folder's path with every other character as a dash. A new chat has no file yet.
    folder=os.path.dirname(own[0]) if own else os.path.join(home,'projects',re.sub(r'[^A-Za-z0-9]','-',root))
    cache=os.path.join(home,'vanzyl-progress'); now,old,used=None,[],False
    for p in (glob.glob(os.path.join(folder,'*.jsonl')) if everything else own):
        rs=chat(p,cache); is_own=bool(own) and os.path.basename(p)==os.path.basename(own[0])
        if is_own and rs: used=any(r['plugin'] for r in rs); now,rs=rs[-1],rs[:-1]
        old+=rs
    def slim(r):
        t=re.sub(r"^(I'll|I will|I'm|I am) (now )?",'',r['title']).strip()
        return {k:v for k,v in r.items() if k!='seen'}|dict(title=t[:1].upper()+t[1:])
    old.sort(key=lambda r:r['start'] or 0,reverse=True); return now and slim(now),[slim(r)|(dict(state='stopped') if r['state']=='busy' else {}) for r in old[:KEEP]],used
