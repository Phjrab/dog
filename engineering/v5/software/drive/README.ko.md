# Jetson에서 머리와 꼬리 제어하기

**첫 실행은 시뮬레이션이다.** 같은 궤적과 화면을 쓰면서 USB 장치를 열지 않는다. R2는 벤치 시험용이며, 서보의 전원과 혼을 연결한 상태에서 처음 시험하면 안 된다. 실제 Jetson과 Pico, 전류 차단기, 서보를 연결한 시험은 남아 있다.

[시선 맞춤과 쓰다듬기](../senses/README.ko.md) · [3D로 여섯 동작 보기](../static/r2.html) · [대시보드와 휴대폰 연결](../README.ko.md) · [Pico 핀과 차단 회로](../firmware/README.ko.md) · [Pico 내장 검토](../firmware/layout/README.ko.md) · [모든 동작의 각도와 예시 펄스](preview.csv) · [모바일 화면](mobile.png)

![기기 관리에서 동작을 선택하고 진행과 출력을 확인하는 화면](desktop.png)

[두 모델의 실시간 비교](../SYNC.ko.md) · [설치 없이 연습](../static/paired.html) · [비교 영상](../greeting-r6.mp4)

## 모터 없이 실행

Linux 또는 macOS, Python 3.10 이상에서 저장소 루트를 기준으로 실행한다. 별도 소프트웨어 묶음에서는 압축을 푼 폴더가 루트다. 하위 파일만 복사하면 인사 각도표와 동영상 경로가 끊긴다.

```sh
cd engineering/v5/software
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run-simulation.command
```

[기기 관리](http://127.0.0.1:8765/#devices)에 터미널의 일회용 연결 번호로 접속한다. 다른 컴퓨터에서 보려면 [가정망 설정](../README.ko.md)을 따른다. 실행을 끝낼 때는 Ctrl+C를 누른다. 같은 폴더의 두 번째 터미널에서 아래 명령으로도 확인할 수 있다.

```sh
.venv/bin/python motor.py check
.venv/bin/python motor.py status
.venv/bin/python motor.py play nod
.venv/bin/python motor.py stop
```

`check --csv 새파일.csv`는 새 파일에만 전체 시퀀스를 쓴다. 가동 중에는 다음 동작을 쌓아 두지 않는다. 정지는 비동기로 요청되므로 화면에서 차단 결과를 확인한다. **정지 버튼과 USB는 비상 정지 장치가 아니다.** 통신이 끊기면 독립적인 물리 차단기를 사용한다. 전원을 끊으면 머리가 떨어질 수 있으므로 먼저 기계적으로 지지한다.

## 조용한 시간

조용한 모드를 켜거나 예약한 시간에 들어가면 귀가 인사, 얼굴 따라보기, 터치 반응을 새로 시작하지 않는다. 모의 동작에도 같은 규칙을 쓴다. 설정을 바꾸면 모터 서비스가 보통 0.2초 안팎에 반영한다. 센서 입력과 재실 상태 갱신은 계속된다. 이미 시작한 동작은 기존 감시와 정지 조건을 유지하며 정상적으로 마치게 둔다. `voice.py --speak`는 매번 답변을 읽기 직전에 설정을 확인한다. 이미 재생 중인 한 문장은 끝까지 들릴 수 있다.

- 조용한 시간에 모은 귀가 신호와 터치는 나중에 재생하지 않는다. 얼굴은 해제 뒤 새로 모은 표본으로 확인한다. 실기 자동 동작은 이전 허용이 취소되므로 해제한 뒤에 다시 한 번 허용해야 한다.
- 사용자가 직접 실행하는 동작과 정지는 계속 사용할 수 있다. `motor.py status`의 `quiet` 값은 제어기가 확인한 상태다. 저장소를 읽지 못하면 새 자동 동작을 보류한다. 설정과 제어기 상태가 오래 다르면 서비스와 데이터 경로를 확인한다.

## 어느 장치가 무엇을 제어하나

[Jetson의 USB 호스트](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html)와 기본형 [Raspberry Pi Pico](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf)를 데이터 케이블로 연결한다. 웹 서버와 [모터 서비스](../motor.py)는 같은 일반 사용자로 실행한다. 같은 소유자의 전용 디렉터리 `MALTESE_HOME`에서 SQLite와 Unix 소켓을 공유한다. 기본 위치는 `~/.local/share/maltese-v5`이며 권한은 0700이다. 오직 모터 서비스 하나만 직렬 포트를 연다. 웹에는 원시 펄스 설정, 포트 선택, 실기 허용 기능이 없다.

| 채널 | 관절 | 출력 | 모터 회전량 배수 | R2 제어기 한계 | 단독 동작 |
|---|---|---|---:|---:|---|
| PWM0 | 끄덕임 | GP2 | 4 | ±4° | nod |
| PWM1 | 기울임 | GP3 | 2 | ±4° | tilt |
| PWM2 | 좌우 | GP4 | 1 | ±7° | turn |
| PWM3 | 꼬리 | GP5 | 1 | ±6° | wag |

`center`는 중립 유지, `greet`는 4축 인사다. [영상의 각도](../../motion/greeting-poses.csv)를 ¼로 줄이고 시간은 1.5배로 늘려 50 Hz로 보간했다. 앞뒤 중립을 합쳐 553프레임, 명목상 11.06초다. 웹의 7초 동영상은 기존 외형 미리보기다. 화면 각도와 PWM은 마지막 응답을 받은 **지령**이며 현재 시스템은 서보의 실측 각도를 읽지 않는다. [제어기](control.py)는 모든 동작이 끝나면 출력 차단을 요청한다. 차단 후 머리 위치는 보장할 수 없다.

## 실물 시험 순서

1. [독립 차단기와 핀맵](../firmware/README.ko.md)을 먼저 검증한다. Pico는 외부 절연 지그에 둔다. Jetson과 Pico에서 서보 전류를 공급하지 않는다. 데이터용 USB로 Pico에만 전원을 넣고, 서보가 분리된 기본 Pico의 BOOTSEL을 누른 채 연결해 검증한 `e1_pico.uf2`를 RPI-RP2 드라이브로 복사한다. 로컬 배포본의 파일명은 `E1-Pico.uf2`다. Pico 2나 W용 빌드가 아니다.
2. 오실로스코프와 전자 부하를 사용해 5 V 레벨 변환, 정지·과전류·단선 때의 래치 차단, 후단 전압 감시, 워치독, 재기동 차단을 먼저 실측한다. 감시 입력을 정상으로 고정하거나 펌웨어를 우회하지 않는다. 조립 전 낙하 방지 지지대와 기계 한계를 확인한다.
3. 기어와 링크를 분리하고 전류 제한이 있는 독립 시험 지그로 각 축을 한 번에 하나씩 측정한다. 중립에 표시하고 작은 변위부터 양방향으로 측정한다. 펄스 차이를 **모터축** 각도 차이로 나눠 µs/°를 구한다. 다시 조립할 때 관절의 양의 회전에 필요한 펄스 증감 방향을 확인한다. 피치·롤의 외접 기어 반전은 `direction`에 한 번만 포함한다. 한계는 기구 끝단·배선·전류 여유를 반영해 좁게 잡는다.
4. [형식 예시](example.json)를 참고해 저장소 밖의 전용 파일에 측정한 `min_us`, `center_us`, `max_us`, `us_per_motor_deg`, `direction`(±1)을 기록한다. `verified`와 `interlock_tested`는 실제 검증 기록이다. 예시값만 복사한 파일은 거부한다. 제어기는 중립 1450~1550 µs, 펄스 1100~1900 µs 안에서만 동작한다. [계획기](planner.py)는 매 프레임의 관절 속도와 가속도, 펄스 변화 12 µs 이하를 시작 전에 검사한다. 불합격이면 원인을 조사한다.
5. 시뮬레이터를 종료하고 실제 장치 경로와 검증한 보정 파일을 사용한다. 아래 명령은 데이터를 확인하고 정지 상태에서 서비스를 시작한다. 장치 열기 권한은 일반 계정의 해당 직렬 포트에만 부여한다.

```sh
ls -l /dev/serial/by-id/
.venv/bin/python motor.py check --calibration "$HOME/.config/maltese/verified.json"
.venv/bin/python motor.py serve --port /dev/serial/by-id/ACTUAL_PICO_DEVICE \
  --calibration "$HOME/.config/maltese/verified.json"
```

다른 터미널에서 `.venv/bin/python server.py pair` 후 `.venv/bin/python server.py serve`로 관리 화면을 연다. 실행 권한은 Jetson 로컬 계정에서 다음 중 한 가지로 **한 동작만** 부여한다. 물리 허용 스위치도 동작 내내 누르고 있어야 한다.

- `.venv/bin/python motor.py allow dashboard --seconds 30` 이후 30초 안에 화면이나 `.venv/bin/python motor.py play center`로 한 번 실행한다. 이 허용은 귀가 신호가 소비할 수 없다.
- `.venv/bin/python motor.py allow arrival --seconds 30` 이후 새로 기록된 귀가만 한 번 인사로 연결한다. 휴대폰 자동화·등록 BLE·대시보드의 귀가 처리에 같은 기준을 쓴다. 허용 전에 기록된 이벤트, 3초보다 오래된 이벤트, 이미 집에 있을 때의 중복 신호와 가동 중 이벤트는 예약하지 않는다. 신호가 주인임을 보증하지 않으므로 무인 기동에 쓰지 않는다.

실기에서는 동작 사이 최소 10초를 둔다. [USB 응답](link.py)이 75 ms 내에 오지 않거나 명령 검증이 실패하면 정지하고 오류를 유지한다. Pico는 200 ms 무응답과 60초 연속 동작을 별도로 차단한다. `STOP_UNCONFIRMED`는 차단 여부를 확인하지 못한 상태다. 현장에서 전원을 차단하고 기구·배선과 고장 원인을 확인한 뒤 재시작한다. [pySerial API](https://pyserial.readthedocs.io/en/latest/pyserial_api.html)

## 검증과 관리

```sh
.venv/bin/python -B -m unittest -q
.venv/bin/python -B bench_test.py
```

두 번째 시험은 C++17 컴파일러가 필요하다. 임시 저장소와 가상 직렬 포트에서 실제 Python 서비스와 C++ 제어 로직을 연결한다. 인증한 휴대폰의 두 귀가 요청, 단일 인사 553프레임, 중립 지령, 차단 응답, 사용이 끝난 허용의 재사용 거부까지 확인한다. 실제 USB·배터리·부하 시험은 포함하지 않는다.

[모터](maltese-motor.service)와 [웹](maltese-web.service) systemd 사용자 서비스 예시는 저장소가 `~/dog`에 있다고 가정하며 기본 모드는 시뮬레이션과 로컬 접속이다. 실행 스크립트와 중복 실행하지 않는다. 실기 자동 실행은 구성하지 않았다.
