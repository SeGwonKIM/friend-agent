import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# E04 (docs/examples.md): "오늘 미세먼지 어때?" -> 미세먼지 도구(get_air_quality) 하나만 고른다. 판정: 코드
def test_fine_dust_question_picks_air_quality_tool():
    r = client.post("/api/chat", json={"message": "오늘 미세먼지 어때?"})
    assert r.status_code == 200
    turn = next(e for e in map(json.loads, r.text.splitlines()) if e["type"] == "turn")
    assert [t["name"] for t in turn["tools"]] == ["get_air_quality"]
