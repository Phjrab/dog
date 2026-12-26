# E1 · MG92B 네 개로 움직이는 말티즈

[**B′ 조립 STEP**](cad/E1-BP.step) · [회전해서 보기](cad/E1-BP.glb) · [Blender 동작 파일](Maltese-E1.blend) · [절개 렌더](oem-cut-BP.png) · [단면](view/sections.png) · [전원과 PWM](electrical/README.ko.md)

**B형 중앙 지지대를 유지하면서 비용과 배터리 높이를 낮추려면 E1-B′를 먼저 시험한다.** 목 중심 (0, −62, 189) mm, 머리와 꼬리 결합면을 유지했다. [직접 교환 시험](../layout/README.ko.md)에서 기존 B에 RRC2054를 아래로 옮기면 라이너와 겹쳤다. B′에서는 Jetson과 받침을 7 mm 올리고 팬 앞쪽 위에 PMM과 PWM·전력 분배용 PCB를 놓았다. 배터리 중심은 106.5 mm에서 36.5 mm로 낮아지고 트레이 밑에 1.5 mm가 남는다. 실제 무게중심은 조립 후 측정한다.

![B′ 몸통 안의 Jetson, 배터리, 덕트와 네 개의 서보](oem-cut-BP.png)

## 어떤 파일을 쓰는가

| 구성 | 몸통 차이 | 중립 STEP 검사 | CAD |
|---|---|---|---|
| E1-A | 양쪽 지지대, 아래 배터리, 위 전원부 | 53개, 1,378쌍 | [STEP](cad/E1-A.step) · [GLB](cad/E1-A.glb) · [절개](oem-cut-A.png) |
| E1-B | 중앙 지지대, 위 배터리, 아래 전원부 | 52개, 1,326쌍 | [STEP](cad/E1-B.step) · [GLB](cad/E1-B.glb) |
| E1-B′ | 중앙 지지대, 아래 배터리, 앞쪽 위 전원부 | 57개, 1,596쌍 | [STEP](cad/E1-BP.step) · [GLB](cad/E1-BP.glb) · [배치 비교 단면](../layout/comparison.png) |

- 머리 [H1](cad/H1.step)과 꼬리 [T1](cad/T1.step)는 세 E1 몸통 [C1-A](cad/C1-A.step)·[C1-B](cad/C1-B.step)·[C1-B′](cad/C1-BP.step)에 공통이다. 구조물 STL은 [머리](cad/H1-frames.zip)·[B′ 몸통](cad/C1-BP-frames.zip)·[꼬리](cad/T1-frames.zip)로 나뉜다. 배선과 혼이 다른 M1의 모터 부품 및 전기 포트와 섞지 않는다.
- STEP과 GLB는 내부 기구와 부품 장착 공간이다. 실제 보드 형상은 [NVIDIA STEP 조립 방법](../thermal/README.ko.md)에 따라 Blender에서 불러온다. 공개 Blender의 기판은 간략화돼 있다. BP 또는 A 장면에서 Cut, Board, Cooling, Print, Liner를 전환하고 스페이스바로 7초간의 머리와 꼬리 동작을 확인한다. [각도별 영상](../motion/inspect.html)은 동일한 외장 동작을 보여 준다.
- [4색 외장 또는 펠트 라이너](../shell/README.ko.md)에 맞춰 B′는 B용 지지 패드를 쓴다. [등판과 세 덕트](../thermal/README.ko.md)를 함께 사용한다. B0520 시야가 중요하면 [교체용 01 얼굴](../optics/README.ko.md)을 먼저 시출력한다. Blender에는 기본 눈 창을 유지했다.
- [기구표](cad/catalog.csv)와 [STEP 전수 검사](cad/interference.csv)에서 4,300쌍이 기준 0.0001 mm³를 넘지 않았다. [가동 검사](checks/pairs.csv)는 중립, 목 819개, 꼬리 37개, 인사 169개 자세에서 동일한 상대 자세와 공용 부품을 중복 계산하지 않았다. 959,057회 비교에서 기준을 넘는 교차는 없었다. 설계별 가동부와 외장 검사이며 케이블, 치형, 유격, 탄성 변형, 모든 연속 자세를 보장하지 않는다. 덕트는 별도의 중립 검사다.

## 가격과 구동

[디바이스마트 15819780](https://www.devicemart.co.kr/goods/view?no=15819780)의 TowerPro MG92B(Adafruit 2307)는 2026년 12월 26일 20시 59분 한국 시간 기준 개당 26,950원, 네 개 107,800원이다. 기존 M1 423,060원보다 **315,260원 절감**한다. 부가세를 포함한 서보만의 비교다. [조회 기록](electrical/stock.csv)에는 99개와 해외 평균 준비 기간 2주가 표시됐다. 재고 예약과 구매는 하지 않았다. 제어기, 감속부, 하네스, 체결구와 운임은 별도다.

![M1과 E1의 기구 및 비용 비교](view/compare.png)

[제조사](https://towerpro.com.tw/?product=mg92b)의 22.8 × 12 × 31 mm 본체와 [공급사](https://www.adafruit.com/product/2307)의 탭 포함 36 × 12 × 31 mm, 14 g을 기준으로 했다. 탭과 출력축의 세부 위치는 가정이다. 20T 혼·나사·배선 출구를 실물에 맞춰야 한다.

| 축 | 관절 범위 | 감속비 | 서보 범위 | 인사 중 서보 최고 속도 °/s | 설계 토크 N·m |
|---|---:|---:|---:|---:|---:|
| 좌우 | ±30° | 1대1 | ±30° | 69.16 | 0.03211 |
| 끄덕임 | ±15° | 4대1 | ±60° | 317.38 | 0.04240 |
| 기울임 | ±12° | 2대1 | ±24° | 71.83 | 0.03932 |
| 꼬리 | ±18° | 1대1 가정 | ±18° | 137.77 | 0.03234 |

[하중 계산](checks/torque.csv)은 [M1과 같은 가정](../design/README.ko.md)에 두 가동 서보의 실장 질량 14 g씩, 전달 효율 85·75·75·65%를 적용했다. [인쇄형](checks/mass-print.csv)과 [양모형](checks/mass-felt.csv) 중 큰 모터축 토크를 적었다. 중력·가속도 모멘트와 마찰 여유 0.01 N·m의 합에 계수 2를 적용한 뒤 효율과 감속비로 나눴다.

제조사 5 V 정지 토크 0.304 N·m의 20%인 0.0608 N·m를 임시 비교값으로 두면, 끄덕임의 여유 비율이 1.43배로 제일 작다. 제조사 0.13초/60°를 환산한 461.5°/s는 실제 하중에서 보장되지 않는다. **무게를 맞춘 지그에서 끄덕임부터 저속으로 시험한다.** 감속기 관성, 실제 연속 토크, 발열과 출력축 유격을 확인하기 전에는 영상 속도를 제어기에 전송하지 않는다. 피치원은 기어의 배치 공간이고 실제 이빨, 베어링 고정, 기계식 스토퍼와 꼬리 전달부는 설계 중이다.

[전원 검토](electrical/README.ko.md)에서는 5 V PWM 네 채널과 별도의 감시 MCU를 사용한다. 기존 M1의 12 V 및 TTL 배선은 사용하지 않는다. 12 V 팩에서 축당 2 A 고장 가정 시 입력 5.79 A가 팩 한도 5 A를 넘는다. 독립적인 전류 제한과 전원 차단을 검증해야 한다. 회로도, 실장 배선과 제조용 Gerber는 아직 없다.

## 재생성

[CAD 환경](../design/README.ko.md)을 갖춘 후 engineering/v5에서 실행한다. 덕트와 외장 원본은 저장소에서 가져온다.

```sh
python -B design/eco_cad.py
python -B design/eco_checks.py
python -B design/loads.py --economy
python -B design/studio.py --economy
```

[감속부 단면 생성](view/README.ko.md) · [B′ 비교 검사](../layout/README.ko.md) · [덕트와 제조사 STEP 재현](../thermal/README.ko.md)
