# 잔광  /  AFTERGLOW

해진항이 봉쇄되기 전, 제보자가 남긴 영상을 소하동 보관함에서 꺼내 부두로 전달하는 3인칭 게임입니다. Windows x64 해온 플레이어에서 실행합니다. 임무 하나를 마치면 같은 도시에서 자유롭게 돌아다닐 수 있습니다.

![해온 네이티브에서 캡처한 해진로](../../docs/afterglow.png)

## 플레이

배포본은 압축을 풀고 `game` 폴더 옆의 `Haeon.exe`를 실행합니다. 첫 화면에서 주황색 엠버 GT 옆에 서 있습니다. **E**를 눌러 탑승하세요.

1. 미니맵의 노란 선을 따라 북쪽으로 이동합니다. 보관함 근처에서 S로 감속하고 E로 내립니다.
2. 불이 켜진 보관함 가까이 걸어가 E로 영상을 회수합니다. 순찰차가 접근하므로 바로 차로 돌아가세요. 추적 막대가 가득 차면 영상을 다시 회수해야 합니다.
3. 동부와 남부의 중계기 표식을 순서대로 차로 통과합니다. 회전하기 전에 속도를 줄이고 교차로에서 방향을 바꾸세요.
4. 컨테이너가 있는 은신처에 도착하면 차에서 내려 보관함에서 E를 누릅니다. 소요 시간과 충돌 횟수가 보상에 반영됩니다.

| 키 | 동작 |
|---|---|
| W A S D, 마우스 | 걷기 및 시점 회전. 차에서는 가속, 제동과 후진, 좌우 조향 |
| E 또는 F | 승하차와 영상 회수 및 인계 |
| Shift, Space | 달리기와 점프. 운전 중 Space는 핸드브레이크 |
| C, M, T | 시점 전환, 지도, 라디오 |
| Q | 차량을 가까운 도로에 복귀 |
| F5, F9 | 진행 상황 저장, 불러오기. 저장 파일은 game/progress.json |
| P, F1 | 일시 정지와 도움말, 화면 표시 전환 |
| R, H | 처음부터 다시 시작, 완료 후 같은 의뢰 다시 받기 |
| Esc | 마우스 잠금 해제 후 다시 눌러 종료 |

## 빌드와 검증

저장소 루트에서 실행합니다. 엔진을 직접 빌드하려면 CMake 3.24 이상, MSVC C++20 x64 도구, Windows SDK의 FXC 및 DXC가 필요합니다. CLI는 Python 3.11 이상에서 동작합니다. 실행 파일만 사용하는 경우 제작 도구가 필요 없습니다.

```powershell
cmake -S . -B build -DBUILD_TESTING=OFF
cmake --build build --config Release --target Haeon
.\haeon.cmd validate examples/Afterglow
.\haeon.cmd simulate examples/Afterglow --ops "@examples/Afterglow/route.json"
.\haeon.cmd run examples/Afterglow --quality high
.\haeon.cmd build examples/Afterglow --quality high --out out/Afterglow
.\haeon.cmd verify out/Afterglow
```

`route.json`은 이동과 상호작용 입력만으로 진행합니다. 마지막 `snapshot.state.stage`는 5이며, `motorOn`은 false입니다. 저장 시점부터 이어서 재생하는 회귀 테스트는 `tests/test_engine.py`의 `test_afterglow_contract`입니다. 저사양에서는 medium을 권장합니다.

## 제작 파일

- **art/Ember_GT.blend**에 차체, 유리, 휠, 디스크와 등화류가 있습니다.
- **art/Courier.blend**는 해온 T 자세의 캐릭터 원본입니다. **art/Performance.blend**의 Action Editor에서 Idle, Walk, Run, Jump, Sneak, Reach 동작을 확인할 수 있습니다.
- **art/Haejin.blend**는 도심과 부두의 배치 확인용입니다. 실제 노면 반사, 실내 조명, 그레이딩과 HUD는 해온에서 계산합니다.
- **src/afterglow.hpp**에서 차량과 보행, 추격, 임무를 제어합니다. **src/shift_hud.inl**은 지도와 안내를 그립니다. **world.afterglow**는 이 예제에서 사용하는 전용 설정입니다.
- 상점 내부와 교통은 단순화했습니다. 도로 밖의 가로등, 보행자와 소품에는 개별 충돌 판정이 없습니다. 승차 자세에는 손 뻗기 동작을 응용했고 문 개폐와 운전석 내부는 생략했습니다. 모바일과 웹용 장면은 제공하지 않습니다.

아래 순서는 스크립트에서 모델과 프로젝트를 다시 만드는 절차입니다. 기존 제작 파일을 다시 쓰므로 수작업으로 수정한 원본은 따로 보관하세요. Blender 4.5, Python의 NumPy, SciPy, Pillow 및 Windows 맑은 고딕 글꼴을 사용합니다. 네 개의 외부 재질 파일은 assets에 포함되어 있습니다.

```powershell
$art = 'examples/Afterglow/art'
blender -b --python-exit-code 1 -P "$art/garage.py"
python "$art/perform.py"
python "$art/audio.py"
python "$art/avenue.py"
blender -b --python-exit-code 1 -P "$art/district.py"
```

## 출처

[CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/)의 140_06, 07_01, 09_01, 16_01, 15_06, 105_18을 사용했습니다. 수집 지원은 NSF Grant #0196217입니다. 촬영 데이터 자체는 재판매할 수 없습니다. 자세한 내용은 [모션 가이드](../../docs/mocap.md)에 있습니다.

노면은 Rob Tuytel의 [Asphalt 02](https://polyhaven.com/a/asphalt_02), 반사 환경은 Grzegorz Wronkowski의 [Modern Evening Street](https://polyhaven.com/a/modern_evening_street)를 사용했습니다. 두 자료 모두 Poly Haven의 CC0 에셋입니다. 차량 효과음은 해온의 art/motor.py를 바탕으로 만들었고 라디오 음악과 빗소리 등은 art/audio.py에서 합성했습니다.
