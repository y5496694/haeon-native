# 별바다의 초대 · 하련

해온 네이티브로 만든 17.5초 소환 컷신입니다. 주인공 한 명을 위한 고정 연출입니다. 결제, 재화, 확률 추첨은 없습니다.

## 감상하기

- HTML을 WebGL 2가 지원되는 Chrome이나 Edge에서 엽니다. 오프라인에서 실행되며 별도 설치나 로그인이 필요 없습니다.
- **소환하기** 또는 Space로 시작합니다. 재생 중 Space로 정지하거나 다시 재생할 수 있습니다. R은 다시 소환, M은 음소거, F는 전체 화면, Esc는 결과 화면으로 이동합니다. 소환 중 건너뛰기를 누르면 획득 연출로 바로 갑니다.
- **3D 감상** 또는 V로 모델을 봅니다. 마우스나 손가락으로 돌리고 휠로 확대하세요. 전신과 얼굴 버튼으로도 거리를 바꿉니다. 모션 재생을 누르면 재생 중에도 다른 각도에서 움직임을 볼 수 있습니다. 슬라이더로 시점을 선택합니다. 열 때 URL에 `#model`을 붙이면 이 모드로 시작합니다.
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
.\haeon.cmd summon render --fps 60 --width 1920 --out Haryeon.mp4
```

스틸과 영상에는 Chrome 및 Python Playwright가 필요합니다. 동영상에는 ffmpeg와 H.264, AAC 인코더도 필요합니다. `--time`은 초, `--angle`은 도 단위입니다. 가로 해상도는 1280 또는 1920이며 MP4는 초당 30 또는 60프레임입니다.

## 편집하기

`samples/Haryeon` 아래에서 작업합니다. Blender 4.3을 사용했습니다. 편집할 때는 먼저 별도 사본을 저장하세요. 생성 스크립트는 같은 이름의 모델과 애니메이션을 다시 씁니다.

- `Haryeon.blend`에는 63개 뼈대와 Starlit 액션이 있습니다. 애니메이션이 포함된 GLB로 내보내고 `assets/dancer.glb`를 갱신합니다. 스킨, UV 채널, 액션 이름과 관절 이름을 유지하세요. `Solstice`, `Finger1.1`, `Head`를 추적해 부채와 손끝, 얼굴 주변 효과를 만듭니다.
- `atelier.py`는 스크립트에서 모델을 다시 만드는 코드입니다. `blender -b --factory-startup --python-exit-code 1 --python atelier.py`로 실행합니다. 얼굴과 의상은 UV 매핑된 이미지입니다. 단색 재질의 첫 번째 UV 좌표는 해온 셀 셰이더가 읽는 표면 코드입니다. Blender의 기본 뷰포트와 게임은 음영이 다릅니다.
- `project.json`의 invitation 시퀀스에 60Hz 카메라와 전환 이벤트가 있습니다. `actor.js`는 C++에서 계산한 스킨, 삼각형, 카메라 행렬을 WebGL 2로 그리고 `effects.js`는 소환 나침반과 유성, 제비, 물결, 꽃잎 및 획득 화면을 합성합니다. `player.js`가 오디오 클록과 재생 인터페이스를 담당합니다. 웹의 화면 효과를 포함한 완성본에는 `summon` 명령을 사용하세요.
- `score.py`는 오리지널 반주와 효과음을 만듭니다. NumPy, SciPy 및 ffmpeg가 필요합니다. 음향과 영상의 길이를 함께 변경할 때는 `record.py`와 `player.js`의 길이도 맞춥니다.
- 일러스트와 하늘, 얼굴 및 의상 재질은 OpenAI 내장 이미지 생성 도구로 제작했습니다. 프롬프트는 [prompts.md](../samples/Haryeon/prompts.md)에 있습니다. 캐릭터의 뼈대와 포즈는 직접 설계한 키프레임입니다. 머리와 의상 움직임은 관절로 제어하며 전신 천 충돌이나 실시간 물리 시뮬레이션은 사용하지 않습니다.
