# 에이두 앱스토어

해온은 [공식 CLI v1.0.0](https://github.com/y5496694/aiedue-appstore-pack/tree/v1.0.0)과 관리자별 등록 API를 사용합니다. Python 3.11 이상이 필요합니다. 프로젝트 내부 설치는 아래와 같습니다.

```powershell
python -m pip install --target .haeon/store-pack -r requirements-store.txt
.\haeon.cmd appstore list
.\haeon.cmd appstore show net.aiedue.appstore
```

## 내 앱 확인

공개 목록과 상세 조회는 로그인 없이 가능합니다. `appstore verify PACKAGE`는 APK 전체를 내려받아 크기와 SHA-256을 검사합니다. 먼저 크기를 확인하세요.

등록 작업에는 현재 PC의 나래버드 관리자 세션을 사용합니다. `appstore mine`으로 게시자와 소유 앱을 확인하세요. 세션이 없으면 사용자 터미널에서 `narae login --appstore`를 실행합니다. 나래 세션을 사용할 수 없으면 `mine`, `check`, `publish`에 `--pack-login`을 지정하여 공식 CLI의 일회성 인증을 사용하세요. 이때 대화형 터미널의 입력 또는 승인된 비밀 관리자의 환경 변수로 인증합니다. 비밀번호와 토큰을 채팅, 명령행 인자, 저장소에 기록하지 마세요.

## 검사와 등록

1. `appstore inspect game.apk`로 로컬 서명, 패키지명, 버전, 해시를 확인합니다. JDK와 Android build-tools가 필요합니다. 기본 경로를 쓰지 않으면 `--tools`로 디렉터리를 지정합니다. 디버그 빌드는 등록 대상에서 제외합니다.
2. `list`, `show PACKAGE`, `mine`으로 현재 게시자와 소유 여부를 대조합니다. 다른 관리자의 앱과 관리형 앱에는 등록을 진행하지 않습니다. 업데이트에는 같은 서명과 더 높은 버전 코드가 필요합니다.
3. 서버 검사에 동의한 경우 `appstore check game.apk --name "게임 이름" --description "변경 내용과 주의사항"`을 실행합니다. APK를 실제로 전송합니다. 크기는 최대 128 MiB입니다. 서버의 서명과 게시자, 버전, 해시, 공개 여부를 확인하세요.
4. 해당 파일의 공개 등록을 명시적으로 승인받았을 때만 같은 인자로 `appstore publish game.apk --name "게임 이름" --description "변경 내용과 주의사항" --confirm`을 한 번 실행합니다. 게시자는 서버가 결정합니다. 변경된 APK는 처음부터 검사하세요.
5. `published`와 `download.verified`를 각각 확인합니다. 요청이 중단되거나 시간 초과가 나면 다시 올리기 전에 `show PACKAGE`로 실제 상태를 조회합니다. [스토어](https://aiedue.ddns.net/appstore/)에서 아이콘, 버전, 게시자와 받기 링크를 확인하고 실기기 설치 및 실행 여부를 구분해 기록합니다.

이전 버전의 공유 카탈로그 직접 수정 명령은 종료했습니다. 기존 로컬 저장소의 스토어 자격증명은 `appstore logout`으로 정리할 수 있습니다. 나래 관리자 세션은 나래버드에서 관리합니다.
