# 나래 플라이트 · 만승초등학교

해온 네이티브의 벡터 수학과 C++ 비행 시뮬레이션을 WebAssembly로 묶고, 전용 WebGL 2 렌더러로 광혜원 일대를 표시합니다. PC에서는 HTML 파일을 Chrome 또는 Edge로 열면 됩니다. 지도나 로그인 서버에 접속하지 않아도 비행할 수 있습니다. 휴대폰은 WebGL 2와 DecompressionStream을 지원하는 브라우저에서 HTML을 여세요. 파일 앱의 미리보기에서는 스크립트가 실행되지 않을 수 있습니다.

## 조작

| 입력 | 동작 |
|---|---|
| W A S D · Q E | 수평 이동 · 하강과 상승 |
| 마우스 드래그 · 방향키 · 휠 | 시선 회전과 확대 |
| Shift · Ctrl | 빠른 비행과 정밀 이동 |
| C · R · L | 학교 자동 선회 · 처음 위치로 복귀 · 낮과 노을 전환 |
| P · H · M | 사진 저장 · 계기판 숨기기 · 장소 선택 |
| 1 · 2 · 7 · 8 · 9 | 학교 상공 · 운동장 · 남쪽 진입로 · 동쪽 별관 · 본관 현관 |
| 3 · 4 · 5 · 6 | 광혜원 시가지 · 칠장천 · 면 일대 전경 · 터미널 |

터치 화면에서는 왼쪽 패드로 이동하고 오른쪽 패드로 회전과 고도를 조정합니다. 빈 화면을 드래그하면 위아래로 볼 수 있습니다. 왼쪽 위 학교 이름을 누르면 장소 목록이 열립니다. 카메라 버튼은 계기판을 제외한 사진을 저장합니다.

## 에이전트와 빌드

저장소 루트에서 실행합니다. Windows 이외의 환경에서는 `python cli/haeon.py`를 사용합니다. 빌드에는 Python, 시뮬레이션에는 Node.js, 사진 촬영에는 Chrome과 Python용 Playwright가 필요합니다. `python -m pip install -r requirements-qa.txt`로 촬영 의존성을 준비할 수 있습니다.

```powershell
.\haeon.cmd flight build --out flight.html
.\haeon.cmd flight simulate --place 2 --ops "@samples/Gwanghyewon/route.json"
.\haeon.cmd flight capture --place 8 --out east.jpg
.\haeon.cmd flight capture --place 2 --ops "@samples/Gwanghyewon/route.json" --dusk --out dusk.jpg
```

`--ops`에는 JSON 배열이나 @파일 경로를 지정합니다. 각 구간의 `frames`는 60Hz 기준입니다. `forward`, `right`, `climb`, `turn`, `tilt`는 −1에서 1까지이며 회전과 기울기의 단위는 rad/s입니다. `fast`는 −1, 0, 1 순으로 정밀, 기본, 가속입니다. `tour`가 1이면 자동 선회합니다. `place`는 1부터 9까지의 시작 위치로 초기화합니다. 경로당 최대 512개 구간과 36,000프레임을 지원합니다.

## Blender 편집

`samples/Gwanghyewon`에서 실행합니다. Blender 4.3으로 생성과 재내보내기를 확인했습니다. 배포된 Blender 파일을 따로 저장해 작업하거나 첫 번째 명령으로 원본을 생성합니다. 생성 스크립트가 `gen/Mansung.blend`를 덮어쓰므로 편집본은 다른 이름으로 저장하세요.

```powershell
blender -b --factory-startup --python-exit-code 1 --python campus.py
blender -b edited.blend --disable-autoexec --python-exit-code 1 --python export_edit.py
python bundle.py edited.html
```

학교 메시의 정점, 면, 재질을 수정할 수 있습니다. 내보낼 별도 메시에는 사용자 속성 `haeon_export`를 켭니다. 삼각형과 사각형을 지원합니다. 셰이더 종류는 재질의 `surface` 값으로 정합니다. 배경 지면은 기준용이며 게임에서는 지형 및 지도 데이터로 대체됩니다. 건물 벽과 지붕의 충돌 상자는 `haeon_obstacles`에 저장됩니다. 건물 위치나 크기를 바꿀 때는 campus.py의 solid 상자나 해당 속성도 갱신해야 합니다. Blender 뷰포트에서는 게임 전용 유리 반사와 수목 음영이 다르게 보입니다.

## 지도와 시뮬레이션 다시 생성하기

같은 폴더에서 아래 순서로 실행하면 포함된 지리 자료에서 지역을 재구성합니다. geo.py가 로컬 임시 캐시 scene.pkl을 생성합니다. 다른 출처에서 받은 캐시는 사용하지 마세요. 하늘과 표면 텍스처는 gen에 포함됩니다.

```powershell
python -m pip install -r requirements.txt
python geo.py
python town.py
python raster.py
python canopy.py
blender -b --factory-startup --python-exit-code 1 --python campus.py
em++ -I../../src flight/flight.cpp -std=c++20 -O3 --no-entry -sSTANDALONE_WASM=1 "-sEXPORTED_FUNCTIONS=_height_buffer,_body_buffer,_aircraft,_elevation,_reset,_tick" -o gen/flight.wasm
python bundle.py flight.html
```

## 재현 범위와 근거

[학교 공식 위치](https://school.cbe.go.kr/mansung-e/M010209/)와 [운동장 남쪽에서 본 본관](https://map.kakao.com/?panoid=1185186764&pan=16&zoom=3&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598285.0&urlY=970268.0), [동쪽의 본관과 별관](https://map.kakao.com/?panoid=1185186970&pan=265&zoom=0&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598551.0&urlY=970607.0), [측면 담장](https://map.kakao.com/?panoid=1185186965&pan=250&zoom=0&map_type=TYPE_MAP&map_attribute=ROADVIEW&urlX=598504.0&urlY=970664.0), [운동장 정비 보도](https://www.yna.co.kr/view/AKR20101101184000064)를 참고했습니다. 카카오맵 로드뷰는 2024년 9월 촬영분입니다. Esri World Imagery는 배치 대조에만 사용했습니다. 로드뷰 원본과 항공사진을 게임에 포함하지 않았습니다.

본관의 벽돌과 창 배열, 중앙 돌출부, 태양광 설비, 별관 색, 차양과 옹벽을 수작업으로 모델링했습니다. 시계 디테일, 현관 글자 위치, 교사 뒤쪽, 체육관과 수목은 일부 추정입니다. 실제 학생, 교실 내부, 사람이나 차량의 이동 기록은 포함하지 않습니다. 운동장 주변은 평탄화했으며, 시가지 높이와 일부 건물은 절차적으로 생성했습니다. 약 3.1 × 3.1km 안에서 자유 비행이 가능한 가상 풍경입니다. 실제 운항·측량에 사용할 수 없습니다.

## 자료 표시

- 도로와 수계, 토지 이용은 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) 자료를 사용했습니다. 2026-12-17 추출본에서 게임에 필요한 태그를 선별했습니다. [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 적용 자료와 변환 코드는 샘플 안의 region.xml, geo.py 및 local.py에 있습니다.
- 건물은 [Overture Maps Foundation](https://docs.overturemaps.org/attribution/) 2026-11-18.0 추출본입니다. buildings_*.json에 기능별 출처를 보존했습니다. [East Asian Buildings](https://doi.org/10.5281/zenodo.8174931) 자료는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)이며 OSM planet 출처는 ODbL 1.0입니다. 경계를 단순화하고 높이와 재질을 추정했습니다. ODbL 적용 파생 데이터베이스는 같은 조건으로 제공합니다.
- [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)의 표고 데이터를 보간했습니다. Contains modified Copernicus Sentinel data (2025). [Sentinel-2 L2A](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 2025-07-10 관측분을 원거리 지표에 사용했습니다.
- 하늘과 노면의 표면 질감은 [Poly Haven](https://polyhaven.com/license)의 CC0 자료 Kloofendal 48d Partly Cloudy PureSky 및 Road Damaged Clean을 가공해 사용했습니다.
