"""Check each duct against all individual Orin-part bounds. A positive gap certifies nonintersection.
Supply the locally generated OEM NPZ on the command line. No mesh is redistributed.
"""
from ducts import *
def run(cache):
    with np.load(cache) as data:
        verts,faces,offsets=data['vertices'],data['faces'],data['solid_offsets']
        assert len(offsets)==1394
        boxes=[]
        for start,end in zip(offsets[:-1],offsets[1:]):
            p=verts[faces[start:end].ravel()]
            boxes.append(np.r_[p.min(0),p.max(0)])
    boxes=np.array(boxes,dtype=float)
    output=[]
    for v,shift in [('BP',(-46,-9,58.4)),('A',(-46,-11,63.9))]:
        b=boxes+np.tile(shift,2)
        # 0.05 per side covers the mesh deflection (0.045 mm).
        low=b[:,:3]-.05; high=b[:,3:]+.05
        for mode in ['print','felt']:
            for name in ('left','right','intake'):
                filename=mode+'-'+('A-' if v=='A' else '')+name
                p=solid(trimesh.load_mesh(HERE/'assembled'/(filename+'.stl')))
                a=np.array(p.bounding_box())
                active=np.where(((low<a[3:]+6.)&(high>a[:3]-6.)).all(axis=1))[0]
                probes=[]
                for i in active:
                    cell=block((low[i]+high[i])/2,high[i]-low[i])
                    gap=cell.min_gap(p,6.)
                    vol=(cell^p).volume() if gap<1e-6 else 0.
                    probes.append((gap,i+1,vol))
                gap,i,_=min(probes)
                hits=[p for p in probes if p[2]>.0001]
                print(v,mode,name,'gap',round(gap,4),i,'hits',hits[:5],flush=True)
                output.append([v,mode,name,len(boxes),len(active),i,round(gap,5),len(hits)])
    with (HERE/'oem-checks.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['frame','shell','duct','solids','near_boxes','closest','gap_after_0.05mm_expansion_mm','overlap_boxes']);w.writerows(output)
    assert all(r[-1]==0 and r[-2]>0 for r in output)
if __name__=='__main__':run(sys.argv[1])
