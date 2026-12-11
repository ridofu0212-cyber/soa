"""SMTP capture cho Chromium native trong DB test riêng. Production dùng app.main."""
import hashlib
import os
from pathlib import Path
from tempfile import gettempdir

from app.main import app
from app.services import mailer


def capture(recipient: str, code: str) -> None:
    if not recipient.endswith("@example.com"):
        raise mailer.EmailDeliveryError()
    name = hashlib.sha256(recipient.encode()).hexdigest()
    path = Path(gettempdir()) / ("f168-ui-user-mail-" + name)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600), "w") as stream:
        stream.write(code)


if os.getenv("F168_PHASE5_BROWSER_TEST") != "1":
    raise RuntimeError("Chỉ chạy trên project browser test riêng.")
mailer.send_verification_otp = capture
