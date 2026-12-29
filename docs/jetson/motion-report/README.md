# 모모 R7 · 동작별 시뮬레이션

[원본 프로젝트](https://github.com/Phjrab/dog)에서 사용하는 **말티즈 피규어**와 **R2 내부 구조**에 같은 관절 명령을 적용했다. 아래 숫자는 실제 서보 측정값이 아닌 가상 제어기의 목표 각도다.

[![귀가 인사](motions/01-greet.gif)](motions/01-greet.gif)

## 동작 파일

파일 이름을 누르면 개별 GIF가 열린다. 프레임 수는 50 Hz 제어 명령 기준이다.

| 동작 | 제어 프레임 | 시간 | 관찰할 부분 |
|---|---:|---:|---|
| [귀가 인사](motions/01-greet.gif) | 553 | 11.06초 | 목 3축과 꼬리가 함께 움직인 뒤 중립으로 돌아온다. |
| [끄덕이기](motions/02-nod.gif) | 88 | 1.76초 | 끄덕임 축만 −2.5°까지 움직인다. |
| [갸웃하기](motions/03-tilt.gif) | 104 | 2.08초 | 기울임 축이 +3°까지 움직인다. |
| [좌우 보기](motions/04-turn.gif) | 156 | 3.12초 | 좌우 축이 +5°와 −5°를 차례로 지난다. |
| [꼬리 흔들기](motions/05-wag.gif) | 163 | 3.26초 | 꼬리가 ±5°로 움직인다. 내부 구조는 후면에서 표시한다. |
| [중립 맞춤](motions/06-center.gif) | 77 | 1.54초 | 네 축 모두 0°를 유지한다. 진행 막대와 프레임 번호만 바뀐다. |
| [시선 따라가기](motions/07-look.gif) | 102 | 2.04초 | 화면 오른쪽의 모의 얼굴 위치(0.9, 0.5)를 따라 좌우 축이 +4°로 움직인다. |
| [쓰다듬기 반응](motions/08-pet.gif) | 133 | 2.66초 | 머리 기울임은 최대 +1.2°, 꼬리는 ±3°로 움직인다. |

## 관절별 비교

| 끄덕이기 | 갸웃하기 |
|:---:|:---:|
| [![끄덕이기](motions/02-nod.gif)](motions/02-nod.gif) | [![갸웃하기](motions/03-tilt.gif)](motions/03-tilt.gif) |
| **좌우 보기** | **꼬리 흔들기** |
| [![좌우 보기](motions/04-turn.gif)](motions/04-turn.gif) | [![꼬리 흔들기](motions/05-wag.gif)](motions/05-wag.gif) |
| **시선 따라가기** | **쓰다듬기 반응** |
| [![시선 따라가기](motions/07-look.gif)](motions/07-look.gif) | [![쓰다듬기 반응](motions/08-pet.gif)](motions/08-pet.gif) |

## 제작 방법과 범위

- 기준 커밋은 [Phjrab/dog · 5bc99de](https://github.com/Phjrab/dog/tree/5bc99de0fc83faf04913a1a074fbe912cdf70406/engineering/v5/software)다. [동작 생성 코드](https://github.com/Phjrab/dog/tree/5bc99de0fc83faf04913a1a074fbe912cdf70406/engineering/v5/software/drive/planner.py)의 기본 동작 6개와 가상 반응 2개를 사용했다.
- 대시보드의 [피규어 렌더러](https://github.com/Phjrab/dog/tree/5bc99de0fc83faf04913a1a074fbe912cdf70406/engineering/v5/software/viewer/orbit.js)와 [설계 형상 렌더러](https://github.com/Phjrab/dog/tree/5bc99de0fc83faf04913a1a074fbe912cdf70406/engineering/v5/software/viewer/stage.js)를 사용해 보고서용으로 다시 렌더링했다. 실시간 화면 녹화나 실물 로봇 촬영은 포함하지 않았다.
- GIF는 960 × 540 크기다. 50 Hz 원본에서 두 프레임마다 한 번씩 표본을 추출하고 마지막 자세를 포함했다. 총 재생 시간은 원본과 일치한다.
- 각도 순서는 끄덕임, 기울임, 좌우, 꼬리다. 중립 맞춤은 원본의 0° 유지 구간으로, 정지 명령과는 다르다.
