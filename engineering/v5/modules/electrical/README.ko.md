# H1 · C1 · T1 교체형 모듈의 전기 인터페이스

[부품 간 접속표](connections.csv) · [축 주소표](axes.csv) · [오접속 검사기](check.py) · [전원 설계와 배치 초안](../../power/README.ko.md)

**머리에는 12 V 서보와 별도 USB 카메라, 몸통과 꼬리에는 5 V 서보가 있다.** 서보 케이블은 양쪽 모두 같은 3핀이다. 12 V를 꼬리로 보낼 수 없도록 모듈 경계에 서로 맞물리지 않는 커넥터를 둔다. 전기적으로 분리한 뒤 모듈을 바꾸는 설계다. 현재 PCB는 배치 초안이며 실물 하네스와 보호 회로는 미검증이다.

| 모듈 | 분리면 중심 mm | 전원과 신호 | 교체할 때 남기는 부분 |
|---|---|---|---|
| H1 머리 카트리지 | (0, −62, 164) | H12 키로 J3의 차단 가능한 12 V, SYS_GND, DXL_H 데이터 1선. CAM은 Jetson USB 호스트 1에서 전원과 영상을 함께 전달 | 2XC430-W250-T 두 축과 Arducam B0520 카메라는 H1에 붙는다. 좌우 회전축은 C1에 남긴다. |
| C1 몸통 | 두 분리면의 고정측 | RRC2054, PMM20-NC, 분배 보드(PDB), Jetson P3766과 XL330-M288-T 좌우 회전축. Y5는 내부 전용 | 전원·보호 회로와 두 반이중 통신 채널을 유지한다. J4에서 Y와 T로 분기한다. |
| T1 꼬리 | (2, 68, 68) | T5 키로 J4.T의 차단 가능한 5 V, SYS_GND, DXL_L 데이터 1선 | XL330-M288-T와 링크를 함께 옮긴다. T1을 떼어도 Y5의 전력과 신호 경로가 유지돼야 한다. |

분리면 중심은 기구 기준이다. 커넥터가 놓일 실제 좌표는 케이블 굽힘, 잠금 해제 공간, 축 운동 범위를 확인한 뒤 정한다. H12·T5·Y5·CAM은 용도 식별자다. 커넥터 품번과 모듈 경계의 핀 번호는 미정이다. 금형 키와 극성 가이드, 케이블 당김 방지, 전원 공급측의 접점 보호를 검토한다.

## 전력과 신호

- **서보** 제조사 커넥터 JST EHR-03 쪽은 1번 GND, 2번 VDD, 3번 DATA다. [2XC430](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#connector-information)과 [XL330](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#connector-information)의 핀 방향 그림을 보고 양 끝을 대조한다. 같은 3핀을 외부 교체면에 그대로 노출하지 않는다.
- **접지** 두 서보 그룹은 각각 PDB로 되돌아가는 전류 귀환선을 두고 송수신기와 SYS_GND를 공유한다. 프레임·쉴드·USB 귀환선을 모터 전류의 귀환 경로로 쓰지 않는다. 팩 음극에는 PMM 지정 하네스만 사용한다. 12 V, 5 V, USB VBUS를 서로 잇지 않는다.
- **데이터** DXL_H는 5 V 논리, DXL_L은 3.3 V 논리다. 양쪽 모두 별도 반이중 TTL 송수신기를 쓴다. 유일한 버스 제어기는 PDB의 MCU로 가정한다. Jetson의 두 번째 USB 호스트와 MCU는 USB CDC로 연결하고, MCU 전원은 서보 차단 전단의 보조 분기에서 자체 조정한다. USB VBUS는 감지만 하고 역급전을 방지한다. MCU나 Jetson GPIO에 12 V를 인가하지 않는다. 차단 시 데이터 핀을 고임피던스로 둔다.
- **카메라** [B0520](https://cdn.arducam.com/downloads/datasheet/B0520_IMX291_USB_Camera_Datasheet.pdf)의 USB 2.0 UVC 완제품 케이블을 [P3766 USB Type-A 호스트](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html#usb-ports)에 연결한다. 5 V ±5%, 최대 1.1 W는 Jetson 입력 예산에 한 번만 포함한다. 케이블을 잘라 서보 하네스와 합치지 않는다. 목이 좌우로 돌아도 커넥터에 힘이 걸리지 않도록 여유를 둔다.
- **몸통 전원** [RRC2054](https://www.rrc-ps.com/en/battery-packs/standard-battery-packs/products/RRC2054)와 외부 19 V는 [RRC-PMM20-NC](https://www.rrc-ps.com/en/power-management/battery-chargers/products/RRC-PMM20)에서 전환한다. J1은 PMM 출력, J2는 보호된 Jetson 잭 분기다. 팩·PMM의 SMBus와 상태 신호는 M1에서 검토하며 하네스, 핀맵, 풀업 전압은 공급사 확인 전이다. 네 축 동시 스톨은 공칭 14.4 V에서 약 5.49 A로 팩 한도 5 A를 초과한다. [예산 계산기](../../power/budget.py)로 재검토하고 독립 전류 제한과 하드웨어 서보 차단을 우선 시험한다.

## 축 주소를 확인하는 법

| 역할 | 논리 번호 | 버스 | 모델 번호 | 실제 주소 기준 |
|---|---:|---|---:|---|
| 고개 끄덕임 pitch | 2 | DXL_H | 1160 | 예시 1 |
| 고개 기울임 roll | 3 | DXL_H | 1160 | 예시 2 |
| 좌우 회전 yaw | 4 | DXL_L | 1200 | 지정 4 |
| 꼬리 tail | 6 | DXL_L | 1200 | 지정 6 |

[2XC의 제조사 초기 주소](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#control-table-of-eeprom-area)는 1과 2다. 장착 방향에 따른 역할은 현물에서 확인한다. 토크를 끄고 안전하게 지지한 무부하 축을 각각 소량 돌려 현재 위치가 변하는 주소를 확인한다. 반대라면 `axes.csv` 사본에서 pitch·roll의 `dxl_id`만 맞바꾼다. 제어 주소는 버스와 실제 ID의 쌍으로 선택한다.

[XL330의 초기 주소](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#control-table-of-eeprom-area)는 각각 1이다. 처음에는 한 개씩 독립 지그에서 설정하고 재확인한 뒤 무전원 상태에서 합친다. 두 버스의 프로젝트 설정은 DYNAMIXEL Protocol 2.0, 57,600 bps, 8N1이다. 보조 ID는 비활성으로 유지한다. 검사기는 실물 주소를 읽거나 쓰지 않는다.

## 교체 및 다른 기구에 재사용

1. 움직이는 부위를 지지한다. 토크를 해제하고 Jetson을 정상 종료한다. 어댑터와 배터리 공급, 외부 USB 등 역급전 경로를 모두 격리하고 작업 지점의 무전압을 확인한다. 어댑터만 빼면 PMM이 배터리로 전환한다. [ROBOTIS의 전원 주의사항](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#specifications)에 따라 통전 중에는 서보 케이블을 꽂거나 빼지 않는다.
2. 무전원에서 모듈을 떼고 새 기구의 고정 위치, 키, 극성, GND 연속성, 전원 간 단락과 DATA 혼선을 확인한다. 다른 기구에서는 C1의 해당 포트와 같은 기능을 제공하는 변환 하네스를 설계한다. 전압, 신호 레벨, 전류 보호가 다른 장치는 별도 회로 설계가 필요하다.
3. 모듈을 분리한 시험 지그에 부하와 계측기를 먼저 연결한다. 전류를 제한하고 차단 동작을 확인한다. 각 출력의 부하 변동·전원 전환 시 최저와 최고 전압을 기록한다. 서보의 12 V ±5%, 5 V ±5%는 이 프로젝트의 선별 기준이다. 카메라 4.75~5.25 V와 [Jetson 잭 9~20 V](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_carrier_board_specification_sp.pdf#page=7)도 확인한다. 여유가 부족하면 연결을 중단한다.
4. 다시 모든 공급을 격리하고 무전압을 확인한 뒤 키와 잠금 상태를 확인하며 연결한다. 링크를 분리해 무부하로 지지하고 안전 영역을 비운다. 각 장치를 독립적으로 확인한다. 기동 토크와 목표 갱신 시 자동 토크 활성화가 꺼져 있는지 확인하고 모델·주소·보조 ID·통신 속도를 읽는다. 예기치 않은 응답이나 누락이 있으면 중단한다. 카메라 연결이 끊어지지 않는지도 확인한다.
5. 다시 무전원에서 링크를 조립한다. 견종별 머리 질량·무게중심, 꼬리 관성, 케이블 장력, 피벗 가동 범위와 렌즈 가림을 새로 검토한다. 중립과 기계 한계, 전류 제한을 갱신한 뒤 보호된 환경에서 한 축씩 저속 시험한다. 기구·전원·온도 기록을 교체한 모듈의 일련번호와 연결해 보관한다.

## 오접속 검사기

이 폴더에서 Python 3 표준 라이브러리만 사용한다. 첫 명령은 접속표와 주소표의 설계 일치만 확인한다. 실물 점검 기록은 매번 새 파일명으로 만든다.

```sh
python3 -B check.py
python3 -B check.py --template > swap-001.csv
# 현장에서 순서대로 value 열을 채운 뒤 실행
python3 -B check.py --record swap-001.csv
python3 -B -m unittest -v
```

- 수치 행에는 단위 없이 전압, 모델 번호, 실제 주소를 적는다. 나머지 행은 해당 검사를 실제로 마친 경우에만 `OK`를 적는다. 빈칸, 순서 변경, 중복, 허용 범위 이탈은 실패한다. 기록을 바탕으로 판단하므로 실제 배선이나 측정 정확도는 별도 확인한다.
- 한 부품만 옮길 때는 생성과 검사 명령 모두에 `--module H1`, `--module C1`, `--module T1` 중 하나를 더한다. C1 단독 검토에는 머리와 꼬리 단자의 부하 시험도 포함된다.
- 접속표나 주소표 사본을 비교하려면 `--ports 경로` 또는 `--axes 경로`를 추가한다. 단품용 사본에는 해당 행만 둔다. H1은 head·eye와 pitch·roll, T1은 tail, C1은 나머지와 yaw다. 다른 기구의 커넥터 표기는 대응하는 C1 기능명으로 대조한다.
- [테스트](test_check.py)는 가상 기록으로 오접속, 핀 반전, 접지 누락, ID 충돌, 축 반전, 모델 불일치, 전압 초과와 순서 오류를 검사한다. 통전, 구동 명령, 제작 승인 기능은 없다.
