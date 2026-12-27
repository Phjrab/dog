# 모모 · 교체형 반려견 로봇

말티즈를 첫 외장으로 사용하는 Jetson Orin Nano 기반 시제품입니다. 목 3축과 꼬리 1축, 양모 펠트와 4색 프린트 외장, 분리형 머리·몸통·꼬리를 설계하고 로컬 교감 기능을 구현했습니다.

## R7 · 사진으로 만든 강아지 움직여 보기

[내 강아지 3D에서 관절 맞추기](engineering/v5/software/RIG.ko.md) · [삼색 강아지 예제](engineering/v5/software/examples/Tricolor.glb) · [동작 연습실](engineering/v5/software/static/paired.html)

사진으로 생성한 모델과 직접 불러온 GLB에 목과 꼬리 관절을 붙입니다. **내 강아지 3D → 움직여 보기**에서 미리 확인하고 **로봇과 비교**로 두 모델을 동시에 볼 수 있습니다. 방향이나 중심점이 맞지 않으면 관절 조정에서 수정합니다.

## 로봇과 화면 속 강아지의 동작 비교

**Jetson 하나로 먼저 시험할 수 있습니다.** [실행과 사용법](engineering/v5/software/README.ko.md)에 따라 시뮬레이션을 켜고 ‘오늘 → 인사 연습’을 눌러 보세요. ‘동작 비교’에서 R2 로봇과 화면 속 강아지가 같은 네 관절의 목표 각도를 받아 움직입니다. 실물 USB에 연결하면 제어기가 수신을 확인한 명령을 표시합니다. 실제 각도 측정은 센서가 필요합니다.

![시뮬레이션에서 귀가 인사 중인 설계 모델과 화면 속 강아지](engineering/v5/software/sync-r6.png)

[동작 비교 영상](engineering/v5/software/greeting-r6.mp4) · [동기화 원리와 검증](engineering/v5/software/SYNC.ko.md) · [표정과 생활 리듬](engineering/v5/software/LIFE.ko.md) · [추억 속 장소](engineering/v5/software/PLACES.ko.md) · [휴대폰 화면](engineering/v5/software/mobile-r6.png)

설치 없이 보려면 저장소를 내려받아 `engineering/v5/software/static/paired.html`을 브라우저로 여세요. 여섯 동작과 내부 구조를 확인하고, 원하는 순간에 멈추거나 0.25배속으로 돌려 볼 수 있습니다.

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

모터 없이 먼저 실행하세요. Python 3.10 이상이 필요합니다. 터미널의 일회용 연결 번호를 [기기 관리](http://127.0.0.1:8765/#devices)에 입력합니다.

```sh
cd engineering/v5/software
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run-simulation.command
```

실물 모터 시험은 아직 진행하지 않았습니다. Pico는 외부 지그를 사용하고, 피니언과 혼 결합, 전류 제한, 물리 차단과 축별 보정 시험을 마친 뒤 구동해야 합니다.

## 기존 V5 · E1 배치와 냉각

E1-B′는 배터리를 아래로 내리고 Jetson 받침을 7 mm 높였습니다. 목 피벗과 외형을 유지하면서 팬 위를 비웠습니다. 출력 가능한 등판과 흡기 덕트 한 개, 좌우 배기 덕트 두 개를 추가했습니다. 풍향과 열 성능은 실물로 확인해야 합니다.

[저가형 E1 설계와 조립 STEP](engineering/v5/economy/README.ko.md) · [B와 B′ 단면 비교](engineering/v5/layout/README.ko.md) · [Jetson 원본 적용과 덕트 3MF](engineering/v5/thermal/README.ko.md) · [B0520 얼굴 옵션](engineering/v5/optics/README.ko.md) · [개발 방식과 자료 조사](docs/modeling/README.ko.md)

![Jetson 흡배기 설계](engineering/v5/thermal/view/airflow.png)

## V5 교체형 시제품

[설계 비교와 사용법](engineering/v5/README.ko.md) · [모듈별 CAD](engineering/v5/modules/README.ko.md) · [외장 3MF](engineering/v5/shell/README.ko.md) · [동작 영상](engineering/v5/outputs/greeting.mp4) · [관리 화면](engineering/v5/software/README.ko.md)

저장소를 내려받은 후 [review.html](engineering/v5/review.html)을 브라우저에서 열면 각 설계의 단면과 움직임을 함께 볼 수 있습니다. 실물 제작 전 검토용이며 기어·전원 보호·열과 조립 공차 시험이 남아 있습니다.

![머리, 몸통, 꼬리 공통 모듈](engineering/v5/modules/view/exploded.png)

## 이전 자료

- [V3 설계 보고서](artifacts/v3/Felt-Maltese-V3-Final-Report-KO.pdf) · [부품별 치수 도면집](artifacts/v3/Felt-Maltese-V3-Part-Drawings-KO.pdf)
- [V3 CAD·검증, 보드/꼬리 렌더 및 영상](artifacts/v3/) · [V0](artifacts/v0/) · [V1](artifacts/v1/) · [V2](artifacts/v2/)
- [기존 V3 VM 재검증](artifacts/v3/Felt-Maltese-V3-VM-Recheck.zip)
- [V4 머리–몸통 연결부](engineering/neck-interface-v4/README.ko.md) · [FreeCAD 원본](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.FCStd) · [렌더](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.png) · [ZIP](artifacts/v4/Felt-Maltese-V4-Neck-Interface-and-Checks.zip)

## 원본 ZIP 내려받기
GitHub에서 이 저장소를 클론하거나 **Code → Download ZIP**으로 내려받아 풉니다. 저장소 루트에서 `python restore_archives.py`(Python 3.11 이상, Windows는 `py -3 restore_archives.py`)를 실행하면,
V2 검증 ZIP과 V3 CAD·검증 ZIP의 분할 파일을 합치고 원본 SHA-256 및 ZIP 무결성을 확인합니다.
[ORIGINALS.sha256](ORIGINALS.sha256)은 최초 전달본 16개의 체크섬입니다. V0 ZIP은 분할하지 않았습니다.

V3 도면은 Raspberry Pi 5와 Jetson Orin Nano 교체형 트레이 기준입니다. 두 보드 동시 장착, 제조 승인, 실물 내구 검증을 의미하지 않습니다. NVIDIA 공식 CAD STEP/메시 원본은 재배포하지 않으며 CAD 묶음 안에 출처와 재현 절차가 있습니다.
