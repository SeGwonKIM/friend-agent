# 4강: GitHub Actions에 배포 권한 주기 (docs/wif-setup.md 0~4단계, PowerShell 버전)
# - 키 파일을 만들지 않는다 (keys create 없음)
# - Owner/Editor 같은 기본 역할을 주지 않는다
# - 삭제 명령 없음
# 이미 있는 계정·풀·공급자는 만들기를 건너뛰고, 권한 연결은 다시 실행해도 결과가 같다.

$ErrorActionPreference = "Stop"
$PROJECT_ID = "friend-agent-course-516304"
$PROJECT_NUMBER = (gcloud projects describe $PROJECT_ID --format "value(projectNumber)")
$REPO = "SeGwonKIM/friend-agent"   # GitHub 화면의 대소문자 그대로
$RUNTIME = "friend-agent-runtime@$PROJECT_ID.iam.gserviceaccount.com"
$BUILDER = "friend-agent-builder@$PROJECT_ID.iam.gserviceaccount.com"
$DEPLOYER = "github-deployer@$PROJECT_ID.iam.gserviceaccount.com"

function Step($t) { Write-Host "`n▶ $t" -ForegroundColor Cyan }
function Run { & gcloud @args; if ($LASTEXITCODE -ne 0) { throw "실패: gcloud $args" } }
function SaExists($email) { gcloud iam service-accounts describe $email --project $PROJECT_ID --format "value(email)" 2>$null; return ($LASTEXITCODE -eq 0) }
function WaitSa($email) { for ($i = 0; $i -lt 12; $i++) { if (SaExists $email) { return }; Start-Sleep 5 }; throw "계정이 보이지 않음: $email" }

Step "0. WIF용 API 네 개 켜기 (이미 켜진 것은 그대로)"
Run services enable iam.googleapis.com cloudresourcemanager.googleapis.com iamcredentials.googleapis.com sts.googleapis.com --project $PROJECT_ID

Step "1-a. 런타임 서비스 계정 friend-agent-runtime 만들기"
if (-not (SaExists $RUNTIME)) { Run iam service-accounts create friend-agent-runtime --project $PROJECT_ID --display-name "friend-agent 실행용" } else { "이미 있음" }
WaitSa $RUNTIME

Step "1-b. 런타임 계정에 시크릿 llm-api-key 하나만 읽기 권한 (범위: 시크릿 1개)"
Run secrets add-iam-policy-binding llm-api-key --project $PROJECT_ID --member "serviceAccount:$RUNTIME" --role roles/secretmanager.secretAccessor --format "value(etag)"

Step "1-c. 빌드 서비스 계정 friend-agent-builder 만들기"
if (-not (SaExists $BUILDER)) { Run iam service-accounts create friend-agent-builder --project $PROJECT_ID --display-name "friend-agent 빌드용" } else { "이미 있음" }
WaitSa $BUILDER

Step "1-d. 빌드 계정에 roles/run.builder (범위: 프로젝트)"
Run projects add-iam-policy-binding $PROJECT_ID --member "serviceAccount:$BUILDER" --role roles/run.builder --condition None --format "value(etag)"

Step "2-a. 배포 서비스 계정 github-deployer 만들기"
if (-not (SaExists $DEPLOYER)) { Run iam service-accounts create github-deployer --project $PROJECT_ID --display-name "GitHub Actions 배포용" } else { "이미 있음" }
WaitSa $DEPLOYER

Step "2-b. 배포 계정에 roles/run.sourceDeveloper (범위: 프로젝트)"
Run projects add-iam-policy-binding $PROJECT_ID --member "serviceAccount:$DEPLOYER" --role roles/run.sourceDeveloper --condition None --format "value(etag)"

Step "2-c. 배포 계정에 roles/serviceusage.serviceUsageConsumer (범위: 프로젝트)"
Run projects add-iam-policy-binding $PROJECT_ID --member "serviceAccount:$DEPLOYER" --role roles/serviceusage.serviceUsageConsumer --condition None --format "value(etag)"

Step "2-d. 배포 계정이 런타임 계정을 지정할 수 있게 roles/iam.serviceAccountUser (범위: 런타임 계정 1개)"
Run iam service-accounts add-iam-policy-binding $RUNTIME --project $PROJECT_ID --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser --format "value(etag)"

Step "2-e. 배포 계정이 빌드 계정으로 빌드할 수 있게 roles/iam.serviceAccountUser (범위: 빌드 계정 1개)"
Run iam service-accounts add-iam-policy-binding $BUILDER --project $PROJECT_ID --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser --format "value(etag)"

Step "3-a. Workload Identity 풀 github 만들기"
gcloud iam workload-identity-pools describe github --project $PROJECT_ID --location global --format "value(name)" 2>$null
if ($LASTEXITCODE -ne 0) { Run iam workload-identity-pools create github --project $PROJECT_ID --location global --display-name "GitHub Actions" } else { "이미 있음" }

Step "3-b. 공급자 friend-agent-repo: GitHub Actions 토큰 중 저장소가 $REPO 인 것만 받음"
gcloud iam workload-identity-pools providers describe friend-agent-repo --project $PROJECT_ID --location global --workload-identity-pool github --format "value(name)" 2>$null
if ($LASTEXITCODE -ne 0) {
    Run iam workload-identity-pools providers create-oidc friend-agent-repo --project $PROJECT_ID --location global --workload-identity-pool github `
        --display-name "friend-agent 저장소" `
        --issuer-uri "https://token.actions.githubusercontent.com" `
        --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner" `
        --attribute-condition "assertion.repository=='$REPO'"
} else { "이미 있음" }

Step "4. 저장소 $REPO 에서 온 신원만 github-deployer로 행동 roles/iam.workloadIdentityUser (범위: 배포 계정 1개)"
Run iam service-accounts add-iam-policy-binding $DEPLOYER --project $PROJECT_ID --role roles/iam.workloadIdentityUser `
    --member "principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO" --format "value(etag)"

Step "완료. 저장소 변수에 넣을 값:"
$WIF_PROVIDER = (gcloud iam workload-identity-pools providers describe friend-agent-repo --project $PROJECT_ID --location global --workload-identity-pool github --format "value(name)")
"GCP_PROJECT_ID = $PROJECT_ID"
"WIF_PROVIDER   = $WIF_PROVIDER"
"DEPLOY_SA      = $DEPLOYER"
"RUNTIME_SA     = $RUNTIME"
"BUILD_SA       = $BUILDER"
