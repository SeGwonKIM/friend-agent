"""사진 속 QR 코드 읽기. zbar 라이브러리가 없는 곳(예: CI, 런타임이 없는 윈도우)에서는 실제 해석 테스트를 건너뛴다."""
import sys
from pathlib import Path

import pytest

from app import qr
from app.ocr import OcrError

SAMPLE = Path(__file__).parent / "qr_sample.png"


def zbar_available():
    try:
        from pyzbar import pyzbar  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


@pytest.mark.skipif(not zbar_available(), reason="zbar 라이브러리 없음")
def test_reads_korean_text_from_qr_code():
    codes, cleaned = qr.read_codes(SAMPLE.read_bytes())
    assert codes == ["12월 20일 오후 3시 동창회 - 강남역 2번 출구"]
    assert qr.read_codes(cleaned)[0] == []  # QR 자리를 지운 사진에는 QR 이 남지 않는다


def test_missing_zbar_gives_clear_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyzbar", None)  # import 하면 ImportError
    with pytest.raises(OcrError, match="QR 코드를 읽는 프로그램이 서버에 없습니다"):
        qr.read_codes(SAMPLE.read_bytes())
