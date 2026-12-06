import json
import urllib.error
import urllib.parse
import urllib.request

from env_loader import get_env_value

FONNTE_SEND_URL = "https://api.fonnte.com/send"


def _normalize_phone_number(phone_number):
    # Rapikan nomor tujuan ke format internasional Indonesia
    digits_only = "".join(character for character in str(phone_number) if character.isdigit())
    if digits_only.startswith("0"):
        return f"62{digits_only[1:]}"
    return digits_only


def is_whatsapp_configured():
    # Cek apakah token dan nomor PIC sudah terisi di environment
    token_value = get_env_value("WHATSAPP_TOKEN")
    pic_number = get_env_value("WHATSAPP_PIC_NUMBER")
    provider_name = get_env_value("WHATSAPP_PROVIDER", "fonnte").lower()
    return provider_name == "fonnte" and bool(token_value) and bool(pic_number)


def send_whatsapp_message(message_text, target_number=None):
    # Kirim pesan WhatsApp lewat API Fonnte
    if not is_whatsapp_configured():
        return {
            "ok": False,
            "skipped": True,
            "message": "WhatsApp belum dikonfigurasi di file .env",
        }

    token_value = get_env_value("WHATSAPP_TOKEN")
    pic_number = _normalize_phone_number(
        target_number or get_env_value("WHATSAPP_PIC_NUMBER")
    )
    form_body = urllib.parse.urlencode(
        {
            "target": pic_number,
            "message": message_text,
            "countryCode": "62",
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        FONNTE_SEND_URL,
        data=form_body,
        method="POST",
        headers={
            "Authorization": token_value,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_text = response.read().decode("utf-8", errors="replace")
            try:
                response_payload = json.loads(response_text)
            except json.JSONDecodeError:
                response_payload = {"raw": response_text}
            return {
                "ok": bool(response_payload.get("status", True)),
                "skipped": False,
                "response": response_payload,
            }
    except urllib.error.HTTPError as http_error:
        error_body = http_error.read().decode("utf-8", errors="replace")
        return {
            "ok": False,
            "skipped": False,
            "message": f"HTTP {http_error.code}",
            "response": error_body,
        }
    except urllib.error.URLError as url_error:
        return {
            "ok": False,
            "skipped": False,
            "message": str(url_error.reason),
        }
