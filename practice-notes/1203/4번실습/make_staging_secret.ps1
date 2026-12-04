# staging 용 LLM API 키를 Secret Manager 시크릿으로 만든다.
# - 키는 화면에 보이지 않게 입력받고(별표), 명령 기록에도 남지 않는다.
# - 줄바꿈 없이 임시 파일에 써서 gcloud 에 넘기고, 끝나면 임시 파일을 지운다.
# - 시크릿이 이미 있으면 새 버전으로 추가한다.
# 사용법: .\make_staging_secret.ps1   (키 입력 칸이 나오면 붙여 넣고 Enter)
param(
    [string]$Name = "llm-api-key-staging",
    [string]$Project = "friend-agent-course-516304"
)

$sec = Read-Host "staging 용 API 키를 붙여 넣고 Enter (화면에는 * 로만 보임)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr).Trim()
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
if (-not $plain) { Write-Host "입력이 비어 있어 중단합니다."; exit 1 }
Write-Host ("입력 길이: {0}자" -f $plain.Length)

$tmp = [IO.Path]::GetTempFileName()
try {
    [IO.File]::WriteAllText($tmp, $plain)   # UTF-8(BOM 없음), 끝 줄바꿈 없음
    $plain = $null
    gcloud secrets describe $Name --project $Project *> $null
    if ($LASTEXITCODE -eq 0) {
        gcloud secrets versions add $Name --project $Project --data-file=$tmp
    } else {
        gcloud secrets create $Name --project $Project --replication-policy automatic --data-file=$tmp
    }
} finally {
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
}
