# 3강. PR마다 CI 테스트 돌리기 — 실습 결과

- 강의: https://learn.modulabs.co.kr/camp/147/courses/2343/node-version/6361/steps/32176 (저장본 mhtml로 내용 확인)
- 실습 일시: 2026-12-03 16:30 ~ 16:45
- 저장소: https://github.com/SeGwonKIM/friend-agent

## 한눈에 보기

| 단계 | PR | CI(`ci` 워크플로, `test` 작업) | 처리 |
| --- | --- | --- | --- |
| CI 워크플로 붙이기 | [#10 PR마다 테스트를 돌리는 CI 추가](https://github.com/SeGwonKIM/friend-agent/pull/10) | ✅ success — 러너에서 **12 passed in 2.01s** | 머지 (`a301bdc`) → 자동 배포 성공, 리비전 `00017-6cj` |
| CI가 버그를 막는지 | [#11 약속 시각 저장 형식 단순화](https://github.com/SeGwonKIM/friend-agent/pull/11) (시간대 패치) | ❌ failure — **1 failed, 11 passed**, `17:00` | **머지하지 않고 닫음**, 브랜치 삭제 |

> 강의는 "러너에서도 11 passed"라고 하지만 우리 저장소는 1202 7강에서 테스트를 하나 더 넣어 12개입니다.

---

## 1. 왜 CI가 필요한가
2강까지는 테스트가 main 에 있어도 **누군가 `pytest` 를 실행해야만** 돕니다.
- 바쁘면 잊어버린다.
- 로컬(한국 시간)에서만 돌리면, 서버(UTC)에서 틀리는 변경도 통과한 것처럼 보인다 (2강에서 확인).

그래서 **PR이 올라올 때마다 GitHub Actions 가 정해진 환경(Ubuntu, Python 3.13, UTC)에서 테스트를 돌리게** 합니다.

## 2. CI 워크플로 — `starter/workflows/ci.yml` → `.github/workflows/ci.yml`

템플릿 파일을 **내용·액션 버전 그대로** 복사했습니다 (해시 비교로 동일 확인).

```yaml
name: ci
on:
  pull_request:        # PR이 열리거나 새 커밋이 올라오면
  workflow_call:       # 나중에 배포 워크플로가 배포 전에 이 검사를 불러 쓴다 (4강 이후)
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest           # UTC 로 도는 러너
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.13"
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: pytest -q
```

### PR #10 — CI 추가
| 항목 | 값 |
| --- | --- |
| 브랜치 / 커밋 | `add-ci` / `134c523` (파일 `.github/workflows/ci.yml` 하나) |
| CI 실행 | [47059215212](https://github.com/SeGwonKIM/friend-agent/actions/runs/47059215212) — 이 PR 안에 있는 `ci.yml` 이 **바로** 돌기 시작 |
| 단계 | checkout → setup-python → pip install → **`pytest -q` = `12 passed in 2.01s`** |
| 머지 | `a301bdc` (16:37:15 KST) → deploy [47059426655](https://github.com/SeGwonKIM/friend-agent/actions/runs/47059426655) success → `friend-agent-00017-6cj` |

이 PR을 머지해야 이후 main 에서 만든 브랜치의 PR에서도 CI가 돕니다.

## 3. CI가 버그를 막는지 확인 — PR #11 (머지하지 않음)

2강의 시간대 변경(`reminder-timezone.patch`)을 브랜치 `try/timezone-pr` 에 커밋(`161c035`)해 PR로 올렸습니다. **로컬에서 그냥 `pytest` 를 돌리면 통과하던 변경**입니다.

CI 실행 [47059786467](https://github.com/SeGwonKIM/friend-agent/actions/runs/47059786467) → `test` 작업 → **`Run pytest -q` 단계 실패**:

```text
=================================== FAILURES ===================================
____________________ test_reminder_is_saved_in_korean_time _____________________
>       assert labels and labels[-1].endswith("08:00")
E       AssertionError: assert (['12월 4일(금) 17:00', '12월 4일(금) 17:00'] and False)
FAILED tests/test_reminder_time.py::test_reminder_is_saved_in_korean_time - AssertionError: ...
1 failed, 11 passed in 2.77s
Error: Process completed with exit code 1.
```

→ 2강에서 로컬 `TZ=UTC0` 로 본 것과 **글자 하나 다르지 않은** 실패. Actions 러너가 Cloud Run 과 같은 **UTC** 로 돌기 때문입니다.

### PR 화면에서 본 것 (중요)
- Checks: **1 failing** (빨간 X)
- 머지 상자: **"병합 가능 — 필수가 아닌 일부 검사가 실패했습니다"**, 머지 버튼이 **눌리는 상태**
- 즉 지금은 상태 체크 결과를 보고 **사람이 멈추는 것에 기대고 있는 상태**. 실패한 체크가 있으면 머지 자체를 막는 설정은 5강(브랜치 보호)에서 겁니다.

### 정리
- PR #11 은 **머지하지 않고 Close** (화면에 "Closed" 표시)
- 브랜치 `try/timezone-pr` 원격·로컬 모두 삭제 → 원격에는 `main` 만 남음
- `main` 의 `app/tools.py` 에 `tzinfo=None` 줄 없음, 서비스는 `a301bdc` 그대로

## 4. 강의 명령과 다르게 한 부분
| 강의 | 이번 실습 | 이유 |
| --- | --- | --- |
| `gh pr create` | Chrome 에서 compare 화면으로 PR 생성 | `gh` CLI 미설치 |
| Merge 버튼 / `gh pr merge` | 로컬 `git merge --no-ff` 후 push (GitHub이 Merged 로 표시) | 웹 머지는 커밋 작성자에 계정 실제 이메일이 들어가서, noreply 유지 |
| `gh pr checks --watch` | [run_watch.py](../../1202/3번실습/run_watch.py) + Actions 로그 화면 | 같은 커밋에 `hello`·`ci` 두 워크플로가 돌아서, 스크립트에 **워크플로 이름 필터(4번째 인자)** 를 추가함: `python run_watch.py SeGwonKIM/friend-agent <sha7> pull_request ci` |
| `gh pr close --delete-branch` | PR 화면 "Close pull request" + `git push origin --delete` | |

## 5. 핵심 정리
| | 로컬 `pytest` (한국 시간) | CI (`ci` 워크플로, UTC 러너) |
| --- | --- | --- |
| 누가 돌리나 | 사람이 기억해서 | PR마다 GitHub 이 자동으로 |
| 시간대 | 내 PC (KST) | 서버와 같은 UTC |
| 시간대 버그 | 통과 (못 잡음) | **실패 (잡음)** |
| 실패하면 머지가 막히나 | — | **아직 아님** (5강에서 브랜치 보호로 막음) |

## 6. 현재 상태와 다음 강
- `main` = `a301bdc`, 워크플로 3개: `ci.yml`(PR 테스트), `deploy.yml`(main 머지 시 배포), `hello.yml`
- Cloud Run `friend-agent-00017-6cj` 100%
- PR: #10 Merged, #11 Closed(머지 안 함), 열린 PR 없음
- 다음: 4강 "staging과 production 나누기" — 사용자에게 내보내기 전에 먼저 써 보는 staging 환경 만들기
