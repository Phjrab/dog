"""Render one compact side-by-side chart from evaluate.py results."""
from pathlib import Path
import csv
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'modules/view'))
from plate import Page, TEAL, RUST, INK, SUB, PLUM, RULE

KEYS = (('video', '영상 원본   24 fps', RUST), ('target', '목표각   50 Hz', TEAL),
        ('pwm', '정수 PWM 역산   50 Hz', PLUM))
AXES = (('yaw', '좌우'), ('pitch', '끄덕임'), ('roll', '기울임'), ('tail', '꼬리'))


def rows(file):
    with (HERE / file).open() as f:
        return [a for a in csv.DictReader(f) if a['skin']=='felt']


def render():
    track = rows('greet.csv')
    metrics = {(a['source'], a['axis']):a for a in rows('torque.csv') if a['action']=='greet'}
    pg = Page(2300, 1620)
    pg.heading('인사 동작의 속도와 하중', '같은 펠트형 머리와 꼬리에 영상 동작과 제어기용 인사를 적용했습니다. 수치는 모두 계산값입니다.')
    pg.text(2200, 90, 'R2    /    MG92B', 34, TEAL, 6, 'rm')
    pg.line([(100, 234), (2200, 234)])
    pg.text(100, 303, '머리 끄덕임   °', 39, INK, 6)
    for x, (_, name, color) in zip((935, 1340, 1735), KEYS):
        pg.line([(x, 303), (x+49, 303)], color, 8)
        pg.text(x+70, 303, name, 31, color, 6)
    for a in (-8, 0, 8):
        y = 531-18*a
        pg.line([(198, y), (2195, y)], RULE if a else '#93ABB5', 2)
        pg.text(161, y, f'{a}', 29, SUB, 4, 'rm')
    for t in range(0, 12):
        x = 198+t*180
        pg.line([(x, 377), (x, 684)], '#E1E7E8', 1)
        pg.text(x, 723, str(t) if t<11 else '11초', 29, SUB, 4, 'mm')
    for src, label, color in KEYS:
        pts = [(198+float(a['time_s'])*180, 531-float(a['pitch_deg'])*18)
               for a in track if a['source']==src]
        if src!='pwm':
            pg.line(pts, color, 5 if src=='video' else 7)
        else:
            for xy in pts[::6]:pg.dot(xy, 3.4, color)
        pg.dot(pts[-1], 6, color)
    pg.text(100, 801, '제어기용 인사는 원본 각도의 ¼로 줄이고 재생 시간을 1.5배로 늘렸습니다. 앞뒤 중립 구간을 포함한 마지막 표본은 11.04초입니다.', 31, SUB, 4)
    pg.line([(100, 866), (2200, 866)])
    columns = [(100, '서보 최고 속도', '°/s', 'shaft_deg_s', 340, 1, 1),
               (1180, '서보 토크 검토값', 'mN·m', 'shaft_screen_Nm', 60.8, 1, 1000)]
    for left, label, unit, key, maximum, digits, scale in columns:
        pg.text(left, 942, label, 42, INK, 6)
        pg.text(left+1000, 942, unit, 31, SUB, 4, 'rm')
        start = left+160
        if key=='shaft_screen_Nm':
            pg.text(start+749, 985, '임시 기준   60.8', 25, SUB, 4, 'rm')
            pg.line([(start+750, 1007), (start+750, 1432)], SUB, 2)
        for i, (axis, text) in enumerate(AXES):
            y = 1047+i*114
            pg.text(left, y, text, 33, INK, 6)
            for offset, (src, desc, color) in zip((-29, 0, 29), KEYS):
                value = float(metrics[src, axis][key])*scale
                end = start+750*value/maximum
                pg.line([(start, y+offset), (end, y+offset)], color, 12)
                pg.text(end+15, y+offset, f'{value:.{digits}f}', 25, color, 6)
    pg.line([(100, 1475), (2200, 1475)])
    pg.text(100, 1533, '토크는 전체 자세의 최대 중력과 인사 중 최대 관성에 마찰 여유와 계수 2를 적용했습니다. 60.8 mN·m는 5 V 정지 토크의 20%입니다.', 29, SUB, 4)
    pg.text(100, 1577, '실제 연속 허용 토크는 별도 시험이 필요합니다. 정수 PWM의 역산값에는 예시 보정과 펄스 반올림의 영향이 포함됩니다.', 29, SUB, 4)
    pg.export(HERE / 'comparison.png')


if __name__ == '__main__':
    render()
