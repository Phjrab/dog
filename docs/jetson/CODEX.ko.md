# 팀원용 Codex 프롬프트

**처음에는 1번만 복사하세요.** PC에서 빈 작업 폴더 또는 이미 받은 `dog` 저장소를 Codex로 열고 사용합니다. 아래 예시는 SSH 별칭 `momo-jetson`을 씁니다. 다른 별칭이면 그 문자열만 바꾸세요. 첫 명령은 공개 GitHub 주소에서 시작하므로 미리 저장소를 받을 필요가 없습니다.

[SSH 등록과 처음 로그인](README.ko.md) · [진행 순서와 완료 기준](TASKS.ko.md) · [Google Drive 파일 안내](../../README.md#google-drive-파일-안내)

## 1. 저장소 받기와 Jetson 첫 점검

```text
모모 반려견 로봇 R7을 내 컴퓨터에서 준비하고, SSH로 Jetson Orin Nano에 접속해 첫 설치와 모터 없는 제어 성능 측정까지 진행해 줘.

저장소는 https://github.com/Phjrab/dog.git 이고 SSH 별칭은 momo-jetson이야.
PC에서는 현재 폴더와 dog 하위 폴더의 Git 원격 주소와 작업 상태를 먼저 확인해. 저장소가 없으면 빈 위치에 main을 HTTPS로 clone해. 기존 폴더나 변경 사항을 덮어쓰지 마. 로컬의 기존 작업과 원격 main이 다르면 기존 작업을 보존하고 별도 위치에서 원격 main의 확정된 커밋을 사용해.
AGENTS.md, docs/jetson/README.ko.md, docs/jetson/TASKS.ko.md를 읽고 작업해. 먼저 PC와 Jetson에서 실행할 작업을 구분해 줘.

1. PC에서 ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 -o ForwardAgent=no momo-jetson 으로 읽기 전용 명령을 보내. 담당자가 지정한 일반 계정, Jetson 모델과 aarch64를 확인해. 자동 접속이 안 되면 다른 주소를 임의로 시도하지 말고 SSH 등록, 지문 확인, 키 등록 중 내가 직접 할 단계만 알려 줘. 비밀번호나 개인 키를 대화에 요청하지 마.
2. Jetson에서 Python과 Jetson Linux, JetPack, 메모리, 디스크, 8765 사용 여부를 확인해. PC와 동일한 커밋으로 ~/momo-r7에 전체 저장소를 준비해. 전용 시험 경로는 ~/.momo-r7-lab이고 권한은 0700이야. 이미 있는 경로는 소유자·용도와 상태를 확인하고 기존 설치, 개인 DB와 실행 중인 서비스를 보호해. 모든 원격 셸에서 작업 경로와 MALTESE_HOME, MOMO_MODELS를 명시해.
3. Jetson의 engineering/v5/software에서 설치 전후 preflight.py 결과를 비교해. 새 가상 환경 안에 requirements.txt를 설치하고 pip check, 필수 모듈 확인, motor.py check를 실행해. 사전 진단의 조치와 선택 기능 확인을 구별해. sudo, 시스템 변경이나 기존 서비스 중단이 필요하면 해당 작업은 보류하고 독립적으로 가능한 측정을 계속해.
4. Jetson에서 bench_jetson.py --quick --json으로 확인하고 성공하면 유휴 조건 전체 측정을 3회 진행해. 결과는 보드의 시험 폴더에 따로 보관해. 조회 전과 조회 중의 프레임 완료, 지터 p95, 최대 간격, 누락, 온도와 가용 메모리를 비교해. PC에서 대신 실행한 수치를 Jetson 결과로 쓰지 마.
5. 커밋, 준비된 항목, 실제 측정값, 미실행 항목과 다음 작업을 한국어로 보고해. 준비됐다면 내가 개인 터미널에 붙여 넣을 SSH 터널과 시뮬레이션 시작 명령 하나, 브라우저 주소, 종료 방법을 실제 경로에 맞게 줘. 일회용 연결 번호는 내가 터미널에서 보고 웹에 직접 입력할게.

이번 작업에서는 서보·Pico·USB·카메라·GPIO·마이크와 실제 모터를 사용하지 마. 모델 다운로드, 외부 사진 전송, 유료 API, 포트 공개, GitHub 푸시와 Drive 변경도 하지 마. 인증값과 개인 데이터는 출력이나 보고서에서 제외해.
```

접속 준비 때문에 중단됐다면 [자동 접속 확인](README.ko.md#자동-접속-확인)을 마치고 같은 대화에서 “SSH 키와 지문 등록을 마쳤어. 접속부터 다시 확인하고 1번의 남은 단계만 진행해 줘.”라고 이어가세요.

## 2. 대시보드와 자동 관절 확인

팀원 본인이 [전용 터미널에서 시뮬레이션을 시작](README.ko.md#원격-화면-열기)하고 브라우저에서 로그인한 뒤 사용합니다. 앞선 작업 대화가 없다면 실제로 선택한 시험 경로도 알려 주세요.

```text
모모 R7의 SSH 터널과 대시보드를 열고 기기 연결까지 마쳤어. 이 저장소의 docs/jetson/README.ko.md와 TASKS.ko.md를 읽어 줘. PC에서 http://127.0.0.1:8765/ 와 /api/state의 비로그인 HTTP 상태만 확인하고, SSH 별칭 momo-jetson에서 ~/momo-r7과 MALTESE_HOME=$HOME/.momo-r7-lab이 이번 시험 경로인지 확인해. 기존 서버와 터널은 그대로 유지해.

Jetson의 가상 환경에서 motor.py status 결과 중 mode만 확인해. simulation일 때만 인사 연습, 중립 복귀와 정지, 가상 시선·터치, Tricolor.glb와 Maltese-display.glb의 머리·꼬리 관절을 화면에서 점검해. 예제 파일은 PC 복제본에서 선택해. 화면에 접근할 수 없는 경우에는 내가 눌러야 하는 메뉴와 관찰 기준을 주고 미확인으로 남겨 줘. 연결 번호, 쿠키, 제어 허용값은 읽거나 출력하지 마.

대시보드 사용 조건으로 Jetson에서 전체 벤치를 3회 측정해 유휴 조건과 비교해. PC의 WebGL 렌더링과 Jetson 제어 루프를 구분해. 실제로 확인한 동작, 측정값, 재현 가능한 문제, 추천하는 다음 변경 한 가지를 정리해 줘. 실물 제어, 기기 초기화, 모델 교체 외의 데이터 수정, 외부 사진 전송, 시스템 설정 변경과 푸시는 하지 마.
```

## 3. 로컬 대화와 음성 성능 확인

모델 다운로드와 실행기 설치 범위를 결정한 뒤 사용합니다. 첫 줄의 두 선택값은 기본적으로 꺼져 있습니다. 모델 파일을 별도로 받아 두었다면 보드 내 시험용 폴더만 알려 주세요.

```text
모델 다운로드 허용 = 아니요. 마이크 사용 허용 = 아니요.
모모 R7의 로컬 대화 성능을 확인해 줘. SSH 별칭은 momo-jetson, Jetson 작업 폴더는 ~/momo-r7/engineering/v5/software야. docs/jetson/TASKS.ko.md와 engineering/v5/software/LOCAL.ko.md를 읽고 앞선 시험용 계정과 경로를 확인해. 각 원격 셸에서 MALTESE_HOME=$HOME/.momo-r7-lab, MOMO_MODELS=$MALTESE_HOME/models를 순서대로 export해.

실행기, 모델 파일의 SHA-256, 메모리와 저장 공간부터 점검해. 파일이 없으면 첫 줄에서 허용한 범위만 models.py로 설치해. 실행기 설치에 시스템 변경이 필요하면 필요한 패키지와 이유를 알려 줘. 먼저 Qwen3만 실행해 일반 대화에 실제로 사용되는지 확인하고 첫 답변과 후속 답변 지연, 시험 메모의 검색과 삭제 반영, 메모리·온도, 제어 지터 변화를 비교해. 기본 응답과 검색 결과를 모델 응답과 구별해.
음성은 명시적으로 허용한 경우에만 Whisper를 추가하고 내가 버튼을 눌러 녹음하도록 안내해. 외부 API나 개인 앨범은 사용하지 마. 미측정값을 추정하지 말고 작업 목록의 결과 양식에 맞춰 보고해. 기존 서비스를 그대로 유지하고 네가 시작한 임시 모델 서버만 정리해. 실물 제어와 공개 저장소 변경은 하지 마.
```
