"""답 피드백(👍, 👎 별로예요)과 트레이스 연결. Langfuse 키가 없으므로 계측은 꺼진 상태로 돈다."""
import json

from fastapi.testclient import TestClient

from app import tracing
from app.main import app

client = TestClient(app)


def chat_events(message, session_id=None):
    r = client.post("/api/chat", json={"message": message, "session_id": session_id})
    assert r.status_code == 200
    return [json.loads(line) for line in r.text.splitlines() if line]


def test_tracing_is_off_without_keys():
    assert not tracing.enabled()
    assert tracing.current_trace_id() is None
    assert tracing.score_feedback("abc", 0) is False


def test_done_event_carries_trace_id_key():
    events = chat_events("오늘 너무 피곤했어", session_id="test-session")
    done = [e for e in events if e["type"] == "done"]
    assert len(done) == 1
    assert "trace_id" in done[0]          # 계측이 꺼져 있으면 None
    assert "".join(e["text"] for e in events if e["type"] == "delta")


def test_feedback_accepts_thumbs_down_and_up():
    done = [e for e in chat_events("안녕") if e["type"] == "done"][0]
    for value in (0, 1):
        r = client.post("/api/report", json={"message_id": done["message_id"], "trace_id": done["trace_id"],
                                             "value": value, "reason": "너무 길어요" if value == 0 else ""})
        assert r.status_code == 200
        assert r.json() == {"ok": True, "langfuse": False}


def test_old_report_body_still_works():
    r = client.post("/api/report", json={"message_id": 1, "reason": "x"})
    assert r.status_code == 200
