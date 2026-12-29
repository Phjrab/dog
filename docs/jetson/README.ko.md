# 팀원 PC에서 Jetson에 접속하기

[Qwen3 대화와 시뮬레이션 검증 보고서](qwen-report/README.md) · [Codex에 붙여 넣을 프롬프트](CODEX.ko.md) · [실기 작업 목록과 결과 기록](TASKS.ko.md) · [모모 첫 화면](../../README.md)

목표는 **팀원 PC의 브라우저에서 Jetson이 실행하는 R7 시뮬레이션을 보고, 보드에서 첫 성능 수치를 얻는 것**입니다. Jetson Orin Nano 한 대로 시작합니다. 서보, Pico, 카메라, 모델 파일과 Google Drive 권한은 첫날에 필요 없습니다.

| 이미 준비된 항목 | 다음 단계 |
| --- | --- |
| 새 컴퓨터이고 Jetson 접속 이력이 없음 | 아래에서 담당자와 접속 정보를 확인하고 개인 SSH 키를 등록합니다. |
| 팀원 터미널에서 `ssh momo-jetson`이 됨 | [자동 접속 확인](#자동-접속-확인) 후 [첫 작업 프롬프트](CODEX.ko.md)를 사용합니다. |
| 설치와 빠른 측정까지 끝남 | [원격 화면 열기](#원격-화면-열기)부터 진행합니다. |

## 담당자와 먼저 확인할 내용

**보드 담당자**는 전원이 켜진 보드에서 아래 값을 확인하고 팀원에게 별도 채널로 전달합니다. 주소와 SSH 포트, 팀원용 일반 계정명, 접속 가능한 네트워크 또는 VPN, 호스트 공개키의 종류와 SHA-256 지문입니다. 주소가 여러 개면 팀원과 통신할 수 있는 주소를 고릅니다. SSH 포트는 실제 설정을 확인하세요.

```sh
# Jetson 자체 터미널
hostname -I
systemctl is-active ssh
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

접속이 안 되면 담당자가 보드에서 SSH 서비스와 네트워크를 먼저 확인합니다. 외부에 공유기 포트를 열 필요는 없습니다. 팀원 PC의 GitHub 다운로드는 HTTPS로 진행합니다. Jetson 로그인에는 별도로 그 보드에서 허용한 SSH 키가 필요합니다.

## 팀원 PC에서 최초 한 번

macOS·Linux 터미널 또는 Windows의 WSL에서 진행합니다. **Codex와 같은 계정, 같은 실행 환경**을 사용하세요. Windows와 WSL은 SSH 설정과 키를 따로 보관할 수 있습니다. Git, OpenSSH 클라이언트와 웹 브라우저를 준비합니다.

### 1. 개인 키 준비

이미 등록된 개인 키가 있으면 그대로 사용합니다. 새 키가 필요한 경우 아래 명령으로 생성하고 키 암호를 설정합니다. 같은 이름의 파일이 있으면 덮어쓰지 않습니다. 담당자에게 **`id_ed25519_momo.pub` 공개키 한 줄만** 전달해 해당 계정의 `~/.ssh/authorized_keys`에 추가해 달라고 합니다. [Ubuntu의 OpenSSH 키 등록 안내](https://ubuntu.com/server/docs/how-to/security/openssh-server/)를 참고하세요.

```sh
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519_momo"
cat "$HOME/.ssh/id_ed25519_momo.pub"
```

### 2. SSH 별칭 설정

팀원 PC의 `~/.ssh/config`에 다음 블록을 추가합니다. `HostName`, `User`, `Port`, `IdentityFile`은 전달받은 값과 본인 키에 맞게 바꿉니다. 아래 주소는 예시입니다. 기존에 같은 별칭이 있으면 대상부터 확인합니다.

```sshconfig
Host momo-jetson
    HostName jetson.example.invalid
    User YOUR_JETSON_USER
    Port 22
    IdentityFile ~/.ssh/id_ed25519_momo
    IdentitiesOnly yes
    ForwardAgent no
    ConnectTimeout 8
    StrictHostKeyChecking ask
```

### 3. 처음 로그인하기

**팀원 본인 터미널**에서 처음 로그인합니다. 키 암호는 로컬에서만 입력합니다. 호스트 키의 종류와 지문이 담당자가 보낸 값과 일치할 때만 등록합니다. 지문이 다르거나 바뀌었다면 보드 담당자에게 확인하세요. 기존 호스트 기록을 삭제하거나 검사를 끄지 않습니다. [OpenSSH의 호스트 키 확인 설정](https://man.openbsd.org/ssh_config#StrictHostKeyChecking)

```sh
chmod 600 "$HOME/.ssh/config"
ssh momo-jetson
```

접속 후 Jetson 셸에서 `exit`로 팀원 PC로 돌아옵니다. 개인 키, 키 암호, 비밀번호, API 키, 대시보드 연결 번호는 저장소·이슈·Codex 대화에 넣지 않습니다.

## 자동 접속 확인

팀원 PC에서 다음 한 줄을 실행합니다. 키 암호가 필요하면 먼저 본인 SSH 에이전트에 `ssh-add "$HOME/.ssh/id_ed25519_momo"`로 키를 등록합니다. 에이전트를 새로 시작했다면 Codex에도 같은 에이전트가 연결되어야 합니다. [OpenSSH BatchMode](https://man.openbsd.org/ssh_config#BatchMode)는 대화형 입력이 필요한 경우 접속을 중단합니다.

```sh
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 -o ForwardAgent=no momo-jetson 'id -u; uname -m; tr -d "\000" < /proc/device-tree/model; echo; python3 --version'
```

일반 계정의 UID가 0이 아니고, 아키텍처가 `aarch64`이며 보드 모델이 담당자가 알려 준 Orin Nano와 맞는지 확인합니다. Python 3.10 이상이 필요합니다. 대상이 다르거나 확인이 어려우면 설치 전에 멈춥니다.

이제 팀원 PC의 빈 작업 폴더를 Codex로 열어 [첫 작업 프롬프트](CODEX.ko.md)를 붙여 넣으세요. 직접 저장소부터 받으려면 아래 명령을 한 번 실행하고 받은 `dog` 폴더를 Codex에서 엽니다.

```sh
git clone https://github.com/Phjrab/dog.git
cd dog
git rev-parse HEAD
```

## 원격 화면 열기

**부팅 자동 실행을 등록한 Jetson**에서는 [SSH 터널만 여는 방법](AUTOSTART.ko.md#이미-등록된-보드에-접속하기)을 따릅니다. 터널을 닫아도 보드의 서비스는 유지됩니다. [실제 재부팅 결과](qwen-report/README.md#자동-실행과-재부팅-검증)도 확인할 수 있습니다.

### 수동으로 실행하는 보드

[보드 준비](TASKS.ko.md#보드-준비)가 끝난 뒤 진행합니다. 기본 경로는 Jetson의 `~/momo-r7`과 전용 시험 폴더 `~/.momo-r7-lab`입니다. 다른 위치를 선택했다면 아래 명령과 후속 셸에서도 같은 위치를 사용합니다.

**팀원 PC의 개인 터미널**에서 아래 명령으로 SSH 터널과 시뮬레이션을 함께 엽니다. 이 터미널에 일회용 연결 번호가 표시됩니다. 화면을 사용하는 동안 터미널을 유지합니다. [OpenSSH의 로컬 포트 전달 방식](https://man.openbsd.org/ssh#L)을 사용합니다.

```sh
ssh -t -o StrictHostKeyChecking=yes -o ForwardAgent=no -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:8765:127.0.0.1:8765 momo-jetson \
  'umask 077; export MALTESE_HOME="$HOME/.momo-r7-lab"; export MOMO_MODELS="$MALTESE_HOME/models"; cd "$HOME/momo-r7/engineering/v5/software" && test -d "$MALTESE_HOME" && test ! -L "$MALTESE_HOME" && exec sh run-simulation.command'
```

1. 팀원 PC의 별도 브라우저 프로필이나 비공개 창에서 **[http://127.0.0.1:8765/](http://127.0.0.1:8765/)** 를 엽니다. `localhost`나 다른 포트로 바꾸면 [서버의 주소 검사](../../engineering/v5/software/server.py)에서 거절될 수 있습니다.
2. SSH 로그인과 별도로, 방금 표시된 **8자리 번호**를 웹 화면에 직접 입력합니다. 유효 시간은 10분이고 한 번만 사용합니다. 만료되면 두 번째 터미널에서 아래 재발급 명령을 실행합니다.
3. **오늘 → 동작 비교**에서 **시뮬레이션**을 확인하고 **오늘 → 인사 연습**을 누릅니다. [화면 확인 항목](TASKS.ko.md#화면과-동작)을 진행합니다.
4. 끝낼 때 웹에서 **기기 관리 → 이 기기 연결 해제**를 선택하고 시뮬레이션 터미널에서 Ctrl+C를 누릅니다. 위 명령으로 시작한 SSH 연결도 닫힙니다. 별도로 연 SSH 셸은 `exit`로 종료합니다.

```sh
# 만료 시에만 팀원 PC의 개인 터미널에서 실행
ssh -o StrictHostKeyChecking=yes momo-jetson 'export MALTESE_HOME="$HOME/.momo-r7-lab"; cd "$HOME/momo-r7/engineering/v5/software" && test -f "$MALTESE_HOME/home.sqlite3" && .venv/bin/python server.py pair'
```

## 막혔을 때

| 증상 | 확인할 일 |
| --- | --- |
| 시간 초과 또는 연결 거부 | 보드 전원, 현재 주소·포트, 같은 네트워크나 VPN, SSH 서비스 상태를 확인합니다. |
| `Permission denied (publickey)` | 로그인 계정, 공개키 등록 여부, `IdentityFile`, 팀원 PC의 `ssh-add -l`을 확인합니다. 터미널만 된다면 Codex의 실행 환경과 SSH 에이전트를 확인합니다. |
| 호스트 키 경고 | 접속을 중단하고 담당자와 보드에서 직접 읽은 지문을 대조합니다. |
| 포트 사용 중 또는 터널 전달 거부 | PC와 보드의 8765 사용 여부 및 담당자가 허용한 SSH 포트 전달 범위를 확인합니다. 다른 서비스는 종료하지 않습니다. |
| 403 또는 화면이 열리지 않음 | 브라우저 주소와 양쪽 포트, 터미널의 서버 시작 메시지를 확인합니다. 터널이 열려도 서버가 아직 시작되지 않았을 수 있습니다. |
| 번호가 계속 거부됨 | 같은 계정과 시험 폴더에서 새 번호를 발급합니다. `server.py reset`은 전체 기기 연결을 해제하므로 쓰지 않습니다. |

추억과 기기 권한은 [보안 및 데이터 처리](../../engineering/v5/software/SECURITY.ko.md)를 확인하세요. 팀에서 접속을 마치면 담당자가 계정과 등록 키의 유지 여부를 검토합니다.
