# 모모 · R3 대시보드

[**Jetson 대화·음성·추억·다중 사진 3D**](LOCAL.ko.md) · [기억 검색](memory_match.ko.md) · [비전 시험](vision.ko.md) · [얼굴 추적과 쓰다듬기](senses/README.ko.md) · [권한과 보안](SECURITY.ko.md)

시뮬레이션에서 먼저 등록한 설명과 질문을 대조한다. Qwen이 실행 중이면 교감 대화에 사용하고, 미설치 시 기본 응답을 표시한다. 장치 진단은 `python3 preflight.py`를 사용한다.

[3D로 여섯 동작 보기](static/r2.html) · [모터 연결과 시험](drive/README.ko.md) · [Pico 펌웨어와 핀 배치](firmware/README.ko.md) · [기기 관리 화면](drive/desktop.png)

[PC 화면](home-r3.png) · [휴대폰 화면](mobile-r3.png) · [7초 인사 렌더](../outputs/greeting.mp4)

**집에서 사용하는 단일 가구용 서버**다. Jetson에 실행하면 휴대폰과 PC가 같은 추억을 공유한다. 시연 화면의 반려견 이름 ‘솜이’는 바꿀 수 있다. 캡처에는 테스트용 사진과 메모가 들어 있다. 새 서버의 추억 보관함은 비어 있다.

![PC 화면. 왼쪽은 동작 미리보기, 오른쪽은 귀가 알림과 추억 회상](home-r3.png)

## 바로 실행하기

Linux 또는 macOS에서 로컬 모델의 실제 응답과 6개 화면 폭(320~1360px)의 브라우저 동작을 확인했다. 사진 2장과 MP4 1개를 동시에 선택해 저장하고, 설명 조회·수정, 영상 재생, 모의 시선과 터치, GLB 업로드·회전을 시험했다. [검증 결과](CHECKS.ko.md)에는 실제 부하와 외부 서비스에서 확인하지 못한 항목을 구분했다.
