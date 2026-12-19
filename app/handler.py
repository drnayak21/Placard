import json
from importlib.resources import files
from pathlib import Path

# Six-table demonstration venue. Each table has six seats.
TABLES = {
    "Table 1": ["Leela", "Dev", "Mira", "Kabir", "Isha"],
    "Table 2": ["Tara", "Arjun", "Veer", "Diya"],
    "Table 3": ["Ravi", "Noor", "Sana"],
    "Table 4": ["Kiran", "Maya", "Rahul", "Nila", "Asha", "Om"],
    "Table 5": ["Aarav", "Anaya", "Rohan", "Meera"],
    "Table 6": ["Ishaan", "Kiara", "Aditya"],
}
ACCESSIBLE = "Table 1"
NEED_ACCESS = {"Leela", "Dev"}
CAPACITY = 6
ORIGINAL_GUESTS = {guest for guests in TABLES.values() for guest in guests}


def propose(size, accessible, tables=None, declined=None):
    """Return the minimum-move proposal for the current confirmed seating."""
    if type(size) is not int or not 1 <= size <= 12 or type(accessible) is not bool:
        raise ValueError("Choose a party size from 1 to 12 and an access preference.")

    seating = TABLES if tables is None else tables
    if not isinstance(seating, dict) or seating.keys() != TABLES.keys():
        raise ValueError("Expected the six reception tables.")
    if any(not isinstance(guests, list) for guests in seating.values()):
        raise ValueError("Each table must contain a guest list.")
    if not seating or ACCESSIBLE not in seating:
        raise ValueError("The venue seating data is invalid.")
    if any(len(guests) > CAPACITY for guests in seating.values()):
        raise ValueError("A table already exceeds its seating capacity.")
    all_names = [guest for guests in seating.values() for guest in guests]
    if any(not isinstance(guest, str) or not guest.strip() for guest in all_names):
        raise ValueError("Guest names in the seating plan must be valid.")
    if len(all_names) != len(set(all_names)):
        raise ValueError("A guest appears more than once in the seating plan.")

    if not ORIGINAL_GUESTS.issubset(all_names) or not NEED_ACCESS.issubset(seating[ACCESSIBLE]):
        raise ValueError("The printed guest list and step-free assignments must be preserved.")
    declined = [] if declined is None else declined
    if not isinstance(declined, list) or any(not isinstance(n, str) or n not in all_names for n in declined):
        raise ValueError("Declined moves must refer to seated guests.")
    protected = NEED_ACCESS.union(declined)
    if size > CAPACITY:
        return {"feasible": False, "reason": "A family must stay together, and the largest table seats six. This party needs a larger table."}

    candidates = [ACCESSIBLE] if accessible else list(seating)
    options = []
    for target in candidates:
        current = seating[target]
        moves_needed = max(0, len(current) + size - CAPACITY)
        movable = [name for name in current if name in ORIGINAL_GUESTS and name not in protected]
        vacancies = [
            table for table, guests in seating.items() if table != target
            for _ in range(CAPACITY - len(guests))
        ]
        if moves_needed > min(len(movable), len(vacancies)):
            continue
        moves = [
            {"guest": guest, "source": target, "destination": dest}
            for guest, dest in zip(movable[:moves_needed], vacancies)
        ]
        options.append((target, moves))

    if not options:
        if accessible:
            reason = "The step-free table cannot fit this party while preserving confirmed bookings and protected seats. No seating has been changed."
        else:
            reason = "There is not enough suitable capacity elsewhere to keep this family together. No seating has been changed."
        return {"feasible": False, "reason": reason}

    target, moves = min(options, key=lambda option: len(option[1]))
    return {
        "feasible": True,
        "target": target,
        "moves": moves,
        "vacant_before": CAPACITY - len(seating[target]),
        "size": size,
        "capacity": CAPACITY,
    }


def reply(status, data):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(data)}


def load_provider_settings():
    import json
    import os
    name=os.getenv("WA_CONFIG_PARAMETER")
    if not name or load_provider_settings.loaded:
        return
    import boto3
    raw=boto3.client("ssm").get_parameter(Name=name,WithDecryption=True)["Parameter"]["Value"]
    settings=json.loads(raw)
    keys=("WA_BUSINESS_NUMBER","WA_PHONE_ID","WA_TOKEN","WA_APP_SECRET","WA_VERIFY_TOKEN","WA_GRAPH_VERSION","WA_REQUEST_TEMPLATE","WA_CHANGE_TEMPLATE")
    if any(not isinstance(settings.get(k),str) or not settings[k] for k in keys):
        raise ValueError("Incomplete WhatsApp provider configuration")
    os.environ.update({k:settings[k] for k in keys})
    os.environ["WA_LANGUAGE"]=settings.get("WA_LANGUAGE","en_US")
    load_provider_settings.loaded=True


load_provider_settings.loaded=False


def handler(event, context):
    path = event.get("path", "/")
    method = event.get("httpMethod", "GET")
    if method=="GET" and path in ("/assets/mandala.webp","/assets/reception.jpg"):
        import base64
        name=path.split("/")[-1]
        root=files(__package__) if __package__ else Path(__file__).parent
        content=root.joinpath("assets",name).read_bytes()
        return {"statusCode":200,"headers":{"Content-Type":"image/webp" if name.endswith(".webp") else "image/jpeg"},
                "body":base64.b64encode(content).decode(),"isBase64Encoded":True}
    if path in ("/whatsapp/webhook", "/service"):
        try:
            load_provider_settings()
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Provider configuration failed")
            return reply(503,{"error":"Notification provider configuration unavailable. Contact the organiser."})
    if path=="/whatsapp/webhook":
        import base64
        import os
        import secrets
        try:
            from . import whatsapp
            from .service import Store
        except ImportError:
            import whatsapp
            from service import Store
        if method=="GET":
            q=event.get("queryStringParameters") or {}
            expected=os.getenv("WA_VERIFY_TOKEN")
            if expected and q.get("hub.mode")=="subscribe" and secrets.compare_digest(q.get("hub.verify_token",""),expected):
                return {"statusCode":200,"headers":{"Content-Type":"text/plain"},"body":q.get("hub.challenge","")}
            return reply(403,{"error":"Verification failed"})
        if method=="POST":
            raw=event.get("body") or ""
            raw=base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode()
            headers={k.lower():v for k,v in (event.get("headers") or {}).items()}
            try:whatsapp.webhook(Store(),raw,headers.get("x-hub-signature-256",""))
            except ValueError:return reply(403,{"error":"Invalid callback"})
            return reply(200,{"ok":True})
    if (method,path)==("POST","/service"):
        try:
            try:
                from .service import service
            except ImportError:
                from service import service
            data=json.loads(event.get("body") or "{}")
            if not isinstance(data,dict):
                raise ValueError("Expected a JSON object.")
            return reply(200,service(data))
        except (ValueError,TypeError,KeyError) as error:
            return reply(400,{"error":str(error)})
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Service request failed")
            return reply(503,{"error":"Server storage or configuration unavailable. Try again later."})
    if (method, path) == ("GET", "/"):
        return {"statusCode": 200, "headers": {"Content-Type": "text/html; charset=utf-8"},
                "body": files(__package__).joinpath("index.html").read_text(encoding="utf-8") if __package__ else Path(__file__).with_name("index.html").read_text(encoding="utf-8")}
    if (method, path) == ("GET", "/venue"):
        return reply(200, {"tables": TABLES, "capacity": CAPACITY, "accessible": ACCESSIBLE,
                           "accessible_guests": sorted(NEED_ACCESS)})
    if (method, path) == ("POST", "/plan"):
        try:
            body = json.loads(event.get("body") or "{}")
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object.")
            current_tables = body.get("tables")
            if current_tables is not None and not isinstance(current_tables, dict):
                raise ValueError("Current seating must be an object of tables and guests.")
            return reply(200, propose(body.get("size"), body.get("accessible"), current_tables, body.get("declined")))
        except (ValueError, TypeError) as error:
            return reply(400, {"error": str(error)})
    return reply(404, {"error": "Unknown route"})
