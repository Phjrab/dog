"""Inspect a local tessellation without copying any OEM geometry into the repo."""
import numpy as np
import sys
from itertools import product
from pathlib import Path

PIVOT=np.array([-46.,-9.,58.4])
DATUMS=tuple(product((-46.,46.),(-9.,49.)))

class Board:
    def __init__(self,cache):
        with np.load(cache) as z:
            self.v=z['vertices'].astype('f8')+PIVOT
            self.f=z['faces']
            self.item=z['solid']
        self.tri=self.v[self.f]
        self.lo=self.tri.min(1)
        self.hi=self.tri.max(1)

    def column(self,x,y):
        p=np.array([x,y])+[.000021,.000017]
        index=np.where(((p>=self.lo[:,:2])&(p<=self.hi[:,:2])).all(1))[0]
        tri=self.tri[index]
        a,b,c=[z for z in tri.transpose(1,0,2)]
        u,v=b-a,c-a
        w=p-a[:,:2]
        det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
        det[np.abs(det)<1e-12]=np.nan
        t=(w[:,0]*v[:,1]-w[:,1]*v[:,0])/det
        h=(u[:,0]*w[:,1]-u[:,1]*w[:,0])/det
        z=a[:,2]+u[:,2]*t+v[:,2]*h
        q=(t>=0)&(h>=0)&(t+h<=1.)
        return sorted((round(float(z[j]),5),int(self.item[index[j]])) for j in np.where(q)[0])
if __name__=='__main__':
    b=Board(sys.argv[1])
    for pt in DATUMS:
        print(pt,b.column(*pt))
