"""Optional outbound mail. Only pre-verified SES recipients may subscribe."""
import os
from urllib.parse import urlencode


def ready():
    return bool(os.getenv("PLACECARD_SENDER") and os.getenv("PLACECARD_PUBLIC_URL"))


def subscribe(email):
    if not ready():
        raise ValueError("Email notifications are not configured.")
    if not isinstance(email,str) or len(email)>254 or "@" not in email or any(c.isspace() for c in email):
        raise ValueError("Enter a verified email address.")
    import boto3
    attrs=boto3.client("ses").get_identity_verification_attributes(Identities=[email])
    if attrs["VerificationAttributes"].get(email,{}).get("VerificationStatus")!="Success":
        raise ValueError("The organiser must first verify this email address with Amazon SES.")
    return email


def deliver(event, pid, subject):
    address=event.get("emails",{}).get(pid)
    if not address or not ready():
        return
    import boto3
    import logging
    url=os.environ["PLACECARD_PUBLIC_URL"].rstrip("/")+"/#"+urlencode({"id":event["id"],"key":event["passes"][pid],"role":"guest"})
    pending=event.get("pending") or {}
    current=event["seats"][pid]
    proposed=pending.get("moves",{}).get(pid)
    message=(f"Your family is at Table {current}. Would you move together to Table {proposed}? Open your private invitation to accept or keep your table." if proposed else f"Your family is confirmed at Table {current}. Open your invitation for your updated pass.")
    try:
        boto3.client("ses").send_email(Source=os.environ["PLACECARD_SENDER"],Destination={"ToAddresses":[address]},
            Message={"Subject":{"Data":subject},"Body":{"Text":{"Data":message+"\n"+url}}})
    except Exception:
        logging.getLogger(__name__).warning("Email delivery attempt failed; update remains on guest pass")
