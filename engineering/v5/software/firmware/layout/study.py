"""Pico R3 mechanical screening. Units mm. No board, toolpath, or original CAD is modified."""
from pathlib import Path
import csv, hashlib, math, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HASH = 'ea5c693afee3de73e9fcaab1892a5ed44bf789438b9b1e5906e9c4f9859cab8b'


def measure(path):
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    assert hashlib.sha256(path.read_bytes()).hexdigest() == HASH
    reader = STEPControl_Reader()
    reader.ReadFile(str(path))
    assert reader.TransferRoots()
    obj = reader.OneShape()
    def bbox(shape):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        return [round(float(x), 3) for x in box.CornerMin().Coord()+box.CornerMax().Coord()]
    parts = []
    it = TopExp_Explorer(obj, TopAbs_SOLID)
    while it.More():
        parts.append(bbox(it.Current()))
        it.Next()
    print('OEM', len(parts), bbox(obj), parts[:2])
    assert len(parts)==17 and parts[0]==[0,-.5,-51,21,.5,0]
    assert bbox(obj)==[0,-.5,-52.3,21,3.23,0]
    assert parts[1][1]==.5 and parts[1][4]==3.02


def area(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def study():
    rows = list(csv.reader((ROOT/'economy/cad/catalog.csv').open()))
    body = {r[2]:list(map(float,r[5:11])) for r in rows if r[:2]==['BP','C1']}
    assert body['PDB_allowance']==[-36,-34,129,36,2,145]
    assert body['Power_card_mount'][-1]==129
    assert body['PMM20_allowance'][-1]==124
    zones = {r[0]:tuple(map(float,r[2:6])) for r in list(csv.reader(
        (ROOT/'power/pdb-zones.csv').open()))[1:]}
    assert zones['M2']==(11,-16,26,-3)
    results = []
    for name,gap,shift in [('low',.15,0), ('header',11,0), ('right',.15,10.5), ('left',.15,-10.5)]:
        # Board edge X+36, micro-USB faces +X except left mirror. OEM X,Y,Z become -Y,+Z,-X in the right-facing case.
        pico = (-25.5+shift,-10.5,25.5+shift,10.5)
        screw_margin = min(math.hypot(max(pico[0]-x,x-pico[2],0),
                                      max(pico[1]-y,y-pico[3],0))-3.5
                           for x in (-32,32) for y in (-14,14))
        bottom = 1.6+gap
        top = bottom+3.73
        usb_x = -26.8+shift if shift<0 else 26.8+shift
        plug_center = bottom+.5+(.5+3.02)/2
        plug_board = area((abs(usb_x),-6,abs(usb_x)+20,6),(-36,-18,36,18))
        plug_volume = plug_board*max(0, min(1.6,plug_center+4)-max(0,plug_center-4))
        overlaps = {k:area(pico,r) for k,r in zones.items() if area(pico,r)>0}
        results.append([name,gap,shift,top,16-top,usb_x,plug_center-4,plug_center+4,
                        plug_volume,abs(usb_x)+20+12-36,screw_margin,sum(overlaps.values()),
                        '|'.join(overlaps),'HOLD'])
    assert results[0][8] > 0 and results[1][4] < 0 and all(abs(r[10])<.001 and r[8]==0 for r in results[2:])
    assert len(results[0][-2].split('|'))==7
    with (HERE/'fit.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('case stack_gap x_shift pico_top height_left usb_x plug_bottom plug_top '
                   'plug_board_intersection_mm3 service_beyond_edge screw_keepout_gap '
                   'legacy_zones_overlap_mm2 affected_zones decision'.split())
        for row in results:
            w.writerow([round(x,3) if isinstance(x,float) else x for x in row])
    print('PDB/PMM datums, 4 placements and dimensions checked')


if __name__=='__main__':
    if len(sys.argv)>1:
        measure(Path(sys.argv[1]))
    study()
