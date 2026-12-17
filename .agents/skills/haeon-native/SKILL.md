---
name: haeon-native
description: Haeon Native 자체 C++ 엔진에서 CLI로 Blender 모델, 컷신, 카툰 렌더링과 2D·3D 게임을 제작·검증하고 렌더링, 물리, 캐릭터 애니메이션, 월드 스트리밍과 멀티플레이 복구를 제어하거나 Windows, 웹, Android, iOS용 빌드를 만들 때 사용한다.
---

# Haeon Native

이 스킬 디렉터리에서 세 단계 위가 저장소 루트다. 해당 위치의 `.\haeon.cmd`를 PowerShell에서 호출한다. 제작용 Python은 3.11 이상이다. 소스만 받은 경우 `rebuild`로 C++와 HLSL을 컴파일한다. 기존 SDK라면 `doctor`에서 플레이어 유무를 확인한다. `test`는 CLI 통합 테스트다.

## 모션캡처

- [기본 라이브러리](../../../docs/mocap.md)는 엔진에 포함된다. 동작 제작 전 `mocap list`와 `mocap search "팔 뻗기"`로 검색한다. 기본 설치는 7개다. 주변을 살피며 걷는 105_18은 `mocap search "조심걷기"`로 찾는다. 목록의 2,435개 전부가 설치된 것으로 설명하지 않는다.
- `mocap info 05_02`로 길이와 원본을 확인하고 `mocap sample 05_02 --start 5.6`으로 자세를 읽는다. 미설치 항목은 선택한 동작 하나만 `mocap fetch ID` 또는 `mocap import ID --source DIR`로 추가한다. 저장된 파일은 `mocap verify`로 검사한다.
- `mocap export 07_01 --fps 60 --in-place --out walk.bvh`로 Blender용 모션을 만든다. 해온 T 자세는 `mocap apply 07_01 --model actor.glb --name Walk --out assets/actor-walk.glb`로 클립을 추가한다. 손가락과 표정은 별도로 연출한다.

## 기본 제작 흐름

- 3D 리소스는 Blender 원본을 `DIR/art`에 관리한다. 모델, 리깅과 클립을 Blender에서 제작하고 월드, 카메라, 입력, 규칙, 조명, 배포는 해온에서 다룬다. `init DIR --template pulse`로 편집 가능한 원본과 일괄 변환 목록을 복제한다.
- `blender DIR --rev REV`로 `art/blender.json`의 컬렉션을 일괄 갱신한다. 선택 갱신은 `blender DIR ID FILE.blend --collection NAME`을 사용한다. `HAEON_BLENDER`로 실행 파일을 지정할 수 있다. `validate DIR`와 `simulate DIR --ops "@DIR/route.json"`으로 결과를 확인한다.
- [제작 가이드](../../../docs/authoring.md)에서 `sequence` 키프레임과 자막, `record`, `world.toon` 프리셋을 확인한다. `patch DIR "@examples/toon-dusk.patch.json"` 적용 뒤 `capture`로 윤곽선과 명암을 검사한다.
- 자동차 타임 어택은 `init DIR --template horizon`에서 시작한다. [나래 호라이즌 제작 가이드](../../../docs/marea.md)를 읽고 `circuit.path`와 노면을 일치시킨다. `simulate DIR --ops "@DIR/route.json"`으로 완주, 세 구간과 거리, `snapshot.state.hits`를 확인한다. 직접 운전은 `step.move`로 조향과 페달을 지정한다. G는 시범 운전, C는 카메라다.
- 드리프트는 `jump`와 조향을 함께 사용하고 `state.nitro`가 1 이상이면 `buttons:["N"]`으로 부스터를 작동한다. `trial`과 `rival`로 서버와 같은 입력·고스트를 재생한다.
- [하련 도트 플랫포머](../../../docs/moonroad.md)는 `moonroad build --out out/Moonroad/index.html`로 빌드한다. `moonroad simulate --ops "@samples/Moonroad/route.json"`으로 완주를 재현한다. `cleared`가 참이고 `flowers`가 511이며 `boss`가 0인지 확인한다. 개별 구역은 `--stage 1`, `--stage 2`, `--stage 3`으로 지정한다. 점프와 발판 반동은 2D 플랫폼 모드의 `launch2d` 명령을 사용한다.
- [하련 전투 게임](../../../docs/bloom.md)은 `bloom build --out out/Bloom/index.html`로 패키징한다. `bloom simulate --ops "@samples/Bloom/route.json"`으로 이동, 연격, 광역 공격, 회피를 재현한다. `samples/Bloom/garden.js`는 웹과 CLI가 함께 사용한다. `bloom simulate --ops "@samples/Bloom/vow.json"`은 궁극기 도중의 `cinematic` 상태를 반환한다. `PetalVow` 카메라는 `samples/Bloom/vow.js`에서 조정한다. 밸런스를 수정하면 `python -m unittest discover -s tests -p test_bloom.py`로 승패와 재현을 확인한다.
- [하련 소환 컷신](../../../docs/haryeon.md)은 `summon build --out Haryeon.html`로 만든다. `summon capture --time 7.85 --out frame.jpg`로 확인하고 `--model --angle 35`로 모델의 다른 각도를 볼 수 있다. 원화와 얼굴을 비교할 때는 `--face --time 11.43 --angle -2 --elevation -12 --distance 0.996`로 같은 시점을 재현한다. 얼굴은 `--face`, 손과 부채는 `--hand open`과 `--hand fan`으로 추적한다. 눈꺼풀은 `--face --time 7.45`와 윙크가 보이는 8.20초, 회전은 `--model --time 9.85`, 손목과 손가락은 `--hand open --time 11.36`으로 확인한다. 실시간 바람은 `--wind -1 0 0`, 물리 끄기는 `--no-physics`를 쓴다. capture에 `--gust -26 18 -13 --advance 12`를 더해 같은 자세에서 변위를 확인한다. `simulate samples/Haryeon --ops "@samples/Haryeon/wind.json"`은 관절과 제약 오차를 반환한다. 소매와 치마의 연결 및 머리카락 간격 제약 수는 `links`, 마지막 틱에서 긴 머리 간격을 보정한 횟수는 `contactCorrections`로 확인한다. CMU 05_02와 15_06의 적용 구간과 강도는 `samples/Haryeon/acting.py`에서 조정한다. 저장된 `performance.json`으로 바로 재생성할 수 있다. 촬영본에서 다시 추출할 때만 `python samples/Haryeon/retarget.py 경로`를 실행한다. 관절 구성과 동작 키는 samples/Haryeon/dynamics.py와 atelier.py에서 수정한 뒤 Blender로 atelier.py를 다시 실행한다. `summon render --fps 60 --out Haryeon.mp4`로 소리와 함께 내보낸다. 카메라는 `samples/Haryeon/motion.py`의 `SHOTS`를 편집하고 `python samples/Haryeon/motion.py`로 다시 만든다. 전환 이벤트는 samples/Haryeon/project.json, 3D 모델과 리깅은 Haryeon.blend와 assets/dancer.glb에 있다.
- [만승초 비행](../../../docs/flight.md)은 `flight build --out flight.html`로 만든다. `flight simulate --place 2 --ops "@samples/Mansung/route.json"`으로 경로와 충돌을 확인하고 같은 인자의 `flight capture --out view.jpg`로 화면을 저장한다. `--dusk`로 노을을 선택한다. 1은 본관 전경, 2는 운동장, 3은 서쪽 언덕, 4는 시계와 교명, 5는 체육관, 6은 학교 상공, 7은 남쪽 진입로, 8은 동쪽 별관, 9는 현관이다. PC 비행 시 화면을 클릭하거나 F를 눌러 마우스를 잠그고 Esc로 해제한다. 실제 촬영과 재구성한 지형을 구별해 안내한다.
- [스토어 가이드](../../../docs/appstore.md)에 따라 `appstore inspect FILE.apk`로 로컬 검사한다. 공개 조회는 list와 show, 등록 요청 시 소유 확인은 mine으로 한다. check는 APK를 전송한다. 사용자가 해당 파일의 공개 등록을 승인한 경우에만 같은 인자로 publish와 --confirm을 한 번 사용한다. published와 download.verified를 각각 확인한다. 타인의 앱, 서명 오류, 관리형 패키지에는 중단한다. 로그인 정보는 채팅으로 받지 않는다.
- [나래 배포 가이드](../../../docs/narae.md)에 따라 `narae status`로 관리자를 확인하고 `deploy DIR --slug SLUG --dry-run`으로 충돌을 검사한다. 요청받은 실제 배포는 `--dry-run`을 빼고 실행한다. 같은 PC의 네온 슈터와 연동하려면 `--neon`을 준다. 기존 세션이 만료된 경우 대화형 `narae login`을 사용한다. 프로필과 인증값을 프로젝트에 저장하지 않는다.
- 2D 횡스크롤은 `--template glade`, 탑다운은 `--template harbor`에서 시작한다. `plane`, `actor2d`, `tile2d`를 사용한다. PNG 스프라이트 시트는 Pillow로 읽는다.
- 미러 저장의 기본은 `--profile-format pages`이다. `storage DB --player ID`로 플레이어를 확인하고 `--expand-profiles`는 새 백업과 함께 쓴다. `--idle-hz`는 `--hz`의 양의 약수로 설정한다.

## 도구 선택

- `schema cli`는 인수와 기본값, `schema project`와 `schema ops`는 JSON Schema를 제공한다. `$defs.action`은 게임 규칙에도 쓸 수 있는 연산이다. `$defs.op`는 에이전트 자동화 연산까지 포함한다.
- 기존 프로젝트는 `validate DIR`의 revision과 `get DIR /world`, `get DIR /rules`부터 읽는다. 프리팹 결과는 `get DIR /entities/<id> --compiled`로 조회한다. 대량 인스턴스가 있는 장면은 필요한 포인터만 읽는다.
- 새 게임은 `init DIR`로 만든다. 유적 탐험은 `--template vesper`, 강체 실험은 `--template foundry`를 활용할 수 있다. 두 예제의 `route.json`은 실행 가능한 회귀 검사다.
- [장면 제작 명세](../../../docs/project.md)에서 좌표계, 콜라이더, 재질과 이벤트를 확인한다. [CLI 명세](../../../docs/control.md)에서 연산별 인수와 응답 경로를 확인한다.

## 월드 이동과 분산 실행

- [노드와 월드 이동](../../../docs/roaming.md)을 따른다. `node WEB --key PATH`의 key는 비공개 파일이다. 응답 URL과 키 파일 경로로 만든 목록을 `serve WEB --nodes FILE`에 넘긴다. 프로필과 키 내용은 출력하거나 Git에 추가하지 않는다.
- `serve WEB --players 16 --shards 2 --roaming --store out/world.db --portals examples/portals.json`은 Foundry에서 포털을 사용한다. 기존 일반 게임 DB를 재사용하지 않는다. `travel SESSION --list`로 온라인 ID를 확인하고 `travel SESSION --profile FILE`로 위치를 조회한다.
- 한 명은 `--player ID`, 여러 명은 `--party "@ids.json"`을 쓴다. `travel SESSION --party "@ids.json" --from-shard 0 --to 1 --request group_01`처럼 원래 샤드와 요청 ID를 명시한다. 응답이 없으면 같은 인수와 ID로 재시도한다. `replayed`가 참이면 이전 결과다. 현재 위치는 다시 조회한다.
- `server SESSION`의 `metrics.shards`에서 `node`, `node_changes`와 `resumed_sessions`를 확인한다. 테스트를 끝낼 때 조정 서버부터 `server SESSION --stop`으로 종료하고 이번 작업에서 만든 노드만 정리한다. 실서비스 서버의 부하 시험에 기존 DB를 재사용하지 않는다.

## 변경과 증명

`asset DIR ID FILE`로 등록한 콘텐츠는 파일 해시로 복사된다. 새 revision을 받아 다음 변경의 기준으로 쓴다. 서로 참조하는 변경을 JSON Patch 배열 하나에 묶는다. `patch DIR "@edit.json" --rev REV --dry-run`으로 검사하고 같은 입력을 커밋한다. 리비전이 충돌하면 최신 값을 읽고 차이를 다시 작성한다. `undo`는 최신 커밋 하나를 복구한다.

`simulate DIR --ops "@route.json"`에 `audit`, `step`, `assert`를 넣는다. 이동 입력은 [오른쪽, 전진]이고 [0,1]이 전진이다. 시선은 [피치, 요]이며 단위는 도다. `step`은 60Hz다. `buttons`는 첫 틱만, `jump`와 `use`는 지정한 틱 동안 적용된다. 입력으로 완주 여부를 검증하고 `warp`나 직접 이벤트 주입은 원인 분리에 사용한다.

`capture DIR --out frame.png`를 통해 실제 시점을 확인한다. GPU가 없으면 `--driver warp`로 기능을 검사할 수 있다. 소프트웨어 렌더링 수치와 하드웨어 수치를 구분한다. `benchmark`는 고정 시점에서 GPU 완료까지 대기하는 렌더링 측정이다. 프레임 비용을 보고할 때 해상도, 품질, 장치와 표본 수를 적는다.

`live DIR --headless`는 일시 정지 상태로 시작한다. 반환된 session에 `send DIR SESSION --ops "@ops.json"`으로 접근한다. 작업 중인 세션은 `quit`으로 종료한다. `reload`는 디스크 내용을 읽어 게임을 처음부터 구성한다. 필요한 상태는 `--save`로 먼저 보관한다. 저장은 동일 revision에서만 복원한다.

여러 호출은 `rpc`의 JSON Lines로 보내거나 UTF-8 파일과 `"@경로"`를 쓴다. `ok:false`이면 `message` 또는 `errors`를 읽는다. 배포는 `build DIR --out NEW_DIR`와 `verify NEW_DIR`로 확인한다. 결과물은 폴더 전체다. 엔진을 수정한 경우 `rebuild`와 `test`를 다시 실행한다.

## 웹, 월드, 네트워크와 조명

[제작 가이드](../../../docs/production.md)에 재현 가능한 명령이 있다. 먼저 `doctor`의 `capabilities`를 확인한다. `wasm`이 없거나 공통 C++ 코드를 변경했다면 emsdk에서 `rebuild-web`을 실행한다. 서버는 `requirements-server.txt`, 브라우저 검사는 `requirements-qa.txt`를 사용한다.

1. 대규모 월드는 `init DIR --template highlands --side 128 --density 5600`으로 만든다. 커스텀 정적 엔티티는 `paged:true`로 지정하고 상호작용 대상은 상주시킨다. `cook DIR`로 바이트와 배치 예산을 확인한다. `simulate DIR --ops "@examples/atlas.ops.json"`으로 원거리 이동 전후의 지면 접촉, `stream.loaded`, `evicted`, `bodySlots`를 검사한다. 생성 가능한 인스턴스와 화면의 실제 드로 수를 구분한다.
2. 스트리밍 또는 협동은 `web DIR --out WEB`으로 빌드하고 `verify WEB`으로 검사한다. 타일 팩이 없는 싱글플레이는 `html DIR --out GAME.html`로 제공할 수 있다. `browser WEB --device phone --play --out phone.png`와 `tablet`, `landscape`, `desktop`을 사용한다. 테스트 환경에서 화면 크기 모의 실행과 실기기 결과를 구분한다.
3. `serve WEB --players 4`의 `url`과 `session`을 보관한다. `join URL --ops "@client.json"`은 `step`, `state`, `assert`만 허용한다. 검사 경로는 `self.at`, `players`, `world.state`를 사용한다. 작업이 끝나면 `server SESSION --stop`을 실행한다. `loadtest WEB --clients 8 --rounds 100`은 별도 로컬 방에서 실행된다.
4. `trace DIR --size 1280x720 --samples 64 --bounces 5 --timeout 600 --out reference.png`로 오프라인 결과를 만든다. `--panorama`는 2대1 출력에 사용한다. 생성된 파노라마를 `asset`으로 등록해 `/world/environment`에 연결한다. 실시간 결과는 `capture`와 `browser`로 따로 검증한다.

웹 샘플 6종을 갤러리로 묶으려면 저장소 루트에서 `python examples/collection.py --out Games.zip`을 실행한다. 저장된 키와 테스트 DB는 포함하지 않는다. ZIP 안의 PLAY.md를 참고한다.

## 0.7 고급 기능

[설정과 빌드 옵션](../../../docs/advanced.md)을 참고한다. `schema cli`에는 36개 명령, `schema ops`에는 게임 동작과 자동화 연산 46개가 있다.

- `init DIR --template atelier`에서 `surface DIR linen --preset weave --resolution 256 --seed 19 --scale 2`를 실행한다. 결과의 `surface.material`을 확인하고 `patch`로 엔티티 `mat`을 `linen`에 연결한다. `capture`와 `web`을 따로 검증한다. 기존 재질 교체는 `--replace --rev REV`를 쓴다.
- `capture DIR --ops "@examples/atelier-path.json" --size 1280x720 --warmup 255 --no-hud --quality low --timeout 400 --out result.png`에서 `metrics.path.maps`, `mipLevels`, `textureBytes`, `reducedMaps`를 읽는다. `rt.textureMB`는 텍스처의 픽셀 저장 한도다. 출력에 GPU 종류와 누적 표본 수를 명시한다.
- 서버 갱신이 늦어지면 `--workers 4`로 송신을 분리하고 같은 `--shards`, `--interest`, `--hz`에서 비교한다. 유한한 실험장에서는 `--turn-every 20`을 시험한다. 샤드별 `connections_by_shard`와 `confirmations_by_shard`를 비교하고 `client_hz`, `slowest_hz`, `skipped_batches`, `recovery`를 점검한다. 샤드를 합한 인원과 단일 월드 인원을 구분한다.
- Windows에서 `gpu`로 `software`, `compute`, `inlineDXR`를 읽는다. `capture examples/Atrium --ops "@examples/path.json" --driver hardware --quality low --size 1280x720 --warmup 63 --no-hud --out image.png --timeout 400` 후 `metrics.path.samples`를 확인한다. `dxr`는 선택한 어댑터가 지원할 때만 사용한다.
- `world.geometryIO`를 1~8로 설정하고 `{"op":"geometry","wait":false}`로 요청한다. `geometry`로 완료를 기다리고 `ready`와 `selected`를 검사한다. 웹에서는 `stats.meshTransfer.whole`이 0이어야 부분 전송을 확인할 수 있다.
- `{"op":"sweep","origin":[0,2,0],"direction":[0,-1,0],"radius":0.2,"distance":5}`로 발판을 찾는다. 빠른 구형 강체는 `ccd:true`로 지정하고 `step` 후 `state`의 `physics.ccdHits`와 `physics.ccdLimited`를 점검한다.
- `server SESSION`의 `metrics.shards` 또는 `loadtest`의 `server`에서 `tick_hz`, `simulation_hz`, `total_p95_ms`와 `coalesced`를 기록한다. `ack_hz`는 가장 늦은 접속자까지 기다린 부하 생성기의 회전 속도다.

- `virtualize SRC.obj --out MODEL.hvg --leaf 256` 후 `asset DIR ID MODEL.hvg`로 등록한다. `kind:virtual` 엔티티에 asset과 mat을 지정한다. `warp`와 `geometry`를 번갈아 원거리와 근거리 화면에서 페이지 교체와 삼각형 수를 확인한다. 루트 수보다 작은 예산은 허용하지 않는다.
- 캐릭터는 `init DIR --template studio`로 먼저 검증한다. `pose`의 노드 인덱스와 부모를 확인한 뒤 `clip`, `layer`, `ik`를 적용한다. 모델 공간 목표와 `joints[tip].localToModel`을 비교한다. 그래프의 when 조건, fade 틱, 마스크 root와 weight를 명시한다.
- `init DIR --template stride` 뒤 `simulate DIR --ops "@DIR/blend.json"`으로 혼합 보행을 검사한다. `pose.phase`와 `pose.anim.blend.weights`, `inspect.at`, `snapshot.state.plants`를 비교한다. 예제의 70번째 틱에서 plants는 3, foot은 L이다. 규칙에는 `{"op":"blend","id":"bot","input":[0.5,0.5]}`를 쓴다. `drive:false`는 제자리 재생이다. 마커는 0 이상 1 미만의 위상 순으로 배치하고 이벤트 규칙에 모델 ID를 target으로 둔다.
- `init DIR --template stride`로 이동과 표정이 들어간 원본 GLB 프로젝트를 만든다. `simulate DIR --ops "@DIR/route.json"`에서 `pose`의 `anim.match.candidates`와 `morphs`, `inspect`의 `at`을 확인한다. `match`의 velocity와 future는 모델 로컬 좌표다. `morph`는 노드와 타깃 인덱스를 지정하고 weight 생략으로 해제한다.
- `serve WEB --players 4 --store out/test.db`의 URL로 `run DIR --connect URL --updates 30 --profile out/agent.profile`을 실행해 Windows 네이티브 응답을 확인한다. Android와 iOS도 빌드 시 `--connect URL --shard 0`을 받는다. 에뮬레이터에서 호스트의 루프백은 `10.0.2.2`다. 검증한 서버 주소만 사용하고 프로필을 공개하지 않는다.
- `android DIR --abi x86_64 --bundle dev.example.check1 --out qa.apk --ops "@DIR/route.json" --emulator emulator-5554 --report qa.json --capture qa.png`처럼 명시적인 가상 기기와 새 패키지명을 쓴다. 실제 일련번호와 CPU를 확인한다. 온라인 시험에는 `--ops` 대신 `--connect`를 쓴다.
- 영속 서버에는 `--durability periodic`을 기본으로 쓴다. 응답 전 커밋은 `--durability wal`, 커밋마다 디스크 동기화까지 기다리려면 `--durability sync`를 쓴다. 실행 중에는 `server SESSION --checkpoint`의 `checkpoint.frames`를 확인한 뒤 별도 경로에 백업한다. `--restarts`는 샤드마다 60초 기준이며 0이면 자동 복구를 끈다.
- 이중 저장은 `serve WEB --players 16 --store out/a.db --mirror out/b.db`로 켠다. 기본값은 WAL이며 `--durability sync`는 두 파일의 디스크 동기화를 기다린다. `server SESSION --switch` 전후의 `coordinator.pid`와 `standby_pid`를 대조한다. `storage out/a.db --compare out/b.db`에서 `comparison.equal`을 검사한다. 불일치가 지속되면 양쪽을 보존한다.
- [조정 서버 인계 시험](../../../docs/standby.md)에는 새 DB 경로 두 개와 `loadtest --failover-round 5 --failover-stage between --reconnect`를 사용한다. `coordinator.resumed`와 접속자 수, `coordinator.repaired`, 양쪽 해시, `recovery.within_cm`를 확인한다. `last_ms`는 인계 처리 시간으로 클라이언트의 전체 대기 시간과 구분한다.
- 복구 시험은 `loadtest`에 `--fault-round 4 --rounds 15 --turn-every 4 --store out/new.db --durability wal --reconnect`를 추가한다. 폐기할 시험용 월드만 사용한다. `server[0].probe`의 네 비교 결과와 `resumed_sessions`, `last_recovery_ms`, `recovery.within_cm`을 확인한다. 샤드의 C++ 프로세스 복구와 서버 전체 재접속은 별개로 보고한다.
- 여러 월드를 동시에 시험할 때는 `--parallel-shards`로 샤드별 클라이언트 생성기를 분리한다. `drivers`는 부하 프로세스 수, `workers`는 서버의 전송 프로세스 수다. `acknowledgments`와 `clients × rounds`를 비교하고 `skipped_batches`, `overruns`를 함께 보고한다. 여러 월드의 연결 수를 한 월드의 수치로 해석하지 않는다.
- `loadtest WEB --clients 512 --shards 1 --rounds 40 --hz 10 --signal F released true`는 Foundry 공유 월드 검사용이다. `state_witnesses`, `ack_hz`, `p95_round_ms`와 `mean_snapshot_bytes`를 기록한다. 연결 수와 실제 플레이 성능을 구분한다. 복구 검사는 Foundry 복사본에 `patch DIR "@examples/arena.patch.json"`을 적용하고 다시 웹 빌드한 후 `--store out/new.db --reconnect`를 추가한다. `recovery.profiles`와 `recovery.within_cm`을 입력 인원과 비교하고 `storage`로 백업한다.
- Windows 광선 추적은 `{"op":"rt","enabled":true}` 또는 `patch DIR "@examples/reflections.patch.json"`으로 활성화한다. `metrics.rt`와 `rayTriangles`, `omittedTriangles`, `bvhRefits`를 기록한다. 캡처와 벤치마크에서 드라이버, 품질과 내부 해상도가 같은지 확인한다.
- `serve WEB --players 16 --shards 4 --store out/world.db --interest 60` 후 `join URL --shard 0 --profile out/local.profile --ops "@client.json"`을 사용한다. 다른 서버에 이 키를 재사용하지 않는다. `storage out/world.db --backup out/copy.db`로 사본을 만들고 동일한 게임 리비전과 샤드 수로 복구 시험을 진행한다. `loadtest`에 운영 DB를 쓰지 않는다. `browser WEB --device landscape --peers 2 --out local.png`로 실제 브라우저 복제를 확인한다.
- `android DIR --out game.apk --bundle dev.example.game --abi both`는 디버그 APK를 빌드한다. `ios DIR --out IOS --bundle dev.example.game`는 소스를 생성한다. Mac에서는 `--mode simulator` 또는 `--mode device`를 사용한다. 두 명령 모두 `--ops "@route.json"`으로 시작 검사를 내장할 수 있다. 기기에서 `haeon-report.json`을 읽어 성공과 최종 상태를 검사한다. 소스 내보내기, 바이너리 빌드, 기기 실행과 배포를 구분해 보고한다. 키·프로필·DB와 SDK 로컬 작업 파일은 소스 배포본에서 제외한다.
