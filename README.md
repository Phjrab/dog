# 양모펠트 말티즈 로봇
실물 크기의 앉은 자세 양모펠트 반려견 로봇. 목 3축 · 꼬리 1축과 카메라 및 터치 입력을 고려한 시제품 검토 자료입니다.

- [V3 설계 보고서](artifacts/v3/Felt-Maltese-V3-Final-Report-KO.pdf) · [부품별 치수 도면집](artifacts/v3/Felt-Maltese-V3-Part-Drawings-KO.pdf)
- [V3 CAD·검증, 보드/꼬리 렌더 및 영상](artifacts/v3/) · [V0](artifacts/v0/) · [V1](artifacts/v1/) · [V2](artifacts/v2/)
- [기존 V3 VM 재검증](artifacts/v3/Felt-Maltese-V3-VM-Recheck.zip)
- [V4 머리–몸통 연결부](engineering/neck-interface-v4/README.ko.md) · [FreeCAD 원본](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.FCStd) · [렌더](engineering/neck-interface-v4/Maltese-Neck-Interface-V4.png) · [ZIP](artifacts/v4/Felt-Maltese-V4-Neck-Interface-and-Checks.zip)

## 원본 ZIP 내려받기
GitHub에서 이 저장소를 클론하거나 **Code → Download ZIP**으로 내려받아 풉니다. 저장소 루트에서 `python restore_archives.py`(Python 3.11 이상, Windows는 `py -3 restore_archives.py`)를 실행하면,
V2 검증 ZIP과 V3 CAD·검증 ZIP의 분할 파일을 합치고 원본 SHA-256 및 ZIP 무결성을 확인합니다.
[ORIGINALS.sha256](ORIGINALS.sha256)은 최초 전달본 16개의 체크섬입니다. V0 ZIP은 분할하지 않았습니다.

V3 도면은 Raspberry Pi 5와 Jetson Orin Nano 교체형 트레이 기준입니다. 두 보드 동시 장착, 제조 승인, 실물 내구 검증을 의미하지 않습니다. NVIDIA 공식 CAD STEP/메시 원본은 재배포하지 않으며 CAD 묶음 안에 출처와 재현 절차가 있습니다.
