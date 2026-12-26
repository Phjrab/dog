from frame import *
def skins(mode):
 return {k:solid(trimesh.load_mesh(ROOT/'shell'/'assembled'/f'{mode}-{k}.stl')) for k in ('body','head','tail')}
def cl(a,b):
 return (a^b).volume()
def quick():
 s={var:skins(var) for var in ('print','felt')}
 for v in 'AB':
  print(v)
  ps=assembly(v)
  for a,b in itertools.combinations(ps.values(),2):
   x=cl(a.m,b.m)
   if x>1e-5:print('Internal',a.name,b.name,round(x,3))
  for a in ps.values():
   for mode,ext in s.items():
    for surface,m in ext.items():
     x=cl(a.m,m)
     if x>1e-5:print('Shell',mode,surface,a.name,round(x,3))
   if len(a.m.decompose())>1:print('split',a.name,len(a.m.decompose()))
if __name__=='__main__':quick()
