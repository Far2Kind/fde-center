import sys,re,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import importlib
old=[];new=[]
for m in ['q_d1','q_d2','q_d3','q_d4','q_d5','q_d67']: old+=importlib.import_module(m).Q
for m in ['q2_d1','q2_d2','q2_d3','q2_d4','q2_d5','q2_d67']:
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),m+'.py')): new+=[(m,i,q) for i,q in enumerate(importlib.import_module(m).Q)]
W=lambda s:set(re.findall(r"[a-z0-9]{4,}",s.lower()))
def sim(a,b): A,B=W(a),W(b); return len(A&B)/max(1,min(len(A),len(B)))
bad=0
for m,i,q in new:
    s=max(sim(q[2]+' '+q[3][0][0],o[2]+' '+o[3][0][0]) for o in old)
    if s>=0.7: print('vs old',m,i,q[0],q[1],round(s,2)); bad+=1
for a in range(len(new)):
    for b in range(a+1,len(new)):
        s=sim(new[a][2][2]+' '+new[a][2][3][0][0],new[b][2][2]+' '+new[b][2][3][0][0])
        if s>=0.7: print('intra',new[a][:2],new[b][:2],round(s,2)); bad+=1
print('near-copies:',bad,'of',len(new))
