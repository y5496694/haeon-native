# CLI와 런타임 프로토콜

`.\haeon.cmd`와 `python -B cli/haeon.py`는 같은 진입점입니다. 도움말 이외에는 호출마다 UTF-8 JSON 한 개를 출력합니다. 성공은 `ok:true`와 종료값 0, 실패는 `ok:false`와 종료값 2로 구분합니다. 입력 오류는 `message`, 플레이어 오류는 `errors`를 확인하세요.

## 명령 39개

[광선 추적·지오메트리·캐릭터·서버·앱 빌드](advanced.md)와 [월드·웹·협동 제작 가이드](production.md)에서 실행 순서와 플랫폼별 차이를 확인할 수 있습니다. 옵션 전체는 `schema cli`로 조회합니다.

| 명령 | 기능 |
|---|---|
| `virtualize FILE.obj --out FILE.hvg --leaf 256` | 삼각형을 계층화하고 페이지별 오프셋을 작성 |
| `storage DB [--backup COPY] [--compare SECOND]` | 저장소 검사, 논리 해시 비교와 백업 |
| `android DIR --out FILE.apk [--abi both]` | Android NDK로 네이티브 라이브러리와 APK 생성 |
| `ios DIR --out DIR [--mode project]` | 이식 가능한 소스 생성. Mac은 simulator, device, archive 선택 가능 |
| `rebuild-web` | Emscripten으로 WebAssembly 런타임 컴파일 |
| `cook DIR` | 스태틱 월드의 공간 분할, 팩 캐시 생성과 통계 |
| `html DIR --out FILE.html` | 싱글플레이 오프라인 파일 생성 |
| `web DIR --out DIR` | 브라우저 배포 폴더와 SHA-256 목록 생성 |
| `browser WEB --device phone --play --out FILE.png` | 웹 리플레이, 터치 검사, 캡처 |
| `node WEB --key PATH [--slots N]` | 조정 서버가 사용할 C++ 시뮬레이션 노드 시작 |
| `travel SESSION --list` | 월드별로 접속 중인 영속 캐릭터 ID 조회 |
| `travel SESSION --profile FILE` | 캐릭터의 저장 위치 조회. `--player ID`도 사용 가능 |
| `travel SESSION --party "@party.json" --from-shard 0 --to 1 --request move1` | 지정한 캐릭터를 함께 이동. `--at X Y Z`로 첫 인원의 도착 위치 지정 |
| `serve WEB --players 4` | HTTP 제공 및 협동 세션 생성. 0은 싱글플레이 |
| `server SESSION [--checkpoint 또는 --switch 또는 --stop]` | 상태 조회, 월드 커밋, 대기 서버로 전환 또는 종료 |
| `join URL --ops OPS` | 서버에 플레이 입력 전송 및 공유 상태 검사 |
| `loadtest WEB --clients 8 --rounds 100` | 로컬 전용 방 다중 접속 시험 |
| `trace DIR --out FILE.png` | CPU 패스 트레이싱. `--panorama`로 환경 맵 생성 |
| `rebuild [--build-dir DIR] [--host-only]` | CMake로 네이티브 플레이어와 셰이더를 빌드하고 CTest 실행 |
| `test` · `doctor` | CLI 통합 테스트 · Python과 플레이어 확인 |
| `schema cli` · `schema project` · `schema ops` | 명령·인수 목록 또는 JSON Schema 2020-12 반환 |
| `rpc` | 표준 입출력에서 JSON Lines 처리 |
| `init DIR [--template blank/vesper/foundry/atrium/highlands/studio/stride/atelier/pulse/horizon/marea/glade/harbor]` | 비어 있는 위치에 새 프로젝트 생성 |
| `get DIR [POINTER] [--compiled]` | 전체 또는 일부 값 조회 |
| `validate DIR` | 형식, 프리팹, 참조, 에셋과 리비전 검사 |
| `surface DIR ID --preset patina` | 색상·법선·ORM PNG를 생성하고 재질에 연결. `--resolution`, `--scale`, `--seed`, `--replace`, `--rev` 지원 |
| `blender DIR [ID SOURCE.blend] [--collection NAME]` | [Blender 원본 전체 또는 컬렉션 하나를 GLB로 빌드](authoring.md) |
| `asset DIR ID FILE` | 모델·이미지·PCM 음원 등록 |
| `patch DIR CHANGES` · `undo DIR` | 변경 적용 · 최신 편집 되돌리기 |
| `simulate DIR` | 고정 틱 플레이, 상태 수집, 조건 검사 |
| `run DIR` | 창에서 플레이. `--wait`는 종료까지 대기 |
| `gpu` | Windows 어댑터별 D3D12, 컴퓨트, 인라인 DXR, 소프트웨어 여부 조회 |
| `capture DIR --out FILE.png [--warmup N]` | 연산 수행 후 GPU 또는 WARP에서 PNG 생성 |
| `record DIR --out NEW_DIR --ops OPS` | 15·20·30·60 FPS로 PNG 시퀀스 생성. 기본 30 |
| `benchmark DIR --frames N` | 지정한 시점에서 예열 12프레임 후 완료 시간 측정 |
| `live DIR` · `send DIR SESSION` | 지속 세션 시작 · 연산 제출 |
| `build DIR --out NEW_DIR` · `verify BUILD_DIR` | 독립 게임 폴더 생성 · 배포 파일의 SHA-256 확인 |

`schema cli`는 모든 선택지와 기본값을 포함합니다. `schema project`의 `$defs.action`은 규칙 안에서 가능한 동작, `schema ops`의 `$defs.op`는 모든 자동화 연산입니다. `validate`는 JSON Schema로 표현되지 않는 상호 참조도 확인합니다.

### 월드 이동

`serve`와 `loadtest`에서 `--nodes FILE`로 시뮬레이션 노드 목록을 읽습니다. `--roaming`은 영속 프로필의 소속 월드를 하나로 유지합니다. `serve --portals FILE`로 이동 구역을 로드합니다. `travel` 명령의 재시도와 응답 필드는 [월드 이동 가이드](roaming.md)에 있습니다. `run --connect URL --updates N`은 응답의 `zone`에 0부터 시작하는 월드 번호를 표시합니다. 일반 서버는 −1입니다. `android --connect URL --emulator SERIAL --expect-zone N`은 해당 월드의 네이티브 응답을 기다립니다.

### 네이티브 네트워크와 앱 검사

- `run DIR --connect URL --shard 0 --profile out/player.profile --updates 30`은 Windows에서 창을 열지 않고 30회 서버 응답 후 `frame, players, updates, resumed, at, state, won`을 반환합니다. `players`는 본인을 포함한 마지막 응답의 가시 인원입니다. `--updates`를 빼면 직접 플레이할 수 있습니다. 프로필을 생략하면 임시 접속입니다.
- `android`와 `ios`는 `--connect URL --shard N`을 빌드에 넣습니다. 오프라인에서 `--ops @파일`을 넣으면 시작 시 검사용 리플레이를 실행합니다. 두 모드를 섞을 수 없습니다.
- `android`의 `--emulator emulator-5554 --report report.json --capture screen.png`는 지정한 가상 기기에서 새 디버그 패키지를 설치하고 앱의 보고서와 화면을 회수합니다. `--adb`와 `--adb-port`로 전용 도구와 서버를 선택합니다. 출력 파일과 패키지명은 새로 지정합니다.
- `loadtest WEB --clients 512 --shards 1 --rounds 40 --hz 10 --signal F released true`는 한 연결만 F를 입력합니다. 모든 연결이 상태 변화를 관찰하지 못하면 실패합니다. `--signal`의 마지막 인수는 JSON 값입니다.

`loadtest`에 `--store NEW.db --reconnect`를 지정하면 임시 비밀 키를 메모리에서 생성하고 첫 부하 시험을 마친 다음 서버를 새로 시작합니다. 키는 출력하거나 파일로 저장하지 않습니다. `recovery.profiles`와 `recovery.within_cm`은 각각 복구에 성공한 프로필 수와 첫 응답의 캐릭터 위치가 DB에서 1cm 이내인 수입니다. `recovery.max_displacement`는 최대 차이(m)입니다. 이동 중이거나 추락하는 캐릭터는 재접속 직후에도 물리가 적용됩니다. [검증용 넓은 경기장](validation.md)을 사용하면 재생성으로 인한 측정 오차를 줄일 수 있습니다.

`serve`와 `loadtest`는 `--store A --mirror B`로 [두 저장소와 로컬 대기 서버](standby.md)를 사용합니다. `server SESSION --switch`는 새 조정 프로세스로 전환합니다. `loadtest --failover-round N --failover-stage before|between|after`는 저장 전, 첫 파일만 기록한 뒤, 두 파일에 기록한 뒤의 종료를 재현합니다.

`serve`와 `loadtest`에 `--restarts 0..10`과 `--durability periodic|wal|sync`를 지정합니다. `wal`과 `sync`에는 `--store`가 필요합니다. `server SESSION --checkpoint`가 반환한 `checkpoint.frames`는 커밋이 끝난 샤드별 번호입니다. `storage DB --backup NEW.db`로 복원용 사본을 만드세요.

`loadtest --parallel-shards`는 샤드당 부하 생성 프로세스를 하나씩 사용합니다. `drivers`, `connections_by_shard`, `confirmations_by_shard`, `acknowledgments`에서 분배와 처리 건수를 확인합니다. `--workers`는 서버의 전송 프로세스 설정입니다.

`loadtest --fault-round N`은 N번째 입력에서 첫 번째 시뮬레이션 프로세스를 강제 종료합니다. `server[0].probe`의 `same_frame`, `same_roster`, `same_state`, `same_bodies`를 검사합니다. `restarts`는 누적 교체 횟수이고 `restart_limit`은 60초당 허용 횟수입니다. `commit_p95_ms`는 응답 전 저장 단계의 시간입니다. `periodic`에서는 주기 저장 시간을 포함하지 않습니다. `durable_frame`은 마지막 커밋으로 확인한 프레임입니다.

`server SESSION` 응답의 `metrics.shards`와 `loadtest`의 `server`에는 샤드별 `tick_hz`, `simulation_hz`, `overruns`, `coalesced`와 처리 단계별 `*_p95_ms`가 있습니다. 최근 최대 300회 활성 갱신을 집계합니다. `total_p95_ms`는 입력부터 전송 대기열 등록 또는 전송 프로세스에 전달하기까지의 값입니다. 각 클라이언트의 소켓 전송과 응답 대기는 `p95_round_ms`에 반영됩니다.

`--workers N`은 `serve`, `loadtest`, `browser --peers`에서 소켓 전송을 분리합니다. `loadtest`의 `client_hz`와 `slowest_hz`는 각 연결의 첫 입력 확인 이후부터 마지막 확인까지 수신율의 평균과 최솟값입니다. `ack_hz`는 모든 연결의 응답을 기다리는 초당 회차입니다. `--turn-every` 등 부하 시험 세부 조건은 [운영 가이드](advanced.md)를 참고하세요.

### JSON과 경로

`CHANGES`와 `--ops`에는 배열을 직접 쓰거나 `"@파일"`을 지정하거나 `-`로 표준 입력을 전달합니다. 상대 경로는 호출한 작업 폴더를 기준으로 합니다. `--save FILE`로 성공 시 최종 스냅샷을 쓰고 `--load FILE`로 같은 리비전의 저장을 먼저 복원합니다. `--size 1280x720`, `--quality medium`, `--driver auto`가 기본입니다. `--no-hud`는 UI를 숨깁니다. `--mute`는 창 실행의 오디오를 끕니다. 자동화 실행은 기본 무음입니다. `--timeout`의 단위는 초입니다.

```powershell
.\haeon.cmd init .\Lab --template foundry
'[{"op":"step","frames":45},{"op":"step","buttons":["F"],"frames":60},{"op":"contacts"}]' |
  .\haeon.cmd simulate .\Lab --ops - --save .\impact.json
.\haeon.cmd capture .\Lab --load .\impact.json --out .\impact.png --quality high
.\haeon.cmd record .\Lab --ops "@Lab/route.json" --out .\Frames --fps 30 --timeout 240
```

녹화는 step에서 진행한 게임 시간에 맞춰 `frame_000000.png`부터 기록합니다. 별도의 동영상 도구로 인코딩할 수 있습니다. PNG 시퀀스에는 음향이 없습니다. 장시간 녹화에는 충분한 디스크 공간과 시간 제한을 지정하세요.

### 실행 중 조작

Windows에서 응답 파일이 교체되는 순간 다른 프로세스가 파일을 잠그면 `send`는 남은 제한 시간 안에서 최대 1초간 응답 읽기만 재시도합니다. 이미 보낸 입력은 다시 제출하지 않습니다. 시간 초과 뒤에 상태를 바꾸는 명령을 재시도할 때는 `state`로 적용 여부를 먼저 확인하세요.

```powershell
$s = .\haeon.cmd live .\Lab --headless | ConvertFrom-Json
$id = $s.session
'[{"op":"step","frames":45},{"op":"state"}]' | .\haeon.cmd send .\Lab $id --ops -
'[{"op":"step","buttons":["F"],"frames":60},{"op":"capture","path":"lab.png"}]' |
  .\haeon.cmd send .\Lab $id --ops - --save .\live.json
'[{"op":"quit"}]' | .\haeon.cmd send .\Lab $id --ops -
```

`live`는 일시 정지 상태로 시작합니다. `--resume` 옵션으로 바로 진행하거나 `--headless`로 창 없이 시작할 수 있습니다. 세션은 `.haeon/sessions`에 요청과 응답 파일을 저장합니다. headless도 캡처나 벤치마크 요청이 오면 장치를 초기화합니다. 시간 초과가 발생하면 먼저 상태를 조회하세요. 이미 제출한 연산이 실행됐을 수 있습니다.

`reload`는 최신 프로젝트를 디스크에서 읽어 다시 컴파일한 후 처음부터 구성합니다. `reset`은 메모리의 장면을 초기화합니다. `patch`는 디스크의 제작 데이터에 적용되고, `send`를 통한 런타임 조작은 현재 게임 상태에 적용됩니다.

### JSON Lines

`rpc`에서는 각 줄에 요청 하나와 응답 하나가 대응합니다. `argv`는 셸 이스케이프가 필요 없는 문자열 배열입니다. 중첩 rpc, 도움말, 표준 입력 `-` 인수는 지원하지 않습니다. 한 줄이 실패해도 다음 요청을 받습니다.

```python
import json
import subprocess
import sys

p = subprocess.Popen([sys.executable, "-B", "cli/haeon.py", "rpc"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     text=True, encoding="utf-8")

def call(i, *argv):
    p.stdin.write(json.dumps({"id": i, "argv": argv}) + "\n")
    p.stdin.flush()
    result = json.loads(p.stdout.readline())
    if not result["ok"]:
        raise RuntimeError(result)
    return result

try:
    print(call(1, "validate", "examples/Vesper")["revision"])
    ops = [{"op": "step", "frames": 30}, {"op": "ray"}]
    print(call(2, "simulate", "examples/Vesper", "--ops", json.dumps(ops))["results"])
finally:
    p.stdin.close()
    p.wait()
```

## 미러링과 전송 빈도

- `--profile-format pages`는 미러 구성의 기본값입니다. 활성 프로필을 묶어 저장하고 정상 종료 시 개별 행으로 펼칩니다. `--profile-format rows`로 행 단위 저장을 선택할 수 있습니다.
- `storage DB --player ID [--shard N]`은 묶음에 있는 활성 플레이어도 조회합니다. `storage DB --backup NEW.db --expand-profiles`는 새 백업에서 프로필을 행 단위로 풉니다.
- `--body-precision 2`부터 `6`까지는 강체 전송값의 소수 자릿수를 바꿉니다. `--idle-hz 5`는 변경이 없는 동안의 송신 빈도이며 `--hz`의 양의 약수여야 합니다. 서버 물리 계산 간격은 유지됩니다.

## 게임 규칙과 자동화에서 공통인 동작 27개

형식은 `{"op":"동작", ...}`입니다. 아래 `?`는 옵션입니다.

| op | 인수와 동작 |
|---|---|
| `sequence` | `name?, time?, silent?` 컷신 재생·탐색. 이름을 생략하면 중지 |
| `actor2d` | `actor, at?, sprite?, visible?` 2D 액터 편집 |
| `tile2d` | `col, row, tile` 왼쪽 위 기준 셀 편집 |
| `set` · `add` | `key, value`로 상태 지정 또는 숫자 덧셈 |
| `enable` · `disable` | `id`로 물체와 충돌을 활성화하거나 끄기 |
| `warp` · `checkpoint` | `at, look?`으로 캐릭터 이동 · `at?`을 부활 지점으로 설정 |
| `objective` · `message` | `text`로 목표 교체 · `seconds?` 동안 메시지 표시 |
| `emit` · `after` · `cancel` | `event` 즉시 실행 · `frames` 후 예약 · 예약 취소. 같은 이름은 최신 예약 한 개를 유지 |
| `layer` | `id, clip?, root?, weight?, rate?, additive?, loop?`로 마스크 혼합과 해제 |
| `blend` | `id, input, phase?, drive?`로 `blendSpace` 안의 위치 지정. `input`은 2개 숫자, `phase`는 0~1 |
| `match` | `id, velocity, future?, drive?, fade?`로 모션 데이터베이스 검색과 루트 이동 적용 |
| `morph` | `id, node, index, weight?, fade?`로 표정 목표 가중치 지정. weight 생략 시 클립으로 복귀 |
| `ik` | `id, root, mid, tip, target, pole?, weight?`로 두 뼈 체인 조절 |
| `sound` · `clip` | `asset, db?, loop?`로 전역 음원 재생 · `id, clip, fade?, rate?, loop?`로 모델 애니메이션 변경 |
| `impulse` | `id, vector, at?`. 월드 지점 at에 충격량을 적용합니다. 생략하면 질량 중심에 작용합니다. |
| `velocity` | `id, vector, angular?`. 강체 선속도와 선택적 각속도를 지정합니다. |
| `place` | `id, at, rot?`. 강체 또는 별도 모션이 없는 비물리 물체의 자세를 바꿉니다. |
| `camera` | `id?, target?, fov?`. 물체 시점으로 바꾸고 선택적으로 다른 엔티티를 바라봅니다. id가 없으면 플레이어로 복귀합니다. |
| `navigate` | `id, to, speed`. 물리와 motion이 없는 엔티티를 경유지까지 옮기고 arrive 이벤트를 발생시킵니다. |
| `win` | 완료 상태를 설정하고 게임 진행을 정지합니다. |

## 추가 에이전트 연산

| op | 인수와 동작 |
|---|---|
| `step` | `frames?, move?, look?, jump?, sprint?, use?, buttons?`. 기본 1틱입니다. move는 [오른쪽, 전진]이고 길이는 1로 제한됩니다. buttons는 첫 틱만, 다른 입력은 전체 틱 동안 유지합니다. |
| `look` · `event` | `look:[피치,요]` 지정 · `event, target?`으로 이벤트 직접 호출 |
| `pose` | `id` 모델의 관절별 모델·월드 위치와 혼합 상태 반환 |
| `geometry` | `wait?` 기본 true. 페이지 선택, 상주 바이트, 읽기, 퇴거 통계 반환 |
| `rt` | `enabled, backend?, bounces?, accumulate?, denoise?, textureMB?`로 [광선 추적](advanced.md) 전환 |
| `state` · `inspect` | 전체 상태 · `id`로 활성 엔티티 위치, 회전, 표시와 애니메이션 조회 |
| `sweep` | `radius, origin?, direction?, distance?`로 상자·구체에 대한 구 이동 검사. 명중 시 표면 `point`, 바깥쪽 `normal`, 중심 이동 거리 `distance`를 반환 |
| `ray` · `contacts` | `origin?, direction?, distance?`에 따른 가장 가까운 충돌 · 마지막 소단계와 해당 틱의 연속 충돌 접촉점과 법선 충격량 |
| `path` | `at, to`로 A* 경유지 좌표열 반환 |
| `audit` | 에셋·메시·재질과 비활성 물체 수를 확인하고 외부 이미지를 디코딩합니다. |
| `assert` | `check`에 점으로 구분한 경로와 기댓값을 넣습니다. 실패하면 뒤 연산을 중단합니다. 앞서 적용된 런타임 동작은 유지됩니다. |
| `hud` · `pause` | `value` 불리언으로 HUD와 자동 진행 제어. 일시 정지 중에도 step은 처리됩니다. |
| `reset` · `reload` · `quit` | 초기화 · 최신 제작 데이터 반영 · 세션 종료 |
| `stream` | `wait?`로 적재 대기를 선택합니다. 타일 목록, 교체 횟수, 데이터 크기와 충돌체 슬롯을 반환합니다. |
| `trace` | `path, samples?, bounces?, focus?, aperture?, seed?, panorama?, denoise?`로 오프라인 렌더링을 제어합니다. |
| `capture` · `benchmark` | `path, warmup?`으로 현재 상태의 PNG 저장. `warmup`은 저장 전 추가 렌더링 횟수 0~4095 · `frames?` 동안 렌더링 측정 |

조회 연산은 순서대로 `results`에 추가됩니다. `snapshot`에는 frame, at, velocity, look, spawn, state, fired, hidden, bodies, travel, cells, timers, clips, won 등이 담깁니다. `events`는 최근 128개 규칙의 실행 이력입니다. `physics`에는 강체·접촉·후보 수와 소단계 수가 있고 `metrics`에는 렌더러와 장치, 패스 합산 드로 콜, 삼각형, 인스턴스 수가 들어갑니다.

숫자 단언에는 허용 오차를 지정할 수 있습니다.

```json
[{"op":"assert","check":{"grounded":true,"snapshot.at.1":{"near":0,"tolerance":0.03}}}]
```
