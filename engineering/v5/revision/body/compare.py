"""Draw registered sections from the source CAD and current replacement solids."""
import csv
import sys
from upgrade import HERE, V5, BOARD, CRADLE, upgrade, drill
import eco
sys.path.insert(0,str(V5/'layout'))
from sections_bp import pane,text,rect,label,S,INK,WHITE,SLATE,TEAL,RED,RULE,Image,COL

def run():
    old=eco.merged('BP')
    rev=upgrade(old)
    with (HERE/'retention.csv').open() as f:
        measures={(r['revision'],r['test'],r['against']):float(r['gap_cap10_mm']) for r in csv.DictReader(f)}
    with (HERE/'oem-check.csv').open() as f:
        volume=next(float(r['sum_of_common_mm3']) for r in csv.DictReader(f) if r['feature']=='x+46_y+49')
    COL.update({'clip':'#B37023','nut':'#8751A3','screw':'#607FA1','issue':RED})
    im=Image.new('RGB',(S*1720,S*1152),WHITE)
    text(im,48,57,'E1-B′   /   보드 후퇴 경로와 고정구',42,INK,True)
    text(im,1670,57,'C1     •     XZ 단면     •     mm',23,SLATE,True,'rm')
    for i,(c,l) in enumerate([('board','보드 포락'),('frame','트레이'),('nut','너트·인서트'),('screw','볼트'),('clip','고정 클립'),('issue','가상 게이지')]):
        label(im,50+i*216,114,c,l)
    rect(im,48,150,1624,1,RULE)
    for i,(tag,g) in enumerate([('base',old),('R1',rev)]):
        x=48+i*828
        color=TEAL if i else RED
        name='기존' if not i else 'R1'
        gap=measures[tag,'board_sweep','C1_shoe_insert_1']
        deck=measures[tag,'board_sweep','deck_Y63.25_to_72.75']
        text(im,x,198,f'{name}     인서트 상단 여유 {gap:.2f} mm',31,color,True)
        text(im,x+792,198,'Y = 68',21,SLATE,False,'rm')
        layers=[(g[CRADLE].m,'frame'),(g['C1_shoe_insert_1'].m,'nut'),(g[BOARD].m.translate((0.,10.,0.)),'board')]
        pane(im,x,236,794,319,layers,'Y',68.,-27.,48.6,44.,1,
             labels=[(-18.,54.65,'보드 밑면   Z = 53.50',22,WHITE),
                     (-12.7,51.8,'트레이',20,WHITE)])
        text(im,x,590,f'뒤쪽 받침면 여유 {deck:.2f} mm   ·   꼬리 도크를 빼고 보드를 +Y로 10 mm 이동',22,SLATE)
    rect(im,48,631,1624,1,RULE)
    text(im,48,679,'기존     Ø2.5 관통 경로가 막힘',30,RED,True)
    text(im,840,679,'Y = 49',21,SLATE,False,'rm')
    text(im,876,679,'R1     가드 바깥쪽에서 고정',30,TEAL,True)
    text(im,1668,679,'Y = 57.75',21,SLATE,False,'rm')
    probe=drill(46,49,49.5,1.25,11.5).m
    pane(im,48,717,794,302,[(old[BOARD].m,'board'),(old[CRADLE].m,'frame'),(probe,'issue')],
         'Y',49.,25.,47.3,15.,5,labels=[(34.,60.,'Jetson',23,WHITE),(46.,63.,'Ø2.5',21,WHITE)])
    layers=[(rev[BOARD].m,'board'),(rev[CRADLE].m,'frame')]
    for k in ['bolt','nut','clip']:
        layers.append((rev['R1_guard_'+k+'_R_Rear'].m,'screw' if k=='bolt' else k))
    pane(im,876,717,794,302,layers,'Y',57.75,26.,47.3,15.,5,labels=[(34.,60.,'Jetson',23,WHITE)])
    text(im,48,1053,f'X = 46에서 NVIDIA STEP과 {volume:.3f} mm³ 교차',23,INK,True)
    text(im,48,1096,'초록색은 기판과 가드의 단순화된 공간이다. 빨간색은 시험축이다.',21,SLATE)
    text(im,876,1053,'X = 56.25에서 M3로 체결   ·   클립 아래 포락 여유 0.35 mm',23,INK,True)
    text(im,876,1096,'좌우 뒤 클립을 분리한 다음 앞 클립을 남기고 보드를 빼낸다.',21,SLATE)
    im.resize((im.width//S,im.height//S),Image.Resampling.LANCZOS).save(HERE/'comparison.png')
if __name__=='__main__':
    run()
