"""도구 선택 JSON 읽기(v2). 아래 응답은 15강 로그(Langfuse 트레이스)에 실제로 남은 모델 출력이다."""
from app.router import parse_choice


def test_confidence_inside_tools_array():
    data = {"tools": [{"name": "get_weather", "args": {"location": "제주", "date": "2026-12-18"}},
                      {"name": "get_air_quality", "args": {"location": "제주", "date": "2026-12-18"}},
                      {"confidence": 0.8, "reason": "사용자가 제주 날씨를 명시적으로 요청했기 때문에 날씨 정보를 가져온다."}]}
    tools, confidence, reason, fixes = parse_choice(data)
    assert [t["name"] for t in tools] == ["get_weather", "get_air_quality"]
    assert confidence == 0.8
    assert "제주" in reason
    assert fixes


def test_tools_as_single_object():
    data = {"tools": {"name": "list_reminders", "args": {}}, "confidence": 0.9, "reason": "약속 목록 확인"}
    tools, confidence, _, fixes = parse_choice(data)
    assert tools == [{"name": "list_reminders", "args": {}}]
    assert confidence == 0.9
    assert fixes


def test_empty_tools_object_stays_empty():
    tools, confidence, _, fixes = parse_choice({"tools": {}, "confidence": 0.9, "reason": "x"})
    assert tools == [] and confidence == 0.9 and fixes == []


def test_well_formed_answer_unchanged():
    data = {"tools": [{"name": "get_holidays", "args": {}}], "confidence": 0.95, "reason": "공휴일 질문"}
    assert parse_choice(data) == ([{"name": "get_holidays", "args": {}}], 0.95, "공휴일 질문", [])


def test_missing_confidence_is_zero():
    tools, confidence, _, _ = parse_choice({"tools": [{"name": "get_weather", "args": {}}]})
    assert confidence == 0.0
