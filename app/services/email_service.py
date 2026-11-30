
import smtplib
import ssl

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from urllib.parse import quote

from app.core.config import settings


def send_password_reset_link(
    recipient: str,
    token: str,
) -> None:

    # Generate reset password URL
    reset_url = (
        f"{settings.RESET_LINK_BASE_URL}"
        f"?token={quote(token, safe='')}"
    )

    expiry_minutes = settings.RESET_TOKEN_EXPIRE_MINUTES
    current_year = datetime.now(timezone.utc).year

    # Escape URL for safe use in HTML
    safe_url = escape(reset_url, quote=True)

    # -------------------------------------
    # DEVELOPMENT MODE
    # -------------------------------------

    if settings.RESET_EMAIL_MODE == "console":
        if settings.APP_ENV != "development":
            raise RuntimeError(
                "Console email mode is not allowed in production"
            )

        print("\n========== FRISHLY RESET EMAIL ==========")
        print("Recipient:", recipient)
        print("Reset URL:", reset_url)
        print("=========================================\n")
        return

    # -------------------------------------
    # SMTP CONFIG VALIDATION
    # -------------------------------------

    if not all([
        settings.SMTP_HOST,
        settings.SMTP_USERNAME,
        settings.SMTP_PASSWORD,
        settings.SMTP_FROM,
    ]):
        raise RuntimeError(
            "SMTP configuration is incomplete"
        )

    # -------------------------------------
    # CREATE EMAIL
    # -------------------------------------

    message = EmailMessage()

    message["Subject"] = "Frishly | Reset Your Password"

    message["From"] = formataddr(
        ("Frishly Support", settings.SMTP_FROM)
    )

    message["To"] = recipient

    # Plain text fallback
    message.set_content(
        "Hello,\n\n"
        "We received a request to reset your "
        "Frishly account password.\n\n"
        "Click the link below:\n"
        f"{reset_url}\n\n"
        f"This link expires in {expiry_minutes} minutes "
        "and can only be used once.\n\n"
        "If you did not request this password reset, "
        "you can safely ignore this email.\n\n"
        "Best regards,\n"
        "Frishly Support\n"
        "Fresh food, less waste."
    )

    # -------------------------------------
    # RESPONSIVE HTML EMAIL TEMPLATE
    # -------------------------------------

    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">
    <title>Reset Your Frishly Password</title>
</head>

<body style="
    margin:0;
    padding:0;
    background-color:#F2F5F0;
    font-family:Arial,Helvetica,sans-serif;
">

    <div style="
        display:none;
        font-size:1px;
        color:#F2F5F0;
        line-height:1px;
        max-height:0;
        max-width:0;
        opacity:0;
        overflow:hidden;
    ">
        Securely reset your Frishly password.
        Your link expires in {expiry_minutes} minutes.
    </div>

    <table role="presentation"
           cellpadding="0"
           cellspacing="0"
           border="0"
           width="100%"
           style="background-color:#F2F5F0;">

        <tr>
            <td align="center"
                style="padding:40px 16px;">

                <!-- MAIN EMAIL CARD -->

                <table role="presentation"
                       cellpadding="0"
                       cellspacing="0"
                       border="0"
                       width="100%"
                       style="
                           max-width:560px;
                           background-color:#FFFFFF;
                           border-radius:16px;
                           overflow:hidden;
                           border:1px solid #E4EBE5;
                       ">

                    <!-- HEADER -->

                    <tr>
                        <td align="center"
                            style="
                                background-color:#176B46;
                                padding:36px 24px 32px;
                            ">

                            <div style="
                                color:#FFFFFF;
                                font-size:36px;
                                font-weight:800;
                                letter-spacing:-1.5px;
                                line-height:1.2;
                            ">
                                frishly.
                            </div>

                            <div style="
                                color:#D8EEE1;
                                font-size:13px;
                                margin-top:8px;
                                letter-spacing:0.5px;
                            ">
                                Fresh food, less waste.
                            </div>

                        </td>
                    </tr>

                    <!-- MAIN CONTENT -->

                    <tr>
                        <td style="
                            padding:40px 32px 30px;
                        ">

                            <!-- ICON -->

                            <table role="presentation"
                                   align="center"
                                   cellpadding="0"
                                   cellspacing="0"
                                   border="0">
                                <tr>
                                    <td align="center"
                                        style="
                                            width:68px;
                                            height:68px;
                                            background-color:#EAF5ED;
                                            border-radius:20px;
                                            font-size:32px;
                                            color:#176B46;
                                        ">
                                        &#128274;
                                    </td>
                                </tr>
                            </table>

                            <!-- HEADING -->

                            <h1 style="
                                color:#1B3024;
                                font-size:27px;
                                line-height:1.3;
                                font-weight:700;
                                text-align:center;
                                margin:26px 0 16px;
                            ">
                                Reset your password
                            </h1>

                            <!-- DESCRIPTION -->

                            <p style="
                                color:#58675E;
                                font-size:15px;
                                line-height:1.8;
                                text-align:center;
                                margin:0 0 30px;
                            ">
                                We received a request to reset
                                your Frishly account password.
                                Click the button below to
                                create a new password and
                                get back to managing your food.
                            </p>

                            <!-- RESET BUTTON -->

                            <table role="presentation"
                                   cellpadding="0"
                                   cellspacing="0"
                                   border="0"
                                   align="center">
                                <tr>
                                    <td align="center"
                                        bgcolor="#176B46"
                                        style="
                                            border-radius:9px;
                                            background-color:#176B46;
                                        ">

                                        <a href="{safe_url}"
                                           target="_blank"
                                           style="
                                               display:inline-block;
                                               background-color:#176B46;
                                               color:#FFFFFF;
                                               text-decoration:none;
                                               font-size:15px;
                                               font-weight:700;
                                               padding:17px 38px;
                                               border-radius:9px;
                                           ">
                                            Reset My Password
                                        </a>

                                    </td>
                                </tr>
                            </table>

                            <!-- EXPIRY NOTICE -->

                            <table role="presentation"
                                   cellpadding="0"
                                   cellspacing="0"
                                   border="0"
                                   width="100%"
                                   style="
                                       margin-top:32px;
                                       background-color:#F7F9F3;
                                       border-radius:10px;
                                   ">

                                <tr>
                                    <td style="padding:18px 20px;">

                                        <p style="
                                            color:#176B46;
                                            font-size:14px;
                                            font-weight:700;
                                            margin:0 0 7px;
                                        ">
                                            &#9201; Security Notice
                                        </p>

                                        <p style="
                                            color:#66766A;
                                            font-size:13px;
                                            line-height:1.7;
                                            margin:0;
                                        ">
                                            This reset link expires in
                                            <strong>{expiry_minutes} minutes</strong>
                                            and can only be used once.
                                        </p>

                                    </td>
                                </tr>

                            </table>

                            <!-- FALLBACK LINK -->

                            <p style="
                                color:#66766A;
                                font-size:12px;
                                line-height:1.7;
                                margin:28px 0 8px;
                            ">
                                Having trouble with the button?
                                Copy and paste this link
                                into your browser:
                            </p>

                            <p style="
                                margin:0;
                                font-size:12px;
                                line-height:1.8;
                                word-break:break-all;
                                overflow-wrap:anywhere;
                            ">
                                <a href="{safe_url}"
                                   style="
                                       color:#176B46;
                                       text-decoration:underline;
                                   ">
                                    {safe_url}
                                </a>
                            </p>

                            <!-- SEPARATOR -->

                            <div style="
                                border-top:1px solid #E4EBE5;
                                margin:30px 0 22px;
                            "></div>

                            <!-- SECURITY FOOTER -->

                            <p style="
                                color:#66766A;
                                font-size:13px;
                                line-height:1.8;
                                margin:0;
                            ">
                                <strong>
                                    Didn't request this?
                                </strong>
                                <br>
                                You can safely ignore this email.
                                Your password will remain unchanged
                                unless the reset link is used.
                            </p>

                        </td>
                    </tr>

                    <!-- FOOTER -->

                    <tr>
                        <td align="center"
                            style="
                                background-color:#F7F9F3;
                                padding:26px 24px;
                                border-top:1px solid #E9EFE9;
                            ">

                            <p style="
                                color:#176B46;
                                font-size:16px;
                                font-weight:800;
                                margin:0 0 8px;
                            ">
                                frishly.
                            </p>

                            <p style="
                                color:#7B897F;
                                font-size:12px;
                                line-height:1.7;
                                margin:0 0 7px;
                            ">
                                Helping students reduce food waste,
                                one meal at a time.
                            </p>

                            <p style="
                                color:#9BA99E;
                                font-size:11px;
                                margin:0;
                            ">
                                &copy; {current_year} Frishly.
                                All rights reserved.
                            </p>

                        </td>
                    </tr>

                </table>

                <!-- OUTSIDE FOOTER -->

                <p style="
                    color:#99A69D;
                    font-size:11px;
                    line-height:1.6;
                    text-align:center;
                    margin:22px 0 0;
                ">
                    This is an automated security email
                    from Frishly. Please do not reply.
                </p>

            </td>
        </tr>

    </table>

</body>
</html>
"""

    message.add_alternative(
        html_content,
        subtype="html",
    )

    # -------------------------------------
    # SEND EMAIL THROUGH GMAIL SMTP
    # -------------------------------------

    ssl_context = ssl.create_default_context()

    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            context=ssl_context,
            timeout=15,
        ) as server:

            server.login(
                settings.SMTP_USERNAME,
                settings.SMTP_PASSWORD,
            )

            server.send_message(message)

    else:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=15,
        ) as server:

            server.starttls(context=ssl_context)

            server.login(
                settings.SMTP_USERNAME,
                settings.SMTP_PASSWORD,
            )

            server.send_message(message)
