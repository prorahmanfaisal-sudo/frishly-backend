
import json
import logging

from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from app.core.config import settings


logger = logging.getLogger(__name__)


def send_password_reset_otp(
    recipient: str,
    otp: str,
) -> None:

    expiry_minutes = settings.OTP_EXPIRE_MINUTES
    current_year = datetime.now(timezone.utc).year

    # Local development only
    if settings.OTP_EMAIL_MODE == "console":
        if settings.APP_ENV != "development":
            raise RuntimeError(
                "Console OTP mode is not allowed in production"
            )

        print("\n========== FRISHLY OTP ==========")
        print("Recipient:", recipient)
        print("OTP:", otp)
        print("=================================\n")
        return

    if not all([
        settings.BREVO_API_KEY,
        settings.BREVO_SENDER_EMAIL,
        settings.BREVO_SENDER_NAME,
    ]):
        raise RuntimeError(
            "Brevo configuration is incomplete"
        )

    text_content = (
        "Hello,\n\n"
        "We received a request to reset your "
        "Frishly password.\n\n"
        f"Your verification code is: {otp}\n\n"
        f"This code expires in {expiry_minutes} minutes.\n"
        "Do not share this code with anyone.\n\n"
        "If you did not request a password reset, "
        "please ignore this email.\n\n"
        "Frishly Support\n"
        "Fresh food, less waste."
    )

    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">
    <title>Frishly Verification Code</title>
</head>

<body style="
    margin:0;
    padding:0;
    background:#F2F5F0;
    font-family:Arial,Helvetica,sans-serif;
">

<table role="presentation" width="100%"
       cellspacing="0" cellpadding="0">
<tr>
<td align="center" style="padding:32px 16px;">

<table role="presentation" width="100%"
       cellspacing="0" cellpadding="0"
       style="
           max-width:540px;
           background:#FFFFFF;
           border:1px solid #E4EBE5;
           border-radius:16px;
           overflow:hidden;
       ">

<tr>
<td align="center" style="
    padding:35px 24px;
    background:#176B46;
    color:#FFFFFF;
">
    <div style="
        font-size:36px;
        font-weight:800;
        letter-spacing:-1.5px;
    ">
        frishly.
    </div>

    <div style="
        margin-top:8px;
        color:#D8EEE1;
        font-size:13px;
    ">
        Fresh food, less waste.
    </div>
</td>
</tr>

<tr>
<td align="center" style="padding:36px 28px;">

    <div style="
        font-size:35px;
        background:#EAF5ED;
        border-radius:18px;
        padding:15px;
        display:inline-block;
    ">
        &#128274;
    </div>

    <h1 style="
        font-size:26px;
        color:#1B3024;
        margin:25px 0 15px;
    ">
        Your verification code
    </h1>

    <p style="
        color:#58675E;
        font-size:15px;
        line-height:1.8;
    ">
        We received a request to reset your
        Frishly account password. Enter the
        verification code below in your app.
    </p>

    <div style="
        background:#F0F5EC;
        border:1px solid #DCE9D9;
        border-radius:12px;
        padding:25px 10px;
        margin:28px 0;
    ">

        <div style="
            color:#66766A;
            font-size:11px;
            font-weight:bold;
            letter-spacing:2px;
        ">
            ONE-TIME PASSWORD
        </div>

        <div style="
            color:#176B46;
            font-size:36px;
            font-weight:800;
            letter-spacing:8px;
            margin-top:12px;
        ">
            {otp}
        </div>

    </div>

    <p style="
        color:#176B46;
        font-size:14px;
        font-weight:bold;
    ">
        Expires in {expiry_minutes} minutes
    </p>

    <div style="
        background:#F7F9F3;
        border-radius:10px;
        padding:18px;
        text-align:left;
        margin-top:25px;
    ">

        <strong style="color:#176B46;">
            Security Notice
        </strong>

        <p style="
            color:#66766A;
            font-size:13px;
            line-height:1.7;
            margin-bottom:0;
        ">
            Never share this verification code
            with anyone. Frishly will never ask
            you for your code.
        </p>

    </div>

    <p style="
        color:#78847B;
        font-size:12px;
        line-height:1.7;
        margin-top:25px;
    ">
        If you did not request a password reset,
        you can safely ignore this email.
    </p>

</td>
</tr>

<tr>
<td align="center" style="
    padding:25px;
    background:#F7F9F3;
    border-top:1px solid #E9EFE9;
">

    <strong style="
        color:#176B46;
        font-size:18px;
    ">
        frishly.
    </strong>

    <p style="
        color:#7B897F;
        font-size:12px;
        line-height:1.7;
    ">
        Helping students reduce food waste,
        one meal at a time.
    </p>

    <p style="color:#9BA99E;font-size:11px;">
        &copy; {current_year} Frishly.
        All rights reserved.
    </p>

</td>
</tr>

</table>

<p style="
    color:#99A69E;
    font-size:11px;
    margin-top:22px;
">
    This is an automated security email.
    Please do not reply.
</p>

</td>
</tr>
</table>

</body>
</html>
"""

    payload = {
        "sender": {
            "name": settings.BREVO_SENDER_NAME,
            "email": settings.BREVO_SENDER_EMAIL,
        },
        "to": [
            {
                "email": recipient,
            }
        ],
        "subject": "Frishly | Your Verification Code",
        "htmlContent": html_content,
        "textContent": text_content,
    }

    request = Request(
        url="https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "api-key": settings.BREVO_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            logger.info(
                "Brevo OTP request accepted: HTTP %s",
                response.status,
            )

    except HTTPError as exc:
        raise RuntimeError(
            f"Brevo email delivery failed: HTTP {exc.code}"
        ) from None

