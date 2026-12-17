# 나래 호라이즌 / COSTA VELA

[온라인 플레이](https://aiedue.ddns.net/narae-horizon/) · [나래 배포와 기록 서버](narae.md) · [네온 슈터](https://aiedue.ddns.net/neon-shooter/)

**이름 로그인**으로 네온 슈터의 같은 이름을 연동합니다. 이름과 최고 기록, 네온 슈터의 승수와 클리어 수가 랭킹에 표시됩니다. **랭킹 / 고스트**에서 상대를 선택한 뒤 **레이스 시작**을 누르세요. 첫 기록이 올라오기 전에도 HORIZON GT와 겨룰 수 있습니다. 하늘색 고스트는 내 차와 충돌하지 않습니다. 미로그인 상태는 연습 주행입니다. 네트워크 랭킹은 위 온라인 주소에서 이용합니다.

속도를 올리고 커브에 진입할 때 조향과 드리프트를 함께 누르세요. 오른쪽 커브라면 D 또는 →와 Space를 누릅니다. 차는 오른쪽으로 돌고 뒷바퀴는 왼쪽으로 흐릅니다. 고속에서 깊게 꺾을수록 속도가 줄고 회전 반경이 작아집니다. 차가 원하는 출구 쪽을 향하기 시작하면 Space와 방향키를 놓고 가속만 유지하세요.

첫 우측 코너에서는 출발부터 가속을 유지한 채 약 149km/h로 진입해 →와 Space를 약 0.4초간 함께 눌러 보세요. 왼쪽 바깥에서 출발해 안쪽 연석을 따라 빠져나가는 예입니다. 진입 위치와 속도에 따라 누르는 시간을 조절하세요. 스틱은 덜 기울일수록 넓게 돕니다.

앞쪽으로 진행하면서 타이어가 미끄러질 때 하단 게이지가 차오릅니다. 한 줄을 채우면 니트로 한 개를 얻고 최대 세 개까지 쌓입니다. 출구를 향해 핸들을 풀고 N을 눌러 2.2초간 가속하세요. 잔디, 역주행, 충돌 직후와 부스터 작동 중에는 게이지가 쌓이지 않습니다.

![고스트 배틀](horizon.png)
![운전석](horizon-cabin.png)

VENTO GT 한 대로 해안 순환도로를 세 바퀴 달리는 싱글 타임 어택입니다. 한 바퀴는 1.90 km이며, 코스는 등대와 야자수 직선로부터 고저차가 있는 산길과 해안 커브로 이어집니다. 한 바퀴 안에서 세 구간을 순서대로 통과해야 기록이 인정됩니다.

카메라 전환은 C입니다. 두 번 누르면 운전석에서 회전수·속도 바늘과 스티어링 휠이 움직이는 것을 볼 수 있습니다.

## 바로 달리기

- Windows 64비트 배포본은 폴더 전체를 압축 해제하고 `Haeon.exe`를 엽니다. 타이틀에서 W로 직접 출발하거나 G로 시범 주행을 시작합니다.
- 웹 단일 파일은 WebGL 2를 지원하는 브라우저에서 열고 **레이스 시작**을 누릅니다. 외부 서버에 연결하지 않습니다. 휴대폰에서는 가로 모드를 권장합니다. 오른쪽 페달을 누른 채 왼쪽 패드를 좌우로 움직입니다. 상단 C는 시점, G는 시범 주행입니다.
- Android 디버그 APK의 조작은 화면 왼쪽을 좌우로 드래그해 조향하고 오른쪽 빈 곳을 눌러 가속합니다. 오른손을 아래로 끌어 제동합니다. **RESET CAR**는 코스 복귀, ↺는 재시작입니다. 앱은 상단에 랩과 시간을 숫자로 표시합니다. iOS 내보내기는 Mac에서 `python3 build.py simulator`로 빌드할 수 있는 소스입니다.

| 동작 | 키보드 | 표준 패드 |
|---|---|---|
| 가속 | W / ↑ | RT |
| 제동, 정차 후 후진 | S / ↓ | LT |
| 조향 | A D / ← → | 왼쪽 스틱 |
| 드리프트 | Space | A |
| 니트로 | N, 웹에서는 Shift도 가능 | RB |
| 카메라 순환 | C | Y |
| 도로 중앙 복귀, 2초 가산 | E | B |
| 시범 주행 전환 | G | X |
| 다시 시작 / 일시 정지 | R / P | |
| 화면 정보 / 저장 / 불러오기 | F1 / F5 / F9 | |

패드 입력은 Windows XInput과 웹 표준 매핑을 대상으로 합니다. 웹판은 먼저 화면의 시작 버튼을 누릅니다. C를 누르면 기본 추적, 낮은 추적, 운전석, 전방에서 차를 비추는 시점으로 순환합니다. 코너에서 **BRAKE**가 뜨면 함께 표시되는 권장 속도까지 줄여 진입합니다. 연석에서는 차체가 진동하고 잔디에서는 가속과 조향 반응이 느려집니다. 가드레일에 부딪히면 속도가 떨어집니다.

G로 켜는 시범 운전은 코스의 굽은 정도를 읽고 차와 동일한 조향·가속·제동 모델을 사용합니다. 운전권은 G로 회수할 수 있습니다. 한 번이라도 시범 운전을 사용한 경기는 DEMO로 분류합니다. 웹에서는 수동 주행 중 가장 빠른 랩을 브라우저 로컬 저장소에 남깁니다. 파일이나 브라우저 프로필을 바꾸면 기록이 분리될 수 있습니다.

## 에이전트와 제작하기

Windows SDK 루트에서 실행합니다. 별도 프로젝트를 만들 때는 새 폴더를 지정합니다.

```powershell
.\haeon.cmd run examples/Marea --quality high
.\haeon.cmd init out/MyCircuit --template horizon
.\haeon.cmd validate out/MyCircuit
.\haeon.cmd simulate out/MyCircuit --ops "@out/MyCircuit/route.json"
.\haeon.cmd capture out/MyCircuit --ops "@out/MyCircuit/intro.json" --quality high --size 1920x1080 --out out/drive.png
.\haeon.cmd build out/MyCircuit --quality high --out out/MyCircuitWin
.\haeon.cmd verify out/MyCircuitWin
.\haeon.cmd html out/MyCircuit --quality high --out out/MyCircuit.html
```

`step` 입력에서 `move` 첫 수는 좌우 조향, 둘째 수는 페달입니다. 각 값은 −1부터 1까지입니다. `jump`는 드리프트, `use`는 복귀, `buttons`의 C와 G는 카메라와 시범 운전을 전환합니다. 항목 하나에 입력한 버튼은 첫 틱에만 적용됩니다. 전진할 때 실제 진행 방향은 라디안 단위로 `state.heading - state.slip`입니다. `heading`은 차체가 향하는 각도이며, 오른쪽 회전이 양수입니다. 같은 복귀 입력을 계속 유지해도 페널티는 한 번만 부과됩니다. 다음 입력을 `drive.json`으로 저장한 뒤 `.\haeon.cmd simulate examples/Marea --ops "@drive.json"`으로 실행할 수 있습니다.

```json
[
  {"op":"step","move":[0,1],"frames":345},
  {"op":"step","move":[0.25,0.65],"buttons":["C"],"frames":12},
  {"op":"state"}
]
```

- `snapshot.state`의 `phase`는 ready, count, running, finish 순으로 바뀝니다. `elapsed`, `current`, `best`, `penalty`, `lap1` 등은 60Hz 틱으로 표시합니다. `speed`는 km/h이며 `velocity`는 부호 있는 m/s입니다. `progress`는 현재 랩의 진행 거리, `distance`는 시작 후 누적한 부호 있는 거리입니다. `auto`는 현재 운전 보조 여부, `demo`는 이번 경기에서 사용한 이력입니다.
- `project.json`의 `circuit.path`는 Y축이 위인 미터 좌표입니다. 끝과 처음을 자동 연결하므로 첫 점을 끝에 복제하지 않습니다. 인접점의 수평 거리는 0.5~12m입니다. `laps`는 바퀴 수, `halfWidth`는 도로 반폭, `wheelbase`와 `track`은 축간거리와 윤거, `radius`는 타이어 반지름입니다. `wheels` 순서는 좌전, 우전, 좌후, 우후입니다. 새 코스를 만들 때 지면 메시와 경로를 함께 수정합니다.
- `examples/Marea/art/Marea.blend`에 원본 컬렉션 20개가 있습니다. 모델의 로컬 전방은 Blender +Y입니다. `.\haeon.cmd blender out/MyCircuit`로 복사본의 `art/blender.json` 목록을 다시 내보냅니다. 차량과 바퀴는 런타임에 결합됩니다. 조립용 부품이 원점에 겹쳐 있으므로 Blender에서는 편집할 컬렉션만 표시합니다.
- `art/marea.py`는 Blender 배경 모드에서 `examples/Marea`의 기본 프로젝트와 모델, 리플레이 파일을 다시 만드는 생성기입니다. `python art/motor.py`는 합성 음원 10개를 만듭니다. 두 생성기는 해당 예제의 동명 파일을 덮어씁니다.
- `intro.json`은 출발 직후, `lap.json`은 첫 바퀴 통과, `route.json`은 완주 검증에 사용합니다. `showcase.json`은 73초 분량의 시점 전환 리플레이입니다. NumPy와 FFmpeg가 있는 Windows 환경에서 `python art/showcase.py --out out/drive.mp4`로 1280×720, 30fps 영상을 생성합니다. 녹화용 PNG 수천 장을 담을 여유 공간이 필요합니다. 음원은 6틱마다 회전수와 속도를 읽고 이벤트 발생 시점에 효과음을 합성합니다.

## 범위

차량, 조종석, 코스 메시, 식생과 합성 음원은 이 게임을 위해 제작했습니다. 직접 구현한 차량 모델은 속도, 경사, 횡방향 미끄러짐, 노면 저항과 코스 경계 충돌을 60Hz로 계산합니다. 하중 변화는 시각적 피칭과 롤로 표현합니다. 부품별 변형이나 실제 차량의 타이어 물성 시험 데이터를 사용하지 않습니다. 광택은 물리 기반 재질, 하늘 환경맵, 절차적 반사와 그림자 지도로 표현합니다. 반사에는 화면 속 모든 물체가 정확하게 포함되지 않습니다. 영상과 기본 빌드는 래스터화 경로를 사용합니다. 플랫폼별 그림자, 모션 블러, 계기판, 오디오 재생 방식에 차이가 있습니다.

## 리플레이와 리소스

기존 복제본과의 호환을 위해 내부 원본 폴더명 `examples/Marea`와 `Marea.blend`를 유지합니다. `--template horizon`은 같은 원본에서 복제합니다. `buttons:["N"]`은 니트로입니다. `state.charge`는 0~1의 진행도, `nitro`는 보유 개수, `boost`는 남은 틱입니다. `trial` 연산의 `inputs`는 [틱 수, 조향, 페달, 비트 필드]의 배열입니다. 조향과 페달은 −1000부터 1000까지입니다. 비트 1은 드리프트, 2는 니트로, 4는 복귀입니다. `rival`의 `samples`에는 재생 결과의 6틱 단위 [x,y,z,차체 방향 라디안,거리] 행을 사용합니다.

`python art/showcase.py --route examples/Marea/teaser.json --out out/horizon.mp4`로 22.7초 시점 전환 영상을 다시 녹화합니다. 배포된 사이트와 APK는 조작을 기다리며 자동 입력을 실행하지 않습니다.

실사 환경과 재질은 Poly Haven의 [CC0](https://polyhaven.com/license) 리소스를 사용했습니다.

- [Kloofendal 48d Partly Cloudy](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) 하늘 환경맵을 엔진용 JPEG로 변환했습니다.
- [Road Damaged Clean](https://polyhaven.com/a/road_damaged_clean), [Rock Face](https://polyhaven.com/a/rock_face), [Rocky Terrain 02](https://polyhaven.com/a/rocky_terrain_02)에서 색상, 표면 법선, 거칠기 지도를 사용합니다. 일부 이미지는 Windows 호환성을 위해 PNG로 변환했습니다.
- `project.json`의 `bind_` 접두어를 가진 재질은 같은 이름의 Blender 재질에 대응합니다. `bind_Asphalt`는 도로의 `Asphalt`를 교체합니다. 환경맵과 표면 지도는 예제의 `assets` 폴더에 유지합니다.
