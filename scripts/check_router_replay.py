"""v2 배포 전 기준 확인: 트레이스에 남은 실제 도구 선택 모델 출력을 v1 방식과 v2 방식으로 읽어 비교한다(모델 호출 없음).

    python scripts/check_router_replay.py --since 2026-12-18T11:53 --tag simulated

기준(docs/improve/03-criteria-v2.md)
1. ②단계가 원인인 문제 트레이스(도구를 못 읽어 되묻기로 빠졌거나 도구가 사라짐)에서 v2 가 모델이 고른 도구를 살린다.
2. 원래 모양이 맞던 출력은 v1 과 v2 결과가 같다.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.router import CONFIDENCE_THRESHOLD, TOOLS, parse_choice  # noqa: E402


def parse_v1(data):
    """v1(고치기 전) 읽기 방식 그대로."""
    tools = []
    for t in data.get("tools") or []:
        if isinstance(t, dict) and t.get("name") in TOOLS:
            tools.append({"name": t["name"], "args": t.get("args") if isinstance(t.get("args"), dict) else {}})
    return tools, max(0.0, min(1.0, float(data.get("confidence", 0))))


def outcome(tools, confidence):
    clarify = confidence < CONFIDENCE_THRESHOLD
    return {"tools": [] if clarify else [t["name"] for t in tools], "clarify": clarify}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True)
    ap.add_argument("--until")
    ap.add_argument("--tag", default="", help="이 태그가 붙은 것만(비우면 전부)")
    args = ap.parse_args()
    from langfuse import Langfuse
    from app.config import load_dotenv
    load_dotenv(ROOT / ".env")
    kst = timezone(timedelta(hours=9))
    client = Langfuse()
    rows, cursor = [], None
    while True:
        r = client.api.observations.get_many(name="router-llm", fields="core,basic,io,trace_context", limit=200, cursor=cursor,
                                             from_start_time=datetime.fromisoformat(args.since).replace(tzinfo=kst),
                                             to_start_time=datetime.fromisoformat(args.until).replace(tzinfo=kst) if args.until else None).dict()
        rows += r["data"]
        cursor = (r.get("meta") or {}).get("cursor")
        if not cursor or not r["data"]:
            break
    if args.tag:
        rows = [o for o in rows if args.tag in (o.get("tags") or [])]

    same = changed = rescued = 0
    for o in rows:
        data = json.loads(o["output"])
        v1 = outcome(*parse_v1(data))
        tools, confidence, _, fixes = parse_choice(data)
        v2 = outcome(tools, confidence)
        if v1 == v2:
            same += 1
            continue
        changed += 1
        rescued += bool(v2["tools"]) and (v1["clarify"] or not v1["tools"])
        print(f"- trace {o['traceId'][:12]}: v1 {v1} → v2 {v2} ({'; '.join(fixes)})")
    print(f"출력 {len(rows)}개: 결과 같음 {same}, 달라짐 {changed}(그중 도구를 되살림 {rescued})")


if __name__ == "__main__":
    main()
