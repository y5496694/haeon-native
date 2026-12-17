# 하련 · 꽃비의 정원

[모바일과 PC에서 바로 플레이](https://aiedue.ddns.net/haryeon-bloom/)

하련을 조작해 벚꽃 정원의 슬라임 10마리를 처치하는 1인용 3D 액션 게임입니다. 세 번째 무리에는 황금 슬라임 왕이 등장합니다. 첫 이동이나 공격부터 기록이 시작됩니다. 일시 정지 중에는 시간이 흐르지 않습니다. 최고 기록은 현재 브라우저에 저장됩니다.

![모바일 가로 화면에서 하련과 첫 번째 슬라임 무리](bloom.jpg)

## 조작

|동작|모바일·태블릿|PC|
|---|---|---|
|이동|왼쪽 스틱|WASD 또는 방향키|
|시점|빈 화면 밀기|드래그, 휠로 확대와 축소|
|부채 연격|부채 길게 누르기|J 또는 마우스 왼쪽 버튼 길게 누르기|
|안개 걸음|달리는 사람|Shift 또는 Space|
|바람꽃|청록색 소용돌이|E|
|연화난무|기운이 100%일 때 꽃|Q|
|일시 정지 및 재시작|오른쪽 위 일시 정지|Esc|

가장 가까운 적을 자동으로 겨냥합니다. 공격을 맞히면 연화 기운이 찹니다. 붉은 원은 착지 지점입니다. 몸을 납작하게 웅크린 슬라임이 뛰어오르면 원 밖으로 이동하세요. 황금 슬라임 왕의 충격파는 안개 걸음으로 통과할 수 있습니다. 초록 결정을 모으면 체력을 회복합니다.

## 연화난무

기운이 100%가 되면 꽃 버튼이나 Q를 누르세요. 카메라가 부채에서 하련의 얼굴로 이동하며 눈을 뜨고 윙크하는 2.4초짜리 3D 연출이 나옵니다. 이때 전투와 기록 시간이 멈춥니다. 다시 정원으로 돌아오면 금빛 연꽃이 펼쳐지며 세 차례 타격합니다.

![연화난무 3D 클로즈업](bloom-vow.jpg)

전투에 쓰는 3D 모델에서 머리와 부채 관절을 추적합니다. `choreography.py`에서 동작과 부채를 펼치는 시점을, `vow.js`에서 카메라와 배경을, `island.js`에서 전장의 입체 연꽃과 문양을 바꿀 수 있습니다. `PetalVow`는 기존 하련 블렌더 원본의 표정과 손 제스처를 재사용해 만든 전용 애니메이션입니다. 빌드할 때 `samples/Haryeon/assets/dancer.glb`도 필요합니다.

## 빌드와 입력 재현

저장소 루트에서 실행합니다. WebAssembly 런타임이 없는 새 체크아웃에서는 먼저 해온의 `rebuild-web`을 실행합니다. 브라우저는 WebGL 2, WebAssembly와 gzip DecompressionStream을 지원해야 합니다. 생성한 HTML 하나에 엔진, 모델, 셰이더와 전투 로직이 들어 있습니다.

```powershell
.\haeon.cmd bloom build --out out/Bloom/index.html
.\haeon.cmd bloom simulate --ops "@samples/Bloom/route.json" --out out/Bloom-run.json
python -m unittest discover -s tests -p test_bloom.py
```

시뮬레이션은 Node.js에서 실제 브라우저와 같은 `garden.js`를 실행합니다. 입력은 60Hz 틱을 기준으로 적용합니다. `dx`와 `dz`는 -1부터 1까지의 월드 좌표축 입력입니다. 기본 카메라에서 앞으로 가는 방향은 `dz=-1`입니다. `frames`를 생략하면 한 틱입니다. 기술을 한 번 누를 때는 해당 버튼을 한 틱만 true로 설정합니다. 시뮬레이션 결과에는 시간, 캐릭터 체력과 기운, 기술 상태, 남은 적의 위치, 웨이브, 처치 수 및 승패가 포함됩니다.

```json
[
  {"frames": 25, "dz": -1},
  {"frames": 70, "attack": true},
  {"skill": true},
  {"frames": 37},
  {"dx": 1, "dash": true},
  {"frames": 60, "attack": true}
]
```

### 궁극기 재현

```powershell
.\haeon.cmd bloom simulate --ops "@samples/Bloom/vow.json"
```

이 입력으로 현재 전투 밸런스에서 첫 궁극기를 발동한 뒤 70번째 연출 틱에서 상태를 읽을 수 있습니다. 결과의 `cinematic`에는 클립 이름과 진행 틱, 전체 길이가 들어 있습니다. 평상시에는 null입니다. 엔진의 `pose` 명령에 다음처럼 `anchors`를 지정하면 필요한 관절만 추적할 수 있습니다. 각 결과는 지정한 관절의 로컬 위치에 오프셋을 적용한 월드 좌표입니다.

```json
{"op":"pose","id":"Haryeon","anchors":{"head":{"joint":"Head","offset":[0,0.097,0.014]},"tip":{"joint":"Rib08","offset":[0,0.393,0]}}}
```

## 캐릭터와 제작 파일

- `samples/Bloom/field.glb`는 하련의 블렌더 모델에서 추출한 전투용 메시입니다. 446개 스킨 관절과 66개 물리 체인을 유지합니다. `choreography.py`가 달리기와 부채 기술을 포함한 9개 클립을 추가합니다. `samples/Haryeon/actor.js`와 해온 WebAssembly가 스키닝, 모션 레이어, 머리카락과 의상 물리를 처리합니다.
- `island.js`는 지형, 누각, 식생, 하늘, 슬라임과 장판을 그립니다. `play.js`는 입력과 카메라, 효과, 소리 및 HUD를 담당합니다. `index.html`은 빌드 템플릿입니다.
- 전투용 메시를 다시 만들려면 Pillow와 Blender 4.3이 필요합니다. 빈 작업 폴더를 지정하세요. 별도 블렌더 파일과 GLB를 만들고 기존 컷신은 보존합니다.

```powershell
python samples/Bloom/lod.py "C:/Program Files/Blender Foundation/Blender 4.3/blender.exe" out/BloomAtelier
Copy-Item out/BloomAtelier/assets/dancer.glb samples/Bloom/field.glb
.\haeon.cmd bloom build --out out/Bloom/index.html
```

달리기의 골반과 하체에 [해온 모션 라이브러리](mocap.md)의 CMU 09_01을 사용했습니다. 공격과 회피는 하련의 부채와 의상에 맞춰 제작한 동작입니다.

The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.
