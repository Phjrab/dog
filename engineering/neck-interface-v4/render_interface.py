"""Generate the V4 CAD overview PNG from the FreeCAD document."""
from pathlib import Path
import FreeCAD as A
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as p
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.lines import Line2D
D=Path(__file__).resolve().parent
doc=A.openDocument(str(D/'Maltese-Neck-Interface-V4.FCStd'))
groups={'Upright':'#24778f','Backer':'#68737e','Bridge':'#1b8990','Barrel':'#1b8990','Retainer':'#7e92a3','Stop':'#e99e3b','Bearing':'#bac6d1','Shaft':'#9aabc1','Spacer':'#9aabc1','Yoke':'#ca7851'}
fig=p.figure(figsize=(14.5,7.6),facecolor='#f2f5f7')
ax=fig.add_axes([.025,.12,.46,.73],projection='3d'); ax.set_proj_type('ortho')
ax2=fig.add_axes([.50,.12,.43,.73],projection='3d'); ax2.set_proj_type('ortho')
for a,detail in [(ax,False),(ax2,True)]:
    for o in doc.Objects:
        if detail and ('Upright' in o.Name or 'Backer' in o.Name):continue
        key=next((k for k in groups if k in o.Name),None)
        if not key:continue
        vertices,faces=o.Shape.tessellate(.75)
        vv=[(v.x,v.y+62,v.z) for v in vertices]
        a.add_collection3d(Poly3DCollection([[vv[i] for i in f] for f in faces],
              facecolors=groups[key],edgecolor='#4c617a',linewidth=.12,alpha=.85))
    if not detail:
        a.set(xlim=(-82,82),ylim=(-46,38),zlim=(0,206),title='A   Load path to chassis')
        a.set_box_aspect([164,84,206])
    else:
        a.set(xlim=(-42,42),ylim=(-43,43),zlim=(137,202),title='B   Replaceable yaw cartridge')
        a.set_box_aspect([84,86,65])
    a.view_init(23,-62)
    a.set(xlabel='X mm',ylabel='Y from neck axis, mm',zlabel='Z mm')
    a.set_facecolor('#f2f5f7')
fig.text(.052,.925,'FELT MALTESE / NECK INTERFACE V4',fontsize=24,weight='bold',color='#183247')
fig.text(.053,.885,'FreeCAD geometry  |  3-axis pivot retained  |  Prototype review only',fontsize=12,color='#365368')
names=[('Upright','Frame'),('Bridge','Cross bridge / barrel'),('Yoke','Moving yoke'),('Stop','Yaw stop'),('Shaft','Shaft / spacer')]
fig.legend([Line2D([0],[0],color=groups[k],lw=6) for k,n in names],[n for k,n in names],
           loc='lower center',bbox_to_anchor=(.5,.025),ncol=5,frameon=False,fontsize=11)
fig.savefig(D/'Maltese-Neck-Interface-V4.png',dpi=132)
