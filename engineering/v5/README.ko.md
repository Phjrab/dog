# 말티즈 V5 · MG92B 구동 E1과 다이나믹셀 구동 M1

**[R4 대시보드](software/README.ko.md)** · [조립과 시험 순서](R3.ko.md) · [펠트 없는 4색 외장](universal/R2-Maltese-4color.zip) · [세 모듈의 교체형 하우징](universal/README.ko.md) · [부품 구매표](purchase/README.ko.md) · [로컬 대화와 사진 3D](software/LOCAL.ko.md)

**현재 시제품은 [E1-B′ R2](revision/README.ko.md)다.** [3D 동작 화면](software/static/r2.html) · [R2 조립 STEP](revision/E1-BP-R2.step) · [R2 Blender](revision/E1-BP-R2.blend) · [모터 시뮬레이터와 연결 절차](software/drive/README.ko.md) · [Pico 핀맵](software/firmware/README.ko.md)

R2에는 서보 고정구, 실제 치형, 꼬리 4절 링크와 가드 클립이 들어간다. 7초 외관 영상과 실기용 553프레임 인사는 서로 다른 궤적이다. 실물 구동 전 하중 지지와 차단 회로를 검증한다.

## 이전 E1과 M1

[검토 페이지](review.html) · [편집 가능한 Blender 조립체](outputs/Maltese-V5.blend) · [머리와 꼬리 7초 영상](outputs/greeting.mp4) · [관절별 재생 화면](motion/inspect.html) · [부품별 STEP](modules/README.ko.md)

[E1-B′](economy/README.ko.md)는 R2의 바탕이 된 배치다. B의 전원부와 배터리만 맞바꾸면 펠트 라이너와 372.72 mm³ 겹친다. Jetson 받침을 7 mm 높여 RRC2054를 하부에 놓고 전원 모듈과 PWM·분배 PCB를 위쪽 앞으로 옮겼다. 제어기는 5 V 계통 MG92B 네 개를 사용하고 서보 가격 합은 107,800원이다. 기어와 전류 보호 회로는 제작 전 검증이 남아 있다.

[**E1-B′ STEP**](economy/cad/E1-BP.step) · [E1 Blender](economy/Maltese-E1.blend) · [구동 방식 비교](economy/view/compare.png) · [배터리 단면](layout/comparison.png) · [Jetson 설치 및 냉각 3MF](thermal/README.ko.md) · [B0520 교체형 얼굴](optics/README.ko.md) · [E1 전원·PWM](economy/electrical/README.ko.md)

![Jetson Orin Nano 팬과 덕트 세 개](thermal/view/airflow.png)

E1의 Blender에는 A와 BP가 있다. 기본 BP가 B′다. Board에서 기판, Cooling에서 통풍 경로, Cut에서 절개를 확인한다. 제조사 원본이 들어간 조립체는 [로컬 생성](thermal/README.ko.md)하며 저장소의 Blender는 단순화한 보드다. [상세 조립 렌더](economy/oem-cut-BP.png)는 제조사 모델을 적용한 모습이다.

## 기존 M1의 두 설계

**M1의 A와 B 중에는 A가 더 작다.** V3 말티즈의 얼굴과 앉은 자세를 기준으로 삼아 목 중심 (0, −62, 189)과 꼬리 중심 (52, 124, 58)을 유지했다. A의 배터리 중심 높이는 41.5 mm로 B보다 65 mm 낮다. 탈착용 부품을 적용한 구조물의 CAD 체적은 A가 B보다 13.0% 작고, 펠트 라이너와 전자부품 사이에도 더 넓은 공간이 남는다. 실제 무게중심은 아직 측정하지 않았다.

압축을 풀고 **review.html**을 브라우저에서 열면 서버 없이 영상과 도면을 볼 수 있다. M1 Blender 4.3 파일에서는 위쪽 Scene에서 A와 B를 바꾸고 View Layer에서 **Cut**(내부가 보이는 절개), **Inside**(부품과 결합구), **Print**(4색 외피), **Liner**(양모를 붙이기 전 라이너)를 선택한다. 스페이스바로 7초 동작을 재생한다. 절개는 관찰용으로 얼굴과 몸통 한쪽을 가린 것이다. 실제 출력에는 [외장 3MF 5장](shell/README.ko.md)을 쓴다.

![탈착하는 머리, 몸통과 꼬리](modules/view/exploded.png)

## M1 몸통 비교

| 구분 | A · 양쪽 지지대 | B · 중앙 지지대 |
|---|---:|---:|
| 절개 렌더 | [![A 하부 배터리](outputs/cut-A.png)](outputs/cut-A.png) | [![B 상부 배터리](outputs/cut-B.png)](outputs/cut-B.png) |
| 내부 배치 | 배터리 아래, 전원부 위 | 배터리 위, 전원부 아래 |
| 고정체 X × Y × Z | 111 × 168 × 132 mm | 113 × 168 × 136 mm |
| 구조물 전체 범위¹ | 111 × 182 × 209 mm | 113 × 182 × 213 mm |
| 구조물 재료 체적¹ | 95.42 cm³ | 109.64 cm³ |
| 보드 최상면과 위쪽 받침 높이 차 | 11.73 mm | 10.73 mm |
| 중립 STEP 검사 | 45개, 990쌍 중 겹침 0건 | 44개, 946쌍 중 겹침 0건 |
| 인쇄형 외장과 내부 부품의 최소 거리² | 0.693 mm, 카메라와 머리 | 0.693 mm, 카메라와 머리 |
| 라이너와 내부 부품의 최소 거리² | 0.661 mm, 카메라와 머리 | 0.661 mm, 카메라와 머리 |
| 조립 모델 | [STEP](modules/cad/M1-A.step) · [GLB](modules/cad/M1-A.glb) | [STEP](modules/cad/M1-B.step) · [GLB](modules/cad/M1-B.glb) |

¹ 고정체는 배선과 움직이는 부품을 뺀 조립 범위다. 구조물은 [부품표](modules/items.csv)의 frame 항목 전체로 포크와 머리 가로대, 받침을 포함한다. 외피·소켓·몸통 패드·전자부품은 제외했다. 두 설계안을 같은 기준으로 비교했으며 전역 최솟값을 증명한 것은 아니다.

² B0520을 장착한 기본 머리·몸통·꼬리 각 외피와 내부 기구 사이의 표본 최솟값이다. 핀과 체결면, 외장 결합구는 별도다. [맞춤 검사](shell/mount-motion.csv)에서 머리 결합구는 0.30 mm, 꼬리 소켓은 0.195 mm까지 좁아졌다. 외피 사이의 인쇄형 최소 거리는 머리 3.48 mm, 꼬리 2.07 mm다. 눌리는 양모, 공차 누적, 휘는 케이블, 실제 기어·나사산, 동적 처짐은 아직 반영하지 않았다.

[중앙 단면](outputs/sections.png) · [목 지지대](outputs/sections-fork.png) · [분리면](outputs/sections-ports.png) · [꼬리 서보](outputs/sections-tail.png) · [펠트 라이너](outputs/sections-felt.png) · [몸통 패드](outputs/sections-pads.png)

## 다른 강아지에 옮기는 방법

[H1 머리](modules/cad/H1.step)는 전면 핀 두 개, [T1 꼬리](modules/cad/T1.step)는 뒤쪽 나사 네 개로 분리한다. Jetson, 배터리, 전원 회로, 좌우 회전 서보는 몸통에 두고 C1-A와 C1-B에 같은 머리와 꼬리를 조립한다. H1과 T1의 모든 대응 고체를 비교해 A/B 간 대칭 차집합 체적이 각각 0.0001 mm³ 미만임을 확인했다. 기준점과 빠지는 방향은 [모듈 명세](modules/platform.json)에 있다.

**견종이 바뀔 때 먼저 바꾸는 부품은 외피와 접촉면이다.** 폭 104% 가상 형상에서 원래 몸통 앞 패드를 그대로 넣으면 최대 51.32 mm³가 겹쳤다. 공통 부위를 고정하고 외장 접촉면만 바꾸면 겹침이 사라졌다. 실제 두 번째 견종에 대한 검증은 남아 있다. [외장별 어댑터 재생성](modules/adapters/README.ko.md) · [분리·인출 순서](modules/README.ko.md) · [전기 인터페이스와 교환 검사](modules/electrical/README.ko.md)

![폭 확장과 맞춤 재생성 전후](modules/adapters/results/comparison.png)

## M1 서보와 Jetson

[조회 기록](design/servos.csv)은 2026년 12월 26일 20시 14분 한국 시간 기준이다. 디바이스마트의 재고 필터 검색 결과와 각 상품 페이지의 구매 버튼, 판매가와 발송 안내를 대조했다. 수량은 조회 당시 표시값이며 해외 발주가 포함된다. 재고 예약이나 구매는 하지 않았다.

| 기능 | 디바이스마트 상품 | 표시 수량 / 발송 | VAT 포함 |
|---|---|---:|---:|
| H1 끄덕임과 기울임 | [2XC430-W250-T](https://www.devicemart.co.kr/goods/view?no=13201612) | 90 / 3~4일 | 266,200원 |
| C1 목 좌우 | [XL330-M288-T No.4](https://www.devicemart.co.kr/goods/view?no=16060016) | 100 / 해외 2주 | 78,430원 |
| T1 꼬리 | [XL330-M288-T No.6](https://www.devicemart.co.kr/goods/view?no=16060018) | 100 / 해외 2주 | 78,430원 |
| 3개 모듈, 구동 4축 | 운임·체결구·어댑터 별도 | | **423,060원** |

[ROBOTIS 2XC430](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#drawings)은 12 V, 공칭 36 × 46.5 × 36 mm다. 제조사 STEP의 혼과 아이들러까지 재면 40.9 × 46.5 × 40.9 mm다. 두 축 사이 24 mm를 유지하고 아랫축을 목 피벗에 맞췄다. [XL330-M288](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#drawings)은 5 V, 본체 20 × 34 × 26 mm, 돌출부를 포함한 깊이는 29 mm다. No.4와 No.6은 Reachy Mini용 부속 암이 딸린 상품이다. CAD에는 전용 암을 제거하고 표준 혼을 쓰는 조건을 반영했다. 구매 전 혼·아이들러의 동봉 여부, 실제 축 끝단과 체결 길이를 판매처에 확인한다.

[NVIDIA Orin Nano 개발 키트 STEP](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_3d_step_model.zip)에서 P3766 조립품 1,393개 고체의 외곽을 재고 방열판, 커넥터와 하부 보호판까지 103 × 90.8769 × 34.766 mm 공간을 확보했다. [측정값과 원본 해시](design/vendor-check.json)에서 확인할 수 있다. 트레이는 92 × 58 mm 홀 배열을 사용했다. 실제 키트 리비전, 하부 가드 분리와 스페이서, DC 엘보, USB 케이블의 굽힘 여유를 실물로 대조한다. 제조사 원본 CAD는 배포물에 넣지 않았다.

## M1 전원과 공통 교감 기능

- [배터리·외부 전원 설계](power/README.ko.md)는 RRC2054 스마트 팩, 외부 19 V 전원, PMM20-NC 자동 전환과 충전, 보호된 Jetson 분기, 12 V·5 V 서보 분리 구성이다. [전력 예산](power/budget.csv)에서 교감 운전은 약 1시간 10분으로 계산됐다. **네 축 동시 스톨 시 14.4 V에서 5.49 A, 12 V에서 6.59 A로 팩의 최대 5 A를 넘는다.** 독립 전류 제한·서보 차단과 전환 시험 전에는 통전하지 않는다. [PCB 배치 DXF](power/pdb-zones.dxf)는 72 × 36 mm 기구 초안이다. 회로도·실장·배선·Gerber는 미완료다.
- [휴대폰과 PC 관리 화면](software/README.ko.md)은 Jetson의 로컬 서버에 사진과 메모를 보관한다. BLE 태그나 휴대폰 자동화의 귀가 신호에 맞춰 저장한 추억을 검색하고 화면에서 인사한다. 브라우저가 지원하면 문구를 읽는다. 가정망 접속은 신뢰하는 TLS 인증서와 기기 연결 번호가 필요하다. R2의 Jetson 모터 서비스와 Pico 펌웨어는 가상 직렬 포트에서 연동했다. 실물 배포와 부하 시험이 남아 있다.
- [양모형 영상](outputs/greeting.mp4)과 [4색 인쇄형의 움직이는 GLB](shell/printed-greeting.glb)는 같은 169개 자세 키를 쓴다. 24 fps로 168프레임을 재생하고 마지막 키는 루프를 닫는다. [각도 검토 화면](motion/inspect.html)에서 멈춤·한 프레임 이동과 속도 변경을 할 수 있다.

## 기존 M1 시제품 진행 순서

1. [목·꼬리 구조물](modules/cad/)과 [결합구](shell/mount-parts.zip), [네 받침](shell/pad-parts.zip)부터 무전원 시편으로 맞춘다. 뒤 패드는 탈착식으로 둔다. 결합부의 이탈 방지와 인서트 높이, 실제 보드의 장착·인출을 확인한다.
2. 저울로 머리와 꼬리의 질량·무게중심을 재고 [토크 검토](design/README.ko.md)를 갱신한다. 기어 치형과 꼬리 동력전달, 스토퍼, 끼임 방지, [팬 흡배기](thermal/README.ko.md)와 배선 여유를 검증한다.
3. [출력 가이드](shell/README.ko.md)에 따라 4색 외장과 펠트용 라이너 중 하나를 출력한다. 시험 조립 후부터 양모를 마감하고 가동부 틈을 다시 확인한다.
4. 보호 회로와 전환·발열 시험을 거쳐 제한된 부하에서 한 축씩 검증한다. BLE 태그 감지와 가정망 접속을 실제 장치로 확인한 후 귀가 이벤트를 구동계에 연결한다.

[설계 코드와 검사 재현](design/README.ko.md) · [A/B 결과 JSON](modules/comparison.json) · [STEP 검사 1,936쌍](modules/step-checks.csv) · [가동 범위의 부품별 최솟값](modules/combined-pairs.csv) · [인출 검사](modules/release.csv)
