"""Install the Maltese interface kit on each unmodified R2 core and write three STEP files."""
from housing import *
import csv,zipfile
from export import STEPControl_Reader,IFSelect_RetDone,shapes,TopAbs_SOLID,volume,save_step
from revision.assembly import modules_for

def read_solids(path,names):
    r=STEPControl_Reader()
    if r.ReadFile(str(path))!=IFSelect_RetDone or r.TransferRoots()!=len(names):raise ValueError(path)
    parts=list(shapes(r.OneShape(),TopAbs_SOLID))
    assert len(parts)==len(names)
    return dict(zip(names,parts))
def run():
    kits=list(csv.DictReader((HERE/'catalog.csv').open()))
    weights=list(csv.DictReader((V5/'revision/parts.csv').open()))
    with zipfile.ZipFile(HERE/'R2-U1-modules.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for code,group in modules_for().items():
            prefix=code[0]
            extra=[r for r in kits if r['name'][0]==prefix and r['set'] in ('common','maltese')]
            core=read_solids(V5/'revision'/f'{code}-R2.step',list(group))
            more=read_solids(HERE/f'U1-{prefix}.step',[r['name'] for r in extra])
            models={**core,**more}
            for r in extra+[r for r in weights if r['module']==code]:
                if abs(volume(models[r['name']])-float(r.get('step_mm3') or r['volume_mm3']))>.005:
                    raise ValueError((r['name'],'Unexpected revision or step order'))
            # Keep all reference subassemblies separate for independent replacement.
            path=HERE/f'{code}-R2-U1.step'
            save_step(path,models)
            z.write(path,path.name)
            path.unlink()
            print(code,len(models),'solids',flush=True)
    with zipfile.ZipFile(HERE/'R2-U1-modules.zip') as z:
        if z.testzip():raise ValueError('Invalid package')
if __name__=='__main__':run()
