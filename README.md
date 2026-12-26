# 양모펠트 말티즈 로봇
실물 크기의 앉은 자세 양모펠트 반려견 로봇. 목 3축 · 꼬리 1축과 카메라 및 터치 입력을 고려한 시제품 검토 자료입니다.

## V5 · MG92B와 Jetson Orin Nano

**첫 B형 시제품은 배터리를 아래로 내리고 Jetson 받침을 7 mm 높인 E1-B′를 권합니다.** 목 피벗과 외형을 유지하면서 팬 위를 비웠습니다. 출력 가능한 등판과 흡기 덕트 한 개, 좌우 배기 덕트 두 개를 추가했습니다. 풍향과 열 성능은 실물로 확인해야 합니다.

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
