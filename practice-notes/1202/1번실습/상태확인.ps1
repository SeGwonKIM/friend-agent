# 1강 실습: 지금 배포 방식 확인 (읽기 전용 - 아무것도 바꾸지 않음)
# 실행: PowerShell에서  .\상태확인.ps1

$repo = "C:\ai-aigent\1130-AI 서비스 인 프로덕션_Agt2\실습\friend-agent-template"
$region = "us-central1"

Write-Host "`n== 1. gcloud 설정 ==" -ForegroundColor Cyan
gcloud config list

Write-Host "`n== 2. 저장소 주소와 커밋 안 된 변경 ==" -ForegroundColor Cyan
Push-Location $repo
git remote -v
git log --oneline -5
git status --short
Write-Host "(.github/workflows 존재 여부: $(Test-Path .github\workflows))"
Pop-Location

Write-Host "`n== 3. 서비스 URL과 현재 리비전 ==" -ForegroundColor Cyan
$info = gcloud run services describe friend-agent --region $region --format "value(status.url,status.latestReadyRevisionName)"
$info
$url = ($info -split "\s+")[0]

Write-Host "`n== 4. 최근 리비전과 만든 주체 ==" -ForegroundColor Cyan
gcloud run revisions list --service friend-agent --region $region --limit 5 `
  --format "table(metadata.name,metadata.creationTimestamp,metadata.annotations.'serving.knative.dev/creator')"

Write-Host "`n== 5. 시크릿 ==" -ForegroundColor Cyan
gcloud secrets describe llm-api-key --format "value(name)"

Write-Host "`n== 6. /health, /version 응답 ==" -ForegroundColor Cyan
foreach ($p in "/health", "/version") {
    try { $r = Invoke-WebRequest "$url$p" -TimeoutSec 60; "$p $($r.StatusCode) $($r.Content)" }
    catch { "$p 실패: $($_.Exception.Message)" }
}
