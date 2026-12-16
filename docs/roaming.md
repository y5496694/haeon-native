# 시뮬레이션 노드와 월드 이동

`serve`는 접속, 입력 순서, 캐릭터 소속과 저장을 관리합니다. `node`는 월드별 C++ 프로세스를 실행합니다. 월드 하나에는 플레이어가 최대 512명 들어갈 수 있습니다. 월드마다 물리와 게임 변수는 독립적입니다. 한 서버의 여러 월드에서 같은 프로젝트 리비전을 사용합니다.

## 포털로 이동하기

SDK의 루트에서 PowerShell로 실행하세요. Python 3.11 이상과 서버 의존성이 필요합니다. 소스 ZIP만 있다면 [빌드 설명](../README.md)에 따라 엔진과 웹 코어를 먼저 빌드합니다.

```powershell
python -m pip install -r requirements-server.txt
.\haeon.cmd web examples/Foundry --out .\FoundryWeb
$room = .\haeon.cmd serve .\FoundryWeb --players 16 --shards 2 --workers 2 --roaming --portals examples/portals.json --store .\out\worlds.db | ConvertFrom-Json
if (-not $room.ok) { throw $room.message }
$room.url
'[{"op":"step","frames":21,"move":[0,1]},{"op":"step","frames":6},{"op":"state"}]' | .\haeon.cmd join $room.url --shard 0 --profile .\out\a.profile --ops -
.\haeon.cmd travel $room.session --profile .\out\a.profile
```

[Foundry 포털](../examples/portals.json)은 월드 0의 시작점 앞에 지름 1.9m 구역을 둡니다. 월드 1에서는 오른쪽으로 2m 옮긴 구역에서 되돌아옵니다. 포털은 서버가 검사하는 구형 영역입니다. 입구를 시각화하려면 해당 좌표에 발광 재질을 사용한 `ring` 등의 장면 오브젝트를 추가하세요. `source`와 `to`는 0부터 시작하고 브라우저와 앱의 HUD는 1부터 표시합니다.

```json
[
  {"id":"east","source":0,"to":1,"at":[0,0,10.2],"radius":0.95,"arrival":[2,0.05,12.2]},
  {"id":"west","source":1,"to":0,"at":[2,0,10.2],"radius":0.95,"arrival":[0,0.05,12.2]}
]
```

- 새 영속 프로필의 첫 월드는 접속 시 지정합니다. 이후에는 DB에 기록된 소속이 우선합니다. 같은 캐릭터로 두 월드에 동시에 접속할 수 없습니다. 프로필 없는 일시적 접속에는 이동을 적용하지 않습니다.
- `--roaming`은 2개 이상의 월드와 새 DB 또는 이동 기능이 활성화된 DB가 필요합니다. 기존 일반 DB와 상호 변환하지 않습니다. 이동 모드에서는 응답 전에 저장하도록 주기 저장 설정을 `wal`로 전환합니다. `--durability sync`도 사용할 수 있습니다.
- 매 갱신 뒤 캐릭터 발 위치를 검사합니다. 출발점과 도착점을 같은 프레임에 연달아 통과하는 설정을 거부합니다. 빠른 캐릭터가 구역을 건너뛰면 반경이나 갱신 주기를 조정하세요. 포털이 겹치면 파일에서 먼저 일치하는 항목을 선택합니다.
- 소속이 바뀌면 캐릭터의 시선과 입력 순서를 유지합니다. 도착 지점을 지정하면 속도를 0으로 하고 지면 접촉을 다시 검사합니다. 새 위치를 부활 지점으로 사용합니다. 월드별 트리거와 상호작용 안내는 초기화합니다. 목적지가 가득 차면 캐릭터를 원래 월드에 둡니다.
- 웹은 같은 WebSocket으로 전체 상태를 다시 받습니다. Android, iOS, Windows는 다음 입력 응답에 새 월드를 받습니다. Windows에서 프로필을 지정하려면 `run examples/Foundry --connect URL --profile out/a.profile`을 사용합니다. 모바일 QA의 `--expect-zone 1`은 `android --emulator SERIAL --connect URL`과 함께 사용합니다.

## 에이전트가 소유권 바꾸기

`travel`은 로컬 조정 서버의 세션으로 요청합니다. 게임 클라이언트가 임의로 캐릭터 위치를 제출하는 기능은 제공하지 않습니다.

```powershell
.\haeon.cmd travel $room.session --list
.\haeon.cmd travel $room.session --profile .\out\a.profile --from-shard 1 --to 0 --at 0 0.05 12.2 --request back_01
.\haeon.cmd travel $room.session --profile .\out\a.profile
```

`--list`는 월드별로 연결 중인 영속 플레이어 ID를 출력합니다. `--profile` 대신 `--player ID`로 저장된 캐릭터를 조회할 수 있습니다. 접속이 끊긴 캐릭터도 ID가 있으면 이동할 수 있습니다. 조회 결과에는 마지막 저장 위치와 `online`, `ack`, `shard`가 들어 있습니다.

한 파티를 이동하려면 순서가 정해진 ID 배열을 `--party`로 전달합니다. 아래 명령은 월드 0에 있는 온라인 인원 전부를 선택하므로 테스트 서버에서 사용하세요.

```powershell
$list = .\haeon.cmd travel $room.session --list | ConvertFrom-Json
$ids = @($list.worlds[0].players)
if ($ids.Count -gt 0) {
    ConvertTo-Json -InputObject $ids -Compress | .\haeon.cmd travel $room.session --party - --from-shard 0 --to 1 --request raid_01
}
.\haeon.cmd server $room.session --checkpoint
.\haeon.cmd server $room.session --stop
.\haeon.cmd storage .\out\worlds.db --backup .\out\copy.db
```

`--at`을 생략하면 각자 현재 위치를 유지합니다. 지정하면 첫 캐릭터에 맞춰 나머지 캐릭터도 같은 변위만큼 옮깁니다. 도착 지점의 충돌이나 낭떠러지는 제작자가 확인해야 합니다. 1~512명의 고유 ID를 받습니다. 한 명이라도 원래 월드에 없거나 목적지에 접속 인원을 모두 수용할 자리가 없으면 전체를 거부합니다. 오프라인 인원의 재접속 좌석을 예약하지는 않습니다.

`--request`는 이동 요청마다 새로 지정합니다. 응답을 잃으면 같은 ID, 같은 인원 순서와 같은 좌표로 재시도하세요. 같은 요청은 `replayed:true`와 원래 결과를 반환합니다. 다른 인수와 같은 ID를 사용하면 오류가 납니다. 이동 이력은 DB와 백업에 남습니다. 현재 소속은 별도로 조회하세요. `storage.transfers`는 커밋한 요청 수이고 `server.metrics.realm.transfers`는 이번 실행에서 이동한 인원 수입니다.

## 시뮬레이션 노드를 두 개 실행하기

아래 예시는 두 노드를 같은 Windows 컴퓨터의 서로 다른 포트에서 실행합니다. 출력된 URL은 시뮬레이션 전용입니다. 게임 클라이언트는 `serve`가 출력한 URL을 사용합니다.

```powershell
$a = .\haeon.cmd node .\FoundryWeb --key .\out\a.key --slots 2 | ConvertFrom-Json
$b = .\haeon.cmd node .\FoundryWeb --key .\out\b.key --slots 2 | ConvertFrom-Json
if (-not ($a.ok -and $b.ok)) { throw "Node startup failed" }
$pool = @(@{url=$a.url;key="a.key"},@{url=$b.url;key="b.key"})
[IO.File]::WriteAllText((Join-Path $PWD 'out/nodes.json'),(ConvertTo-Json -InputObject $pool))
$room = .\haeon.cmd serve .\FoundryWeb --nodes .\out\nodes.json --shards 2 --players 32 --workers 2 --roaming --portals examples/portals.json --store .\out\pool.db | ConvertFrom-Json
$room.url
.\haeon.cmd server $room.session
```

`node`가 키 파일이 없으면 생성합니다. 목록에서 키 파일 경로는 JSON 파일이 있는 디렉터리를 기준으로 해석합니다. 각 노드는 최초 배정 시 월드 번호를 목록 길이로 나눈 나머지 순서로 선택합니다. 연결할 수 없거나 버전·리비전·키가 다르거나 빈 슬롯이 없으면 다음 후보를 시도합니다. 예비 슬롯을 확보하세요. 각 슬롯에는 월드 한 개가 필요합니다.

서로 다른 장비에서 실행할 때는 호환되는 엔진과 같은 게임 리비전을 배치하고 `node --bind PRIVATE_IP --port PORT`로 시작합니다. 조정 서버에는 해당 노드의 키 파일을 별도 비공개 경로에 배치합니다. 노드 주소, 키, 프로필, 저장 DB는 웹 루트와 공개 저장소 밖에 둡니다. 입력과 월드 데이터가 오가는 내부 HTTP 연결은 암호화되지 않습니다. 예제는 루프백 또는 신뢰하는 격리망을 전제로 합니다. 신뢰할 수 없는 네트워크에는 노출하지 마세요.

서버 상태의 `metrics.shards`에서 `node`는 현재 노드 인덱스, `node_changes`는 다른 노드로 바뀐 횟수, `unavailable`은 연결 실패 횟수입니다. 장애가 나면 조정 서버가 마지막 월드 상태, 캐릭터와 입력을 다른 노드로 보냅니다. 마지막으로 완료한 처리 뒤에 응답하지 않은 묶음을 재실행합니다. 모든 후보가 소진되고 재시작 한도까지 초과하면 서비스가 종료됩니다. [조정 서버와 저장소 복구](standby.md)는 `--mirror`로 활성화합니다.

```powershell
.\haeon.cmd server $room.session --stop
.\haeon.cmd server $a.session --stop
.\haeon.cmd server $b.session --stop
```

[부하 시험과 측정 조건](validation.md) · [CLI 전체 목록](control.md) · [데이터 흐름](architecture.md)
