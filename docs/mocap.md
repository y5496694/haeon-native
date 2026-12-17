# 해온 기본 모션캡처 라이브러리

저장소 루트의 `haeon.cmd mocap` 또는 `python cli/haeon.py mocap`으로 실행합니다. 설치된 일곱 동작은 Python 표준 라이브러리만으로 검색, 샘플링, 검증과 내보내기가 가능합니다. 새 프로젝트도 같은 엔진에서 이 동작들을 바로 쓸 수 있습니다. 게임 빌드에는 프로젝트에서 선택한 모델과 애니메이션을 넣습니다.

| ID | 동작 | 원본 프레임 수 | 주파수 |
| --- | --- | ---: | ---: |
| 140_06 | 대기 | 3,562 | 120 Hz |
| 07_01 | 걷기 | 316 | 120 Hz |
| 09_01 | 달리기 | 148 | 120 Hz |
| 16_01 | 점프 | 322 | 120 Hz |
| 05_02 | 팔 표현과 피루엣 | 1,123 | 120 Hz |
| 15_06 | 앞으로 기울이며 팔 뻗기 | 3,604 | 120 Hz |
| 105_18 | 주변을 살피며 조심스럽게 걷기 | 3,363 | 120 Hz |

## 찾기와 검증

```powershell
.\haeon.cmd mocap list
.\haeon.cmd mocap search "조심걷기 두리번"
.\haeon.cmd mocap search "팔 뻗기" --limit 10
.\haeon.cmd mocap search walk --offset 10 --limit 10
.\haeon.cmd mocap info 05_02
.\haeon.cmd mocap sample 05_02 --start 5.65
.\haeon.cmd mocap verify
```

`list`는 설치된 항목만 반환합니다. `search`는 CMU 공개 목록 중 AMC 링크가 있는 2,435개 항목을 검색하며 설치본을 먼저 표시합니다. 전체 목록과 기본 동작은 오프라인에서 이용할 수 있습니다. 영문 설명과 ID의 부분 문자열을 검색하고 주요 한국어 동작명은 영문 검색어로 변환합니다. 설명이 비어 있는 항목은 ID로 찾습니다.

`builtIn`은 엔진에 포함된 동작, `installed`는 현재 환경에서 사용할 수 있는 파일을 뜻합니다. `info`에서 원본 주소와 설치본의 관절, 재생 시간, 원본 해시를 확인합니다. `verify`는 기본 파일의 SHA-256과 각 설치본의 구조 및 좌표를 검사합니다. `sample`은 지정한 초에 가장 가까운 원본 프레임 번호와 루트 위치(m), 관절별 로컬 회전(ZXY, 도)을 반환합니다. `haeon.cmd schema cli`의 명령 설명과 `rpc`에서도 같은 인자를 사용합니다.

## Blender와 게임에서 사용

```powershell
.\haeon.cmd mocap export 07_01 --start 0.1 --end 2.1 --fps 60 --in-place --out work/walk.bvh
.\haeon.cmd mocap export 16_01 --out work/jump.json
.\haeon.cmd mocap apply 07_01 --model samples/Haryeon/assets/dancer.glb --fps 60 --in-place --name Walk --out work/assets/dancer-walk.glb
```

Blender의 Motion Capture (.bvh) 가져오기에서 Y축 위쪽, 단위 배율 1을 사용하세요. BVH의 루트는 회전과 위치를 나타내는 길이 0의 연결점입니다. `--start`와 `--end`는 초 단위이며 선택 범위에서 원본 주파수를 넘지 않는 30, 60, 120fps를 사용합니다. `--in-place`는 수평 이동만 제거합니다. 회전과 상하 이동은 보존합니다. 기존 출력 파일은 덮어쓰지 않습니다.

`apply`는 기존 GLB의 모델과 클립을 보존하고 별도의 GLB에 새 클립을 추가합니다. 출력물을 프로젝트의 `assets/`에 넣고 모델 엔터티의 `asset`을 해당 리소스에, `clip`을 새 이름에 맞추세요. 이름 생략 시 `CMU_07_01`처럼 생성됩니다. 다른 클립과 섞을 때는 해온의 `clip` 및 `layer` 명령을 사용합니다.

지원하는 기본 뼈대는 +Y가 위, +Z가 정면인 해온 T 자세입니다. 관절의 기본 로컬 회전은 단위 회전이고 스케일은 1이어야 합니다. 관절 이름만 다른 모델은 `--mapping names.json`에 `{"Voyager":"Hips","Thorax":"Chest"}`처럼 별칭을 지정할 수 있습니다. 기본 이름은 Voyager, Spine, Thorax, Neck, Head, 양쪽 Thigh, Knee, Ankle, Clavicle, Arm, Elbow, Wrist입니다. 좌우 접미사는 각각 1, -1입니다. 축이나 구조가 다른 캐릭터는 Blender에서 BVH를 리타기팅하세요. 손가락과 표정, 소품, 천과 머리카락의 보조 움직임은 캐릭터에 맞게 따로 설정합니다. 자동으로 발을 고정하거나 반복 구간을 만들지는 않습니다.

## 한 동작 추가

```powershell
python -m pip install -r requirements-mocap.txt
.\haeon.cmd mocap fetch 07_02
.\haeon.cmd mocap import 07_02 --source path/to/cmu
```

온라인에서는 `fetch`로 해당 동작 하나의 골격과 촬영 파일을 가져옵니다. 로컬 원본을 쓸 때는 `import`에 같은 ID의 골격과 촬영 파일이 든 폴더를 넘깁니다. 예를 들어 07_02에는 07.asf와 07_02.amc가 필요합니다. 두 방법 중 하나만 사용하세요. 기본 저장 위치는 현재 폴더의 `.haeon/mocap`입니다. 여러 프로젝트가 추가 동작을 공유하려면 모든 명령에 같은 `--library` 폴더를 지정합니다. 이미 설치된 동작은 다시 받지 않습니다. 출처 사이트의 요청에 따라 일괄 수집을 지원하지 않습니다. 원격 항목의 가용성과 파일 형식은 가져올 때 확인됩니다.

## 출처

[CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/)의 [공개 동작 목록](https://mocap.cs.cmu.edu/search.php)과 해당 골격 및 촬영 데이터를 사용했습니다. 학교의 안내에 따라 상용 제품에 포함할 수 있지만, 변환 파일을 포함해 촬영 데이터 자체를 재판매할 수 없습니다. CMU 데이터에서 손가락과 엄지 관절의 동작은 실제로 촬영되지 않았습니다.

The data used in this project was obtained from mocap.cs.cmu.edu.
The database was created with funding from NSF EIA-0196217.
