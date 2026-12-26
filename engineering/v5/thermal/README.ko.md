# Jetson Orin Nano · 등 흡기와 양쪽 배기

[조립 절개](../economy/oem-cut-BP.png) · [B′ 냉각 경로](view/airflow.png) · [NVIDIA 원본과 좌표](oem/README.ko.md) · [덕트 간섭](clearance.csv) · [Jetson 부품별 경계 검사](oem-checks.csv)

**B′에서는 등으로 바깥 공기를 들여와 기존 냉각팬 위로 보내고, 좌우 방열핀에서 나오는 공기를 각각 옆구리로 빼는 방식을 우선 시험한다.** 배터리는 Jetson 밑에, 전원 모듈과 PWM 보드는 팬보다 앞쪽에 있다. 세 덕트는 흡기와 배기를 분리하고 뜨거운 공기가 머리나 배터리 쪽으로 퍼지는 것을 줄이기 위한 시제품이다. 공기 방향은 P3766의 팬과 방열핀 형상에서 추정했다. 실기에서 풍향을 먼저 확인한다.

![반투명 흡배기 덕트 안의 팬과 방열판](view/airflow.png)

## 출력과 조립

| B′ 외장 | 등판 교체 | 흡기 | 왼쪽 배기 | 오른쪽 배기 |
|---|---|---|---|---|
| 4색 인쇄 외장 | [04 등판](print/04-back-vented.3mf) | [흡기](print/intake.3mf) | [−X](print/left.3mf) | [+X](print/right.3mf) |
| 양모용 라이너 | [04 등판](felt/04-back-vented.3mf) | [흡기](felt/intake.3mf) | [−X](felt/left.3mf) | [+X](felt/right.3mf) |

1. [기본 외장](../shell/README.ko.md)에서 같은 방식의 04-back 한 장을 위의 등판으로 교체한다. 03 가슴은 유지한다. 각 덕트를 100% 크기로 불러오고, 내부에서 지지재를 꺼낼 수 있는지 슬라이서에서 확인한다. 펠트와 접착제가 슬롯을 덮지 않도록 가장자리를 마감한다.
2. 몸통 좌표의 [STL](assembled/)에서 **A-가 없는 덕트는 B′용**이다. A는 이름에 A-가 든 3개를 사용한다. 등판은 공통이다. 기존 B의 상부 배터리는 흡기 경로를 막아 이 세트에 맞지 않는다.
3. Jetson과 케이블을 먼저 맞춘 뒤 좌우 배기구를 방열핀 끝에 맞추고 등판 쪽에 흡기 덕트를 놓는다. 팬 상면에서 1.2 mm, 핀 측면에서 1.0 mm 떨어지도록 설계했다. PCB나 팬에 하중을 걸지 않는다. 탈착식 외장 고정구와 외곽 밀봉재는 실측 후 설계할 항목이다. 현재 덕트에 고정 나사와 패킹은 없다. 덕트를 고정하기 전에는 팬을 돌리지 않는다. 정비 시 전원을 분리하고 등판과 덕트를 먼저 제거한다.
4. 보드 종류와 팬 로트가 다르면 [좌표표](oem/measurements.json)를 실물에 대조한다. B′의 원형 흡입구 중심은 (−2, 33.01, 88.266) mm, 개구 지름은 37 mm다. 흡기 덕트 벽은 1.60 mm, 배기 벽은 1.35 mm를 기준으로 만들었다.

## 개구와 여유

| 위치 | 형상 | 해석 |
|---|---|---|
| 등 흡기 | 4.4 × 23 mm 장공 9개 | 투영 개구 합 약 874 mm². 팬의 외경 원 면적은 1,075 mm²이며 허브와 날개가 일부를 차지한다. |
| 측면 배기 | 한쪽에 3.8 × 19.8 mm 장공 6개 | 한쪽 투영 합 약 433 mm². 방열판 한쪽 8개 통로의 CAD 개구 합은 약 361 mm²다. |
| 조립 여유 | [840건 검사](clearance.csv) | A와 B′, 두 외장에 대해 중립 자세의 덕트·기구·외장·슬롯을 대조했다. 교차 0건이며 외장과의 최소 거리는 0.326 mm다. 출력 오차로 접촉할 수 있다. |
| 보드 여유 | [12개 조합](oem-checks.csv) | NVIDIA의 1,393개 고체별 메시 경계 상자를 각 면에서 0.05 mm 확장해 검사했다. 가장 가까운 부품은 방열체 269번이며 흡기 1.15 mm, 배기 0.95 mm가 남는다. |

통풍구 면적만으로 풍량을 계산할 수 없다. 굽힘, 누설, 외피 두께, 필터와 먼지에 따른 손실을 포함하지 않았다. 제조사 형상에는 보조 면으로 표시된 선재도 있다. 전선·커넥터의 실제 인출과 고정구는 별도 검증이 필요하다. 내부 장착용 STEP에서는 Jetson을 하나의 외곽 상자로 두었다. 방열핀 사이 빈 곳까지 채우는 그 상자는 덕트 판정에서 제외하고, 위의 부품별 형상을 사용했다.

## 실물 확인 순서

- 순정 팬과 온도 보호 기능을 유지한다. 실물의 흡배기 방향과 배기 재흡입을 비접촉 풍속계로 먼저 확인한다. 방향이 다르면 덕트 입출구를 다시 검토한다.
- 같은 실온, 전력 모드와 부하에서 개방 키트, 몸통만, 덕트 장착, 최종 양모 마감 순서로 비교한다. 각 조건에서 유휴·카메라 추론·인사 반복 중 온도 안정 여부, 팬 회전수, 클록 저하, 양쪽 배기 풍속과 배터리 표면 온도를 기록한다. 전원 전환과 충전 병행은 전류 보호를 검증한 뒤 별도 시험한다.
- [NVIDIA 열 관리 문서](https://docs.nvidia.com/jetson/archives/r36.4/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html)의 장치별 설정과 실제 JetPack 버전을 대조한다. 팬 이상, 보호 동작, 지속적인 온도 상승 시 시험을 중단하고 유로와 접촉 상태를 확인한다. 열 해석과 실측은 아직 진행하지 않았다.

## 실제 보드로 다시 만드는 방법

공개 [Blender 조립체](../economy/Maltese-E1.blend)에는 보드·방열판·팬의 단순 형상이 들어 있다. NVIDIA 원본과 변환 메시는 로컬에서만 사용한다. [공식 STEP ZIP](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_3d_step_model.zip)을 내려받아 압축을 풀고 [CAD 환경](../design/README.ko.md)을 활성화한다. 아래 명령은 engineering/v5 기준이다.

```sh
STEP="$HOME/Downloads/P3766-P3768SKU4-P3767ENVELOPE.stp"
WORK="$(mktemp -d)"
python -B thermal/oem/build_cache.py "$STEP" "$WORK/p3766.npz" --report "$WORK/measurements.json"
python -B thermal/ducts.py
python -B thermal/oem_check.py "$WORK/p3766.npz"
python -B design/studio.py --economy --oem "$WORK/p3766.npz" --output "$HOME/Maltese-E1-Orin.blend" --render
python -B thermal/view/airflow.py "$WORK/p3766.npz"
```

Blender 4.3에서 BP 장면을 열어 **Board**로 실제 기판과 팬을, **Cooling**으로 덕트 세 개의 위치를, **Cut**으로 몸통 내부를 본다. **Inside**는 덕트를 숨긴다. **Print**와 **Liner**에서 각 외장과 덕트를 확인한다. 팬의 풍량이나 회전 속도를 시뮬레이션하는 파일은 아니다.


## 기계 CAD용 실제 보드 조립본

[STEP 생성기](board_step.py)는 E1-B′의 내부 기구 56개, 인쇄 외장용 덕트 3개, P3766 키트 1,393개 고체를 한 파일에 넣는다. 공개 E1-BP.step의 보드 외곽 상자를 제거하고 NVIDIA의 STEP을 원래 곡면 그대로 배치한다. 덕트만 출력용 삼각형을 이어 붙인 고체다. 색상과 편집 이력은 원본과 다를 수 있다. 얼굴과 몸통 외피는 [Blender 절개](../economy/oem-cut-BP.png)나 [조립 좌표 메시](assembled/)에서 대조한다.

CAD 환경에서 위의 STEP 변수와 함께 다음을 실행한다. 출력은 기존에 없는 파일을 지정한다. 생성기는 파일을 다시 열어 기구와 덕트 각각의 고체 유효성·체적, 키트의 고체 수와 위치를 검사한다. 재검증한 조립본은 총 1,452개 고체다. 보드 외곽은 (−51.50, −27.8769, 53.50)~(51.50, 63.00, 88.266) mm로 B′ 장착 공간에 일치했다. 제조사 내부 전자소자 사이의 간섭은 이 절차에서 다시 판정하지 않았다.

```sh
python -B thermal/board_step.py "$STEP" "$HOME/Maltese-E1-BP-Orin.step"
```
