# 단면 비교와 목 겹침 검사 재현

[개발 계획으로 돌아가기](README.ko.md) · 기준 커밋 [a4b11bc](https://github.com/Phjrab/dog/tree/a4b11bc815dd106021bd56a42f842aac3dbc1686)

검토본을 보기만 한다면 [Blender 파일](Maltese-fit-review.blend) 또는 [PNG](review-2.png)를 바로 열면 된다. 아래는 원본에서 **이 검토 자료**를 다시 만들 때 쓰는 절차다. 기존 V4 전체 동작 검사는 별개다.

## 실행

확인한 환경은 Apple Silicon Mac, Python 3.11.18, Node 26.13.0, unzip, Blender Python 모듈 4.3.0, OpenSCAD WASM 0.0.4(엔진 2025.07.18), OpenCascade Python 바인딩 8.0.1.1.0이다. 아래 명령은 저장소 루트에서 실행한다. 패키지는 임시 폴더에 설치하며 ZIP 두 개는 원본 스크립트가 저장소 안에 복원한다. 복원 ZIP과 임시 환경은 커밋 대상에서 뺀다.

```sh
python3.11 restore_archives.py
shasum -a 256 -c ORIGINALS.sha256
(cd engineering/neck-interface-v4 && shasum -a 256 -c SHA256SUMS.txt)
work=$(mktemp -d)
python3.11 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip install --only-binary=:all: bpy==4.3.0 numpy==1.26.4 shapely==2.2.0 cadquery-ocp-novtk==8.0.1.1.0
npm install --prefix "$work" --ignore-scripts --no-save --no-audit --no-fund openscad-wasm@0.0.4
node docs/modeling/export_scad.mjs "$work/run"
"$py" -B docs/modeling/check_v4.py "$work/run" --meshes
"$py" -B docs/modeling/compare_v3.py "$work/run"
"$py" -B docs/modeling/review_scene.py "$work/run"
printf '%s\n' "$work/run"
```

- 목 고정부만 볼 때는 `check_v4.py 출력폴더`와 OCP만 필요하다. 이때 `--meshes`를 생략하면 CSV만 만든다.
- 이 Mac의 제한 실행 환경에서는 Blender가 Metal 장치를 초기화할 때 종료됐다. 그래픽 장치에 접근 가능한 로컬 환경에서 실행해 해결했다. 원본은 4.3.2 계열이고 4.3.0에서 읽을 때 새 버전 경고가 있었다. 외관 메시의 폭과 피벗, 광학 표시점은 원자료와 일치했다. 이 도구는 원본을 다시 저장하지 않는다.
- 기존 [동작 검사 스크립트](../../engineering/neck-interface-v4/spatial-fit/run-spatial-check.sh)는 Linux의 FreeCAD 모듈 경로와 `realpath -m`, `wait -n`을 사용한다. 확인한 Mac의 기본 realpath와 Bash 3.2에는 해당 옵션이 없다. 기존 검사는 동일 Linux 환경을 유지하거나 경로와 작업 대기를 Python으로 옮긴다. V4 생성기도 같은 디렉터리에 결과를 쓰므로 복사본에서 실행한다.
- V3 외관 재생성 스크립트는 V2 경로를 `/workspace/shared/...`로 고정한다. 여기서는 ZIP 안에 이미 저장된 V3 장면을 직접 읽었다. NVIDIA 원본이나 변환 메시를 포함하지 않는다.

## 측정법과 해석

1. [SCAD 내보내기](export_scad.mjs)는 분할 복원한 V2·V3 ZIP의 파일만 읽는다. V3에서 `view="assembled"`로 양쪽 보드용 외벽을 별도 출력한다. V2 피치·롤·카메라와 V4 머리에만 좌표 이동이 유효하다. 꼬리는 가상의 얇은 뒤판이 중복되지 않도록 `tail_assembly(0,false,false)`를 쓴다. V3 옛 목 받침은 가져오지 않는다.
2. [단면 계산](compare_v3.py)은 V3 1프레임의 `Continuous seated torso and legs` 메시를 월드 좌표에서 mm로 변환한다. 해당 메시와 OpenSCAD의 `skin` 삼각형을 같은 Z에서 절단하고 선분으로 폐곡선을 만든다. 단면의 경계 길이와 선분 길이 합이 맞는지 검사한다. [결과](sections.csv)는 보드별 14행이다. `wall_minus_body_span_mm`은 두 단면의 X 최대·최소 차이끼리 뺀 값이다. 국소 돌출량, 한쪽 간격, 필요한 벽 두께를 뜻하지 않는다.
3. `outside_area_mm2`는 외벽 **재료 단면**에서 외관 단면 안쪽을 뺀 면적이다. `outside_pct_of_wall`의 분모는 경질 재료 단면적이다. 이 비율은 부피나 전체 외관에 대한 비율과 다르다. 꼬리, 별도 목 칼라, 털, 압축, 실제 안감은 제외했다. Z16처럼 외관의 폭이 커도 형상 차이 때문에 외부로 나갈 수 있다. 표시용 JSON만 윤곽을 단순화하고 계산에는 원자료를 쓴다. 이 코드는 두 고정 원본의 해시를 검사하는 기준선용이다. V5는 새 입력과 자체 근거를 갖는 별도 비교 대상으로 추가한다.
4. [목 검사](check_v4.py)는 FCStd의 공통 좌표계에 저장된 15개 형상에서 모두 105쌍의 고체 교집합 부피를 계산한다. 별도로 STEP의 17개 솔리드 136쌍을 검사해 양의 겹침 합을 대조한다. 이름 하나에 두 솔리드가 든 형상은 Bridge와 YawStops다. 기준 STEP의 7번과 10·11번에서 각 15.079645 mm³, 9번과 10·11번에서 각 6.283185 mm³가 나왔다. STEP 순번은 재수출하면 바뀔 수 있다. 체적 0은 접촉, 이격, 지지 상태를 구분하지 못한다. 이 스크립트는 링크나 계층 변환이 있는 임의의 FCStd에 적용할 수 없다.
5. [장면 구성](review_scene.py)은 V4 원본의 부품명별 메시와 위의 STL을 1/1000배 하여 Blender 미터 좌표에 넣는다. 각 Scene은 비교할 부품만 표시한다. 외관은 메시 중심의 정적 복사본으로 섬유와 리깅을 옮기지 않는다. 저장 후 재개방해 네 장을 렌더한다. 관절별로 조립된 제작 모델이나 실제 구동 시뮬레이션으로 쓰지 않는다.

동일 환경에서 두 번 생성한 단면 CSV와 중립 체적 CSV가 각각 일치했다. CAD 내보내기 순서가 달라지면 파일 바이트는 달라질 수 있다. 변경을 검토할 때는 설계 입력의 해시를 남기고 부품 이름, 솔리드 수, 단면 좌표, 교집합과 간격을 비교한다.
