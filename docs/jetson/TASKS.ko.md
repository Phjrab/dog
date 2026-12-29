# Jetson 작업 목록과 결과 기록

[팀원 접속 안내](README.ko.md) · [Codex 프롬프트](CODEX.ko.md) · [성능 지표 해설](../../engineering/v5/software/JETSON.ko.md)

첫 목표는 빈 시험 보관함에서 시뮬레이션으로 인사하기입니다. **보드에서 실행한 결과만 실기 측정으로 기록합니다.** 아래 체크박스는 팀원이 진행 상황을 기록할 양식입니다.

| 순서 | 작업 | 완료 기준 |
| --- | --- | --- |
| 1 | [보드 준비](#보드-준비) | 일반 계정, 보드 모델, 동일 커밋과 설치 후 진단 확인 |
| 2 | [기본 성능 측정](#기본-성능-측정) | 빠른 측정 성공, 기본 조건 3회 결과 보관 |
| 3 | [화면과 동작](#화면과-동작) | 웹 로그인, 시뮬레이션 표시, 예제 GLB의 목과 꼬리 확인 |
| 4 | [로컬 대화와 음성](#로컬-대화와-음성) | 모델별 동작과 지연 시간, 추가 부하 비교 |
| 5 | [센서와 실물 시험](#센서와-실물-시험) | 부품과 현장 담당자가 준비된 단계부터 개별 검증 |

## 보드 준비

### 대상과 설치 위치

팀원 PC에서 저장소 루트의 `git rev-parse HEAD`를 기록합니다. [SSH 자동 접속](README.ko.md#자동-접속-확인)이 되는지 확인하고, 아래부터는 **Jetson SSH 셸**에서 실행합니다. 첫 점검은 읽기 전용입니다.

```sh
id -u
uname -m
tr -d '\000' < /proc/device-tree/model; echo
head -n 1 /etc/nv_tegra_release
python3 --version
git --version
df -h "$HOME"
free -h
ss -ltn 'sport = :8765'
```

- 담당자가 지정한 Orin Nano, 일반 계정, Python 3.10 이상인지 확인합니다. 보드 모델이 다르거나 UID가 0이면 설치를 중단합니다.
- 8765가 사용 중이면 기존 프로세스를 유지합니다. 독립 측정은 가능하지만 웹 실행은 담당자와 조율합니다. 메모리와 저장 공간이 부족하면 먼저 설치 범위를 줄입니다.
- 기존 프로젝트, 사용자 보관함 `~/.local/share/maltese-v5`, 전원·팬·클럭과 부팅 설정은 유지합니다. 기본 작업 위치는 전용 복제본 `~/momo-r7`, 데이터와 소켓은 `~/.momo-r7-lab`입니다. 같은 계정을 여러 명이 쓴다면 담당자별로 별도 경로와 사용 시간을 정합니다.

### 같은 버전 준비

**처음 설치할 때만** 아래 `REV`에 팀원 PC의 전체 커밋 해시를 넣습니다. 기존 경로나 심볼릭 링크가 있으면 새 설치 명령을 실행하지 않습니다. 이미 만든 본인 시험 환경은 `git -C "$HOME/momo-r7" status --short --branch`와 `git -C "$HOME/momo-r7" rev-parse HEAD`로 확인하고, 커밋과 소유자·용도가 일치하면 재사용합니다. 차이가 있으면 변경을 보존하고 새 경로를 선택합니다.

```sh
REV='여기에_PC의_40자리_커밋_해시'
(
  set -eu
  umask 077
  printf '%s\n' "$REV" | grep -Eq '^[0-9a-f]{40}$'
  for path in "$HOME/momo-r7" "$HOME/.momo-r7-lab"; do
    test ! -e "$path" && test ! -L "$path" || exit 1
  done
  git clone --no-checkout https://github.com/Phjrab/dog.git "$HOME/momo-r7"
  git -C "$HOME/momo-r7" checkout --detach "$REV"
  test "$(git -C "$HOME/momo-r7" rev-parse HEAD)" = "$REV"
  mkdir -m 700 "$HOME/.momo-r7-lab"
)
```

위 블록이 실패하면 원인을 확인하고 멈춥니다. 보드에서 GitHub에만 접근할 수 없으면 팀원 PC의 새 복제본에서 `git bundle create ../momo-main.bundle refs/heads/main`으로 확인한 공개 main 이력을 묶어 빈 원격 경로에 `scp`로 전달할 수 있습니다. 이때 위 복제 명령의 URL 대신 보드에 전달한 번들 경로를 사용합니다. 패키지 설치에는 여전히 네트워크 또는 준비된 호환 패키지가 필요합니다. PC의 가상 환경이나 SSH 키는 복사하지 않습니다.

### 설치와 사전 진단

이후 **새 SSH 셸을 열 때마다** 다음 블록부터 실행합니다. 한 번씩 따로 호출한 SSH 명령에는 이전 셸의 변수나 현재 폴더가 이어지지 않습니다. 다른 경로를 선택했다면 [화면 실행 명령](README.ko.md#원격-화면-열기)도 일치시킵니다.

```sh
umask 077
export MALTESE_HOME="$HOME/.momo-r7-lab"
export MOMO_MODELS="$MALTESE_HOME/models"
cd "$HOME/momo-r7/engineering/v5/software" || exit 1
test -d "$MALTESE_HOME" && test ! -L "$MALTESE_HOME" || exit 1
stat -c '%u %a' "$MALTESE_HOME"
python3 -B preflight.py
```

폴더의 소유자 UID가 `id -u`와 같고 권한은 `700`이어야 합니다. 설치 전에는 Flask·Pillow가 없어 진단 종료 코드가 1일 수 있습니다. 다른 **조치** 항목은 원인을 해결한 뒤 진행합니다. 아래 가상 환경 생성은 새 설치에서만 실행합니다.

```sh
python3 -m venv .venv &&
.venv/bin/python -m pip install -r requirements.txt &&
.venv/bin/python -m pip check
```

설치가 성공하면 다음 명령을 순서대로 실행합니다. 실패한 단계와 오류 원인을 기록합니다.

```sh
.venv/bin/python -B preflight.py --json
.venv/bin/python -B -c 'import flask, PIL, gunicorn, sqlite3'
.venv/bin/python -B motor.py check
```

- [사전 진단](../../engineering/v5/software/preflight.py)의 **조치**가 없어야 합니다. Gunicorn은 웹 실행에 필요합니다. 모델·BLE·카메라 미설치에 따른 **확인**은 기록하고 첫 시험에서는 `--strict`를 생략합니다. JetPack 메타패키지 미확인은 버전 미확인으로 기록합니다.
- `venv` 생성이나 ARM64 패키지 설치에 실패하면 Python 버전, 문제가 된 패키지, 오류 한 줄을 남깁니다. 전역 Python·JetPack을 교체하거나 의존성 버전을 임의로 낮추지 않습니다. 표준 라이브러리만 쓰는 다음 제어 측정은 독립적으로 진행할 수 있습니다.

## 기본 성능 측정

대시보드와 모델을 시작하기 전에 [측정 프로그램](../../engineering/v5/software/bench_jetson.py)을 실행합니다. 빠른 시험은 끄덕임 88프레임입니다.

```sh
python3 -B bench_jetson.py --quick --json
```

종료 코드 0과 `ok=true`를 확인하면 아래 전체 시험으로 넘어갑니다. 한 번에 인사 동작 553프레임을 두 조건에서 실행합니다. 결과는 Git 작업 폴더 밖의 새 디렉터리에 남깁니다.

```sh
(
  set -eu
  run_dir=$(mktemp -d "$MALTESE_HOME/idle.XXXXXX")
  printf '%s\n' "$run_dir"
  for n in 1 2 3; do
    python3 -B bench_jetson.py --json > "$run_dir/run-$n.json"
  done
)
```

- 각 JSON의 `baseline`은 조회 전, `polled`는 동작·상태·센서 조회 중입니다. 둘 다 `complete=true`, `ack_frames=frames`인지 확인합니다. `polled`의 세 조회 횟수는 각각 양수이고 `unavailable`과 `stale_motion`은 0이어야 합니다. 실패하면 `fault`와 완료 프레임 수를 기록합니다.
- 조건별 3회 결과에서 `abs_jitter_ms.p95`, `interval_ms.maximum`, `intervals_over_25ms`의 중앙값을 각 열에 적습니다. CPU와 `sensors_before` 및 `sensors_after`의 가용 메모리·온도도 기록합니다. 읽지 못한 값은 미측정으로 둡니다.
- 다음에는 대시보드만 켜고, 이후 로컬 대화를 더한 상태에서 같은 절차를 반복합니다. 결과 폴더 접두사를 각각 `web`, `chat`으로 구분합니다. 모델과 냉각·전원 조건, 실행 중인 작업을 기록하고 한 번에 한 조건만 변경합니다. 이 결과는 제어 루프의 지연을 보여 줍니다. 실제 서보 각도, WebGL FPS와 장시간 최고 온도는 별도 측정 대상입니다.

## 화면과 동작

[팀원 PC에서 터널과 시뮬레이션을 열고](README.ko.md#원격-화면-열기) 다음 항목을 확인합니다. 팀원 PC에서 브라우저를 열면 3D 렌더링도 그 PC에서 수행합니다.

- [ ] 터널이 열린 동안 PC에서 아래 두 요청의 HTTP 상태가 차례로 `200`, `401`입니다. 두 번째 요청은 쿠키 없이 보낸 상태 조회입니다. 번호·세션·응답 본문을 수집하지 않습니다.

```sh
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/api/state
```

- [ ] 별도 Jetson 셸에서 위와 같은 시험 경로를 설정하고 아래 명령으로 모드만 표시합니다. `simulation`일 때만 동작을 요청합니다.

```sh
.venv/bin/python -B motor.py status | python3 -c 'import json, sys; print(json.load(sys.stdin)["mode"])'
```
- [ ] **오늘 → 인사 연습**과 **동작 비교**에서 목 3축과 꼬리 1축의 방향, 중립 복귀, 정지를 확인합니다. **기기 관리 → 눈 맞추기**에서 가상 시선과 쓰다듬기도 확인합니다.
- [ ] **내 강아지 3D → GLB 불러오기**에서 PC 복제본의 [삼색 강아지](../../engineering/v5/software/examples/Tricolor.glb)와 [말티즈](../../engineering/v5/universal/Maltese-display.glb)를 각각 열어 **움직여 보기 → 로봇과 비교**를 확인합니다. 머리·꼬리와 몸통 고정 여부, 방향과 관절 보정 필요 여부를 기록합니다. [관절 조정 안내](../../engineering/v5/software/RIG.ko.md)
- [ ] 직접 만든 시험 메모로 추억 검색, 수정, 삭제 반영과 조용한 시간을 봅니다. 예제 GLB와 실제 사진 생성 결과는 따로 기록합니다. 외부 사진 전송이나 유료 변환은 별도 동의가 있을 때만 진행합니다.

## 로컬 대화와 음성

[설치 안내](../../engineering/v5/software/LOCAL.ko.md)와 [모델 목록](../../README.md#로컬-대화와-음성-입력)을 참고합니다. 설치할 실행기와 여유 공간을 먼저 확인합니다. 시험 계정에서는 `MOMO_MODELS="$MALTESE_HOME/models"`를 모든 셸에 동일하게 적용합니다.

1. **Qwen3**부터 시작합니다. Drive의 가중치를 위 경로에 원래 이름으로 놓거나, 모델 다운로드가 허용된 경우 소프트웨어 폴더에서 `.venv/bin/python models.py install chat`을 사용합니다. 둘 다 할 필요는 없습니다.
2. `.venv/bin/python models.py check`에서 해당 파일 옆 `OK`를 읽고 `.venv/bin/python -B preflight.py --verify-models`로 재확인합니다. 종료 코드만으로 모델 준비를 판정하지 않습니다. `llama-server` 경로를 `MOMO_LLAMA`로 지정하거나 PATH에 둔 셸에서 `.venv/bin/python models.py serve`를 실행합니다. GPU 초기화 실패 시 사용 가능한 CPU 빌드와 `serve --cpu`를 별도 조건으로 기록합니다.
3. 대시보드에서 일반 대화의 **Qwen3 · 로컬** 표시를 확인합니다. 기본 응답과 보관함 검색 결과는 따로 집계합니다. 첫 답변과 이후 답변까지의 시간, 시험 메모 10건 및 없는 사건 10건의 검색 결과를 기록합니다.
4. **Whisper**는 `ggml-base.bin`을 같은 경로에 두거나 `.venv/bin/python models.py install speech`로 설치합니다. 검증 후 `whisper-cli`와 `ffmpeg`가 설정된 셸에서 시뮬레이션을 다시 실행하고 **음성 입력**을 시험합니다. 실행기가 PATH에 없으면 SSH 원격 명령 안에서 `exec sh run-simulation.command` 전에 `MOMO_WHISPER`와 `MOMO_FFMPEG`에 각각 실행 파일의 절대 경로를 지정하고 export합니다. 마이크 입력은 브라우저를 연 PC에서 옵니다.
5. [선택형 비전 시험](../../engineering/v5/software/vision.ko.md)은 나중에 동의한 시험 사진으로 분리합니다. 사용자가 쓴 설명을 기준으로 초안의 오류와 메모리 사용량을 기록합니다. 종료 시 직접 시작한 모델 서버만 Ctrl+C로 닫습니다.

## 센서와 실물 시험

첫 원격 작업에서는 아래 단계를 보류합니다. 부품과 현장 담당자가 준비된 뒤 각 문서에 따라 별도 작업으로 진행합니다.

| 준비된 항목 | 다음 확인 사항 |
| --- | --- |
| [B0520과 터치 센서](../../engineering/v5/software/senses/README.ko.md) | 모터를 분리하고 장치 식별, 시야, 얼굴 좌표 방향과 접촉 해제를 확인합니다. |
| [귀가 인식과 가족 기기](../../engineering/v5/software/README.ko.md) | 시험용 기기로 도착·외출 중복, 오인식과 조용한 시간을 확인합니다. [보안 설정](../../engineering/v5/software/SECURITY.ko.md)을 먼저 검토합니다. |
| [Pico](../../engineering/v5/software/firmware/README.ko.md)와 [구동부](../../engineering/v5/software/drive/README.ko.md) | 무전원 맞춤과 외부 지그, 독립 차단과 축별 측정 절차를 현장에서 검토합니다. 시뮬레이션 통과만으로 실물 출력을 허용하지 않습니다. |

## 결과 기록 양식

팀 내부 기록에 아래 내용을 복사하세요. 미실행은 **미측정**, 장애는 **막힌 단계와 재현 조건**을 적습니다. 실주소, 계정명, 기기 일련번호, 키, 연결 번호와 개인 자료는 제외합니다.

```text
날짜 / 담당 / PC와 Jetson 커밋 일치 여부 / 커밋
보드 모델 / Jetson Linux / JetPack / Python / 가용 RAM·저장 공간
설치 후 조치·확인 항목 / 기본·선택 기능 구분
빠른 측정 / 전체 측정 횟수 / 실패 시 fault와 프레임 수
조건별 중앙값 (조회 전 / 조회 중)
  유휴      지터 p95(ms) __/__  최대 간격(ms) __/__  25ms 초과(회) __/__
  화면      지터 p95(ms) __/__  최대 간격(ms) __/__  25ms 초과(회) __/__
  화면+대화 지터 p95(ms) __/__  최대 간격(ms) __/__  25ms 초과(회) __/__
측정 조건 / CPU / 온도·가용 메모리 전후 / 누락·오래된 응답
HTTP 200·401 / simulation / 인사·정지 / GLB별 목·꼬리 관찰
로컬 모델 구분 / 대화·음성 지연 / 추억 검색 적중·오답
변경한 항목 / 종료 상태 / 미측정 항목 / 다음 한 가지 조치
```
