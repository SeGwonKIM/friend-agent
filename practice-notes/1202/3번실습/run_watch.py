"""gh run watch 대신 쓰는 스크립트 (GitHub CLI 없이, 공개 저장소 공개 API만 사용).
사용법: python run_watch.py <owner/repo> <커밋 SHA 앞자리> [이벤트 이름] [워크플로 이름]
그 커밋으로 시작된 워크플로 실행이 끝날 때까지 기다린 뒤, 단계별 결과를 보여 준다.
(같은 커밋·이벤트로 여러 워크플로가 돌 때는 워크플로 이름(예: ci)으로 고른다)
"""
import json
import sys
import time
import urllib.request

repo, sha = sys.argv[1], sys.argv[2]
event = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else None
workflow = sys.argv[4] if len(sys.argv) > 4 else None
API = f"https://api.github.com/repos/{repo}"


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "run-watch"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


deadline = time.time() + 300
run = None
while time.time() < deadline:
    runs = get(f"{API}/actions/runs?per_page=20")["workflow_runs"]
    found = [r for r in runs if r["head_sha"].startswith(sha) and (event is None or r["event"] == event)
             and (workflow is None or r["name"] == workflow)]
    if found:
        run = found[0]
        print(f"실행 {run['id']} [{run['event']}] 상태={run['status']} 결과={run['conclusion']}", flush=True)
        if run["status"] == "completed":
            break
    else:
        print("아직 실행이 없음, 기다리는 중...", flush=True)
    time.sleep(15)

if not run or run["status"] != "completed":
    sys.exit("5분 안에 끝나지 않았습니다.")

print(f"\n워크플로: {run['name']}  브랜치: {run['head_branch']}  이벤트: {run['event']}")
print(f"결과: {run['conclusion']}  주소: {run['html_url']}")
for job in get(run["jobs_url"])["jobs"]:
    print(f"\n작업 '{job['name']}' → {job['conclusion']}")
    for s in job["steps"]:
        print(f"  {s['number']:>2}. {s['name']:<28} {s['conclusion']}")
