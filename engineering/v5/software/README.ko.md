# 모모 · 말티즈 V5 대시보드

[3D로 여섯 동작 보기](static/r2.html) · [모터 연결과 시험](drive/README.ko.md) · [Pico 펌웨어와 핀 배치](firmware/README.ko.md) · [기기 관리 화면](drive/desktop.png)

[PC 화면](dashboard-desktop.png) · [휴대폰 화면](dashboard-mobile.png) · [7초 인사 렌더](../outputs/greeting.mp4)

**집에서 사용하는 단일 가구용 서버**다. Jetson에 실행하면 휴대폰과 PC가 같은 추억을 공유한다. 시연 화면의 반려견 이름 ‘솜이’는 바꿀 수 있다. 캡처에는 테스트용 사진과 메모가 들어 있다. 새 서버의 추억 보관함은 비어 있다.

![PC 화면. 왼쪽은 동작 미리보기, 오른쪽은 귀가 알림과 추억 회상](dashboard-desktop.png)

## 바로 실행하기

Linux 또는 macOS에서 Python 3.10 이상을 사용한다. 프로젝트 루트에서 실행한다.

```sh
cd engineering/v5/software
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run-simulation.command
```

이 명령은 하드웨어를 열지 않고 모터 시뮬레이션과 로컬 웹 서버를 함께 실행한다. 웹만 실행하려면 `./run-local.command`를 사용한다. 터미널에 표시된 8자리 번호를 같은 컴퓨터의 [관리 화면](http://127.0.0.1:8765/)에 입력한다. 이 실행 방식은 해당 컴퓨터에서만 접속 가능하다. 번호는 한 번만 유효하고 10분 또는 오입력 5회 후 만료된다. 새 번호가 필요하면 같은 폴더의 별도 터미널에서 `.venv/bin/python server.py pair`를 실행한다. 서버는 Ctrl+C로 종료한다.

### 집 안에서 휴대폰과 PC 연결하기

1. Jetson에서 실행할 때는 해당 기기의 고정 사설 IPv4 주소와 **접속 기기에서 신뢰하는 해당 주소용 TLS 인증서**를 준비한다. 인증서의 IP SAN과 접속할 주소가 같아야 한다. 개인 키는 서버에만 두고 저장소에 넣지 않는다. 인터넷으로 포트를 열지 않는다.
2. 다음 예시의 IP와 두 파일 경로를 실제 값으로 바꾼다. 인증서 검증이 끝나지 않았으면 앞의 로컬 모드에서 테스트한다. 이때 로컬 서버와 LAN 서버를 동시에 띄울 필요는 없다.

```sh
.venv/bin/python server.py pair
.venv/bin/python server.py --host 192.168.1.20 --port 8765 \
  --cert /path/to/home-server.crt --key /path/to/home-server.key
```

3. 같은 집 네트워크에서 터미널이 출력한 HTTPS 주소를 연다. 두 번째 기기부터는 연결된 기기의 **기기 관리 → 연결 번호 발급**도 사용할 수 있다. 연결한 모든 사용자는 사진 열람·삭제와 설정 변경 권한을 갖는다. 도움을 주는 외부인에게 번호를 보내지 않는다.
4. 이 기기만 해제하려면 기기 관리 화면을 쓴다. 기기 분실 시 Jetson의 터미널에서 `.venv/bin/python server.py reset`을 실행하면 모든 세션, 대기 중인 번호와 휴대폰 자동화 키를 폐기한다. 추억과 이름은 유지된다.

## 교감과 추억

- **추억 추가**에서 제목과 날짜를 입력하고 사진 또는 메모를 남긴다. 예를 들어 ‘제주 첫날’에 ‘바닷가에서 조개를 구경했어요’라고 저장한다. 오늘 화면에서 ‘제주 기억나?’를 입력하면 일치하는 제목·메모와 해당 사진이 연결된다. ‘다른 추억 들려줘’는 기록을 순서대로 불러온다.
- 브라우저에서 지원하는 경우 음량 버튼으로 기기 내 한국어 음성을 재생한다. 응답은 등록된 문구를 제목·메모 검색과 정해진 표현으로 조합한다. 사진 속 인물 인식이나 클라우드 AI 호출은 없다.
- **다녀왔어**를 누르거나 아래 휴대폰·BLE 입력이 들어오면 귀가 상태와 저장된 추억 한 건이 표시된다. 오늘 화면이 열려 있으면 머리와 꼬리 [렌더 영상](../outputs/greeting.mp4)을 재생한다. 화면은 5초마다 갱신한다. 브라우저가 자동 재생을 제한할 때는 ‘인사 동작 보기’를 누른다. 외출 후 다시 들어올 때만 재인사한다.
- **기기 관리**에서 이름, 연결 기기 수, 저장 공간, BLE 수신기 동작 여부를 확인한다. Jetson의 CPU 온도는 Linux에서 해당 센서를 읽을 수 있을 때만 표시한다. [NVIDIA의 센서 구분](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html)과 [Linux 열 센서 단위](https://docs.kernel.org/5.10/driver-api/thermal/sysfs-api.html)를 따랐다.
- 기기 관리의 **머리와 꼬리**에서 [별도 모터 서비스](drive/README.ko.md)에 동작과 정지를 요청한다. 영상만 재생해도 모터는 움직이지 않는다. 실물은 Jetson의 일회 허용과 외부 하드웨어 인터록이 필요하다. 배터리·충전기 제어와 로봇 스피커는 아직 구현하지 않았다. 외부 접속, 테스트 데이터, 인증서, BLE 식별자는 기본으로 설정되어 있지 않다.

## 귀가 감지 선택지

**휴대폰 도착 자동화**를 쓰려면 기기 관리 화면에서 ‘휴대폰 자동화 연결’을 누른다. 한 번 표시되는 키를 휴대폰의 신뢰하는 자동화 앱에 입력한다. 집 Wi-Fi에 연결된 뒤 HTTPS 요청을 전송한다. 위치 좌표와 사진은 전송하지 않는다.

| 상황 | 호출할 주소 | 방법 |
|---|---|---|
| 집에 도착 | `https://<Jetson-IP>:8765/api/phone/home` | POST |
| 집에서 출발 | `https://<Jetson-IP>:8765/api/phone/away` | POST |

요청 본문은 비운다. 두 요청 모두 `Authorization` 헤더에 `Bearer <발급한 키>`를 넣는다. 브라우저 페이지의 요청은 거절하고 휴대폰 자동화 앱의 직접 요청을 받는다. 성공 시 HTTP 204다. 출발 알림은 **집 Wi-Fi를 벗어나기 전에** 전송해야 한다. 자동화가 실패하면 ‘외출할게’ 버튼을 사용한다. 이 키로 추억을 읽거나 기기를 등록할 수 없다. 키를 다시 발급하면 구 키는 즉시 무효가 된다.

**BLE 전용 태그**는 주변 기기에 고유한 128비트 서비스 UUID를 광고할 수 있어야 한다. 태그 제조사에서 제공하거나 태그에 직접 설정한 UUID를 지정한다. Bluetooth 수신기와 Linux에서 실행 중인 BlueZ, 해당 장치에 대한 정상적인 접근 권한이 필요하다. 블루투스를 켜 둔 일반 휴대폰이 항상 이 광고를 내보내는 것은 아니다.

```sh
.venv/bin/python -m pip install 'bleak>=3.1,<4'
.venv/bin/python presence.py --service '태그에-설정한-서비스-UUID' --threshold -68
```

마지막 명령의 따옴표 안은 실제 값으로 통째로 바꾼다. [BleakScanner](https://bleak.readthedocs.io/en/latest/api/scanner.html)에서 지정 UUID만 골라 12초 동안 기준 이상 신호가 세 번 관측되면 귀가로 본다. 같은 신호의 중복은 최소 0.7초 간격으로 걸러낸다. 이후 8 dB 완화한 기준에도 신호가 120초간 잡히지 않으면 이 수신기가 생성한 귀가 상태를 외출로 바꾼다. -68 dBm은 실험용 시작값이다. 벽 너머 수신·방전·차폐로 오판할 수 있어서 출입 인증이나 관리자 권한에는 사용하지 않는다. 중복 알림을 줄이려면 평소 한 가지 감지 방식을 사용한다.

## 저장, 운영 및 검증

모든 개인 데이터는 기본적으로 서버 사용자의 `~/.local/share/maltese-v5/home.sqlite3`에 있다. 전용 디렉터리 권한은 0700이어야 한다. 다른 위치가 필요하면 웹 서버, 번호 발급, BLE 수신기의 `MALTESE_HOME`을 같은 경로로 지정한다. 저장 장치의 분실에 대비해 OS 디스크 암호화와 백업을 별도로 관리한다. 보관함에서 삭제한 데이터가 백업에서도 즉시 지워지지는 않는다.

사진은 JPG·PNG·WebP 정지 영상 1장당 8 MiB와 1,600만 화소까지 허용한다. 서버가 파일을 읽고 메타데이터를 제거한 뒤 긴 변 최대 1,920픽셀의 JPEG와 작은 미리보기로 다시 저장한다. 최대 250개다. 보관함의 메모는 480자, 이름은 12자다. 원본 사진은 별도로 보관한다. 서버로 직접 올리는 방식으로 구성해 Google Drive 권한이나 토큰이 필요 없다.

[Gunicorn의 TLS 옵션](https://gunicorn.org/reference/settings/)을 사용한다. 30일 세션은 서버에 해시만 보관하며 브라우저에는 HttpOnly, SameSite=Strict 쿠키를 쓴다. HTTPS에서는 Secure 속성과 호스트 전용 쿠키를 적용한다. 변경 요청은 주소와 출처도 확인한다. 설계 참고 자료는 [OWASP 세션 관리](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)와 [파일 업로드 지침](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)이다. 인터넷 공개용 서비스의 보안 검토는 수행하지 않았다.

```sh
.venv/bin/python -B -m unittest -v
```

macOS에서 Python 3.13, Flask 3.1.3, Pillow 12.3.0, Gunicorn 26.2.0, Bleak 3.1.0으로 검증했다. 임시 DB에서 세션·만료·기기 수·사진·회상·자동화 키·BLE 신호 판정·영상 범위 요청·온도 파일 입력을 포함한 테스트 10개와 모터·통신 테스트 15개가 통과했다. 로컬 HTTPS 로그인과 상태 조회, Chrome의 320~1,340px 일곱 화면 폭, 사진 업로드와 7초 MP4 재생·정지를 확인했다. 실제 Jetson과 휴대폰 가정망, BLE 태그, 개인 음성 엔진, 물리 동작은 아직 현물 검증 전이다.
