---
name: haeon-native
description: Haeon Native C++ 엔진에서 AI 에이전트가 3D 게임을 만들고, 렌더링·물리·규칙을 편집하며, CLI로 월드 스트리밍, 협동 서버, WebAssembly, 모바일 터치, 웹 배포, 패스 트레이싱과 Windows 빌드를 처리할 때 사용한다.
---

# Haeon Native

이 스킬 디렉터리에서 세 단계 위가 저장소 루트다. 해당 위치의 `.\haeon.cmd`를 PowerShell에서 호출한다. 제작용 Python은 3.11 이상이다. 소스만 받은 경우 `rebuild`로 C++와 HLSL을 컴파일한다. 기존 SDK라면 `doctor`에서 플레이어 유무를 확인한다. `test`는 CLI 통합 테스트다.

## 도구 선택

- `schema cli`는 인수와 기본값, `schema project`와 `schema ops`는 JSON Schema를 제공한다. `$defs.action`은 게임 규칙에도 쓸 수 있는 연산이다. `$defs.op`는 에이전트 자동화 연산까지 포함한다.
- 기존 프로젝트는 `validate DIR`의 revision과 `get DIR /world`, `get DIR /rules`부터 읽는다. 프리팹 결과는 `get DIR /entities/<id> --compiled`로 조회한다. 대량 인스턴스가 있는 장면은 필요한 포인터만 읽는다.
- 새 게임은 `init DIR`로 만든다. 유적 탐험은 `--template vesper`, 강체 실험은 `--template foundry`를 활용할 수 있다. 두 예제의 `route.json`은 실행 가능한 회귀 검사다.
- [장면 제작 명세](../../../docs/project.md)에서 좌표계, 콜라이더, 재질과 이벤트를 확인한다. [CLI 명세](../../../docs/control.md)에서 연산별 인수와 응답 경로를 확인한다.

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
