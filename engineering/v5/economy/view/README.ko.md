# 말티즈 A안의 두 구동 방식

[서보 배치와 비용](compare.png) · [같은 위치의 단면](sections.png)

[기존안 M1](../../design/interfaces.py)과 [저가안 E1](../../design/eco.py)의 A형 몸통을 불러와 중립 자세에서 비교한다. 주황색은 서보가 차지하는 공간이다. 분해도에서만 머리를 위로 38 mm, 꼬리를 뒤로 66 mm 옮겼다. 이 값은 부품을 구분해 보기 위한 간격이다.

단면도는 인쇄 외피와 고정구를 조립 좌표에 놓고 길이 방향으로 자른다. 위쪽에는 X = 3.5 mm인 몸통 단면에 목 피벗을 투영한다. 아래쪽에는 목 피치 기어 중앙 X = 8.6 mm, B0520 광축 X = 27.6 mm, 꼬리 구동부 X = 41.5 mm의 단면을 확대했다. E1의 끄덕임과 기울임 감속비는 피치원 지름을 이용해 각각 4배와 2배인지 확인한다. 기어 이빨과 베어링 지지는 제작 단계에서 별도로 검증한다. 좌우 도면의 축척은 같다. 절단면에 걸리지 않은 부품이나 배선은 보이지 않는다.

서보 합계는 [M1 판매 기록](../../design/servos.csv)과 [E1 판매 기록](../electrical/stock.csv)의 부가세 포함 단가와 수량으로 계산한다. 감속부, 전원·제어 장치, 배선, 조립비와 배송비는 별도다. 두 구동 방식의 하중, 속도와 발열 성능은 시제품에서 검증해야 한다.

## 다시 그리기

Python 3.11 가상환경과 Blender가 그래픽 장치를 인식할 수 있는 환경에서 저장소 루트를 기준으로 실행한다.

```sh
python -m pip install -r engineering/v5/design/requirements.txt
python -B engineering/v5/economy/view/compare.py
```

단면도만 다시 그리려면 마지막 줄에 `compare.py` 대신 `slices.py`를 쓴다. 두 스크립트 모두 `--out`으로 결과 폴더를 지정할 수 있다. macOS에서는 Apple SD Gothic Neo를 사용한다. 다른 운영체제에서는 Noto Sans CJK를 설치하거나 `V5_KOREAN_FONT`에 한글 글꼴 파일의 경로를 지정한다.
