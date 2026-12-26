"""Off-robot trial. Pull a shoe, feed a bolt, try to pivot the seated shoe."""
import csv
from housing import *
from layout.check_bp import pair

def run():
    rows=[]
    for folder in (BASE,WIDE):
        for st,m in objects(folder):
            # Push a bolt inward 14 mm from outside. Insert the nut separately
            # from the opposite side. The threads are represented by a bore.
            bolt=st.rod(-7.,19.,1.)+st.rod(5.,21.,1.9)
            nut_in=-st.sign*5.8
            nut_out=nut_in-st.sign*7.
            nut=st.slab(min(nut_in,nut_out)-.8,max(nut_in,nut_out)+.8,-2.,2.,-2.,2.)-st.rod(-15.,-4.,1.05)
            bolt_fit=pair(bolt.m,m['housing']+m['shoe']+m['nut'])
            nut_fit=pair(nut.m,m['housing']+m['shoe'])
            z=[]
            for a in (-10.,10.):
                moved=m['shoe'].translate(-st.q).rotate((a,0.,0.)).translate(st.q)
                z.append(pair(moved,m['housing'])[1])
            rows.append([folder.name,st.tag,*bolt_fit,*nut_fit,*z])
    with (HERE/'bench.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['profile','joint','bolt_gap_mm','bolt_sweep_mm3','nut_gap_mm','nut_sweep_mm3','at_minus10_mm3','at_plus10_mm3'])
        w.writerows(rows)
    bad=[r for r in rows if max(r[3],r[5])>.0001 or min(r[-2:])<.0001]
    if bad:raise ValueError(bad)
if __name__=='__main__':run()
