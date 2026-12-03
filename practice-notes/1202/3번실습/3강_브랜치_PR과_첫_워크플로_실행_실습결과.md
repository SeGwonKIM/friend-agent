# 3강. 브랜치, PR과 첫 워크플로 실행 — 실습 결과와 설명

- 과정: 모두의연구소 「AI 서비스 인 프로덕션_Agt2」
- 단원: 4. GitHub Actions로 자동 배포하기
- 원본: `3. 브랜치, PR과 첫 워크플로 실행 _ 모두의연구소.mhtml` (steps/32158, 객관식 퀴즈 2개)
- 실습일: 2026-12-03
- 실습 저장소: **https://github.com/SeGwonKIM/friend-agent** (이번 실습 중 새로 만듦, 아래 0번 참고)

> 이번 강부터는 GitHub 저장소에 **실제로 변경이 생깁니다.** PR 2개를 만들어 머지했고, 워크플로 실행이 4번 기록됐습니다.
> Cloud Run 서비스는 바뀌지 않았습니다. 리비전은 그대로 `friend-agent-00009-sxb`입니다. 아직 배포 워크플로가 없기 때문입니다.

---

## 0. 시작 전에 생긴 일: 실습 저장소를 SeGwonKIM 계정으로 옮김

| 문제 | 처리 |
|---|---|
| `git push`가 **403**으로 거절됨. 이 컴퓨터의 Git에는 `SeGwonKIM`이 로그인돼 있는데, 저장소 주인은 `MyfatherHub` | 사용자 결정에 따라 **SeGwonKIM 계정에 새 공개 저장소 `friend-agent`** 를 만듦 (README·.gitignore·라이선스 없이 빈 저장소) |
| 새 저장소가 비어 있음 | 내 컴퓨터의 `main`(기존 `Initial commit` 기록 포함)을 그대로 푸시 |
| 원격 이름 | `origin` → `SeGwonKIM/friend-agent`, 기존 주소는 `myfather`로 이름만 바꿔 보관, `template`은 그대로 |
| 커밋 작성자가 설정돼 있지 않았음 | **이 저장소에만** `SeGwonKIM` + GitHub **noreply 이메일**로 설정 (개인 이메일이 공개 저장소에 안 남게) |

> **4강 영향:** Workload Identity Federation으로 배포 권한을 줄 저장소는 **`SeGwonKIM/friend-agent`** 입니다. (속성 조건의 저장소 이름에 이 값을 씁니다.)

> **보충 — 웹의 Merge 버튼을 쓰지 않은 이유:** GitHub 웹에서 머지하면 확인 창에 "This commit will be authored by (계정의 실제 이메일)"이 나옵니다.
> 공개 저장소에 그 이메일이 영구히 남으므로, **같은 머지 커밋을 내 컴퓨터에서 noreply 이메일로 만들어 main에 푸시**했습니다.
> PR의 커밋이 main에 들어가면 GitHub가 PR을 자동으로 **Merged**로 표시합니다. 결과는 웹 머지와 같습니다(`--no-ff` 머지 커밋, 메시지 `Merge pull request #N from ...`).
> 나중에 웹 머지를 쓰려면 GitHub 설정 > Emails 에서 **"Keep my email addresses private"** 를 켜 두면 됩니다.

---

## 1. 한 줄 요약

**main에 바로 고치지 않는다. 브랜치에서 고치고 → PR을 열고 → 바뀐 줄을 확인하고 → 머지한다.**
그리고 워크플로는 **러너라는 빈 컴퓨터에서, 커밋된 코드만 받아서** 돌고, 한 단계가 실패하면 **거기서 멈춘다.**

---

## 2. 실습 A: 브랜치 → 커밋 → 푸시 → PR → 머지 (README 한 줄)

| 단계 | 실행한 것 | 결과 |
|---|---|---|
| 0. 최신 main | `git switch main` / `git pull` | 최신 |
| 1. 브랜치 | `git switch -c readme-owner-note` | |
| 2. 커밋 | README 맨 아래에 `이 저장소는 SeGwonKIM이 Cloud Run 배포 실습용으로 만들었다.` 추가 → `git commit -m "README에 저장소 설명 한 줄 추가"` | 커밋 `a90d93c` |
| 3. 푸시 | `git push -u origin readme-owner-note` (main 아님, `--force` 없음) | GitHub에 작업 브랜치 생김 |
| 4. PR | 웹에서 base `main` ← compare `readme-owner-note` | **PR #1** |
| 확인 | Files changed 탭 | `README.md` **+2줄**(빈 줄 1, 설명 1)만 초록색. 의도한 변경뿐 |
| 5. 머지 | 머지 커밋 `e894aa4` → main 푸시 | PR #1 **Merged** |
| 정리 | 작업 브랜치 삭제 (원격·로컬) | `gh pr merge --delete-branch`와 같은 효과 |

**머지 뒤 main의 기록:**
```
*   e894aa4 Merge pull request #1 from SeGwonKIM/readme-owner-note
|\
| * a90d93c README에 저장소 설명 한 줄 추가
|/
* 2b6ae20 Initial commit
```
👉 앞으로 무엇이 언제 바뀌었는지는 **PR 목록의 Closed 탭**에서 찾을 수 있습니다.

---

## 3. 실습 B: 연습용 워크플로 `hello.yml`

### 3-1. 파일 (강의 내용 그대로)

`.github/workflows/hello.yml`. 강의의 점검 3가지를 확인했습니다.

| 점검 | 결과 |
|---|---|
| 트리거가 `pull_request`, `workflow_dispatch` **두 개뿐**인가 | ✅ |
| `permissions`가 `contents: read` **하나**인가 | ✅ |
| `uses:`의 액션 버전이 템플릿과 같은 `actions/checkout@v7`인가 | ✅ |

```yaml
on:
  pull_request:       # PR이 열리거나 PR에 커밋이 더해질 때
  workflow_dispatch:  # Actions 탭의 Run workflow 버튼
```

푸시 때 강의가 경고한 `without workflow scope` 거절은 **생기지 않았습니다.** Git Credential Manager로 로그인한 토큰에 워크플로 권한이 들어 있기 때문입니다.

### 3-2. PR을 열자마자 실행됨 (PR #2)

트리거가 `pull_request`이므로, 워크플로 파일이 **PR 안에 들어 있기만 해도** 그 PR에서 바로 실행됩니다.

**실행 로그 (run 47025908397, 성공)**

| 단계 | 로그에서 본 것 | 의미 |
|---|---|---|
| Set up job | (GitHub이 러너 준비) | |
| **러너 정보 보기** | `시작한 이벤트: pull_request` / `브랜치: add-hello-workflow` | PR로 시작됨 |
| | `Linux runnervm… 7.0.0-1020-azure … Ubuntu … x86_64` | 러너는 **Ubuntu 리눅스** (Azure 위 가상 머신) |
| | `Python 3.14.4` | 저장소의 `.python-version`(3.13)을 **따르지 않음**. 러너 이미지 기본값 |
| | 내려받기 전 `ls -a` → **`.` 과 `..` 뿐** | 러너는 **매번 새로 준비된 빈 컴퓨터** |
| 저장소 코드 내려받기 | (`actions/checkout@v7`) | GitHub에 올라간 **커밋**을 받음 |
| **내려받은 파일 보기** | `AGENTS.md CLAUDE.md Procfile README.md app data docs hello pytest.ini requirements*.txt scripts starter static supabase tests` | `app`, `static`, `starter` 확인 |
| | **`.env 없음`** | `.env`는 `.gitignore`에 있어 커밋 안 됨 → 러너로 안 옴 |
| Post 저장소 코드 내려받기 | | checkout이 남긴 설정 정리 |
| Complete job | | 러너 치우기 (지워짐) |

> **이게 왜 중요한가:** 배포 워크플로도 같은 러너에서 같은 방식으로 코드를 받습니다.
> 그래서 **내 컴퓨터에만 있는 파일(`.env`)이나 커밋 안 한 변경(1강의 `hello/main.py` 같은 것)은 배포에 섞이지 않습니다.**
> 러너에서 Python 3.13이 꼭 필요하면 `actions/setup-python` 같은 설치 단계를 워크플로에 따로 적어야 합니다.

### 3-3. 일부러 실패시키기 (`exit 1`)

`러너 정보 보기` 단계의 `run:` 맨 아래에 `exit 1` 한 줄 추가 → 커밋 `7fd0694` "hello 워크플로 실패 확인" → 푸시

**실행 로그 (run 47026028705, 실패)**

| # | 단계 | 결과 |
|---|---|---|
| 1 | Set up job | success |
| 2 | **러너 정보 보기** | ❌ **failure**, `Process completed with exit code 1.` |
| 3 | 저장소 코드 내려받기 | ⏭ **skipped** (회색) |
| 4 | 내려받은 파일 보기 | ⏭ **skipped** (회색) |
| 5 | Complete job | success |

👉 **단계는 위에서 아래로, 하나라도 실패하면 거기서 멈춥니다.** 배포 워크플로라면 "로그인 실패 → 배포 단계 실행 안 됨"이 됩니다.

**PR 화면:** Checks **1 failing**(빨간색)인데도 상태는 **"병합 가능 — 필수가 아닌 일부 검사가 실패"**, Merge 버튼이 **눌리는 상태**였습니다.
👉 **상태 체크는 결과를 보여 줄 뿐 머지를 막지 않습니다.** 실패한 PR의 머지를 막는 설정(브랜치 보호의 required status check)은 CI 실습에서 다룹니다.

### 3-4. 되돌리기 (`git revert`)

`git revert --no-edit HEAD` → 커밋 `4c6b2d6` `Revert "hello 워크플로 실패 확인"` → 푸시
→ run 47026174359 **성공**, 다시 초록 체크

> 보충 — `revert`는 커밋을 **지우지 않고**, 반대 내용의 새 커밋을 더합니다. 그래서 "실패시켰다가 되돌렸다"는 기록이 PR에 그대로 남습니다. 6강의 **Revert PR**도 같은 원리입니다.

### 3-5. 머지 후 실행 버튼으로 직접 실행

PR #2 머지(`82343a9`) → `workflow_dispatch`는 **워크플로 파일이 main에 있어야** Actions 탭에 버튼이 생김
→ Actions > hello > **Run workflow** (브랜치 `main`) → run 47026370892 **성공**, 이벤트 **`workflow_dispatch`**, 브랜치 **`main`**

**Actions 탭의 hello 실행 목록 (트리거별로 나란히 남음):**

| 실행 | 이벤트 | 브랜치 | 커밋 | 결과 |
|---|---|---|---|---|
| 47025908397 | pull_request | add-hello-workflow | 9fe141b (워크플로 추가) | ✅ |
| 47026028705 | pull_request | add-hello-workflow | 7fd0694 (exit 1) | ❌ |
| 47026174359 | pull_request | add-hello-workflow | 4c6b2d6 (revert) | ✅ |
| 47026370892 | **workflow_dispatch** | **main** | 82343a9 (머지 커밋) | ✅ |

**배포는 일어나지 않았습니다.** Cloud Run 최신 리비전은 그대로 `friend-agent-00009-sxb`입니다. `hello.yml`에는 Google Cloud 단계가 없고, 배포 워크플로는 5강에서 넣습니다.

### 최종 main 기록
```
*   82343a9 Merge pull request #2 from SeGwonKIM/add-hello-workflow
|\
| * 4c6b2d6 Revert "hello 워크플로 실패 확인"
| * 7fd0694 hello 워크플로 실패 확인
| * 9fe141b 연습용 hello 워크플로 추가
|/
*   e894aa4 Merge pull request #1 from SeGwonKIM/readme-owner-note
|\
| * a90d93c README에 저장소 설명 한 줄 추가
|/
* 2b6ae20 Initial commit
```

---

## 4. hello.yml과 5강 배포 워크플로의 차이

| | `hello.yml` (오늘) | `deploy.yml` (5강) |
|---|---|---|
| 트리거 | `pull_request`, `workflow_dispatch` | **`push` to `main`** (머지할 때) |
| 권한 | `contents: read` | `contents: read` + **`id-token: write`** |
| 단계 | 정보 출력, checkout, 파일 목록 | checkout, **Google Cloud 인증**, **Cloud Run 배포**, 주소 출력 |
| 러너 | `ubuntu-latest` | `ubuntu-latest` (같음) |

---

## 5. 퀴즈 풀이 (객관식 2개)

### Q1. 작업 브랜치에서 `git push`까지 끝냈지만 PR은 아직 열지 않았습니다. 이 변경은 지금 어디에 있을까요?

**정답: 4번. GitHub의 작업 브랜치에 있고, main에는 아직 없다**
- 실습 A의 3단계 직후가 정확히 이 상태였습니다. 푸시 응답에 `Create a pull request for 'readme-owner-note' on GitHub by visiting: …/pull/new/readme-owner-note` 가 나옴 → GitHub에 브랜치가 생겼다는 뜻
- 1번: 푸시했으므로 로컬에만 있는 게 아님
- 2번: main에 합치는 건 **머지**. PR도 안 열었으니 아님
- 3번: 푸시와 PR은 별개. PR은 "합쳐 달라는 요청"일 뿐, 올리는 것은 푸시

### Q2. `hello` 실행 로그 마지막 줄에 `.env 없음`이 나왔습니다. 로컬에는 `.env`가 분명히 있는데 러너에 없는 이유로 가장 알맞은 것은?

**정답: 3번. 러너는 커밋만 받는데 `.env`는 커밋되지 않았기 때문이다**
- `.gitignore` 첫 줄이 `.env` → 커밋 안 됨 → `actions/checkout`이 받을 수 없음
- 1번: 스크립트는 `ls`가 아니라 `[ -f .env ]`로 **파일 존재를 직접 검사**. 게다가 첫 단계의 `ls -a`는 점 파일도 보여 줌
- 2번: GitHub이 `.env`를 지우는 기능은 없음. 커밋하면 **그대로 올라가서 공개됨** (그래서 위험)
- 4번: `contents: read`는 **저장소 API 권한**이지 러너의 파일 읽기와 무관

---

## 6. 복습 체크리스트

- [ ] main에 바로 고치지 않고 브랜치 → PR → 머지로 가는 이유를 말할 수 있다
- [ ] 푸시와 PR, 머지가 각각 무엇을 바꾸는지 구분할 수 있다
- [ ] `pull_request` 트리거 워크플로가 PR에 파일이 들어 있기만 해도 도는 이유를 안다
- [ ] 러너의 첫 `ls -a`가 비어 있는 이유와 `.env`가 없는 이유를 말할 수 있다
- [ ] 단계 하나가 실패하면 뒤 단계가 건너뛰어진다는 것을 로그로 확인했다
- [ ] 상태 체크가 머지를 막지 않는다는 것을 PR 화면에서 확인했다
- [ ] `workflow_dispatch` 버튼이 머지 후에야 생기는 이유를 안다

---

## 7. 이번에 만든 것 / 파일

| 위치 | 내용 |
|---|---|
| GitHub `SeGwonKIM/friend-agent` | 새 공개 저장소, PR #1·#2 Merged, 워크플로 실행 4개 |
| 실습 저장소 `.github/workflows/hello.yml` | 연습용 워크플로 (main에 있음, 공개 저장소라 무료. 그대로 둬도 됨) |
| 이 폴더 `run_watch.py` | `gh run watch` 대신 쓴 스크립트. 사용법: `python run_watch.py SeGwonKIM/friend-agent <커밋 SHA 앞자리> [pull_request\|workflow_dispatch\|push]` |

## 8. 다음 강(4강) 준비

1. 4강은 **Google Cloud에 서비스 계정 3개와 Workload Identity 풀·공급자를 만들고 권한을 주는** 강입니다. 실행 전에 명령마다 확인합니다.
   - 키 파일을 만드는 명령(`keys create`)이 없는지
   - Owner·Editor 같은 기본 역할을 주지 않는지
   - 삭제 명령이 없는지
2. 속성 조건의 저장소는 **`SeGwonKIM/friend-agent`** 입니다.
3. 2강에서 본 대로, 새 실행용 계정(`RUNTIME_SA`)에 **시크릿 `llm-api-key` 읽기 권한**이 들어가는지 확인합니다.
4. 저장소 변수 5개(`GCP_PROJECT_ID`, `WIF_PROVIDER`, `DEPLOY_SA`, `RUNTIME_SA`, `BUILD_SA`)는 GitHub 웹 Settings > Secrets and variables > Actions > **Variables** 에 넣습니다.
