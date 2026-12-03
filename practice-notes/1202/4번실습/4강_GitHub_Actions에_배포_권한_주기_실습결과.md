# 4강. GitHub Actions에 배포 권한 주기 — 실습 결과와 설명

- 과정: 모두의연구소 「AI 서비스 인 프로덕션_Agt2」
- 단원: 4. GitHub Actions로 자동 배포하기
- 원본: `4. GitHub Actions에 배포 권한 주기 _ 모두의연구소.mhtml` (steps/32159, 객관식 1개 + 주관식 1개)
- 실습일: 2026-12-03
- 프로젝트: `friend-agent-course-516304` (번호 211227595785) / 저장소: `SeGwonKIM/friend-agent`

> 이번 강은 **Google Cloud에 계정과 권한을 실제로 만드는** 강입니다. 실행 전에 강의의 점검 목록으로 명령을 검사했고, 사용자 승인을 받은 뒤 실행했습니다.
> **지금 서비스는 바뀌지 않았습니다.** 리비전은 `friend-agent-00009-sxb`이고, 실행 계정도 아직 기본 Compute 계정입니다. 새 계정으로 바뀌는 것은 5강의 첫 자동 배포 때입니다.

---

## 1. 한 줄 요약

**"GitHub Actions가 발급한 토큰 가운데 내 저장소에서 온 것만 받는다"는 공급자를 만들고, 그렇게 들어온 신원에게 배포 서비스 계정을 쓸 권한을 준다.**
키 파일처럼 오래 남는 비밀은 GitHub에도 Google Cloud에도 저장하지 않습니다.

---

## 2. 배포 한 번에 일어나는 일 (강의 그림 요약)

```
러너 ──(1) OIDC 토큰 요청──▶ GitHub
러너 ◀─(2) 토큰 (서명: "SeGwonKIM/friend-agent 저장소의 워크플로")
러너 ──(3) 토큰 제출──▶ 공급자 friend-agent-repo
                         검사 ① GitHub이 서명했나? 저장소가 SeGwonKIM/friend-agent 인가?
러너 ◀─(4) 연동 토큰 (federated token)
러너 ──(5) "github-deployer로 행동하겠다"──▶ Google Cloud IAM
                         검사 ② github-deployer에 이 저장소 신원의 workloadIdentityUser 연결이 있나?
러너 ◀─(6) 액세스 토큰 (1시간짜리)
러너 ──(7) 배포 (github-deployer의 역할만큼만)──▶ Cloud Run
```

**검사가 두 번인 이유:** ① 공급자 조건은 "**들어올 수 있나**", ② 권한 연결은 "**들어온 신원이 어느 계정을 쓸 수 있나**". 그래서 저장소 이름이 **두 곳**에 들어갑니다.

---

## 3. 시작 전 상태 (조회)

| 확인 | 결과 |
|---|---|
| 서비스 계정 | 기본 Compute 계정 `211227595785-compute@…` 하나뿐 |
| WIF 풀 | 없음 |
| API | `iam`, `iamcredentials`는 켜져 있음 / `cloudresourcemanager`, `sts`는 꺼져 있음 → 0단계에서 켬 |
| 기본 Compute 계정의 프로젝트 역할 | `roles/run.builder`뿐. **Editor가 붙어 있지 않음** (강의가 걱정한 경우는 아님) |
| 시크릿 `llm-api-key` 읽기 | 기본 Compute 계정만 |

---

## 4. 실행 전 점검 (강의 점검 목록)

실행할 명령을 `wif_setup.ps1`로 만든 뒤, 주석을 뺀 실제 명령만 자동으로 검사했습니다.

| 확인할 것 | 결과 |
|---|---|
| 서비스 계정 키 파일(JSON)을 만드는가 (`keys create`) | ✅ 없음 |
| Owner, Editor 같은 기본 역할을 주는가 | ✅ 없음 |
| 권한 범위가 역할 표와 같은가 | ✅ 아래 표 참고 |
| 템플릿과 다른 액션 버전을 쓰는가 | ✅ 해당 없음 (워크플로는 5강에서 템플릿 그대로) |
| 무언가를 삭제하는가 | ✅ 없음 |

**주는 역할 7개 (스크립트에서 뽑은 것):**

| 역할 | 누구에게 | 범위 |
|---|---|---|
| `secretmanager.secretAccessor` | friend-agent-runtime | **시크릿 `llm-api-key` 하나** |
| `run.builder` | friend-agent-builder | 프로젝트 |
| `run.sourceDeveloper` | github-deployer | 프로젝트 |
| `serviceusage.serviceUsageConsumer` | github-deployer | 프로젝트 |
| `iam.serviceAccountUser` | github-deployer | **friend-agent-runtime 계정 하나** |
| `iam.serviceAccountUser` | github-deployer | **friend-agent-builder 계정 하나** |
| `iam.workloadIdentityUser` | 저장소 `SeGwonKIM/friend-agent`에서 온 신원 | **github-deployer 계정 하나** |

👉 프로젝트 전체에 거는 역할은 강의 기준대로 **`run.builder`, `run.sourceDeveloper`, `serviceusage.serviceUsageConsumer` 세 개뿐**입니다.

---

## 5. 실행 결과 (`wif_setup.ps1`)

| 단계 | 만든 것 / 준 것 | 결과 |
|---|---|---|
| 0 | WIF용 API 4개 켜기 | ✅ |
| 1-a | 런타임 계정 `friend-agent-runtime` ("friend-agent 실행용") | ✅ Created |
| 1-b | 런타임 계정 → 시크릿 `llm-api-key` 읽기 | ✅ |
| 1-c | 빌드 계정 `friend-agent-builder` ("friend-agent 빌드용") | ✅ Created |
| 1-d | 빌드 계정 → `run.builder` | ✅ |
| 2-a | 배포 계정 `github-deployer` ("GitHub Actions 배포용") | ✅ Created |
| 2-b, 2-c | 배포 계정 → `run.sourceDeveloper`, `serviceUsageConsumer` | ✅ |
| 2-d, 2-e | 배포 계정 → 런타임·빌드 계정의 `serviceAccountUser` | ✅ |
| 3-a | 풀 `github` ("GitHub Actions") | ✅ Created |
| 3-b | 공급자 `friend-agent-repo` ("friend-agent 저장소") | ✅ Created |
| 4 | 저장소 신원 → `github-deployer`의 `workloadIdentityUser` | ✅ |

### 공급자 설정 내용

| 항목 | 값 | 뜻 |
|---|---|---|
| issuer-uri | `https://token.actions.githubusercontent.com` | **GitHub Actions가 서명한 토큰만** |
| attribute-mapping | `google.subject=assertion.sub`, `attribute.repository=assertion.repository`, `attribute.repository_owner=assertion.repository_owner` | 토큰 안의 저장소 정보를 Google Cloud 속성으로 옮김 |
| **attribute-condition** | **`assertion.repository=='SeGwonKIM/friend-agent'`** | **이 저장소 하나만** (대소문자 구분) |

---

## 6. 확인 (문서 8단계, 명령으로)

| 확인 | 결과 |
|---|---|
| 공급자 속성 조건 | `assertion.repository=='SeGwonKIM/friend-agent'`, 상태 **ACTIVE** ✅ |
| 세 계정의 키 탭 (사용자 키) | `github-deployer` 0개, `friend-agent-runtime` 0개, `friend-agent-builder` 0개 ✅ |
| `github-deployer`의 프로젝트 역할 | `run.sourceDeveloper`, `serviceusage.serviceUsageConsumer` **두 개뿐**, Owner·Editor 없음 ✅ |
| `friend-agent-builder`의 프로젝트 역할 | `run.builder` ✅ |
| `friend-agent-runtime` 계정의 권한 | `github-deployer`만 `serviceAccountUser` ✅ |
| `friend-agent-builder` 계정의 권한 | `github-deployer`만 `serviceAccountUser` ✅ |
| `github-deployer` 계정의 권한 | `principalSet://…/workloadIdentityPools/github/attribute.repository/SeGwonKIM/friend-agent` 만 `workloadIdentityUser` ✅ |
| 시크릿 `llm-api-key` 읽기 | 기본 Compute 계정 + **friend-agent-runtime** ✅ (2강에서 걱정한 "새 실행 계정이 키를 못 읽는" 문제 해결) |
| 지금 서비스 | 리비전 `friend-agent-00009-sxb`, 실행 계정 기본 Compute (변화 없음) |

> 콘솔에서 직접 보려면: IAM 및 관리자 > **워크로드 아이덴티티 제휴** > `GitHub Actions` > 공급업체 탭 > `friend-agent 저장소` 연필 버튼 → 속성 조건 확인 후 **취소**.
> IAM 및 관리자 > **서비스 계정** > 각 계정 > **키** 탭이 비어 있음. IAM 및 관리자 > **IAM** > `github-deployer` 역할 2개.

> **기본 Compute 계정의 시크릿 읽기 권한은 아직 남아 있습니다.** 강의는 이 권한을 **5강(섹션 5)에서 회수**합니다. 지금 서비스가 그 계정으로 돌고 있어서, 자동 배포로 실행 계정이 바뀐 뒤에 회수해야 서비스가 끊기지 않습니다.

---

## 7. GitHub 저장소 변수 5개

`gh` CLI가 없어서 GitHub 웹 **Settings > Secrets and variables > Actions > Variables** 에서 넣었습니다.
모두 **비밀이 아니므로 Secrets가 아니라 Variables**에 넣었습니다. 키 파일이 없으니 숨길 값도 없습니다.

| 변수 | 값 |
|---|---|
| `GCP_PROJECT_ID` | `friend-agent-course-516304` |
| `WIF_PROVIDER` | `projects/211227595785/locations/global/workloadIdentityPools/github/providers/friend-agent-repo` |
| `DEPLOY_SA` | `github-deployer@friend-agent-course-516304.iam.gserviceaccount.com` |
| `RUNTIME_SA` | `friend-agent-runtime@friend-agent-course-516304.iam.gserviceaccount.com` |
| `BUILD_SA` | `friend-agent-builder@friend-agent-course-516304.iam.gserviceaccount.com` |

`deploy.yml`에서 이 값들을 쓰는 곳:
- `auth` 단계: `workload_identity_provider: ${{ vars.WIF_PROVIDER }}`, `service_account: ${{ vars.DEPLOY_SA }}`
- `deploy` 단계: `project_id: ${{ vars.GCP_PROJECT_ID }}`, `--service-account=${{ vars.RUNTIME_SA }}`, `--build-service-account=…/${{ vars.BUILD_SA }}`

> **IAM 변경 전파 지연:** 풀·공급자·권한 연결은 적용까지 보통 몇 분, 길면 7분 넘게 걸립니다. 5강의 첫 배포에서 인증 오류가 나면 몇 분 기다렸다 다시 실행하고, 그래도 안 되면 오류에 나온 계정·저장소 이름을 위 값과 비교합니다.

---

## 8. 왜 계정을 셋으로 나누나 (최소 권한 원칙)

| 계정 | 언제 쓰이나 | 필요한 권한 | 합치면 생기는 문제 |
|---|---|---|---|
| `friend-agent-runtime` | 서비스가 요청을 처리하는 **내내** | 시크릿 하나 읽기 | 배포 권한까지 있으면, 인터넷에 열린 서비스가 뚫렸을 때 **새 버전 배포까지** 가능 |
| `github-deployer` | 머지할 때 **몇 분** | 소스 배포, API 사용, 두 계정 지정 | 시크릿 권한까지 있으면, 워크플로 **한 줄 추가로 LLM API 키를 꺼낼 수 있음** |
| `friend-agent-builder` | 소스 빌드 중 | `run.builder` | 기본 Compute 계정으로 빌드하면 그 계정이 Editor일 경우 배포 계정이 **사실상 Editor** |

---

## 9. 퀴즈 풀이

### Q1 (객관식). 공급자 규칙을 내 저장소 하나가 아니라 내 GitHub 계정(예: jisu) 전체로 걸었다면?

**정답: 1번. jisu 계정의 모든 저장소가 배포할 수 있게 된다**
- 조건이 `assertion.repository_owner=='jisu'`라면 그 계정의 **어떤 저장소의 어떤 워크플로든** 토큰이 통과합니다. 연습용·남의 기여를 받는 저장소에서도 내 Cloud Run에 배포할 수 있게 됩니다.
- 2번: "내 계정의 저장소"라도 저장소마다 워크플로·협업자가 다릅니다. 하나가 뚫리면 전부 뚫립니다.
- 3번: 조건만 넓을 뿐 공급자는 잘 만들어집니다. 그래서 더 위험합니다.
- 4번: GitHub 전체는 **조건이 아예 없을 때**입니다 (`docs/wif-setup.md` 3단계 설명).
- 내 설정은 `assertion.repository=='SeGwonKIM/friend-agent'`로 **저장소 하나**입니다.

### Q2 (주관식). `github-deployer`와 `friend-agent-runtime`을 하나로 합쳤다면 무엇이 달라질지, 그림의 두 줄을 근거로 (300자 이내)

**내 답안 (약 260자):**
> 그림의 위쪽 줄(배포)과 아래쪽 줄(실행)이 한 계정으로 합쳐지면, 인터넷에서 요청을 받는 서비스가 배포 권한(소스 배포, 다른 계정 지정)까지 갖게 된다. 서비스에 취약점이 생기면 공격자가 새 버전을 배포할 수 있다. 반대로 배포에 쓰는 계정이 시크릿 읽기 권한을 갖게 되므로, 워크플로 파일에 한 줄만 추가해도 LLM API 키를 꺼낼 수 있다. 계정을 나누면 실행 중에는 시크릿 하나만, 배포 중에는 배포 권한만 몇 분 쓰여서, 한쪽이 새도 피해가 그 일에 필요한 권한까지로 줄어든다(최소 권한 원칙).

---

## 10. 복습 체크리스트

- [ ] 러너가 키 파일 없이 배포 권한을 얻는 7단계를 순서대로 말할 수 있다
- [ ] 공급자 조건(검사 ①)과 권한 연결(검사 ②)이 각각 무엇을 막는지 말할 수 있다
- [ ] 서비스 계정 세 개의 역할과 나누는 이유를 말할 수 있다
- [ ] 프로젝트 전체에 거는 역할 3개와 계정 하나에만 거는 역할을 구분할 수 있다
- [ ] 저장소 변수를 Secrets가 아니라 Variables에 넣는 이유를 안다
- [ ] 권한 오류가 났을 때 더 넓은 역할부터 주면 안 되는 이유를 안다

---

## 11. 이 폴더의 파일

| 파일 | 내용 |
|---|---|
| `wif_setup.ps1` | 0~4단계 PowerShell 스크립트. 이미 있는 계정·풀·공급자는 건너뛰므로 다시 실행해도 안전 |

## 12. 다음 강(5강) 준비

1. `starter/workflows/deploy.yml`을 `.github/workflows/deploy.yml`로 복사해 **PR → 머지**하면 첫 자동 배포가 일어납니다. **이번에는 실제로 사용자에게 나갑니다.**
2. 확인할 것: 워크플로 실행 로그 → 새 리비전(만든 주체 `github-deployer`, 실행 계정 `friend-agent-runtime`) → `/version`의 `commit`이 **머지 커밋 해시**로 바뀌는지.
3. 배포가 정상인 것을 확인한 뒤 **기본 Compute 계정의 시크릿 읽기 권한을 회수**합니다 (강의 섹션 5).
4. 되돌릴 기준 리비전: `friend-agent-00009-sxb`.
