# B0520 카메라와 교체 가능한 눈 창

[장착 단면](../modules/adapters/results/camera-section.png) · [장착과 인출](../modules/adapters/README.ko.md) · [인출 검사](../modules/adapters/results/camera-pullout.csv) · [시야 표본](rays.csv)

[ArduCAM B0520 도면 4쪽](https://cdn.arducam.com/downloads/datasheet/B0520_IMX291_USB_Camera_Datasheet.pdf#page=4)에 따라 폭 15.0 ± 0.1, 높이 19.5 ± 0.1, 깊이 17.3 ± 0.5 mm의 M12 렌즈 USB 카메라를 H1에 배치했다. 광축은 (27.6, −120.7, 239.15) mm에서 −Y 방향이다. 본체 깊이 11 mm, 노출부 길이 6.3 mm, 경통 지름 12.8 mm, 하부 케이블 지름 4 mm 및 광축 위치는 실물로 대조할 가정이다.

## 어떤 얼굴을 출력할지 고르기

| 얼굴 | 4색 출력용 | 양모 라이너용 | 렌즈 앞면에서 입사동공을 1 mm 뒤에 둔 경우 |
|---|---|---|---|
| 기본 Ø14.2 mm 창 | [기본 얼굴](../shell/print/01-face.3mf) | [기본 라이너](../shell/felt/01-face.3mf) | 외장이 가리지 않는 표본은 각각 39.43%, 91.77% |
| 바깥으로 넓어지는 창 | [교체 얼굴](print-01-face-flared.3mf) | [교체 라이너](felt-01-face-flared.3mf) | 두 경우 모두 100% |

기존 표정을 우선하면 기본 얼굴을 유지한다. 광각 화면을 사용할 때는 01 한 장만 교체한다. 넓은 창은 눈 둘레를 더 깎으므로 양쪽 눈이 다르게 보일 수 있다. 02 뒤통수와 장착구는 공통이다. 출력용 [색상 순서와 조립 방법](../shell/README.ko.md)을 따른다. 펠트로 눈을 덮으면 결과가 달라진다.

[제조사 화각](https://cdn.arducam.com/downloads/datasheet/B0520_IMX291_USB_Camera_Datasheet.pdf#page=3)을 가로 82°, 세로 66°로 놓고 65 × 49개 광선을 얼굴에 쐈다. 입사동공이 앞면에서 각각 0, 1, 2 mm 뒤라고 가정했다. 중심은 항상 열려 있었고, 넓은 창은 두 외장과 세 위치 모두 표본 3,185개 중 가림 0개였다. 이 비율은 가정한 직선 투영 광선에서 나온 값이다. 실제 화각, 센서 픽셀 비율, 렌즈 왜곡과 주변부 광량을 보장하지 않는다. 어두운 테두리가 보이는지 격자판을 촬영해 확인하고, 실제 카메라와 케이블을 맞춘 다음 외장을 마감한다.

[계산 코드](../design/optics.py)는 engineering/v5에서 CAD 환경을 활성화한 뒤 `python -B design/optics.py`로 실행한다. 기본 얼굴 출력물은 덮어쓰지 않는다.
