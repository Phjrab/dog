# R2의 시선 맞춤과 쓰다듬기

기본 실행은 **시뮬레이션**이다. 웹에서 얼굴 중심을 지정하면 그쪽으로 고개를 돌리고, 쓰다듬으면 머리를 살짝 기울이며 꼬리를 흔든다. 실제 센서와 실물 모터는 따로 연결한다. 가상 입력은 실물 모터를 켤 수 없다.

[동작 제어](../drive/README.ko.md) · [물리 인터록](../firmware/README.ko.md) · [센서 보정 예시](example.json) · [자동 시험](../test_senses.py)

## 모터 없이 확인

`engineering/v5/software`에서 [기본 환경](../README.ko.md)을 설치하고 `./run-simulation.command`를 실행한다. 다른 터미널은 같은 작업 폴더와 데이터 경로를 쓴다. 웹 없이 시험할 때는 첫 터미널에서 `.venv/bin/python motor.py serve`만 실행해도 된다.

```sh
.venv/bin/python motor.py senses
.venv/bin/python motor.py face 0.75 0.25
sleep 3
.venv/bin/python motor.py touch
.venv/bin/python motor.py status
.venv/bin/python motor.py stop
```

입력 좌표는 왼쪽 위 (0,0), 오른쪽 아래 (1,1)이다. 모의 좌표는 3초간 표시한다. `outcome`은 시작 요청 수락 시 `started`, 중앙이거나 실기에서 가상 입력인 경우 `preview`, 대기 중이거나 미허용이면 `blocked`이다. 완료·중단·고장은 `motor.py status`로 확인한다. 상태의 각도와 PWM은 지령값이다.

| 입력 | 동작 | 50 Hz 길이 | 실기 허용 조건 |
|---|---|---:|---|
| 얼굴 한 명 | 피치 ±2° 이내, 요 ±4° 이내로 한 번 향한 뒤 중립 복귀 | 102프레임, 2.04초 | 허용 이후 세 번 안정 검출. 터치 센서도 연결했다면 접촉 해제 필요 |
| 터치 후 손 떼기 | 롤 1.2°와 꼬리 ±3°, 중립 복귀 | 133프레임, 2.66초 | LOW 안정, HIGH 80 ms~2초, LOW 200 ms 경과 |

**시선은 화면 속 얼굴 중심 방향을 추정한다.** 눈동자의 시선이나 인물 신원, 주인의 귀가를 판별하지 않는다. 화면에 여러 얼굴이 있거나 검출 상자가 잘리면 표적을 지운다. 마스크·옆얼굴·사진·조명·가림에 따라 오검출할 수 있다. 좌표는 매번 갱신하되 실제 동작은 한 번의 제한된 동작이다. 기동 후 추적을 계속하며 목을 돌리는 방식은 사용하지 않는다.

## Jetson 설치 상태를 먼저 확인

전원을 켠 Jetson에서 서비스와 같은 일반 계정 및 Python 환경으로 [읽기 전용 진단](../preflight.py)을 실행한다. 서보 전원, 센서 결선과 Pico는 필요 없다. 서비스가 가상환경에 설치됐다면 아래 명령의 `python3` 대신 `.venv/bin/python`을 쓴다.

```sh
python3 preflight.py
python3 preflight.py --camera /dev/video0 --verify-models
python3 preflight.py --json --strict
python3 -B -m unittest test_preflight
```

- [NVIDIA JetPack 설치 안내](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/setup_jetpack.html)를 기준으로 Jetson Linux 릴리스와 `nvidia-jetpack` 메타패키지를 구분한다. 구성 요소만 개별 설치한 경우 메타패키지가 없어도 동작할 수 있다.
- [Linux MemAvailable](https://docs.kernel.org/filesystems/proc.html)과 추억·모델 경로가 놓일 파일시스템의 여유를 표시한다. 각 2 GiB는 개발 중 여유를 확보하기 위한 참고값이다. 같은 디스크라면 두 경로가 같은 여유를 공유한다. 추론 시 실제 메모리와 저장소 부하는 별도 측정한다.
- DB를 만들거나 내용을 읽지 않는다. `MALTESE_HOME` 전용 폴더의 권장 모드는 0700, DB와 임시 파일은 0600이다. 첫 실행 전에는 상위 폴더의 쓰기 권한만 검사한다. 권한 문제는 서비스를 중지하고 백업한 뒤 해당 파일과 계정 기준으로 확인한다.
- [모델 목록](../models.py)의 Qwen3와 Whisper는 기본 실행에서 파일 존재와 읽기 권한을 검사한다. `--verify-models`는 기본 가중치를 모두 읽어 고정 SHA-256을 대조하므로 시간이 걸린다. `MOMO_WHISPER_MODEL`로 지정한 다른 파일은 원래 배포자의 검증값을 사용한다.
- [대화와 음성](../local_ai.py), [영상 저장](../archive.py), 카메라, 터치, BLE 관련 프로그램과 모듈의 설치 경로를 확인한다. 실행기·모델·GPIO 라이브러리를 실행하지 않는다. FFmpeg의 libx264와 AAC, 카메라 촬영 가능 여부, 서버 응답, 전기적인 결선은 각각 따로 시험한다.
- 출력에는 사용자 경로, 연결 코드나 토큰이 없다. `조치`가 있으면 종료 코드가 1이다. `--strict`에서는 선택 기능의 `확인`도 1로 처리한다. 설치 점검만으로 구동이 승인되지는 않는다.

## Jetson에서 센서만 시험

1. 모터 전원과 Pico를 분리한다. B0520은 [Jetson USB Type-A](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html) 호스트에 연결한다. 카메라가 보이는 범위 안에 있는 사람의 동의를 얻는다.
2. [B0520 사양 3쪽](https://cdn.arducam.com/downloads/datasheet/B0520_IMX291_USB_Camera_Datasheet.pdf#page=3)의 UVC 640 × 480, 기본 초점 1 m 이상 조건을 기준으로 설치한다. 로컬 V4L2 장치만 허용한다. 실제 영상 노드는 `v4l2-ctl --list-devices`와 `ls -l /dev/v4l/by-id/`로 확인한다. 경로가 바뀔 수 있으므로 동일 기기인지 재확인한다.
3. JetPack용 Python에서 OpenCV와 정면 얼굴 분류기 XML을 준비한다. 배포판 `python3-opencv`, `opencv-data`와 Jetson.GPIO를 쓰는 경우 `--system-site-packages`로 만든 별도 가상환경에 기본 requirements도 설치한다. 다른 방법은 호환되는 `opencv-python-headless` 휠과 [NVIDIA Jetson.GPIO](https://github.com/NVIDIA/jetson-gpio)이다. OpenCV 설치는 한 종류만 사용한다. 카메라·GPIO 권한은 해당 일반 계정에만 부여한다.
4. [OpenCV VideoCapture](https://docs.opencv.org/4.x/d8/dfe/classcv_1_1VideoCapture.html)와 [CascadeClassifier](https://docs.opencv.org/4.x/db/d28/tutorial_cascade_classifier.html)를 사용한다. 원본 영상은 로컬 작업 스레드에서 처리하고 디스크·DB·네트워크에 쓰지 않는다. 대시보드에는 정규화한 좌표와 이벤트 상태만 전달한다. 현재 필터는 약 10 Hz로 동작하며 최근 검출에 가중치 0.55를 적용한다. 초기화 시간 중 `error`가 잠시 보일 수 있다.

### TTP223 결선 후보

| 구매안 | 확인한 구성 | 부가세 포함 참고가 |
|---|---|---:|
| 우선 [EM Tech TTP223B 16120287](https://www.devicemart.co.kr/goods/view?no=16120287) | 정전식 디지털 센서와 실리콘 점퍼선 3색 | 2,475원 |
| 대체 [Voltly VLT-TV002 15959348](https://www.devicemart.co.kr/goods/view?no=15959348) | TTP223 모듈, 연결선은 별도 확인 | 440원 |

두 후보 모두 **3.3 V 급전에서 접촉 동안만 HIGH가 되는 출력**을 단독 실측해야 한다. 번호와 점퍼선 색상만으로 핀 순서를 판단하지 않는다. [Tontek TTP223-BA6 자료](https://www.tontek.com.tw/uploads/product/243/TTP223-BA6_V2.1_EN.pdf)는 칩 기준으로 2.0~5.5 V, 직접 또는 토글 방식, 활성 극성 선택을 지원한다. 두 판매품의 실제 IC 세부 형번·레귤레이터·패드 설정·핀 순서와 출력 전압은 미확정이다. 5 V 신호, 평상시 HIGH, 터치마다 상태가 바뀌는 모듈은 현재 설정에서 제외한다.

| 모듈 단자 | Orin Nano 개발 키트의 40핀 헤더 | 검증할 항목 |
|---|---|---|
| VCC | 3.3 V, 물리 1번 후보 | 핀 방향과 전압 확인. 5 V 또는 서보 전원 연결 금지 |
| GND | 물리 6번 GND 후보 | 공통 접지, 서보 고전류 귀환과 분리 |
| OUT 또는 I/O | 물리 29번 GPIO01, 입력 전용 | 전원 켜짐·꺼짐과 터치 중 신호가 0~3.3 V 범위에 있는지 계측 |

[NVIDIA 캐리어 보드 사양 §3](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_carrier_board_specification_sp.pdf#page=25)과 [Jetson.GPIO Orin 핀 표](https://github.com/NVIDIA/jetson-gpio/blob/master/lib/python/Jetson/GPIO/gpio_pin_data.py)를 대조한다. 핀 29는 BOARD 번호다. 전원을 끄고 결선한다. 우선 센서 OUT을 분리한 상태에서 GPIO 입력 설정, pinmux와 다른 장치의 점유 여부를 확인한다. 입력 충돌·부팅 역급전·단선 시 부동 입력을 확인하고 필요 시 검증된 입력 버퍼와 보호 회로를 쓴다. I²C 외 신호에 강한 풀업·풀다운을 달지 않는다. 제조사 문서상 50 kΩ 초과가 기준이다. 센서는 안전용 차단기를 대신할 수 없다.

전원 인가 후 첫 1초간 손을 대지 않는다. 털이나 다색 외피를 씌운 실제 두께, 습도, 긴 리드선, 서보 노이즈에서 유령 입력과 장시간 접촉을 시험한다. 손이 목의 협착부에 닿지 않는 몸통 패드에서 시작한다. GPIO 입력에는 힘, 누른 위치, 쓰다듬는 방향 정보가 없다.

```sh
.venv/bin/python motor.py serve --camera /dev/video0 --touch-pin 29
```

장치 하나만 시험하려면 다른 옵션을 생략한다. 두 번째 터미널에서 `motor.py senses` 결과가 `mode=simulation`, 지정한 센서만 `live`인지 본다. 어댑터 오류가 지속되면 종료하고 장치·권한·입력값을 점검한다. 실패한 입력은 자동 재연결하지 않는다.

## 실측과 제한된 벤치 시험

1. [네 축 보정과 물리 차단 시험](../drive/README.ko.md)을 먼저 마친다. 보호 지그, 기계식 낙하 방지, 독립 전원·전류 제한, 인터록, 입력 감시, 손을 떼면 차단되는 물리 활성 스위치를 모두 갖춘다. R2 내부 PCB와 배터리 구동은 제작 승인 전이다.
2. [예시](example.json)를 저장소 밖에 복사한다. 중립에서 목표 거리의 사람을 정면에 두고 중심 좌표 `cx,cy`를 측정한다. 화면 오른쪽·위쪽에 각각 표적을 옮겼을 때의 관절 방향으로 `yaw_sign,pitch_sign`을 정한다. 오른쪽·위쪽 오차가 양수다. 중심 ±0.04를 뺀 정규화 오차당 관절 도수를 `yaw_gain,pitch_gain`에 기록한다. 작은 이득부터 무부하 시험하고 실측한 경우에만 해당 `camera_verified` 또는 `touch_verified`를 true로 둔다. 예시의 두 플래그는 모두 꺼져 있다.
3. USB 연결 전 더미 부하에서 출력과 차단을 확인한다. 아래 경로를 실측 파일과 실제 장치로 바꾼다. 한 센서만 검증했다면 나머지 옵션은 뺀다.

```sh
M="$HOME/.config/maltese/verified.json"
S="$HOME/.config/maltese/sensors.json"
.venv/bin/python motor.py check --calibration "$M" --sensor-calibration "$S"
.venv/bin/python motor.py serve --port /dev/serial/by-id/ACTUAL_PICO_DEVICE \
  --calibration "$M" --sensor-calibration "$S" --camera /dev/video0 --touch-pin 29
```

4. 감독자가 안전 거리를 확보한 뒤 Jetson의 별도 터미널에서 **한 가지**만 실행한다. `.venv/bin/python motor.py allow look --seconds 5` 또는 `.venv/bin/python motor.py allow pet --seconds 5`다. 허용은 1~10초 안의 새 입력 한 건에만 적용한다. 선행 동작·대기열·재시도는 없다. 시선 중심 부근에서는 회전을 생략한다. 실제 터치 후 재접촉, 표적 소실·급변, 카메라 380 ms 또는 GPIO 120 ms 초과 지연 시 해당 센서 동작을 중단한다. 물리 활성·MCU·독립 차단 회로가 최종 보호 수단이다. 과도한 힘이나 예상 밖 움직임이 있으면 물리 차단하고 지그를 점검한다.
5. 소프트웨어 정지는 `.venv/bin/python motor.py stop`이다. 중단 시 전원을 차단하므로 중립 유지와 낙하 방지는 별도의 기구로 확보한다. 실기 동작 후 10초간 새 허용을 받지 않는다. 서비스 종료는 Ctrl+C다.

## 검증

```sh
.venv/bin/python -B -m unittest test_senses test_drive
```

가상 입력·중복 차단·필터·센서 오류·기본 보정 거부·감속 구간·미허용 동작·물리 신호 대역을 검사한다. C++ 컴파일러가 있으면 가상 직렬 포트에서 시선 입력부터 Pico 에뮬레이터의 102프레임 완료까지 시험한다. OpenCV가 있으면 빈 합성 프레임으로 분류기를 추가 시험한다. **실물 카메라 인식률, GPIO 전기 특성, 서보와 기구 안전성은 현장 검증이 필요하다.**
