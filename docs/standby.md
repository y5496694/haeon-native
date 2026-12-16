# 조정 서버 교체와 저장소 복구

[해온 네이티브](../README.md) · [시험 결과](validation.md) · [CLI](control.md) · [시뮬레이션 노드](roaming.md)

`--mirror`를 켜면 같은 호스트에서 접속 프로세스가 WebSocket을 유지합니다. 활성 조정 프로세스는 월드와 입력을 처리하고 두 SQLite 파일에 기록합니다. 대기 프로세스는 이전 조정 프로세스가 종료된 뒤 저장소를 열고 C++ 월드를 복원합니다. 접속이 유지되는 동안에도 화면이 잠시 멈출 수 있습니다.

## 접속 중 수동 전환

Windows SDK를 푼 뒤 엔진 루트에서 PowerShell로 실행합니다. 소스만 있다면 먼저 `rebuild`와 `rebuild-web`을 완료합니다. 새 웹 빌드 폴더와 테스트 DB 경로를 사용하세요.

```powershell
python -m pip install -r requirements-server.txt
.\haeon.cmd web examples/Foundry --out .\Coop
$s = .\haeon.cmd serve .\Coop --players 16 --workers 2 --shards 2 --store out/main.db --mirror out/twin.db --roaming --portals examples/portals.json | ConvertFrom-Json
$s.url
$before = .\haeon.cmd server $s.session | ConvertFrom-Json
$before.coordinator
```

위 URL로 접속해 F 키로 지지대를 해제하세요. 같은 탭을 연 상태에서 아래 명령을 실행합니다. 인계 후에도 지지대가 해제돼 있고 이동이 가능한지 확인합니다.

```powershell
$after = .\haeon.cmd server $s.session --switch | ConvertFrom-Json
$after.coordinator
$after.coordinator.pid -eq $before.coordinator.standby_pid
.\haeon.cmd server $s.session --checkpoint
.\haeon.cmd server $s.session --stop
.\haeon.cmd storage out/main.db --compare out/twin.db --backup out/snapshot.db
```

| 필드 | 읽는 법 |
|---|---|
| `active` | 활성 프로세스가 주 저장소로 사용하는 파일. `primary`는 처음 지정한 `--store`, `mirror`는 `--mirror` 경로 |
| `pid`, `standby_pid`, `previous_pid` | 현재 조정 프로세스, 다음 대기 프로세스, 직전 프로세스 |
| `reason`, `exit_code` | 최초 시작은 `startup`, 정상 교체는 `planned`, 예기치 않은 중단은 `exit`. 시험에서 강제 종료 코드는 87 |
| `switches`, `last_ms` | 전환 횟수와 마지막 인계 처리 시간. 감지 후 기존 프로세스 종료 확인부터 새 조정 프로세스 연결 및 입력 이관까지 측정 |
| `resumed` | 다시 연결한 기존 WebSocket 세션 수. HTTP 요청 제외 |
| `deduplicated` | 클라이언트에 전달할 스냅샷을 받기 전에 저장이 끝난 입력 수 |
| `replayed` | 저장된 번호보다 커서 다시 큐에 넣은 입력 수. 같은 틱의 이동·버튼 병합 규칙 적용 |
| `repaired` | 시작 또는 마지막 전환 시 두 파일 사이의 단일 커밋 차이를 복구했는지 표시 |
| `comparison.equal` | 두 파일의 논리 레코드 해시 일치 여부. 명령 성공 여부인 `ok`와 별도로 확인 |

`last_ms`에는 장애 감지까지 걸린 시간, 다음 응답 대기, 새 대기 프로세스 준비가 모두 포함되지는 않습니다. `metrics.shards`는 현재 조정 프로세스 기준입니다. 재시작하면 통계 창이 새로 시작합니다. `--restarts`는 C++ 시뮬레이션의 재시작 한도입니다. 조정 프로세스가 60초 이내에 세 차례 자동 교체된 뒤 다시 중단되면 감독 프로세스는 재시작을 중단합니다.

## 재현 가능한 강제 종료 시험

`loadtest`는 루프백에 시험용 서버를 만들고 종료합니다. 기존 DB를 받지 않습니다. 아래 시험은 회차별 입력 ACK와 공유 상태를 확인한 후 서버 전체를 재시작해 모든 영속 캐릭터를 대조합니다.

```powershell
foreach ($stage in 'before','between','after') {
    $prefix = "out/$stage-$([guid]::NewGuid().ToString('N'))"
    $r = .\haeon.cmd loadtest .\Coop --clients 32 --shards 2 --workers 2 --rounds 20 --signal F released true --store "$prefix-a.db" --mirror "$prefix-b.db" --roaming --failover-round 5 --failover-stage $stage --reconnect | ConvertFrom-Json
    if (!$r.ok -or !$r.comparison.equal -or $r.coordinator.resumed -ne 32 -or $r.acknowledgments -ne 640) { throw ($r | ConvertTo-Json -Depth 6) }
    $r.coordinator
    $r.recovery
}
python tests/test_standby.py .\Coop --workers 2
```

- `before`는 0번 월드의 해당 입력을 시뮬레이션한 뒤 저장하기 전에 종료합니다. 인계받은 조정 서버가 미확인 입력을 처리합니다.
- `between`은 해당 변경을 첫 번째 파일에만 커밋하고 종료해 두 WAL 파일 사이에 생길 수 있는 차이를 재현합니다. `coordinator.repaired`가 참이어야 합니다.
- `after`는 두 파일에 기록한 뒤 전송 직전에 종료합니다. 기본값입니다. [회귀 검사](../tests/test_standby.py)는 매번 카운터를 올리는 규칙으로 한 번의 동작이 두 번 실행되는지 확인합니다.

`--fault-round`는 별도로 C++ 호스트만 교체합니다. `--failover-round`와 동시에 지정할 수 없습니다. 운영용 `serve`에는 강제 종료 옵션이 없습니다.

## 저장 조건과 복구 판단

1. 경로 두 개는 웹 빌드 폴더 밖에 둡니다. 두 파일이 없으면 새로 만들고 하나만 있으면 SQLite 백업으로 비어 있는 경로를 채웁니다. 같은 리비전과 월드 수, 기존 `--roaming` 설정을 유지하세요.
2. 기본 이중 저장은 `wal`입니다. 같은 틱의 월드, 캐릭터와 연결별 마지막 처리 번호를 기록한 후 스냅샷을 보냅니다. 같은 시점에 대기 중인 월드들은 한 번에 커밋할 수 있습니다. 이동 기록은 캐릭터 소속 변경과 함께 저장됩니다.
3. WAL은 프로세스 중단을 대상으로 하며 시스템 전원이 끊기면 최근 커밋이 유실될 수 있습니다. 두 파일의 커밋 경계가 일치하지 않을 수 있어 마지막 변경 내용과 직전 해시를 양쪽에 기록합니다. 한쪽이 정확히 한 커밋 뒤처졌을 때만 해당 변경을 적용하고 두 파일의 논리 해시를 다시 검증합니다. 해시가 일치하지 않으면 복구 트랜잭션을 취소합니다.
4. `--durability sync`는 SQLite 롤백 저널과 FULL 동기화를 사용합니다. 매번 두 파일의 쓰기를 기다리므로 저장 장치에 따라 지연이 커집니다. `between` 시험에는 WAL이 필요합니다.
5. `storage --compare`는 메타데이터, 월드, 영속 캐릭터, 임시 연결 상태, 이동 기록, 복구 레코드를 검사합니다. 실행 중의 비교는 파일별 읽기 시점이 엇갈릴 수 있습니다. 불일치가 보이면 쓰기를 멈춘 뒤 다시 확인합니다. 정상 복구가 거부되면 두 원본을 보존하고 검증된 백업을 새 경로에 복원하세요. `storage DB --backup NEW`는 기존 파일을 덮어쓰지 않습니다.

## 적용 범위

접속 프로세스와 네트워크, 호스트 자체가 살아 있고 저장소 두 곳에 접근할 수 있어야 합니다. 컴퓨터 전체의 장애, 영구적인 디스크 손실, 네트워크 분할 또는 조정 프로세스가 종료되지 않고 멈추는 상황을 해결하지 않습니다. 다중 호스트 합의, 자동 리더 선출, 오프사이트 백업은 포함되지 않습니다. 대기 프로세스는 게임 전체를 미리 시뮬레이션하지 않습니다. 데이터가 많을수록 검사와 재로딩이 오래 걸립니다.

WebSocket마다 미확인 입력을 최대 512개까지 보관합니다. 새로 로그인할 때 연결 식별자가 바뀌어 이전 로그인에서 받은 번호로 새 입력을 무시하지 않습니다. 같은 틱에서는 마지막 이동과 시점, 합쳐진 버튼 입력이 적용됩니다. 네이티브 HTTP 요청은 접속 프로세스의 내부 재시도에서 요청 식별자를 유지합니다. 앱이 직접 다시 보낸 요청과 서버를 통째로 다시 시작한 뒤의 입력까지 전역 중복 방지를 보장하지 않습니다. 게스트는 영속 캐릭터 목록에 포함되지 않습니다.
