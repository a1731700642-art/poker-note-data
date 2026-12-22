# 포커일기 대회 일정

휴대폰 앱 **포커일기**가 읽는 대회 일정과, 그 일정을 매일 찾고 검수해서 올리는 프로그램입니다.

앱은 `events.json` 하나만 읽습니다. 이용자의 기록이나 개인정보는 이 저장소에 없습니다.

## 매일 돌아가는 차례

| 시각(한국) | 하는 일 | 결과 |
| --- | --- | --- |
| 새벽 1~4시 | **찾기** `tools/watch.py` 등록한 사이트를 읽어 우리 일정에 없는 대회, 날짜가 바뀐 대회, 사라진 대회를 찾는다 | `reports/candidates.json` |
|  | **빠짐 점검** `tools/gaps.py` 작년 이맘때 열렸는데 올해 일정이 없는 대회를 찾는다 | `reports/gaps.json` |
|  | **확인 거리 모으기** `tools/facts.py` 후보마다 장소, 참가비, 보장 상금이 적힌 토막을 모은다 | `reports/facts.json` |
|  | **연결 검수** `tools/links.py` 앱에 실린 모든 주소를 열어 본다 | `reports/links.json` |
|  | **관문** `tools/publish.py` 통과한 것만 앱으로 올린다 | `events.json` |
| 04:43 | **확인** 매일 작업이 `tools/todo.py` 의 할 일을 보고, 주최사 자료로 하나씩 확인해 `incoming/events.json` 을 고친다 | `incoming/`, `decisions.json` |
| 바로 이어서 | **관문** 처음 보는 주소를 열어 보고 검사한 뒤 올린다 | `events.json` |

새벽 찾기는 GitHub 의 예약이 빠질 때를 대비해 여러 번 걸어 두었고, 그날 한 번 돌았으면 나머지는 바로 끝납니다.

프로그램이 찾은 것은 후보일 뿐입니다. 확인을 거치지 않은 대회는 앱에 나오지 않습니다.

## 관문에서 거르는 것

- 열리지 않는 주소, "없는 페이지"라고 나오는 주소, 대회 페이지가 없어져 첫 화면으로 넘어가는 주소. 주최사의 일정 페이지나 첫 화면으로 바꾸고, 그것도 안 되면 단추를 뺍니다.
- `domains.json` 과 `series.json` 에 등록하지 않은 사이트. 해외의 실제 돈 온라인 포커·카지노 사이트는 막아 둡니다.
- 날짜가 거꾸로 되었거나 형식이 틀린 대회. 이전 내용을 그대로 둡니다.
- 일정이 갑자기 절반 아래로 줄어든 목록. 아무것도 올리지 않습니다.

## 파일

| 파일 | 내용 |
| --- | --- |
| `events.json` | 앱이 읽는 일정. 관문만 고칩니다 |
| `incoming/events.json` | 확인을 마친 일정 원본 |
| `sources.json` | 읽을 사이트. `off` 가 있으면 읽지 않습니다 |
| `series.json` | 대회 시리즈의 이름, 별칭, 공식 사이트 |
| `domains.json` | 연결해도 되는 사이트와 막는 사이트 |
| `queries.json` | 돌아가며 쓰는 검색어 |
| `decisions.json` | 후보를 어떻게 했는지. 넣지 않기로 한 것은 다시 나오지 않습니다 |
| `state/`, `reports/` | 프로그램이 쓰는 기록과 결과 |

## 손으로 할 때

```
python3 tools/todo.py                     오늘 할 일
python3 tools/decide.py skip <key> --why "온라인 대회"
python3 tools/export.py <목록 파일> 2026-12-23 "추가 3"
python3 tools/wait.py                     올린 뒤 관문 결과 보기
```

새 사이트를 살펴보려면 `explore.txt` 에 주소를 적어 올리면 `reports/explore.json` 에 결과가 나옵니다. 찾기를 다시 돌리려면 `state/run-request.txt` 를 고쳐 올립니다.

## 사이트를 읽는 규칙

- `PokerIlgiBot` 이라고 밝히고, robots.txt 를 지키며, 한 사이트에 2초에 한 번만 접속합니다.
- 로봇을 막은 사이트는 돌아가지 않고 읽지 않습니다.
- 다른 사이트의 글을 옮기지 않습니다. 대회 이름, 날짜, 장소 같은 사실과 주소만 남깁니다.

사이트 운영자가 읽기를 원하지 않으면 robots.txt 로 `PokerIlgiBot` 을 막거나 이 저장소의 Issues 에 남겨 주세요.
