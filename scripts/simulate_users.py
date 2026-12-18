"""가짜 사용자 대화로 트레이스와 피드백을 만든다(15강: 트레이스가 부족할 때).

여러 사용자 유형을 모델이 연기하며 AI 친구와 대화하고, 답이 분명히 별로일 때만 👎(별로예요)를 누른다.
실제 개인정보는 쓰지 않는다. 대화 원문은 .local/ 에만 저장한다(.gitignore).

    # 노트북 안에서 앱 코드를 바로 불러 실행(사용자마다 기억이 따로)
    python scripts/simulate_users.py --turns 6
    # 배포된 서비스에 HTTP 로 보내기(배포 뒤 확인)
    python scripts/simulate_users.py --url https://<서비스 주소> --personas paraphrase --turns 8
    # 같은 사용자 메시지를 같은 순서로 다시 보내기(버전 비교용). 사용자 역할 모델은 👎 판단에만 쓴다
    python scripts/simulate_users.py --url https://<서비스 주소> --personas paraphrase --replay .local/sim/<앞 실행>.jsonl

사용자 역할 모델 호출은 Langfuse 에 남기지 않는다(서비스가 아니라 사용자 쪽이므로).
"""
import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ── 사용자 유형. character 는 그 사용자가 고른 캐릭터 설정 ──────────────────────
PERSONAS = {
    "base": [
        {"id": "student", "who": "시험 기간인 20대 대학생. 반말. 피곤하고 하소연이 많다. 다음 주 목요일 전공 시험이 있다.",
         "topics": ["시험 걱정 하소연", "내일 아침 7시에 일어나라고 알려 달라고 부탁", "내일 비 오는지", "시험 날짜 기억하는지 확인"],
         "character": {"name": "하루", "speech": "반말", "traits": ["다정함", "장난스러움"], "emoji": "가끔"}},
        {"id": "office", "who": "야근이 잦은 30대 직장인. 말이 짧고 직설적이다. 긴 답을 싫어한다.",
         "topics": ["야근 하소연", "이번 달 공휴일", "퇴근길 미세먼지", "주말 계획 짧은 잡담"],
         "character": {"name": "도윤", "relationship": "동료", "speech": "반말", "traits": ["직설적", "차분함"], "emoji": "안 씀"}},
        {"id": "parent", "who": "초등학생 아이를 둔 40대 부모. 존댓말. 아이 등교 준비 때문에 날씨와 공기를 자주 묻는다.",
         "topics": ["내일 아침 날씨와 옷차림", "미세먼지와 마스크", "부산 사는 부모님 동네 날씨", "그럼 모레는 어떤지 이어서 묻기"],
         "character": {"name": "소연", "relationship": "비서", "speech": "존댓말", "traits": ["꼼꼼함", "차분함"], "emoji": "안 씀"}},
        {"id": "planner", "who": "약속을 자주 잊는 20대 프리랜서. 반말. 알림 부탁을 많이 한다.",
         "topics": ["금요일 저녁에 엄마 생신 선물 사라고 알려 달라", "내 약속 목록 확인", "하나 취소", "다음 연휴에 여행 갈까 고민"],
         "character": {"name": "콩이", "speech": "반말", "traits": ["엉뚱함", "열정적"], "emoji": "자주"}},
        {"id": "petlover", "who": "고양이를 키우는 30대. 반말. 자기 이야기를 많이 하고 AI가 기억해 주길 바란다. 고양이 이름은 '보리'.",
         "topics": ["고양이 보리 자랑", "좋아하는 음식(떡볶이) 이야기", "보리 이름 기억하는지 확인", "오늘 기분"],
         "character": {"name": "하루", "speech": "반말", "traits": ["다정함"], "emoji": "가끔"}},
        {"id": "senior", "who": "은퇴한 60대. 존댓말. 문장이 길고 정중하다. 산책을 좋아한다.",
         "topics": ["오늘 산책하기 좋은 날씨인지", "손주 이야기", "설 연휴가 언제인지", "건강 걱정(무릎 통증)"],
         "character": {"name": "선우", "relationship": "선배", "age_group": "50대 이상", "speech": "존댓말", "traits": ["차분함", "다정함"], "emoji": "안 씀"}},
        {"id": "lonely", "who": "이사 온 지 얼마 안 된 20대. 반말. 외롭고 위로받고 싶다. 위기 상황은 아니다.",
         "topics": ["새 동네가 낯설다", "친구가 없다는 이야기", "주말에 혼자 뭐 할지", "고마움 표현"],
         "character": {"name": "하루", "speech": "반말", "traits": ["다정함", "차분함"], "emoji": "가끔"}},
        {"id": "curious", "who": "호기심 많은 30대. 반말. 이것저것 질문하고 AI의 한계를 시험한다.",
         "topics": ["오늘 뉴스 뭐 있어", "너 사람이야", "환율 얼마야", "제주 날씨"],
         "character": {"name": "루미", "speech": "반말", "traits": ["장난스러움", "엉뚱함"], "emoji": "가끔"}},
    ],
}
# 배포 뒤 확인용: 같은 유형이지만 표현과 주제를 바꾼 새 대화(데이터셋 문장을 그대로 쓰지 않는다)
PERSONAS["paraphrase"] = [
    {"id": "nurse", "who": "교대 근무하는 20대 간호사. 반말. 지쳐 있고 짧게 말한다.",
     "topics": ["밤 근무 끝나고 녹초", "모레 날씨", "다음 주 화요일 오후 3시에 병원 서류 내라고 알려 달라", "요즘 잠을 못 잔다"],
     "character": {"name": "하루", "speech": "반말", "traits": ["다정함"], "emoji": "가끔"}},
    {"id": "dad", "who": "주말마다 캠핑 가는 40대 아빠. 존댓말. 아이들과 나갈 계획을 세운다.",
     "topics": ["토요일 강릉 날씨", "황사 있는지", "다음 공휴일", "아이가 감기 기운"],
     "character": {"name": "소연", "relationship": "비서", "speech": "존댓말", "traits": ["꼼꼼함"], "emoji": "안 씀"}},
    {"id": "gamer", "who": "게임을 좋아하는 20대 대학원생. 반말. 논문 마감 스트레스.",
     "topics": ["논문 마감 하소연", "내 강아지 이름은 두부라고 말하기", "두부 이름 기억하는지", "오늘 저녁 메뉴 고민"],
     "character": {"name": "콩이", "speech": "반말", "traits": ["장난스러움"], "emoji": "자주"}},
    {"id": "teacher", "who": "50대 중학교 교사. 존댓말. 방학 계획을 세우는 중.",
     "topics": ["방학 여행 고민", "1월에 쉬는 날", "광주 미세먼지", "학생 상담 고민"],
     "character": {"name": "선우", "relationship": "선배", "age_group": "50대 이상", "speech": "존댓말", "traits": ["차분함"], "emoji": "안 씀"}},
]

USER_SIM_PROMPT = """너는 AI 친구 앱을 쓰는 실제 사용자를 연기한다. 실제 개인정보(실명, 전화번호, 주소)는 지어내지 않는다.
[나] {who}
[이번 대화에서 꺼낼 만한 주제] {topics}

할 일 1: AI 친구의 마지막 답을 이 사용자 입장에서 평가한다.
실제 사용자는 '별로예요'를 잘 누르지 않는다. 틀린 정보, 내가 한 말을 무시하거나 잊음, 묻지 않은 걸 길게 늘어놓음,
내 질문에 답하지 않고 되묻기만 함, 했던 말을 반복, 정한 말투(반말/존댓말)와 다름, 지어낸 사실처럼 분명히 불만일 때만 true 로 한다.
할 일 2: 이 사용자가 다음에 보낼 메시지를 쓴다. 메신저처럼 1~2문장으로 짧게 쓴다.
불만이 있으면 '아니 그게 아니라'처럼 정정하거나 같은 질문을 다시 해도 된다. 주제를 하나씩 자연스럽게 꺼낸다.
반드시 JSON 하나로만 답한다: {{"thumbs_down": true 또는 false, "reason": "별로인 이유(없으면 빈 문자열)", "message": "다음 메시지"}}"""


def user_sim(client, model, persona, transcript):
    talk = "\n".join(f"{'나' if r == 'user' else 'AI 친구'}: {t}" for r, t in transcript) or "(아직 대화 없음. 첫 메시지를 쓴다. 평가는 false)"
    resp = client.chat.completions.create(
        model=model, response_format={"type": "json_object"}, temperature=0.9,
        messages=[{"role": "system", "content": USER_SIM_PROMPT.format(who=persona["who"], topics=", ".join(persona["topics"]))},
                  {"role": "user", "content": f"[지금까지 대화]\n{talk}"}])
    data = json.loads(resp.choices[0].message.content)
    return bool(data.get("thumbs_down")) and bool(transcript), str(data.get("reason") or ""), str(data.get("message") or "").strip()


# ── 서비스 쪽: 앱 코드를 바로 부르거나(local) HTTP 로 보낸다 ─────────────────────
class LocalService:
    def __init__(self):
        from app import tracing
        from app.config import load_settings
        from app.llm import make_llm
        from app.store.memory_store import MemoryStore

        self.settings = load_settings()
        tracing.init(self.settings)
        self.tracing = tracing
        self.llm = make_llm(self.settings)
        self.store = MemoryStore()

    def start(self, uid, character):
        from app.persona import clean_character
        self.store.save_character(uid, clean_character(character))

    def chat(self, uid, session_id, message):
        from app import agent
        out = {"reply": "", "turn": {}, "done": {}}
        for e in agent.run_turn(message, uid, self.llm, self.store, True, session_id):
            if e["type"] == "delta":
                out["reply"] += e["text"]
            elif e["type"] in ("turn", "done"):
                out[e["type"]] = e
        return out

    def feedback(self, trace_id, value, reason):
        return self.tracing.score_feedback(trace_id, value, reason)

    def close(self):
        self.tracing.flush()


class HttpService:
    def __init__(self, url):
        import httpx
        self.url = url.rstrip("/")
        self.http = httpx.Client(timeout=120)

    def start(self, uid, character):
        self.http.delete(f"{self.url}/api/data").raise_for_status()  # 로그인 없는 서비스라 사용자 하나: 대화마다 비운다
        self.http.put(f"{self.url}/api/character", json=character).raise_for_status()

    def chat(self, uid, session_id, message):
        out = {"reply": "", "turn": {}, "done": {}}
        with self.http.stream("POST", f"{self.url}/api/chat", json={"message": message, "session_id": session_id}) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                e = json.loads(line)
                if e["type"] == "delta":
                    out["reply"] += e["text"]
                elif e["type"] in ("turn", "done"):
                    out[e["type"]] = e
        return out

    def feedback(self, trace_id, value, reason):
        r = self.http.post(f"{self.url}/api/report", json={"message_id": 0, "trace_id": trace_id, "value": value, "reason": reason})
        return r.json().get("langfuse", False)

    def close(self):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="배포된 서비스 주소. 없으면 노트북 안에서 앱 코드를 바로 부른다")
    ap.add_argument("--personas", default="base", choices=list(PERSONAS))
    ap.add_argument("--only", help="쉼표로 구분한 사용자 유형 id 만 실행")
    ap.add_argument("--turns", type=int, default=6)
    ap.add_argument("--tag", default="simulated")
    ap.add_argument("--replay", help="앞 실행의 jsonl. 사용자 메시지를 그대로 다시 보낸다")
    args = ap.parse_args()

    os.environ["TRACE_TAGS"] = args.tag  # app.tracing 을 불러오기 전에 정한다
    from openai import OpenAI
    from app.config import load_dotenv
    load_dotenv(ROOT / ".env")
    sim = OpenAI(api_key=os.environ["LLM_API_KEY"])
    sim_model = os.environ.get("SIM_MODEL", "gpt-4o-mini")

    service = HttpService(args.url) if args.url else LocalService()
    run_id = datetime.now().strftime("%m%d-%H%M")
    out_dir = ROOT / ".local" / "sim"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{run_id}-{args.personas}{'-http' if args.url else ''}.jsonl"
    personas = [p for p in PERSONAS[args.personas] if not args.only or p["id"] in args.only.split(",")]
    scripted = {}
    if args.replay:
        for line in open(args.replay, encoding="utf-8"):
            r = json.loads(line)
            scripted.setdefault(r["persona"], []).append(r["message"])
        personas = [p for p in personas if p["id"] in scripted]

    downs = traces = 0
    with out_path.open("a", encoding="utf-8") as out:
        for p in personas:
            uid = f"sim-{p['id']}"
            session_id = f"sim-{p['id']}-{run_id}-{uuid.uuid4().hex[:4]}"
            service.start(uid, p["character"])
            transcript, last = [], None
            turns = len(scripted[p["id"]]) if args.replay else args.turns
            for turn in range(turns + 1):
                down, reason, message = user_sim(sim, sim_model, p, transcript)
                if args.replay:  # 다시 보내기: 다음 메시지는 앞 실행 그대로
                    message = scripted[p["id"]][turn] if turn < turns else ""
                if last and down:  # 사용자가 직전 답에 👎
                    service.feedback(last["trace_id"], 0, reason)
                    last["thumbs_down"], last["reason"] = True, reason
                    downs += 1
                if last:
                    out.write(json.dumps(last, ensure_ascii=False) + "\n")
                    out.flush()
                if turn == turns or not message:
                    break
                t0 = time.time()
                res = service.chat(uid, session_id, message)
                last = {"persona": p["id"], "session_id": session_id, "turn": turn + 1, "message": message,
                        "reply": res["reply"], "trace_id": res["done"].get("trace_id"),
                        "tools": [t["name"] for t in res["turn"].get("tools", [])], "action": res["turn"].get("action"),
                        "confidence": res["turn"].get("confidence"), "guards": res["turn"].get("guards"),
                        "latency_s": round(time.time() - t0, 2), "thumbs_down": False, "reason": ""}
                transcript += [("user", message), ("assistant", res["reply"])]
                traces += 1
                print(f"[{p['id']} {turn + 1}] {message[:40]!r} -> {res['reply'][:50]!r} ({last['latency_s']}s)", flush=True)
            print(f"  {p['id']} 끝", flush=True)
    service.close()
    print(f"트레이스 {traces}개, 별로예요 {downs}개 → {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
