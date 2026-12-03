# Windows PowerShell 에서 'pytest -q' 와 'TZ=UTC pytest -q' 를 비교한다.
# 강의의 TZ=UTC 는 macOS/Linux 방식이지만, Windows 의 Python 도 TZ 환경변수(UTC0 형식)를 읽는다.
# 코드는 바꾸지 않고 지금 작업 트리 그대로 두 번 실행만 한다.
# 사용법: .\tz_compare.ps1 [테스트 경로]   (기본: 전체)
param([string]$Target = "")
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$repoDir = "C:\ai-aigent\1130-AI 서비스 인 프로덕션_Agt2\실습\friend-agent-template"
Set-Location $repoDir
$py = ".\.venv\Scripts\python.exe"
$args_ = @("-m", "pytest", "-q") + $(if ($Target) { @($Target) } else { @() })

"=== 로컬 시간대(한국)  : " + (& $py -c "import datetime;print(datetime.datetime.now().astimezone().tzname())")
& $py @args_ 2>&1 | Select-String -Pattern "^FAILED|passed|failed" | ForEach-Object { $_.Line }

$old = $env:TZ
$env:TZ = "UTC0"
try {
    "=== 서버와 같은 UTC    : " + (& $py -c "import datetime;print(datetime.datetime.now().astimezone().tzname())")
    & $py @args_ 2>&1 | Select-String -Pattern "^>|^E  |^FAILED|passed|failed" | ForEach-Object { $_.Line }
} finally {
    if ($null -eq $old) { Remove-Item Env:TZ -ErrorAction SilentlyContinue } else { $env:TZ = $old }
}
