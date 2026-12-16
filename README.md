# Haeon Native

**A C++20 3D game engine for Windows, driven by a JSON CLI.** The renderer, HLSL shaders, collision detection, rigid-body solver, scene runtime and replay protocol live in this repository.

![Vesper rendered by Haeon Native](docs/vesper.png)

해온 네이티브는 에이전트가 터미널에서 게임을 만들고 직접 플레이해 결과를 확인할 수 있는 Windows x64용 3D 게임 엔진입니다. 렌더러는 Direct3D 11을 통해 GPU를 제어하고 물리 솔버는 CPU에서 고정 시간 간격으로 동작합니다. 외부 게임 엔진, 렌더링 프레임워크, 물리 라이브러리를 링크하지 않습니다.

**0.2.0 · 개발 프리뷰** — 대형 3D 게임 제작에 필요한 기반을 개발하는 단계입니다. 현재 검증 대상은 Windows 단일 플레이어와 두 예제 장면입니다. [구조와 한계](docs/architecture.md) · [검증 기록](docs/validation.md)

## 1. 소스에서 빌드하기

Windows x64, Visual Studio 2022 이상에서 C++ 데스크톱 워크로드와 Windows SDK의 `fxc.exe`, CMake 3.24 이상, Python 3.11 이상을 준비합니다. CLI에는 Python 표준 라이브러리만 사용합니다. PowerShell에서 이 저장소의 루트로 이동해 실행합니다.

```powershell
.\haeon.cmd rebuild
.\haeon.cmd doctor
.\haeon.cmd test
```

`rebuild`가 C++ 코드와 HLSL 셰이더를 컴파일하고 네이티브 테스트를 실행합니다. 결과는 `bin/Haeon.exe`입니다. Windows 실행 패키지에 이미 들어 있는 플레이어를 사용할 때는 다시 빌드하지 않아도 됩니다.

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

## 4. 에이전트 연결

| 목적 | 진입점 |
|---|---|
| 에이전트 작업 절차 | [프로젝트 스킬](.agents/skills/haeon-native/SKILL.md) |
| 명령 20개와 런타임 연산 36개 | [CLI 명세와 JSON Lines 예제](docs/control.md) |
| 프로젝트 포맷, 재질, 물리, 게임 규칙 | [장면 제작 명세](docs/project.md) |
| 기계 판독용 인터페이스 | `.\haeon.cmd schema cli`, `schema project`, `schema ops` |
| 렌더링 소스 | [Direct3D 11 구현](src/renderer.cpp) · [HLSL](shaders/scene.hlsl) |
| 물리 소스 | [솔버](src/physics.cpp) · [수치 테스트](tests/physics_tests.cpp) |
| 예제 생성 코드 | [Vesper](examples/create_vesper.py) · [Foundry](examples/create_foundry.py) |

장면 편집과 테스트에는 GUI가 필요 없습니다. `live`와 `send`는 실행 중인 게임을 조작하고 `rpc`는 한 프로세스에서 여러 요청을 처리합니다. `record`는 리플레이를 PNG 프레임으로 출력합니다. 저장소의 CI 설정은 Windows에서 빌드, 네이티브 테스트, CLI 통합 테스트, 배포본 해시 검사를 수행합니다.
