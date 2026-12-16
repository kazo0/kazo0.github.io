#!/usr/bin/env python3
"""Turn the Copilot transcript behind /daily-reflection/migration-log/ into page data.

Source, pinned (pass a downloaded raw copy):
https://github.com/kazo0/DailyReflection-ports/blob/c2310615b824429d83fbf050e836516ba49397e9/heads/DailyReflection.Uno/genlog.md

Usage: bin/parse-genlog.py genlog.md docs/_data/daily_reflection_migration_log.json

Stops on any tool line it doesn't recognise, so nothing is dropped silently.
"""
import re,json,sys,collections
from urllib.parse import unquote
src,out=sys.argv[1:3]
L=open(src,encoding='utf-8').read().split('\n')
ROOT='x:/src/DailyReflection-maui/'
def path(s):
    m=re.fullmatch(r'\[\]\(file:///(.+?)(?:#[\d-]+)?\)(?:, (lines .+))?',s.strip())
    assert m,s
    p=unquote(m[1]); assert p.startswith(ROOT),p
    return p[len(ROOT):],m[2]
turns=[];n=0;i=0;counts=collections.Counter()
def blocks(): return turns[-1]['blocks']
def step(kind,verb,text,**kw):
    global n
    n+=1; counts[kind]+=1; counts[verb]+=1
    it=dict(n=n,verb=verb,text=text,**{k:v for k,v in kw.items() if v})
    b=blocks()
    if b and b[-1]['kind']==kind: b[-1]['items'].append(it)
    else: b.append(dict(kind=kind,items=[it]))
def spaced(t):
    # kramdown needs a blank line before a table or list, and after a heading
    cls=lambda l:'t' if l.startswith('|') else 'l' if re.match(r'\s*([-*]|\d+\.) ',l) else 'h' if l.startswith('#') else 'b' if not l.strip() else 'p'
    o=[]
    for l in t.split('\n'):
        if o and cls(l)!='b' and cls(o[-1])!='b' and (cls(o[-1])=='h' or (cls(l) in 'tl' and cls(o[-1])!=cls(l))): o.append('')
        o.append(l)
    return '\n'.join(o)
def say(buf):
    t='\n'.join(buf).strip()
    if not t: return
    # headings sit below the page's own h2s; lone "2. ..." paragraphs keep their number
    t=re.sub(r'(?m)^(#{2,5}) ',r'#\1 ',t)
    t=re.sub(r'(?m)(?:(?<=\n\n)|\A)(\d+)\. (?=.*(?:\n\n|\Z))',r'\1\\. ',t) if '1. **Uno' not in t else t
    t=spaced(t)
    b=blocks(); counts['say']+=1
    b.append(dict(kind='say',md=t))
def note(t): counts['note']+=1; blocks().append(dict(kind='note',text=t))
buf=[]
def flush():
    global buf
    say(buf); buf=[]
inprompt=False
while i<len(L):
    l=L[i].rstrip()
    if l.startswith('User: '):
        flush(); turns.append(dict(n=len(turns)+1,prompt='',blocks=[])); p=[l[6:]]; i+=1
        while not L[i].startswith('GitHub Copilot: '): p.append(L[i].rstrip()); i+=1
        turns[-1]['prompt']=spaced(re.sub(r'(?m)^(#{2,5}) ',r'#\1 ','\n'.join(p).strip()))
        L[i]=L[i][len('GitHub Copilot: '):]; continue
    m=None
    if l.startswith('Read [](') : flush(); p,r=path(l[5:]); step('read','Read',p,detail=r)
    elif re.match(r'Created \[\]\(',l): flush(); step('write','Created',path(l[8:])[0])
    elif l.startswith('Using "Replace String in File"'):
        flush(); step('write','Edited','',detail='Replace String in File')
        j=i+1
        while j<len(L) and not L[j].strip(): j+=1
        if L[j].strip()=='```':
            k=j+1
            while not L[k].strip(): k+=1
            assert L[k].strip()=='```',(k,L[k]); i=k
    elif l.startswith('Ran terminal command: '): flush(); step('run','Ran',l[22:])
    elif l.startswith('Checked background terminal output'): flush(); step('run','Checked','background terminal output')
    elif (m:=re.match(r'Searched for files matching `(.+)`, (.+)',l)): flush(); step('read','Searched for',m[1],detail=m[2])
    elif (m:=re.match(r'Ran `(\w+)`',l)):
        flush(); j=i+1; assert L[j].startswith('Completed with input: ')
        js=L[j][22:]
        while True:
            try: a=json.loads(js);break
            except ValueError: j+=1; js+='\n'+L[j]
        i=j; q=a.pop('query',None); s=a.pop('sourcePath',None)
        d=', '.join([m[1]]+[f'{k} {v}' for k,v in a.items()])
        if q: step('docs','Searched the docs for',q,detail=d)
        elif s: step('docs','Opened',s,detail=d,url='https://platform.uno/docs/articles/'+s[:-3]+'.html')
        else: assert not a; step('docs','Loaded',m[1])
    elif re.match(r'(Starting|Completed): \*.+\* \(\d+/\d+\)|Created \d+ todos|Summarized conversation history|Continue to iterate\?|\[object Object\]|Made changes\.|Optimizing tool selection',l):
        flush(); note(l.replace('*',''))
    else:
        assert '[](' not in l and '```' not in l,(i,l)
        buf.append(l)
    i+=1
flush()
for t in turns: t['steps']=sum(len(b.get('items',[])) for b in t['blocks'])
kinds={k:counts[k] for k in('docs','read','write','run','say')}
json.dump(dict(counts=kinds,steps=n,turns=turns),open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(counts,n,[t['steps'] for t in turns],[len(t['blocks']) for t in turns])
