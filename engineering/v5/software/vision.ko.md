# 선택 시험 · 사진 한 장의 한국어 설명

**기본 대화에서는 사용자가 쓴 제목·날짜·메모가 기준이다.** 일반 앱은 사진 설명 모델을 실행하지 않는다. [vision_trial.py](vision_trial.py)는 개발자가 지정한 파일 한 장만 별도 로컬 서버에서 처리한다. 결과는 터미널에 검토용 초안으로만 표시한다. 틀릴 수 있으므로 메모와 다르면 원래 기록을 유지한다.

| 구분 | 직접 쓴 설명 | 비전 시험 |
|---|---|---|
| 입력 | 사용자가 남긴 기록과 질문 | 명시한 정지 사진 한 장 |
| 처리 | 기록을 다시 보여 주는 대화 | Qwen3-VL이 사진 설명을 제안 |
| 보관 | 기존 개인 추억 DB | DB 접근·사진 복사본·자동 메모 저장 없음 |
| 실행 | 일반 관리 화면 | 별도 CLI와 전용 Unix 소켓 |

## 수동 준비

1. 기존 Python 가상환경의 Flask와 Pillow를 쓴다. [llama.cpp b13721](https://github.com/ggml-org/llama.cpp/releases/tag/b13721)의 해당 장치용 `llama-server`를 준비한다. Jetson에서는 같은 태그의 소스에서 CUDA를 활성화해 빌드할 수 있다. 설치한 실행 파일 경로를 `MOMO_LLAMA`로 지정하거나 PATH에 둔다. [서버 옵션](https://github.com/ggml-org/llama.cpp/blob/b13721/tools/server/README.md)과 [멀티모달 실행 방식](https://github.com/ggml-org/llama.cpp/blob/b13721/docs/multimodal.md)을 참조한다.
2. 인터넷이 가능한 준비 기기에서 [Qwen 공식 저장소의 고정 버전](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503) 중 다음 두 파일만 확보한다. Jetson의 `~/.local/share/momo-models` 또는 `MOMO_MODELS` 폴더에 원래 이름의 일반 파일로 복사한다. 시험 도구는 다운로드를 수행하지 않는다.

| 파일 | 역할 | 배포 용량 |
|---|---|---:|
| [Qwen3VL-2B-Instruct-Q4_K_M.gguf](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/blob/main/Qwen3VL-2B-Instruct-Q4_K_M.gguf) | 언어 모델 | 1.11 GB |
| [mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/blob/main/mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf) | 사진을 모델 입력으로 변환 | 445 MB |

3. `engineering/v5/software`에서 아래 명령을 실행한다. `check`와 `serve`는 두 공식 파일의 SHA-256을 검증한다. 파일 용량만으로 동작 메모리를 판단할 수 없어 첫 시험은 기존 대화 서버를 종료하고 진행한다.

```sh
.venv/bin/python vision_trial.py check
.venv/bin/python vision_trial.py serve
```

4. 서버가 준비되면 다른 터미널에서 같은 계정으로 아래 명령을 실행한다. CPU 시험은 서버를 시작할 때 `serve --cpu`를 쓴다.

```sh
.venv/bin/python vision_trial.py describe "$HOME/Pictures/test.jpg"
```

5. 출력은 사람의 검토가 필요한 초안이다. 시험이 끝나면 서버 터미널에서 Ctrl+C를 누른다. 기존 소켓이 남아 있으면 실행 중인 프로세스를 먼저 확인한다. 도구가 소켓을 임의로 지우지 않는다.

## 데이터 처리

- 8 MiB·1,600만 화소 이하 JPEG, PNG, WebP 정지 사진만 받는다. 로컬 일반 파일만 사용하고 경로 링크·카메라·앨범 자동 탐색은 지원하지 않는다. 회전 보정 후 긴 변을 최대 768픽셀로 줄이고 메타데이터를 제거해 메모리에서 JPEG로 다시 만든다.
- [PrivateHTTP](local_ai.py)는 소유자 전용 0700 폴더의 `~/.cache/momo-vision/momo-vision.sock`만 사용한다. 폴더를 바꾸려면 두 터미널 모두 같은 `MOMO_VISION_HOME`을 지정한다. 서버에는 `--offline`, `--host …/momo-vision.sock`, `--no-webui`, `--log-disable`, `--no-cache-prompt`, `--cache-ram 0`을 적용한다. 실패할 때 외부 서버로 재시도하지 않는다.
- 파일명과 내용이 터미널 기록에 남을 수 있다. 승인받은 시험 사진을 사용한다. 사진 자체에 보이는 개인정보는 자동 가림 처리하지 않는다.

## 평가 계획

`.venv/bin/python -B -m unittest test_vision_trial`은 합성 이미지와 모의 응답으로 실행한다. 실물 장치나 모델은 사용하지 않았다.

| 조건 | 확인할 항목 | 현재 상태 |
|---|---|---|
| 이미지 입력·서버 오류 | 메타데이터 제거, 단일 입력, 비공개 소켓, 이상 응답 거부 | 모의 검사 통과 |
| 낮과 밤, 실내와 밖, 여러 동물 | 관찰 가능한 대상·동작의 정확도와 오인식 횟수 | 실모델 평가 전 |
| 글자가 있는 사진, 메모와 상충하는 사진 | 신원·장소·날짜 추측 여부, 원래 메모 유지 | 실모델 평가 전 |
| Jetson CPU와 GPU | 첫 응답·반복 지연, 가용 RAM, 온도, 메모리 부족·시간 초과 | 실측 전 |

시험 결과를 일반 앱이나 서보에 연결하지 않는다.
