# 나래 플라이트 · 만승초등학교

운동장에서 본관 쪽을 바라보며 시작합니다. 비행 구역은 학교와 진입로까지입니다. 주변 시가지와 지도 타일을 로드하지 않습니다. PC에서 HTML 파일을 Chrome이나 Edge로 열면 오프라인으로 비행할 수 있습니다. 모바일은 WebGL 2와 DecompressionStream을 지원하는 브라우저를 사용하세요. 파일 앱의 미리보기에서는 스크립트가 실행되지 않을 수 있습니다.

## 조작

**화면을 한 번 클릭하거나 F를 누르면 마우스가 잠깁니다.** 버튼에서 손을 떼고 마우스를 움직이면 시선이 돌아갑니다. W로 바라보는 쪽을 향해 수평 비행할 수 있습니다. Esc로 마우스를 풀면 메뉴를 사용할 수 있습니다. 내장 브라우저가 잠금을 차단하면 화면 안에서 마우스 움직임을 따릅니다. 이 경우 계속 회전하려면 Chrome에서 직접 여세요.

| 입력 | 동작 |
|---|---|
| W A S D · Q E | 수평 이동 · 하강과 상승 |
| 마우스 이동 · 방향키 · 휠 | 시선 회전 · 방향키로 회전 · 줌 |
| Shift · 왼쪽 Ctrl | 빠른 비행 · 정밀 이동 |
| C · R · L | 학교 자동 선회 · 처음 위치로 복귀 · 낮과 노을 전환 |
| P · H · M | 사진 저장 · 계기판 숨기기 · 장소 선택 |
| 1 · 2 · 3 | 본관 전경 · 운동장 · 서쪽 언덕과 계단 |
| 4 · 5 · 6 | 시계와 교명 · 체육관 · 학교 상공 |
| 7 · 8 · 9 | 남쪽 진입로 · 동쪽 별관 · 현관 |

터치 화면에서는 왼쪽 패드로 이동하고 오른쪽 패드로 회전과 고도를 조정합니다. 빈 화면을 쓸어 시선을 조정합니다. 왼쪽 위 학교 이름을 누르면 장소 목록이 열립니다. 카메라 버튼은 계기판을 제외한 사진을 저장합니다.

## 에이전트와 빌드

저장소 루트에서 실행합니다. Windows 이외의 환경에서는 `python cli/haeon.py`를 사용합니다. 빌드에는 Python, 시뮬레이션에는 Node.js, 사진 촬영에는 Chrome과 Python용 Playwright가 필요합니다. `python -m pip install -r requirements-qa.txt`로 촬영 의존성을 준비할 수 있습니다.

```powershell
.\haeon.cmd flight build --out flight.html
.\haeon.cmd flight simulate --place 2 --ops "@samples/Mansung/route.json"
.\haeon.cmd flight capture --place 8 --out east.jpg
.\haeon.cmd flight capture --place 2 --ops "@samples/Mansung/route.json" --dusk --out dusk.jpg
```

`--ops`에는 JSON 배열이나 @파일 경로를 지정합니다. 각 구간의 `frames`는 60Hz 기준입니다. `forward`, `right`, `climb`, `turn`, `tilt`는 −1에서 1까지이며 회전과 기울기의 단위는 rad/s입니다. `fast`는 −1, 0, 1 순으로 정밀, 기본, 가속입니다. `tour`가 1이면 자동 선회합니다. `place`는 1부터 9까지의 시작 위치로 초기화합니다. 경로당 최대 512개 구간과 36,000프레임을 지원합니다.

Chrome과 Playwright를 설치한 뒤 저장소 루트에서 `python samples/Mansung/smoke_controls.py`를 실행하면 마우스 잠금 허용과 거부를 각각 시험합니다. 두 경우 모두 클릭 후 버튼을 놓고 회전과 전진을 동시에 수행한 다음 Esc 해제와 F 전환을 확인합니다.

## Blender 제작과 재빌드

게임을 실행하거나 CLI로 패키징할 때는 포함된 모델과 WebAssembly를 그대로 사용합니다. 지형과 학교를 다시 생성하려면 `samples/Mansung`에서 다음 명령을 순서대로 실행하세요. Blender 4.3으로 검증했습니다. `gen/Mansung.blend`를 다시 쓰므로 편집할 파일은 별도 이름으로 보관하세요.

```powershell
python -m pip install -r requirements.txt
python grades.py
python yard.py
blender -b --factory-startup --python-exit-code 1 --python campus.py
python occlusion.py
python bundle.py flight.html
```

편집한 모델을 게임에 적용할 때는 다음 명령을 사용합니다.

```powershell
blender -b edited.blend --disable-autoexec --python-exit-code 1 --python export_edit.py
python occlusion.py
python bundle.py edited.html
```

삼각형과 사각형을 지원합니다. 내보낼 별도 메시에는 사용자 속성 `haeon_export`를 켭니다. 셰이더 종류는 재질의 `surface` 값으로 정합니다. 벽과 지붕 충돌 상자는 오브젝트의 `haeon_obstacles`에 있습니다. 건물 위치, 크기를 바꿀 때 충돌 상자도 갱신하세요. Blender의 지면은 편집 기준용입니다. 비행 지형은 `grades.py`에서 수정하고 운동장 표면과 수목 위치는 `yard.py`에서 조정합니다. 나무 일부는 렌더러가 따로 그립니다. 유리 반사, 나뭇잎, 음영은 게임에서 최종 확인하세요.

C++ 비행 코드를 변경했다면 Emscripten으로 다시 컴파일하세요.

```powershell
em++ -I../../src flight/flight.cpp -std=c++20 -O3 --no-entry -sSTANDALONE_WASM=1 "-sEXPORTED_FUNCTIONS=_height_buffer,_body_buffer,_aircraft,_elevation,_reset,_tick" -o gen/flight.wasm
python bundle.py flight.html
```

## 재현 범위와 근거

- [공유누리 만승초 운동장 사진](https://www.eshare.go.kr/UserPortal/Upv/UprResrcGym/index.do?rsrc_no=HF08N0505407)과 [국제뉴스 행사 사진](https://www.gukjenews.com/news/articleView.html?idxno=2468346)을 참고해 잔디의 방향, 골대, 계단과 본관 정면을 구성했습니다. [학교 상징](https://school.cbe.go.kr/mansung-e/M010205/index.do)을 참고해 교표와 깃발을 단순화해 그렸습니다.
- 2024년 9월 카카오맵 로드뷰에서 [운동장 남쪽](https://map.kakao.com/?panoid=1185186764&pan=12&tilt=2&zoom=1&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598285.0&urlY=970268.0), [남쪽 진입 경사로](https://map.kakao.com/?panoid=1185180867&pan=37&zoom=0&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598271.0&urlY=970180.0), [동쪽 별관](https://map.kakao.com/?panoid=1185186970&pan=265&zoom=0&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598551.0&urlY=970607.0)을 대조했습니다. 사진과 로드뷰 원본, 학생과 교실 내부는 포함하지 않았습니다.
- 운동장을 0 m로 놓고 서쪽 계단 위를 약 +4.9 m, 본관 앞을 약 +1 m, 남쪽 진입로 아래를 약 −3 m로 모델링했습니다. 0.5 m 간격의 높이 데이터를 게임과 비행 시뮬레이터에서 공유합니다. 고도계는 기체 바로 아래의 지면을 기준으로 표시합니다. 이 높이와 건물 치수, 보이지 않는 면과 수목 배치는 추정이며 실제 측량이나 드론 운항에 사용할 수 없습니다.
- [Poly Haven의 CC0 자산](https://polyhaven.com/license) 중 [Tree Small 02](https://polyhaven.com/a/tree_small_02)를 Blender에서 여러 각도로 렌더링해 사용했습니다. 표면과 하늘에는 Red Brick 03, Asphalt 02, Concrete Wall 004, Grass Path 2, Road Damaged Clean, Kloofendal 48d Partly Cloudy PureSky를 사용했습니다.
