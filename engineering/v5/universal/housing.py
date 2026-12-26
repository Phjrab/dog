"""Standard open U1 housings for R2 cores. Coordinates in the neutral assembly, mm."""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np
import trimesh
HERE=Path(__file__).resolve().parent
V5=HERE.parent
sys.path[:0]=[str(V5),str(V5/'design'),str(V5/'shell')]
from frame import box,pipe,Part,solid,to_tri
from revision.assembly import merged
from revision.tail.upgrade import translation
from geometry import combine

@dataclass(frozen=True)
class Station:
    tag:str
    key:str
    module:str
    pin:tuple
    outward:tuple
    sign:int=1
    @property
    def axis(self):
        return np.array(self.outward,dtype=float)
    @property
    def q(self):
        return np.array(self.pin,dtype=float)
    def slab(self,x1,x2,u1,u2,h1=-3.,h2=3.):
        # x is transverse, u points to the skin, h is the unused coordinate.
        a=np.abs(self.axis)
        b=1.-a-[1.,0.,0.]
        c=self.q+np.array([(x1+x2)/2,0.,0.])+self.axis*(u1+u2)/2+b*(h1+h2)/2
        d=np.array([x2-x1,0.,0.])+a*(u2-u1)+b*(h2-h1)
        return box(c[0],c[1],c[2]-d[2]/2,*d)
    def rod(self,lo,hi,r):
        # The head is on the outside of the body. Nut access is on the inside.
        return pipe(self.q+[self.sign*lo,0.,0.],self.q+[self.sign*hi,0.,0.],r)
    def keep(self,m,low,high):
        return m.trim_by_plane(self.axis,self.q@self.axis+low).trim_by_plane(-self.axis,-self.q@self.axis-high)
    def core(self,m):
        root=self.keep(m,-120.,-3.25)
        fork=self.slab(-5.,5.,-5.15,2.95)-self.slab(-3.2,3.2,-3.25,4.,-4.,4.)
        return ((root+fork.m)-self.rod(-6.,6.,1.15).m).simplify(.0001)
    def custom(self,m):
        foot=self.keep(m,3.2,120.)
        tongue=self.slab(-3.,3.,-2.95,4.9)
        # Connect both webs of a relieved body stand to its new tongue.
        shoulder=self.slab(-4.2,4.2,3.2,5.2)
        return ((foot+shoulder.m+tongue.m)-self.rod(-6.,6.,1.15).m).simplify(.0001)
    def hardware(self):
        bolt=self.rod(-7.,5.2,1.)+self.rod(5.,7.,1.9)
        center=-self.sign*5.8
        nut=self.slab(center-.8,center+.8,-2.,2.,-2.,2.)-self.rod(-7.,-4.,1.05)
        return bolt,nut

PLACES=(Station('H','head','head',(0.,-120.45,239.),(0,-1,0)),
        Station('T','tail','tail',(52.,132.95,73.6),(0,1,0)))+tuple(
        Station('C-'+pos+'-'+side,'B-'+pos+'-'+side,'body',(s*x,y,30.),(0,0,-1),s)
        for pos,y,x in [('front',-7.,55.8),('rear',38.5,53.8)] for side,s in [('L',-1),('R',1)])
LIB=V5/'modules/adapters/results'
BASE=LIB/'maltese'
WIDE=LIB/'wide-x104'
def read(path):
    return solid(trimesh.load_mesh(path))
def source(station,folder):
    return read(folder/'joined'/(station.key+'.stl'))
def objects(folder):
    for st in PLACES:
        core=st.core(source(st,BASE))
        tip=st.custom(source(st,folder))
        bolt,nut=st.hardware()
        yield st,{'housing':core,'shoe':tip,'bolt':bolt.m,'nut':nut.m}
