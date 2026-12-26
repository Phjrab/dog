"""B-prime battery/board layout, using the stock M1 H1 and T1 interfaces.
World millimetres. The stock B table and model files are not edited.
"""
from interfaces import modules_for as stock_modules, BOLTS, SHOE_X, bore
from frame import Node, Part, box, drill

BZ, CY = 53.5, 17.5
BAT_Y, BAT_Z = 39., 25.
BATT_W, BATT_D = 77.65, 85.35
PDB_Y, PDB_Z = -16., 129.
PMM_Y, PMM_Z = -12., 108.


def raised(node,dz):
    """Translate both the CSG primitive tree and its manifold for STEP parity."""
    args=list(node.args)
    if node.k in ('union','cut'):
        args=[raised(c,dz) for c in args]
    elif node.k in ('plate','box'):
        args[2]+=dz
    elif node.k=='pipe':
        args[2]+=dz
        args[5]+=dz
    else:
        raise ValueError(node.k)
    return Node(node.k,tuple(args),node.m.translate((0.,0.,dz)))


def carrier(bz):
    # Keep the flange and its keyed bolt pattern fixed, shortening only the
    # riser between the raised shelf and the mating face.
    dock=box(-2.5,68,bz,39,9,2.5)+box(2,66,bz+1,22,4,81-bz-1)
    for x in SHOE_X:
        dock=dock-drill(x,68,bz-1,1.4,6)-drill(x,68,bz+1,2.5,90-bz)
    for x,z in BOLTS:
        dock=dock-bore(x,z,1.90,63,69)
    return dock


def basket():
    # A front or rear cover would intersect the felt liner. Use two underpack
    # bands and open-ended edge guides. Slots admit retaining straps.
    s=box(0,19,23.,85.,8.,2.)+box(0,60,23.,85.,8.,2.)
    for side in (-1,1):
        s=s+box(side*41.,39.,23.,3.,69.,7.)
        for y in (20.,66.):
            s=s+box(side*43.,y,23.,3.,12.,7.)
            s=s-box(side*42.,y,22.,2.,8.,10.)
    return s


def support(side,zt):
    # Under-shelf contact at Y=56, and a second arm to the outboard side rail.
    x=side*41.
    main=box(x,12,30,3,8,zt-30)+box(side*46,12,zt-3,12,8,3)
    main=main+box(x,56,30,3,6,zt-30)
    rib=main+box(x,34,30,3,44,3)+box(side*43.,20,30,3,12,3)
    return rib-box(side*42.,20.,29.,2.,8.,5.)


def spacer(side,y,depth):
    # Lower pocket clears the existing B pad's upstanding cheek by 0.35.
    # Seat bottom and the unmodified pad keep their original packing allowance.
    base=box(side*52.25,y,43.5,5.5,depth,7.)
    bridge=box(side*53.875,y,48.35,8.75,depth,2.15)
    lip=box(side*56.8,y,49.,2.9,depth,6.)
    return base+bridge+lip


def modules_for(v='BP'):
    """BP is the real pack study. THIN16 only reserves a hypothetical volume."""
    if v not in ('BP','THIN16'):
        raise ValueError(v)
    bp=(v=='BP')
    modules=stock_modules('B')
    c=modules['C1']
    a=stock_modules('A')['C1']
    bz=BZ if bp else 46.5
    zt=bz-3.
    def put(k,s,kind='frame'):
        c[k]=Part(k,kind,s)
    if bp:
        for k in ('Orin_Nano_P3766','DC_elbow','Orin_cradle_M1',
                  'C1_shoe_bolt_1','C1_shoe_bolt_2','C1_shoe_insert_1','C1_shoe_insert_2'):
            p=c[k]
            put(k,raised(p.shape,7.),p.kind)
        c.pop('C1_tail_dock_B')
        put('C1_tail_dock_BP',carrier(bz))
        put('Spine_shim_BP',box(0,-22,43.5,24.,9.,7.))
    c.pop('RRC2054')
    put('RRC2054' if bp else 'Envelope_16mm',box(0,BAT_Y,BAT_Z,BATT_W,BATT_D,23. if bp else 16.),'battery')
    put('Pack_basket',basket())
    for k in ('PMM20_allowance','PDB_allowance','Power_card_mount','PMM_mount'):
        c[k]=a[k]
    for side,tag in [(-1,'L'),(1,'R')]:
        put(tag+'_pack_riser',support(side,zt))
        rail=box(side*54,-6,zt+11,3,10,PMM_Z-zt-11)
        rail=rail+box(side*49.5,-6,PMM_Z-2.5,8,10,2.5)
        rail=rail+box(side*47,-6,PMM_Z-1,3,10,PDB_Z-PMM_Z+1)
        rail=rail+box(side*42.75,-6,PDB_Z-2.5,9.5,10,2.5)
        put(tag+'_power_rail',rail)
        if bp:
            put(tag+'_pad_spacer_front',spacer(side,-7.,9.))
            put(tag+'_pad_spacer_rear',spacer(side,38.5,12.))
    return modules


def merged(v='BP'):
    return {k:p for parts in modules_for(v).values() for k,p in parts.items()}
