"""Langfuse 트레이스와 피드백을 읽어 문제 후보를 센다(15강 2단계 '찾기').

👎(별로예요)는 어느 트레이스부터 읽을지 정하는 데 쓰고, 같은 현상이 몇 번인지는 전체 트레이스에서 센다.
사용자 행동에서 읽는 암묵적 피드백(정정, 같은 질문 다시 하기)도 함께 센다.

    python scripts/analyze_traces.py --since 2026-12-18T11:50 --tag simulated
    python scripts/analyze_traces.py --since 2026-12-18T15:00 --tag verify --by-version

결과(대화 원문 포함)는 .local/analysis/ 에 저장한다. 표만 화면에 찍는다.
"""
import argparse
import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FIELDS = "core,basic,io,model,usage,metrics,trace_context"
CORRECTION = re.compile(r"아니[,. ]|그게 아니라|그거 말고|아니요|말고[ ,]|다시 (물어|말해|알려)|내 말은|질문에 답|대답 안|못 알아")
POLITE_END = re.compile(r"(요|니다|세요|죠)[.!?~ ]*$")
SENT_SPLIT = re.compile(r"(?<=[.!?~])\s+|\n+")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
SLOW_S = 6.0
# 할 수 있는 기능(날씨, 미세먼지, 공휴일, 약속)을 '못 한다'고 답하는 표현
DENY = re.compile(r"확인할 수(가|는)? 없|확인해 ?줄 수(가|는)? 없|알 수(가|는)? 없|알려 ?줄 수(가|는)? 없|제공할 수(가|는)? 없|"
                  r"기억하지 못|기억 ?못 해|기억해 ?두지 못|기억할 수(가|는)? 없|정확(하게|히)는? (모르|확인)|모르겠|잘 몰라")
CAPABILITY = re.compile(r"날씨|비 ?(와|오|올)|기온|추워|더워|미세먼지|공기|황사|마스크|공휴일|연휴|휴일|쉬는 날|약속|알림|리마인드|알려 ?줘|알려줄")


def fetch(client, since, until=None):
    rows, cursor = [], None
    while True:
        r = client.api.observations.get_many(fields=FIELDS, limit=500, cursor=cursor, from_start_time=since,
                                             to_start_time=until)
        d = r.dict()
        for o in d["data"]:
            for k in ("input", "output"):
                o[k] = loads(o.get(k))
        rows += d["data"]
        cursor = (d.get("meta") or {}).get("cursor")
        if not cursor or not d["data"]:
            return rows


def loads(value):
    """입출력은 문자열로 온다. JSON 이면 풀어서 돌려준다."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def scores(client, since):
    out, cursor = defaultdict(list), None
    while True:
        r = client.api.scores.get_many(name="user-feedback", from_timestamp=since, limit=100, cursor=cursor,
                                       fields="details,subject").dict()
        for s in r["data"]:
            subject = s.get("subject") or {}
            out[subject.get("traceId") or subject.get("id")].append(s)
        cursor = (r.get("meta") or {}).get("cursor") if r["data"] else None
        if not cursor:
            return out


def text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return value.get("content") or json.dumps(value, ensure_ascii=False)
    return json.dumps(value, ensure_ascii=False) if value is not None else ""


def sentences(reply):
    return [s for s in SENT_SPLIT.split(reply.strip()) if s.strip()]


def build_turns(obs, feedback):
    by_trace = defaultdict(list)
    for o in obs:
        by_trace[o["traceId"]].append(o)
    turns = []
    for tid, items in by_trace.items():
        root = next((o for o in items if o.get("isRootObservation") or o.get("parentObservationId") is None), None)
        if not root or root.get("name") != "chat-turn":
            continue
        gens = [o for o in items if o["type"] == "GENERATION"]
        reply_gen = next((o for o in gens if o["name"] == "reply"), None)
        router = next((o for o in items if o["name"] == "router"), None)
        r_out = (router or {}).get("output") or {}
        system = ""
        if reply_gen and isinstance(reply_gen.get("input"), list) and reply_gen["input"]:
            system = text_of(reply_gen["input"][0])
        speech = "존댓말" if "말투: 존댓말" in system else "반말" if "말투: 반말" in system else ""
        emoji_rule = (re.search(r"이모지는 ([^.]+)\.", system) or [None, ""])[1]
        reply = text_of(root.get("output"))
        sents = sentences(reply)
        polite = sum(bool(POLITE_END.search(s)) for s in sents)
        fb = feedback.get(tid, [])
        turns.append({
            "trace_id": tid, "start": root["startTime"], "session": root.get("sessionId"), "user": root.get("userId"),
            "version": root.get("version"), "tags": ",".join(root.get("tags") or []),
            "message": text_of(root.get("input")), "reply": reply,
            "latency_s": round(root.get("latency") or 0, 2),
            "ttft_s": round((reply_gen or {}).get("timeToFirstToken") or 0, 2),
            "cost_usd": round(sum(o.get("totalCost") or 0 for o in gens), 6),
            "tokens_in": sum(((o.get("usageDetails") or {}).get("input") or 0) for o in gens),
            "tokens_out": sum(((o.get("usageDetails") or {}).get("output") or 0) for o in gens),
            "llm_calls": len(gens),
            "tools": ",".join(t["name"] for t in r_out.get("tools") or []), "action": r_out.get("action"),
            "duplicate_tool": len({json.dumps(t, sort_keys=True) for t in r_out.get("tools") or []}) < len(r_out.get("tools") or []),
            "confidence": r_out.get("confidence"),
            "tool_failed": any(o["type"] == "TOOL" and o.get("level") == "WARNING" for o in items),
            "thumbs_down": any(s.get("value") == 0 for s in fb),
            "feedback_reason": " / ".join(s.get("comment") or "" for s in fb if s.get("value") == 0),
            "sentences": len(sents), "chars": len(reply),
            "ends_with_question": bool(sents) and sents[-1].rstrip().endswith("?"),
            "speech": speech, "emoji_rule": emoji_rule, "emoji_count": len(EMOJI.findall(reply)),
            "speech_mismatch": bool(sents) and ((speech == "반말" and polite >= max(1, len(sents) / 2)) or
                                                 (speech == "존댓말" and polite < len(sents) / 2)),
        })
    for t in turns:
        denied = bool(DENY.search(t["reply"]))
        t["capability_denial"] = denied and (bool(t["tools"]) or bool(CAPABILITY.search(t["message"])))
        # 처음 어긋난 단계: 도구가 결과를 가져왔는데 부정 → 답 생성, 되묻기로 빠짐 → 도구 선택(확신도), 도구를 안 고름 → 도구 선택
        t["denial_step"] = "" if not t["capability_denial"] else (
            "reply(도구 결과 무시)" if t["tools"] else "router(확신도 낮아 되묻기)" if t["action"] == "clarify" else "router(도구 안 고름)")
    turns.sort(key=lambda t: (t["session"] or "", t["start"]))
    # 암묵적 피드백: 다음 메시지가 정정이거나 같은 질문을 다시 함
    for a, b in zip(turns, turns[1:]):
        if a["session"] and a["session"] == b["session"]:
            a["next_message"] = b["message"]
            a["user_corrected"] = bool(CORRECTION.search(b["message"]))
    return turns


def candidates(t):
    """트레이스 하나에서 보이는 문제 신호들."""
    out = []
    if t["capability_denial"]:
        out.append("capability_denial")      # 할 수 있는 기능을 못 한다고 답함
    if t["duplicate_tool"]:
        out.append("duplicate_tool")
    if t["sentences"] > 4:
        out.append("long_reply")             # 고정 규칙 '1~4문장' 위반
    if t["ends_with_question"]:
        out.append("ends_with_question")     # 매번 되묻는 답
    if t["speech_mismatch"]:
        out.append("speech_mismatch")
    if t["emoji_rule"] == "안 씀" and t["emoji_count"]:
        out.append("emoji_rule")
    if t["action"] == "clarify":
        out.append("clarify")
    if t["tool_failed"]:
        out.append("tool_failed")
    if t["latency_s"] > SLOW_S:
        out.append("slow")
    if t.get("user_corrected"):
        out.append("user_corrected")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="이 시각 이후 트레이스(한국 시간, 예: 2026-12-18T11:50)")
    ap.add_argument("--until")
    ap.add_argument("--tag", help="이 태그가 붙은 트레이스만")
    ap.add_argument("--by-version", action="store_true", help="version 별로 나눠 센다")
    ap.add_argument("--name", default="")
    args = ap.parse_args()

    from langfuse import Langfuse
    from app.config import load_dotenv
    load_dotenv(ROOT / ".env")
    kst = timezone(__import__("datetime").timedelta(hours=9))
    since = datetime.fromisoformat(args.since).replace(tzinfo=kst)
    until = datetime.fromisoformat(args.until).replace(tzinfo=kst) if args.until else None
    client = Langfuse()
    turns = build_turns(fetch(client, since, until), scores(client, since))
    if args.tag:
        turns = [t for t in turns if args.tag in t["tags"].split(",")]
    for t in turns:
        t["signals"] = ",".join(candidates(t))

    out_dir = ROOT / ".local" / "analysis"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{datetime.now():%m%d-%H%M}-{args.name or args.tag or 'all'}"
    with (out_dir / f"{stem}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(turns[0].keys()) if turns else ["trace_id"], extrasaction="ignore")
        w.writeheader()
        w.writerows(turns)

    groups = defaultdict(list)
    for t in turns:
        groups[t["version"] if args.by_version else "all"].append(t)
    report = {}
    for g, ts in sorted(groups.items()):
        sig = Counter(s for t in ts for s in t["signals"].split(",") if s)
        down = [t for t in ts if t["thumbs_down"]]
        down_sig = Counter(s for t in down for s in t["signals"].split(",") if s)
        lat = [t["latency_s"] for t in ts]
        report[g] = {
            "traces": len(ts), "sessions": len({t["session"] for t in ts}), "thumbs_down": len(down),
            "signals": dict(sig.most_common()), "signals_in_thumbs_down": dict(down_sig.most_common()),
            "latency_median_s": round(statistics.median(lat), 2) if lat else None,
            "latency_p90_s": round(sorted(lat)[int(len(lat) * 0.9) - 1], 2) if len(lat) >= 2 else None,
            "ttft_median_s": round(statistics.median([t["ttft_s"] for t in ts]), 2) if ts else None,
            "cost_per_turn_usd": round(sum(t["cost_usd"] for t in ts) / len(ts), 6) if ts else None,
            "sentences_mean": round(statistics.mean([t["sentences"] for t in ts]), 2) if ts else None,
            "chars_median": statistics.median([t["chars"] for t in ts]) if ts else None,
            "denial_steps": dict(Counter(t["denial_step"] for t in ts if t["denial_step"])),
            "denial_rate": round(sum(t["capability_denial"] for t in ts) / len(ts), 3) if ts else None,
            "examples": {s: [t["trace_id"] for t in ts if s in t["signals"].split(",")][:3] for s in sig},
        }
    (out_dir / f"{stem}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({g: {k: v for k, v in r.items() if k != "examples"} for g, r in report.items()},
                     ensure_ascii=False, indent=1))
    print(f"저장: .local/analysis/{stem}.csv, .json")


if __name__ == "__main__":
    main()
