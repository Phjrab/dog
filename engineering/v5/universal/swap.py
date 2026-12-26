"""U1 common interface exploded view and measured profile change."""
from views import *
import csv
def run():
    st=next(s for s in PLACES if s.tag=='C-front-R')
    first=dict((s.tag,d) for s,d in objects(BASE))[st.tag]
    second=dict((s.tag,d) for s,d in objects(WIDE))[st.tag]
    body=shell(WIDE)['body']
    old=first['shoe']
    new=second['shoe']
    wide=next(r for r in csv.DictReader((HERE/'interfaces.csv').open()) if r['profile']==WIDE.name and r['joint']==st.tag)
    im=Image.new('RGB',(S*1730,S*1100),WHITE)
    text(im,50,57,'U1   /   같은 하우징에 외장 맞춤부를 교체하는 방법',38,INK,True)
    text(im,1677,58,'C1    •    오른쪽 앞 지지대',22,SLATE,True,'rm')
    for dx,k,l in [(54,'housing','공통 하우징'),(258,'shoe','맞춤 지지대'),(460,'bolt','볼트와 너트'),(661,'wall','넓힌 외장'),(842,'issue','간섭')]:
        label(im,dx,125,k,l)
    rect(im,52,165,1626,1,RULE)
    text(im,52,219,'01     볼트와 너트를 분리',26,INK,True)
    text(im,605,219,'02     기존 받침이 겹치는 위치',26,RED,True)
    text(im,1157,219,'03     맞춤부만 다시 생성',26,TEAL,True)
    shifts={'housing':(0,0,0),'shoe':(0,0,-10),'bolt':(14,0,0),'nut':(-7,0,0)}
    image=render([(m.translate(shifts[k]),k) for k,m in first.items()],518,567,az=-59.,el=18.)
    im.paste(image,(52*S,259*S))
    for x,g in ((605,first),(1157,second)):
        layers=[(body,'wall')]+[(m,k) for k,m in g.items()]
        if g is first:layers.append((old^body,'issue'))
        pane(im,x,259,518,567,layers,'Y',-7.,37.,-1.,13.,5)
    for x,subtitle,line1,line2,c in [
       (52,'M2×12 한 개로 조립','부품을 외피에서 분리한 상태로','혀를 홈에 넣고 가로 볼트를 체결한다.',INK),
       (605,'기존 받침과 '+format(float(wide['unadapted_mm3']),'.2f')+' mm³ 교차','좌우 폭을 104%로 키우면 바닥 경사가','바뀌어 기존 형상과 서로 겹친다.',RED),
       (1157,'최단거리 '+format(float(wide['adapted_mm']),'.3f')+' mm 확보','공통 하우징과 구멍 위치는 유지하고','곡면을 따르는 맞춤부만 교체한다.',TEAL)]:
        text(im,x,876,subtitle,26,c,True)
        text(im,x,927,line1,22,SLATE)
        text(im,x,965,line2,22,SLATE)
    rect(im,52,1013,1626,1,RULE)
    text(im,52,1054,'폭 104%는 호환성을 시험하기 위한 가상 외장이다. 오른쪽 두 그림은 Y = -7 mm에서 자른 같은 축척의 단면이다.',21,INK)
    im.resize((1730,1100),Image.Resampling.LANCZOS).save(HERE/'swap.png')
if __name__=='__main__':run()
