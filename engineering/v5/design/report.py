"""Join only unchanged pairs from the A/B study with recomputed M1 pairs and check coverage."""
from interfaces import *
import hashlib
from collections import Counter
def data(path):return list(csv.DictReader(path.open()))
def main():
    out=ROOT/'outputs'
    types=['internal','print','felt']
    summary={}
    cfg={'revision':'M1','units':'mm','axes':{'+Y':'rear','+Z':'up'},'head_pivot':PIVOT.tolist(),'tail_pivot':TAIL.tolist(),
         'H1':{'datum':H_PORT.tolist(),'remove':[0,0,1],'pin_x':PINS,'pin_z':167.5,'pin_axis':'Y','pin_diameter':2.5,'bore':2.8,'tongue_xy':[6,10],'slot_xy':[6.6,10.6]},
         'T1':{'datum':T_PORT.tolist(),'remove':[0,1,0],'bore_XZ':BOLTS,'bore_axis':'Y','bore':2.9,'spindle_diameter':6,'spindle_mate_bore':6.4},
         'C1':{'removable_tail_dock_screw_x':SHOE_X,'screw_y':68,'screw_axis':'Z','A_base_z':59,'B_base_z':46.5},
         'sampled_ranges_deg':{'neck_ZXY':[[-30,30,5],[-15,15,5],[-12,12,3]],'tail_Z':[-18,18,1]},
         'profile_examples':['adapters/maltese.json','adapters/wide-x104.json']}
    (MDIR/'platform.json').write_text(json.dumps(cfg,indent=2)+'\n')
    allrows=[]
    for v in 'AB':
        ps=merged(v);old=assembly(v)
        unchanged=set(ps)&set(old)
        d={}
        for r in data(out/'pairs.csv'):
            if r['version']!=v:continue
            k=r['mode'];x,y=r['part_1'],r['part_2']
            if x not in unchanged or (k=='internal' and y not in unchanged):continue
            if k=='internal':x,y=sorted([x,y])
            d[k,x,y]=[float(r['min_gap_capped4_mm']),float(r['max_common_mm3']),r['gap_pose'],'base']
        for r in data(MDIR/'module-pairs.csv'):
            if r['body']!=v:continue
            k=r['type'];x,y=r['part1'],r['part2']
            if k!='internal' and y not in ('head','body','tail'):continue
            if k=='internal':x,y=sorted([x,y])
            assert (k,x,y) not in d
            d[k,x,y]=[float(r['gap4_mm']),float(r['max_overlap_mm3']),r['nearest_pose'],'M1']
        keys={('internal',*sorted(pair)) for pair in itertools.combinations(ps,2)}
        keys.update(itertools.product(types[1:],ps,['head','body','tail']))
        assert keys==set(d),keys-set(d)
        assert max(t[1] for t in d.values())<=.0001
        allrows.extend([v,*key,*d[key]] for key in sorted(d))
        report=summary[v]={}
        items=[r for r in data(MDIR/'items.csv') if r['body']==v]
        assert {r['name'] for r in items}==set(ps)
        def spans(parts):
            b=np.array([p.m.bounding_box() for p in parts])
            return (b[:,3:].max(axis=0)-b[:,:3].min(axis=0)).round(4).tolist()
        report['counts']=dict(Counter(r['module'] for r in items))
        report['frame_material_cm3']=round(sum(float(r['cad_mm3']) for r in items if r['kind']=='frame')*.001,4)
        report['frame_xyz']=spans(p for p in ps.values() if p.kind=='frame')
        report['fixed_core_xyz']=spans(p for p in ps.values() if p.group=='fixed' and p.kind!='wiring')
        report['full_neutral_xyz']=spans(ps.values())
        for t in types:
            measures={k:value for k,value in d.items() if k[0]==t}
            lo=min(measures,key=lambda k:measures[k][0])
            report[t]={'pairs':len(measures),'max_overlap':max(value[1] for value in measures.values()),
                    'nearest':list(lo[1:]),'gap':measures[lo][0],'sample':measures[lo][2]}
        print(v,report,flush=True)
    with (MDIR/'combined-pairs.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['body','category','first','second','gap_cap4_mm','max_overlap_mm3','nearest_pose','geometry']);w.writerows(allrows)
    for file,key,n in [('modules/release.csv','max_overlap_mm3',None),('modules/step-checks.csv','intersection_mm3',1936),('modules/module-pairs.csv','max_overlap_mm3',1767),
        ('shell/motion-checks.csv','intersection_mm3',2394),('shell/mount-motion.csv','intersection_mm3',4776),('shell/pad-checks.csv','intersection_mm3',828),
        ('modules/adapters/results/checks.csv','intersection_mm3',1744)]:
        rows=data(ROOT/file)
        assert (n is None or len(rows)==n) and max(abs(float(r[key])) for r in rows)<.0001,(file,len(rows))
    assert all(float(r['screen_over_design'])>1 for r in data(out/'torque.csv'))
    hashes=json.loads((MDIR/'adapters'/'results'/'run.json').read_text())['source_sha256']
    for name,digest in hashes.items():
        assert any(p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==digest for p in (D/name,ROOT/'shell'/name,MDIR/'adapters'/name)),name
    (MDIR/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()
