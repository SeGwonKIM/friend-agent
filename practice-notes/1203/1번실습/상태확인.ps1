# 1203 1강: CI·staging 을 붙이기 전 현재 상태를 읽기 전용으로 확인한다. (아무것도 만들거나 바꾸지 않음)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$repoDir = "C:\ai-aigent\1130-AI 서비스 인 프로덕션_Agt2\실습\friend-agent-template"
$repo    = "SeGwonKIM/friend-agent"
$project = "friend-agent-course-516304"

Write-Output "== 1. 로컬 저장소 =="
git -C $repoDir status -sb | Select-Object -First 1
git -C $repoDir log --oneline -1

Write-Output "`n== 2. 테스트 파일과 로컬 실행 (fake LLM, 메모리 저장소) =="
git -C $repoDir ls-files tests
Push-Location $repoDir
& .\.venv\Scripts\python.exe -m pytest -q 2>&1 | Select-Object -Last 3
Pop-Location

Write-Output "`n== 3. 워크플로 (PR 때 테스트를 돌리는 CI가 있는가) =="
Get-ChildItem "$repoDir\.github\workflows" | ForEach-Object {
    $on = (Select-String -Path $_.FullName -Pattern "^\s{2}(push|pull_request|workflow_dispatch):" | ForEach-Object { $_.Matches[0].Groups[1].Value }) -join ","
    $pytest = if (Select-String -Path $_.FullName -Pattern "pytest" -Quiet) { "pytest 실행" } else { "pytest 없음" }
    "{0,-12} 트리거={1,-32} {2}" -f $_.Name, $on, $pytest
}

Write-Output "`n== 4. GitHub: main 브랜치 보호, 환경(environments) =="
try {
    $b = Invoke-RestMethod "https://api.github.com/repos/$repo/branches/main"
    "main protected = $($b.protected)"
    $e = Invoke-RestMethod "https://api.github.com/repos/$repo/environments"
    "environments 개수 = $($e.total_count)  $(($e.environments | ForEach-Object name) -join ', ')"
} catch { "GitHub API 조회 실패: $($_.Exception.Message)" }

Write-Output "`n== 5. Cloud Run 서비스 (staging 이 따로 있는가) =="
gcloud run services list --project $project --region us-central1 --format "table(metadata.name,status.url,status.traffic[0].revisionName)" 2>&1
