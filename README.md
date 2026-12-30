# 모모 · 교체형 반려견 로봇

말티즈를 첫 외장으로 사용하는 Jetson Orin Nano 기반 시제품입니다. 목 3축과 꼬리 1축, 양모 펠트와 4색 프린트 외장, 분리형 머리·몸통·꼬리를 설계하고 로컬 교감 기능을 구현했습니다.

## 모터 1안과 2안 비교

**현재 시제품은 2안 E1-B′ R2입니다.** 목 3축과 꼬리 1축의 서보 비용을 1안보다 **315,260원(74.5%)** 줄입니다. 모터가 실제로 어느 위치까지 움직였는지 제어기에서 읽어야 한다면 1안을 검토하세요.

| 비교 항목 | 1안 · M1 다이나믹셀 | 2안 · E1 MG92B |
| --- | --- | --- |
| **4축 서보 합계** | **423,060원** · 2축 모듈 1개 + 1축 모듈 2개 | **107,800원** · 같은 서보 4개 |
| 목 끄덕임·기울임 | [2XC430-W250-T](https://www.devicemart.co.kr/goods/view?no=13201612) 1개 × 266,200원 | [TowerPro MG92B](https://www.devicemart.co.kr/goods/view?no=15819780) 2개 × 26,950원 |
| 목 좌우 회전 | [XL330-M288-T No.4](https://www.devicemart.co.kr/goods/view?no=16060016) 1개 × 78,430원 | MG92B 1개 × 26,950원 |
| 꼬리 흔들기 | [XL330-M288-T No.6](https://www.devicemart.co.kr/goods/view?no=16060018) 1개 × 78,430원 | MG92B 1개 × 26,950원 |
| 전원·제어 | 12 V와 5 V 분리 · TTL 시리얼 통신 | 5 V 서보 전원 · Pico로 PWM 4채널 제어 |
| 장점 | [2XC430](https://emanual.robotis.com/docs/en/dxl/x/2xc430-w250/#present-position132)과 [XL330](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/#present-position132)의 위치를 읽어 목표값과 비교할 수 있습니다. | 예비 서보 하나를 어느 축에나 쓸 수 있습니다. 현재 [제어 코드](engineering/v5/software/drive/README.ko.md)와 [Pico 펌웨어](engineering/v5/software/firmware/README.ko.md)가 이 구성 기준입니다. |
| 단점 | 초기 비용이 높고 전원 두 종류와 다이나믹셀용 통신 연동이 필요합니다. | 화면은 목표 각도를 표시합니다. 실제 각도 측정에는 별도 센서가 필요하고 목 기어의 유격도 검증해야 합니다. |
| **B′ 조립 파일** | [M1-B′ STEP](engineering/v5/layout/M1-BP.step) · [3D 모델 GLB](engineering/v5/layout/M1-BP.glb) | [E1-B′ R2 STEP](engineering/v5/revision/E1-BP-R2.step) · [3D 모델 GLB](engineering/v5/revision/E1-BP-R2.glb) · [Blender](engineering/v5/revision/E1-BP-R2.blend) |
| 설계·구매 자료 | [M1 설계](engineering/v5/README.ko.md) · [B′ 배치](engineering/v5/layout/README.ko.md) · [단가표](engineering/v5/design/servos.csv) | [R2 설계](engineering/v5/revision/README.ko.md) · [단가표](engineering/v5/economy/electrical/stock.csv) · [구매 엑셀](engineering/v5/purchase/BOM.ko.xlsx) |

축별 모델명 링크는 디바이스마트 구매 페이지로 연결됩니다. 2026년 12월 30일에 확인한 부가세 포함 판매가이며 배송비, 전원부, 제어기, 기어와 체결구 비용은 별도입니다.

두 조립 파일은 모두 배터리가 Jetson 아래에 있는 B′ 배치입니다. 실물 모터 구동은 아직 검증 전입니다. [구동 방식 비교 이미지](engineering/v5/economy/view/compare.png)

- **1안 구매 전** — No.4·No.6은 Reachy Mini용 암이 포함된 상품입니다. 설계에 쓰는 표준 혼과 아이들러의 동봉 여부를 확인하세요.
- **2안 구매 전** — [구매표](engineering/v5/purchase/README.ko.md)의 2C 한 개로 먼저 고정 탭과 출력축을 실측하세요. 2D 세 개는 추가 구매분입니다. [두 안의 전원·신호 배선](engineering/v5/economy/electrical/README.ko.md)은 호환되지 않습니다.

## 팀원 PC에서 Codex로 Jetson 작업하기

**[① SSH 접속 준비](docs/jetson/README.ko.md) · [② 복사해서 쓰는 Codex 프롬프트](docs/jetson/CODEX.ko.md) · [③ 실기 작업 목록과 결과 기록](docs/jetson/TASKS.ko.md)**

팀원 PC에서 `ssh momo-jetson`으로 로그인할 수 있으면 빈 작업 폴더를 Codex로 열고 **1번 프롬프트**를 붙여 넣으세요. 저장소를 내려받고 Jetson에 같은 버전을 준비한 뒤, 모터 없이 제어 성능을 측정합니다. [SSH 터널로 대시보드 열기](docs/jetson/README.ko.md#원격-화면-열기)까지는 Drive 권한이나 별도 부품이 필요 없습니다.

## 다운로드와 첫 실행

**[Google Drive 전체 폴더](https://drive.google.com/drive/folders/1eohBF38O-IA2cue3doIUzDpfNbP5axtd)** · [Orin 조립 STEP](#orin-조립-step) · [대화·음성 모델](#로컬-대화와-음성-입력) · [이전 배포본](#이전-배포본) · [파일 검증](#다운로드-검증)

처음에는 **[Momo-R7.zip](https://drive.google.com/file/d/1IGkXUQk4V5tpdk38WLt3Gg8fFfb9LEzy/view) (197 MB)** 하나로 시작하세요. 설계 자료, 대시보드, 관절 시뮬레이터와 예제 강아지가 들어 있습니다. 압축을 모두 풀고 `Momo-R7/START.ko.md`를 열면 각 자료로 이동할 수 있습니다.

> Drive는 접근 권한이 있는 Google 계정으로 열 수 있습니다. 권한이 없어도 이 저장소의 **Code → Download ZIP**을 선택해 압축을 풀면 같은 동작 예제와 대시보드를 사용할 수 있습니다.

아래 경로는 `Momo-R7` 또는 저장소의 최상위 폴더를 기준으로 합니다.

1. **설치 없이 관절 보기** — `engineering/v5/software/static/paired.html`을 WebGL 2 브라우저에서 엽니다. **내 GLB 열기**에서 `engineering/v5/software/examples/Tricolor.glb` 또는 내 강아지 GLB를 선택하고 귀가 인사와 꼬리 흔들기를 재생합니다. Jetson과 AI 모델 없이도 볼 수 있습니다.
2. **Jetson에서 대시보드 시작하기** — Python 3.10 이상에서 아래 명령을 실행합니다. 처음 설치할 때는 인터넷 연결이 필요합니다.

```sh
cd engineering/v5/software
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh run-simulation.command
```

같은 기기에서 [모모 열기](http://127.0.0.1:8765/)로 접속해 터미널의 일회용 번호를 입력합니다. **오늘 → 인사 연습**에서 모터 없이 동작을 확인하고, 종료할 때는 터미널에서 Ctrl+C를 누릅니다.

## R7 · 사진으로 만든 강아지 움직여 보기

[내 강아지 3D에서 관절 맞추기](engineering/v5/software/RIG.ko.md) · [삼색 강아지 예제](engineering/v5/software/examples/Tricolor.glb) · [동작 연습실](engineering/v5/software/static/paired.html)

사진으로 생성한 모델과 직접 불러온 GLB에 목과 꼬리 관절을 붙입니다. **내 강아지 3D → 움직여 보기**에서 미리 확인하고 **로봇과 비교**로 두 모델을 동시에 볼 수 있습니다. 방향이나 중심점이 맞지 않으면 관절 조정에서 수정합니다.

## 로봇과 화면 속 강아지의 동작 비교

**Jetson 하나로 먼저 시험할 수 있습니다.** [실행과 사용법](engineering/v5/software/README.ko.md)에 따라 시뮬레이션을 켜고 ‘오늘 → 인사 연습’을 눌러 보세요. ‘동작 비교’에서 R2 로봇과 화면 속 강아지가 같은 네 관절의 목표 각도를 받아 움직입니다. 실물 USB에 연결하면 제어기가 수신을 확인한 명령을 표시합니다. 실제 각도 측정은 센서가 필요합니다.

![시뮬레이션에서 귀가 인사 중인 설계 모델과 화면 속 강아지](engineering/v5/software/sync-r6.png)

[60초 시연 영상의 파트별 캡처](docs/video/momo-demo-60s/) · [동작 비교 영상](engineering/v5/software/greeting-r6.mp4) · [동기화 원리와 검증](engineering/v5/software/SYNC.ko.md) · [표정과 생활 리듬](engineering/v5/software/LIFE.ko.md) · [추억 속 장소](engineering/v5/software/PLACES.ko.md) · [휴대폰 화면](engineering/v5/software/mobile-r6.png)

동작 연습실에서 여섯 동작과 내부 구조를 확인하고, 원하는 순간에 멈추거나 0.25배속으로 돌려 볼 수 있습니다.

## 반려견 사진과 사계절

**오늘 → 그림 바꾸기**에서 사진 1~6장을 고르고 가장 마음에 드는 자세를 선택합니다. 기본 방식은 기기 안에서 배경을 분리하고, 다른 사진의 털색을 참고해 기준 사진을 그림으로 만듭니다. 이 그림에 Jetson의 달과 시각에 맞는 풍경 16가지가 번갈아 나타납니다.

![로컬에서 만든 그림을 봄 아침, 여름 낮, 가을 저녁, 겨울 밤에 적용한 화면](engineering/v5/software/seasons-r5.png)

[사진 선택과 적용](engineering/v5/software/cover-r5.png) · [대시보드](engineering/v5/software/home-r5.png) · [두 자세와 사계절 예제](engineering/v5/software/examples/season.html) · [선택형 유료 일러스트](engineering/v5/software/portrait_api.ko.md)

예시용으로 생성한 반려견 사진 두 장을 사용했습니다. 저장소를 내려받아 `engineering/v5/software/examples/season.html`을 브라우저에서 열면 예시의 자세와 풍경을 바꿔 볼 수 있습니다.


[**첫 실행과 사용법**](engineering/v5/software/README.ko.md) · [휴대폰](engineering/v5/software/mobile-r5.png) · [추억 앨범](engineering/v5/software/album-r4.png) · [조용한 시간](engineering/v5/software/settings-r4.png) · [시험 결과](engineering/v5/software/CHECKS.ko.md)

사진과 글을 모아 두고, 하트를 누른 추억을 다시 열거나 매년 함께한 날을 기념합니다. 자동으로 추억을 꺼내는 기능은 끌 수 있습니다. 달 모양을 눌러 밤에 자동 동작과 읽어주기를 쉬도록 설정합니다.

## Jetson만 있을 때 시작하기

**[첫 실행부터 조립까지](engineering/v5/R3.ko.md)** · [구매 엑셀](engineering/v5/purchase/BOM.ko.xlsx) · [가격과 판매 링크](engineering/v5/purchase/README.ko.md) · [4색 외장 출력](engineering/v5/universal/R2-Maltese-4color.zip) · [U1 하우징과 맞춤부](engineering/v5/universal/README.ko.md)

[대화와 추억](engineering/v5/software/LOCAL.ko.md) · [시선과 터치](engineering/v5/software/senses/README.ko.md) · [보안과 권한](engineering/v5/software/SECURITY.ko.md) · [선택 비전 시험](engineering/v5/software/vision.ko.md)

여러 사진과 영상을 등록하고 직접 쓴 설명을 바탕으로 이야기를 나눕니다. 기본 대화는 Jetson에서 처리합니다. 사진을 3D로 바꾸는 외부 서비스는 별도 키와 전송 동의가 있어야 사용할 수 있습니다. 실물 모터는 검증 전이며 기본 실행은 시뮬레이션입니다.

![기념일과 좋아하는 추억을 등록한 오늘 화면](engineering/v5/software/home-r4.png)

## R2 · Jetson Orin Nano와 MG92B 네 축

[**R2 설계 검토와 조립 STEP**](engineering/v5/revision/README.ko.md) · [Jetson 모터 제어](engineering/v5/software/drive/README.ko.md) · [Pico 펌웨어](engineering/v5/software/firmware/README.ko.md) · [대시보드](engineering/v5/software/README.ko.md)

시제품 기준은 **E1-B′ R2**입니다. 목 기어와 꼬리 4절 링크, Jetson 가드 클립과 서보 고정구를 개선했습니다. 내려받은 뒤 [3D 동작 화면](engineering/v5/software/static/r2.html)을 브라우저에서 열면 6개 동작의 각도와 예시 PWM을 확인할 수 있습니다.

![말티즈 R2 절개와 구동 미리보기](engineering/v5/revision/preview.png)

[시뮬레이션으로 먼저 실행](#다운로드와-첫-실행)하세요. 실물 모터 시험은 아직 진행하지 않았습니다. Pico는 외부 지그를 사용하고, 피니언과 혼 결합, 전류 제한, 물리 차단과 축별 보정 시험을 마친 뒤 구동해야 합니다.

## 기존 V5 · E1 배치와 냉각

E1-B′는 배터리를 아래로 내리고 Jetson 받침을 7 mm 높였습니다. 목 피벗과 외형을 유지하면서 팬 위를 비웠습니다. 출력 가능한 등판과 흡기 덕트 한 개, 좌우 배기 덕트 두 개를 추가했습니다. 풍향과 열 성능은 실물로 확인해야 합니다.

[저가형 E1 설계와 조립 STEP](engineering/v5/economy/README.ko.md) · [B와 B′ 단면 비교](engineering/v5/layout/README.ko.md) · [Jetson 원본 적용과 덕트 3MF](engineering/v5/thermal/README.ko.md) · [B0520 얼굴 옵션](engineering/v5/optics/README.ko.md) · [개발 방식과 자료 조사](docs/modeling/README.ko.md)

![Jetson 흡배기 설계](engineering/v5/thermal/view/airflow.png)

## V5 교체형 시제품

[설계 비교와 사용법](engineering/v5/README.ko.md) · [모듈별 CAD](engineering/v5/modules/README.ko.md) · [외장 3MF](engineering/v5/shell/README.ko.md) · [동작 영상](engineering/v5/outputs/greeting.mp4) · [관리 화면](engineering/v5/software/README.ko.md)

저장소를 내려받은 후 [review.html](engineering/v5/review.html)을 브라우저에서 열면 각 설계의 단면과 움직임을 함께 볼 수 있습니다. 실물 제작 전 검토용이며 기어·전원 보호·열과 조립 공차 시험이 남아 있습니다.

![머리, 몸통, 꼬리 공통 모듈](engineering/v5/modules/view/exploded.png)

## Google Drive 파일 안내

소스 코드, 설계 변경 이력, 조립 문서는 GitHub에서 관리합니다. 대용량 통합 ZIP, Jetson 보드 형상이 포함된 STEP, 로컬 AI 모델은 비공개 Google Drive에 보관합니다. 새 버전을 배포할 때는 이전 ZIP을 보존하고 이 안내의 파일 링크, 사용법과 Drive의 검증 목록을 함께 갱신합니다.

### Orin 조립 STEP

[Orin 조립 STEP 폴더](https://drive.google.com/drive/folders/13Ia64xHn0JTe-FxaGatCvk1mx_x4b7UP)에서 검토할 버전 하나를 받으세요. FreeCAD 등에서 **파일 → 열기**로 불러온 뒤 단위를 mm로 확인하고 단면 보기로 내부 배치를 살펴봅니다.

| 파일 | 용도와 확인할 부분 |
| --- | --- |
| [Maltese-R2-Orin.step](https://drive.google.com/file/d/1RioShh_fX4jyBozT-owL22vnIeUdY2KN/view) · 170 MB | **현재 기구 기준**입니다. Jetson 가드 클립, 서보 고정구, 목 기어와 꼬리 4절 링크를 [R2 조립 문서](engineering/v5/revision/README.ko.md)와 대조합니다. |
| [Maltese-E1-BP-Orin.step](https://drive.google.com/file/d/1zGN5ahoCImH6QvOyzMCqh11DHWHLZdyV/view) · 161 MB | 기존 B′ 배치와 비교할 때 엽니다. Jetson 아래의 배터리, 앞쪽 전원·PWM 보드와 [등 흡기·좌우 배기 경로](engineering/v5/thermal/README.ko.md)를 확인합니다. |

두 조립체는 NVIDIA 보드 형상을 포함한 개인 검토용 자료입니다. GitHub에는 [공개용 R2 조립체](engineering/v5/revision/E1-BP-R2.step)와 [보드 형상 재현 절차](engineering/v5/thermal/oem/README.ko.md)가 있습니다. 외장을 출력할 때는 [4색 외장 파일](engineering/v5/universal/R2-Maltese-4color.zip)을 사용하세요.

### 로컬 대화와 음성 입력

[모델 폴더](https://drive.google.com/drive/folders/1K5BKd3EhgozkitVPJWy08i9pqUYT8u6p) 이름은 `Momo-R3-Models`이며 R7에서도 같은 두 모델을 사용합니다. 기본 동작 시뮬레이션에는 모델이 필요 없습니다.

| 파일 | 용도와 사용법 |
| --- | --- |
| [Qwen3-1.7B-Q4_K_M.gguf](https://drive.google.com/file/d/1GAat0z1XTXxqNcNhkC686BlYpv3QDhgT/view) · 1.28 GB | `llama-server`로 실행하는 로컬 대화 모델입니다. 일상 대화에 짧게 답하고, 추억을 꺼낼 때는 기록에 어울리는 감정 유형을 고릅니다. |
| [ggml-base.bin](https://drive.google.com/file/d/1MIrGxmJl7qeopKi4cNImu1KmUX49hkq1/view) · 148 MB | 다국어 Whisper Base입니다. 대시보드에서 **음성 입력**을 누르면 `whisper-cli`가 녹음한 말을 글로 바꿉니다. |
| [README.ko.md](https://docs.google.com/document/d/1e4qchSG54E4DTuUwc0KYg9wZX7Locy80/edit) | 모델 출처와 설치 경로를 확인합니다. 다른 경로에 보관하려면 두 터미널에서 `MOMO_MODELS`를 같은 폴더로 지정합니다. |
| [SHA256SUMS.txt](https://drive.google.com/file/d/1VG0xyksRLq2zxBUw6JIzqBAHw-q6_Fgr/view) | 이 폴더의 모델 2개만 검사합니다. 아래 첫 명령에서 사용합니다. |
| [Qwen-LICENSE.txt](https://drive.google.com/file/d/1pW16YzHVNMwD7i-_7N2SLBFBIEPzUSh6/view) | Qwen 모델의 Apache 2.0 라이선스입니다. 모델을 활용하거나 배포하기 전에 확인합니다. |
| [Whisper-LICENSE.txt](https://drive.google.com/file/d/1RoTmPK7li_VDlhIDr31G-13WuZrFNXlJ/view) | Whisper 모델의 MIT 라이선스와 저작권 고지입니다. 모델을 복사할 때 함께 보관합니다. |

**설치** — Jetson에서 모델 폴더 전체를 내려받아 압축을 풉니다. `Momo-R3-Models` 안에서 아래 명령을 실행하면 검증을 통과한 두 파일을 기본 경로에 복사합니다.

```sh
sha256sum -c SHA256SUMS.txt &&
mkdir -p "$HOME/.local/share/momo-models" &&
cp Qwen3-1.7B-Q4_K_M.gguf ggml-base.bin "$HOME/.local/share/momo-models/"
```

**실행** — [첫 실행](#다운로드와-첫-실행)에서 가상 환경을 만들고 [로컬 설치 안내](engineering/v5/software/LOCAL.ko.md)에 따라 `llama-server`와 음성 입력용 `whisper-cli`, `ffmpeg`를 준비합니다. Drive에서 받은 모델은 다시 내려받을 필요가 없습니다. 두 터미널 모두 `engineering/v5/software`에서 시작합니다.

1. 첫 터미널에서 `.venv/bin/python models.py check`로 두 파일의 `OK`를 확인한 뒤 `.venv/bin/python models.py serve`를 실행해 둡니다.
2. 두 번째 터미널에서 `sh run-simulation.command`를 실행하고 [대시보드](http://127.0.0.1:8765/)에서 대화를 시작합니다. 이미 실행 중이라면 화면을 새로고침합니다. 음성 입력을 처음 설정했다면 `whisper-cli`가 설정된 터미널에서 대시보드를 다시 시작하세요.

### 이전 배포본

[이전 배포본 폴더](https://drive.google.com/drive/folders/1fMSd-MLCq_R_7xCjGEfHQ2wwcy5565j7)에서 비교할 버전만 내려받아 별도 폴더에 풉니다. R2~R6은 각 폴더의 `START.ko.md`에 실행 순서가 있습니다. 표의 경로는 각 ZIP 안의 최상위 폴더 기준입니다.

| 파일 | 이 버전에서 확인할 내용 | 처음 열 파일 |
| --- | --- | --- |
| [Momo-R6.zip](https://drive.google.com/file/d/1GClBIaJhO8UXz0byofoBVc94nKK9yl_v/view) | 로봇과 화면 속 강아지의 4축 동작 비교 | `engineering/v5/software/static/paired.html` |
| [Momo-R5.zip](https://drive.google.com/file/d/1Z12O4i_daZTqKdFpzjStA3ty39HwfeQl/view) | 반려견 사진 기반 그림과 시간대·계절별 배경 | `engineering/v5/software/examples/season.html` |
| [Momo-R4.zip](https://drive.google.com/file/d/1Rh0TugSKS1e1lmHm2vkLAhfy8zs7cBpT/view) | 추억 앨범, 기념일, 조용한 시간 설정 | `engineering/v5/software/README.ko.md` |
| [Momo-R3.zip](https://drive.google.com/file/d/1HKhHcLZpbQQ_uIn8LCmE_7kIziSLORVH/view) | 로컬 대화 설치와 추억 등록, 부품 구매 목록 | `engineering/v5/software/LOCAL.ko.md`, `engineering/v5/purchase/BOM.ko.xlsx` |
| [Maltese-R2.zip](https://drive.google.com/file/d/1gHo-zgB_BJOLzcCFg7rH5A1xgxaSYii2/view) | 말티즈 목 3축과 꼬리 링크 동작 | `engineering/v5/software/static/r2.html` |
| [Maltese-V5-E1-BP.zip](https://drive.google.com/file/d/1-Ylk3jCat2VTu-ROuRoF2ZDFH1M76jrK/view) | 초기 프레임, 전원 배치와 냉각 설계 비교 | `README.ko.md`, `review.html` |

### 다운로드 검증

Drive 최상위의 [SHA256SUMS.txt](https://drive.google.com/file/d/1IF1_EDloY1liJ_XhDHYfkJcAtLiumM6v/view)에는 [R7 기준 커밋](https://github.com/Phjrab/dog/commit/80c75046283c8fa6fd3ee5a982712acd256f8178)과 파일 15개의 검증값이 들어 있습니다. 전체 폴더를 받았다면 하위 폴더 이름을 유지하고, 개별 배포 ZIP을 풀기 전에 최상위 폴더에서 실행하세요.

- Jetson·Linux에서 `sha256sum -c SHA256SUMS.txt`를 실행합니다.
- macOS에서 `shasum -a 256 -c SHA256SUMS.txt`를 실행합니다.
- R7만 받았다면 `sha256sum Momo-R7.zip` 또는 `shasum -a 256 Momo-R7.zip`의 결과를 아래 값과 비교합니다.

```text
08a643ed0221c9ae8b3813c9f6b3b4d4688410a697953842b49417d3e728fd6e  Momo-R7.zip
```

## 이전 자료

- [V3 설계 보고서](artifacts/v3/Felt-Maltese-V3-Final-Report-KO.pdf) · [부품별 치수 도면집](artifacts/v3/Felt-Maltese-V3-Part-Drawings-KO.pdf)
- [V3 CAD·검증, 보드/꼬리 렌더 및 영상](artifacts/v3/) · [V0](artifacts/v0/) · [V1](artifacts/v1/) · [V2](artifacts/v2/)
- [기존 V3 VM 재검증](artifacts/v3/Felt-Maltese-V3-VM-Recheck.zip)
- [V4 머리–몸통 연결부](engineering/neck-interface-v4/README.ko.md) · [FreeCAD 원본](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.FCStd) · [렌더](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.png) · [ZIP](artifacts/v4/Felt-Maltese-V4-Neck-Interface-and-Checks.zip)

## GitHub에서 V2·V3 원본 ZIP 복원하기

GitHub에서 이 저장소를 클론하거나 **Code → Download ZIP**으로 내려받아 풉니다. 저장소 루트에서 `python restore_archives.py`(Python 3.11 이상, Windows는 `py -3 restore_archives.py`)를 실행하면,
V2 검증 ZIP과 V3 CAD·검증 ZIP의 분할 파일을 합치고 원본 SHA-256 및 ZIP 무결성을 확인합니다.
[ORIGINALS.sha256](ORIGINALS.sha256)은 최초 전달본 16개의 체크섬입니다. V0 ZIP은 분할하지 않았습니다.

V3 도면은 Raspberry Pi 5와 Jetson Orin Nano 교체형 트레이 기준입니다. 두 보드 동시 장착, 제조 승인, 실물 내구 검증을 의미하지 않습니다. NVIDIA 공식 CAD STEP/메시 원본은 재배포하지 않으며 CAD 묶음 안에 출처와 재현 절차가 있습니다.
