# 에이두 앱스토어에 Android 게임 올리기

`appstore`는 [에이두 앱스토어](https://aiedue.ddns.net/appstore/)의 Android APK 저장소와 공개 앱 목록을 사용합니다. 웹 게임과 기록 서버는 [나래 도메인 배포 가이드](narae.md)를 따르세요. 앱스토어에 올린 앱은 웹 게임과 별도로 업데이트합니다.

## 1. 관리자 계정 연결

Windows에서 터미널을 열고 다음 명령을 실행합니다. 에이두 관리자 ID와 암호를 한 번 입력하면 나래버드와 앱스토어에 각각 로그인합니다.

```powershell
.\haeon.cmd narae login --appstore
.\haeon.cmd appstore status
```

나래버드에 이미 로그인했다면 `.\haeon.cmd appstore login`을 실행하고 ID 입력에서 Enter를 누르면 현재 나래 관리자 ID를 사용합니다. 에이두 관리자 ID를 직접 입력해도 됩니다. 두 서비스의 세션이 달라 앱스토어에 처음 연결하거나 세션이 만료되면 암호가 필요합니다. 대화형 로그인은 RPC에서 실행하지 않습니다.

앱스토어는 관리자 역할과 전용 저장소 접근을 확인한 뒤 Windows 자격 증명 관리자에 세션 토큰을 보관합니다. 다음부터 같은 Windows 사용자로 실행한 CLI와 에이전트가 이 세션을 사용합니다. `.\haeon.cmd appstore logout`은 이 PC에 해온이 저장한 스토어 세션만 삭제합니다. 빌드 서버에서는 비밀 관리자로 `HAEON_AIEDUE_TOKEN` 환경 변수를 주입할 수 있습니다. 환경 변수가 로컬 세션보다 우선합니다. 명령 인자나 프로젝트, 에이전트 대화에 암호나 토큰을 넣지 마세요.

## 2. 서명된 APK 준비

JDK와 Android SDK의 `JAVA_HOME`, `ANDROID_SDK_ROOT`를 설정합니다. APK 검사에는 Build Tools 35.0.0의 aapt2와 apksigner가 필요합니다. 다른 경로라면 `--tools`로 지정합니다. 직접 빌드할 때는 [Android 제작 환경](advanced.md)도 필요합니다.

```powershell
.\haeon.cmd android examples/Marea --bundle dev.haeon.horizon --abi both --version-code 15 --version-name 1.0.0 --keystore D:\keys\game.jks --key-alias game --out game.apk
.\haeon.cmd appstore inspect game.apk
```

위 키 파일과 별칭은 예시입니다. 본인의 배포용 키를 사용하세요. 비밀 관리자로 `HAEON_KEYSTORE_PASSWORD`를 설정합니다. 키 암호가 별도라면 `HAEON_KEY_PASSWORD`도 설정합니다. 앞으로 업데이트할 때 같은 키가 필요합니다.

기본 Android 빌드는 디버그 서명을 사용합니다. 공개하려면 `--allow-debug`가 필요하며 앱 설명에 디버그 표시가 붙습니다. 테스트 키로 공개하면 나중에 배포 키로 같은 패키지를 갱신할 수 없습니다. 서명이 없는 APK는 검사에서 거부합니다.

## 3. 검사, 전송, 게시

각 명령은 독립적으로 실행할 수 있습니다. 일반적인 공개 배포는 첫 번째로 계획을 확인한 뒤 세 번째 명령으로 진행합니다.

```powershell
.\haeon.cmd appstore upload game.apk --publish --dry-run --name "나래 호라이즌"
.\haeon.cmd appstore upload game.apk
.\haeon.cmd appstore upload game.apk --publish --name "나래 호라이즌" --description "해안 순환도로 3랩 타임 어택"
```

- `--dry-run`은 서버에 쓰지 않습니다. `--publish`를 함께 주면 공개 목록을 읽어 패키지명 충돌을 검사합니다.
- `upload`만 실행하면 전용 저장소에 APK를 넣고 재다운로드해 크기와 SHA-256을 확인합니다. 공개 공유 링크를 새로 만들거나 목록을 갱신하지 않습니다.
- `--publish`는 업로드, 다운로드 링크 생성과 검증, 목록 갱신, 공개 항목 확인까지 실행합니다. 결과의 `published`가 참이면 `apk.url`로 다운로드할 수 있습니다.
- 이미 해온으로 게시한 앱은 같은 서명으로 `versionCode`를 높이고 `--publish --update`를 사용합니다. 새 버전에도 표시 이름과 설명을 지정하세요. 이전 공유 파일은 자동으로 지우지 않습니다.
- 스토어는 파일과 목록을 별도 요청으로 처리합니다. 공개 링크를 생성한 뒤 목록 갱신이 실패하면 파일이나 공유 링크가 남을 수 있습니다. 다른 게시자가 작업 중이라면 먼저 목록을 확인하세요. CLI는 쓰기 직전 목록을 다시 확인하고 서버가 ETag를 제공하면 조건부 쓰기를 요청합니다. 같은 파일의 활성 링크가 있다면 재사용합니다.

## 에이전트 검증

`schema cli`로 인자를 조회합니다. 예를 들어 RPC 입력 한 줄로 배포 계획을 검사할 수 있습니다.

```json
{"id":1,"argv":["appstore","upload","game.apk","--publish","--dry-run"]}
```

`python -B tests/test_appstore.py`는 서버에 연결하지 않고 전송과 검증을 시험합니다. 실제 서명된 파일을 테스트에 쓰려면 `HAEON_STORE_QA_APK`에 APK 경로, `HAEON_STORE_QA_TOOLS`에 Android Build Tools 폴더를 지정하세요.
