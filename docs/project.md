# 장면과 게임 규칙

[대규모 월드와 환경 조명](production.md)에서 `world.tile`, `world.rings`, `landscape`, `paged`, `world.environment`와 `world.ibl` 필드의 사용법과 제약을 확인하세요. `terrain.origin`은 높이 노이즈 좌표의 XZ 오프셋입니다. 이웃 지형의 크기와 시드, 해상도와 주파수를 맞추고 `origin`에 타일 중심을 지정하면 경계의 높이가 이어집니다.


### 프로젝트와 편집

한 프로젝트는 UTF-8 `project.json`과 `assets/`로 구성됩니다. `format: 1`, `title`, `world`, `entities`가 필수입니다. 선택 항목은 `materials`, `prefabs`, `assets`, `cells`, `state`, `bindings`, `rules`, `navigation`, `hud`입니다. ID는 영문자 또는 밑줄로 시작하며 영숫자·밑줄·하이픈을 포함해 80자까지 가능합니다. 표시 문구에는 한글을 쓸 수 있습니다.

`init`으로 시작해 `get DIR /entities/ID`로 필요한 부분을 조회합니다. `--compiled`는 프리팹을 적용한 결과를 보여 줍니다. `prefabs` 항목을 `{"prefab":"pillar","at":[1,0,4]}`처럼 참조하면 인스턴스에 지정한 각 필드가 기본 필드 전체를 교체합니다. `parts`는 부모에 상대적인 자식 배열입니다.

```powershell
.\haeon.cmd init .\Level
$rev = (.\haeon.cmd validate .\Level | ConvertFrom-Json).revision
.\haeon.cmd patch .\Level "@examples/beacon.patch.json" --dry-run --rev $rev
.\haeon.cmd patch .\Level "@examples/beacon.patch.json" --rev $rev
.\haeon.cmd get .\Level /entities/relic --compiled
```

`patch`는 JSON Patch의 add, replace, remove, test, move, copy를 지원합니다. 각 경로는 JSON Pointer이고 배열 끝에 추가할 때 `/-`를 사용합니다. 전체 변경 결과가 검증돼야 파일을 교체합니다. `--rev`는 동시 편집으로 기준이 달라졌을 때 거절합니다. `undo`는 가장 최근 patch 또는 asset 커밋을 되돌립니다. 참조가 사라진 에셋 파일은 남습니다.

### 월드

오른손 좌표계를 쓰고 Y는 위, 기본 전방은 −Z입니다. 단위는 미터, 초, 도입니다. `at`과 `rot`은 XYZ 순서이고 `look`은 [피치, 요]입니다. 양의 피치는 위, 양의 요는 왼쪽입니다.

| world 필드 | 역할 |
|---|---|
| `spawn`, `look`, `eye`, `fov`, `far` | 발 위치, 시작 시선, 눈높이, 수직 시야각, 원거리 클리핑 |
| `height`, `radius`, `speed`, `sprint`, `jump`, `kill_y` | 캐릭터 높이와 반지름, 이동 속도, 달리기 배율, 점프 초기 속도, 부활 높이 |
| `gravity`, `substeps`, `iterations` | 하향 중력 가속도, 틱당 소단계 1~16회, 접촉 해법 반복 1~64회 |
| `sun`, `sunlight`, `energy`, `shadows` | 태양을 향하는 벡터, 직사광 색상·강도, 방향광 그림자 |
| `ambient`, `fill`, `zenith`, `horizon`, `clouds` | 환경광 색상과 세기, 천정·수평선 색상, 구름량 |
| `fog`, `mist`, `scatter`, `volume` | 거리 안개 밀도, 색상, 태양 산란, 고품질 추가 안개 밀도 |
| `exposure`, `contrast`, `saturation`, `bloom` | 노출, 대비, 채도, 발광 번짐 강도 |

### 메시, 조명과 소리

각 엔티티의 `kind`에 따라 아래 속성이 적용됩니다. `at`은 중심, `rot`은 회전, `scale`은 비물리 메시의 XYZ 배율입니다. `near`와 `far`는 표시 거리를 지정하고 `shadow`는 그림자 투사를 제어합니다. 서로 다른 거리 범위에 두 메시를 배치해 세부 수준을 교체할 수 있습니다.

| kind | 사용법 |
|---|---|
| `box` | `size`에 폭, 높이, 깊이를 지정합니다. |
| `ball` · `column` | size의 XZ는 지름, Y는 높이입니다. `sides`는 분할 수이고 기둥의 `tip`은 상단과 하단 반지름의 비율입니다. |
| `ring` | size의 X는 외경, Y는 두께입니다. XZ 평면에 놓이며 `rot:[90,0,0]`으로 세웁니다. |
| `terrain` | size는 폭, 높이 진폭, 깊이입니다. `seed`, `frequency`, `resolution`, `island`로 격자와 노이즈를 구성합니다. |
| `water` · `grass` | 수면은 XZ 크기와 resolution, 풀은 scale로 조절합니다. 각각 sea와 leaf 재질을 사용합니다. |
| `group` · `marker` | 조립한 시각 요소, 감지 지점, 카메라 마운트, 보이지 않는 상자 충돌체를 구성합니다. |
| `batch` | `mesh`에 기하 종류와 크기를 둡니다. `instances`의 각 행은 위치·회전·배율 XYZ 순서로 9개 숫자입니다. 또는 `count`, `area`, `scales`, `seed`로 분산합니다. 개별 인스턴스는 시각 요소입니다. |
| `light` · `spot` | `color`, `energy`, `range`를 받습니다. 스폿은 로컬 −Z 방향과 `angle`을 사용합니다. |
| `particles` | `mat`, `count`, `area`, `size`, `drift`, `lifetime`으로 분포, 크기, 가속도와 수명을 지정합니다. |
| `virtual` | `asset`은 HVG ID입니다. `mat`으로 재질을 지정합니다. [계층 생성과 캐릭터 명세](advanced.md)를 참고하세요. |
| `model` | `asset`에 GLB ID, `clip`에 애니메이션 이름을 지정합니다. mat을 생략하면 파일 재질을 사용합니다. |
| `sound` | 이름이 있는 엔티티에 WAV asset, `range`, `db`, `play`, `loop`를 지정합니다. 카메라 위치에 따라 감쇠와 스테레오 패닝이 바뀝니다. |

`motion`은 `spin` 각속도 XYZ, `bob` 상하 진폭, `period` 주기, `phase` 시간 오프셋, `face` 플레이어 바라보기, `path` 상대 위치의 순환 배열을 지원합니다. 각 구간은 같은 시간을 사용합니다.

### 에셋과 재질

`.\haeon.cmd asset .\Level statue .\statue.glb`로 파일을 해시 이름으로 등록합니다. GLB 2.0의 삼각형, 내장 버퍼·이미지, STEP, LINEAR, CUBICSPLINE 변환 애니메이션을 지원합니다. 이미지에는 PNG 또는 JPEG, 오디오에는 모노·스테레오 16비트 PCM WAV를 사용합니다. 직접 등록하는 참조는 소문자 확장자와 `assets/` 아래 상대 경로를 사용합니다.

`materials` 아래 재질 이름을 키로 사용하고, 엔티티에서 `mat`으로 참조합니다. 색상은 `#RRGGBB` 또는 `#RRGGBBAA`입니다. 기본 `style`은 `pbr`입니다. `color`, `metal`, `roughness`, `texture`, `normal`, `orm`, `scale`, `glow`, `unlit`을 지원합니다. ORM은 R에 차폐, G에 거칠기, B에 금속성을 담습니다. `stone`은 `moss`와 절차적 표면, `leaf`는 `wind`, `sea`는 `shallow`와 `amplitude`를 추가합니다.

### 충돌과 구역

`body`는 `none`, `static`, `rigid` 중 하나입니다. `mass`는 kg, `velocity`는 m/s, `angular`는 rad/s입니다. `drag`는 속도 감쇠, `friction`은 마찰 계수, `restitution`은 0~1의 반발 계수입니다. 기본 상자와 구체는 size를 사용합니다. 구체의 반지름은 X 지름의 절반입니다. `hitbox`를 넣으면 `offset`만큼 중심을 옮긴 상자 충돌을 사용합니다. 모델, 기둥, 고리, 마커의 충돌에는 명시적인 hitbox가 필요합니다. 지형은 축과 정렬한 정적 높이 지형을 지원합니다.

`kind: ball`과 `body: rigid`를 지정하고 `hitbox`를 생략한 엔티티에 `"ccd":true`를 넣으면 구체와 회전 상자를 대상으로 연속 충돌을 계산합니다. 다른 물체의 선속도도 반영합니다. 소단계 안에서는 상자의 회전 방향을 고정하고 충돌 후 남은 시간을 새 속도로 진행합니다. 한 소단계에 32회 처리한 뒤 추가 충돌이 있으면 남은 병진 이동을 중지합니다. 마지막 틱의 `physics.ccdHits`와 `physics.ccdLimited`로 충돌 수와 중지된 소단계 수를 확인합니다. 바닥 지형은 이산 충돌을 사용합니다. `sweep`에 처음부터 겹치는 물체가 있으면 거리는 0이며 접촉점은 질의 구체 쪽 점입니다.

`cells`에는 구역별 `center`, `radius`, `margin`, `entities`를 둡니다. 플레이어가 반경에 들어오면 구역을 활성화하고, 반경과 여유 거리의 합을 넘어가면 비활성화합니다. 좌표는 월드 기준이고 ID는 구역과 관계없이 고유합니다. 강체는 비활성 상태에서 멈춥니다.

`navigation`은 방향이 있는 그래프입니다. 예를 들어 `{"dock":{"at":[0,0,0],"links":["hill"]},"hill":{"at":[5,1,0],"links":[]}}`에서 dock부터 hill까지 이동할 수 있습니다. 가장 가까운 경유지에서 A*로 검색합니다. 장애물 회피와 내비게이션 메시 베이킹은 포함되지 않습니다.

### 게임 규칙

`state`는 숫자·문자열·불리언 사전입니다. 규칙은 ID 사전순으로 검사합니다. `on`은 start, tick, land, jump, respawn, enter, exit, use, contact, arrive 또는 사용자 이벤트입니다. `target`은 해당 엔티티 ID입니다. `when`의 모든 키가 현재 상태와 일치해야 하며 `once`는 한 번만 실행합니다. `every`는 현재 틱이 해당 수의 배수일 때 실행합니다. `actions`는 배열 순서대로 처리합니다.

```json
{
  "bindings":{"F":"drop"},
  "rules":{
    "release":{
      "on":"drop", "once":true,
      "actions":[
        {"op":"disable","id":"tray"},
        {"op":"after","event":"check","frames":120}
      ]
    },
    "announce":{"on":"check","actions":[{"op":"message","text":"2초 경과"}]}
  }
}
```

이 예시는 tray 엔티티가 있는 프로젝트에 넣는 일부 필드입니다. `bindings`는 사용 가능한 대문자 한 글자를 이벤트에 연결합니다. `enter`, `exit`, `use`는 radius로 범위를 판정합니다. E는 범위 안에서 prompt가 있는 가장 가까운 엔티티에 동작합니다. `contact`는 강체 쌍이 새로 닿은 틱에서 발동합니다.

`hud`의 `chapter`, `objective`, `help`, `location`, `ending`은 문구입니다. `counter`는 상태 키, `count`는 수집 칸 수입니다. `reticle`은 중앙 표시, `compass`는 나침반, `targets`는 나침반에 나타낼 엔티티 ID 배열입니다.
