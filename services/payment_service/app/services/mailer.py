import os
import smtplib
import ssl
from email.message import EmailMessage


class EmailDeliveryError(Exception):
    """Lớp nghiệp vụ nhận tín hiệu gửi lỗi, không dùng nội dung phản hồi SMTP."""


def send_payment_otp(recipient: str, otp: str) -> None:
    """Gửi mã bằng SMTP SSL/TLS. Chỉ đưa OTP thô vào nội dung thư."""
    username = os.getenv("SMTP_USERNAME", "").strip()
    app_password = os.getenv("SMTP_APP_PASSWORD", "")
    if not username or not app_password:
        raise EmailDeliveryError()

    try:
        host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        port = int(os.getenv("SMTP_PORT", "465"))
        timeout = int(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))
        if timeout <= 0:
            raise ValueError("SMTP timeout phải dương.")
        message = EmailMessage()
        message["From"] = username
        message["To"] = recipient
        message["Subject"] = "F168 - Mã xác nhận thanh toán"
        message.set_content(f"Mã thanh toán F168 của bạn là {otp}. Mã có hiệu lực 5 phút.")

        tls_context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, timeout=timeout, context=tls_context) as smtp:
            smtp.login(username, app_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        raise EmailDeliveryError() from exc
