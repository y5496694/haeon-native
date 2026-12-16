# 월드, 웹, 협동 서버 제작

명령은 저장소 루트의 PowerShell에서 실행합니다. 입력 경로는 이미 있는 파일이나 프로젝트를 가리켜야 합니다. `init`, `build`, `web`, `html` 예제는 서로 다른 새 출력 경로를 사용합니다. 재실행할 때는 출력 경로를 바꾸세요.

## 1. 실행 환경 선택

| 작업 | 준비 |
|---|---|
| Windows 플레이와 제작 | Windows x64, 빌드된 플레이어. CLI는 Python 3.11 이상 |
| 소스에서 C++ 빌드 | MSVC, Windows SDK와 CMake 3.24 이상. `.\haeon.cmd rebuild` |
| 웹 런타임 컴파일 | Emscripten 4.0.14로 검증. 활성화한 emsdk 터미널에서 `.\haeon.cmd rebuild-web` |
| 기존 SDK로 웹 내보내기 | `bin/web/haeon.js`와 `haeon.wasm` 사용. emsdk 재설치 불필요 |
| 로컬 웹과 멀티플레이 | `python -m pip install -r requirements-server.txt`, 협동 모드는 `bin/HaeonHost.exe` 필요 |
| 브라우저 자동화 | `python -m pip install -r requirements-qa.txt` 및 시스템 Chrome. 다른 브라우저는 `browser --help` 참조 |
| 웹 플레이 | WebGL 2 및 WebAssembly, 터치 또는 키보드·마우스. 멀티플레이는 WebSocket 지원 필요 |

`doctor`에서 각 구성요소를 확인합니다. `ok`는 네이티브 실행 환경을 가리킵니다. 소스에서 웹 런타임만 빌드하려면 emsdk의 `em++`를 PATH에 두거나 환경 변수 `HAEON_EMXX`로 경로를 지정하세요. 이 경우 `web`, `html`에 네이티브 실행 파일은 필요 없습니다.

## 2. 대규모 월드

```powershell
.\haeon.cmd init .\Hills --template highlands --side 128 --density 5600 --seed 732
.\haeon.cmd cook .\Hills
.\haeon.cmd simulate .\Hills --ops "@examples/atlas.ops.json"
.\haeon.cmd run .\Hills
.\haeon.cmd build .\Hills --out .\HillsWin
.\haeon.cmd web .\Hills --out .\HillsWeb --quality low
.\haeon.cmd browser .\HillsWeb --device landscape --ops "@examples/atlas.ops.json" --out .\ridge.png
```

`world.tile`은 정사각형 한 변의 길이로 8~8192m입니다. 원점이 타일 (0, 0)의 중앙입니다. XZ 좌표에 대해 `floor(좌표 / tile + 0.5)`를 적용합니다. `world.rings`는 각 방향에 추가할 타일 수로 1~4입니다. 2이면 내부에 있는 단일 플레이어는 5×5 타일을 사용합니다. 다중 사용자는 각자의 범위를 합칩니다. `landscape`가 있는 프로젝트는 지형 높이, 장식 돌, 풀, 수목을 생성합니다. 같은 위치의 나무는 72m 거리에서 단순한 메시로 교체됩니다. 장식용 배치에는 개별 충돌체가 없습니다. 물리 경계에는 별도의 정적 충돌체를 배치하세요.

기존 프로젝트에서 `/entities/이름/paged`를 `true`로 정하면 해당 엔티티의 원점을 기준으로 분할합니다. 한 타일보다 큰 물체는 오브젝트를 나누거나 상주시켜야 합니다. 동적 강체, 이동체, 센서, 소리, 애니메이션, HUD 목표와 규칙의 직접 조작 대상은 상주시킵니다. `cells`는 기존 반경 기반 활성화 방식입니다.

`cook`은 최대 64개 타일씩 `.hpk`에 기록합니다. `index.json`에 팩 번호, 바이트 오프셋, 길이가 있습니다. 런타임에서 팩을 통째로 역직렬화하지 않습니다. 변경한 프로젝트는 새 리비전에 굽습니다. 개발 캐시는 `.haeon/pages-v3`에 남고 배포 시에는 현재 리비전만 복사합니다. PC에서는 최대 네 작업이 파일 읽기와 JSON 해석을 수행합니다. 진입 타일이 아직 없으면 물리가 진행되기 전에 기다립니다. 브라우저는 HTTP 범위 요청으로 필요한 부분을 가져오고, 범위 요청을 무시하는 서버에서는 해당 팩을 내려받아 필요한 부분을 읽습니다.

`{"op":"stream","wait":true}`는 현재 요청을 완료하고 적재 정보를 반환합니다. 네이티브에서는 `wait:false`로 대기 없이 요청을 갱신할 수 있습니다. `stream.loaded`, `read`, `evicted`, `requests`, `bodySlots`가 주요 검사 필드입니다. `loadedBytes`와 `peakBytes`는 직렬화된 타일 데이터 크기입니다. 프로세스 작업 집합과 GPU 메모리는 별도 측정 대상입니다. 전역 GLB, 이미지와 음원은 공통 에셋으로 유지합니다.

## 3. 웹과 터치

```powershell
.\haeon.cmd html examples/Vesper --quality high --out .\Vesper.html
.\haeon.cmd web examples/Vesper --out .\Web
.\haeon.cmd verify .\Web
.\haeon.cmd browser .\Web --device desktop --ops "@examples/Vesper/route.json" --out .\end.png
.\haeon.cmd browser .\Web --device phone --play --out .\phone.png
.\haeon.cmd browser .\Web --device tablet --play --out .\tablet.png
```

`html`은 최대 96MiB의 원본 파일을 한 HTML에 넣습니다. 별도 타일 팩이 필요 없는 싱글플레이에 사용하세요. `web` 출력은 폴더 전체를 HTTP로 제공합니다. `index.html`만 로컬에서 열면 모듈과 파일을 가져오지 못할 수 있습니다. 두 방식 모두 Windows 화면 전송 없이 브라우저가 직접 계산하고 그립니다.

왼쪽 원으로 이동하고 끝까지 밀면 달립니다. 오른쪽을 드래그하면 카메라가 돌아갑니다. 점프와 사용 외에 `bindings`의 키도 버튼으로 표시됩니다. 우상단 메뉴에서 싱글플레이를 저장하고 복구할 수 있습니다. 저장은 브라우저의 로컬 저장 공간과 프로젝트 리비전에 종속됩니다. 협동 방에서는 메뉴를 열어도 서버 시간이 진행됩니다.

`browser`는 로컬 웹 빌드를 임시 서버에서 실행한 뒤 종료합니다. `--intro`는 시작 화면을, `--play`는 게임 진입 후 화면을 캡처합니다. Chrome 휴대폰·태블릿 모드의 `--play`는 조이스틱에 터치 시작·이동·종료를 보내 수평 위치 변화를 검사합니다. WebKit 드라이버는 시작 버튼 탭과 프레임 진행을 확인합니다. `--ops`에 상태 검사와 리플레이를 넣을 수 있습니다. `rt`, `trace`, `capture`, `benchmark`, `quit`, `reload`는 네이티브 전용입니다.

## 4. 협동 방

```powershell
.\haeon.cmd web examples/Foundry --out .\LabWeb
$room = .\haeon.cmd serve .\LabWeb --players 4 | ConvertFrom-Json
$room.url
'[{"op":"step","buttons":["F"],"frames":90},{"op":"assert","check":{"world.state.impact":true}},{"op":"state"}]' |
  .\haeon.cmd join $room.url --ops -
.\haeon.cmd server $room.session
.\haeon.cmd server $room.session --stop
.\haeon.cmd loadtest .\LabWeb --clients 8 --rounds 100
```

기본 주소는 `127.0.0.1`이고 운영체제가 빈 포트를 선택합니다. `--players 0`은 정적 싱글플레이, 1~512는 전용 서버를 사용하는 공유 월드입니다. 신뢰하는 같은 LAN의 기기에서 함께 접속하려면 서버 PC의 실제 사설 IPv4를 선택해 `serve .\LabWeb --players 4 --bind 192.168.1.40 --port 8090`처럼 실행하고 반환된 주소를 여세요. 예시 주소를 실제 주소로 바꿔야 합니다. 방화벽과 네트워크가 연결을 허용해야 합니다. 별도의 인터넷 공개 설정은 수행하지 않습니다.

호스트의 물리 시간 간격은 1/60초이고 기본 전송 간격은 3틱입니다. `join`의 `step.frames`는 전송 간격 단위로 올림합니다. 협상된 프로토콜에 따라 변경분 압축을 사용합니다. 클라이언트는 조작 입력만 전송합니다. 서버는 각 플레이어의 위치, 시선, 속도, 체크포인트와 센서 진입 이력을 구분하고, 강체·게임 규칙·수집 상태·승리는 공유합니다. 캐릭터끼리 밀어내지는 않습니다. 새로 접속한 플레이어는 시작점 주변에서 시작합니다. 플레이어가 없는 방은 시뮬레이션을 멈추고 `--store`를 생략하면 서버 종료 시 진행 상태가 사라집니다. 샤드, 프로필과 저장소 설정은 [운영 가이드](advanced.md)를 참고하세요.

`join`은 `step`, `state`, `assert`만 사용합니다. 결과의 `self`는 해당 사용자의 위치와 입력 확인 번호를, `players`는 참가자별 상태를, `world`는 공유 상태를 담습니다. `loadtest`는 자기 컴퓨터에 임시 방을 열고 매 라운드에서 모든 참가자 입력이 확인될 때까지 기다립니다. `p95_round_ms`에는 전송, 시뮬레이션, 수신, 역직렬화 시간이 포함됩니다. 방별 로그는 `bin/rooms`에 생성됩니다.

## 5. 실시간과 오프라인 조명

```powershell
.\haeon.cmd init .\Study --template atrium
.\haeon.cmd trace .\Study --size 1280x720 --samples 64 --bounces 5 --timeout 600 --out .\still.png
.\haeon.cmd trace .\Study --panorama --size 768x384 --samples 24 --timeout 300 --out .\gallery.png
.\haeon.cmd asset .\Study gallery .\gallery.png
.\haeon.cmd patch .\Study "@examples/atrium-ibl.patch.json"
.\haeon.cmd capture .\Study --no-hud --quality high --out .\reflections.png
```

`trace`는 CPU에서 현재 카메라의 장면을 삼각형으로 펼쳐 BVH를 만든 뒤 직접광과 간접광을 추적합니다. `--focus`는 초점 거리, `--aperture`는 렌즈 반지름이며 단위는 m입니다. 0은 핀홀 카메라입니다. `--seed`로 난수열을 고정하고 `--raw`로 노이즈 제거를 끌 수 있습니다. 장면당 최대 400만 삼각형입니다. 하늘, 직접광, 거칠기, 금속성, 노멀과 ORM 텍스처, 스킨 메시와 피사계 심도를 지원합니다. 이 경로에는 실시간 셰이더의 절차적 물결, 바람, HUD, 반투명 및 굴절 효과가 없습니다.

`--panorama`는 2대1 비율의 정거리 원통형 이미지를 만듭니다. `world.environment`는 등록한 파노라마 이미지 ID이고 `world.ibl`은 강도입니다. 실시간 셰이더는 시선 방향과 표면 반사 방향으로 이미지를 읽고 거칠기에 따라 밉 레벨을 선택합니다. 출력 PNG는 톤 매핑된 8비트 이미지입니다. 광량 보정이 필요한 HDR 제작에는 추가 작업이 필요합니다.
