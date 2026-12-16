# 0.3.0 검증 기록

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
