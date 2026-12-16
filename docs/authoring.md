# 블렌더와 해온으로 게임 만들기

모델·리깅·클립 원본은 Blender에서 만들고 장면 조립, 물리, 조명, 카메라, 입력, 규칙과 출시는 해온 CLI에서 관리합니다. 플레이어에는 Blender가 필요 없습니다. 다음 예제는 Windows SDK의 루트에서 실행합니다.

![PULSE 실시간 플레이](pulse.png)

## 1. 원본과 게임 프로젝트

```powershell
.\haeon.cmd init .\Field --template pulse
.\haeon.cmd validate .\Field
.\haeon.cmd run .\Field
```

[Pulse.blend](../examples/Pulse/art/Pulse.blend)를 포함한 프로젝트가 생깁니다. `Field/art/Pulse.blend`에서 편집할 컬렉션만 표시하고 원점을 유지합니다. 모델의 로컬 원점은 각 장비·접시·시설을 배치할 기준점입니다. Blender +Z는 해온 +Y, Blender +Y는 해온 −Z입니다. 단위는 미터입니다. [원본 생성 스크립트](../art/pulse.py)는 저장소 예제를 다시 만드는 전용 도구입니다. 실행 시 예제 원본과 GLB를 덮어쓰므로 편집 중인 파일과 분리하세요.

```powershell
.\haeon.cmd blender .\Field
.\haeon.cmd blender .\Field vega .\Field\art\Pulse.blend --collection vega
.\haeon.cmd simulate .\Field --ops "@.\Field\route.json"
.\haeon.cmd capture .\Field --ops "@.\Field\intro.json" --quality high --size 1600x900 --out .\field.png
```

- Blender 4.3에서 확인했습니다. `--exe`, `HAEON_BLENDER` 환경 변수, PATH, Windows 기본 설치 폴더 순으로 실행 파일을 찾습니다. 자동 스크립트 실행을 끈 백그라운드 모드로 엽니다. 신뢰하는 원본을 사용하세요.
- `blender DIR`는 [art/blender.json](../examples/Pulse/art/blender.json)의 ID별 `source`와 `collection`을 읽습니다. 목록이 없으면 `art/*.blend`를 파일 이름별로 전체 내보냅니다. 컬렉션에는 관련 메쉬, 본과 애니메이션 대상을 함께 넣으세요. UV, 노멀, PBR 재질과 지원되는 클립은 GLB로 전달됩니다. Blender의 카메라와 조명은 내보내지 않습니다. 절차적 노드는 텍스처로 베이크하세요.
- `asset DIR ID SOURCE.blend`도 같은 변환기를 씁니다. 변환 결과는 SHA-256 이름으로 설치하고 프로젝트 전체 검증 후 참조를 한 번에 갱신합니다. `--rev`로 동시 편집을 검사하고 `undo DIR`로 이전 프로젝트 참조를 되돌립니다. 원본과 이미 설치된 파일은 유지됩니다. 빌드에는 등록한 런타임 파일만 포함됩니다.

## 2. PULSE 점수전

섹터 03의 발광 원판 다섯 개를 60초 동안 스캔합니다. E로 오프닝을 넘기거나 끝까지 감상합니다. 클릭 또는 E로 중앙을 스캔하고 Q로 VEGA와 NOVA를 바꿉니다. T는 전원 팩 교체, R은 재시작입니다. 웹 터치에서는 왼쪽 스틱으로 이동하고 오른쪽을 드래그해 시점을 바꿉니다. 우측 스캔·Q·T 버튼이 같은 기능을 실행합니다. 휴대폰은 가로 화면을 권장합니다.

중앙부터 100·65·35점을 줍니다. 연속 성공 배수는 최대 5이고 실패 시 초기화됩니다. NOVA는 점수가 두 배이며 재사용 간격이 깁니다. 여덟 번 사용한 뒤 전원을 교체합니다. 하나의 원판이 돌아오는 데 90틱이 걸립니다. `gallery`는 이 1인용 모드의 장비·전원 팩·원판 ID와 광원, 파동, 용량, 시간을 연결합니다. 가림 판정은 물리 충돌체를 사용합니다. 장식 메쉬는 가림에 참여하지 않습니다.

[점수 검증 경로](../examples/Pulse/route.json)는 444틱에 500점, 두 번째 장비와 전원 7칸을 확인합니다. `step`의 `buttons`는 첫 틱에만 적용됩니다. `use`를 한 번만 실행하려면 한 틱짜리 `step`으로 나누세요.

```json
[
  {"op":"step","frames":230},
  {"op":"step","use":true},
  {"op":"step","buttons":["T"],"frames":65},
  {"op":"step","buttons":["Q"],"frames":36},
  {"op":"state"}
]
```

## 3. 컷신 타임라인

프로젝트의 `sequences`에 샷을 정의합니다. 시간 단위는 60분의 1초입니다. [실제 오프닝](../examples/Pulse/project.json)은 키프레임 6개, 장면 전환, 회전하는 액터, 음향 이벤트와 자막을 포함합니다.

```json
{
  "opening": {
    "length": 120,
    "keys": [
      {"time":0, "at":[-3,2,5], "focus":[0,1,0], "fov":42, "roll":-3, "curve":"smooth"},
      {"time":120, "at":[1,1.6,4], "focus":[0,1,0], "fov":55}
    ],
    "events":[{"time":60,"event":"signal"}],
    "subtitles":[{"time":12,"until":100,"text":"Sector 03"}],
    "lock":true,
    "end":"ready"
  }
}
```

각 트랙의 첫 키는 0이며 타임라인 안에서 시간이 증가해야 합니다. `curve`는 다음 키까지 적용됩니다. `linear`, `smooth`, `spline`, `cut`을 지원합니다. `track`은 초점을 엔티티 위치 기준으로 계산합니다. `actors`에는 물리 바디가 없는 상주 엔티티 ID를 키로, `time, at, rot` 키프레임 배열을 값으로 씁니다. 회전은 쿼터니언으로 보간합니다.

```json
[
  {"op":"sequence","name":"opening","time":80,"silent":true},
  {"op":"step","frames":12},
  {"op":"state"},
  {"op":"sequence"}
]
```

`view`에는 현재 카메라, 자막과 재생 위치가 들어 있습니다. 직접 탐색하면 해당 틱의 이벤트만 실행하며 `silent`로 끌 수 있습니다. 이전 이벤트의 효과까지 재현하려면 시작부터 `step`으로 진행합니다. `hold`는 마지막 자세를 유지합니다. 자동 종료 시 원래 자세로 돌아오고 `end`를 호출합니다. 수동 정지·건너뛰기는 종료 이벤트를 실행하지 않습니다.

```powershell
.\haeon.cmd record .\Field --ops "@.\Field\intro.json" --size 1280x720 --quality high --fps 30 --out .\frames --timeout 600
```

`record`는 번호가 붙은 PNG를 생성합니다. 동영상과 사운드 믹스는 별도 인코딩합니다.

## 4. 카툰 렌더링

![Blender GLB에 적용한 카툰 렌더링](toon.png)

```powershell
.\haeon.cmd patch .\Field "@examples/toon-dusk.patch.json"
.\haeon.cmd run .\Field
.\haeon.cmd undo .\Field
.\haeon.cmd patch .\Field "@examples/toon-day.patch.json"
```

[해질녘](../examples/toon-dusk.patch.json)은 GLB, [한낮](../examples/toon-day.patch.json)은 GLB와 일반 PBR 재질에 적용합니다. `world.toon.scope`가 `marked`이면 `style: toon`인 재질만 사용합니다. 원래 텍스처·노멀·거칠기 맵을 유지합니다. `edge`와 `softness`로 명암 경계를, `shade`와 `bounce`로 그림자색과 보조광을 조절합니다. `highlight`는 광택, `rimColor`와 `rim`은 윤곽광, `ink`와 `outline`은 외곽선 색과 화면 두께입니다. `mix`는 조명 혼합 비율입니다. 외곽선은 메시 뒷면을 확장해 그립니다. 열린 메시와 분리된 노멀에서는 선이 끊길 수 있습니다. D3D11·WebGL 2·GLES 래스터 경로를 사용하세요. 광선 기반 패스 트레이서에는 이 스타일이 적용되지 않습니다.

## 5. 2D 스프라이트 게임

![Glade 횡스크롤](glade.png)

```powershell
.\haeon.cmd init .\Forest --template glade
.\haeon.cmd simulate .\Forest --ops "@.\Forest\route.json"
.\haeon.cmd init .\Port --template harbor
.\haeon.cmd run .\Port
```

[Glade](../examples/Glade/project.json)는 점프, 중력, 한쪽 방향 발판과 가시를 사용합니다. [Harbor](../examples/Harbor/project.json)는 위에서 내려다보는 이동과 충돌, E로 여는 문을 사용합니다. 두 게임 모두 빛 조각 세 개를 수집합니다.

![Harbor 탑다운](harbor.png)

- `plane.size`는 카메라의 타일 수, `ppu`는 한 타일의 픽셀 수입니다. 내부 해상도는 각 축 최대 2048입니다. `fixed`를 켜면 시점이 고정됩니다. 물체는 아래쪽 중앙이 기준이고 +Y가 위입니다. 맵 편집 좌표의 0행은 위쪽입니다.
- `sprites`는 팔레트 한 글자로 구성된 `frames`와 프레임 간격 `ticks`를 씁니다. 점은 투명입니다. PNG 시트는 `{"asset":"foxAtlas","cell":[32,32],"ticks":6}`처럼 지정하세요. 가져오기에는 Pillow가 필요하며 왼쪽 위부터 행 순서로 읽습니다. 캐릭터는 `hero, walk, air`를 사용합니다.
- `tiles`는 `solid, platform, hazard, decor` 중 하나입니다. `actors`에는 `at, size, sprite`를 넣고 `shift, period, layer, parallax, repeat`로 움직임과 배경을 만듭니다. `event`는 진입, `use`는 사용 입력, `once`는 획득 후 숨김, `solid`는 장애물을 뜻합니다.
- `actor2d`와 `tile2d`는 규칙과 외부 CLI 모두에서 동작합니다. 실행 중 바뀐 타일·액터는 저장 시 `snapshot.plane`에 기록됩니다. 편집 원본은 `patch`로 변경하세요. 2D 모드는 고정 간격의 타일/AABB 충돌과 소프트웨어 렌더러를 사용하며 회전 강체나 통합 비주얼 편집기는 제공하지 않습니다.

```json
[
  {"op":"actor2d","actor":"spark0","at":[7,2],"visible":true},
  {"op":"tile2d","col":11,"row":16,"tile":"."},
  {"op":"step","frames":60,"move":[1,0]}
]
```
