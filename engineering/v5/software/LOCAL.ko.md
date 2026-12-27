# Jetson에서 추억과 대화하기

**직접 쓴 설명, 제목, 날짜가 기억의 기준이다.** 사진과 동영상은 함께 꺼내 보는 자료다. 사진을 올렸다는 사실만으로 강아지가 사진 속 사람이나 장소를 안다고 가정하지 않는다. 기억을 지우거나 고치면 다음 질문부터 변경 사항을 적용한다.

[동작 비교와 표정, 사진 일러스트와 배경, 기념일과 야간 설정](README.ko.md)

![표정과 생활에서 기념일을 미리 본 화면](home-r6.png)

## 1. 부품을 사기 전에

Jetson Orin Nano 개발 키트와 Linux, Python 3.10 이상을 기준으로 작성했다. [8GB 개발 키트](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-orin/nano-super-developer-kit/)를 가정했으며 실제 메모리와 JetPack은 먼저 확인한다. 4GB 모델이라면 GUI, 카메라, 대화, 음성 인식을 한 번에 올리지 않고 하나씩 메모리를 확인한다. 아래는 저장소나 Jetson ZIP을 푼 폴더에서 시작한다.

```sh
cd engineering/v5/software
python3 preflight.py
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh run-simulation.command
```

같은 컴퓨터의 [오늘 화면](http://127.0.0.1:8765/)에 터미널의 일회용 번호를 입력한다. 다른 컴퓨터나 휴대폰은 [가정망 HTTPS](README.ko.md)로 연결한다. 이 단계에서는 카메라와 모터를 열지 않는다. 모델이 없어도 추억 검색과 짧은 기본 응답을 쓸 수 있다. 실제 센서를 추가할 때는 [시선·촉각](senses/README.ko.md)을 확인한다.

- **추억 추가**에서 사진과 영상을 한 번에 30개까지 고른다. 공통 설명과 파일별 설명은 합쳐서 480자 이내로 적는다. 개별 설명에는 ‘봄에 제주 협재에서 솜이가 처음으로 모래를 밟았어’처럼 이름·장소·사건을 넣으면 찾기 쉽다.
- 기록은 한 번에 한 파일씩 저장한다. 오류가 난 항목은 확인 후 다시 보낼 수 있다. 원본 바이트가 같으면 건너뛴다. 제목이 비어 있으면 날짜와 유형으로 생성한다. 입력 날짜, 사진 EXIF 촬영일, 브라우저가 제공한 파일 수정일, 등록일 순으로 선택한다. 복사한 파일의 수정일은 촬영일과 다를 수 있다. 저장 후 **수정**에서 고친다.
- **추억 앨범**에서 날짜순으로 보고 월과 형식을 좁힐 수 있다. 이어보기는 사진·메모를 5초씩 보여 주며 동영상은 재생 종료 후 다음 항목으로 넘어간다.
- **대화**에서 ‘제주도에서 뭘 했더라?’처럼 물어본다. 관련 카드가 있으면 원문의 첫 96자와 참고한 카드를 보여 준다. ‘그날은 언제였지?’는 방금 찾은 카드를 가리킨다. ‘함께 이야기하기’를 누르면 현재 카드를 고정한다. ‘대화 지우기’로 풀고 ‘내 추억 참고’를 해제하면 새 대화에서 검색을 멈춘다.
- [한국어 검색 규칙](memory_match.ko.md)은 질문과 제목·메모·날짜를 대조해 관련 기록 한 건을 선택한다. 같은 장소에 여러 기록이 있으면 직접 카드를 선택한다. 빈 설명은 직접 물어보고, 특정 추억을 요청했지만 단서가 맞지 않으면 미발견으로 답한다. 비슷한 표현을 모두 이해하거나 사건의 세부 사실을 추론하지는 못한다.

## 2. 로컬 언어 모델

[Qwen3 1.7B](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF)의 [Q4_K_M 변환본](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/tree/main)을 선택했다. 파일 약 1.28 GB, 문맥 2,048토큰, 병렬 요청 1건, 비사고 모드로 시작한다. 파일 크기 외에 런타임·KV 캐시·그래픽과 센서 메모리도 필요하다. 실기 속도는 미측정이다.

**로컬 설치** — 다음 명령은 전용 폴더에 런타임을 빌드하는 예다. JetPack의 CUDA 도구와 컴파일러를 먼저 확인한다. 테스트한 Mac용 실행 파일은 Jetson에 복사하지 않는다. [llama.cpp CUDA 빌드](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)와 [서버 옵션](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)을 참고한다. 런타임만 설치하고 싶다면 패키지 관리자로 설치한 호환 버전의 실행 경로를 지정해도 된다.

```sh
sudo apt-get install git cmake build-essential python3-venv ffmpeg alsa-utils espeak-ng
mkdir -p "$HOME/.local/src/momo" "$HOME/.local/bin"
R="$HOME/.local/src/momo"
git clone --depth 1 --branch b13721 https://github.com/ggml-org/llama.cpp.git "$R/llama.cpp"
cmake -S "$R/llama.cpp" -B "$R/llama-build" -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON
cmake --build "$R/llama-build" --target llama-server -j 2
export MOMO_LLAMA="$R/llama-build/bin/llama-server"
```

다운로드한 모델 파일 두 개를 `~/.local/share/momo-models/`에 넣거나 다음 설치 명령을 사용한다. `MOMO_MODELS`를 지정하는 경우 모든 터미널에서 동일한 디렉터리로 설정한다. `models.py install`만 모델을 다운로드한다. 모델마다 고정한 리비전과 SHA-256으로 검사한다.

```sh
.venv/bin/python models.py install chat
.venv/bin/python models.py serve
```

두 번째 터미널에서 같은 소프트웨어 디렉터리의 `sh run-simulation.command`를 실행한다. 이미 실행 중이면 오늘 화면을 새로 열어 대화한다. GPU 초기화 실패 시 CPU 빌드는 `-DGGML_CUDA=OFF`, 실행은 `models.py serve --cpu`로 시험한다. 모델 서버는 전용 Unix 소켓을 사용한다. 대화 내용은 외부 생성 API에 보내지 않는다. 종료하려면 각 터미널에서 Ctrl+C를 누른다.

**답변 범위** — 일반 대화는 Qwen이 최대 두 문장으로 응답한다. 브라우저에는 최근 두 차례의 일반 대화만 후속 문맥으로 둔다. 관련된 추억이 있으면 한 건의 제목·날짜·설명을 로컬 모델에 주고 감정 유형을 고르게 한다. 사실은 카드에서 직접 인용하고 짧은 공감 문구를 붙인다. 대화 모델이 원래 설명을 새로 쓰거나 기록을 생성하지 못하게 했다. 과거를 묻지 않는 자유 대화는 잘못된 답이 나올 수 있다. 모델이 꺼져 있거나 답변이 길거나 일부 형식 검사에 실패하면 ‘기본 응답’이라고 표시한다. 모델이 모든 사실을 검증하는 것은 아니다.

## 3. 음성 입력과 스피커

선택 기능이다. [whisper.cpp](https://github.com/ggml-org/whisper.cpp) 다국어 Base 모델 약 148 MB를 사용한다. `.en` 전용 모델은 한국어용으로 사용하지 않는다. 아래 명령은 소프트웨어 폴더에서 실행한다.

```sh
R="$HOME/.local/src/momo"
git clone --depth 1 --branch v1.8.3 https://github.com/ggml-org/whisper.cpp.git "$R/whisper.cpp"
cmake -S "$R/whisper.cpp" -B "$R/whisper-build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$R/whisper-build" --target whisper-cli -j 2
export MOMO_WHISPER="$R/whisper-build/bin/whisper-cli"
.venv/bin/python models.py install speech
.venv/bin/python preflight.py --verify-models
```

- **웹**은 위 환경변수가 설정된 터미널에서 대시보드를 재시작한다. ‘음성 입력’을 눌러 최대 15초간 녹음한다. 로컬 Whisper가 인식한 문장을 확인한 뒤 보낸다. 음성 출력은 [기기 내 한국어 음성](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService)이 있을 때만 사용할 수 있다. 마이크는 로컬호스트 또는 신뢰하는 HTTPS와 브라우저 권한이 필요하다.
- **Jetson 자체 마이크와 스피커**는 `arecord -L`, `aplay -L`에서 입출력 장치를 확인한다. `.venv/bin/python voice.py --seconds 6 --speak`로 실행해 빈 줄에서 Enter를 누르면 6초간 녹음하고 바로 답한다. 장치는 `--device`, 추억 비활성화는 `--no-memory`, 종료는 `/quit`이다. 읽기는 [eSpeak NG의 한국어 음성](https://github.com/espeak-ng/espeak-ng/blob/master/docs/languages.md)을 사용한다. 이 모드는 터미널에 발화와 답변을 표시하므로 공유 화면을 주의한다.
- **사진 설명 시험**은 [Qwen3-VL-2B 후보](vision.ko.md)를 독립적으로 실행한다. 기본 보관함에는 자동으로 쓰지 않는다.

## 4. 여러 각도로 3D 만들기

![말티즈 예제 GLB를 직접 가져온 화면](studio-r3.png)

[생성한 모델의 관절 확인과 동작 비교](RIG.ko.md)

**키 없이 시험**하려면 ‘내 강아지 3D → GLB 불러오기’에서 제공한 Maltese-display.glb를 선택한다. 파일은 통풍 설계 전의 4색 외관에서 가져온 정적 예시다. 애니메이션, 외부 주소, 별도 텍스처 파일이나 필수 압축 확장이 없는 32 MiB 이하의 정적 GLB 2.0 부분집합을 지원한다. 현재 모델 하나를 가족 기기가 공유한다. 새 모델이 준비되면 교체되므로 기존 파일을 먼저 저장한다.

**실제 생성**은 [Meshy 다중 이미지 API](https://docs.meshy.ai/en/api/multi-image-to-3d)에만 연결한다. Jetson의 전용 계정으로 아래 명령을 실행한다. API 키는 명령행이나 웹에 입력하지 않는다.

```sh
.venv/bin/python avatar.py key
.venv/bin/python avatar.py allow
```

1. 숨김 입력창에서 키를 설정한다. `allow`는 연결된 기기 중 한 곳에 10분 내 유료 요청 한 건만 허용한다. 허용을 회수하려면 `avatar.py lock`을 쓴다.
2. 같은 강아지의 사진 1~4장을 고른다. 첫 장은 정면이다. ↑ 버튼으로 순서를 정리하고 사람, 주소, 명찰 등 노출할 수 없는 정보가 없는지 확인한다. 위치 메타데이터를 뺀 사진만 보낸다. 앨범 전체, 이름, 촬영 날짜, 대화 내역은 보내지 않는다.
3. [가격표](https://docs.meshy.ai/en/api/pricing)를 확인하고 동의한 뒤 한 번 요청한다. 기준 옵션은 Meshy 7.5 표준 형상과 2K 텍스처로 조회 당시 30크레딧이다. 화면을 열어 두면 7초마다 진행률을 조회하고 완료된 GLB를 가져와 표시한다.
4. 상태가 불명확하면 `avatar.py status`와 Meshy의 작업 내역을 확인한다. 자동 재결제하지 않는다. 결과 확인을 그만두려면 `avatar.py forget-job`으로 로컬 조회만 해제한다. 외부 과금·작업 취소·원격 삭제는 서비스에서 각각 확인한다. 앱의 로컬 삭제는 외부 데이터에 영향을 주지 않는다.

생성된 형상은 외관 검토용이다. U1 하우징과 연결하려면 실물 치수, 내부 공간, 벽 두께, 배선과 열, 관절 간섭을 별도로 검토한다. [보안과 보관 방식](SECURITY.ko.md)도 확인한다.
