import os
import smtplib
from email.message import EmailMessage

MAIL_HOST = os.getenv("MAIL_HOST", "localhost")
MAIL_PORT = int(os.getenv("MAIL_PORT", "1025"))
MAIL_FROM = os.getenv("MAIL_FROM", "smarthome@commandflow.local")


def send_email_smtp(recipient: str, body: str) -> dict:
    msg = EmailMessage()
    msg["Subject"] = "Notificación SmartHome"
    msg["From"] = MAIL_FROM
    msg["To"] = recipient
    msg.set_content(body)

    try:
        with smtplib.SMTP(MAIL_HOST, MAIL_PORT, timeout=5) as server:
            server.send_message(msg)
        return {"enviado": True, "detalle": f"Correo enviado a {recipient} vía SMTP ({MAIL_HOST}:{MAIL_PORT})."}
    except Exception as e:
        return {"enviado": False, "detalle": f"No se pudo conectar al servidor SMTP ({MAIL_HOST}:{MAIL_PORT}): {e}"}