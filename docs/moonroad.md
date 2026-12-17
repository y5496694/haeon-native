# 하련 · 달빛고개

[바로 플레이](https://aiedue.ddns.net/haryeon-moon/) · [맵과 전투 규칙](../samples/Moonroad/road.js) · [완주 입력](../samples/Moonroad/route.json)

![꽃등 나루 플레이 화면](moonroad.png)

하련을 오른쪽 끝의 문까지 데려가세요. 꽃등 나루, 구름 수로, 달빛 궁터에 달빛꽃이 세 송이씩 숨어 있습니다. 모두 모으면 완주 화면에 특별한 문구가 뜹니다.

| 행동 | PC | 터치 |
| --- | --- | --- |
| 이동 | ← → 또는 A D | 왼쪽 방향 버튼 |
| 점프 | Space 또는 Z | 오른쪽 위 화살표 |
| 부채 3연격 | X 또는 J 길게 | 부채 길게 |
| 대시 | C 또는 Shift | 겹화살표 |
| 일시 정지 | Esc 또는 P | 오른쪽 위 정지 버튼 |
| 소리 전환 | M | 스피커 |

점프를 짧게 누르면 낮게 뛰고, 뗐다 다시 누르면 공중에서 한 번 더 뜁니다. 민트색 발판과 적의 머리를 밟으면 높게 튑니다. 하트 아래 게이지가 차면 공중에서도 대시할 수 있습니다.

- 부채로 붉은 항아리를 깨면 체력을 회복합니다. 보라색 적이 발사하는 탄도 부채로 없앨 수 있습니다.
- 등불을 지나면 체력이 가득 찹니다. 추락하면 최근 등불이나 구역의 시작점에서 다시 시작합니다.
- 공개 게임에서는 진행할 때 주소 끝의 `#m1.` 뒤에 저장 코드가 붙습니다. 등불을 켠 후 그 주소를 북마크하거나 복사하면 다른 기기에서도 이어 할 수 있습니다. 기본 주소로 열면 처음부터 시작합니다. 브라우저가 로컬 저장소를 허용하는 환경에서는 해당 저장소를 사용합니다. 다시 열면 최근 등불에서 시작하고 구역의 적이 다시 나타납니다.
- 왕관 슬라임이 몸을 낮추면 착지 표시를 피하세요. 바닥을 타고 오는 충격파는 뛰어넘으세요. 보스를 물리친 뒤 열린 문으로 들어가면 완주입니다.

![구름 수로에서의 부채 공격](moonroad-water.png)
![달빛 궁터의 왕관 슬라임](moonroad-king.png)

## 빌드와 검증

해온 저장소 루트에서 실행합니다. 웹 런타임이 없거나 C++ 소스를 수정했다면 Emscripten 환경에서 먼저 `haeon.cmd rebuild-web`을 실행하세요. HTML에 실행 코드와 WebAssembly, 도트 그래픽과 음악을 만드는 코드가 포함됩니다. 별도 서버나 외부 파일 없이 브라우저에서 열 수 있습니다.

```powershell
.\haeon.cmd moonroad build --out out/Moonroad/index.html
.\haeon.cmd moonroad simulate --ops "@samples/Moonroad/route.json" --out out/moon-result.json
python -m unittest discover -s tests -p test_moonroad.py
```

재생에는 Node.js가 필요합니다. `--stage 1`, `--stage 2`, `--stage 3` 중 하나를 지정해 시작 구역을 선택합니다. 기본은 1입니다. 입력 파일은 60 Hz 버튼 상태의 배열입니다. 생략한 버튼은 뗀 상태로 처리합니다.

```json
[
  {"right":true,"attack":true,"frames":45},
  {"right":true,"jump":true,"frames":22},
  {"right":true,"frames":3},
  {"right":true,"jump":true,"frames":14},
  {"right":true,"dash":true,"frames":8}
]
```

`index`는 0부터 시작하는 구역 번호입니다. `at`은 구역 내 발 위치를 타일 단위로 표시합니다. `flowers`는 구역마다 하위 비트부터 세 비트씩 쓰며 모두 모으면 511입니다. `check`는 등불 번호이며 처음에는 -1입니다. `boss`는 남은 보스 체력, `cleared`는 완주 여부입니다. 게임 화면에서는 `window.haeonMoon.state()`로 같은 상태를 조회합니다.

## 수정할 곳

- `road.js`의 `maps`에 지형, 일방통행 발판, 가시, 적, 꽃과 등불 좌표가 있습니다. 지형 구간은 시작 열을 포함하고 끝 열을 제외합니다. 한 타일은 16픽셀입니다.
- 위치, 중력, 충돌, 지상 점프는 해온 C++의 2D 플랫폼 모드에서 계산합니다. `{"op":"launch2d","speed":14}`는 위쪽 속도를 지정합니다. 범위는 -40부터 40까지입니다. 공중 점프와 반동 발판이 이 명령을 사용합니다.
- `scenery.js`, `sprites.js`, `gallery.js`는 각각 배경, 캐릭터와 타일, 카메라와 화면 효과를 담당합니다. `music.js`는 Web Audio로 멜로디와 효과음을 합성합니다.
- 맵이나 이동 규칙 변경 후 완주 입력을 다시 검증하세요. 입력 파일은 워프나 보상 지급 없이 실제 조작으로 9송이를 수집하고 보스까지 격파합니다.
