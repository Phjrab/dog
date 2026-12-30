# 말티즈 R2 단계별 구매표

**Jetson이 이미 부팅된다면 우선 98,648원과 US$64.99를 잡는다.** 눈 카메라와 터치·음향, USB 제어기, 치수를 잴 서보 한 개까지다. 네 축 동작이나 배터리 구동에 필요한 전체 제작비는 아직 산정할 수 없다.
[수량과 단가를 바꿀 수 있는 엑셀](BOM.ko.xlsx) · [품목과 판매 링크 86행](bom.csv) · [기구 107부품 치수표](../revision/parts.csv)

## 1차 장바구니

2026년 12월 26일 한국 시간 기준이다. 디바이스마트 검색 수량과 판매가를 우선 사용했다. 해외 연동 수량은 공급사 표시값이며 국내 재고와 도착일은 확정되지 않았다. 판매 링크를 열어 부가세, 최소 주문량, 배송비와 변형 옵션을 다시 확인한다.

| ID | 우선 품목과 판매 링크 | 수량 | 표시 단가 | 표시 재고 | 주문 전 확인 |
|---|---|---:|---:|---:|---|
| 1A | [Arducam B0520](https://www.arducam.com/arducam-2mp-low-light-usb-camera-module-with-m12-pinhole-lens.html) | 1 | US$64.99 | 미확인 | 공식몰 검색 색인 가격. 전용 USB선·A 어댑터와 한국 배송 확인 |
| 1B | [Seeed reSpeaker Lite 107990273](https://www.devicemart.co.kr/goods/view?no=15784295) | 1 | 43,890원 | 32 | XIAO 없는 USB 오디오 버전 |
| 1D | [Coms BT426 액티브 스피커](https://www.devicemart.co.kr/goods/view?no=10889105) | 1세트 | 16,060원 | 922 | 3.5mm 입력, 별도 USB 전원, 케이블 확인 |
| 1E | [TTP223B와 점퍼선 세트](https://www.devicemart.co.kr/goods/view?no=16120287) | 1 | 2,475원 | 92 | 3.3V 순간식 활성 High, 단자 확인 |
| 2A | [Raspberry Pi Pico SC0915 낱개](https://www.digikey.com/en/products/detail/raspberry-pi/SC0915/13624793) | 1 | 8,393원 | 36,606 연동 | 디바이스마트 내 DigiKey의 2648-SC0915CT-ND 기준. 릴 단위 제외 |
| 2B | [넥시 NX17 Micro-B 데이터선](https://www.devicemart.co.kr/goods/view?no=10921719) | 1 | 880원 | 1 | Pico 프로그램 설치 및 USB 직렬 통신 |
| 2C | [TowerPro MG92B, Adafruit 2307](https://www.devicemart.co.kr/goods/view?no=15819780) | 1 | 26,950원 | 99 | 위치 제어형. 해외 준비 평균 약 2주로 안내된 상품. 첫 구매는 실측용 |

직접 판매분 90,255원은 부가세 포함 표시가다. Pico 8,393원은 [디바이스마트 연동 조회](https://www.devicemart.co.kr/goods/search?search_text=SC0915&q=SC0915) 원화 가격이므로 직접 결제 화면의 환율·세금과 차이가 날 수 있다. 공식몰 달러 가격에는 한국 배송·수입비를 더하지 않았다. 쿠팡과 알리익스프레스에서 동일 B0520의 국내 인도 가격과 재고를 확인하지 못해 제조사 링크를 남겼다. [디바이스마트의 IMX291 카메라](https://www.devicemart.co.kr/goods/search?search_text=IMX291&q=IMX291)는 센서가 같아도 B0520의 장착 치수를 보장하지 않는다. [치수와 렌즈 도면](https://cdn.arducam.com/downloads/datasheet/B0520_IMX291_USB_Camera_Datasheet.pdf#page=4)

### 갖고 있는 장비에 따라 달라지는 금액

| 조합 | 원화 | 달러 | 가정 |
|---|---:|---:|---|
| 1차 장바구니 | 98,648원 | 64.99 | Jetson 부팅 가능, 음향용 데이터선과 USB 전원 보유 |
| 개발 키트 본체만 보유 | 194,458원 | 64.99 | 위 조합에 0B·0C·0E·0F·0H·0I·1C·1L 추가. 설치용 PC·DP 모니터·공유기는 빌린다 |
| 1차 장바구니에서 네 축 확보 | 179,498원 | 64.99 | 시편 확인 후 2D의 서보 세 개만 추가. 네 개 합계 107,800원 |
| 개발 키트 본체만 보유하고 네 축 확보 | 275,308원 | 64.99 | 두 추가 조건을 모두 적용 |

각 행은 독립적인 장바구니 예시다. 측정 장비, 내부 기구, 외장, 보호 회로, 배터리와 운송비는 제외했다. 엑셀의 **품목** 시트에서 F열의 포함 여부, G열 수량, I열 통화, J열 단가를 바꾸면 예산표에 반영된다. 원화와 달러를 따로 합산한다. 수량이나 단가가 빠진 행은 ‘확인 필요’로 표시한다. 예산표 하단에서 대체품을 중복으로 선택했는지, 제작 보류 품목을 포함했는지 확인한다.

## 0단계에서 2단계까지

1. **부팅부터 확인한다.** R2는 캐리어, 팬과 하부 가드가 붙은 Orin Nano 개발 키트 P3766 기준이다. 모듈 단품이면 먼저 캐리어를 확인한다. 기존 JetPack이 부팅되는 경우 저장장치와 설치 USB를 추가 구매할 이유가 없다. 새로 설치하면 [128GB microSDXC](https://www.devicemart.co.kr/goods/view?no=14825246) 또는 호환 NVMe 중 하나를 선택한다. 현행 NVIDIA ISO 방식은 16GB 이상의 별도 USB 메모리와 64GB 이상의 UHS-I 대상 매체를 권한다. 19V 전원은 키트 동봉품을 우선 쓰고 모니터는 DP에 연결한다. [NVIDIA 설치 절차](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/quick_start.html) · [전원 잭과 USB 포트](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html)
2. **센서와 음향은 몸통 밖에서 시험한다.** 1B에는 USB 마이크 두 개와 3.5mm 출력이 있다. BT426(1D)은 3.5 mm로 소리를 받고 별도 USB 전원으로 내장 앰프를 구동한다. 입력 정격에 맞는 USB 전원이 있으면 충전기(1L)는 생략한다. [현재 시험 방법과 배터리 통합 계획](../economy/electrical/README.ko.md#bt426-스피커-전원)을 참고한다. 수동 스피커를 헤드폰 단자에 직접 연결하지 않는다. USB 오디오 펌웨어, 보드 크기와 실제 입력·출력 장치 인식을 확인한다. [Seeed 사양](https://www.seeedstudio.com/ReSpeaker-Lite-p-5928.html) 마이크만 필요하면 1G로 비용을 줄일 수 있다. 1G와 1H를 함께 선택하면 20,560원이고, 1B와의 차이는 23,330원이다. 리눅스 호환성·에코 특성이 다를 수 있다.
3. **터치는 Jetson의 별도 GPIO에 연결한다.** 판매 설명에 모듈 점퍼 설정이 확정돼 있지 않다. 3.3V에서 구동되는지, 터치 중에만 High가 되는지, 접촉을 떼면 Low로 돌아가는지 먼저 지그에서 측정한다. 입력 핀의 방향과 핀 다중화 설정을 점검하고 5V 신호는 연결하지 않는다. [NVIDIA Jetson.GPIO](https://github.com/NVIDIA/jetson-gpio) 저렴한 [VLT-TV002](https://www.devicemart.co.kr/goods/view?no=15959348)는 440원이며 배선과 동작 설정은 별도다.
4. **귀가 인식은 휴대폰 자동화부터 시험한다.** [소프트웨어의 귀가 입력](../software/README.ko.md)은 별도 태그 없이도 쓸 수 있다. BLE를 쓸 때는 Jetson의 기존 무선 모듈과 BlueZ 스캔부터 확인한다. 전용 태그는 고유 128비트 서비스 UUID를 광고해야 한다. 1K는 별도 코드를 작성할 때 쓰는 [BLE 지원 Pico W](https://www.raspberrypi.com/products/raspberry-pi-pico/) 개발 후보로, 전원과 케이스도 필요하다.
5. **모터 제어는 기본 Pico로만 시작한다.** [디바이스마트 직판](https://www.devicemart.co.kr/goods/view?no=13921792)은 5,940원에 표시 수량 0이었다. [element14의 3643332](https://kr.element14.com/3643332)도 연동 가격 7,898원으로 확인했다. SC0915 낱개인지 확인하고 2A·2E·2F 중 하나만 선택한다. 원본 [펌웨어](../software/firmware/README.ko.md)의 대상은 헤더 없는 RP2040 기본 Pico다. 첫 지그는 외부에 두고 USB로 펌웨어와 통신만 확인한다.

## 3단계에서 6단계까지

- **실측과 공구** — 캘리퍼스부터 스트리퍼까지 3A~3F 여섯 품목은 색인 가격 합계 148,060원이다. 단가가 큰 3L~3O는 공용 시험실을 우선 이용한다. MG92B 네 축의 스플라인, 탭 위치와 나사 깊이는 실물 대조가 필요하다. [Adafruit의 20T와 5V 신호 조건](https://www.adafruit.com/product/2307) · [목의 체결과 치형](../revision/neck/README.ko.md)
- **보호 PCB와 배선** — 예시 IC 4C~4G 다섯 개 가격 합계는 32,725원이다. 래치 차단, 독립 감시, 비상정지, 보호 소자와 배선, PCB 설계·실장은 별도다. 현재는 [차단 기능 설계](../software/firmware/README.ko.md) 단계다. Pico·Jetson USB나 브레드보드에서 서보 전원을 공급하지 않는다. 완성 회로의 고장·복귀·발열을 검증하기 전에는 모터와 배터리를 연결하지 않는다.
- **전원** — PMM20-NC 110354의 [디바이스마트 연동](https://www.devicemart.co.kr/goods/search?search_text=PMM20-NC&q=PMM20-NC) 가격은 285,978원에 수량 1이었다. 5C 후보 52,030원을 합치면 338,008원이다. NC에는 팩 커넥터가 없어 전용 하네스와 충전·통신 검증이 필요하다. 4S, 입력 제한 8A 구성에서 제조사는 19V·160W 이상을 권한다. [RRC 전원 관리 모듈](https://www.rrc-ps.com/en/power-management/battery-chargers/products/RRC-PMM20) [RRC2054](https://www.rrc-ps.com/en/battery-packs/standard-battery-packs/products/RRC2054)는 최대 방전 5A이고 가격과 한국 배송은 견적 대상이다. [기존 전력 계산](../economy/electrical/README.ko.md)에서 저전압 동시 고장 가정은 5.79A다. 오디오·센서까지 합류하면 전력을 다시 산정한다.
- **기구와 외장** — R2의 [가드 클립](../revision/body/README.ko.md), [좌우 받침](../revision/yaw/README.ko.md), [꼬리 크랭크](../revision/tail/README.ko.md)는 기성품 규격을 확정하기 전이다. 6A~6L은 가공 견적용 묶음이다. [R2 4색 기본 외장](../universal/PRINT.ko.md)은 순체적 환산 약 444g이고 각 색을 1kg씩 새로 사면 예시 124,520원이다. 확인한 재고 수량은 1로 색별 재고가 부족할 수 있다. 내열성, 색 전환 손실과 지지재를 다시 산정한다. 출력 대행, 직접 출력, 펠트형 중 하나를 선택한다. U1 하우징을 고르면 기본 소켓·패드 대신 U1용으로 바꾸고 M2×12 볼트와 4×4×1.6mm 사각 너트를 각각 여섯 개 추가한다.

## 가격표 읽는 법

디바이스마트 직접 판매는 검색 응답의 판매가와 표시 수량, 연동 상품은 해당 공급사의 낱개 검색 가격과 수량을 기록했다. **미확인·색인**은 판매처의 검색 색인에 나온 가격만 확인했음을 뜻한다. 재고 수량이 0인 경우와 구분했다. 단가 공란은 견적 전이고 0원으로 취급하지 않는다. 확인일은 자료를 열어 본 날짜이며 검색 엔진이 판매처 가격을 수집한 날짜와 다를 수 있다. 주문이나 재고 예약은 진행하지 않았다.

**배터리와 전환 모듈은 지역별 조건이 다르다.** [유럽 Mouser의 RRC2054](https://eu.mouser.com/en/ProductDetail/RRC-Power-Solutions/RRC2054?qs=C8aJjQqBHT0u5M3Buo4uYg%3D%3D)에는 판매 지역 제한이 표시됐다. [Batter Fly의 RRC2054](https://www.batterfly.com/shop/en/rrc-rrc2054)는 현지 부가세 포함 €181.78이지만 표기 용량이 49.70Wh이고 국내 배송과 제품 리비전이 미확정이므로 원화 예산에서 제외했다. [해외 Mouser의 PMM20-NC](https://hr.mouser.com/en/ProductDetail/RRC-Power-Solutions/RRC-PMM20-NC?qs=bDnubaabCY%252BP7HjHipFT3w%3D%3D)는 50개 단위 주문 조건도 보인다. 국내 연동 수량 1개에 대해서는 낱개 발주와 납기가 실제로 가능한지 공급사 확인이 필요하다.
