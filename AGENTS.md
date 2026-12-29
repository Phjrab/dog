# 모모 배포 자료 관리

새 버전을 배포하거나 대용량 산출물을 갱신할 때 [README의 Google Drive 파일 안내](README.md#google-drive-파일-안내)를 따릅니다.

- 소스 코드, 설계 변경 이력과 사용 문서는 GitHub에서 관리합니다.
- 대용량 통합 ZIP, Jetson 보드 형상이 포함된 조립 STEP과 모델 가중치는 README에 연결된 비공개 Google Drive에 보관합니다. 이전 배포본과 모델 라이선스를 유지합니다.
- 업로드 후 Drive의 파일 크기와 SHA-256을 원본과 대조합니다. Drive 검증 목록과 README의 링크, 버전별 설명, 실제 실행 경로를 함께 갱신합니다.

## 팀원 PC에서 Jetson 작업을 이어갈 때

[접속 안내](docs/jetson/README.ko.md)와 [실기 작업 목록](docs/jetson/TASKS.ko.md)을 먼저 확인합니다. 팀원이 지정한 SSH 대상에서 시험용 보관함을 사용하고, PC에서 관찰한 화면과 Jetson에서 측정한 결과를 구분합니다. 실제 접속 정보, 인증값과 개인 자료는 공개 저장소에 기록하지 않습니다.
