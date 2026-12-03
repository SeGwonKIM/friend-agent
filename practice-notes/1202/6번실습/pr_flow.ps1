# 6강용 도우미: 브랜치 커밋을 PR로 올리거나, PR을 noreply 작성자로 머지하고 배포를 지켜본다.
# 사용법:
#   .\pr_flow.ps1 push  <브랜치>                     # 현재 브랜치 푸시
#   .\pr_flow.ps1 merge <브랜치> <PR번호> "<PR 제목>"  # main에 --no-ff 머지 → 푸시 → deploy 실행 지켜보기 → 브랜치 삭제
param([string]$Action, [string]$Branch, [int]$Pr, [string]$Title)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$repoDir = "C:\ai-aigent\1130-AI 서비스 인 프로덕션_Agt2\실습\friend-agent-template"
$watch = "C:\ai-aigent\1202-AI 서비스 인 프로덕션_Agt2\실습\3번실습\run_watch.py"
Set-Location $repoDir

if ($Action -eq "push") {
    git push -u origin $Branch 2>&1 | Select-Object -Last 1
}
elseif ($Action -eq "merge") {
    git switch main 2>&1 | Out-Null
    git pull 2>&1 | Out-Null
    git merge --no-ff $Branch -m "Merge pull request #$Pr from SeGwonKIM/$Branch" -m $Title 2>&1 | Select-Object -Last 1
    git push origin main 2>&1 | Select-Object -Last 1
    $sha = (git rev-parse HEAD)
    "머지 커밋: $sha"
    "머지 시각(UTC): $((Get-Date).ToUniversalTime().ToString('HH:mm:ss'))"
    $out = "$env:TEMP\pr_flow_watch.txt"
    python -I $watch SeGwonKIM/friend-agent $sha.Substring(0, 7) push 2>&1 | Out-File -Encoding utf8 $out
    Get-Content $out -Encoding utf8 | Select-Object -Last 14
    git push origin --delete $Branch 2>&1 | Select-Object -Last 1
    git branch -D $Branch 2>&1 | Out-Null
}
