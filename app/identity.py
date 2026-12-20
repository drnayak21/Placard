"""Google account data and authorised shortcuts to already-held invitations."""
import hashlib
import os


def verify(credential):
    client=os.getenv("GOOGLE_CLIENT_ID")
    if not client or not isinstance(credential,str):
        raise ValueError("Google sign-in is unavailable.")
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request
    claims=id_token.verify_oauth2_token(credential,Request(),client)
    if not claims.get("sub") or claims.get("email_verified") is not True:
        raise ValueError("A verified Google email is required.")
    return claims


def phone_config():
    project=os.getenv("FIREBASE_PROJECT_ID","")
    return {"projectId":project,"apiKey":os.getenv("FIREBASE_WEB_API_KEY",""),
            "authDomain":os.getenv("FIREBASE_AUTH_DOMAIN") or project+".firebaseapp.com"}


def verify_phone(credential):
    project=phone_config()["projectId"]
    if not project or not isinstance(credential,str):
        raise ValueError("Phone sign-in is unavailable.")
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request
    claims=id_token.verify_firebase_token(credential,Request(),audience=project)
    if (claims.get("iss")!="https://securetoken.google.com/"+project or not claims.get("sub")
        or claims.get("firebase",{}).get("sign_in_provider")!="phone" or not claims.get("phone_number")):
        raise ValueError("Use a verified phone sign-in.")
    return claims


def sign_in(store, body):
    phone=body.get("action")=="phone"
    claims=(verify_phone if phone else verify)(body.get("credential"))
    account_key=("phone:" if phone else "google:")+hashlib.sha256(claims["sub"].encode()).hexdigest()
    profile=store.optional(account_key) or {"id":account_key,"version":0,"links":[]}
    profile.update(name=claims.get("name") or claims.get("email") or claims["phone_number"],email=claims.get("email",""),phone=claims.get("phone_number",""))
    profile["picture"]=claims.get("picture","")
    if body.get("id"):
        import secrets
        event=store.read(body["id"])
        key=body.get("key","")
        if not isinstance(key,str) or not key or not key.isascii() or "admin" not in event:
            raise ValueError("Open a valid private pass first.")
        if secrets.compare_digest(event["admin"],key):
            role="admin"; label="Organiser · "+event["id"][:6]
        elif secrets.compare_digest(event.get("invite",""),key):
            store.save(profile,profile["version"])
            return {k:profile[k] for k in ("name","email","phone","links","picture")}
        else:
            pid=next((pid for pid,k in event["passes"].items() if secrets.compare_digest(k,key)),None)
            if pid is None:
                raise ValueError("This pass is no longer valid.")
            role="guest";label=next(p["name"] for p in event["parties"] if p["id"]==pid)
        if role=="guest" and body.get("notify") is True:
            if phone:
                event.setdefault("wa_numbers",{})[pid]=claims["phone_number"].lstrip("+")
                event.get("emails",{}).pop(pid,None)
            else:
                event.setdefault("emails",{})[pid]=claims["email"]
                event.get("wa_numbers",{}).pop(pid,None)
            store.save(event,event["version"])
        link={"id":event["id"],"role":role,"key":key,"label":label}
        if not any(x["id"]==link["id"] and x["key"]==key for x in profile["links"]):
            profile["links"].append(link)
    store.save(profile,profile["version"])
    return {k:profile[k] for k in ("name","email","phone","links","picture")}
