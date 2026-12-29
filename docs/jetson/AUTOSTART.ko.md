# Jetson 부팅 시 대시보드와 Qwen3 자동 실행

## 이미 등록된 보드에 접속하기

Jetson을 켜면 systemd가 일반 사용자 계정으로 시뮬레이터, Qwen3, 대시보드를 시작한다. SSH 로그인 전에도 실행되며 노트북에서 터널을 닫아도 세 서비스는 계속 동작한다. 부팅 후 수동 실행 스크립트를 다시 실행하면 포트나 소켓이 충돌할 수 있다.

노트북 터미널에서 다음 명령을 실행한다. `momo-jetson`은 사전에 호스트 키를 확인하고 등록한 SSH 별칭의 예시다.

```sh
ssh -N -o StrictHostKeyChecking=yes -o ForwardAgent=no -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 momo-jetson
```

터널 창을 열어 둔 채 [대시보드](http://127.0.0.1:8765/)에 접속한다. Jetson을 재부팅하면 노트북에서는 터널만 다시 연결한다. 새 브라우저에서 기기 연결을 요청하면 아래 명령을 **별도 Jetson 셸**에서 실행하고 표시된 일회용 번호를 직접 입력한다. 이미 연결된 브라우저에는 다시 발급할 필요가 없다.

```sh
export MALTESE_HOME="$HOME/.momo-r7-lab"
export MOMO_MODELS="$MALTESE_HOME/models"
cd "$HOME/momo-r7/engineering/v5/software" && test -f "$MALTESE_HOME/home.sqlite3" && .venv/bin/python -B server.py pair
```

## 자동 실행 구성

세 유닛은 `/etc/systemd/system`에 등록하고 `multi-user.target`에서 실행한다. 관리자는 서비스를 등록하고 각 프로세스는 프로젝트 소유 일반 계정으로 실행한다. 데스크톱 자동 로그인과 SSH 인증 설정을 변경하지 않는다. 이 보드의 기존 `linger` 값은 유지했다.

| 서비스 | 실행 조건과 역할 |
| --- | --- |
| 시뮬레이션 | 먼저 `motor.py check`를 실행한다. `motor.py serve`에 장치 포트, 센서, 보정 옵션을 넘기지 않는다. |
| 대시보드 | 전용 소켓의 상태가 `simulation`인지 확인한 후 `127.0.0.1:8765`에서만 요청을 받는다. |
| Qwen3 | 설치된 모델과 llama.cpp를 사용한다. 외부 TCP 포트를 열지 않고 전용 유닉스 소켓으로 대화한다. |

대시보드와 시뮬레이터에는 `PrivateDevices=yes`를 설정했다. GPU를 사용하는 Qwen3에는 이 옵션을 적용하지 않았다. 대시보드가 먼저 열려도 모델이 로딩 중일 수 있다. 기기 관리에서 Qwen3 연결 상태를 확인한다.

## 다른 보드에 처음 등록하기

기존 프로젝트, 시험 보관함, 가상환경, 모델과 실행기가 준비된 Jetson을 기준으로 한다. 아래 설정 예시는 이번에 등록한 세 유닛에서 계정명과 홈 디렉터리를 치환했다. 다른 보드에서는 프로젝트 소유 계정의 홈, 저장소, 보관함, llama.cpp 설치 경로를 실제 위치와 대조한다. 기존 서비스나 실물 제어 환경과 같은 보관함을 공유하지 않는다.

1. 프로젝트 소유 계정으로 Jetson에 로그인하고 아래 세 예시를 각각 제목에 표시한 파일명으로 새 작업 폴더에 저장한다. 파일에서 `__USER__`와 `__HOME__`을 각각 일반 계정명과 그 계정의 절대 홈 경로로 바꾼다.
2. 같은 이름의 유닛이 이미 있으면 기존 설정을 확인한다. 아래 등록 명령은 신규 설치에만 사용한다. 기존 수동 프로세스와 중복 실행하지 않도록 이번 시험에서는 등록 후 재부팅으로 전환했다.
3. 파일 3개를 저장한 폴더에서 아래 명령 블록을 Bash로 실행한다. 자동 실행만 등록하며 보드를 즉시 재부팅하지 않는다.

```bash
(
  set -eu
  units=(momo-r7-simulation.service momo-r7-qwen.service momo-r7-dashboard.service)
  for unit in "${units[@]}"; do
    test "$(systemctl show "$unit" -p LoadState --value)" = not-found
    test ! -e "/etc/systemd/system/$unit" && test ! -L "/etc/systemd/system/$unit" || exit 1
    grep -Fxq "User=$(id -un)" "$unit"
    if grep -Eq '__USER__|__HOME__' "$unit"; then exit 1; fi
  done
  test "$(id -u)" -ne 0
  systemd-analyze verify ./momo-r7-simulation.service ./momo-r7-qwen.service ./momo-r7-dashboard.service
  sudo install -o root -g root -m 0644 "${units[@]}" /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable "${units[@]}"
)
```

다른 작업을 저장한 후 재부팅 가능한 시점에 Jetson에서 `sudo systemctl reboot`를 실행한다. SSH 연결이 끊긴다. 부팅 후 SSH로 다시 접속해 아래 명령으로 확인한다.

## 재부팅 후 점검과 중지

```sh
systemctl show momo-r7-simulation.service momo-r7-qwen.service momo-r7-dashboard.service -p Id -p UnitFileState -p ActiveState -p SubState -p NRestarts -p ExecMainStartTimestampMonotonic
export MALTESE_HOME="$HOME/.momo-r7-lab"
export MOMO_MODELS="$MALTESE_HOME/models"
cd "$HOME/momo-r7/engineering/v5/software" && .venv/bin/python -B motor.py status
curl --unix-socket "$MALTESE_HOME/momo-llm.sock" http://localhost/health
```

세 서비스가 `enabled`와 `active/running`이고, 제어 모드가 `simulation`이며 모델 상태가 `ok`인지 확인한다. 실패한 서비스는 Jetson에서 `journalctl -b -u momo-r7-dashboard.service -n 40 --no-pager`처럼 해당 유닛의 현재 부팅 기록을 확인한다. 로그에는 개인 경로나 인증 관련 정보가 포함될 수 있어 공개 자료에서 제외한다.

자동 실행을 해제하고 현재 서비스까지 중지할 때만 다음 명령을 사용한다. 이 명령은 저장된 설정과 모델 파일을 유지한다.

```bash
sudo systemctl disable --now momo-r7-dashboard.service momo-r7-qwen.service momo-r7-simulation.service
```

## 등록한 서비스 설정 예시

### momo-r7-simulation.service

```ini
[Unit]
Description=Momo R7 - Motion simulation only
RequiresMountsFor=__HOME__/.momo-r7-lab __HOME__/momo-r7/engineering/v5/software
StartLimitIntervalSec=240
StartLimitBurst=6

[Service]
Type=simple
User=__USER__
WorkingDirectory=__HOME__/momo-r7/engineering/v5/software
Environment=HOME=__HOME__
Environment=MALTESE_HOME=__HOME__/.momo-r7-lab
Environment=MOMO_MODELS=__HOME__/.momo-r7-lab/models
Environment=MOMO_LLAMA=__HOME__/.momo-r7-lab/llama-b13721/build/bin/llama-server
Environment=PATH=/usr/local/cuda/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
UMask=0077
NoNewPrivileges=yes
PrivateDevices=yes
ExecStartPre=/usr/bin/test -f __HOME__/.momo-r7-lab/home.sqlite3
ExecStartPre=__HOME__/momo-r7/engineering/v5/software/.venv/bin/python -B motor.py check
ExecStart=__HOME__/momo-r7/engineering/v5/software/.venv/bin/python -B motor.py serve
Restart=always
RestartSec=10
TimeoutStartSec=90
TimeoutStopSec=40

[Install]
WantedBy=multi-user.target
```

### momo-r7-qwen.service

```ini
[Unit]
Description=Momo R7 - Qwen3 local inference
RequiresMountsFor=__HOME__/.momo-r7-lab __HOME__/momo-r7/engineering/v5/software
StartLimitIntervalSec=240
StartLimitBurst=6

[Service]
Type=simple
User=__USER__
WorkingDirectory=__HOME__/momo-r7/engineering/v5/software
Environment=HOME=__HOME__
Environment=MALTESE_HOME=__HOME__/.momo-r7-lab
Environment=MOMO_MODELS=__HOME__/.momo-r7-lab/models
Environment=MOMO_LLAMA=__HOME__/.momo-r7-lab/llama-b13721/build/bin/llama-server
Environment=PATH=/usr/local/cuda/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
UMask=0077
NoNewPrivileges=yes
ExecStartPre=/usr/bin/test -f __HOME__/.momo-r7-lab/home.sqlite3
ExecStart=__HOME__/momo-r7/engineering/v5/software/.venv/bin/python -B models.py serve
Restart=always
RestartSec=10
TimeoutStartSec=90
TimeoutStopSec=40

[Install]
WantedBy=multi-user.target
```

### momo-r7-dashboard.service

```ini
[Unit]
Description=Momo R7 - Local dashboard
RequiresMountsFor=__HOME__/.momo-r7-lab __HOME__/momo-r7/engineering/v5/software
Wants=momo-r7-simulation.service momo-r7-qwen.service
After=momo-r7-simulation.service
StartLimitIntervalSec=240
StartLimitBurst=6

[Service]
Type=simple
User=__USER__
WorkingDirectory=__HOME__/momo-r7/engineering/v5/software
Environment=HOME=__HOME__
Environment=MALTESE_HOME=__HOME__/.momo-r7-lab
Environment=MOMO_MODELS=__HOME__/.momo-r7-lab/models
Environment=MOMO_LLAMA=__HOME__/.momo-r7-lab/llama-b13721/build/bin/llama-server
Environment=PATH=/usr/local/cuda/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
UMask=0077
NoNewPrivileges=yes
PrivateDevices=yes
ExecStartPre=/usr/bin/test -f __HOME__/.momo-r7-lab/home.sqlite3
ExecStartPre=__HOME__/momo-r7/engineering/v5/software/.venv/bin/python -B -c "import time,sys; from pathlib import Path; from drive.ipc import call; p=Path('__HOME__/.momo-r7-lab/home.sqlite3'); sys.exit(0 if any(call(p)['mode']=='simulation' or time.sleep(0.25) for i in range(60)) else 1)"
ExecStart=__HOME__/momo-r7/engineering/v5/software/.venv/bin/python -B server.py serve --host 127.0.0.1 --port 8765
Restart=always
RestartSec=10
TimeoutStartSec=90
TimeoutStopSec=40

[Install]
WantedBy=multi-user.target
```
