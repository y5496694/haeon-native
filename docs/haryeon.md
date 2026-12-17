# 별바다의 초대 · 하련

해온 네이티브로 만든 17.5초 소환 컷신입니다. 주인공 한 명을 위한 고정 연출입니다. 결제, 재화, 확률 추첨은 없습니다.

## 감상하기

- HTML을 WebGL 2가 지원되는 Chrome이나 Edge에서 엽니다. 오프라인에서 실행되며 별도 설치나 로그인이 필요 없습니다.
- **소환하기** 또는 Space로 시작합니다. 재생 중 Space로 정지하거나 다시 재생할 수 있습니다. R은 다시 소환, M은 음소거, F는 전체 화면, Esc는 결과 화면으로 이동합니다. 소환 중 건너뛰기를 누르면 획득 연출로 바로 갑니다.
- **3D 감상** 또는 V로 모델을 봅니다. 마우스나 손가락으로 돌리고 휠로 확대하세요. 얼굴 버튼으로 머리를 추적하고, 손 버튼을 누르면 손바닥을 따라갑니다. 같은 자리에 나타나는 부채 버튼을 누르면 부채를 쥔 손을 추적합니다. 전신을 누르면 추적을 끕니다. 1× 버튼을 눌러 0.5×와 0.25×로 바꿀 수 있습니다. 모션 재생을 누르면 재생 중에도 다른 각도에서 움직임을 볼 수 있습니다. 슬라이더로 시점을 선택합니다. 열 때 URL에 `#model`을 붙이면 이 모드로 시작합니다.
- 3D 감상에서 **돌풍** 또는 W를 누르면 왼쪽과 오른쪽으로 번갈아 바람이 붑니다. **물리 켬** 또는 P로 움직임을 끄면 기본 포즈를 볼 수 있습니다. 모션 재생을 멈춰도 물리가 켜진 동안에는 머리와 의상이 계속 움직입니다. 초기화를 누르면 기본 바람과 11.40초로 돌아갑니다.
- 첫 배너와 마지막 획득 장면은 오리지널 일러스트입니다. 빛이 터지면서 하련이 등장하는 5.00초부터 12.25초까지는 Blender의 3D 모델을 해온이 매 프레임 변형하고 렌더링합니다. 빠른 회전과 밝은 전환이 있습니다. 효과 없이 자세를 보고 싶을 때는 3D 감상을 이용하세요.

## 에이전트 명령

저장소 루트에서 실행합니다. Windows를 사용하지 않는 경우 `python cli/haeon.py`로 시작하세요. 이 샘플의 소스 ZIP에는 빌드에 필요한 WebAssembly가 포함됩니다. 저장소의 소스만 있는 경우 Emscripten을 활성화하고 `rebuild-web`으로 먼저 생성합니다. 데스크톱 시뮬레이션에는 별도로 `rebuild`가 필요합니다.

```powershell
.\haeon.cmd validate samples/Haryeon
.\haeon.cmd simulate samples/Haryeon --ops "@samples/Haryeon/checkpoints.json"
.\haeon.cmd summon build --out Haryeon.html
.\haeon.cmd summon capture --time 7.85 --out reveal.jpg
.\haeon.cmd summon capture --model --angle 36 --time 11.4 --out turn.jpg
.\haeon.cmd summon capture --face --time 11.4 --out portrait.jpg
.\haeon.cmd summon capture --face --time 11.43 --angle -2 --elevation -12 --distance 0.996 --width 1920 --out reference.jpg
.\haeon.cmd summon capture --time 11.52 --hand open --angle -14 --out reach.jpg
.\haeon.cmd summon capture --time 11.41 --hand fan --angle -27 --out grip.jpg
.\haeon.cmd simulate samples/Haryeon --ops "@samples/Haryeon/wind.json"
.\haeon.cmd summon capture --time 11.43 --model --wind -1 0 0 --gust -26 18 -13 --advance 12 --out gust.jpg
.\haeon.cmd summon capture --time 11.43 --model --no-physics --out base.jpg
.\haeon.cmd summon render --fps 60 --width 1920 --out Haryeon.mp4
```

영상은 목적지와 같은 디스크에서 임시 MP4로 만든 후 모든 프레임과 오디오의 인코딩이 성공하면 교체합니다. 출력 중 WebGL 연결이 끊기면 같은 물리 설정과 해상도로 끊긴 프레임을 SwiftShader에서 다시 그립니다. 최대 두 번 복구를 시도하며 성공하면 다음 프레임부터 기본 렌더러를 사용합니다. 명령 결과의 `restarts`에는 다시 시작한 횟수가 표시됩니다.

스틸도 3D 화면이 검게 나오거나 WebGL 연결이 끊기면 같은 시점을 SwiftShader에서 한 번 더 캡처합니다. 결과의 `softwareRetry` 값으로 확인할 수 있습니다.

스틸과 영상에는 Chrome 및 Python Playwright가 필요합니다. 동영상에는 ffmpeg와 H.264, AAC 인코더도 필요합니다. `--time`은 초, `--angle`은 좌우 각도(도)입니다. 스틸의 `--elevation`은 고도각(도)으로 음수이면 아래에서 올려다봅니다. `--distance`는 추적하는 관절 또는 전신 중심까지의 거리(장면 단위)입니다. 두 옵션 중 하나만 지정해도 3D 감상 카메라로 전환합니다. 가로 해상도는 1280 또는 1920이며 MP4는 초당 30 또는 60프레임입니다.

## 편집하기

`samples/Haryeon` 아래에서 작업합니다. Blender 4.3을 사용했습니다. 편집할 때는 먼저 별도 사본을 저장하세요. 생성 스크립트는 같은 이름의 모델과 애니메이션을 다시 씁니다.

- `Haryeon.blend`에는 437개 관절로 구성한 뼈대와 Starlit 액션이 있습니다. `atelier.py`로 다시 만들면 내보내기 직후 `dynamics.write_rig`가 물리 설정을 GLB에 담습니다. Blender에서 별도로 내보낸 GLB에는 이 설정이 빠지므로 기존 설정을 옮겨야 합니다. 스킨, UV 채널, 액션 이름과 관절 이름을 유지하세요. `Solstice`, `Finger1.1`, `Head`를 추적해 부채와 손끝, 얼굴 주변 효과를 만듭니다.
- `atelier.py`는 스크립트에서 모델을 다시 만드는 코드입니다. `blender -b --factory-startup --python-exit-code 1 --python atelier.py`로 실행합니다. 얼굴과 의상은 UV 매핑된 이미지입니다. 단색 재질의 첫 번째 UV 좌표는 해온 셀 셰이더가 읽는 표면 코드입니다. Blender의 기본 뷰포트와 게임은 음영이 다릅니다.
- `project.json`의 invitation 시퀀스에 60Hz 카메라와 전환 이벤트가 있습니다. `actor.js`는 C++에서 계산한 스킨, 삼각형, 카메라 행렬을 WebGL 2로 그리고 `effects.js`는 소환 나침반과 유성, 제비, 물결, 꽃잎 및 획득 화면을 합성합니다. `player.js`가 오디오 클록과 재생 인터페이스를 담당합니다. 웹의 화면 효과를 포함한 완성본에는 `summon` 명령을 사용하세요.
- 공중에서 손을 뻗는 11.43초 부근의 원근은 `project.json`의 687틱 카메라 키를 중심으로 정합니다. `actor.js`에서 변형된 메시를 광원 방향에서 한 번 더 그려 2048×2048 깊이 지도를 만들고 주변 아홉 지점의 깊이를 비교해 그림자 가장자리를 부드럽게 합니다. 3D 감상에서 시점을 돌려도 그림자의 위치는 모델과 조명을 따라갑니다.
- `score.py`는 오리지널 반주와 효과음을 만듭니다. NumPy, SciPy 및 ffmpeg가 필요합니다. 음향과 영상의 길이를 함께 변경할 때는 `record.py`와 `player.js`의 길이도 맞춥니다.
- 일러스트와 하늘, 얼굴 및 의상 재질은 OpenAI 내장 이미지 생성 도구로 제작했습니다. 프롬프트는 [prompts.md](../samples/Haryeon/prompts.md)에 있습니다. 하련은 이 작품을 위해 디자인한 캐릭터입니다.

## 하련의 모션 편집

- `atelier.py`의 `block`에서 체중 이동과 상체 회전, 눈썹과 시선, 눈꺼풀, 입꼬리, 턱의 키를 초 단위로 조정합니다. `reach`는 가슴을 기준으로 손목 위치와 팔꿈치 방향을 받아 윗팔과 아래팔을 풉니다. 팔이 거의 펴지면 목표까지의 거리를 지수 곡선으로 조정해 팔꿈치 회전이 급격히 바뀌지 않게 합니다. 60Hz에서 손목과 팔꿈치의 프레임 간 회전 상한을 8도로 검사합니다. 손가락 10개에 3개씩 관절이 있고 펴는 손은 손가락별 시차를 둡니다. 부채는 손목에 연결되며 손잡이 위의 회전축에서 16개 살이 펼쳐집니다.
- `atelier.py`의 `shape`에서 정점과 관절의 기준 위치를 함께 조정합니다. 머리카락은 가르마, 앞머리, 옆머리, 잔머리, 긴 머리로 나눠 단면이 회전하며 끝이 가늘어지는 곡면으로 만듭니다. 반사와 끝 색은 `actor.js`에서 조정합니다.
- `dynamics.py`에는 66개 관절 열의 이름, 접촉 대상, 복원력, 공기 저항, 바람에 대한 반응과 허용 변위가 있습니다. 이 360개 관절에는 애니메이션 키를 저장하지 않습니다. 해온에서 `extras.haeonMotion`을 읽어 재생 중에 계산하므로 일반 GLB 뷰어나 Blender에서는 기본 동작만 보입니다.
- 데스크톱과 웹은 `src/secondary.inl`의 계산 코드를 공유합니다. 기준 자세를 초당 60회 얻고 각 구간을 세 번 나눠 적분합니다. 뿌리를 고정하고 가닥 길이를 유지하며 머리와 흉곽, 양팔, 양다리에 10개 캡슐을 놓아 접촉을 근사합니다. 소매 하나마다 중앙과 두 가장자리에 관절 열을 두고 가로 및 대각선 제약 96개로 양쪽 소매의 폭과 비틀림을 제어합니다. 치마 주름은 20개 제약으로 이어지며 긴 머리의 주요 가닥은 240개 지점 쌍에서 최소 간격을 유지하도록 서로 밀어냅니다. 모든 천 삼각형과 낱개 머리카락 사이의 충돌을 검사하지는 않습니다. 큰 돌풍이나 일부 시점에서 장식이 옷감과 겹칠 수 있습니다.
- `python tests/test_summon.py`는 GLB의 스킨, 관절, 물리 설정, 키 간격, 동작 변화, 카메라 이벤트를 검사합니다. 네이티브 빌드가 있으면 돌풍 전후의 관절과 길이 제약도 확인합니다. 7.27초 눈 감기, 7.85초 부채 펼치기, 10.96초 손 모으기, 11.43초 공중 자세, 11.95초 손 뻗기를 확인하세요.

### 에이전트의 바람 제어

`summon render`와 `summon capture`에 `--wind X Y Z`를 추가하면 장면의 기본 바람을 지정합니다. 기본값은 `1 0 0`입니다. `--no-physics`로 보조 물리를 끌 수 있습니다. 스틸 전용 옵션인 `--gust X Y Z`는 해당 시점에 돌풍을 더하고 `--advance N`은 기본 자세를 유지한 채 N/60초만큼 물리를 진행합니다. 돌풍만 지정하면 12틱을 진행합니다.

`simulate`의 `wind` 명령을 웹에서는 `haeonSummon.wind({wind:[-1,0,0], gust:[-26,18,-13], advance:12})`로 호출할 수 있습니다. `enabled`로 물리를 켜고 끕니다. `wind`와 `gust`는 월드 좌표의 방향과 강도를 나타내며 벡터 길이 한도는 각각 8과 150입니다. 생략한 바람 값은 유지합니다. `advance` 범위는 0~600입니다. 반환값에서 `frame`은 기준 포즈의 시점, `steps`는 이번 시뮬레이션에서 실행한 적분 횟수, `maxStretch`는 구간 길이의 최대 오차, `maxOffset`은 끝점의 최대 변위입니다. `links`는 관절 열 사이의 제약 수이며 `contactCorrections`는 마지막 물리 틱에서 긴 머리 가닥의 간격을 보정한 횟수입니다. 한 쌍을 여러 차례 보정할 수 있습니다. 뒤로 탐색하면 현재 기본 바람으로 다시 계산하므로 일시적 돌풍은 보존되지 않습니다.
