# E1 · Raspberry Pi Pico 서보 펌웨어

[Pico 내장 배치 검토](layout/README.ko.md) · [핀 표](pins.csv) · [차단 회로 기능도](interlock.svg) · [Pico 코드](pico_main.cpp) · [공통 명령 처리](control.hpp) · [Jetson 측 연결](../drive/link.py) · [E1 전력 예산](../../economy/electrical/README.ko.md)

기본 Raspberry Pi Pico(RP2040) 한 대가 Jetson의 USB CDC 명령을 받아 MG92B 네 축의 50 Hz PWM을 만든다. **실물 통전 전 단계**다. 외부 차단기와 인터록을 구현하고 검증하기 전에는 서보나 배터리를 연결하지 않는다. 배포된 UF2의 대상은 기본 Pico다. Pico W·Pico 2 또는 기존 M1의 TTL 구동부에는 적용하지 않는다.

![E1 전원과 PWM을 허용하는 독립 하드웨어 차단 로직](interlock.svg)

## 전원과 배선

- 이 시제품은 전원 초안의 보조 MCU를 USB로 구동하는 **별도 Pico 보드**로 구체화했다. Pico의 micro-USB는 Jetson USB 호스트에 연결하며, Pico 자체 전원만 공급받는다. VBUS(40), VSYS(39), 3V3_OUT(36)에 추가 공급원을 연결하지 않는다. [Pico 회로와 전원 경로](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf#page=21)를 따른다. 내장 배치 4안의 나사·USB 여유가 부족해 첫 시험은 외부 지그를 사용한다.
- 카메라 B0520은 다른 USB 포트에 연결한다. PDB의 독립 감시 회로와 PWM 버퍼는 서보 차단 전단의 보조 전원으로 유지한다. 사용 시간 산정 시 Pico의 실제 소비전력을 Jetson 입력에 포함해 [계산기](../../economy/electrical/budget.py)를 갱신한다. 보조부 가정과 중복 합산하지 않는다.
- MG92B 구동 전원은 별도 보호 분기의 5 V급 출력이다. 축별 전류 귀환선을 PDB로 되돌리고 Pico와 논리 기준 접지를 공유한다. 서보의 공급·귀환 전류를 USB나 Pico로 흘리지 않는다. 3.3 V GPIO에 5 V를 인가하지 않는다. 단자 허용 범위 5.0~6.0 V를 배선 강하와 과도 전압까지 포함해 확인한다.
- [Adafruit 2307](https://www.adafruit.com/product/2307)은 **5 V 제어 신호**가 필요하다. 3.3 V 출력 네 개를 보조 5 V로 동작하는 [SN74AHCT125](https://www.ti.com/product/SN74AHCT125)의 각 채널로 보낸다. 네 개의 능동 저레벨 출력 허용선은 5 V측에서 풀업하고, 외부 허용 조건이 참일 때만 레벨 변환된 오픈드레인 회로로 낮춘다. MCU가 무전원일 때 신호를 통해 전류가 역류하지 않도록 입력 보호와 전원 순서를 확인한다.

| Pico GPIO | 보드 핀 | 사용 방법 |
|---|---|---|
| GP2, 3, 4, 5 | 4, 5, 6, 7 | 각각 pitch, roll, yaw, tail 순서. PWM 슬라이스 1A·1B·2A·2B |
| GP10 | 14 | 사람이 물리 스위치를 누르고 있는 동안만 활성 |
| GP11 | 15 | 외부 안전 회로와 비상 정지 접점이 정상일 때만 활성 |
| GP12 | 16 | 독립 전류 감시가 정상일 때만 활성 |
| GP13 | 17 | 서보 전원 요청. 외부 풀다운 |
| GP14 | 19 | 버퍼 사용 요청. 외부 풀다운 |
| GP15 | 20 | 외부 워치독용 신호. 정상 주 루프에서 10 ms 간격으로 반전 |
| GP16 | 21 | 스위치 후단의 전압이 실제 허용 범위에 들어온 경우에만 활성 |
| GP24 | 보드 내부 | USB VBUS 감지. 외부 배선 없음 |

[공식 핀 배치](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf#page=8)를 확인한다. GP10·11·12·16은 모두 3.3 V 유효 고레벨 입력이다. 내부 풀다운에 더해 하네스가 빠져도 차단되는 외부 풀다운과 신호 정형 회로가 필요하다. 단순 풀업된 오픈드레인 고장 핀은 선이 끊겨도 정상처럼 보일 수 있다. 센서 전원과 배선을 함께 감시해 정상 신호를 만든다.

## 외부 차단기의 조건

1. PDB의 독립 허용 회로는 물리 스위치, 비상 정지 회로, 전류 감시, 보조 전원, 외부 워치독이 모두 정상이고 고장 래치가 해제됐을 때만 GP13의 요청을 전달한다. 비상 정지 접점은 정상 시 닫히며, 단선·정지 조작 때 허용 회로를 직접 끊는다. GPIO로 읽는 경로와 별개로 차단할 수 있어야 한다.
2. [TPS25982](https://www.ti.com/product/TPS25982) 계열의 래치 차단형 전자 퓨즈가 후보이다. 자동 재시도는 사용하지 않는다. 전원 허용 상태·스위치 후단 전압 정상·GP14가 모두 참일 때만 PWM을 전달한다. GP16은 차단 중 낮고, 허용 후 **15 ms 미만**에 올라와야 한다. 이 시간은 시제품 검사 기준이다. 실제 소프트 스타트·잔류 전압·방전 회로 측정 전에는 응답을 보장하지 않는다.
3. [TPS3431](https://www.ti.com/product/TPS3431) 같은 별도 감시기의 WDI에 GP15를 연결하고 펄스 소실 때 하드웨어 차단 래치를 설정한다. 정상 신호의 같은 방향 전이 간격은 20 ms다. 감시기의 최악 허용 오차, 기동 시간, 오픈드레인 출력 결선을 검증한다. 외부 장애 후에는 물리 원인을 제거하고 현장에서 래치를 수동 복귀한다.
4. 기존 팩 최대 방전 5 A는 **배터리 측 한도**다. 서보 전원 측에 같은 숫자를 적용하지 않는다. 축당 2 A의 가정에서는 12 V 팩에 약 5.79 A가 걸린다. 실제 전류 파형, 감시기 오차와 차단 지연을 계측해 팩 감시·서보 합계·축별 보호 한도를 결정한다. 본 자료의 회로도는 기능도이며 제작용 부품값과 배선을 확정하지 않았다.

## 명령과 차단 동작

USB CDC에서 115200, 8N1, [DTR 활성](https://github.com/hathach/tinyusb/blob/86ad6e56c1700e85f1c5678607a762cfe3aa2f47/src/class/cdc/cdc_device.c)을 사용한다. 요청 한 건의 응답을 확인한 후 다음 요청을 보낸다. 각 프레임은 ASCII `payload*XXXX`와 LF 한 바이트다. CR이나 공백을 넣지 않는다. XXXX는 payload에만 적용한 CRC-16/CCITT-FALSE의 대문자 16진수 네 자리다. 다항식 0x1021, 초기값 0xFFFF, 입력·출력 반전 없음, 최종 XOR 0을 쓴다. 검사 문자열 `123456789`의 결과는 `29B1`이다.

| 요청 payload | 결과 |
|---|---|
| `D,seq` | 순서 번호와 무관하게 정지한다. 새 줄 첫 D부터 출력을 내리고 완전한 정상 프레임만 다음 A의 기준으로 인정한다. |
| `A,seq,p0,p1,p2,p3` | D 직후의 정지 상태에서 외부 조건이 정상이고 전원 후단이 꺼져 있어야 한다. 모든 채널에 1450~1550 µs 중립만 허용한다. |
| `P,seq,p0,p1,p2,p3` | 활성·전압 정상 상태에서 20 ms 주기로 보낸다. 채널마다 1100~1900 µs와 직전 요청 대비 최대 20 µs 변화를 검사한다. |

seq는 0~65535의 십진수이며 매번 1씩 증가하고 다음은 0으로 순환한다. 예를 들어 `D,65535*9AAD`의 응답은 `K,65535,DISARMED*8FA9`다. 성공 응답은 `K,seq,DISARMED` 또는 `K,seq,ARMED`다. A의 ARMED는 전원 요청 수락을 뜻한다. GP16의 정상 신호 전에는 PWM을 내보내지 않는다. 서보의 실제 각도나 토크는 이 통신으로 알 수 없다.

실패 응답은 `E,seq,코드`이며 신뢰할 수 없는 번호는 0이다. `CRC FORMAT LONG COMMAND`는 프레임, `SYNC SEQ STATE`는 순서와 상태, `INTERLOCK POWER`는 하드웨어 조건, `NEUTRAL RANGE STEP`은 펄스, `TIMEOUT LIMIT`은 시간 제한을 뜻한다. 무응답을 포함한 오류 시 명령 재전송으로 동작을 이어가지 않는다.

- 부팅·USB 분리·DTR 해제·절전·입력 이상·프레임 오류·응답 버퍼 포화 때 출력을 차단한다. 200 ms 동안 유효한 A 또는 P가 없거나 A 후 60초가 지나면 새 D와 A가 필요하다. 불완전한 프레임은 시간을 연장하지 않는다. 비동기 차단 시 임의의 응답은 송신하지 않는다.
- [Pico 코드](pico_main.cpp)는 TinyUSB를 주 루프에서 처리하고, 입력 하강 에지를 인터럽트로 감지해 두 허용 출력을 내린다. RP2040 내부 [워치독](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#watchdog_enable)은 주 루프가 100 ms 멎으면 재시작한다. 실제 전원 차단 지연은 외부 회로까지 포함해 실측해야 한다.
- [PWM](https://www.raspberrypi.com/documentation/pico-sdk/hardware.html#pwm_set_both_levels)은 1 µs 단위, 주기 20,000 µs다. [추가 변화 제한](slew.hpp)은 연속 수신해도 출력 목표가 20 ms마다 최대 20 µs씩 변하도록 한다. 서보에 기계적 끝단 스톱이 없으므로 [축별 보정값](../drive/example.json)과 별도 기계 한계가 필요하다. 차단하면 지지 토크가 사라진다.

## 가상 MCU로 검증하기

이 폴더에서 macOS 또는 Linux의 C++17 컴파일러와 Python 3을 사용한다.

```sh
W="$(mktemp -d)"
c++ -std=c++17 -O2 host.cpp -o "$W/e1_host"
c++ -std=c++17 -O2 test_control.cpp -o "$W/e1_tests"
"$W/e1_tests"
python3 -B verify.py "$W/e1_host"
```

[표준 입출력 가상 MCU](host.cpp)는 인자 없이 실행하면 기본 차단 상태다. 통합 시험에서만 `"$W/e1_host" --enable --interlock-ok`로 가상의 허용 상태를 만든다. 이 플래그는 Pico 펌웨어에 존재하지 않는다. 가상 전압 정상 신호는 요청을 즉시 따라간다.

## Pico 교차 빌드

[공식 Pico SDK 2.3.1](https://github.com/raspberrypi/pico-sdk/releases/tag/2.3.1)의 TinyUSB 하위 모듈까지 설치하고 [Arm GNU Toolchain](https://developer.arm.com/Tools%20and%20Software/GNU%20Toolchain)의 arm-none-eabi-gcc와 arm-none-eabi-g++를 PATH에 둔다. CMake, Ninja와 [picotool 2.3.0](https://github.com/raspberrypi/picotool/releases/tag/2.3.0)을 사용한다. 앞에서 만든 W를 그대로 사용한다.

```sh
export PICO_SDK_PATH="/path/to/pico-sdk"
cmake -G Ninja -S . -B "$W/pico" -DE1_PICO=ON -DCMAKE_BUILD_TYPE=Release \
  -Dpicotool_DIR="/path/to/picotool/lib/cmake/picotool"
cmake --build "$W/pico"
picotool info -a "$W/pico/e1_pico.uf2"
python3 -B verify.py "$W/e1_host" --uf2 "$W/pico/e1_pico.uf2" --bin "$W/pico/e1_pico.bin"
```

**검증 결과** — Arm GNU 14.3.Rel1, Pico SDK 2.3.1 및 USB 접근 기능을 제외해 빌드한 picotool 2.3.0으로 기본 Pico용 ELF·BIN·UF2를 생성했다. [테스트 8묶음](test_control.cpp)을 일반 빌드와 AddressSanitizer·UndefinedBehaviorSanitizer에서 통과했다. [독립 검사](verify.py)는 기본 차단, 순서 순환, 20 ms 송신과 지연 차단을 확인하고 [UF2](https://github.com/microsoft/uf2) 149개 블록에서 복원한 바이트를 BIN 37,924바이트와 대조했다. 보드에 기록하거나 실제 USB·서보·배터리를 구동한 적은 없다.

시제품은 전류 제한 시험 장치와 전자 부하에서 먼저 검증한다. 부팅 중 출력, 정지·단선·저전압·과전류 시 래치, USB 분리, 통신 중단, 두 워치독의 고장 차단, 자동 재기동 금지를 차례로 계측한다. 이후 링크를 분리하고 축을 지지한 지그에서 중립·방향·안전 한계를 한 축씩 확인한다.
