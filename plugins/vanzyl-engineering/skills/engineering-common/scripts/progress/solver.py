"""Does a shell command start a solver? Looks at the program that is really started, and into the scripts it runs.
Used by the simulation gate (progress.py ROOT gate). It can still miss a start: it is a safety net, not a lock."""
import os,re,glob,ast
NAME=re.compile(r'^(ccx(_[\w.\-]+|-?\d+\.\d+\w*)?|nastran\w*|su2_cfd|(?!para)[a-z]+foam|foamrun|fluent|cfx5solve|solver-[\w-]+|ansys\d*|mapdl|runepanet)$',re.I)
TEXT=re.compile(r'\bccx(_static|_dynamic)?\b|nastran|SU2_CFD|\b(?!para)[a-z]+Foam\b|foamRun|fluent|cfx5solve|runepanet',re.I)
RUNS={'subprocess.run','subprocess.popen','subprocess.call','subprocess.check_call','subprocess.check_output','os.system','os.startfile','popen','asyncio.create_subprocess_exec'}
ASKS={'run_ccx','run_nastran','run_analysis'}                                                             # calls that solve, whoever defines them
WRAP={'time','nohup','start','call','cmd','start-process','measure-command','start-job','sudo','env','exec','bash','sh','powershell','pwsh','invoke-expression','do','then','if','while','else','return'}
PYTHON=re.compile(r'^(py|python[\d.]*|pythonw)$',re.I)
FREE=re.compile(r'^(selftest|benchmark_\w+|test_\w+|progress|solver)\.py$',re.I)                        # proving the tools, and the record itself
READS=re.compile(r'(^|_)(report|plot|render|pics?|pictures?|sheet\d*|list|read|post|draw|sketch|table)(?=[_.\d])',re.I)   # scripts that only use results
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=[os.path.join(HERE,'..','..','..',*p) for p in(('fea-workflow','scripts','lib'),('fea-workflow','examples'),('cfd-workflow','scripts','lib'),('cfd-workflow','scripts'))]
MARK=re.compile(r'^#\s*solver[ \t\r]*$',re.M|re.I)                                 # a script can say it solves, for own solvers nobody can recognise
MPI={'mpiexec','mpirun'}; NEXT={'xargs','wsl','uv','find'}          # these start another program
def base(x): return re.sub(r'\.(exe|bat|cmd)$','',re.split(r'[\\/]',x)[-1],flags=re.I)
def split(command,ps=False):
    """The commands in a shell line, as lists of words; what stands in quotes stays one word."""
    out,w,cur,q,had=[],[],'',None,False
    def word():
        nonlocal cur,had
        if cur or had: w.append(cur)
        cur,had='',False
    def end():
        word()
        if w: out.append(list(w))
        w.clear()
    i=0
    while i<len(command):
        c=command[i]
        n=command[i+1:i+2]
        if q!="'" and(c=='`' and n if ps else c=='\\' and n and n in '"\'\n'):                       # an escaped quote or line end
            cur+='' if n=='\n' else n; i+=2; continue
        if c=='$' and n=='{' and '}' in command[i:]:
            j=command.index('}',i)+1; cur+=command[i:j]; i=j; continue
        if q:
            if c==q: q=None
            else: cur+=c
        elif c in'"\'': q,had=c,True
        elif c=='#' and not cur: i=command.find('\n',i)%(len(command)+1); end(); i+=1; continue
        elif c in'\n;|&{}()`': end()
        elif c.isspace(): word()
        else: cur+=c
        i+=1
    end(); return out
def bodies(command):
    """Texts given to a program or a file (heredoc, here-string): taken out; those fed to Python are looked at as a script."""
    fed=[]
    def cut(m):
        if re.search(r'(py|python3?)\S*(\s+-\S*)*\s*$',m[1]): fed.append(m[3])
        return m[1]+'\n'
    command=re.sub(r"([^\n]*?)<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\2(?=\s|$)",cut,command,flags=re.S)
    return re.sub(r"@(['\"])\r?\n.*?\n\1@",'',command,flags=re.S),fed
def text(f):
    try: return open(f,encoding='utf-8',errors='ignore').read(400000)
    except OSError: return ''
def dotted(n):
    if isinstance(n,ast.Name): return n.id
    if isinstance(n,ast.Attribute): return dotted(n.value)+'.'+n.attr
    return ''
def solves(t,folder,depth=2,seen=None):
    """Does this Python text really call a solver, itself or through its own modules? Words in comments, titles and edited texts do not count."""
    seen=set() if seen is None else seen
    try: nodes=list(ast.walk(ast.parse(t)))
    except (SyntaxError,ValueError): return False
    if MARK.search(t): return True
    says={id(n.value) for n in nodes if isinstance(n,ast.Expr)}                 # descriptions
    calls={dotted(n.func) for n in nodes if isinstance(n,ast.Call)}
    if any(c.split('.')[-1] in ASKS for c in calls): return True
    if any(isinstance(n,ast.Call) and any(isinstance(x,ast.Constant) and x.value=='run_analysis' for x in n.args) for n in nodes): return True
    names={n.id for n in nodes if isinstance(n,ast.Name)}|{n.attr for n in nodes if isinstance(n,ast.Attribute)}|{n.arg for n in nodes if isinstance(n,ast.arg)}
    names|={n.value for n in nodes if isinstance(n,ast.Constant) and id(n) not in says and isinstance(n.value,str) and len(n.value)<260 and '\n' not in n.value and(re.search(r'[\\/]|\.exe$',n.value) or not re.search(r'\s\S+\s',n.value))}
    if any(c.lower() in RUNS or c.lower().endswith('.popen') for c in calls) and any(TEXT.search(n) for n in names): return True
    if depth:
        for n in nodes:
            own=[(x.name,x.asname or x.name) for x in n.names] if isinstance(n,ast.Import) else [(n.module or '',x.asname or x.name) for x in n.names] if isinstance(n,ast.ImportFrom) else []
            for m,name in own:                                  # only when something of that module is called; a module that runs by itself counts too
                f=next((f for d in [folder,*LIB] for f in [os.path.join(d,m.split('.')[0]+'.py')] if os.path.exists(f)),None)
                if not f or(f,name) in seen: continue
                seen.add((f,name)); used={c for c in calls if c.split('.')[0]==name}
                if any(re.match(r'(solve|run|main|analy|case)',c.split('.')[-1],re.I) for c in used) and solves(text(f),os.path.dirname(f),depth-1,seen): return True
    return False
def find(name,cwd,root):
    name=os.path.expandvars(name); name=re.sub(r'^/([a-zA-Z])/',r'\1:/',name)
    for d in(cwd,root):
        for n in(name,os.path.basename(name)) if '$' in name else(name,):
            if os.path.exists(os.path.join(d,n)): return os.path.join(d,n)
    if '$' in name or not os.path.isabs(name):                  # the shell stood somewhere else: the same file name in the jobs
        hits=[h for t in('FEA','CFD') for h in glob.glob(os.path.join(root,t,'**',os.path.basename(name)),recursive=True)]
        return hits[0] if hits else None
def starts(command,root,ps=False,seen=()):
    """What starts a solver in this command, '' when nothing does."""
    command,fed=bodies(command); cwd=root; var={}
    if any(solves(b,root) for b in fed): return 'a Python text'
    for w in split(command,ps):
        for x in w:                                             # a command inside a text: "$(ccx job)"
            for y in re.findall(r'\$\(([^()]*)\)',x):
                if starts(y,root,ps,seen): return starts(y,root,ps,seen)
        w=[re.sub(r'\$\{?(\w+)\}?',lambda m:var.get(m[1].lower(),m[0]),x) for x in w]
        while w:
            m=re.match(r'^\$?(\w+)=(.*)$',w[0])
            if m: var[m[1].lower()]=m[2]; w=([m[2]] if m[0][0]=='$' and w[1:] else [])+w[1:]       # PowerShell: $x=command ..., the shell: x=value command ...
            elif len(w)>1 and w[0].startswith('$') and w[1]=='=': var[w[0][1:].lower()]=w[2] if len(w)==3 else ''; w=w[2:] if len(w)>3 else []
            elif re.match(r'(bash|sh|powershell|pwsh|cmd)$',base(w[0]),re.I) and any(x.lower() in('-c','-lc','-command','/c','//c') for x in w[1:-1]):
                k=next(i for i,x in enumerate(w) if i and x.lower() in('-c','-lc','-command','/c','//c')); r=starts(' '.join(w[k+1:]),root,ps,seen)
                if r: return r
                w=[]
            elif base(w[0]).lower() in MPI: w=next((w[i:] for i,x in enumerate(w) if i and(NAME.match(base(x)) or re.search(r'\.py$|^py',x,re.I))),[])
            elif base(w[0]).lower() in NEXT:
                k=next((i for i,x in enumerate(w) if x in('-exec','-execdir')),None) if base(w[0]).lower()=='find' else 0
                w=w[k+1:] if k is not None else []
                while w and(w[0].startswith('-') or w[0].isdigit() or w[0]=='run'): w=w[1:]
            elif w[0].lower() in WRAP or w[0].startswith('-') or w[0].startswith('/') and len(w[0])==2: w=w[1:]
            elif w[0].lower()=='timeout': w=w[1:]; w=w[1:] if w and re.match(r'^\d+\w?$',w[0]) else w
            else: break
        if not w: continue
        p=base(w[0]); rest=w[1:]
        if p.lower() in('cd','set-location','pushd') and rest:
            d=re.sub(r'^/([a-zA-Z])/',r'\1:/',rest[-1]); cwd=d if os.path.isabs(d) else os.path.join(cwd,d); continue
        if NAME.match(p.lstrip('$')) and not(rest and all(x in('-v','--version','-h','--help') for x in rest)) and(rest or not w[0].startswith('$')): return p
        if PYTHON.match(p) or re.search(r'\.py$',w[0],re.I):
            s=w[0] if re.search(r'\.py$',w[0],re.I) else next((x for i,x in enumerate(rest) if re.search(r'\.py$',x,re.I) and(i==0 or rest[i-1]!='-m')),None)
            if '-c' in rest and rest.index('-c')+1<len(rest) and solves(rest[rest.index('-c')+1],cwd): return 'python -c'
            if not s and rest[:1]==['-m'] and len(rest)>1: s=rest[1].replace('.','/')+'.py'            # py -m module
            elif '-m' in rest[:2]: continue
            if not s: continue
            n=re.split(r'[\\/]',s)[-1]
            if FREE.match(n) or READS.search(n): continue
            f=find(s,cwd,root)
            if '--ccx' in rest or 'run_analysis' in rest or f and solves(text(f),os.path.dirname(f)): return n
        elif re.search(r'\.(bat|cmd|ps1|sh)$',w[0],re.I):
            s=w[0]; f=find(s,cwd,root)
            if f and f not in seen and starts(text(f),root,f.lower().endswith('.ps1'),(*seen,f)): return re.split(r'[\\/]',s)[-1]
    return ''
