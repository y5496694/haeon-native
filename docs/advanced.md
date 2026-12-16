# 0.7 제작과 운영 가이드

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

`metrics.rayTriangles`, `rayNodes`, `omittedTriangles`, `bvhBuilds`, `bvhRefits`를 확인하세요. 반사 예제 패치는 거칠기 한도를 0.2로 낮추고 태양 광선 검사를 끕니다. 거리와 예산 때문에 제외된 물체는 반사에 나타나지 않습니다. CPU가 표면적 비용으로 BVH를 구성하고 스킨이나 변환이 바뀌면 경계를 갱신합니다. HLSL이 화면 밖 물체를 포함해 월드 공간에서 가장 가까운 삼각형을 찾습니다. 반사 지점의 색은 기본 재질과 직접광에 기반합니다. 이 D3D11 경로는 불투명 삼각형에 한 번의 반사를 처리합니다. CPU에서 긴 시간 적분하려면 [오프라인 경로](production.md)를 사용합니다.

### D3D12 패스 트레이싱

```powershell
.\haeon.cmd gpu
.\haeon.cmd capture examples/Atrium --ops "@examples/path.json" --driver hardware --quality low --no-hud --size 1280x720 --warmup 63 --out .\path.png --timeout 400
.\haeon.cmd benchmark examples/Atrium --ops "@examples/path.json" --driver hardware --quality low --size 640x360 --no-hud --frames 30 --timeout 300
```

| world에 저장하는 필드 | `rt` 런타임 필드 | 값 |
|---|---|---|
| `raytrace` | `enabled` | 기본 false. true일 때 아래 경로를 사용 |
| `rayBackend` | `backend` | `d3d11` 기본값, `compute` 자체 BVH 순회, `dxr` 인라인 광선 쿼리, `auto` DXR 지원 시 우선 사용 |
| `rayBounces` | `bounces` | 0~6, 기본 1 |
| `rayAccumulate` | `accumulate` | 동일한 장면에 누적할 표본 1~4096, 기본 64 |
| `rayTextureMB` | `textureMB` | 1~1024 MiB, 기본 256. D3D12 텍스처의 RGBA8 픽셀과 밉 체인 예산 |
| `rayDenoise` | `denoise` | 깊이와 법선에 따른 필터 횟수 0~2, 기본 2 |

`gpu` 응답에서 `software`와 `inlineDXR`를 함께 확인하세요. 명시한 `dxr`가 불가능하면 오류가 납니다. `--driver warp`는 소프트웨어 드라이버를 선택합니다. `compute`와 `dxr`는 카메라에서 광선을 생성하고 금속도·거칠기·방출색·기본색, 평활 법선, 광원을 사용합니다. UV 색상과 법선, ORM, 파노라마 환경맵과 알파를 지원합니다. 알파는 확률적으로 교차를 통과시키므로 표본이 적을 때 잡음이 생깁니다. 유리 굴절과 움직임 재투영은 지원하지 않습니다. 거리와 삼각형 예산 밖의 표면은 카메라 광선에서도 빠집니다. `rayRoughness`는 D3D11에만 적용됩니다. `rayShadows`는 D3D12에서도 태양 가림을 제어합니다.

`capture --warmup N`은 최종 출력 전에 N회 추가로 렌더링합니다. `metrics.path`에서 `backend`, `dispatches`, `samples`, `bounces`, `denoise`, `dxrBuilds`를 읽으세요. 장면이나 카메라가 바뀌면 누적을 재시작합니다. 광선용 삼각형이 하나도 없으면 기본 렌더링으로 돌아가며 `backend`는 `empty`입니다. `benchmark`는 표본 한도에 도달해도 다음 측정마다 광선을 계산합니다. Windows의 12프레임 예열과 측정 프레임을 합산한 `dispatches`로 확인하세요.

### 재질 생성과 GPU 예산

```powershell
.\haeon.cmd init .\Lab --template atelier
.\haeon.cmd surface .\Lab fresh --preset patina --seed 34 --resolution 512 --scale 1
'[{"op":"replace","path":"/entities/globe1/mat","value":"fresh"}]' | .\haeon.cmd patch .\Lab -
'[{"op":"rt","enabled":true,"backend":"auto","textureMB":1,"accumulate":8}]' | .\haeon.cmd capture .\Lab --ops - --warmup 7 --size 640x360 --no-hud --quality low --out .\limited.png
```

`surface`는 반복 경계가 맞는 RGB PNG 3장과 재질을 프로젝트에 등록합니다. `marble`, `patina`, `weave`, `slate`, `glaze` 중 하나를 선택합니다. 정사각형 한 변은 64, 128, 256, 512, 1024 중 하나이며 기본값은 256입니다. 기본 시드는 17입니다. `--scale`은 양수이며 커질수록 무늬가 자주 반복됩니다. 기존 재질을 교체하려면 `--replace`를 사용합니다. `--rev`로 동시 편집을 검사합니다. `undo`는 프로젝트 참조를 복구합니다. 해시로 이름을 붙인 파일은 이전 리비전을 위해 디스크에 남습니다.

`texture`는 색상, `normal`은 접선 공간의 방향, `orm`의 RGB는 각각 주변 가림, 거칠기, 금속도입니다. 외부 PNG·JPEG 또는 GLB 내장 이미지도 같은 경로를 사용합니다. D3D12는 [텍스처 표](../src/pathmaps.hpp)를 만들고 같은 자산과 색상 해석을 공유하는 참조를 합칩니다. 남은 공간을 아직 처리하지 않은 맵에 나누고, 한도를 넘는 이미지는 더 작은 단계부터 보관합니다. 색상 이미지는 선형 공간에서 축소합니다. 광선이 퍼지는 각도와 표면의 UV 밀도에 맞춰 인접한 두 단계에서 색을 읽습니다. 파노라마는 `world.environment`와 `world.ibl`을 사용합니다.

`metrics.path`에서 `maps`, `mipLevels`, `textureBytes`, `reducedMaps`, `alphaTest`를 확인하세요. 예산은 최종 픽셀 버퍼에 적용됩니다. WIC 디코딩, 업로드용 임시 버퍼, 가속 구조, 프레임 버퍼, GPU 할당 정렬은 별도입니다. CPU에서 이미지를 읽고 축소하므로 고해상도 이미지가 많으면 첫 출력이 느려질 수 있습니다. [Atelier 생성 스크립트](../examples/create_atelier.py)는 `python examples/create_atelier.py --out 새폴더`로 실행합니다.

## 가상화 지오메트리

```powershell
.\haeon.cmd init .\Level
.\haeon.cmd virtualize .\facade.obj --out .\facade.hvg --leaf 256
.\haeon.cmd asset .\Level facade .\facade.hvg
'[{"op":"add","path":"/entities/facade","value":{"kind":"virtual","asset":"facade","mat":"slate","at":[0,0,0]}}]' | .\haeon.cmd patch .\Level -
```

위 예시는 새 프로젝트의 기본 재질 `slate`를 사용합니다. 원본 OBJ의 위치·법선·UV와 면을 읽고 경계를 보존해 계층을 만듭니다. 재질은 엔진에서 지정합니다. `--leaf`는 말단의 삼각형 개수(64~2048)입니다. 열린 경계가 매우 많은 모델은 분할하거나 중복 정점을 정리하세요.

`world.geometryPages`는 동시 페이지 상한(기본 64, 1~4096)입니다. 화면에 보이는 루트 수 이상이어야 합니다. `world.pixelError`가 작을수록 높은 해상도를 선택합니다. 각 단계의 오차는 근사값입니다. `geometry`는 가시성을 다시 계산해 `sourceTriangles`, `triangles`, `selected`, `resident`, `bytes`, `newPages`, `reads`, `evicted`를 반환합니다. `bytes`는 상주 정점과 인덱스의 CPU 바이트 합계입니다. 페이지 수는 전체 GPU 메모리 상한을 뜻하지 않습니다.

Windows와 모바일은 `world.geometryIO`가 0이면 동기식으로 구간을 읽습니다. 1~8이면 지정한 수까지 비동기 작업을 실행합니다. `{"op":"geometry","wait":false}`로 요청하고 `ready`와 `pending`을 확인하세요. 새 페이지가 준비될 때까지 같은 인스턴스의 이전 페이지를 사용합니다. 처음 진입할 때는 이전 페이지가 없으므로 잠시 표시되지 않을 수 있습니다. `selected`는 표시 중인 수, `desired`는 목표 수입니다. `stagedBytes`는 교체 전 임시 버퍼, `readBytes`는 인덱스를 제외한 누적 페이지 요청량입니다. `geometry`의 기본 대기와 Windows `capture`는 읽기를 마치고 결과를 반환합니다.

웹은 기본 6개까지 병렬 요청합니다. 웹 빌드의 `game.virtualFiles`에 헤더 길이와 전체 크기를 보관합니다. 서버가 바이트 범위 요청을 허용하면 헤더와 필요한 페이지만 받습니다. 전체 파일 응답은 한 번 캐시하며 단일 HTML에는 원본 데이터를 포함합니다. `browser` 결과의 `stats.meshTransfer`에서 `requests`, `bytes`, `whole`을 확인하세요. 대규모 지형은 별도의 비동기 [월드 타일](production.md)을 사용합니다. 이 버전은 임의 삼각형의 물리 충돌을 생성하지 않으므로 콜라이더는 따로 작성하세요.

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
- GLB 2.0의 STEP, LINEAR, CUBICSPLINE 및 회전 보간을 지원합니다. CPU 스키닝은 정점당 관절 네 개까지 사용합니다. 범용 리타기팅은 지원하지 않습니다.

### 모션 매칭과 표정 제어

```powershell
.\haeon.cmd init .\Actor --template stride
.\haeon.cmd simulate .\Actor --ops "@.\Actor\route.json" --save .\actor-state.json
.\haeon.cmd run .\Actor
```

![Android에서 터치로 달리기를 선택한 Stride](stride-android.png)

`examples/Stride`의 GLB에는 Stand, Walk, Run 클립과 Blink, Smile 모프가 있습니다. 재생 중 F, G, H, J, K가 각 규칙을 실행합니다. 모델을 직접 만들 때는 이동하는 최상위 TRS 노드와 비교할 관절을 지정하고 시작 클립을 지정하세요. 이 기능은 독립 모델을 대상으로 하며 물리 바디, 기존 이동 트랙, 페이지 엔티티와 상태 그래프를 같이 쓸 수 없습니다.

```json
{
  "motionSet": {
    "root": 3,
    "joints": [5, 6, 7, 8, 2],
    "clips": ["Stand", "Walk", "Run"],
    "stride": 3,
    "trajectoryWeight": 4,
    "poseWeight": 0.6,
    "velocityWeight": 0.016
  }
}
```

`match`는 호출 시 후보를 검색합니다. 처음 사용할 때 경로, 관절 위치와 속도를 샘플링하고 같은 리그와 설정에서 캐시를 공유합니다. `stride`는 60Hz 기준 틱 간격이며 후보 상한은 50,000개입니다. `velocity`와 `future`는 모델 로컬 수평 속도입니다. 첫 0.2초와 이후 0.4초를 누적한 경로, 현재 관절과 후보 관절의 위치·속도 오차를 가중 합산합니다. 선택한 클립의 시작 위상은 `pose.anim.offset`, 비용과 후보 수는 `pose.anim.match`에서 확인합니다. `drive`의 기본값은 true이며 반복 재생을 고려해 수평 루트 이동을 엔티티에 적용합니다. 자동 장애물 회피나 발 고정은 별도로 구성해야 합니다.

```json
[
  {"op":"match","id":"bot","velocity":[0,0,1],"future":[0,0,2],"fade":9},
  {"op":"step","frames":20},
  {"op":"morph","id":"bot","node":4,"index":1,"weight":1,"fade":8},
  {"op":"step","frames":8},
  {"op":"pose","id":"bot"},
  {"op":"inspect","id":"bot"},
  {"op":"morph","id":"bot","node":4,"index":1}
]
```

`morph`의 node는 GLB 노드 번호이며 index는 그 노드의 메시에서 0부터 시작하는 타깃 번호입니다. `pose.morphs`에서 이름과 현재 가중치를 조회합니다. 노드·메시 기본값, 애니메이션의 weights 채널, 레이어와 수동 가중치를 사용합니다. 수동 값을 생략하면 클립 가중치로 복귀합니다. 정점 위치와 법선 변위가 스키닝 전에 적용됩니다. 예제의 GLB와 프로젝트를 재생성하려면 새 폴더에 `python examples/create_studio.py .\Generated --stride`를 실행합니다.

### 2차원 블렌드 스페이스와 애니메이션 이벤트

`motionSet`이 있는 독립 모델에 `blendSpace`를 지정합니다. 아래 좌표의 단위는 로컬 횡방향과 전진 속도(m/s)입니다. 단위는 제작자가 정합니다. 각 점의 클립은 같은 GLB에 있고, 발이 지면에 닿는 위상이 서로 맞아야 합니다. [Stride 원본](../examples/Stride/project.json)에는 반대 방향과 달리기도 있습니다.

```json
{
  "blendSpace": {
    "points": [
      {"at":[0,0],"clip":"Stand"},
      {"at":[0,1],"clip":"Walk"},
      {"at":[1,0],"clip":"Right"}
    ],
    "faces": [[0,2,1]],
    "markers": [{"phase":0.25,"event":"footL"},{"phase":0.75,"event":"footR"}]
  }
}
```

`faces`에는 겹치지 않는 삼각형을 점 번호로 지정합니다. 엔진은 입력이 들어간 첫 삼각형에서 무게중심 좌표를 계산합니다. 바깥의 입력은 가장 가까운 선분으로 투영합니다. 세 꼭짓점이 일직선이거나 빠진 점이 있으면 검증 단계에서 거부합니다. 삼각형의 겹침은 제작자가 확인합니다. 클립 길이는 1/60초 이상, 한 시간 미만이어야 합니다.

```json
[
  {"op":"blend","id":"bot","input":[0.5,0.5]},
  {"op":"step","frames":36},
  {"op":"pose","id":"bot"},
  {"op":"inspect","id":"bot"}
]
```

- 클립 길이의 가중 평균을 한 주기로 사용합니다. 같은 위상의 이동·회전·스케일·표정 가중치를 혼합하고 뼈 레이어와 IK를 적용합니다. `pose.phase`는 현재 위상, `pose.anim.blend.weights`는 사용한 클립·비중·길이입니다. `period`의 단위는 60Hz 틱입니다.
- `blend`를 다시 호출하면 이전 위상을 이어갑니다. `phase`를 지정하면 해당 비율에서 시작합니다. 1은 다음 주기의 0입니다. 수평 루트 이동은 모델의 회전과 배율을 반영합니다. `drive:false`는 제자리 재생입니다. `clip`, `match`, `place`와 `navigate`는 블렌드를 종료합니다.
- 마커는 0 이상 1 미만의 위상 순서대로 작성합니다. 예를 들어 `{"on":"footL","target":"bot","actions":[{"op":"add","key":"plants","value":1}]}`는 왼발이 닿을 때 카운터를 올립니다. 이전 위상을 지나 현재 위상에 이르는 동안 통과한 마커만 실행합니다. 0은 주기를 넘을 때 실행됩니다. 정지 클립을 포함해 마커는 공간 전체에 적용됩니다. 필요하면 `when` 조건으로 게임 상태를 검사하세요.
- 로드된 엔티티에서 시뮬레이션 틱당 한 번 평가합니다. 서버 스냅샷 수신이나 저장 파일 로드 시 이벤트가 중복 실행되지 않습니다. 내려간 셀의 마커는 다시 불러와도 소급 실행하지 않습니다. 명령은 블렌드 가중치를 즉시 변경합니다. 자동 발 고정이나 입력 평활화는 포함하지 않습니다.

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
| `--players` | 각 독립 월드의 접속 한도 1~512. 0은 정적 웹 제공 |
| `--workers` | 같은 포트에서 전송을 분담할 프로세스 수 1~8. 기본 0은 기존 프로세스에서 직접 처리 |
| `--shards` | 1~128개 독립 프로세스. 같은 월드에 참여할 때만 물리와 규칙을 공유 |
| `--hz` | 10, 12, 15, 20 중 선택. 60Hz 고정 틱을 묶어서 전송. 입력 적용도 해당 간격으로 올림 |
| `--interest` | 반경 밖 다른 플레이어를 전송에서 제외. 0은 제한 해제. 공통 월드 상태는 공유 |
| `--restarts` | 샤드별 60초 동안 허용하는 C++ 프로세스 교체 횟수. 기본 3, 범위 0~10 |
| `--durability` | 기본 `periodic`, 전송 전 커밋은 `wal` 또는 `sync`. 전송 전 커밋에는 `--store` 필요 |
| `--store` | 웹 루트 밖 SQLite WAL 파일. 게임 리비전과 샤드 수가 같은 경우에만 재시작 |
| `--profile` | CLI 재접속 키 파일. 서버 주소별로 따로 보관. 브라우저는 탭별 sessionStorage 사용 |

`serve`, `loadtest`와 `browser --peers 2`에 `--workers`를 지정할 수 있습니다. 별도 프로세스가 각 연결의 상태 변경분을 만들고 전송합니다. 월드 입력 처리와 DB 쓰기는 중앙에서 관리합니다. 느린 연결에서 보내지 못한 패킷이 3개 쌓이면 최신 전체 상태로 교체합니다. 프로세스별로도 처리 중인 월드 묶음을 샤드당 3개로 제한합니다. `delivery`에서 전송 패킷 수와 바이트, `coalesced`에서 개별 연결의 병합, `skipped_batches`에서 프로세스의 묶음 생략을 확인합니다. 전송 프로세스가 비정상 종료되면 서버도 종료 절차에 들어갑니다.

### 여러 월드의 부하를 동시에 생성하기

`loadtest --parallel-shards`는 샤드마다 별도 클라이언트 프로세스를 사용합니다. 2~8개 샤드와 샤드당 최소 두 연결에서 사용할 수 있습니다. 모든 연결이 준비된 뒤 동시에 입력을 시작합니다. 한 회차에서 모든 프로세스가 모든 입력의 응답을 확인해야 다음 회차를 시작합니다. `p95_round_ms`는 가장 이른 전송부터 가장 늦은 확인까지 걸린 시간의 95백분위입니다. `drivers`는 입력을 만든 프로세스 수, `workers`는 서버에서 전송을 담당한 프로세스 수입니다.

`loadtest`는 전용 로컬 서버에 총 2~2,048개 연결을 생성할 수 있습니다. 샤드당 상한은 512개입니다. 설정 상한과 [실제로 시험한 규모](validation.md)를 구분하세요. `--signal`은 샤드별 첫 연결에서 입력을 보냅니다. `connections_by_shard`와 `confirmations_by_shard`를 서로 비교하세요. `--turn-every N`은 N회마다 전후 이동 방향을 바꿉니다. 0이면 계속 전진합니다. 재시작 후 첫 응답까지 물리가 진행되므로 유한한 바닥을 벗어난 캐릭터는 재생성될 수 있습니다.

`/room.json`에서 가용 인원과 각 샤드 접속 수를 확인합니다. 지원하는 WebSocket 클라이언트는 `haeon.grid.v2`로 압축된 월드와 고정 길이 플레이어 레코드를 받습니다. 이전 `haeon.pack.v1`도 지원합니다. 서버는 접속 직후와 40회마다 전체 상태를 보내고 중간에는 월드 변경분과 현재 보이는 플레이어 목록을 전송합니다. CLI와 브라우저는 직전 프레임 번호를 대조합니다.

### 프로세스 복구와 저장 시점

`serve`는 C++ 호스트의 파이프가 끊기거나 응답이 10초를 넘기면 마지막으로 처리한 월드, 연결별 캐릭터와 스폰 슬롯을 새 호스트에 넘깁니다. 아직 응답하지 않은 한 묶음만 다시 실행합니다. 전송 계층과 다른 샤드는 계속 동작합니다. 재시작 상한 초과, 복원 실패, 명시적인 엔진 오류가 발생하면 서버가 종료 절차로 넘어갑니다. `--restarts 0`은 자동 복구를 끕니다. 저장소가 없어도 호스트 복구는 가능합니다.

| 모드 | 응답 시점과 장애 범위 |
|---|---|
| `periodic` | 바로 전송합니다. 전체 서버가 비정상 종료하면 마지막 저장 뒤의 변경이 사라질 수 있습니다. |
| `wal` | 매 갱신에서 월드와 영속 프로필을 SQLite WAL에 커밋한 후 전송합니다. SQLite `synchronous=NORMAL`로 동작합니다. 프로세스 종료 후 복원할 수 있으나 전원 차단으로 최근 기록을 잃을 수 있습니다. |
| `sync` | 매 갱신에서 SQLite `synchronous=FULL` 커밋 후 전송합니다. 저장 장치에 동기화를 요청하므로 느린 디스크에서 갱신 속도가 떨어질 수 있습니다. |

[조정 프로세스 교체와 저장소 비교](standby.md)는 `--store`와 `--mirror`를 함께 지정하면 사용할 수 있습니다.

`server SESSION --checkpoint`로 변경분 저장을 요청하면 `checkpoint.frames`에 샤드 순서대로 마지막 커밋 프레임이 담깁니다. 아직 저장되지 않은 샤드는 null입니다. 명령은 SQLite 커밋을 확인합니다. 모든 샤드를 같은 틱에서 멈추거나 별도 백업을 만들지는 않습니다. 서비스 백업은 `storage DB --backup NEW.db`를 사용합니다.

```powershell
.\haeon.cmd loadtest .\FoundryWeb --clients 16 --shards 2 --rounds 15 --fault-round 4 --turn-every 4 --hz 10 --workers 2 --signal F released true --store .\out\fault.db --durability wal --reconnect
```

`--fault-round N`은 폐기할 로컬 부하 시험에서만 사용합니다. 0번 샤드의 입력 번호가 N에 이르면 계산된 응답을 보관하고 C++ 자식 프로세스를 종료합니다. 새 호스트가 재처리한 프레임 번호, 게임 변수, 플레이어 레코드와 강체 값이 하나라도 달라지면 검사가 실패합니다. `probe`에서 항목별 결과가 보입니다. `last_recovery_ms`는 장애 감지부터 재처리까지이며 응답 대기 시간과 네트워크 전송은 제외합니다. `resumed_sessions`는 재사용한 슬롯 수입니다. 서버 전체를 종료하면 소켓 연결은 끊깁니다. 같은 DB와 프로필로 다시 접속하세요.

기본 `periodic` 모드에서는 약 1초마다 변경된 월드와 프로필의 상태를 한 트랜잭션에 저장합니다. 정상 종료 시 마지막 상태를 기록합니다. 비정상 종료 시 마지막 커밋 이후 진행은 손실될 수 있습니다. 빈 샤드는 정지합니다. 월드 DB는 단일 서버 프로세스가 관리합니다. `storage`가 무결성을 검사하며 `--backup`으로 생성한 사본은 `serve --store`의 입력이 됩니다. 로드 테스트에는 매번 새 DB 경로를 사용하세요.

[서버 분산과 월드 이동](roaming.md)에서 `node`, `travel`, `--roaming`, `--portals`의 설정을 확인하세요. 기본 서비스 범위는 로컬 및 신뢰하는 사설망입니다. 프로필은 재접속용 비밀 값이므로 공개 저장소에 넣지 마세요. 공개 서비스용 로그인·TLS 종단, 운영자 권한, 조정 서버의 이중화와 매치메이킹은 별도 작업이 필요합니다. 단일 월드의 최대 설정과 실제 달성한 처리량은 [검증 기록](validation.md)에서 확인하세요.

### PC와 앱에서 같은 월드 열기

```powershell
.\haeon.cmd web examples/Foundry --out .\Shared
$room = .\haeon.cmd serve .\Shared --port 8090 --players 8 --store .\out\world5.db | ConvertFrom-Json
if (-not $room.ok) { throw $room.message }
$room.url
.\haeon.cmd run examples/Foundry --connect $room.url --updates 30 --profile .\out\windows.profile
.\haeon.cmd android examples/Foundry --connect http://10.0.2.2:8090 --bundle dev.example.foundry --abi x86_64 --out .\coop.apk
```

서버는 종료 명령 `.\haeon.cmd server $room.session --stop`을 실행할 때까지 유지합니다. Windows에서 `--updates`를 빼면 창이 열립니다. 에뮬레이터용 예시 주소 `10.0.2.2`는 호스트 루프백입니다. 실기기에서는 [LAN 실행 절차](production.md)에 따라 실제 PC의 사설 주소로 서버를 바인딩하고 그 주소를 `--connect`에 넣습니다. iOS 프로젝트도 내보내기 시 같은 옵션을 사용합니다. 앱은 주소와 샤드 번호를 빌드에 포함합니다. 접속 대상과 프로젝트 리비전이 일치해야 합니다. 브라우저가 여러 월드 중 같은 곳을 선택하도록 `?shard=0`을 붙입니다.

네이티브 클라이언트는 `POST /input?shard=0`에 입력과 프로젝트 리비전을 전송하며 시뮬레이션이 해당 입력을 처리한 후 응답을 받습니다. 0.45초 동안 입력이 없으면 이동을 멈추고 3초 이후에는 유휴 연결을 정리합니다. 온라인 모드에서 로컬 초기화, 저장과 불러오기는 비활성화됩니다. Android와 iOS는 접속 주소별 개인 키를 앱 데이터에 저장합니다. Windows에서는 `--profile`로 `join`과 같은 형식의 파일을 사용합니다. 같은 프로필이 동시 접속하지 않게 하세요. `--store`를 사용하는 서버에서만 재시작 후 위치가 유지됩니다. 프로젝트나 APK에 키를 포함하지 마세요.

HTTP 접속은 사설 주소와 루프백 개발용입니다. 신뢰할 수 있는 네트워크에서만 테스트하세요. 브라우저와 CLI는 WebSocket을 사용하고 네이티브 앱은 전체 가시 상태를 HTTP로 받습니다. 공개 서버에 필요한 접근 제어와 운영 인프라는 제공하지 않습니다. 한 월드의 시작 위치는 `world.playerSpawns` 배열로 지정할 수 있습니다. 생략하면 `world.spawnSpacing` 간격(기본 0.85)으로 시작점 주변에 차례로 배치합니다.

## 네이티브 Android와 iOS

공유 C++ 시뮬레이션과 [OpenGL ES 3 렌더러](../mobile/runtime.cpp)를 앱에 직접 링크합니다. 기본값은 로컬 싱글플레이이며 `--connect`로 서버 접속용 앱을 빌드할 수 있습니다. 휴대폰·태블릿의 왼쪽 드래그로 이동하고 오른쪽으로 시점을 회전합니다. 사용·점프·초기화 외에 프로젝트 바인딩이 버튼으로 추가됩니다. 로컬 플레이 중 앱이 비활성화될 때 진행을 저장합니다. 이미지가 포함된 게임은 먼저 `python -m pip install -r requirements-mobile.txt`를 실행하세요.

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

### Android 에뮬레이터로 결과 수집하기

```powershell
.\haeon.cmd android examples/Stride --bundle dev.example.stridecheck --abi x86_64 --out .\stridecheck.apk --ops "@examples/Stride/route.json" --emulator emulator-5554 --report .\report.json --capture .\frame.png
```

실행 중인 가상 기기의 일련번호와 ABI를 확인한 후 지정합니다. CLI는 가상 기기임을 확인하고 이미 설치된 패키지와 기존 보고서·캡처 파일을 덮어쓰지 않습니다. 기본 ADB 서버 포트는 5037이며 `--adb-port`로 바꿀 수 있습니다. 성공 여부, 프로젝트 리비전과 첫 화면 표시를 확인한 뒤 결과를 반환합니다. 자동 검사는 패키지를 설치된 상태로 둡니다. 온라인 검사는 `--ops` 대신 `--connect`를 지정합니다. 앱에서 최초 응답을 받으면 `players`와 `ack`를 기록하며 상태·인원이 바뀌거나 응답 30회마다 앱 내부의 보고서를 갱신합니다. PC에 복사된 파일은 최초 검사 시점의 사본입니다.
