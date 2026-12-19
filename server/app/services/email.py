
import httpx

from app.core.config import settings


async def send_otp_email(email: str, otp: str) -> None:
    url = "https://api.brevo.com/v3/smtp/email"

    headers = {
        "accept": "application/json",
        "api-key": settings.BREVO_API_KEY,
        "content-type": "application/json",
    }

    payload = {
        "sender": {
            "name": settings.BREVO_SENDER_NAME,
            "email": settings.BREVO_SENDER_EMAIL,
        },
        "to": [
            {"email": email}
        ],
        "subject": "Verify your Recall account",
        "htmlContent": f"""
            <html>
                <body>
                    <h2>Verify your email address</h2>
                    <p>Use the verification code below to complete
                    your Recall registration:</p>
                    <h1>{otp}</h1>
                    <p>This code expires in 15 minutes.</p>
                    <p>If you didn't request this, ignore this email.</p>
                </body>
            </html>
        """,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            url,
            json=payload,
            headers=headers
        )

        response.raise_for_status()
