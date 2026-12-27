# 반려견 사진에서 배경 분리하기

[cutout.py](cutout.py)의 `mask(image)`는 RGB 사진을 입력받아 원래 크기의 흑백 마스크를 반환한다. 흰색은 사진에서 두드러진 피사체이고 검은색은 배경이다. 모델은 견종이나 개체의 신원을 판별하지 않는다. 한 마리의 모습이 충분히 크게 보이고 배경과 털색이 구별되는 사진을 권장한다. 사람이 함께 나온 사진은 사람도 피사체에 포함될 수 있다.

### 기기 안에서 처리하는 범위

- [U²-NetP](cutout_assets/u2netp.onnx) 파일을 설치 묶음에 포함했다. 네트워크나 외부 API 키를 사용하지 않는다. 처음 사용할 때 파일 크기와 SHA-256을 검증한 뒤 검증한 메모리에서 그래프를 연다.
- 입력은 최대 1,600만 화소, 한 변 8,192픽셀까지 허용한다. 모델에는 320 × 320 RGB를 전달하고 출력의 첫 번째 결합 마스크를 원래 비율로 확대한다. 강도가 거의 일정한 예측은 배경 잡음이 과하게 강조되지 않도록 대비를 늘리지 않는다.
- 웹 작업자 하나에서 추론을 한 번에 하나만 처리한다. 모델을 처음 불러올 때 해당 프로세스의 OpenCV 스레드를 최대 2개로 제한한다. 모터 서비스의 카메라는 별도 프로세스에서 작동한다.
- DNN을 지원하는 OpenCV, NumPy, Pillow가 필요하다. 파일이나 실행 환경에 문제가 있으면 `cutout.Unavailable` 예외로 알린다. `python3 -B -m unittest -v test_cutout`에서 추론 검사가 건너뛰어지면 현재 Python의 OpenCV와 NumPy 설치를 확인한다. Mac CPU에서 OpenCV 4.13으로 확인했으며 Jetson 실기 시험은 별도로 진행한다.

### 출처와 파일 확인

[U²-Net 원본](https://github.com/xuebinqin/U-2-Net) 개발자가 [코드와 공개 모델에 같은 라이선스가 적용됨](https://github.com/xuebinqin/U-2-Net/issues/208#issuecomment-847883906)을 설명했다. 프로젝트는 [Apache 2.0](cutout_assets/LICENSE-U2Net.txt)을 사용한다. 원저자가 별도로 언급한 [DUTS 학습 데이터](https://github.com/xuebinqin/U-2-Net/issues/208#issuecomment-848093240)는 포함하지 않는다. 상용 배포 전에는 해당 데이터의 이용 조건도 확인한다.

[rembg에서 배포한 ONNX](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx)를 변경 없이 포함했다. [공개된 검증값](https://github.com/danielgatis/rembg/blob/main/rembg/sessions/u2netp.py)과 대조했다. [출처 및 SHA-256](cutout_assets/NOTICE.txt) · [rembg 소프트웨어 라이선스](cutout_assets/LICENSE-rembg.txt)
