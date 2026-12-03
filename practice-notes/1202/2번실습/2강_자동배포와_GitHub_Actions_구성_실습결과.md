# 2강. 자동 배포와 GitHub Actions 구성 — 실습 결과와 설명

- 과정: 모두의연구소 「AI 서비스 인 프로덕션_Agt2」
- 단원: 4. GitHub Actions로 자동 배포하기
- 원본: `2. 자동 배포와 GitHub Actions 구성 _ 모두의연구소.mhtml` (steps/32157, 목록 표시 00:00:50, 객관식 퀴즈 2개)
- 실습일: 2026-12-03

> 이번 강은 **확인과 읽기**만 하는 강입니다. 시작 상태 확인 명령 4개를 실행하고, Actions 탭과 액션 페이지를 확인하고, 템플릿 워크플로를 읽었습니다.
> 파일·설정·저장소는 하나도 바꾸지 않았습니다. 워크플로를 실제로 넣는 것은 5강입니다.
> "보충" 표시는 강의 원문이 아니라 이해를 돕기 위해 덧붙인 설명입니다.

---

## 1. 한 줄 요약

**배포 방법을 사람의 손이 아니라 저장소의 파일(워크플로)에 적어 둔다.** 그러면 누가 머지하든 같은 순서로, 커밋된 코드만, 기록을 남기며 배포됩니다.
그 파일은 **트리거(언제) · 러너(어디서) · 단계(무엇을) · 권한**으로 나눠 읽습니다.

---

## 2. 실습 ①: 시작 상태 확인 (직접 실행)

강의의 "직접 실행할 명령" 4개를 실습 저장소 폴더에서 실행했습니다.

```powershell
gcloud config list
git remote -v
gcloud run services describe friend-agent --region us-central1 --format "value(status.url)"
gcloud secrets describe llm-api-key --format "value(name)"
```

| 필요한 상태 | 확인 결과 | 판정 |
|---|---|---|
| gcloud 로그인, 프로젝트, 기본 리전 `us-central1` | 로그인됨 / `friend-agent-course-516304` / `us-central1` | ✅ |
| 템플릿으로 만든 **내 공개 저장소**를 내려받은 폴더 | `origin` = `MyfatherHub/friend-agent` (GitHub에서 **public** 확인) | ✅ |
| `friend-agent`가 시크릿 `llm-api-key`를 참조해 배포됨 | URL `https://friend-agent-hozs7bsrca-uc.a.run.app`, 시크릿 `projects/211227595785/secrets/llm-api-key`, 서비스 환경변수 `LLM_API_KEY` ← `llm-api-key:latest` | ✅ |
| 작업 트리 깨끗함 (보충) | 1강에서 `hello/main.py` 정리 완료. 남은 변경 없음 | ✅ |

👉 **시작 상태 문서(`docs/start-states.md`)의 "자동 배포" 줄 = A + B 항목이 모두 갖춰져 있어 바로 진행 가능합니다.**

> 보충: 시작 상태 문서 표에서 "자동 배포" 실습의 필요한 상태는 "(위와 같음)", 즉 A(Google Cloud와 저장소)와 B(시크릿 참조 배포)뿐입니다.
> 서비스 계정·Workload Identity·저장소 변수 5개는 이 단원 안(4강)에서 만듭니다.

---

## 3. 핵심 개념: 수동 배포 vs CI/CD

| | 수동 배포 (지금) | CI/CD (앞으로) |
|---|---|---|
| 누가 실행 | 고친 사람이 **자기 컴퓨터**에서 | **GitHub의 러너**가 |
| 무엇이 올라가나 | 그 컴퓨터에 있는 **모든 파일** (고치다 만 파일 포함) | **main에 커밋된 코드만** |
| 기록 | 실행한 사람의 터미널에만 | Actions 탭의 **워크플로 실행 로그** + 커밋 |
| 깜빡한 확인 | 막는 장치 없음 | 단계로 적어 두면 매번 실행 |
| 사람이 없으면 | 배포 불가 | 머지만 하면 됨 |

### CI와 CD

| 이름 | 뜻 | 사람이 하는 일 |
|---|---|---|
| **CI** (지속적 통합) | 변경을 작게 나눠 자주 합치고, **합치기 전마다** 같은 테스트를 자동으로 돌림. PR 화면에 결과(**상태 체크**)가 남음 | PR 올리기 |
| **지속적 전달** (Continuous Delivery) | main의 코드를 **언제든 배포할 수 있게** 준비. 실제 배포는 **사람이 승인** | 승인 버튼 |
| **지속적 배포** (Continuous Deployment) | main에 합쳐지면 **즉시 자동 배포** ← **오늘 만드는 것** | 머지만 |

**AI 서비스에 더 필요한 이유:** 지시문 한 줄, 모델 이름, 도구 설명처럼 **작은 변경이 답을 바꿉니다.** 화면만 봐서는 모르므로 "언제 어떤 변경이 나갔나" 기록이 일반 웹보다 더 중요합니다.

**대가:** 머지하면 바로 나가므로 **잘못된 코드도 바로 나갑니다.** → 6강에서 겪어 보고, 막는 CI 테스트는 다음 실습에서 붙입니다.

---

## 4. 실습 ②: 직접 확인할 곳 (Actions 탭과 액션 페이지)

### 4-1. 내 저장소의 Actions 탭

| 확인 | 결과 |
|---|---|
| `MyfatherHub/friend-agent`의 워크플로 수 | **0개** (GitHub API `actions/workflows` → `total_count=0`) |
| 로컬 저장소 `.github/workflows/` | **없음** |
| 템플릿의 워크플로 위치 | `starter/workflows/` 에 `deploy.yml`, `ci.yml`, `deploy-envs.yml`, `deploy-image.yml` |

👉 강의 설명대로 Actions 탭을 열면 **"시작용 워크플로를 고르라는 화면"**이 보이는 상태입니다.
템플릿 워크플로는 일부러 `starter/workflows/`에 넣어 두어 **실행되지 않습니다.** GitHub는 `.github/workflows/` 안의 파일만 워크플로로 인식하기 때문입니다.

> 직접 보려면: 브라우저에서 `https://github.com/MyfatherHub/friend-agent/actions`

### 4-2. deploy-cloudrun 액션이 받는 값 (Inputs)

`google-github-actions/deploy-cloudrun` **v3**의 `action.yml`에서 확인했습니다.

| 입력값 | 뜻 (공식 설명 요약) | 오늘 워크플로의 값 |
|---|---|---|
| **`service`** | 배포할 Cloud Run 서비스 이름. `metadata`나 `job`이 없으면 필수 | `friend-agent` |
| **`region`** | 서비스가 있는 리전. 기본값 `us-central1` | `us-central1` |
| **`source`** | **소스 코드 폴더**에서 배포. `image`·`metadata`·`job`이 없으면 필수 | `.` (저장소 루트) |

그 밖에 쓰는 값: `project_id`, `env_vars`, `flags`. 쓰지 않는 값도 많습니다: `image`, `secrets`, `no_traffic`, `revision_traffic`, `tag`, `timeout` 등.
출력값 `url`은 배포된 서비스 주소입니다.

> 보충 — `source` vs `image`: `source: .`는 "이 폴더의 코드를 Cloud Build가 컨테이너로 만들어 배포"하는 방식으로, 지금까지 쓴 `gcloud run deploy --source .`와 같습니다.
> `image`는 이미 만든 컨테이너 이미지를 배포하는 방식이고, 뒤의 "이미지 배포" 실습에서 다룹니다.

---

## 5. 워크플로 용어

| 말 | 가리키는 것 | 워크플로 파일에서 |
|---|---|---|
| **워크플로** | 실행할 일 전체를 적은 파일 하나 | `.github/workflows/deploy.yml` |
| **트리거** | 워크플로를 시작하게 하는 이벤트 | `on:` (예: main에 push) |
| **작업 (job)** | 같은 컴퓨터에서 이어서 실행되는 단계 묶음 | `jobs:` 아래 이름 (`deploy`) |
| **단계 (step)** | 작업 안에서 위에서 아래로 하나씩 실행. **하나라도 실패하면 멈춤** | `steps:` 아래 항목 |
| **러너** | 작업을 실행하는 컴퓨터. **매번 새로 준비되고 끝나면 지워짐** | `runs-on: ubuntu-latest` |
| **액션** | 다른 사람이 만들어 공개한 단계 묶음 | `uses: google-github-actions/deploy-cloudrun@v3` |
| **변수와 시크릿** | 워크플로가 읽는 값. 저장소 설정에 넣음 | `${{ vars.GCP_PROJECT_ID }}` |
| **워크플로 실행 (workflow run)** | 워크플로가 한 번 돈 기록과 단계별 로그 | 저장소의 Actions 탭 |

**`@v3`는 버전입니다.** 버전이 바뀌면 받는 값과 동작이 달라질 수 있어서, 템플릿에 적힌 버전을 **바꾸지 않는 것**이 작업 규칙입니다.

---

## 6. 실습 ③: 템플릿의 배포 워크플로 읽기

`starter/workflows/deploy.yml` 전체에 줄마다 설명을 붙였습니다. (원본은 바꾸지 않았습니다.)

```yaml
name: deploy                         # Actions 탭에 보이는 워크플로 이름

on:                                  # ① 트리거: 언제?
  push:
    branches: [main]                 #    main에 커밋이 들어올 때 (= PR이 머지될 때)

permissions:                         # ④ 권한: 이 워크플로가 받는 GitHub 토큰의 범위
  contents: read                     #    저장소 코드 읽기만
  id-token: write                    #    ★ OIDC 토큰 받기 → Google Cloud에 "나 이 저장소야" 증명

jobs:
  deploy:                            # 작업 이름
    runs-on: ubuntu-latest           # ② 러너: 어디서? GitHub의 새 리눅스 컴퓨터 (끝나면 지워짐)
    steps:                           # ③ 단계: 무엇을? 위에서 아래로, 실패하면 멈춤
      - uses: actions/checkout@v7    #    1) 저장소 코드를 러너에 내려받기 (커밋된 것만!)

      - id: auth
        uses: google-github-actions/auth@v3      # 2) Google Cloud 로그인 (키 파일 없이)
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}  # 어느 "신원 확인 창구"로
          service_account: ${{ vars.DEPLOY_SA }}                # 어느 배포용 계정으로 변신할지

      - id: deploy
        uses: google-github-actions/deploy-cloudrun@v3          # 3) Cloud Run에 배포
        with:
          service: friend-agent
          region: us-central1
          project_id: ${{ vars.GCP_PROJECT_ID }}
          source: .                                             # 저장소 루트를 소스 배포
          env_vars: |
            COMMIT_SHA=${{ github.sha }}                        # ★ 배포한 커밋 해시를 환경변수로
          flags: --service-account=${{ vars.RUNTIME_SA }} --build-service-account=projects/${{ vars.GCP_PROJECT_ID }}/serviceAccounts/${{ vars.BUILD_SA }}

      - name: 배포 주소
        run: echo "배포된 주소 ${{ steps.deploy.outputs.url }}"  # 4) 결과 주소를 로그에 남기기
```

### 읽고 알게 된 것 (보충)

| 발견 | 의미 |
|---|---|
| `on: push: branches: [main]` 뿐 | PR을 **열기만** 해서는 배포되지 않음. **머지**해서 main에 커밋이 들어가야 배포 |
| `actions/checkout` | 러너는 **커밋된 코드만** 받음 → 1강의 "고치다 만 파일" 문제가 구조적으로 사라짐 |
| `COMMIT_SHA=${{ github.sha }}` | 앱 `app/config.py:103`이 `COMMIT_SHA`를 읽어 `/version`의 `commit`에 넣음. 지금은 이 값이 없어 **`"local"`** → 자동 배포 후엔 **실제 커밋 해시**가 찍힘 |
| `vars.` 5개 (`GCP_PROJECT_ID`, `WIF_PROVIDER`, `DEPLOY_SA`, `RUNTIME_SA`, `BUILD_SA`) | 아직 저장소에 없음 → 4강 `docs/wif-setup.md` 절차로 만들어 넣음 |
| `vars`이지 `secrets`가 아님 | 넣는 값이 **비밀이 아님** (프로젝트 ID, 계정 이름 등). 키 파일이 없으니 숨길 비밀 자체가 없음 |
| 서비스 계정이 **3개** | 배포용(`DEPLOY_SA`: 배포 명령 실행) / 실행용(`RUNTIME_SA`: 서비스가 돌 때 신분) / 빌드용(`BUILD_SA`: 컨테이너 빌드). 각자 필요한 권한만 줌 |

> **보충 — 4강에서 챙길 점:** 지금 서비스는 **기본 Compute 서비스 계정**으로 돌고 있고, 그 계정이 `llm-api-key`를 읽도록 권한이 걸려 있습니다(시작 상태 B).
> 자동 배포는 `--service-account=RUNTIME_SA`로 **실행용 전용 계정**으로 바꾸므로, 그 계정에도 시크릿 읽기 권한이 있어야 배포 후 앱이 시작됩니다. 4강의 권한 설정에서 이 부분을 확인하세요.

### 그림으로 보면

```
 [개발자] ─PR 머지─▶ [GitHub main]
                         │ push 이벤트 (트리거)
                         ▼
              [러너 ubuntu-latest]  ← 매번 새 컴퓨터
               1) checkout  : 커밋된 코드만 받기
               2) auth      : GitHub OIDC 토큰 ──▶ [Google Cloud WIF] ──▶ 배포용 계정 권한 (잠깐)
               3) deploy    : source=. → Cloud Build → 새 리비전 (COMMIT_SHA 포함)
               4) echo url
                         │
                         ▼
              [Cloud Run friend-agent]  /version → {"commit": "<커밋 해시>"}
```

---

## 7. 다른 도구와 비교 (강의 요약)

| 도구 | 주로 쓰는 곳 |
|---|---|
| **GitHub Actions** ← 이 교안 | 코드가 GitHub에 있는 팀. 공개 저장소 무료, Google이 만든 Cloud Run 배포 액션 있음 |
| GitLab CI/CD | 코드를 GitLab에 두는 회사 |
| Jenkins | 오래 운영해 온 큰 회사 (직접 설치) |
| Google Cloud Build, AWS CodePipeline | 클라우드 회사가 만든 도구 |
| Cloud Run 콘솔의 "저장소 연결" | 연결은 쉽지만 실제론 Cloud Build 트리거. 테스트·승인을 넣으려면 `cloudbuild.yaml`을 따로 익혀야 함 |

도구마다 문법은 달라도 **언제 · 어디서 · 어떤 단계**를 적는 구조는 같습니다.

---

## 8. 퀴즈 풀이 (객관식 2개)

### Q1. "main에 합쳐진 코드는 자동으로 배포할 준비까지 해 두고, 실제로 사용자에게 내보내는 것은 담당자가 승인 버튼을 눌러 정한다." 이 방식의 이름은?

1. 수동 배포 / 2. 지속적 통합(CI) / **3. 지속적 전달(Continuous Delivery)** / 4. 지속적 배포(Continuous Deployment)

**정답: 3번 지속적 전달**
- "준비는 자동, 내보내기는 **사람의 승인**" → 지속적 전달
- 4번 지속적 배포는 승인 없이 **즉시** 나감 (오늘 만드는 것)
- 2번 CI는 합치기 **전** 테스트 이야기라 배포와 무관
- 1번 수동 배포는 준비부터 사람이 함

### Q2. 템플릿의 배포 워크플로를 저장소에 넣은 뒤, 작업 브랜치에서 PR을 열기만 하고 아직 머지하지 않았습니다. 배포가 일어날까요?

**정답: 1번 — 일어나지 않는다. 이 워크플로는 main 브랜치에 커밋이 들어올 때만 실행된다**
- 트리거가 `on: push: branches: [main]` 하나뿐입니다. PR을 여는 것은 **작업 브랜치**에 커밋이 있는 상태일 뿐 main은 그대로입니다.
- 2번: 저장소에 변경이 올라와도 **main이 아니면** 트리거가 아님
- 3번: PR을 열 때 러너가 준비되려면 `on: pull_request`가 있어야 함 (3강의 연습 워크플로, 이후 CI에서 씀)
- 4번: 수동 실행은 `on: workflow_dispatch`가 있어야 가능하고, "그것만" 되는 것도 아님

---

## 9. 복습 체크리스트

- [ ] 수동 배포와 CI/CD의 차이를 "누가 · 무엇을 · 기록"으로 말할 수 있다
- [ ] CI, 지속적 전달, 지속적 배포를 구분할 수 있다
- [ ] 워크플로 파일에서 트리거(`on`), 러너(`runs-on`), 단계(`steps`)를 찾을 수 있다
- [ ] `id-token: write`가 왜 필요한지 말할 수 있다
- [ ] 템플릿 워크플로가 지금 실행되지 않는 이유(`starter/workflows/`에 있음)를 안다
- [ ] 자동 배포 뒤 `/version`의 `commit` 값이 바뀌는 이유(`COMMIT_SHA=${{ github.sha }}`)를 안다
- [ ] 액션 버전(`@v3`)을 바꾸지 않는 이유를 안다

---

## 10. 다음 강(3강) 준비

1. **GitHub 웹에 로그인**해 둡니다. 3강은 브랜치·PR·머지를 웹 화면에서 확인합니다.
2. 이 컴퓨터에는 **GitHub CLI(`gh`)가 설치돼 있지 않습니다.** 강의대로 웹 화면으로 진행하면 됩니다. 필요하면 설치할 수 있습니다.
3. 3강부터는 **내 GitHub 저장소에 실제로 브랜치·커밋·PR이 생깁니다.** (2강까지는 아무것도 만들지 않았습니다.)
4. 기준 리비전: `friend-agent-00009-sxb` (자동 배포 전 마지막 수동 배포)
