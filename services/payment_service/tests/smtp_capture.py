"""Entry point nghiệm thu cô lập. Compose thường luôn chạy app.main."""
import hashlib
import os
from pathlib import Path
from tempfile import gettempdir

from app.main import app
from app.services import mailer


def mailbox(recipient: str) -> Path:
    name = hashlib.sha256(recipient.encode()).hexdigest()
    return Path(gettempdir()) / ("f168-test-mail-" + name)


def capture(recipient: str, code: str) -> None:
    assert os.getenv("F168_PHASE4_ISOLATED") == "1" and recipient.endswith("@example.com")
    with os.fdopen(os.open(mailbox(recipient), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as stream:
        stream.write(code)


if os.getenv("F168_PHASE4_ISOLATED") != "1":
    raise RuntimeError("Chỉ chạy SMTP fixture trong project test riêng.")
mailer.send_payment_otp = capture
