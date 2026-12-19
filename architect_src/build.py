import json, random, sys, os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from content import *
Qs=[]
for m in ['q_d1','q_d2','q_d3','q_d4','q_d5','q_d67']: Qs+=__import__(m).Q
dom_of={t['id']:d['id'] for d in DOMAINS for t in d['topics']}
rng=random.Random(20261219)
TGT=[i%4 for i in range(400)]; rng.shuffle(TGT); tg=iter(TGT)
import os, hashlib
OLD={}
_p='/home/claude/fde-center/architect.json'
if os.path.exists(_p):
    for oq in json.load(open(_p)).get('questions',[]): OLD[(oq['mock'],oq['question'])]=oq
OLDM={m['id']:m for m in (json.load(open(_p)).get('mocks',[]) if os.path.exists(_p) else [])}
out=[]; cnt={}
from patch import P
from patch2 import C,P2
for i,q in enumerate(Qs):
    mock,tid,stem,opts=q[:4]; opts=list(opts); n=q[4] if len(q)>4 else 1
    for k,t in P.get(i,{}).items(): opts[k]=(t,opts[k][1])
    for k,t in P2.get(i,{}).items(): opts[k]=(t,opts[k][1])
    if i in C: opts[0]=(C[i],opts[0][1])
    assert tid in dom_of, tid; assert len(opts)==4
    idx=list(range(4)); rng.shuffle(idx)
    if n==1:
        t=next(tg); idx.remove(0); idx.insert(t,0)
    o=[opts[k] for k in idx]; ans=sorted(idx.index(k) for k in range(n))
    cnt.setdefault(mock,{}); d=dom_of[tid]; cnt[mock][d]=cnt[mock].get(d,0)+1
    if (mock,stem) in OLD:
        oq=dict(OLD[(mock,stem)]); oq['topic']=tid; oq['domain']=d; out.append(oq); continue
    out.append({"mock":mock,"domain":d,"topic":tid,"question":stem,"options":[x[0] for x in o],"why":[x[1] for x in o],
                "answer":ans[0] if n==1 else ans,"select":n})
# ids
seen={(x['mock'],x['question']) for x in out}
out+=[dict(q) for k,q in OLD.items() if k not in seen]  # never drop a question from the bank
seq={}
used={x['qid'] for x in out if x.get('qid')}
for x in out:
    if x.get('qid'): continue
    n=1
    while '%s%02d'%(x['mock'],n) in used: n+=1
    x['qid']='%s%02d'%(x['mock'],n); used.add(x['qid'])
for m in sorted(cnt): print(m,sum(cnt[m].values()),dict(sorted(cnt[m].items())))
pos=[0]*4
for x in out:
    a=x['answer'] if isinstance(x['answer'],int) else x['answer'][0]; pos[a]+=1
longest=sum(1 for x in out if x['select']==1 and max(range(4),key=lambda k:len(x['options'][k]))==x['answer'])
print('answer pos',pos,'correct=longest',longest,'/',sum(1 for x in out if x['select']==1),'multi',sum(1 for x in out if x['select']>1))
data={"updated":"2026-12-19","exam":EXAM,"domains":DOMAINS,"plan":PLAN,"questions":out,
 "flashcards":[{"domain":a,"front":b,"back":c} for a,b,c in FLASH],"cheatsheet":CHEAT,
 "checklist":[{"title":a,"items":b} for a,b in CHECKLIST],"sources":SOURCES,
 "mocks":[OLDM.get(m,{"id":m,"name":"Mock "+m,"created":"2026-12-19"}) for m in sorted(cnt)]}
for m in data['mocks']: m.setdefault('created','2026-12-19')
s=json.dumps(data,ensure_ascii=False,indent=1)
assert '\u2014' not in s, 'em dash'
open(_p,'w').write(s); print(len(s))
