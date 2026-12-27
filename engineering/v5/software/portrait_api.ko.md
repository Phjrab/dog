# 사진을 참고해 새 그림 그리기 · 선택 사항

기본 로컬 방식은 키 없이 사용할 수 있다. 여러 각도의 사진을 참고해 반려견을 다시 그리려면 유료 OpenAI 이미지 편집을 선택한다. 이 기능의 키와 전송 허용은 3D 생성과 별개다.

## 사진 고르기

한 마리만 나온 사진을 1~6장 고른다. 얼굴과 몸 전체가 선명한 사진을 대표로 지정하고, 다른 각도에서 찍은 사진으로 양쪽 귀와 몸의 무늬가 보이게 한다. 대표 사진을 맨 앞에 보내 자세와 표정을 정하고, 다른 사진에서 털색과 무늬, 귀와 주둥이 모양을 참고하도록 요청한다. AI가 그린 결과는 실제 모습과 다를 수 있다.

선택한 사진의 픽셀은 OpenAI에 전송된다. 파일 이름과 EXIF 등은 제외한다. **사진 속 사람과 집 내부, 명찰, 주소는 그대로 보일 수 있다.** 전송해도 되는 사진만 고른다. 앨범 설명이나 대화, 계정 이름은 요청에 넣지 않는다.

## Jetson에서 한 번만 허용하기

1. [OpenAI 개발자 시작 안내](https://developers.openai.com/api/docs/quickstart)에서 API 키를 발급하고 프로젝트의 이미지 모델 접근 권한과 [가격](https://openai.com/api/pricing/)을 확인한다. 입력 사진 수와 해상도에 따라 과금액이 달라질 수 있다.
2. 웹 서버와 같은 계정, 같은 데이터 경로를 사용한다. 아래 명령은 `engineering/v5/software`에서 실행한다. 키 값은 첫 번째 명령의 입력창에만 붙여 넣는다.
3. 웹 화면에서 사진과 대표 사진을 확인하고, 외부 전송과 과금에 동의한 뒤 생성한다. 연결된 기기 중 먼저 요청한 한 대가 허용을 사용한다. 허용은 10분 뒤 만료된다.

```sh
.venv/bin/python portrait_api.py key
.venv/bin/python portrait_api.py allow
```

상태 확인은 `portrait_api.py status`, 남은 허용 취소는 `portrait_api.py lock`, 기기에서 키 삭제는 `portrait_api.py forget`을 같은 방식으로 실행한다. 이미 전송된 요청은 취소할 수 없다. 실패하거나 시간이 초과돼도 자동으로 재전송하지 않는다. 사용량을 먼저 확인하고 다시 요청하려면 새로 허용한다.

키는 개인 데이터 폴더의 `portrait-openai.key`에 소유자만 읽고 쓸 수 있는 평문으로 저장한다. 로컬에서 파일을 지워도 API 키 자체가 폐기되지는 않는다. 노출이 의심되면 OpenAI 계정에서 폐기한다. [가정 내 연결과 권한](SECURITY.ko.md)

## 요청 형식과 검증 범위

[공식 이미지 편집 규격](https://developers.openai.com/api/reference/resources/images/methods/edit)에 따라 `POST /v1/images/edits`를 사용한다. JPEG를 JSON `images` 배열로 보내고 `gpt-image-2.6-sunburst`에 투명 배경의 1024×1024 PNG 한 장을 요청한다. 품질은 `high`다. `store: false`로 후속 편집용 저장을 끈다. 제공자의 다른 데이터 처리 조건은 [API 데이터 관리 안내](https://developers.openai.com/api/docs/guides/your-data)에서 확인한다.

[테스트](test_portrait_api.py)는 가짜 키와 모의 응답만 사용한다. 실제 계정 접근 권한, 비용, 처리 시간, 반려견과의 유사성은 확인 전이다.
