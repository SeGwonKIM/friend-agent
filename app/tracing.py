"""Langfuse 계측. 한 턴을 트레이스 하나로 남기고, 사용자의 '별로예요'를 그 트레이스의 점수로 붙인다.

- LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY 가 없으면 아무 일도 하지 않는다(테스트, fake, 키 넣기 전 배포).
- 트레이스마다 version 을 붙인다. 답 지시문이나 흐름을 바꾸면 AGENT_VERSION 을 올리고,
  Langfuse 에서 version 으로 나눠 바꾸기 전과 뒤를 비교한다.
- 대화 원문은 Langfuse 에만 남긴다. Cloud Run 로그(app/logs.py)에는 남기지 않는다.
"""
import os
from contextlib import contextmanager

from app.logs import log

# 에이전트 버전. 답 품질에 영향을 주는 변경(지시문, 흐름)을 배포할 때 올린다.
AGENT_VERSION = os.environ.get("AGENT_VERSION", "").strip() or "v1"

# 모든 트레이스에 붙일 태그. 가짜 사용자 스크립트는 'simulated' 를 붙여 실제 사용자와 나눈다.
DEFAULT_TAGS = [t.strip() for t in os.environ.get("TRACE_TAGS", "").split(",") if t.strip()]

FEEDBACK_SCORE = "user-feedback"  # 1 = 좋아요, 0 = 별로예요

_client = None


class _Noop:
    """Langfuse 가 꺼져 있을 때 쓰는 빈 관측 객체."""

    id = None
    trace_id = None

    def update(self, **_):
        return self


def init(settings):
    """앱이 시작할 때 한 번 부른다. 키가 있으면 Langfuse 클라이언트를 만든다."""
    global _client
    public = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    if not (public and secret):
        log("INFO", "Langfuse 키가 없어 계측을 끕니다.")
        return
    from langfuse import Langfuse

    _client = Langfuse(public_key=public, secret_key=secret,
                       base_url=os.environ.get("LANGFUSE_BASE_URL", "").strip() or None,
                       environment=settings.env, release=settings.commit[:12])
    log("INFO", "Langfuse 계측을 켭니다.", version=AGENT_VERSION, env=settings.env)


def enabled():
    return _client is not None


@contextmanager
def turn(name, user_id, session_id, input, tags=()):
    """트레이스 하나(루트 관측)를 연다. 안에서 만드는 관측은 모두 이 트레이스에 붙는다."""
    if not _client:
        yield _Noop()
        return
    from langfuse import propagate_attributes

    with _client.start_as_current_observation(name=name, as_type="agent", input=input,
                                              version=AGENT_VERSION) as root:
        with propagate_attributes(user_id=str(user_id)[:200], session_id=(session_id or None),
                                  version=AGENT_VERSION, trace_name=name, tags=[*tags, *DEFAULT_TAGS]):
            yield root


@contextmanager
def step(name, as_type="span", **fields):
    """턴 안의 한 단계(안전장치, 도구 선택, 도구 실행, 답, 기억 정리)."""
    if not _client:
        yield _Noop()
        return
    with _client.start_as_current_observation(name=name, as_type=as_type, version=AGENT_VERSION, **fields) as obs:
        yield obs


def current_trace_id():
    return _client.get_current_trace_id() if _client else None


def score_feedback(trace_id, value, comment=""):
    """사용자 피드백을 트레이스 점수로 남긴다. 성공하면 True."""
    if not (_client and trace_id):
        return False
    _client.create_score(name=FEEDBACK_SCORE, value=float(value), trace_id=trace_id, data_type="NUMERIC",
                         comment=(comment or None))
    return True


def flush():
    if _client:
        _client.flush()
