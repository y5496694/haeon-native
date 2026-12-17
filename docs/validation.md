# 0.13.2 검증 기록

- 실제 코스의 첫 우측 코너에서 가속 550틱, 가속·오른쪽 최대 조향·드리프트 25틱, 가속 113틱 순으로 입력했습니다. 진입 속도는 149km/h입니다. 드리프트 입력이 끝나는 시점에 최초 진행 방향에서 오른쪽으로 이동한 거리는 일반 조향 1.34m, 기존 드리프트 1.87m, 새 드리프트 4.05m입니다. 실제 진행 방향 변화는 기존 13.98도에서 30.82도로 늘었습니다.
- 공개판에서 진입 전 중앙선 왼쪽 3.61m, 입력 시작 1.5초 뒤 오른쪽 5.84m, 2.3초 뒤 오른쪽 2.27m를 기록했습니다. 충돌은 없었습니다. 키보드와 Chrome의 멀티터치 에뮬레이션으로 조향과 충전을 확인했습니다.
- C++ 테스트 2개와 주행 통합 테스트 6개를 통과했습니다. 시범 주행 11,720틱, 서버 재생용 별도 3랩 주행 12,963틱과 충돌 0회를 확인했습니다. 디버그 APK는 ARM64와 x86_64로 빌드했습니다. 모바일 실기기에서 주행은 확인하지 않았습니다.

# 0.13.1 검증 기록

- 엔진 CLI 통합 테스트 44개와 C++ 물리·경로 테스트 2개를 통과했습니다.
- 나래 호라이즌 공개판에서 90km/h로 직진하다 25틱 동안 오른쪽 조향과 드리프트를 입력했습니다. 진입 때의 진행 방향을 기준으로 차량 중심이 이전에는 왼쪽으로 0.77m, 수정 후에는 오른쪽으로 1.87m 움직였습니다. 왼쪽 조향은 왼쪽으로 1.87m 움직였습니다. 수정 후 두 경우 모두 차체와 이동 방향의 각도 차이는 18.1도였습니다.
- 키보드와 Chrome 터치 에뮬레이션으로 공개판의 드리프트와 충전을 확인했습니다. 조향 전환, 해제, 부분 조향과 충돌 없는 니트로 획득·사용은 CLI로 검사했습니다. 순위 서버와 같은 WebAssembly로 별도 3랩 기록을 재생했습니다. 충돌 0회, 주행 12,963틱이었으며 운영 랭킹에는 입력하지 않았습니다.
- `node tests/test_fetch.cjs`로 동시 전송 제한, 네트워크 끊김, HTTP 404·503과 바이트 범위를 시험했습니다. Windows 배포본은 압축 해제 후 65프레임 실행했습니다.
- 앱스토어 계약 테스트 7개를 통과했습니다. 실제 서명된 APK를 모의 저장소로 전송해 크기와 SHA-256을 대조했습니다. Windows 자격 증명 관리자의 저장·조회·삭제는 임시 테스트 값으로 확인했습니다. 공개 카탈로그는 읽기 전용 사전 검사에 사용했습니다. 실서비스 관리자 로그인과 실제 게시·갱신은 검증 범위에 포함하지 않았습니다.
- Android 디버그 APK 두 ABI와 별도 임시 키로 서명한 ARM64 시험 빌드를 검사했습니다. Android 실기기 설치와 iOS 기기 빌드는 수행하지 않았습니다.

# 0.13.0 검증 기록

- CLI 통합 테스트 43개와 C++ 물리·경로 테스트 2개가 통과했습니다.

- 나래 호라이즌은 [공개 도메인](https://aiedue.ddns.net/narae-horizon/)에서 Chrome으로 접속해 기준 고스트를 선택하고 운전석까지 전환했습니다. 82km/h에서 WebGL 오류는 0이었습니다.
- 별도 자료 폴더에서 네온 슈터 로그인, 프로필, 일회용 경기 등록, 서버 재생, 중복 제출 거절과 고스트 재생을 시험했습니다. 조향과 페달을 사용한 자동화 검증 입력은 완주까지 13,115틱, 순수 경기 시간 12,964틱, 충돌 0회였습니다. 시험 기록은 운영 랭킹에 넣지 않았습니다.
- 데스크톱과 터치 화면에서 같은 상대의 경로를 확인했습니다. 시범 주행은 11,720틱이었습니다. Android는 두 ABI 디버그 APK 빌드와 서명 확인, iOS는 소스 내보내기를 수행했습니다.

# 0.12.0 검증 기록

- [MAREA](marea.md)의 수평 중심선 길이는 1,900.44m입니다. Windows C++와 Chrome WebAssembly의 시범 운전이 각각 11,871틱에 결승선을 지났습니다. 카운트다운을 제외한 11,720틱은 3분 15.333초입니다. 각 랩은 4,046틱, 3,837틱, 3,837틱입니다. 구간 통과 6회, 결승선 통과 3회, 가드레일 충돌 0회를 확인했습니다.
- Chrome에서 오프라인 HTML의 방향키, 조향, C, 복귀 페널티, 일시 정지와 재시작을 확인했습니다. 864×412 터치 가속과 412×864 화면 회전 후 WebGL 오류는 0이었습니다.
- [Android 15 x86_64 에뮬레이터의 검사 빌드](marea-android.png)는 시범 주행 480틱에서 105 km/h, 3단을 표시했습니다. 배포용 디버그 APK는 자동 입력을 포함하지 않습니다. 실물 기기, 실물 패드와 iOS 서명 빌드는 검증 대상에서 빠져 있습니다.

# 0.11.0 검증 기록

## 제작과 플레이

- Blender 4.3에서 [원본](../examples/Pulse/art/Pulse.blend)을 생성했습니다. `init --template pulse`로 복제한 프로젝트의 일곱 컬렉션을 `blender DIR`로 다시 내보내고 같은 플레이 경로를 실행해 500점을 확인했습니다. 한 컬렉션만 새 프로젝트에 가져오는 경로도 검사했습니다.
- [PULSE](pulse.png)를 Intel UHD Graphics 770에서 Direct3D 11로 캡처했습니다. 출력 1600×900, 내부 3200×1800, 2048 그림자 맵입니다. [카툰 변형](toon.png)에서 `toonOutline=true`를 확인했습니다. 두 캡처 모두 래스터화 경로입니다.
- 60Hz 시뮬레이션 444틱을 30fps로 222프레임 녹화했습니다. 231틱과 391틱에 중앙 스캔이 등록되고, 267틱에 전원 교체가 시작되며, 336틱에 장비 전환이 시작됩니다. 배포용 MP4는 1280×720 H.264와 게임 이벤트 시각에 맞춘 AAC입니다.
- Chrome 터치 에뮬레이션에서 오프라인 HTML로 Glade와 Harbor를 클리어했습니다. PULSE와 카툰 버전은 500점, WebGL 오류 0, 터치 화면의 장비 변경을 확인했습니다. 기본 버전은 60초 타임아웃까지 검사했습니다.
- Android 15 x86_64 가상 기기에서 디버그 검사용 빌드를 실행했습니다. [PULSE](pulse-android.png)는 444틱 500점, [Harbor](harbor-android.png)는 281틱에 성공했습니다. 출력은 1136×640입니다. 일반 APK는 자동 플레이를 포함하지 않습니다. ARM64·x86_64 라이브러리와 APK 서명을 검사했습니다. 실물 기기와 iOS의 Xcode 빌드는 검증하지 않았습니다.

## 미러 저장과 부하

[원자료](measurements-0.11.json)는 Windows PC 한 대에서 서버, 미러, 부하 생성기를 실행한 결과입니다. Foundry에 [경기장 패치](../examples/arena.patch.json)를 적용하고 로컬 WebSocket 연결 2,048개를 512개씩 4개 월드에 분산했습니다. 각 월드의 목표는 10Hz이고 가시 반경은 3m입니다. 첫 저장 직후 조정 프로세스를 중단했습니다. 두 실행 모두 2,048명이 복구되었고 저장 좌표와의 최대 차이는 0m이며 두 DB의 논리 해시가 일치했습니다.

| 측정 | 24라운드 | 120라운드, 8회마다 방향 변경 |
|---|---:|---:|
| 확인 응답 수 | 49,152 | 245,760 |
| 실제 월드 갱신 | 9.92–10.00Hz | 8.57–8.79Hz |
| 라운드 p95 | 349.055 ms | 662.113 ms |
| 인계 시간 | 564.112 ms | 533.315 ms |
| 플레이어 상태 스냅샷 | 115,799 | 169,558 |
| 개별 프로필 행 쓰기 | 2,048 | 2,048 |

장시간 부하와 실제 인터넷 회선에서의 성능은 별도 검증이 필요합니다. 위 120라운드는 약 55초이며 목표 틱 속도에 못 미쳤습니다. 이 측정은 동일 PC의 저장·전송 최적화 시험이며 PULSE는 1인용입니다.

```powershell
.\haeon.cmd init out/Arena --template foundry
.\haeon.cmd patch out/Arena "@examples/arena.patch.json"
.\haeon.cmd web out/Arena --out out/ArenaWeb
.\haeon.cmd loadtest out/ArenaWeb --clients 2048 --profile-format pages --shards 4 --workers 6 --hz 10 --turn-every 8 --idle-hz 5 --interest 3 --body-precision 3 --parallel-shards --rounds 120 --failover-round 60 --failover-stage between --roaming --signal F released true --store out/test-p.db --mirror out/test-s.db --reconnect
```

## 0.10.0 검증 기록

[측정 결과 JSON](measurements-0.10.json) · [복구 절차](standby.md) · [인계 시험 코드](../tests/test_standby.py)

## 각 파일에 기록하는 도중 조정 서버 종료

Windows x64 PC 한 대에서 CLI 부하 생성기와 서버를 함께 실행했습니다. [광장을 넓힌 Foundry](../examples/arena.patch.json)에서 클라이언트가 F 키로 월드 상태를 바꾸고 이동합니다. 가시 반경 3m, 목표 갱신 10Hz, 이중 WAL 저장 조건입니다. 0번 월드의 입력을 첫 파일에만 커밋한 뒤 조정 프로세스를 종료했습니다. 대기 프로세스가 다른 파일에서 누락된 기록을 복구하고 같은 WebSocket을 통해 입력 처리를 이어갔습니다.

| 측정 항목 | 512개 연결 | 1,024개 연결 | 2,048개 연결 |
|---|---:|---:|---:|
| 월드 수 × 월드당 인원 | 2 × 256 | 2 × 512 | 4 × 512 |
| 전송 프로세스 / 부하 생성기 수 | 4 / 2 | 4 / 2 | 6 / 4 |
| 입력 회차 / 강제 종료 회차 | 30 / 15 | 30 / 15 | 24 / 12 |
| 측정 구간 | 5.47초 | 8.17초 | 11.94초 |
| 확인한 입력 | 15,360 | 30,720 | 49,152 |
| 연결 인계 | 512 | 1,024 | 2,048 |
| 인계 처리 시간 | 341ms | 544ms | 855ms |
| 전체 클라이언트 응답 대기 95백분위 | 235ms | 464ms | 736ms |
| 전환 후 월드 갱신/s | 10.16, 10.17 | 10.06, 10.01 | 5.36, 5.42, 5.42, 5.42 |
| 전환 후 100ms 초과 횟수 합계 | 3 | 6 | 205 |
| 전체 재시작 뒤 1cm 이내 복구 | 512 | 1,024 | 2,048 |

모든 연결에서 상태 변경을 관측했습니다. 측정이 끝난 뒤 정지 입력 8회를 보내고 서버를 정상 종료한 다음 새 서버에서 각 프로필의 위치와 시선을 비교했습니다. 세 조건에서 모두 보고된 최대 위치 차이는 0m였고 저장소 비교 결과는 일치했습니다. 자동 인계 시험과 전체 서비스 재접속 검사는 서로 다른 단계입니다.

전체 응답 대기는 한 회차의 첫 입력부터 마지막 참가자의 응답까지입니다. 인계 처리 시간은 장애 감지 후 새 조정 프로세스에 연결 상태와 입력을 넘기는 시간입니다. 두 값 모두 플레이어 한 명의 네트워크 왕복 지연을 나타내지 않습니다. 2,048개 연결에서 전환 뒤 월드별 갱신은 10Hz 목표에 미달했고 시뮬레이션은 초당 32~33프레임 진행했습니다. 렌더링을 생략한 짧은 루프백 시험이며 장시간 실서비스, 인터넷 지연, 하드웨어 장애는 검증 범위 밖입니다.

## 두 시뮬레이션 노드에서 파티 이동과 조정 서버 교체

두 노드에서 월드를 하나씩 실행하고 512명 파티를 월드 0에서 1로 이동했습니다. 각 플레이어가 월드 1에서 입력 2번을 확인한 뒤 `--switch`로 조정 프로세스를 교체했습니다. 512명이 같은 연결에서 입력 3번을 확인했고 시선이 유지됐습니다. 원래 이동 요청을 다시 제출했을 때 이동 기록은 한 건이었습니다. CLI 호출 시작부터 목적지 첫 스냅샷까지 95백분위는 1,042ms, 이후 조정 서버 인계 처리는 855ms였습니다. 조정 서버의 통계는 재시작 시 초기화되므로 누적 이동 건수는 `storage`로 확인합니다.

## 재현 명령

새 출력 경로를 사용합니다. Windows SDK에서 서버 의존성을 설치한 뒤 실행하세요.

```powershell
.\haeon.cmd init out/Arena --template foundry
.\haeon.cmd patch out/Arena "@examples/arena.patch.json"
.\haeon.cmd web out/Arena --out out/ArenaWeb
.\haeon.cmd loadtest out/ArenaWeb --clients 512 --shards 2 --workers 4 --hz 10 --interest 3 --parallel-shards --rounds 30 --failover-round 15 --failover-stage between --roaming --signal F released true --store out/a512.db --mirror out/b512.db --reconnect
.\haeon.cmd loadtest out/ArenaWeb --clients 1024 --shards 2 --workers 4 --hz 10 --interest 3 --parallel-shards --rounds 30 --failover-round 15 --failover-stage between --roaming --signal F released true --store out/a1024.db --mirror out/b1024.db --reconnect
.\haeon.cmd loadtest out/ArenaWeb --clients 2048 --shards 4 --workers 6 --hz 10 --interest 3 --parallel-shards --rounds 24 --failover-round 12 --failover-stage between --roaming --signal F released true --store out/a2048.db --mirror out/b2048.db --reconnect
python tests/party.py out/ArenaWeb --clients 512 --workers 4 --mirror
```

# 0.9.0 검증 기록

[측정 결과 JSON](measurements-0.9.json) · [월드 이동 가이드](roaming.md) · [서버 회귀 검사](../tests/test_roaming.py)

Windows x64 한 대의 루프백 환경에서 조정 서버 한 개와 시뮬레이션 노드 두 개를 별도 프로세스로 실행했습니다. 노드는 각각 자체 WebSocket 주소를 사용합니다. 게임은 광장을 확장한 Foundry입니다. 모든 인원은 자동화한 클라이언트입니다.

## 시뮬레이션 담당 노드 교체

전송 프로세스 4개, 부하 생성기 2개, 가시 반경 3m, 목표 10Hz, WAL 커밋 후 전송 조건입니다. 두 월드에 같은 수를 배치했습니다. 15번째 회차에 0번 월드의 시뮬레이션 연결을 끊고 1번 노드로 옮겼습니다. 1번 월드는 그대로 실행됐습니다.

| 측정 | 256명 × 2개 월드 | 512명 × 2개 월드 |
|---|---:|---:|
| 30회 입력 측정 구간 | 3.39초 | 7.03초 |
| 전체 입력 확인 | 15,360건 | 30,720건 |
| 전원 응답 95백분위 | 174.216ms | 295.518ms |
| 월드별 갱신/s | 10.079, 9.985 | 9.995, 10.039 |
| 월드별 갱신 시간 초과 | 1, 0 | 5, 15 |
| 0번 월드 복구에 걸린 시간 | 68.724ms | 90.914ms |
| 재사용한 세션 수 | 256 | 512 |
| 서비스 재시작 후 1cm 이내 위치 복구 | 512/512 | 1,024/1,024 |

각 조건에서 폐기한 응답과 재처리한 프레임 번호, 플레이어 레코드, 상태 변수와 강체 값이 일치했습니다. 전송 대기열 병합과 묶음 생략은 모두 0건입니다. 복구 시간에는 장애 감지와 클라이언트 전송 시간은 포함되지 않습니다. 전체 서버의 재접속 검사는 부하 시험이 끝나고 정상 종료한 다음 수행했습니다.

## 파티 이동

[파티 시험](../tests/party.py)은 0번 월드에서 각 인원의 입력을 먼저 확인합니다. 존재하지 않는 캐릭터가 포함된 요청을 거부한 뒤 실제 명단으로 이동하고 1번 월드에서 다음 입력을 확인합니다. 같은 요청 ID로 다시 호출해 원래 결과가 나오는지 검사합니다.

| 측정 | 256명 | 512명 |
|---|---:|---:|
| 기존 소켓에서 다음 입력 확인 | 256명 | 512명 |
| 이동 직후 원래 월드의 소속 인원 | 0 | 0 |
| 목적지 첫 스냅샷 95백분위 | 974.721ms | 1,234.599ms |
| 가장 늦은 목적지 첫 스냅샷 | 976.097ms | 1,237.560ms |
| 저장된 이동 요청 | 1 | 1 |

시간은 에이전트가 CLI 프로세스 실행을 요청하는 순간부터 각 클라이언트가 처음 새 월드의 전체 스냅샷을 받을 때까지입니다. 프로세스 시작과 요청 파일 확인이 포함됩니다. 두 조건 모두 시선이 유지됐고 위치 차이는 0.000001m 미만이었습니다. 별도 회귀 검사에서는 영수증 행을 추가하는 시점에 SQLite 오류를 발생시켜 소속 변경도 함께 취소되는지 확인했습니다.

### 재현

[두 노드를 실행하는 방법](roaming.md)을 따라 아래와 같은 경기장 웹 내보내기를 노드와 조정 서버에 동일하게 사용합니다. 서버는 아래 시험이 시작될 때 노드의 슬롯을 사용할 수 있어야 합니다. `party.py`는 별도의 시험용 노드를 자동으로 생성하고 종료합니다.

```powershell
.\haeon.cmd init .\Arena --template foundry
.\haeon.cmd patch .\Arena "@examples/arena.patch.json"
.\haeon.cmd web .\Arena --out .\ArenaWeb
python tests/party.py .\ArenaWeb --clients 512 --workers 4
.\haeon.cmd loadtest .\ArenaWeb --nodes .\out\nodes.json --clients 1024 --shards 2 --parallel-shards --rounds 30 --turn-every 6 --hz 10 --workers 4 --interest 3 --durability wal --roaming --fault-round 15 --signal F released true --store .\out\bench.db --reconnect
```

### 클라이언트 검사와 한계

- Chrome의 모바일 화면에서 [포털 왕복](../tests/browser_portal.py)을 실행했습니다. WebSocket 하나로 월드 0→1→0을 이동하고 DB에 두 건을 기록했습니다. WebGL 오류는 0건이었습니다.
- Android 15 x86-64 가상 기기와 Windows 플레이어에서 시작점의 자동 포털을 거쳐 월드 1로 이동했습니다. 두 클라이언트 모두 X=2, Z=10을 확인했습니다. Android 테스트는 `--expect-zone 1`을 사용했습니다.
- CTest 2개와 Windows CLI 테스트 32개가 통과했습니다. 직접 전송과 워커 2개 구성 각각에서 네트워크 검사 14개, 월드 이동 검사 4개가 통과했습니다. 웹 코어에서 메시 부분 읽기와 애니메이션 경로도 검사했습니다.
- Android 디버그 APK 3개의 ARM64와 x86-64 라이브러리와 서명을 확인했습니다. iOS는 소스와 접속 설정을 확인했습니다. Xcode 컴파일과 iPhone·Android 실기기 검사는 진행하지 않았습니다.
- 각 동시 접속 조건은 단기 측정 한 번입니다. 별도 물리 장비, 공용 인터넷, 장기 운영, 조정 서버와 저장 장치의 이중화는 추가 검증이 필요합니다. 월드 이동은 같은 프로젝트의 독립 인스턴스 사이에서 동작합니다.

# 0.8.0 검증 기록

[명령별 측정 결과 JSON](measurements-0.8.json) · [운영 가이드](advanced.md) · [테스트 코드](../tests/test_network.py)

## 단일 월드에서 호스트 교체와 저장 모드 비교

Windows x64 한 대에서 게임 서버와 부하 생성기를 함께 실행했습니다. 넓은 바닥으로 수정한 Foundry, WebSocket 512개, 가시 반경 3m, 전송 프로세스 4개, 목표 20Hz로 각 모드를 한 번씩 시험했습니다. 40회 중 20번째 입력을 계산한 직후 C++ 호스트를 강제 종료했습니다. 모드별로 입력 확인 20,480건, 공유 상태 확인 512명, 복구된 기존 세션 512개를 기록했습니다. 모든 경우에 폐기한 응답과 재처리한 응답의 프레임, 상태 변수, 플레이어 레코드, 강체 값이 일치했습니다.

| 저장 모드 | 월드 갱신/s | 물리 틱/s | 전원 응답 p95 | 호스트 복구 | 갱신 시간 초과 |
|---|---:|---:|---:|---:|---:|
| `periodic` | 19.961 | 59.883 | 156.736 ms | 50.100 ms | 1 |
| `wal` | 19.949 | 59.848 | 164.239 ms | 50.501 ms | 23 |
| `sync` | 11.147 | 33.440 | 292.688 ms | 49.026 ms | 124 |

`wal`은 이전 시험에서 확인한 저장 지연을 줄이기 위해 별도 연결에서 WAL 페이지를 정리합니다. `sync`는 매번 디스크 동기화까지 기다려 이 장비에서 목표 20Hz에 미달했습니다. `last_recovery_ms`는 호스트의 장애를 감지한 뒤 재처리까지 걸린 시간입니다. 클라이언트 전체의 전송 지연은 포함하지 않습니다. 각 부하 시험 뒤에는 서비스를 정상 종료하고 새 서버에서 전원 재접속을 검사했습니다. 별도 회귀 검사에서는 `wal`과 `sync` 모드에 대해 네이티브 요청 응답 직후 Python 서버를 강제 종료하고 저장값을 확인했습니다. 물리 장치의 전원 차단은 시험하지 않았습니다.

## 4개 독립 월드에서 2,048개 연결

각각 512명으로 구성한 독립 월드 4개에 전송 프로세스 6개와 부하 생성 프로세스 4개를 사용했습니다. 접속 준비와 재접속을 제외하고 20회 측정에 10.65초가 걸렸습니다. 10번째 입력에서 0번 월드만 장애를 일으켰습니다. 이 월드는 기존 세션 512개를 복구했고 다른 세 월드는 재시작 없이 계속 실행됐습니다.

| 월드 | 월드 갱신/s | 물리 틱/s | 교체 횟수 | 전송 프로세스에 넘기지 못한 묶음 |
|---|---:|---:|---:|---:|
| 0 | 9.939 | 59.633 | 1 | 24 |
| 1 | 9.987 | 59.920 | 0 | 42 |
| 2 | 10.003 | 60.017 | 0 | 56 |
| 3 | 9.991 | 59.948 | 0 | 61 |

- 입력 확인 40,960건, 공유 상태 관찰 2,048명, 전체 재시작 후 재접속 2,048명입니다. 저장한 위치와 재접속 첫 응답의 최대 차이는 0m였습니다.
- 클라이언트당 평균 수신은 초당 9.367회였습니다. 전원 응답을 기다리는 회차는 초당 1.878회였고 95백분위는 731.275ms였습니다. 전송 프로세스의 대기열이 차서 중간 상태 183묶음을 생략했습니다. 이 수치는 연결별 입력 손실 건수를 뜻하지 않습니다.
- 단일 부하 프로세스를 쓴 첫 시도에서 일부 소켓이 닫혔습니다. 접속 직후부터 읽도록 고쳐도 단일 프로세스로는 2,048개의 수신을 따라가지 못했습니다. 최종 시험에서는 `--parallel-shards`로 수신 처리를 분리하고 모든 월드의 응답을 기다린 뒤 다음 입력을 보냈습니다.
- 짧은 루프백 측정입니다. 장기 운영, 실제 인터넷 지연, 다른 컴퓨터로의 장애 조치, 2,048명이 물리 상태를 공유하는 단일 월드 성능은 검증하지 않았습니다.

### 재현

```powershell
.\haeon.cmd init .\Arena --template foundry
.\haeon.cmd patch .\Arena "@examples/arena.patch.json"
.\haeon.cmd web .\Arena --out .\ArenaWeb
foreach ($mode in "periodic","wal","sync") {
    .\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --rounds 40 --hz 20 --interest 3 --workers 4 --turn-every 10 --fault-round 20 --durability $mode --signal F released true --store ".\$mode.db" --reconnect
}
.\haeon.cmd loadtest .\ArenaWeb --clients 2048 --shards 4 --rounds 20 --hz 10 --interest 3 --parallel-shards --workers 6 --turn-every 5 --fault-round 10 --signal F released true --store .\multi.db --reconnect
```

### 엔진과 기기 검사

![Android 15 에뮬레이터에서 실행한 Stride 대각선 보행](stride-blend-android.png)

- CTest 2개, Windows CLI 32개 통과. 네트워크는 직접 전송과 워커 2개 구성에서 각각 13개를 통과했습니다. 부하 도구 수정 후 각 구성에서 관련 테스트 4개를 재실행했습니다. 여기에는 새로 추가한 메모리 전용 호스트 복구도 포함됩니다.
- [Stride 블렌드 경로](../examples/Stride/blend.json)를 Windows, Chrome 태블릿 화면, Android 15 x86-64 에뮬레이터에서 실행했습니다. 36틱과 70틱의 관절 좌표를 비교했습니다. 70틱에 발 디딤은 세 번이고 마지막은 왼발입니다. WebAssembly 모듈로 같은 경로를 Node에서도 실행했습니다.
- Vesper, Stride, Atelier의 디버그 APK에서 ARM64 및 x86-64 라이브러리와 서명을 확인했습니다. 에뮬레이터 시험은 자동 조작을 포함한 별도 Stride 빌드를 사용했습니다. iOS는 로컬 자동 조작과 온라인 접속 설정을 분리하여 소스 내보내기와 구성 파일을 검사했습니다. 모바일 실기기, Xcode 빌드와 스토어 서명은 검증하지 않았습니다.

# 0.7.0 검증 기록

[실측값 JSON](measurements-0.7.json) · [운영과 재질 설정](advanced.md) · [자동 검사](../.github/workflows/ci.yml)

Windows x64 한 대에서 C++ 서버와 부하 프로그램을 실행했습니다. 같은 경기장, 반경 3m, 영속 DB, 단일 월드, 512개 WebSocket, 40회 전진 입력, 목표 20Hz 조건에서 소켓 전송을 분리한 전후를 비교했습니다.

| 조건 | 월드 갱신/s | 물리 틱/s | 전원 응답 회차/s | 전원 응답 95백분위 |
|---|---:|---:|---:|---:|
| 0.6.0 재실행 | 13.539 | 40.616 | 4.539 | 291.366 ms |
| 0.7.0 전송 프로세스 4개 | 20.007 | 60.021 | 6.650 | 183.212 ms |

두 경우 모두 512개 연결 전부가 공유 상태 변화를 받았고 프로필 512개를 재접속으로 확인했습니다. 0.7.0에서 1회 갱신에 각 클라이언트가 받은 스냅샷은 평균 9,951바이트, 평균 가시 인원은 35.59명이었습니다. 이 수치는 경기장이나 가시 반경이 바뀌면 달라집니다. 각 조건은 한 번씩 측정했습니다.

| 추가 시험 | 512개 연결, 1개 월드 | 1,024개 연결, 2개 월드 |
|---|---:|---:|
| 입력 횟수 × 연결 | 160 × 512 | 40 × 1,024 |
| 전후 이동 반전 간격 | 20회 | 10회 |
| 측정 구간 | 23.09초 | 12.19초 |
| 월드 갱신/s | 20.035 | 9.989, 9.994 |
| 물리 틱/s | 60.104 | 59.936, 59.965 |
| 입력 확인 건수 | 81,920 | 40,960 |
| 공유 상태 확인 | 512 | 512 + 512 |
| 재시작 후 1cm 이내 복구 | 512 | 1,024 |
| 전원 응답 95백분위 | 166.112 ms | 391.734 ms |

각 샤드는 별도 C++ 프로세스에서 물리와 게임 규칙을 처리합니다. 1,024개 연결 시험에서 한 사람이 볼 수 있는 월드 인원 상한은 512명입니다. 두 추가 시험 모두 `skipped_batches`와 `coalesced`가 0이었습니다. `tick_hz`와 `simulation_hz`는 최근 최대 300회 활성 갱신 간격을 사용합니다. `client_hz`는 각 소켓의 첫 입력 확인부터 마지막 확인까지의 수신 속도이며, `ack_hz`는 가장 늦은 소켓까지 응답한 초당 회차입니다. 짧은 측정 창이나 대기 중인 패킷에 따라 수신율이 목표값을 약간 넘을 수 있습니다.

첫 160회 직진 시험에서는 서버 복구 후 시선 비교가 실패했습니다. DB에서 경기장 바깥으로 이동해 y=−11.98m까지 떨어진 캐릭터를 발견했습니다. 게임은 y=−12m 아래에서 캐릭터를 재생성하고 시선을 초기화합니다. 재접속 검사는 저장 후 첫 시뮬레이션을 거친 응답을 비교합니다. 아래 왕복 시험에서도 동일한 시선과 위치 비교를 유지했습니다. 인터넷 지연, GPU 클라이언트 수백 대, 수일간 연속 운영과 장애 조치는 별도 시험이 필요합니다.

### 재현

서버용 Python 의존성을 설치하고 새로운 프로젝트와 DB 경로를 사용합니다. 공식 배포본에서 시험용 DB와 키를 제외했습니다.

```powershell
.\haeon.cmd init .\Arena --template foundry
.\haeon.cmd patch .\Arena "@examples/arena.patch.json"
.\haeon.cmd web .\Arena --out .\ArenaWeb
.\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --workers 4 --rounds 40 --hz 20 --interest 3 --signal F released true --store .\short.db --reconnect
.\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --workers 4 --rounds 160 --turn-every 20 --hz 20 --interest 3 --signal F released true --store .\walk.db --reconnect
.\haeon.cmd loadtest .\ArenaWeb --clients 1024 --shards 2 --workers 4 --rounds 40 --turn-every 10 --hz 10 --interest 3 --signal F released true --store .\pair.db --reconnect
```

### 렌더링과 플랫폼

- [Atelier](atelier.png)는 Intel UHD 770에서 `compute`, 1280×720, 256표본, 반사 2회, 필터 2회로 출력했습니다. 이 정지 이미지에서 12개 맵, 밉 레벨 합계 111개, 7,340,016바이트를 사용했습니다.
- 같은 장면을 WARP에서 320×180, 4표본, 1MiB로 제한했습니다. D3D12 컴퓨트와 DXR 모두 12개 맵을 축소해 총 96단계와 1,048,560바이트를 사용했습니다. RGB 8비트 평균 절대 차이는 0.0129, 0.0107, 0.0080이며 최대 차이는 54, 57, 59였습니다. 물리적 DXR 장치에서의 성능은 미검증입니다.
- [네이티브 Android 화면](atelier-android.png)은 Android 15 x86_64 가상 기기에 같은 리비전의 검사용 앱을 설치해 촬영했습니다. 1136×640에서 12틱 뒤 `grounded=true`를 확인했습니다. Vesper·Stride·Atelier APK의 v3 디버그 서명과 ARM64·x86_64 라이브러리를 검사했습니다. iOS는 오프라인 및 서버 접속 설정과 리소스를 확인했습니다. iOS 빌드와 실물 모바일 기기 검증이 남아 있습니다.
- Chrome에서 Foundry 2인 온라인 세션을 `browser --peers 2 --workers 2`로 열어 156틱에 인원 2명과 WebGL 오류 0건을 확인했습니다.
- CTest 2건, [CLI](../tests/test_engine.py) 30건 통과. [네트워크 테스트](../tests/test_network.py) 8건을 기본 모드와 `--workers 2`에서 각각 통과했습니다. 세 개 월드에 17명을 6·6·5명으로 분배하는 경우도 포함했습니다.

---

# 0.6.0 검증 기록

Windows x64에서 직접 실행한 [측정값 JSON](measurements-0.6.json)입니다. [빌드와 CLI](../README.md), [자동 검사](../.github/workflows/ci.yml)를 함께 제공합니다.

| 검사 | 결과 |
|---|---|
| C++ | CTest 2건 통과. 초속 360m 구와 두께 1cm 판 충돌, 충돌 후 남은 거리, 회전 상자, 모서리 비접촉, 이동 중인 구 두 개 포함 |
| [CLI](../tests/test_engine.py) | 28건 통과. 새 항목은 D3D12 두 경로, 비동기 지오메트리, 구체 연속 충돌, 명령 응답 파일 잠금 처리 |
| [네트워크](../tests/test_network.py) | 6건 통과. 갱신과 시뮬레이션 속도 관계, Windows 프로필 재접속, 이진·JSON 클라이언트 가시 범위, 샤드 저장 포함 |
| [WASM](../tests/web_geometry.mjs) | Studio에서 중복 요청 통합, 최대 동시 읽기 6건, 카메라 이동 후 페이지 교체, 발판까지의 구체 이동 거리 1.58m 확인 |
| Android | Vesper와 Stride의 ARM64·x86_64 네이티브 라이브러리와 APK v3 디버그 서명 확인. 같은 Vesper 리비전의 검사용 앱을 Android 15 x86_64 가상 기기에 설치해 1136×640에서 549틱 만에 승리. Studio에서 `geometryIO=3`으로 표시 페이지 12 → 1 → 12, 발판까지 거리 1.58m, 관절 애니메이션 Idle 확인 |
| iOS | 오프라인과 서버 연결 프로젝트 각각 소스·게임 설정·Info.plist 확인. Mac 빌드 및 기기 실행은 미검증 |

## 광선 추적

[설정 파일](../examples/path.json)로 Atrium의 삼각형 45,204개를 추적했습니다. Intel UHD Graphics 770의 D3D12 컴퓨트에서 프레임당 표본 1개, 반사 한도 2, 필터 2회, low 품질, HUD 제거, 예열 12프레임 뒤 30프레임을 측정했습니다. 42회 모두 광선을 새로 계산했습니다. 매 프레임 GPU 완료를 기다린 값입니다. 시뮬레이션, 디스플레이 출력, 64회 누적한 [정지 이미지](pathgpu.png)의 전체 처리 시간은 포함하지 않습니다.

| 해상도 | 평균 | 95백분위 | 초당 프레임 |
|---|---:|---:|---:|
| 320×180 | 13.982 ms | 14.103 ms | 71.52 |
| 640×360 | 52.162 ms | 52.255 ms | 19.17 |

이 Intel 장치에서 인라인 DXR은 지원되지 않았습니다. Microsoft Basic Render Driver에서 DXR 1.1 가속 구조를 생성하고 인라인 쿼리 셰이더를 실행했습니다. 같은 WARP 장치에서 320×180으로 4회 누적한 컴퓨트 결과와 비교했습니다. RGB 8비트 채널별 평균 절대 차이는 0.0095, 0.0067, 0.0045였으며 최대 차이는 59, 28, 19였습니다. 하드웨어 DXR의 성능은 별도 검증이 필요합니다.

Intel 장치에서 Studio의 정지한 스킨 메시를 네 번 그려 `dispatches=4`, `samples=4`를 확인했습니다. 세 번째 출력 후 애니메이션을 12틱 진행하면 네 번째 결과에서 `samples=1`이 됩니다. 카메라 방향 변경, 렌더러 끄기와 다시 켜기, D3D11에서 자동 선택 모드로 전환할 때도 이전 샘플이 남지 않았습니다.

## 메시 전송

Chrome 1024×768 태블릿 뷰포트에서 Studio의 `wave.hvg` 파일 크기는 2,060,123바이트입니다. 최초 경로에서 헤더와 12개 페이지 합계 148,195바이트를 받았습니다. 별도 세션에서 처음 위치 → z=1100 → (-6, 0, -1) 순으로 이동했습니다. 표시 페이지는 12 → 1 → 12개, 삼각형 수는 2,723 → 514 → 2,860개였고 누적 전송량은 26건에 262,539바이트입니다. 전체 파일 응답과 WebGL 오류는 모두 0건입니다. 전송량에는 게임의 다른 자산과 HTTP 헤더가 포함되지 않습니다. 오프라인 Studio 단일 HTML에서도 근거리 12개와 원거리 1개를 확인했고 WebGL 오류는 0건이었습니다.

```powershell
.\haeon.cmd web examples/Studio --out .\StudioWeb
node tests/web_geometry.mjs .\StudioWeb
.\haeon.cmd browser .\StudioWeb --device tablet --ops "@examples/Studio/route.json" --out .\tablet.png
```

## 단일 영속 월드의 512개 연결

```powershell
.\haeon.cmd init .\Arena --template foundry
.\haeon.cmd patch .\Arena "@examples/arena.patch.json"
.\haeon.cmd web .\Arena --out .\ArenaWeb
.\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --rounds 40 --hz 10 --interest 3 --signal F released true --store .\arena10.db --reconnect
.\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --rounds 40 --hz 20 --interest 3 --signal F released true --store .\arena20.db --reconnect
```

| 목표 갱신/s | 관측 갱신/s | 시뮬레이션 틱/s | 입력~큐 등록 95백분위 | 전원 응답 95백분위 | 전원 응답 회차/s |
|---:|---:|---:|---:|---:|---:|
| 10 | 9.992 | 59.952 | 39.964 ms | 220.418 ms | 5.040 |
| 20 | 13.727 | 41.180 | 29.676 ms | 266.542 ms | 4.529 |

두 번 모두 공유 상태 변화를 512개 연결 전부가 관찰했고 40회에 걸쳐 입력 확인 20,480건을 받았습니다. 서버 재시작 후 512개 프로필 모두 저장한 위치에서 1cm 이내로 복원했고 공유 상태를 재확인했습니다. 서버 측 `players`는 마지막 접속자가 종료한 뒤 0으로 기록됩니다. 서버 갱신은 접속 초기부터 활성 기록을 집계하고 전원 응답은 준비 이후 40회에 한해 측정합니다.

같은 조건의 0.5.0 재측정에서는 10Hz 설정에서 전원 응답이 초당 3.699회, 95백분위 303.876ms였습니다. 0.6.0 부하 클라이언트도 명단 전체 해석 대신 자기 입력 순번만 찾아 읽도록 변경했으므로 개선분을 전부 서버 최적화로 볼 수 없습니다. 서버와 부하 생성기를 한 PC에서 실행했고 10Hz의 평균 가시 인원은 32.39명입니다. 20Hz 목표를 유지하지 못했습니다. 인터넷 지연과 실제 512인 렌더링, 장시간 운영 및 장애 복구에 대한 검증이 남아 있습니다.

---

# 0.5.0 검증 기록

Windows x64에서 직접 빌드한 C++ 플레이어와 호스트, WebAssembly, Chrome, Android 15 가상 기기를 사용했습니다. 이 버전은 Android와 Windows의 온라인 접속, 공유 월드의 전송량, GLB 모션 검색과 표정을 중심으로 검증했습니다.

| 대상 | 관측 결과 |
|---|---|
| C++와 CLI | CTest 2개와 [CLI 통합 테스트](../tests/test_engine.py) 24개 통과. 실시간 반사, 메시 페이지 교체, 물리 충돌, 저장 복구와 새 캐릭터 경로 포함 |
| 네트워크 | [실제 서버 테스트](../tests/test_network.py) 6개 통과. 네이티브와 WebSocket 상태 공유, 잘못된 입력 및 중복 순번 거부, 백업·복구, CLI 프로필을 이용한 Windows 앱 재접속 포함 |
| 교차 플레이 | Android 에뮬레이터에서 F 터치 → 서버에 지지대 해제 → 강체 충돌. Android 보고서의 입력 순번 18에서 released, 19에서 impact 확인. Windows에서 응답 315회 뒤 3인과 두 상태를 확인. [Chrome 화면](coop-browser.png)은 같은 3인과 실험 완료를 표시했고 WebGL 오류 0 |
| 캐릭터 | Stride에서 48개 후보를 비교해 Walk → Run → Stand 선택. 마지막 Smile 가중치 1. 저장과 불러오기 후 위치·가중치 일치. Chrome 태블릿 뷰포트에서도 144틱, WebGL 오류 0 |
| Android | API 35, x86_64 가상 기기, 1136×640에서 실제 APK 설치. Stride 144틱의 앱 내부 리플레이와 일반 APK의 Run 터치 확인. Vesper 리플레이에서 549틱에 승리. 일반 앱에서 백그라운드 복귀 후 드래그로 이동하고 저장된 z가 22.400에서 20.204로 변함 |
| 웹 ZIP | PC와 휴대폰 크기에서 메뉴를 확인했습니다. Chrome의 390×844 뷰포트에서 다섯 장면의 초기 렌더링에 성공했고 Northfall은 25개 타일을 불러왔습니다. |
| 네이티브 빌드 | Vesper와 Stride의 디버그 APK에 ARM64, x86_64 바이너리와 JNI 포함. iOS는 오프라인 및 서버 접속 프로젝트의 소스·리소스와 Info.plist를 검사 |

![동일한 월드의 Android 클라이언트](coop-native.png)

### 한 월드에서 512개 연결 검증

Foundry에 샤드 1개와 로컬 SQLite 저장소를 사용했습니다. 매 라운드 모든 소켓이 이동 입력을 보내고 각 입력 순번의 확인을 기다렸습니다. 첫 라운드 한 소켓만 F를 보냈고 두 시험 모두 512개 연결이 `released=true`를 받았습니다. 동일한 패킷의 디코딩 결과는 시험 프로세스 내부에서 공유합니다. 512개 클라이언트가 그래픽을 렌더링하거나 WAN을 통해 접속하는 시험은 수행하지 않았습니다.

| 반경 | 평균 가시 인원 | 입력 확인 | 평균 응답 크기 | 전원 응답 p95 | 초당 완료 라운드 |
|---|---:|---:|---:|---:|---:|
| 제한 없음 | 512 | 20,480 | 26,456 B | 307.762 ms | 3.454 |
| 3 m | 32.47 | 20,480 | 9,941 B | 293.913 ms | 3.715 |

위 결과는 전체 클라이언트의 동기화 비용을 포함합니다. `--hz 10`은 서버에 설정한 목표 전송률입니다. 이 시험에서 전원 응답은 초당 10라운드에 도달하지 못했습니다. 장시간 운영, 다중 서버 장애 복구, 실물 휴대폰과 태블릿의 성능, Apple 플랫폼의 빌드·실행·서명과 원격 CI는 검증하지 않았습니다.

```powershell
.\haeon.cmd test
.\haeon.cmd web examples/Foundry --out .\Shared5
python tests/test_network.py .\Shared5
.\haeon.cmd loadtest .\Shared5 --clients 512 --shards 1 --rounds 40 --hz 10 --signal F released true --store .\out\all.db
.\haeon.cmd loadtest .\Shared5 --clients 512 --shards 1 --rounds 40 --hz 10 --interest 3 --signal F released true --store .\out\near.db
```

### 저장된 512개 프로필로 재접속

기본 실험장은 깊이 40m입니다. 512명을 배치할 때 시작점 또는 이동 경로가 플랫폼 밖에 있는 플레이어는 추락 후 재생성되면서 시선이 초기화될 수 있습니다. 첫 시험에서 이 경우를 발견해 [넓은 바닥과 시작점 설정](../examples/arena.patch.json)을 적용한 별도 시험을 추가했습니다. 바닥은 96×112m이며 나머지 물리와 규칙은 동일합니다.

```powershell
.\haeon.cmd init .\Arena --template foundry
.\haeon.cmd patch .\Arena "@examples/arena.patch.json"
.\haeon.cmd web .\Arena --out .\ArenaWeb
.\haeon.cmd loadtest .\ArenaWeb --clients 512 --shards 1 --rounds 40 --hz 10 --interest 3 --signal F released true --store .\out\profiles.db --reconnect
.\haeon.cmd storage .\out\profiles.db --backup .\out\profiles-copy.db
```

동시에 512명이 한 샤드에서 40라운드를 실행했습니다. 모든 연결에서 공유 이벤트를 관측했습니다. 전원 응답 p95는 292.28ms였고 초당 3.73라운드를 완료했습니다. 측정이 끝난 뒤 이동 중지를 8회 보내고 서버 프로세스를 정상 종료했습니다. 같은 DB로 서버를 다시 시작하고 한 번에 최대 32개씩 재접속했습니다. 512개 모두 이전 ID, 샤드, 월드 진행과 시선을 복구했고 첫 수신 위치가 DB와 1cm 이내로 일치했습니다. SQLite 무결성 검사와 백업에서도 512명과 월드 1개를 확인했습니다. [측정 JSON](measurements-0.5.json)에 각 조건의 명령 결과가 있습니다.

[네이티브와 브라우저 연결 방법](advanced.md)에서 설치, 프로필, 기기 검사 명령을 확인할 수 있습니다.

# 0.4.0 측정 기록

아래는 당시 버전에서 측정한 값입니다. 현재 버전의 측정과 조건이 다른 항목은 별도 기록으로 보존합니다.

Windows x64, Release, Intel UHD Graphics 770 환경에서 실행했습니다. 수치는 [고급 기능 가이드](advanced.md)의 예제와 설정에 한정됩니다.

| 자동 검사 | 결과 |
|---|---|
| 네이티브 | CTest 2개 통과. CLI 통합 테스트 23개 통과 |
| WebSocket | 실제 서버를 이용하는 네트워크 테스트 3개 통과. 입력 검증, 상태 일치, 관심 반경, 기준 프레임과 변경분, 프로필 복귀, 독립 월드 저장과 백업 복원 |
| 가상화 지오메트리 | Studio 원본 32,768개 삼각형에서 255개 노드 생성. 12페이지 제한에서 시작 2,723개, 1,100m 지점 514개 제출. 근거리 좌·우 이동 후 누적 퇴거 25회, 최대 상주 12개 |
| 애니메이션 | 상태 전환, 가산 레이어와 마스크, CUBICSPLINE, IK 해제와 저장 복구. 손목 목표 [1,2,0]에 [1,1.99999988,0] 관측. 동적 광선 구조 최초 구축 1번, 경계 갱신 1번 |
| 브라우저 | Chrome 터치 에뮬레이션에서 Vesper 이동과 549틱 엔딩, Studio 태블릿 관절과 페이지, Foundry 두 플레이어 화면에서 WebGL 오류 0 |
| 모바일 공통 C++ | Windows ANGLE OpenGL ES 3.0의 480×270 오프스크린 버퍼에서 Vesper, Studio 렌더링과 초기화, 저장 및 내장 리플레이. Vesper 승리 549틱. [테스트 소스](../tests/mobile_gles.cpp) |
| Android | Android SDK 35와 NDK r28c. ARM64·x86_64 ELF 및 JNI 진입점, assets와 DEX 포함, APK v3 디버그 서명 확인 |
| iOS | 빌드 소스, 앱 메타데이터 및 리소스 내보내기 확인. Mac의 Xcode 컴파일과 서명 미검증 |

Android와 iOS 실기기, OS별 성능·발열, 앱 스토어, 인터넷 환경, 장시간 무중단 부하 및 원격 CI 실행은 검증하지 않았습니다.

## D3D11 광선 추적

Atrium, 45,204개 광선용 삼각형, 28,937개 BVH 노드, 예산 초과 0개. 고정 카메라에서 HUD 없이 매 프레임 GPU 완료를 기다렸습니다. 게임 시뮬레이션이나 디스플레이 출력을 포함한 프레임 속도와 다릅니다.

| 설정 | 출력 / 내부 | 프레임 수 | 평균 ms | p95 ms | FPS |
|---|---|---:|---:|---:|---:|
| 기본 반사와 광선 그림자, low | 640×360 / 640×360 | 90 | 13.93 | 16.62 | 71.81 |
| 거칠기 0.2 이하 반사, high | 1280×720 / 2560×1440 | 90 | 34.44 | 34.88 | 29.04 |
| 기본 반사와 광선 그림자, high | 1280×720 / 2560×1440 | 60 | 112.46 | 113.10 | 8.89 |

```powershell
'[{"op":"rt","enabled":true}]' | .\haeon.cmd benchmark examples/Atrium --ops - --quality low --size 640x360 --frames 90 --driver hardware --no-hud
```

## 영속 샤드 부하 시험

동일 PC의 Foundry 빌드에 연결해 한 회차의 모든 클라이언트가 조작 순번을 확인할 때까지 대기했습니다. 각 샤드의 정원은 32명입니다. 압축된 변경분과 주기적 전체 상태를 전송하며 시험 프로그램은 동일한 응답 바이트를 한 번만 디코딩합니다. 응답 순번은 연결별로 확인합니다. 가장 느린 한 연결이 다음 회차의 시작을 결정하므로 p95는 모든 연결이 한 차례 응답하기까지의 95백분위입니다.

| 접속 수 | 샤드 | 설정 Hz | 회차 | 확인된 입력 | 초당 회차 | p95 ms | 평균 메시지 바이트 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 4 | 20 | 60 | 7,680 | 13.05 | 106.64 | 8,962 |
| 256 | 8 | 20 | 50 | 12,800 | 8.24 | 138.19 | 9,144 |
| 512 | 16 | 10 | 30 | 15,360 | 3.65 | 343.06 | 9,259 |

512명에서 전송 주기 20Hz로 시도한 첫 시험은 연결 종료로 실패했습니다. 전송 주기를 설정하도록 추가하고 쓰기 대기 한도를 조정한 뒤 10Hz에서 위 결과를 얻었습니다. 512명 단일 월드, 지속 10Hz 응답, 상용 서버 수용량을 의미하지 않습니다. 테스트는 짧은 로컬 부하에 한정됩니다.

```powershell
.\haeon.cmd web examples/Foundry --out .\FoundryWeb
python tests/test_network.py .\FoundryWeb
.\haeon.cmd loadtest .\FoundryWeb --clients 512 --shards 16 --rounds 30 --hz 10 --store .\out\fresh.db
```

---

# 이전 릴리스 0.3.0 검증 기록

Windows x64에서 Release로 컴파일한 네이티브 실행 파일과 Emscripten 4.0.14로 빌드한 WebAssembly 모듈을 사용했습니다. 이 기록은 아래에 명시한 테스트의 결과입니다.

| 테스트 | 관측 결과 |
|---|---|
| CTest | physics, route 2개 통과 |
| Python CLI 통합 테스트 | 17개 통과. 원격지 재진입과 메시 재사용, 독립 타일 팩, 패스 트레이싱 재현성과 환경 맵 사용을 포함 |
| Vesper | Windows와 Chrome에서 같은 `route.json`을 적용해 빛 3개 수집, 549틱에 엔딩 |
| Foundry | 실제 WebSocket 클라이언트 2개가 이동 및 F 키 입력. 충돌 후 같은 틱의 강체 47개와 양쪽 플레이어 정보가 일치. 좌표 주입 및 역순 입력 거부 확인 |
| 로컬 협동 | Chrome 데스크톱과 휴대폰 가로 화면으로 두 브라우저 세션을 연결. 두 번째 화면의 원격 아바타와 이동 확인 |
| 오프라인 | 외부 서버 없이 로컬 HTML을 직접 열어 플레이 버튼과 틱 진행 확인 |
| 배포본 | Windows Vesper, 웹 Vesper와 Northfall의 SHA-256 검사 통과 |
| 렌더링 | D3D11 하드웨어 캡처, WARP 캡처, 360도 파노라마 출력 및 재등록, 1280×720 64샘플 5바운스 오프라인 이미지 생성 |

## 월드 적재

`--side 128 --density 5600 --seed 732`, 타일 폭 128m, 적재 반경 2칸으로 확인했습니다. 변 길이 16.384km, 면적 약 268.44km², 16,384개 타일입니다. 전체 타일 데이터는 17,066,464바이트입니다. 타일에는 시드와 배치 명세가 들어가므로 이것은 모든 인스턴스를 개별 저장한 크기가 아닙니다.

전체 절차 배치 수는 93,831,168개로 지형과 장식 오브젝트를 포함하며 나무의 중복 LOD는 한 번만 셉니다. 시작 지점에서 180틱 후 Windows 1600×900 high로 렌더링한 프레임에는 2,460개 인스턴스가 제출됐으며, 패스 합계 69회 드로와 685,679개 삼각형을 기록했습니다.

`examples/atlas.ops.json`은 [시험 월드](production.md)를 4.096km 떨어진 지점으로 이동시킵니다. Windows와 Chrome 844×390에서 최초 25개 타일을 해제하고 25개를 다시 적재했습니다. 충돌체 슬롯은 25개였고 이동 후 지면 판정을 통과했습니다. 대륙 전체를 연속 주행하거나 모든 에셋을 동시에 렌더링한 시험은 수행하지 않았습니다.

## 기기와 조작

| 브라우저 및 화면 | 확인 범위 |
|---|---|
| Chrome 1440×900 | 자동 플레이와 엔딩을 포함한 전 구간 검증 |
| Chrome 390×844 | [휴대폰 세로 화면](phone.png), 터치 드래그로 캐릭터 이동 |
| Chrome 1024×768 | [태블릿 화면](tablet.png), 터치 드래그로 캐릭터 이동 |
| Chrome 844×390 | [협동](coop.png)과 스트리밍 월드 원거리 이동 |
| Playwright WebKit 1024×768 | 시작 버튼 탭, 그래픽 초기화와 틱 진행 |

모든 브라우저 검사는 Windows PC에서 실행했습니다. WebKit 검사는 iOS Safari 실기기 시험을 대신하지 않습니다. 실제 휴대폰·태블릿에서의 프레임 속도, 메모리, 발열, 배터리, 백그라운드 복귀와 오디오 재생은 추가 검증이 필요합니다.

## 네트워크 측정

로컬 Vesper 웹 빌드에 `loadtest WEB --clients 32 --rounds 120`을 실행했습니다. 각 라운드에 모든 클라이언트가 입력을 전송하고 각자 입력이 반영된 월드 스냅샷을 수신했습니다.

- 6.026초간 3,840개 입력 확인, 초당 19.913라운드
- 전체 라운드 완료 시간 95백분위 64.5ms
- 클라이언트별 스냅샷 평균 6,376바이트

이 시험은 같은 컴퓨터의 루프백 통신을 사용했습니다. 32개 클라이언트는 화면을 그리지 않는 자동화 클라이언트입니다. 인터넷 RTT, 패킷 손실, 대역폭 제한, 장시간 접속, 여러 월드를 운영하는 환경은 아직 측정하지 않았습니다.

## 재현

```powershell
.\haeon.cmd rebuild
.\haeon.cmd test
.\haeon.cmd rebuild-web
python -m pip install -r requirements-qa.txt
.\haeon.cmd web examples/Foundry --out .\FoundryWeb
python tests/test_network.py .\FoundryWeb
.\haeon.cmd web examples/Vesper --out .\VesperWeb
.\haeon.cmd loadtest .\VesperWeb --clients 32 --rounds 120
.\haeon.cmd browser .\VesperWeb --device phone --play --out .\touch.png
```

스크립트는 [제작 가이드](production.md)의 환경을 전제로 합니다. GitHub Actions 설정은 포함했으며 원격 실행은 확인하지 않았습니다.
