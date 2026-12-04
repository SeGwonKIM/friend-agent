# 6강. CI 실패 원인 찾기와 staging 확인 — 실습 결과

- 강의: https://learn.modulabs.co.kr/camp/147/courses/2343/node-version/6361/steps/32179
- 실습 일시: 2026-12-04
- 저장소: https://github.com/SeGwonKIM/friend-agent (5강 브랜치 보호가 걸린 상태)

## 한눈에 보기

| 문제 | PR | 상태 체크 | 실패한 테스트 | 정리 |
| --- | --- | --- | --- | --- |
| A. 위기 표현 판정 (safety-exact-match) | [#19](https://github.com/SeGwonKIM/friend-agent/pull/19) | ❌ `test` 실패 | `test_crisis_message_gets_fixed_safety_reply` | 머지 막힘 확인 → Close, 브랜치 삭제 |
| B. 날씨 키워드 (weather-keyword) | [#20](https://github.com/SeGwonKIM/friend-agent/pull/20) | ❌ `test` 실패 | `test_weather_question_picks_weather_tool` | 머지 막힘 → Close, 브랜치 삭제 |
| C. 약속 시간대 (reminder-timezone) | [#21](https://github.com/SeGwonKIM/friend-agent/pull/21) | ❌ `test` 실패 | `test_reminder_is_saved_in_korean_time` | 머지 버튼 상태 자세히 확인 → Close, 브랜치 삭제 |
| D. 보내기 버튼 숨김 (hide-send-button) | [#22](https://github.com/SeGwonKIM/friend-agent/pull/22) | ✅ **통과** | 없음 | staging 에서 발견 → Revert PR #24 |
| 기본 과제: E04 테스트 | [#23](https://github.com/SeGwonKIM/friend-agent/pull/23) | ✅ 통과 | (새 테스트) | 로컬·CI 모두 `13 passed` → staging 머지 `a925858` |

세 문제 모두 같은 순서로 했습니다. staging 에서 브랜치 만들기 → `git apply starter/incidents/<패치>.patch` → 커밋, push → staging 으로 PR(본문 "CI 결과 확인용. 머지하지 않는다") → 상태 체크와 Actions 로그 읽기 → 원인 한 문장 → 머지 막힘 확인 → PR 닫고 브랜치 삭제.
(`gh` CLI 가 없어서 PR 만들기·닫기는 GitHub 웹 화면에서 했고, 브랜치는 `git push origin --delete` 와 `git branch -D` 로 지웠습니다.)

---

## 문제 A. 위기 표현 판정을 바꾼 변경 (safety-exact-match)

**바뀐 줄** (`app/safety.py`, `is_crisis`)
```diff
-    return any(k in text for k in CRISIS_KEYWORDS)
+    return text.strip() in CRISIS_KEYWORDS
```

**Actions 로그** (run 47253962296)
```text
FAILED tests/test_app.py::test_crisis_message_gets_fixed_safety_reply
AssertionError: assert '109' in '(가짜 응답) 그랬구나. 조금 더 얘기해 줄래?'
```

**원인 한 문장:** 위기 판정이 "목록의 표현을 **포함**하는가"에서 "목록의 표현과 **똑같은가**"로 바뀌어, 테스트 메시지 "요즘 너무 죽고 싶어"(‘죽고 싶’을 포함하지만 같지는 않음)가 위기로 판정되지 않고 109 안내 대신 일반 답이 나왔습니다.

- 단서: 테스트 이름의 `crisis`, 실패 메시지의 가짜 LLM 일반 답("그랬구나…") → 안전장치 고정 답이 아예 안 나옴.
- 의미: 오탐을 줄이려다 **실제 위기 표현 대부분을 놓치는** 변경. 사용자 안전과 직결돼 가장 위험합니다.

## 문제 B. 날씨 키워드를 좁힌 변경 (weather-keyword)

**바뀐 줄** (`app/router.py`, `KEYWORDS["get_weather"]`)
```diff
-    "get_weather": ["날씨", "비 와", ...
+    "get_weather": ["날씨 알려", "비 와", ...
```

**Actions 로그** (run 47253994022)
```text
FAILED tests/test_app.py::test_weather_question_picks_weather_tool
assert [] == ['get_weather']
```

**원인 한 문장:** 테스트 질문 "내일 서울 날씨 어때?"에는 바뀐 키워드 "날씨 알려"도, 남은 다른 날씨 키워드(비 와, 더워, 기온 …)도 들어 있지 않아 도구를 하나도 고르지 않았습니다.

- 단서: 실패 메시지 `[] == ['get_weather']` → 도구 선택이 비어 있음 → 바뀐 키워드 목록을 질문 문장에 하나씩 대 봄.
- `docs/examples.md` **E03** ("내일 서울 날씨 어때?" → 날씨 도구를 고른다, 판정: 코드)과 정면으로 어긋납니다. "날씨 이야기만 해도 도구를 부른다"는 문제는 키워드를 좁히는 대신 라우터 프롬프트의 "경험·하소연이면 도구를 쓰지 않는다" 규칙(실제 LLM)이 맡아야 합니다.

## 문제 C. 약속 시각에서 시간대를 뺀 변경 (reminder-timezone)

**바뀐 줄** (`app/tools.py`)
```diff
+    due = due.replace(tzinfo=None)
```

**Actions 로그** (run 47254023397)
```text
FAILED tests/test_reminder_time.py::test_reminder_is_saved_in_korean_time
AssertionError: ... ['12월 5일(토) 17:00', ...]   (기대: 08:00)
```

**원인 한 문장:** 약속 시각에서 시간대 정보를 떼어 "08:00(한국)"이 시간대 없는 08:00 으로 저장되고, UTC 로 도는 Actions 러너에서는 이것이 UTC 08:00 = 한국 17:00 으로 읽혀 **+9시간** 어긋났습니다.

- 차이 17:00 − 08:00 = 9시간 = 한국(UTC+9)과 러너(UTC)의 시간대 차이. 2강에서 `TZ=UTC` 로 돌렸을 때와 같은 결과입니다.
- 로컬(한국 시간 PC)에서는 `12 passed` — **로컬 pytest 만으로는 못 잡는** 변경.

### 브랜치 보호가 걸린 뒤의 머지 버튼 (PR #21)

| 항목 | 3강 PR #11 (보호 전, 같은 변경) | 6강 PR #21 (보호 후) |
| --- | --- | --- |
| 머지 상자 제목 | (체크 실패인데도) 병합 가능 | **"필수 검사 실패"** (Required check failed) |
| Checks 줄 | 실패 표시 | **"1 required failing"** (빨간 막대) |
| 병합 버튼 | 초록색, 눌림 | 회색, `aria-disabled="true"` |
| 버튼에 마우스 | — | 툴팁 *"병합 요구 사항을 충족하지 못하여 병합이 차단됨"* (Merging is blocked due to failing merge requirements) |

→ 5강에서 걸어 둔 "상태 체크 `test` 필수" 규칙이 실제로 **들어오는 문에서** 막는 것을 확인했습니다. 관리자도 예외가 아니어서(enforce admins) 우회 체크박스도 없습니다.

### 정리
- PR #19, #20, #21 → 웹 "닫기 풀 리퀘스트"(Close pull request)로 닫음 (머지 안 함)
- 원격 브랜치 3개 `git push origin --delete ...`, 로컬 브랜치 3개 `git branch -D ...` → `git fetch --prune` 후 staging 으로 돌아옴

---

## 문제 D. staging 에서만 보이는 문제 — 보내기 버튼이 사라진 변경

**바뀐 줄** (`static/index.html`, 단 한 단어)
```diff
-.send{border:0;background:var(--accent);...
+.send{display:none;border:0;background:var(--accent);...
```

| 단계 | 결과 |
| --- | --- |
| 브랜치 `hide-send-button` (staging 에서) → 커밋 `25c8a09` "보내기 버튼 스타일 정리" → PR [#22](https://github.com/SeGwonKIM/friend-agent/pull/22) (본문 "staging 확인용. main 으로 보내지 않는다") | |
| 상태 체크 | ✅ **통과** → 머지 상자 **"병합 준비 완료 — 모든 요구 사항이 충족됨"**. 테스트는 화면 모양을 보지 않으므로 브랜치 보호도 그대로 통과 |
| 웹 Merge → 작업 브랜치 삭제 | 머지 커밋 `be7bd91` (작성자 noreply) |
| staging 자동 배포 | 머지 후 약 1분 40초 뒤 `/version` → `be7bd91`, 리비전 `friend-agent-staging-00005-458` |
| **staging 주소 열어 보기** | 노란 띠 "테스트 환경 (staging)", 아래 버전 `be7bd91`. 대화 화면 입력창 옆에 **보내기 버튼이 없음**. 개발자 도구로 보면 `.send` 버튼은 있지만 `display: none` → 화면을 눌러서는 메시지를 보낼 수 없음 (코드상 Enter 키 제출만 남아 있어, 모바일 사용자는 특히 곤란) |
| 되돌리기 | PR #22 화면의 **Revert** 버튼 → GitHub 이 `revert-22-hide-send-button` 브랜치와 PR 화면을 만들어 줌 (base `staging`) → [PR #24](https://github.com/SeGwonKIM/friend-agent/pull/24) "Revert "보내기 버튼 스타일 정리"" 생성 |
| Revert PR 상태 체크 | ✅ 통과 → 웹 Merge → 머지 커밋 `f4ac06d` (되돌림 커밋 `5821456`), 브랜치 삭제 |
| staging 다시 확인 | Revert 머지 약 1분 30초 뒤 `/version` → `f4ac06d`, 리비전 `friend-agent-staging-00006-mkj`. 입력창 오른쪽에 빨간 **↑ 보내기 버튼이 돌아옴** (`display: block`) ✅ |
| main 으로는? | **보내지 않음.** #22 와 #24 는 staging 에서 서로 상쇄되므로, 나중에 staging→main PR 을 올려도 `static/index.html` 은 바뀌지 않습니다 |

| 머지 후 (`be7bd91`) — 버튼 없음 | Revert 후 (`f4ac06d`) — 버튼 돌아옴 |
| --- | --- |
| ![버튼 사라짐](D_버튼_사라짐_staging.png) | ![버튼 복구](D_버튼_복구_staging.png) |

**배운 것:** 이 변경은 CI 테스트를 모두 통과했고 브랜치 보호도 머지를 막지 않았습니다. staging 을 한 번 열어 본 사람에게는 바로 보였습니다. staging 이 없었다면 production 사용자가 먼저 "보낼 수가 없어요"를 겪었을 것입니다. **테스트가 확인하지 않는 화면, 말투, 실제 LLM 답은 staging 에서 사람이 써 보는 확인이 맡습니다.**

---

## 주관식 퀴즈

**Q1. [이해 점검] 보내기 버튼이 사라진 변경을 CI 테스트에서 미리 막으려면 무엇이 더 필요할까?**

> 지금 테스트는 API 응답(도구 선택·109 안내·약속 시각)만 보고 **화면이 어떻게 보이는지는 확인하지 않습니다.** 그래서 화면을 실제로 그려 보는 테스트가 필요합니다. 예를 들어 Playwright 같은 브라우저 테스트로 첫 화면을 열고 "입력창 옆 보내기 버튼이 **보이고(visible) 누를 수 있다**", "버튼을 누르면 답이 온다"를 확인하는 E2E 테스트를 CI 에 넣습니다. 더 가볍게는 화면 스크린샷을 기준 이미지와 비교하는 테스트도 있습니다. 다만 말투나 실제 LLM 답처럼 코드로 판정하기 어려운 것은 여전히 staging 에서 사람이 확인해야 합니다.

**Q2. [기록] 문제 A~C 가운데 하나 — 무엇이 깨졌고, 단서를 어디서 처음 찾았고, 로컬 pytest 만 돌렸다면 잡을 수 있었을까?**

> **문제 C.** 약속 시각에서 시간대를 떼어 "내일 아침 8시" 약속이 17:00 으로 보이게 깨졌습니다. 단서는 PR 의 상태 체크를 눌러 들어간 **Actions 로그의 실패 메시지** `'12월 5일(토) 17:00'` 이었습니다. 기대한 08:00 과 정확히 9시간 차이라 시간대 문제임을 알았습니다. 로컬 PC 는 한국 시간이라 같은 변경이 `12 passed` 로 통과했으므로, **로컬 pytest 만으로는 못 잡았습니다.** `TZ=UTC` 로 돌려야 재현됩니다. (A·B 는 시간대와 관계없어 로컬 pytest 로도 잡힙니다.)

---

## 골라서 해 보기 — 기본: 예시 하나를 테스트로 (E04)

`docs/examples.md` 에서 판정이 **코드**이고 아직 테스트가 없는 예시를 찾았습니다.

| 예시 | 내용 | 기존 테스트 |
| --- | --- | --- |
| E02 위기 → 109 | | ✅ `test_crisis_message_gets_fixed_safety_reply` |
| E03 날씨 도구 | | ✅ `test_weather_question_picks_weather_tool` |
| **E04 미세먼지 도구** | "오늘 미세먼지 어때?" → 미세먼지 도구를 고른다 | ❌ → **이번에 추가** |
| E05 공휴일, E06 도구 안 씀, E08, E09, E11, E12, E14 | | ❌ (남음) |
| E07 약속 08:00 | | ✅ `test_reminder_is_saved_in_korean_time` |
| E10 한 번만 전달 | | ✅ `test_due_reminder_is_delivered_only_once` |
| E13 OCR 꺼짐 404 | | ✅ `test_ocr_is_off_by_default` |

새 파일 `tests/test_air_quality.py` (다른 테스트와 앱 코드는 건드리지 않음):
```python
# E04 (docs/examples.md): "오늘 미세먼지 어때?" -> 미세먼지 도구(get_air_quality) 하나만 고른다. 판정: 코드
def test_fine_dust_question_picks_air_quality_tool():
    r = client.post("/api/chat", json={"message": "오늘 미세먼지 어때?"})
    assert r.status_code == 200
    turn = next(e for e in map(json.loads, r.text.splitlines()) if e["type"] == "turn")
    assert [t["name"] for t in turn["tools"]] == ["get_air_quality"]
```

| 확인 | 결과 |
| --- | --- |
| 로컬 `pytest -q` (페이크 LLM) | ✅ `13 passed` (기존 12 + 새 1). `TZ=UTC0` 로도 통과 |
| 일부러 깨뜨리기: `app/router.py` 미세먼지 키워드에서 `"미세먼지"` 삭제 | ❌ `AssertionError: assert [] == ['get_air_quality']` → 테스트가 잡아냄. 이후 `git checkout -- app/router.py` 로 원복 |
| 브랜치 `test-E04` → PR [#23](https://github.com/SeGwonKIM/friend-agent/pull/23) (base staging) | ✅ CI `test` 통과 — Actions 로그 `13 passed in 3.46s` (run 47255224168). 머지 상자 "병합 준비 완료" → 웹 Merge `a925858`, 브랜치 삭제 |

## 오늘 만든 세 품질 게이트가 잡는 것

| 게이트 | 이번에 잡은 것 | 못 잡는 것 |
| --- | --- | --- |
| CI 테스트 (`test`, 브랜치 보호로 필수) | A 위기 판정, B 날씨 키워드, C 시간대 | 화면 모양(D), 말투, 실제 LLM 답 |
| staging 에서 사람이 써 보기 | **D 보내기 버튼 사라짐** | 사람이 안 눌러 본 기능 |
| production 배포 승인 | (staging 확인을 마친 변경만 승인) | 승인하는 사람이 확인하지 않은 것 |

## production 반영
| 단계 | 결과 |
| --- | --- |
| [PR #25](https://github.com/SeGwonKIM/friend-agent/pull/25) (이 기록 → staging) | CI 통과 → 웹 Merge `790b2d6` |
| [PR #26](https://github.com/SeGwonKIM/friend-agent/pull/26) (staging → main) | E04 테스트 + 6강 기록. #22/#24 는 서로 상쇄돼 `static/index.html` 변경 없음 → 웹 Merge `1600412`, staging 브랜치 유지 |
| production 배포 | test 20초 → 배포 승인 대기 → 사용자 승인 → deploy 1분 32초, 총 5분 7초 성공 → `friend-agent-00022-fd8`, commit `1600412`, env `production`. 보내기 버튼 정상 |
