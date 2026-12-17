# Haeon Native

**C++20 · Direct3D 11/12 · WebAssembly · WebGL 2 · OpenGL ES 3 · Authoritative co-op**

A 2D and 3D engine with a JSON command line for authoring, replay, rendering and multiplayer testing. Windows, browser and native mobile players share the C++ simulation and scene code.

[하련 2D 달빛고개 플레이](https://aiedue.ddns.net/haryeon-moon/) · [도트 플랫포머 제작과 CLI](docs/moonroad.md)

[하련 전투 플레이](https://aiedue.ddns.net/haryeon-bloom/) · [꽃비의 정원 제작과 CLI](docs/bloom.md) · [모션캡처 기본 라이브러리](docs/mocap.md) · [하련 3D 소환 컷신](docs/haryeon.md) · [만승초 교내 드론 비행과 Blender 제작](docs/flight.md) · [나래 호라이즌 플레이](https://aiedue.ddns.net/narae-horizon/) · [레이싱 제작](docs/marea.md) · [나래 계정과 서버 배포](docs/narae.md) · [에이두 앱스토어 등록](docs/appstore.md)

![나래 호라이즌 고스트 배틀](docs/horizon.png)

해온 네이티브는 에이전트가 터미널에서 게임을 만들고 직접 플레이해 결과를 확인할 수 있는 2D·3D 게임 엔진입니다. 데스크톱·휴대폰·태블릿에서 웹 빌드를 열 수 있습니다. 렌더러는 Direct3D 11·12, WebGL 2와 OpenGL ES 3를 통해 GPU를 제어하고 물리 솔버는 CPU에서 고정 시간 간격으로 동작합니다. 외부 게임 엔진, 렌더링 프레임워크, 물리 라이브러리를 링크하지 않습니다.

**0.13.2** · [나래 호라이즌과 차량 제작](docs/marea.md) · [Blender 제작·PULSE·컷신·카툰·2D](docs/authoring.md) · [연결 인계와 저장 복구](docs/standby.md) · [서버 분산과 월드 이동](docs/roaming.md) · [광선 추적·가상화 지오메트리·애니메이션·영속 서버·앱 빌드](docs/advanced.md) · [월드·웹·협동 제작 가이드](docs/production.md) · [에이전트 스킬](.agents/skills/haeon-native/SKILL.md) · [구조와 한계](docs/architecture.md) · [검증 기록](docs/validation.md)

| 제작 대상 | 빠른 시작 |
|---|---|
| [잔광 · 도심과 부두의 추격전](examples/Afterglow/README.md) | `.\haeon.cmd run examples/Afterglow --quality high` · E 승차 · M 지도 |
| 나래 호라이즌 | `.\haeon.cmd run examples/Marea --quality high` · W 출발 · G 시범 주행 |
| PULSE 광학 훈련장 | `.\haeon.cmd run examples/Pulse` |
| 블렌더 원본과 프로젝트 복제 | `.\haeon.cmd init .\Field --template pulse` |
| 컬렉션 일괄 갱신 | `.\haeon.cmd blender .\Field` |
| 횡스크롤과 탑다운 | `.\haeon.cmd run examples/Glade` · `.\haeon.cmd run examples/Harbor` |
| Windows | `.\haeon.cmd run examples/Vesper` |
| 오프라인 브라우저 | `.\haeon.cmd html examples/Vesper --out .\Vesper.html` |
| 모바일·태블릿 웹 | `.\haeon.cmd web examples/Vesper --out .\Web` |
| 모션 매칭과 표정 | `.\haeon.cmd run examples/Stride` |
| 관절과 가상화 메시 | `.\haeon.cmd run examples/Studio` |
| Android APK | `.\haeon.cmd android examples/Vesper --out .\Vesper.apk` |
| iPhone 및 iPad 프로젝트 | `.\haeon.cmd ios examples/Vesper --out .\VesperIOS` |
| 영속 서버 | `.\haeon.cmd serve .\Web --players 16 --shards 4 --store .\out\save.db` |
| 협동 서버 | `.\haeon.cmd serve .\Web --players 4` |
| 스트리밍 월드 | `.\haeon.cmd init .\Hills --template highlands --side 128` |
| 오프라인 패스 트레이싱 | `.\haeon.cmd trace examples/Atrium --out .\study.png --samples 16 --timeout 300` |

위 예시는 SDK 기준입니다. 소스 ZIP에서는 아래 빌드 과정이 먼저 필요합니다. 일반 프로젝트를 지원하는 독자 엔진이며, 목표한 상용 AAA 규모의 운영 안정성과 기능 범위는 아직 검증 중입니다.

## 0.11의 게임 제작 도구

기본 3D 원본 형식은 Blender입니다. [편집 가능한 원본](examples/Pulse/art/Pulse.blend)과 [컬렉션 목록](examples/Pulse/art/blender.json)을 함께 관리합니다. 해온에서 60Hz 카메라·액터 트랙과 이벤트를 조립하고, CLI로 장면을 플레이하거나 프레임을 녹화합니다. [카툰 프리셋](examples/toon-dusk.patch.json)과 [2D 게임 제작법](docs/authoring.md)도 제공합니다.

영속 서버는 미러링 시 플레이어 데이터를 묶어 저장합니다. [2,048개 로컬 연결 실험](docs/validation.md)에서 장애 전후 복구와 부하에 따른 틱 속도를 측정했습니다.

## 0.10의 조정 서버 복구

`--mirror`를 지정하면 접속을 담당하는 프로세스가 월드 조정 서버와 분리됩니다. 조정 프로세스가 종료되면 대기 프로세스가 두 저장소를 검사하고 마지막으로 처리한 입력 번호부터 이어갑니다. 같은 컴퓨터에서 서버 프로세스가 중단되는 경우를 대상으로 합니다. 전환 중 플레이 화면이 잠시 멈출 수 있습니다.

```powershell
python -m pip install -r requirements-server.txt
.\haeon.cmd web examples/Foundry --out .\RecoveryWeb
$game = .\haeon.cmd serve .\RecoveryWeb --players 16 --store out/a.db --mirror out/b.db | ConvertFrom-Json
$game.url
.\haeon.cmd server $game.session --switch
.\haeon.cmd server $game.session --stop
.\haeon.cmd storage out/a.db --compare out/b.db
```

[저장 시점별 강제 종료 시험](docs/standby.md) · [동시 접속과 응답 지연](docs/validation.md)

## 시뮬레이션 노드와 파티 이동

한 캐릭터를 다른 월드로 옮길 수 있습니다. 포털을 통과하면 같은 연결로 새 월드의 스냅샷을 받습니다. `travel`로 파티의 소속 월드도 한 번에 바꿀 수 있습니다. `node`는 별도 프로세스에서 C++ 시뮬레이션을 실행합니다. 시뮬레이션 노드가 사라지면 조정 서버가 다른 노드에 마지막 상태와 처리 중인 입력을 넘깁니다.

![두 번째 월드에 도착한 Android 클라이언트](docs/roaming-android.png)

아래 명령으로 한 컴퓨터에서 두 월드를 실행합니다. 반환된 주소를 브라우저로 열고 플레이를 누르세요. W 또는 터치 스틱으로 앞으로 약 2m 이동하면 화면의 월드 번호가 바뀝니다. 실험이 끝나면 `.\haeon.cmd server $room.session --stop`으로 종료합니다.

```powershell
python -m pip install -r requirements-server.txt
.\haeon.cmd web examples/Foundry --out .\FoundryWeb
$room = .\haeon.cmd serve .\FoundryWeb --players 16 --shards 2 --store .\out\realm.db --roaming --portals examples/portals.json | ConvertFrom-Json
$room.url
```

[다중 노드 구성과 파티 이동 예제](docs/roaming.md) · [월드 이동 및 장애 시험](docs/validation.md)

## 0.8의 애니메이션과 복구 기능

`Stride`에서 L 키를 누르면 걷기와 옆걸음 클립을 같은 보행 주기에 맞춰 대각선으로 이동합니다. [두 방향을 잇는 경로](examples/Stride/blend.json)를 실행하면 각 클립의 가중치와 관절 위치, 발을 디딘 횟수가 JSON에 담깁니다.

```powershell
.\haeon.cmd simulate examples/Stride --ops "@examples/Stride/blend.json"
.\haeon.cmd web examples/Stride --out .\StrideWeb
.\haeon.cmd browser .\StrideWeb --device tablet --ops "@examples/Stride/blend.json" --out .\stride.png
```

영속 서버는 C++ 시뮬레이션 프로세스가 중단되면 마지막으로 처리한 상태에서 해당 월드를 복구합니다. `loadtest --fault-round`로 장애가 발생한 회차의 입력을 다시 처리해 결과를 대조할 수 있습니다. `--durability`로 저장 시점을 선택하고 `server SESSION --checkpoint`로 실행 중인 서버의 저장을 요청할 수 있습니다. [조작법과 한계](docs/advanced.md) 및 [512명 단일 월드와 2,048명 멀티월드 복구 시험](docs/validation.md)을 참고하세요.

## 재질 제작과 렌더링

![Atelier의 구리 산화막과 청색 유약, 대리석 표면](docs/atelier.png)

`Atelier`는 엔진의 `surface` 명령과 [동일한 코드](cli/surfaces.py)로 만든 재질 네 개를 사용합니다. 위 장면은 Windows에서 D3D12 컴퓨트로 그렸습니다. 한 픽셀에 256개 표본을 누적했습니다. 브라우저와 Android에서는 같은 재질 데이터를 실시간 래스터화로 표시합니다.

```powershell
.\haeon.cmd init .\Lab --template atelier
.\haeon.cmd run .\Lab
.\haeon.cmd capture .\Lab --ops "@examples/atelier-path.json" --driver hardware --quality low --size 1280x720 --warmup 255 --no-hud --out .\study.png --timeout 400
.\haeon.cmd surface .\Lab cloth --preset weave --resolution 256 --scale 3 --seed 73
'[{"op":"replace","path":"/entities/globe0/mat","value":"cloth"}]' | .\haeon.cmd patch .\Lab -
```

대규모 방은 `serve WEB --players 512 --workers 4 --hz 20 --interest 3 --store out/world.db`로 실행할 수 있습니다. `--workers`는 같은 월드의 통신을 분담합니다. `--shards`는 물리와 게임 규칙이 독립된 월드 수를 지정합니다. [측정 기록](docs/validation.md)에는 단일 월드 512개 연결에서 초당 약 20회 갱신, 별도 시험에서 2개 월드 총 1,024개 연결의 저장 복구 결과가 있습니다. 서버와 부하 생성기를 한 Windows PC에서 실행한 수치입니다.

## 그래픽과 물리

![자체 D3D12 패스 트레이서로 그린 Atrium](docs/pathgpu.png)

위 이미지는 Intel UHD 770에서 1280×720으로 64회 누적한 결과입니다. Windows에서 `gpu`로 어댑터를 조회한 뒤 다음 명령으로 재현할 수 있습니다.

```powershell
.\haeon.cmd gpu
.\haeon.cmd capture examples/Atrium --ops "@examples/path.json" --driver hardware --quality low --size 1280x720 --warmup 63 --no-hud --out .\atrium.png --timeout 400
```

- `rt`의 `backend`로 D3D11 반사와 그림자, D3D12 컴퓨트, DXR 1.1을 선택합니다. DXR 경로는 WARP에서 검증했습니다. 실제 GPU의 DXR 성능과 동적 장면의 화질은 추가 검증이 필요합니다.
- `geometry`로 비동기 메시 교체를 관찰하고 웹의 `meshTransfer`로 부분 요청 횟수와 바이트를 확인합니다.
- `ccd`를 켠 구형 강체는 이동 중에 충돌 시점을 계산합니다. `sweep`은 구의 이동 경로에서 처음 만나는 물체와 접촉점을 반환합니다.
- `server`와 `loadtest`에서 샤드별 시뮬레이션 속도, 지연, 송신 대기열의 갱신 병합 횟수를 읽을 수 있습니다. [실측값](docs/measurements-0.7.json)과 [측정 방법](docs/validation.md)을 함께 확인하세요.

## 기존 예제

![D3D11에서 광선으로 계산한 실시간 반사](docs/rt.png)

위 장면은 Windows에서 [반사 설정](examples/reflections.patch.json)을 적용해 촬영했습니다. HLSL이 삼각형과 광선의 교차를 계산합니다. `examples/Studio`에서는 GLB 스킨, 상태 전환, 역운동학과 카메라 거리에 따른 메시 페이지 교체를 확인할 수 있습니다.

`examples/Stride`는 GLB 관절의 자세와 속도, 다음 0.6초의 이동 경로를 비교합니다. F로 걷기, G로 달리기, H로 정지, J와 K로 미소와 눈 깜박임, L로 대각선 보행을 시험하세요. 에이전트는 아래 명령으로 같은 동작을 재현하고 위치와 표정 가중치를 읽을 수 있습니다.

```powershell
.\haeon.cmd simulate examples/Stride --ops "@examples/Stride/route.json"
```

![Android 15 에뮬레이터에서 세 클라이언트가 공유한 강체 실험](docs/coop-native.png)

Windows, Android 네이티브 앱과 Chrome이 한 서버에 접속한 상태에서 Android가 지지대를 해제했습니다. [재현 절차와 앱 빌드](docs/advanced.md)에 `--connect` 설정을 정리했습니다. [검증 기록](docs/validation.md)에는 단일 월드에 512개 WebSocket 연결을 열고 한 입력의 전달 여부를 검사한 결과와 서버 재시작 후 512개 프로필의 복구 결과가 있습니다. GPU를 사용하는 플레이어 512명의 성능은 측정하지 않았습니다. iOS는 Xcode 빌드 소스를 내보냈으며 Mac과 실기기 검증이 남아 있습니다.

## 웹 샘플 모음 실행

웹 ZIP을 푼 뒤 `index.html`이 있는 디렉터리에서 `python -m http.server 8000 --bind 127.0.0.1`을 실행하고 브라우저로 `http://127.0.0.1:8000/`을 여세요. Vesper, Northfall, Foundry, Stride, Studio, Atelier, Pulse, Glade, Harbor를 선택할 수 있습니다. 키보드 방향키로 장면을 전환하거나 모바일에서 썸네일을 옆으로 밀어 선택하세요. 종료할 때는 터미널에서 Ctrl+C를 누릅니다.

Windows SDK 또는 WebAssembly를 빌드한 소스 트리에서는 `python examples/collection.py --out .\Games.zip`으로 아홉 장면을 생성하고 검증합니다. 개별 게임은 `web` 명령으로 내보낼 수 있습니다.

## 1. 소스에서 빌드하기

Windows x64, Visual Studio 2022 이상에서 C++ 데스크톱 워크로드와 Windows SDK의 `fxc.exe`와 `dxc.exe`, CMake 3.24 이상, Python 3.11 이상을 준비합니다. 로컬 프로젝트 편집과 네이티브 실행에는 Python 표준 라이브러리만 사용합니다. PowerShell에서 이 저장소의 루트로 이동해 실행합니다.

```powershell
.\haeon.cmd rebuild
.\haeon.cmd doctor
.\haeon.cmd test
```

`rebuild`가 C++ 코드와 HLSL 셰이더를 컴파일하고 네이티브 테스트를 실행합니다. 결과는 `bin/Haeon.exe`입니다. Windows 실행 패키지에 이미 들어 있는 플레이어를 사용할 때는 다시 빌드하지 않아도 됩니다.

웹 대상은 emsdk 4.0.14를 활성화한 터미널에서 다음을 실행합니다. `aiohttp`는 서버와 네트워크 클라이언트에, Playwright는 선택적인 웹 자동 검사에 사용합니다. 웹 게임을 플레이하는 기기에 이 개발 도구들은 필요 없습니다.

```powershell
.\haeon.cmd rebuild-web
python -m pip install -r requirements-qa.txt
.\haeon.cmd web examples/Vesper --out .\Web
.\haeon.cmd browser .\Web --device phone --play --out .\phone.png
$room = .\haeon.cmd serve .\Web --players 4 | ConvertFrom-Json
$room.url
```

같은 PC에서 반환된 주소를 두 브라우저로 열면 협동할 수 있습니다. 종료 명령은 `.\haeon.cmd server $room.session --stop`입니다. 다른 기기에서 플레이하려면 [사설망 실행 절차](docs/production.md)를 참고하세요.

![두 브라우저로 함께 플레이한 Vesper](docs/coop.png)

## 2. 게임 실행과 자동 플레이

```powershell
.\haeon.cmd init .\Garden --template vesper
.\haeon.cmd run .\Garden
.\haeon.cmd simulate .\Garden --ops "@Garden/route.json" --save .\ending.json
.\haeon.cmd capture .\Garden --quality high --size 1600x900 --out .\garden.png
```

**Vesper · 조수의 정원**에서 청록색 조각 세 개를 모은 뒤 금빛 문을 통과하세요. `route.json`은 이동 입력과 상태 검사를 담은 리플레이입니다. 자동 플레이가 성공하면 결과에 `"won":true`가 표시됩니다.

| 입력 | 동작 |
|---|---|
| WASD · 마우스 | 이동 · 시선 회전 |
| Shift · Space · E | 달리기 · 점프 · 가까운 물체와 상호작용 |
| F1 · P · R | HUD 전환 · 일시 정지 · 재시작 |
| F5 · F9 | 저장 · 같은 리비전의 저장 복원 |
| Esc · 클릭 | 마우스 해제 · 다시 잡기. 해제 상태에서 Esc로 종료 |

![Foundry rigid body simulation](docs/foundry.png)

**Foundry · 중력 실험**은 상자 40개와 구체 7개를 사용합니다. F 키로 받침대를 제거하면 중력과 충돌로 구조가 무너집니다. 아래 두 명령으로 같은 장면을 직접 실행하거나 자동으로 검증할 수 있습니다.

```powershell
.\haeon.cmd run .\examples\Foundry
.\haeon.cmd simulate .\examples\Foundry --ops "@examples/Foundry/route.json"
```

## 3. 빈 프로젝트에서 상호작용 만들기

```powershell
.\haeon.cmd init .\MyGame
.\haeon.cmd patch .\MyGame "@examples/beacon.patch.json" --dry-run
.\haeon.cmd patch .\MyGame "@examples/beacon.patch.json"
.\haeon.cmd simulate .\MyGame --ops "@examples/beacon.ops.json"
.\haeon.cmd build .\MyGame --out .\Release
.\haeon.cmd verify .\Release
.\Release\Haeon.exe
```

고리 재질과 프리팹을 추가하고, 플레이어가 가까이 간 후 E 키로 수집할 수 있는지 검사합니다. `build`는 새 경로에 실행 파일과 게임 데이터, SHA-256 목록을 만듭니다. 게임 실행에는 Python과 개발 도구가 필요 없습니다. **배포할 때는 Release 폴더 전체를 함께 전달하세요.**

## 4. 월드와 조명

**Northfall**은 타일 팩에서 필요한 부분을 읽어 지형, 식생, 정적 충돌체를 생성합니다. 실험한 128×128 월드는 16.384km × 16.384km입니다. 아래 이미지는 Windows 실시간 렌더러에서 캡처했습니다.

![Northfall streamed environment](docs/highlands.png)

**Atrium**은 재질과 조명을 비교하는 장면입니다. 아래 결과는 CPU 오프라인 패스 트레이서에서 픽셀당 64샘플과 최대 5회 반사 설정으로 출력했습니다. [실시간 환경 반사 결과](docs/ibl.png)도 확인할 수 있습니다.

![Atrium CPU path tracing](docs/atrium.png)

## 5. 에이전트 연결

| 목적 | 진입점 |
|---|---|
| 에이전트 작업 절차 | [프로젝트 스킬](.agents/skills/haeon-native/SKILL.md) |
| 명령 39개와 런타임 연산 50개 | [CLI 명세와 JSON Lines 예제](docs/control.md) |
| 프로젝트 포맷, 재질, 물리, 게임 규칙 | [장면 제작 명세](docs/project.md) |
| 기계 판독용 인터페이스 | `.\haeon.cmd schema cli`, `schema project`, `schema ops` |
| 월드 분할과 적재 | [공간 분할](cli/terrain.py) · [타일 로더](src/stream.cpp) |
| 협동 | [전용 서버](src/host.cpp) · [월드 상태](cli/room.py) · [접속 및 전송](cli/gateway.py) |
| 브라우저 | [C++ 브리지](src/web.cpp) · [WebGL 2](web/gl.js) · [터치 UI](web/player.js) |
| 오프라인 렌더링 | [경로 추적](src/trace.cpp) |
| 렌더링 소스 | [Direct3D 11](src/renderer.cpp) · [Direct3D 12](src/pathgpu.cpp) · [래스터화](shaders/scene.hlsl) · [패스 트레이싱](shaders/path.hlsl) |
| 물리 소스 | [솔버](src/physics.cpp) · [수치 테스트](tests/physics_tests.cpp) |
| 예제 생성 코드 | [Vesper](examples/create_vesper.py) · [Foundry](examples/create_foundry.py) |

장면 편집과 테스트에는 GUI가 필요 없습니다. `live`와 `send`는 실행 중인 게임을 조작하고 `rpc`는 한 프로세스에서 여러 요청을 처리합니다. `record`는 리플레이를 PNG 프레임으로 출력합니다. 저장소의 CI 설정은 Windows에서 빌드, 네이티브 테스트, CLI 통합 테스트, 배포본 해시 검사를 수행합니다.
