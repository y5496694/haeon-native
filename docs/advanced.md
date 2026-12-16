# 0.4 제작과 운영 가이드

저장소 루트에서 실행합니다. PowerShell 예시의 `.\haeon.cmd`는 다른 운영체제에서 `python3 cli/haeon.py`로 바꿀 수 있습니다. Windows 전용 명령은 아래에 별도로 표시합니다. 입력에는 `@파일`, 표준 입력 `-` 또는 JSON 문자열을 사용합니다. 빌드 산출물은 새 경로를 지정합니다.

## GPU 광선 추적

```powershell
.\haeon.cmd init .\Hall --template atrium
.\haeon.cmd patch .\Hall "@examples/reflections.patch.json"
.\haeon.cmd capture .\Hall --size 1280x720 --quality high --no-hud --out .\mirror.png
.\haeon.cmd benchmark .\Hall --size 1280x720 --quality medium --frames 90 --driver hardware --no-hud
.\haeon.cmd run .\Hall
```

![Atrium의 금속 표면 반사](rt.png)

Windows D3D11의 기본값은 광선 추적 끄기입니다. `{"op":"rt","enabled":true}`를 `capture`, `benchmark`, `send` 등의 연산 목록에 넣어 런타임에 바꿀 수 있습니다. 계속 사용하려면 `world.raytrace`를 패치하세요.

| world 필드 | 기본값 | 조절 대상 |
|---|---|---|
| rayRange | 40 | 반사 및 가림 판정 거리(m) |
| rayBudget | 100000 | 가속 구조 삼각형 상한. 허용 범위 1~1,000,000 |
| rayRoughness | 0.44 | 광선을 발사할 표면의 최대 거칠기 |
| rayShadows | true | 태양 방향 가림 판정 추가 |

`metrics.rayTriangles`, `rayNodes`, `omittedTriangles`, `bvhBuilds`, `bvhRefits`를 확인하세요. 반사 예제 패치는 거칠기 한도를 0.2로 낮추고 태양 광선 검사를 끕니다. 거리와 예산 때문에 제외된 물체는 반사에 나타나지 않습니다. CPU가 표면적 비용으로 BVH를 구성하고 스킨이나 변환이 바뀌면 경계를 갱신합니다. HLSL이 화면 밖 물체를 포함해 월드 공간에서 가장 가까운 삼각형을 찾습니다. 반사 지점의 색은 기본 재질과 직접광에 기반합니다. 단일 반사, 불투명 삼각형 중심이며 DXR, 다중 반사, 텍스처를 전부 재평가하는 간접 조명은 지원하지 않습니다. 고품질 정지 화면의 간접광은 [오프라인 경로](production.md)를 사용합니다.

## 가상화 지오메트리

```powershell
.\haeon.cmd init .\Level
.\haeon.cmd virtualize .\facade.obj --out .\facade.hvg --leaf 256
.\haeon.cmd asset .\Level facade .\facade.hvg
'[{"op":"add","path":"/entities/facade","value":{"kind":"virtual","asset":"facade","mat":"slate","at":[0,0,0]}}]' | .\haeon.cmd patch .\Level -
```

위 예시는 새 프로젝트의 기본 재질 `slate`를 사용합니다. 원본 OBJ의 위치·법선·UV와 면을 읽고 경계를 보존해 계층을 만듭니다. 재질은 엔진에서 지정합니다. `--leaf`는 말단의 삼각형 개수(64~2048)입니다. 열린 경계가 매우 많은 모델은 분할하거나 중복 정점을 정리하세요.

`world.geometryPages`는 동시 페이지 상한(기본 64, 1~4096)입니다. 화면에 보이는 루트 수 이상이어야 합니다. `world.pixelError`가 작을수록 높은 해상도를 선택합니다. 각 단계의 오차는 근사값입니다. `geometry`는 가시성을 다시 계산해 `sourceTriangles`, `triangles`, `selected`, `resident`, `bytes`, `newPages`, `reads`, `evicted`를 반환합니다. `bytes`는 상주 정점과 인덱스의 CPU 바이트 합계입니다. 페이지 수는 전체 GPU 메모리 상한을 뜻하지 않습니다.

Windows와 모바일은 파일의 필요한 구간을 동기식으로 읽고 오래 사용하지 않은 페이지를 교체합니다. 웹은 먼저 HVG 전체를 가상 파일 시스템에 적재합니다. 대규모 지형은 별도의 비동기 [월드 타일](production.md)을 사용합니다. 이 버전은 임의 삼각형의 물리 충돌을 생성하지 않으므로 콜라이더는 따로 작성하세요.

## 캐릭터와 상태 전환

```powershell
.\haeon.cmd init .\Rig --template studio
.\haeon.cmd simulate .\Rig --ops "@examples/Studio/route.json" --save .\rig-save.json
.\haeon.cmd capture .\Rig --load .\rig-save.json --out .\rig.png
.\haeon.cmd run .\Rig
```

![Studio의 스킨 메시와 IK](studio.png)

F는 팔 들기, G는 목표점에 손목 맞추기, H는 휴식입니다. [모델과 계층을 만드는 스크립트](../examples/create_studio.py)는 Python 표준 라이브러리를 사용합니다. `python examples/create_studio.py .\Generated`로 새 경로에 재생성합니다.

- `animator`는 모델 엔티티에 지정하는 배열입니다. 매 틱 `when`의 상태 키가 모두 일치하는 첫 항목이 이깁니다. 조건 없는 마지막 항목은 기본 전환입니다. 예시는 [Studio](../examples/Studio/project.json)를 참고하세요.
- `clip`의 `fade` 단위는 60Hz 틱입니다. `rate`는 재생 배수, `loop:false`는 마지막 프레임 유지입니다. 그래프가 지정된 모델에서는 다음 틱의 전환 규칙도 확인하세요.
- `layer`는 선택한 노드와 자손에 한 개의 오버레이를 적용합니다. `additive:true`는 바인드 자세 기준의 차이를 더합니다. `weight:0` 또는 `clip` 생략으로 해제합니다.
- `pose`로 GLB 노드 번호와 부모를 확인합니다. `ik`는 연결된 root, mid, tip 세 노드가 필요합니다. `target`과 `pole`은 모델 공간의 목표점과 굽힘 방향 기준점입니다. 도달 거리를 제한하고 `weight`로 영향을 조절합니다. 같은 root를 지정하고 weight 0으로 해제합니다. 여러 체인은 순차적으로 계산합니다.
- GLB 2.0의 STEP, LINEAR, CUBICSPLINE 및 회전 보간을 지원합니다. CPU 스키닝은 정점당 관절 네 개까지 사용합니다. 모션 매칭, 얼굴 모프와 범용 리타기팅은 포함되지 않습니다.

## 영속 월드와 협동

```powershell
python -m pip install -r requirements-server.txt
.\haeon.cmd web examples/Foundry --out .\FoundryWeb
$room = .\haeon.cmd serve .\FoundryWeb --players 32 --shards 4 --hz 20 --interest 60 --store .\out\world.db | ConvertFrom-Json
try {
    if (-not $room.ok) { throw $room.message }
    $room.url
    '[{"op":"step","buttons":["F"],"frames":60},{"op":"state"}]' | .\haeon.cmd join $room.url --shard 1 --profile .\out\alice.profile --ops -
} finally {
    if ($room.session) { .\haeon.cmd server $room.session --stop }
}
.\haeon.cmd storage .\out\world.db --backup .\out\backup.db
.\haeon.cmd loadtest .\FoundryWeb --clients 128 --shards 4 --rounds 60 --hz 20 --store .\out\test.db
.\haeon.cmd browser .\FoundryWeb --device landscape --peers 2 --out .\coop.png
```

`rebuild --host-only`는 CMake와 C++20으로 전용 호스트와 테스트만 컴파일합니다. SDK에는 Windows 호스트가 들어 있습니다. Python 서버가 HTTP와 WebSocket을 처리하고 C++ 프로세스가 샤드별로 게임 상태를 확정합니다. 브라우저는 주소 뒤에 `?shard=1`을 붙이면 해당 월드를 선택합니다. 숫자는 0부터 시작합니다. 지정하지 않으면 최초 접속은 가장 덜 찬 월드에 배정합니다. `join`의 기본 월드는 0입니다.

| 설정 | 동작 |
|---|---|
| `--players` | 각 독립 월드의 접속 한도 1~32. 0은 정적 웹 제공 |
| `--shards` | 1~128개 독립 프로세스. 같은 월드에 참여할 때만 물리와 규칙을 공유 |
| `--hz` | 10, 12, 15, 20 중 선택. 60Hz 고정 틱을 묶어서 전송. 입력 적용도 해당 간격으로 올림 |
| `--interest` | 반경 밖 다른 플레이어를 전송에서 제외. 0은 제한 해제. 공통 월드 상태는 공유 |
| `--store` | 웹 루트 밖 SQLite WAL 파일. 게임 리비전과 샤드 수가 같은 경우에만 재시작 |
| `--profile` | CLI 재접속 키 파일. 서버 주소별로 따로 보관. 브라우저는 탭별 sessionStorage 사용 |

`/room.json`에서 가용 인원과 각 샤드 접속 수를 확인합니다. 압축 가능 클라이언트에는 `haeon.pack.v1`로 변경분을 묶어 보냅니다. 서버는 접속 직후와 40회마다 전체 상태를 보내고 중간에는 월드 변경분과 현재 보이는 플레이어 목록을 전송합니다. CLI와 브라우저는 직전 프레임 번호를 대조합니다.

약 1초마다 변경된 월드와 프로필의 상태를 한 트랜잭션에 저장합니다. 정상 종료 시 마지막 상태를 기록합니다. 비정상 종료 시 마지막 커밋 이후 진행은 손실될 수 있습니다. 빈 샤드는 정지합니다. 월드 DB는 단일 서버 프로세스가 관리합니다. `storage`가 무결성을 검사하며 `--backup`으로 생성한 사본은 `serve --store`의 입력이 됩니다. 로드 테스트에는 매번 새 DB 경로를 사용하세요.

기본 서비스 범위는 로컬 및 신뢰하는 사설망입니다. 프로필은 재접속용 비밀 값이므로 공개 저장소에 넣지 마세요. 공개 서비스용 로그인·TLS 종단, 운영자 권한, 서버 간 캐릭터 이전, 장애 조치와 매치메이킹은 별도 작업이 필요합니다. 하나의 거대한 공유 월드나 무중단 클러스터로 검증한 구성은 아닙니다.

## 네이티브 Android와 iOS

공유 C++ 시뮬레이션과 [OpenGL ES 3 렌더러](../mobile/runtime.cpp)를 앱에 직접 링크합니다. 앱은 로컬 싱글플레이를 지원합니다. 네트워크 플레이는 현재 브라우저와 CLI에서 가능합니다. 휴대폰·태블릿의 왼쪽 드래그로 이동하고 오른쪽으로 시점을 회전합니다. 사용·점프·초기화 외에 프로젝트 바인딩이 버튼으로 추가됩니다. 앱이 비활성화될 때 진행을 저장합니다. 이미지가 포함된 게임은 먼저 `python -m pip install -r requirements-mobile.txt`를 실행하세요.

### Android

```powershell
.\haeon.cmd android examples/Vesper --sdk D:\Android\Sdk --bundle dev.haeon.vesper --abi both --out .\Vesper.apk
```

JDK 17 또는 21, Android SDK platform 35, build-tools 35.0.0, NDK 28.2.13676358을 사용합니다. `JAVA_HOME`과 `ANDROID_HOME`을 설정하거나 `--sdk`, `--ndk`, `--tools`, `--jar`로 경로를 지정합니다. 대상은 API 28 이상입니다. `--abi`는 `arm64-v8a`(기본), `x86_64`, `both` 중 하나입니다. 디버그 키는 SDK의 `bin/debug.android.keystore`에 로컬 생성합니다. `--unsigned`는 디버깅을 끈 미서명 APK입니다. 배포용 서명 키, AAB와 스토어 업로드는 포함되지 않습니다.

### iOS

```powershell
.\haeon.cmd ios examples/Vesper --bundle dev.haeon.vesper --out .\VesperIOS
```

내보낸 폴더를 Mac으로 옮긴 후 완전한 Xcode와 CMake 3.24 이상, Python 3이 준비된 터미널에서 실행합니다.

```sh
cd VesperIOS
python3 build.py simulator
python3 build.py device
python3 build.py archive --team "$APPLE_TEAM_ID"
```

`simulator`는 시뮬레이터용 .app, `device`는 미서명 기기용 .app, `archive`는 서명용 팀과 현지 프로비저닝 환경이 필요한 .xcarchive를 대상으로 합니다. Mac에서는 최초 내보내기 명령에 `--mode simulator`, `--mode device` 또는 `--mode archive --team ID`를 붙여 바로 빌드할 수 있습니다. iPhone·iPad 가로 화면, iOS 16 이상을 대상으로 합니다. Apple 빌드는 현재 환경에서 실행 검증하지 못했습니다.

### 앱 안에서의 자동 검사

`android`와 `ios`에 `--ops "@examples/Vesper/route.json"`을 추가하면 앱이 기존 저장을 건너뛰고 매 실행 시 처음부터 자동 경로를 실행합니다. `step`, 게임 동작, `inspect`, `pose`, `geometry`, `stream`, `state`, `contacts`, `ray`, `path`, `look`, `event`, `audit`, `assert`가 지원됩니다. 결과는 앱 저장 파일 옆의 `haeon-report.json`에 기록됩니다. Android 디버그 앱에서는 `adb shell run-as dev.haeon.vesper cat files/haeon-report.json`으로 읽을 수 있습니다. iOS 시뮬레이터의 앱 데이터 컨테이너에서는 `Documents/haeon-report.json`을 읽습니다. 일반 플레이용 빌드에는 `--ops`를 생략하세요.
