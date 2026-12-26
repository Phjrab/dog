"""E1 collision checks. Recheck each complete assembly at neutral.
Independent relative transforms deduplicate the sampled motion of the common head and tail.
"""
from eco import *
from module_checks import shell_parts
from validate import pair,rel,sweep,EPS
from geometry import source
from collections import Counter
import time
def check():
    out=E/'checks'
    out.mkdir(exist_ok=True)
    rows=[]; fails=[]
    allposes=list(sweep())
    def test(v,mode,n,k,poses):
        near=5.; peak=-1.;count=0
        for pose,p,q in poses:
            u,w=p.bounding_box(),q.bounding_box()
            if any(u[i]>w[i+3]+4 or w[i]>u[i+3]+4 for i in range(3)):gap,x=4.,0.
            else:gap,x=pair(p,q)
            count+=1
            if gap<near:near=gap;where=pose
            if x>peak:peak=x;worst=pose
        row=[v,mode,n,k,count,round(near,5),where,round(peak,6),worst]
        rows.append(row)
        if peak>EPS:print('FAIL',row,flush=True);fails.append(row)
    assembly={v:merged(v) for v in ['A','B','BP']}
    for v,ps in assembly.items():
        print('checking',v,flush=True)
        for n,p in ps.items():
            if p.group=='fixed' and p.kind!='wiring':
                if n=='MG92B_tail' or n.startswith('MG92B') or n=='T1_PWM_seat':
                    assert (p.m-source('body')).volume()<EPS
        for (n,p),(k,q) in itertools.combinations(ps.items(),2):
            test(v,'internal',n,k,[('neutral',p.m,q.m)])
        for mode in ('print','felt'):
            skins=shell_parts('B' if v=='BP' else v,mode)
            for k,m in skins.items():
                for n,p in ps.items():
                    test(v,mode,n,k,[('neutral',p.m,m)])
    # Shared moving geometry and all housing-specific fixed parts.
    base=assembly['A']
    def equal(p,q):
        return p.group==q.group and (p.m-q.m).volume()<EPS and (q.m-p.m).volume()<EPS
    moving={n:p for n,p in base.items() if p.group!='fixed'}
    for v in ('B','BP'):
        for n,p in moving.items():assert equal(p,assembly[v][n]),n
    def distinct(g,h):
        seen=set()
        for what,idx,pose in allposes:
            a,b,c,t=pose
            G={g,h}
            if len(G)==1:return
            if 'tail' in G:tag=(t,) if 'fixed' in G else pose
            elif 'fixed' in G:tag=(a,b if 'yaw' not in G else 0,c if 'head' in G else 0)
            elif 'yaw' in G:tag=(b,c if 'head' in G else 0)
            else:tag=(c,)
            if tag in seen:continue
            seen.add(tag)
            yield what+'_'+str(idx),pose
    print('sweep',flush=True)
    for v,ps in assembly.items():
        for (n,p),(k,q) in itertools.combinations(ps.items(),2):
            if p.group==q.group:continue
            if v!='A' and n in base and k in base and equal(p,base[n]) and equal(q,base[k]):continue
            test(v,'moving',n,k,((what,p.posed(*a),q.posed(*a)) for what,a in distinct(p.group,q.group)))
    for mode in ('print','felt'):
        print('shell',mode,flush=True)
        for v,ps in assembly.items():
            ext=shell_parts('B' if v=='BP' else v,mode)
            for k,m in ext.items():
                target='body' if k=='pads' else k.split('-')[0]
                g='fixed' if target=='body' else target
                for n,p in ps.items():
                    if g==p.group:continue
                    if v!='A' and k!='pads' and n in base and equal(p,base[n]):continue
                    test(v,mode+'-moving',n,k,((what,rel(p,p.posed(*a),a,target),m) for what,a in distinct(p.group,g)))
    with (out/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['body','test','first','second','relative_samples','gap_cap4_mm','at','max_overlap_mm3','worst']);w.writerows(rows)
    print('pairs',len(rows),'samples',sum(r[4] for r in rows),'failures',len(fails),flush=True)
    if fails:raise ValueError(fails[:3])
if __name__=='__main__':check()
