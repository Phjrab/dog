"""Draw nominal pre/post sections from the generated C1 solids."""
import sys
from upgrade import HERE,V5,DRIVE,SADDLE,SPINE,upgrade
import eco
sys.path.insert(0,str(V5/'layout'))
from sections_bp import pane,text,rect,label,S,INK,WHITE,SLATE,TEAL,RED,RULE,Image,COL

def layers(parts):
    colors={DRIVE:'motor',SADDLE:'base',SPINE:'spine','Yaw_block_R':'grip','Yaw_block_L':'grip',
            'Yaw_race':'race','C1_PWM_dock':'dock'}
    return [(p.m,colors[k] if k in colors else 'nut' if 'nut' in k else 'bolt')
            for k,p in parts.items() if k in colors or k.startswith('Y1_')]

def run():
    old=eco.merged('BP')
    rev=upgrade(old)
    COL.update({'grip':'#C27725','motor':'#136F6B','base':'#405D78','spine':'#708FA6',
                'nut':'#9B5BAD','bolt':'#2C3447','race':'#AFC3D1','dock':'#9AABBC'})
    im=Image.new('RGB',(S*1720,S*1230),WHITE)
    text(im,48,57,'C1   /   좌우 회전 서보를 탭으로 고정',42,INK,True)
    text(im,1670,57,'Y1     •     단위 mm',23,SLATE,True,'rm')
    for i,(c,l) in enumerate([('motor','MG92B'),('base','새들·받침턱'),('grip','누름쇠'),('spine','중앙 기둥'),('nut','사각 너트'),('bolt','나사'),('race','회전 받침'),('dock','도크')]):
        label(im,50+i*203,114,c,l)
    rect(im,48,150,1624,1,RULE)
    for i,g in enumerate((old,rev)):
        x=48+i*828
        text(im,x,198,'Y1     위아래에서 탭을 잡는 구조' if i else '기존     탭 아래에 받침이 없음',31,TEAL if i else RED,True)
        text(im,x+792,198,'YZ   /   X = 4',21,SLATE,False,'rm')
        pane(im,x,236,794,420,layers(g),'X',4.,-85.,124.2,13.8,5,
             labels=[(-56.6,139.,'MG92B',24,WHITE)])
        text(im,x,691,'받침턱과 누름쇠 사이 2.50   ·   기둥과 서보 밑면 사이 0.70' if i else
             '서보 밑면이 기둥에 닿는다. 가이드만으로는 위아래 이탈을 막지 못한다.',22,SLATE)
    rect(im,48,733,1624,1,RULE)
    text(im,48,777,'탭 옆에서 M2 네 개로 고정',29,TEAL,True)
    text(im,840,777,'XZ   /   Y = -71.30',21,SLATE,False,'rm')
    text(im,876,777,'기둥에 M2.5 두 개로 고정',29,TEAL,True)
    text(im,1668,777,'XZ   /   Y = -49',21,SLATE,False,'rm')
    pane(im,48,817,794,298,layers(rev),'Y',-71.30,-21.,140.,18.9,2)
    pane(im,876,817,794,298,layers(rev),'Y',-49.,-28.5,139.5,13.95,5)
    text(im,48,1150,'탭에 구멍을 내지 않는다. 좌우 나사 축은 X ±9.25다.',22,INK,True)
    text(im,48,1189,'탭이 2.50일 때 누름쇠와 받침 보스 사이에 0.10이 남는다.',20,SLATE)
    text(im,876,1150,'좌우 나사 축은 X ±21이다. 기둥 상단 폭을 5에서 8.2로 늘렸다.',22,INK,True)
    text(im,876,1189,'회전 받침과 도크는 고정 나사를 조인 뒤에 올린다.',20,SLATE)
    im.resize((im.width//S,im.height//S),Image.Resampling.LANCZOS).save(HERE/'comparison.png')
if __name__=='__main__':
    run()
