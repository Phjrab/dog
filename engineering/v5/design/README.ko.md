# 기구 검사와 재생성

[상위 설계](../README.ko.md) · [현재 모듈 사양](../modules/platform.json) · [형상 코드](interfaces.py) · [판정 결과](../modules/comparison.json)

## 데이터의 범위

- [E1 저가 구동계](../economy/README.ko.md), [B′ 배터리 배치](../layout/README.ko.md), [덕트 및 실제 Jetson](../thermal/README.ko.md), [B0520 광각 창](../optics/README.ko.md)은 별도 절차로 생성한다.
- M1 기준 CAD는 [modules/cad](../modules/cad/)의 **M1-A와 M1-B**다. [frame.py](frame.py)는 배치 검토 원형이다. [interfaces.py](interfaces.py)에서 A와 B의 트레이를 교환형으로 바꾸고 원래 포크와 꼬리 고정구를 교체한다. 공통 H1 9개, C1-A 28개 또는 C1-B 27개, 공통 T1 8개로 이뤄진다. 각 수량에는 장착 공간과 나사·인서트 대체 형상이 포함된다.
- outputs의 assembly-A/B, frame-A/B, parts-A/B, summary.json은 모듈 분리 **이전**의 비교·회귀 자료다. 새 M1과 섞지 않는다. [절개 렌더](../outputs/cut-A.png), [단면](../outputs/sections.png), [동작 Blender](../outputs/Maltese-V5.blend), [하중표](../outputs/torque.csv)는 M1을 사용한다.
- [외관 기준](../outputs/reference/manifest.json)은 [저장소 V3](https://github.com/Phjrab/dog/tree/a4b11bc815dd106021bd56a42f842aac3dbc1686)의 머리·귀·얼굴·다리·꼬리다. 기준의 둥근 모양을 유지하면서 결합구, 냉각구, 렌즈와 목 가동부를 열었다. V4 목 중심은 유지했고 베어링·스토퍼 및 베이스 체결 형상은 V5용으로 다시 검토한다.
- [vendor.py](vendor.py)는 제조사 CAD를 로컬에서 읽고 해시, 경계 상자와 기준 홀을 [JSON](vendor-check.json)으로 남긴다. NVIDIA 원본의 X−46, Y−26.5+cy, Z+4.9+bz를 적용하고, cy와 bz는 A가 15.5와 59, B가 17.5와 46.5다. 하부 가드가 실제 나사 경로를 막는지 확인해야 한다. [제조사 2XC430 자료](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#drawings) · [XL330 자료](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#drawings) · [Jetson 원본](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_3d_step_model.zip).

## 검사 방법과 해석

1. [기구 STEP 생성](module_cad.py)은 원통, 구멍, 상자, 둥근 사각형을 Open CASCADE 입체로 만들고 각각 유효한 단일 고체인지 확인한다. 전체·단품 STEP을 다시 열어 개수와 체적을 대조한 뒤 중립 자세에서 모든 쌍의 공통 체적을 확인했다. 교차 체적 판정 기준은 0.0001 mm³다. [1,936개 부품 쌍](../modules/step-checks.csv)에 양의 겹침이 없었다. 맞물리는 평면의 거리 0은 정상적인 지지 접촉일 수 있다.
2. [검사 자세](validate.py)는 ZXY 목 회전 13 × 7 × 9 = 819개, 꼬리 37개, 별도 인사 169키다. 각각을 삼각형 메시로 확인했다. 머리와 꼬리를 독립적으로 훑고 동시에 움직이는 경우는 인사 키로 확인한다. 모든 각도의 연속 조합을 보장하지 않는다. 같은 상대 자세는 계산을 재사용하고, 경계 상자에서 충분히 멀면 정밀 계산을 건너뛴다. 기구 간격 검색은 4 mm까지다.
3. 각 원형 부품의 동일성은 이름과 두 방향의 차집합 체적, 관절 그룹으로 확인한다. M1에서 추가·변경한 19개 부품은 각 안에서 [다시 검사](module_checks.py)한다. [보고 코드](report.py)가 기존 부품에 대한 [검사표](../outputs/pairs.csv)와 [M1 검사표](../modules/module-pairs.csv)를 합치고 예상 쌍 목록에 빠진 곳과 중복이 없는지 확인한다. [최종표](../modules/combined-pairs.csv)에서 internal은 내부 쌍, print와 felt는 세 외장에 대한 거리다. 어댑터는 [마운트](../shell/mount-motion.csv)와 [몸통 받침](../shell/pad-checks.csv) 및 M1 변경 부품 표에서 따로 다룬다.
4. [분리 시험](release.py)은 외장과 케이블을 걷어낸 뒤 순서대로 핀, 머리, 꼬리 나사, T1, 몸통 받침 나사, 받침, Jetson을 뺀다. 입체가 남아 있는 부품과 부딪히는지 검사한다. 끝까지 미는 조작의 3차원 공구 손잡이나 배선은 제외했다. [최종 결과](../modules/release.csv)에서 보드의 마지막 단계는 180 mm 인출 전 구간의 합집합으로 검사했다.
5. 전원 보드와 PMM은 각각 72 × 36 × 16 mm와 87 × 22.4 × 16 mm의 배치 공간이다. 커넥터 실측 후 경계부터 수정한다. 각도 그리드, 시접, 공차가 달라지면 재검사한다. 단면은 해당 평면을 지나는 재료만 칠한다. 표시상 떨어져 보이는 지지부는 [공통 모듈 분해도](../modules/view/exploded.png)와 함께 본다.

## 하중과 동작

[하중 계산기](loads.py)는 가동부의 균일밀도 메시에서 질량중심과 관성텐서를 구한다. 계측 전 가정으로 인쇄재 1.20 g/cm³, 카메라 12 g, 2XC430 102 g, 머리 부속 15 g, 포크 부속 8 g, 핀 각 1.2 g을 적용했다. 양모 마감은 머리에 20 g, 꼬리에 6 g을 추가했다. [인쇄형 질량표](../outputs/mass-print.csv) · [라이너형 질량표](../outputs/mass-felt.csv).

목의 중력 모멘트는 검사 각도의 최댓값을 썼다. 공통 피벗에 대한 질량중심의 가속도와 각운동량 변화율은 24 fps 인사 자세에서 유한차분으로 계산했다. 각 축에 투영해 얻은 동적 모멘트와 중력 모멘트의 최대 절댓값을 더하고 마찰 여유 0.01 N·m를 적용했다. 그 합을 두 배로 잡고 전달 효율 가정으로 나눴다. 전동기 회전자, 탄성체의 반동, 실제 스토퍼 부하와 전류 제한은 아직 반영하지 않았다.

| 축 | 가정 효율 | 두 외장 중 큰 설계 토크 N·m | 비교 목표 N·m | 영상의 최고 속도 °/s |
|---|---:|---:|---:|---:|
| 좌우 | 85% | 0.03239 | 0.104 | 69.16 |
| 끄덕임 | 90% | 0.14882 | 0.360 | 79.34 |
| 기울임 | 75% | 0.07865 | 0.360 | 35.92 |
| 꼬리 | 65% | 0.03234 | 0.104 | 137.77 |

비교 목표는 XL330의 5 V 스톨 0.52 N·m와 2XC430의 12 V 스톨 1.8 N·m에서 각 20%를 취한 임시 설계 기준이다. [ROBOTIS 2XC430의 토크 주의 사항](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#specifications)과 [XL330 사양](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#specifications)을 참조한다. **연속 허용 토크나 임의 견종의 허용 질량을 확정할 수 없다.** 새 머리와 꼬리는 중심 거리까지 바뀌므로 회전 저항·속도·정지 전류·온도와 각 축의 토크를 다시 계측한다.

## 재현 순서

macOS에서 Python 3.11과 Blender Python 4.3을 사용했다. V5 폴더를 현재 경로로 둔다. 제공된 외장·어댑터 메시와 동작 CSV가 있으면 원본 제조사 파일 없이 실행할 수 있다. 원래 V3 메시를 다시 추출할 때는 저장소 루트에서 원본 압축을 복원한 후 [외장 생성](../shell/README.ko.md)과 [영상 생성](../motion/README.ko.md) 절차를 따른다. 다른 OS에서는 한글을 지원하는 TTF 파일을 V5_KOREAN_FONT 환경 변수에 지정한다.

```sh
python3.11 -m venv .venv-cad
source .venv-cad/bin/activate
python -m pip install -r design/requirements.txt
python -B design/export.py
python -B design/validate.py
python -B design/module_cad.py
python -B design/module_checks.py
python -B design/release.py
python -B design/loads.py
python -B modules/adapters/regenerate.py
python -B modules/adapters/compare.py
python -B design/report.py
python -B design/sections.py
python -B design/studio.py --render
```

형상이나 축 기준을 바꿨다면 어댑터와 외장의 원본도 [생성 순서](../shell/README.ko.md)에 따라 다시 만들고 모듈 그림을 [다시 그린다](../modules/view/README.ko.md). Blender 렌더, lib3mf, 전원 PCB DXF 및 웹 대시보드는 각 폴더의 별도 실행 조건을 확인한다.
