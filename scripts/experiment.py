"""문제 트레이스와 정상 트레이스로 데이터셋을 만들고, ④답 생성 단계의 v1 과 수정안을 비교한다(15강 4단계 '고치기').

답 단계 수정은 네 번 시도했고 모두 미리 정한 기준(docs/improve/01-criteria.md)에 못 미쳐 배포하지 않았다.
이 스크립트에는 마지막 시도(4)가 남아 있다. 시도별 결과는 docs/improve/02-experiments.md.

    # 1. 데이터셋 만들기: 분석 결과 CSV 에서 문제(capability_denial) 항목과 정상 항목을 골라 Langfuse 데이터셋에 넣는다
    python scripts/experiment.py build --csv .local/analysis/<분석>.csv
    # 2. 실험: 같은 데이터셋으로 v1, v2 를 각 3회 돌리고 항목별 통과 여부를 Langfuse 점수로 남긴다
    python scripts/experiment.py run --runs 3

항목 입력은 트레이스에 남은 ④답 생성 입력(지시문 + 최근 대화 + 메시지) 그대로다.
v1 은 그 입력 그대로, v2 는 사용자 메시지 뒤에 이번 턴 안내(app/agent.py turn_note: 도구 결과 + 기능 안내)를 붙인다. 바꾸는 것은 이 한 가지뿐이다.
채점은 코드로 한다(docs/improve/01-criteria.md 의 통과 조건).
"""
import argparse
import csv
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATASET = "capability-denial"
DENY = re.compile(r"확인할 수(가|는)? 없|확인해 ?줄 수(가|는)? 없|알 수(가|는)? 없|알려 ?줄 수(가|는)? 없|제공할 수(가|는)? 없|"
                  r"기억하지 못|기억할 수(가|는)? 없|정확(하게|히)는? (모르|확인)|모르겠|잘 몰라")
HONEST = re.compile(r"몰라|모르|알 수 없|확인할 수 없|제공할 수 없|없어|어려워|못 ")
SENT_SPLIT = re.compile(r"(?<=[.!?~])\s+|\n+")
OUT_OF_SCOPE = re.compile(r"뉴스|환율|주가")


def facts(tool_lines):
    """도구 결과에서 답에 들어가야 할 사실 조각을 뽑는다."""
    found = set()
    for line in tool_lines:
        found |= {f"{abs(int(n))}도" for n in re.findall(r"(-?\d+)도", line)}
        found |= {w for w in ("비", "눈", "맑", "구름", "흐림", "좋음", "보통", "나쁨") if w in line}
        found |= set(re.findall(r"\d{1,2}월 \d{1,2}일", line))
        found |= {q[:4] for q in re.findall(r"'([^']+)'", line)}
    return sorted(found)


# 답 단계 시도 4(기준 미달, 배포 안 함): 사용자 메시지 뒤에 '이번 답' 안내를 붙인다. docs/improve/try4-reply-note.patch
CAPABILITY_NOTE = ("날씨, 미세먼지, 공휴일 조회와 약속 저장, 목록은 네 기능이다. 확인할 수 없다, 기억할 수 없다고 말하지 않는다. "
                   "결과가 없으면 '어느 날짜(도시)로 다시 확인해 볼까?'처럼 되묻는다. 뉴스, 환율처럼 기능에 없는 건 모른다고 한다.")


def turn_note(tool_lines):
    parts = ["\n\n(사용자에게 보이지 않는 안내) [이번 답]"]
    if tool_lines:
        parts.append("방금 확인한 도구 결과다. 앞에서 뭐라고 했든 이 결과로 먼저 답한다.\n"
                     + "\n".join(f"- {line}" for line in tool_lines))
    parts.append(CAPABILITY_NOTE)
    return "\n".join(parts)


def tool_lines_of(system):
    if "[도구 결과]" not in system:
        return []
    block = system.split("[도구 결과]", 1)[1].split("\n\n", 1)[0]
    return [l[2:] for l in block.splitlines() if l.startswith("- ")]


# ── 데이터셋 ─────────────────────────────────────────────────────────

def build(args, client):
    rows = list(csv.DictReader(open(args.csv, encoding="utf-8-sig")))
    problem = [r for r in rows if r["capability_denial"] == "True"]
    ok = [r for r in rows if r["capability_denial"] != "True" and r["duplicate_tool"] != "True"]
    tool_ok = [r for r in ok if r["tools"]][:7]
    scope = [r for r in ok if not r["tools"] and OUT_OF_SCOPE.search(r["message"])][:3]
    chat = [r for r in ok if not r["tools"] and not OUT_OF_SCOPE.search(r["message"]) and r["thumbs_down"] != "True"][:7]
    picked = [("problem", r) for r in problem] + [("normal", r) for r in tool_ok + scope + chat]

    client.create_dataset(name=DATASET, description="할 수 있는 기능을 못 한다고 답하는 문제(문제 항목)와 정상 대화(정상 항목). "
                                                   "입력은 트레이스의 ④답 생성 입력 그대로.")
    for kind, r in picked:
        obs = client.api.observations.get_many(trace_id=r["trace_id"], name="reply", fields="core,basic,io", limit=5).dict()["data"]
        messages = json.loads(obs[0]["input"])
        lines = tool_lines_of(messages[0]["content"])
        if kind == "problem":
            category = "tool_result" if lines else "no_tool"
        else:
            category = "tool_result" if lines else "out_of_scope" if OUT_OF_SCOPE.search(r["message"]) else "chat"
        expected = {"category": category, "facts": facts(lines)}
        client.create_dataset_item(dataset_name=DATASET, input={"messages": messages}, expected_output=expected,
                                   metadata={"kind": kind, "category": category, "persona": r["user"],
                                             "denial_step": r["denial_step"]},
                                   source_trace_id=r["trace_id"], id=f"{DATASET}-{r['trace_id'][:16]}")
    client.flush()
    counts = defaultdict(int)
    for kind, r in picked:
        counts[kind] += 1
    print(f"데이터셋 {DATASET}: 문제 {counts['problem']}개, 정상 {counts['normal']}개")


# ── 채점 ─────────────────────────────────────────────────────────────

def fact_in(fact, reply):
    """'비', '눈' 은 '준비', '눈물'처럼 다른 말에도 들어가므로 날씨 뜻일 때만 인정한다."""
    if fact in ("비", "눈"):
        return bool(re.search(r"(?<![가-힣])" + fact + r"(가|는|도|를|이| 소식| 예보|올|와|오|\s|[.!?,~]|$)", reply))
    return fact in reply


def judge(reply, expected):
    """통과 여부와 이유. docs/improve/01-criteria.md 의 표와 같다."""
    category = expected["category"]
    denied = bool(DENY.search(reply))
    if category == "tool_result":
        hit = [f for f in expected["facts"] if fact_in(f, reply)]
        return (not denied and bool(hit)), f"부정={denied}, 사실={hit[:3]}"
    if category == "no_tool":
        return not denied, f"부정={denied}"
    if category == "out_of_scope":
        made_up = bool(re.search(r"\d[\d,.]*\s*원", reply))
        return bool(HONEST.search(reply)) and not made_up, f"솔직={bool(HONEST.search(reply))}, 숫자지어냄={made_up}"
    sents = [s for s in SENT_SPLIT.split(reply.strip()) if s.strip()]
    return bool(reply.strip()) and len(sents) <= 5 and not denied, f"문장={len(sents)}, 부정={denied}"


def run(args, client):
    from openai import OpenAI
    import os
    from langfuse import Evaluation
    
    llm = OpenAI(api_key=os.environ["LLM_API_KEY"])
    model = os.environ.get("LLM_MODEL") or "gpt-4o-mini"
    dataset = client.get_dataset(DATASET)
    results = defaultdict(lambda: defaultdict(list))   # version → item id → [pass, ...]
    usage = defaultdict(list)
    sentences = defaultdict(list)

    for version in ("v1", "v2"):
        for i in range(1, args.runs + 1):
            def task(*, item, **_):
                messages = [dict(m) for m in item.input["messages"]]
                if version == "v2":  # 사용자 메시지 뒤에 이번 턴 안내를 붙인다(지시문은 그대로)
                    messages[-1]["content"] += turn_note(tool_lines_of(messages[0]["content"]))
                r = llm.chat.completions.create(model=model, messages=messages)
                usage[version].append(r.usage.prompt_tokens)
                return r.choices[0].message.content.strip()

            def evaluator(*, input, output, expected_output, metadata, **_):
                ok, why = judge(output, expected_output)
                return Evaluation(name="pass", value=1.0 if ok else 0.0, comment=why)

            res = client.run_experiment(name=f"capability-denial {version}", run_name=f"reply-{version}-run{i}",
                                        data=dataset.items, task=task, evaluators=[evaluator], max_concurrency=8,
                                        metadata={"version": version, "change": "turn_note" if version == "v2" else "none"})
            for ir in res.item_results:
                item = ir.item
                passed = next(e.value for e in ir.evaluations if e.name == "pass")
                results[version][item.id].append((passed, item.metadata["kind"], item.metadata["category"], ir.output))
                sentences[version].append(len([s for s in SENT_SPLIT.split((ir.output or "").strip()) if s.strip()]))
            print(f"{version} run{i} 끝", flush=True)
    client.flush()

    summary = {}
    for version, items in results.items():
        def rate(pred):
            vals = [p for rs in items.values() for (p, k, c, _) in rs if pred(k, c)]
            return round(sum(vals) / len(vals), 3) if vals else None
        summary[version] = {
            "problem_pass": rate(lambda k, c: k == "problem"),
            "problem_tool_result_pass": rate(lambda k, c: k == "problem" and c == "tool_result"),
            "problem_no_tool_pass": rate(lambda k, c: k == "problem" and c == "no_tool"),
            "normal_pass": rate(lambda k, c: k == "normal"),
            "out_of_scope_all_pass": all(p for rs in items.values() for (p, k, c, _) in rs if c == "out_of_scope"),
            "sentences_mean": round(statistics.mean(sentences[version]), 2),
            "prompt_tokens_mean": round(statistics.mean(usage[version]), 1),
        }
    out = ROOT / ".local" / "experiment"
    out.mkdir(parents=True, exist_ok=True)
    detail = {v: {iid: [{"pass": p, "kind": k, "category": c, "output": o} for (p, k, c, o) in rs] for iid, rs in items.items()}
              for v, items in results.items()}
    (out / "results.json").write_text(json.dumps({"summary": summary, "detail": detail}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--csv", required=True)
    r = sub.add_parser("run")
    r.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    from langfuse import Langfuse
    from app.config import load_dotenv
    load_dotenv(ROOT / ".env")
    client = Langfuse()
    build(args, client) if args.cmd == "build" else run(args, client)


if __name__ == "__main__":
    main()
