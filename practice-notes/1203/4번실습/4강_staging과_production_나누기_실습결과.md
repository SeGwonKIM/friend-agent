# 4강. staging과 production 나누기 — 실습 결과

- 강의: https://learn.modulabs.co.kr/camp/147/courses/2343/node-version/6361/steps/32177
- 실습 일시: 2026-12-03 ~ 2026-12-04
- 저장소: https://github.com/SeGwonKIM/friend-agent
- 만든 도우미: [make_staging_secret.ps1](make_staging_secret.ps1) — 키를 화면·기록에 남기지 않고 시크릿 만들기

## 한눈에 보기

| 단계 | 한 일 | 결과 |
| --- | --- | --- |
| 1 | staging 전용 키 → 시크릿 `llm-api-key-staging` | ✅ 버전 1 enabled (값은 사용자가 직접 입력, 에이전트는 이름·버전만 확인) |
| 1 | `friend-agent-runtime` 에 **이 시크릿 하나만** 읽기 권한 | ✅ `gcloud secrets add-iam-policy-binding` (프로젝트 수준 역할 없음 확인) |
| 2 | Cloud Run `friend-agent-staging` 처음 생성 (main 코드) | ✅ `00001-8zs`, 배너 **"테스트 환경 (staging)"**, 최대 인스턴스 1, 대화 응답 정상 |
| 3 | GitHub Environments `staging` / `production` | ✅ production: 승인자 = 나, **관리자 우회 끔** |
| 4 | `staging` 브랜치 + 배포 워크플로 교체 PR | ✅ [PR #13](https://github.com/SeGwonKIM/friend-agent/pull/13) (envs → **staging**), CI 통과 |
| 5 | PR #13 을 staging 에 머지 | ✅ `edd54a5` → test → deploy(**staging 환경**) → staging만 `edd54a5`, production 은 `7eb6ef2` 그대로 |
| 6 | staging → main PR, 승인 후 production 배포 | ✅ [PR #14](https://github.com/SeGwonKIM/friend-agent/pull/14) → main `ea53f46` → **승인 대기** → 사용자가 직접 승인 → production `00019-4wh`, `ENV=production`, 배너 없음, "이번 턴" 패널 숨김 |

---

## 1. 왜 환경을 나누나
CI 테스트는 **예시로 적어 둔 동작**만 확인합니다. 적지 못한 문제는 사람이 직접 써 봐야 보이는데, 써 볼 서버가 실제 사용자 서버 하나뿐이면 확인하는 순간 이미 사용자에게 나간 뒤입니다.

| 환경 | 어디서 | 언제 바뀌나 | ENV | 키 | 최대 인스턴스 |
| --- | --- | --- | --- | --- | --- |
| dev | 내 PC | 코드 고칠 때 | (없음 = local) | 로컬 .env | — |
| staging | Cloud Run `friend-agent-staging` | `staging` 브랜치에 머지되면 자동 | `staging` | `llm-api-key-staging` | 1 |
| production | Cloud Run `friend-agent` | `main` 머지 → **사람이 승인**한 뒤 | `production` | `llm-api-key` | 2 |

**품질 게이트**: 작업 브랜치 → (CI) → staging 머지 → staging 에서 직접 써 봄 → (CI 다시) → main 머지 → **배포 승인** → production.

## 2. 1단계 — staging 전용 키와 시크릿
- production 키를 같이 쓰면 staging 테스트 비용이 production 한도를 깎고, 키가 하나 새면 두 환경이 함께 위험해짐 → **다른 키, 더 작은 한도**.
- **키 값은 에이전트(Claude)가 보지도 다루지도 않음.** 사용자가 직접 입력.

### 시크릿 만들기에서 생긴 일
| 시도 | 결과 | 원인 |
| --- | --- | --- |
| 콘솔(Chrome)에서 여러 번 생성 | 프로젝트에 시크릿 없음 | Chrome 의 Google Cloud 콘솔 로그인 계정이 gcloud 계정과 **다른 계정** → 기본 프로젝트가 `My First Project` 였고, 실습 프로젝트에는 Secret Manager 권한이 없음. 감사 로그에도 생성 시도 없음 |
| PowerShell 에 `Get-Clipboard \| gcloud secrets create ...` | 에러 | 명령을 복사하는 순간 클립보드의 키가 명령으로 바뀌는 등, 클립보드 방식이 헷갈리기 쉬움 (그리고 `Get-Clipboard` 는 끝에 줄바꿈을 붙여 키가 깨질 수 있음) |
| **[make_staging_secret.ps1](make_staging_secret.ps1)** 를 앱 터미널에서 실행 | ✅ `Created version [1] of the secret [llm-api-key-staging].` | 키를 `Read-Host -AsSecureString` 으로 받아(화면엔 `*`), 줄바꿈 없이 임시 파일에 써서 `--data-file` 로 넘기고 바로 삭제 |

확인 (값은 열지 않음):
```text
gcloud secrets versions list llm-api-key-staging
NAME  STATE    CREATED
1     enabled  2026-12-04T01:10:01
```

### 읽기 권한은 시크릿 하나에만
```powershell
gcloud secrets add-iam-policy-binding llm-api-key-staging --project friend-agent-course-516304 `
  --member serviceAccount:friend-agent-runtime@friend-agent-course-516304.iam.gserviceaccount.com `
  --role roles/secretmanager.secretAccessor
```
- `gcloud projects add-iam-policy-binding` 이 **아님**에 주의 — 그건 프로젝트의 모든 시크릿을 읽게 만듦.
- 확인: `friend-agent-runtime` 의 프로젝트 수준 역할 = **없음**. 시크릿마다 따로 권한을 받은 상태.

## 3. 2단계 — staging 서비스 처음 만들기 (로컬에서 한 번만)
```powershell
gcloud run deploy friend-agent-staging --source . --region us-central1 --project friend-agent-course-516304 `
  --allow-unauthenticated `
  --service-account friend-agent-runtime@friend-agent-course-516304.iam.gserviceaccount.com `
  --build-service-account projects/friend-agent-course-516304/serviceAccounts/friend-agent-builder@friend-agent-course-516304.iam.gserviceaccount.com `
  --update-secrets LLM_API_KEY=llm-api-key-staging:1 `
  --set-env-vars ENV=staging --min-instances 0 --max-instances 1
```
- **왜 처음은 직접?** 공개 설정(`--allow-unauthenticated`)은 서비스 권한 정책을 바꾸는 일인데, GitHub Actions 의 배포 계정(`github-deployer`)에는 그 권한을 주지 않았기 때문. 이후 자동 배포는 코드·ENV·커밋 SHA 만 바꾸고 공개 설정은 그대로 둠.
- 결과: `friend-agent-staging-00001-8zs`, 주소 `https://friend-agent-staging-211227595785.us-central1.run.app`

| 확인 | staging | production |
| --- | --- | --- |
| `/version` env | `staging` | `local` (아직 ENV 없음) |
| 화면 위 배너 | **"테스트 환경 (staging)"** | 없음 |
| 최대 인스턴스 | 1 | 2 |
| 대화 1건 (`안녕, 오늘 날씨 좋다`) | 200, 정상 답변 → staging 키 동작 확인 | — |

**같은 코드인데 배너가 생기는 이유**: 코드가 아니라 환경변수 `ENV` 가 달라서. `ENV` 가 `production`/`local` 이 아니면 "테스트 환경 (값)" 배너를 붙임. production 에는 `ENV=production` 이 들어가야 배너가 없고 개발용 "이번 턴" 패널도 숨겨짐.

## 4. 3단계 — GitHub Environments 와 배포 승인
| 환경 | 보호 규칙 | 변수 |
| --- | --- | --- |
| `staging` | 없음 | `SERVICE=friend-agent-staging`, `ENV=staging` |
| `production` | Required reviewers = **SeGwonKIM**, `prevent_self_review=false`, **Allow administrators to bypass = 끔** | `SERVICE=friend-agent`, `ENV=production` |

- 관리자 우회를 꺼서, 저장소 주인인 나도 **승인 없이는** production 에 배포할 수 없게 함.
- 저장소 공통 변수 5개(GCP_PROJECT_ID, WIF_PROVIDER, DEPLOY_SA, RUNTIME_SA, BUILD_SA)는 그대로.

## 5. 4단계 — 환경을 나누는 배포 워크플로 (PR #13)
`starter/workflows/deploy-envs.yml` 을 **그대로** `.github/workflows/deploy.yml` 로 복사:
```yaml
on:
  push:
    branches: [staging, main]
jobs:
  test:
    uses: ./.github/workflows/ci.yml          # 배포 전에 3강의 CI 테스트를 불러 돌림 (workflow_call)
  deploy:
    needs: test                               # 테스트 통과해야 배포
    environment: ${{ github.ref_name == 'main' && 'production' || 'staging' }}
    steps:
      ...
      - uses: google-github-actions/deploy-cloudrun@v3
        with:
          service: ${{ vars.SERVICE }}        # 환경 변수에서 서비스 이름을 읽음
          env_vars: |
            COMMIT_SHA=${{ github.sha }}
            ENV=${{ vars.ENV }}
```
- 브랜치 `staging` 을 main(`7eb6ef2`)에서 만들어 push → `envs` 브랜치에서 워크플로 교체 → PR #13 (**base: staging**) → CI 통과.

## 6. 5단계 — staging 에 머지 (PR #13)
| 항목 | 값 |
| --- | --- |
| 머지 커밋 | `edd54a5` (staging 브랜치, 로컬 `--no-ff` 머지 → noreply 작성자 유지) |
| deploy 실행 | [47242852876](https://github.com/SeGwonKIM/friend-agent/actions/runs/47242852876): `test / test` success → `deploy` success (**staging 환경**) |
| staging `/version` | commit `edd54a5…`, revision `friend-agent-staging-00002-6pc` |
| production `/version` | commit `7eb6ef2…`, revision `friend-agent-00018-96v` — **그대로** |
| envs 브랜치 | 원격·로컬 삭제 |

> 이때 GitHub Actions 장애(githubstatus: 01:00 UTC~ "Actions 실행 시작 지연")로 push 후 실행이 **약 10분 늦게** 만들어졌습니다. 워크플로 문제가 아니라 GitHub 쪽 지연이라, 실행이 생길 때까지 기다린 뒤 확인했습니다.

## 7. 6단계 — main 에 머지하고 production 배포 승인
| 항목 | 값 |
| --- | --- |
| PR | [#14 "staging 변경을 production 에 반영"](https://github.com/SeGwonKIM/friend-agent/pull/14) (base `main` ← head `staging`) |
| PR CI | `ci` [47243408495](https://github.com/SeGwonKIM/friend-agent/actions/runs/47243408495) success |
| 머지 | `ea53f46` (로컬 `--no-ff`, **staging 브랜치는 지우지 않음** — 앞으로도 모든 변경이 staging 을 거쳐 main 으로 감) |
| deploy 실행 | [47243590249](https://github.com/SeGwonKIM/friend-agent/actions/runs/47243590249): `test / test` success(25초) → `deploy` **"production waiting for review"** 에서 멈춤 |
| 승인 | 사용자가 GitHub 화면에서 직접 Review deployments → **production 체크** → Approve and deploy (에이전트는 누르지 않음, Start all waiting jobs 도 누르지 않음) |

### 승인에서 한 번 막힌 부분
첫 승인 시도 뒤 8분이 지나도 계속 `Waiting` 이었습니다. Review deployments 창에서 **production 체크박스를 켜야 Approve and deploy 버튼이 활성화**되는데, 이 체크가 빠졌던 것으로 보입니다. 창을 다시 열어 체크 → 승인하자 바로 `deploy` 가 "운영 환경으로 배포 중" 으로 바뀌었습니다.

### 배포 후 확인
| 확인 | production (`friend-agent`) | staging (`friend-agent-staging`) |
| --- | --- | --- |
| `/version` commit | `ea53f46…` (main 머지 커밋) | `edd54a5…` |
| revision | `friend-agent-00019-4wh` | `friend-agent-staging-00002-6pc` |
| env | **`production`** (전에는 `local`) | `staging` |
| 화면 배너 | 없음 ("테스트 환경" 0건) | "테스트 환경 (staging)" |
| `/api/config` `show_turn_panel` | **`false`** — 개발용 "이번 턴" 패널이 사용자에게 안 나감 | `true` |
| 키 | `llm-api-key` | `llm-api-key-staging` |

- 두 commit SHA 가 다른 이유: main 에 머지하면 staging 의 커밋을 합치는 **새 머지 커밋**이 생기기 때문. 코드 내용은 같음 (`git diff edd54a5 ea53f46` = 변경 없음).
- 이번 배포로 production 에 처음 `ENV=production` 이 들어감 → 1202 때부터 `env=local` 로 떠 있던 production 이 제 이름을 갖게 됨.

## 8. 강의 명령과 다르게 한 부분
| 강의 | 이번 실습 | 이유 |
| --- | --- | --- |
| 콘솔에서 시크릿 만들기 | 앱 터미널에서 [make_staging_secret.ps1](make_staging_secret.ps1) | Chrome 콘솔 계정이 다른 계정이라 실습 프로젝트에 만들 수 없었음. 키는 사용자가 직접 입력 |
| `gh api` / `gh variable set` | GitHub 설정 화면(Chrome) | `gh` CLI 미설치 |
| `gh pr create` | Chrome compare 화면 | 〃 |
| `gh pr merge --merge [--delete-branch]` | 로컬 `git merge --no-ff` + push | noreply 커밋 작성자 유지. staging→main 머지 때는 **staging 브랜치를 지우지 않음** |
| `gh run watch` | GitHub API 폴링 (Actions 장애로 대기 시간을 늘림) | |
| `--project` 생략 | 모든 gcloud 명령에 `--project friend-agent-course-516304` | 다른 프로젝트에 잘못 만드는 일 방지 |

## 9. 객관식 퀴즈
**Q.** `staging` 브랜치에 머지한 변경이 `friend-agent-staging` 에만 배포되고 `friend-agent` 에는 배포되지 않은 이유로 가장 알맞은 것은?
**정답: 3번** — 배포 작업이 staging 환경으로 실행되어 그 환경의 SERVICE 변수를 쓰기 때문이다.
- 워크플로의 `environment:` 식이 브랜치가 `main` 이 아니면 `staging` 을 고르고, `service: ${{ vars.SERVICE }}` 는 그 환경의 변수(`friend-agent-staging`)를 읽음. 5단계 실행에서 GitHub 배포 기록도 `env=staging ref=staging` 으로 확인.
- (1번: 만든 순서와 무관 / 2번: staging 에도 `test` 작업이 돌았음 / 4번: 승인 대기는 production 환경으로 실행될 때만 생김)

## 10. 현재 상태와 다음 강
- 브랜치: `main` = `ea53f46`, `staging` = `edd54a5` (둘 다 원격에 유지), 열린 PR 없음
- 워크플로: `ci.yml`(PR·배포 전 테스트), `deploy.yml`(staging/main 푸시 → 환경별 배포), `hello.yml`
- Cloud Run: `friend-agent`(production, 승인 필요) / `friend-agent-staging`(자동, 최대 1)
- 앞으로의 흐름: 작업 브랜치 → PR(base **staging**) → CI → staging 머지 → staging 에서 직접 써 보기 → staging→main PR → CI → 머지 → **승인** → production
- 아직 남은 빈틈: CI 가 실패해도 머지 버튼은 눌림 → 다음 5강 "브랜치 보호"에서 막음
