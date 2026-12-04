"""사진 속 QR 코드 읽기. 공지·초대장 사진의 QR 코드에 든 글(주소, 일정 등)을 대화 입력창에 함께 넣어 준다.

Python 라이브러리(pyzbar)는 requirements.txt 로 설치되지만, 실제로 QR 코드를 해석하는 zbar 는
운영체제 라이브러리다. 서버에서는 실행 환경(이미지)에 libzbar0 이 들어 있어야 한다 (Dockerfile 의 apt-get 줄).
"""
import io

from app.logs import log
from app.ocr import MAX_BYTES, OcrError


def read_codes(data: bytes) -> tuple[list[str], bytes]:
    """QR 코드 글 목록과, QR 자리를 흰색으로 지운 사진을 돌려준다.

    지운 사진으로 글자를 읽으면 tesseract 가 QR 무늬를 엉뚱한 글자로 읽지 않는다.
    """
    from PIL import Image, ImageDraw, UnidentifiedImageError

    if len(data) > MAX_BYTES:
        raise OcrError("사진이 5MB보다 큽니다.")
    try:
        # pyzbar 는 import 할 때 zbar 라이브러리를 찾는다. 없으면 ImportError(리눅스)나 OSError(윈도우)가 난다.
        from pyzbar import pyzbar
    except (ImportError, OSError) as error:
        log("ERROR", "zbar 라이브러리를 찾을 수 없습니다. 실행 환경에 libzbar0 이 설치되어 있지 않습니다.")
        raise OcrError("사진에서 QR 코드를 읽는 프로그램이 서버에 없습니다.") from error
    try:
        image = Image.open(io.BytesIO(data))
    except UnidentifiedImageError as error:
        raise OcrError("사진 파일을 읽을 수 없습니다.") from error
    found = pyzbar.decode(image, symbols=[pyzbar.ZBarSymbol.QRCODE])
    codes = []
    for item in found:
        text = item.data.decode("utf-8", errors="replace").strip()
        if text and text not in codes:
            codes.append(text)
    log("INFO", "사진 QR 코드 읽기", count=len(codes))
    if not found:
        return codes, data
    image = image.convert("RGB")
    draw = ImageDraw.Draw(image)
    for item in found:
        left, top, width, height = item.rect
        pad = max(width, height) // 8  # QR 둘레의 여백까지
        draw.rectangle((left - pad, top - pad, left + width + pad, top + height + pad), fill="white")
    out = io.BytesIO()
    image.save(out, format="PNG")
    return codes, out.getvalue()
