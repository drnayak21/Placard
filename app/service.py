import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
try:
    from . import notice, identity, whatsapp
    from .wedding import DEFAULT_VENUE, event_venue, fits, initial, late, sample, venue, venue_settings
except ImportError:  # SAM loads handler.py directly from CodeUri.
    import notice, identity, whatsapp
    from wedding import DEFAULT_VENUE, event_venue, fits, initial, late, sample, venue, venue_settings


def token():
    return secrets.token_urlsafe(24)


class Store:
    def __init__(self):
        self.remote = None
        if os.getenv("PLACECARD_TABLE") and not os.getenv("AWS_SAM_LOCAL"):
            import boto3
            self.remote = boto3.resource("dynamodb").Table(os.environ["PLACECARD_TABLE"])
        elif os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME") and not os.getenv("AWS_SAM_LOCAL"):
            raise ValueError("Configure PLACECARD_TABLE for shared cloud storage.")

    def local(self):
        db = sqlite3.connect(os.getenv("PLACECARD_DB", "/tmp/placecard-wedding.sqlite3" if os.getenv("AWS_SAM_LOCAL") else str(Path.home()/".placecard-wedding.sqlite3")))
        db.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, version INTEGER, data TEXT)")
        return db

    def optional(self, key):
        if self.remote is not None:
            row = self.remote.get_item(Key={"id":key}, ConsistentRead=True).get("Item")
            data = row and row["data"]
        else:
            with closing(self.local()) as db, db:
                row=db.execute("SELECT data FROM events WHERE id=?", (key,)).fetchone()
            data=row and row[0]
        return json.loads(data) if data else None

    def read(self,key):
        data=self.optional(key)
        if not data:
            raise ValueError("Event unavailable. Check your link.")
        return data

    def save(self, event, version):
        event["version"]=version+1
        data=json.dumps(event,ensure_ascii=False,separators=(",",":"))
        if len(data.encode())>380000:
            raise ValueError("Event is too large to save.")
        if self.remote is not None:
            args={"Item":{"id":event["id"],"version":version+1,"data":data},
                  "ConditionExpression":"attribute_not_exists(id)" if version==0 else "#v = :v"}
            if version:
                args.update(ExpressionAttributeNames={"#v":"version"},ExpressionAttributeValues={":v":version})
            try:
                self.remote.put_item(**args)
            except self.remote.meta.client.exceptions.ConditionalCheckFailedException:
                raise ValueError("The event changed. Refresh and try again.")
        else:
            with closing(self.local()) as db, db:
                if version==0:
                    db.execute("INSERT INTO events VALUES (?,?,?)",(event["id"],1,data))
                elif not db.execute("UPDATE events SET data=?,version=? WHERE id=? AND version=?",(data,version+1,event["id"],version)).rowcount:
                    raise ValueError("The event changed. Refresh and try again.")


def commit_booking(event,pending,version):
    for pid,to in pending["moves"].items():
        whatsapp.queue(event,pid,"change",event["seats"][pid],to)
        event["history"].append({"party":pid,"from":event["seats"][pid],"to":to,"revision":version+1})
        event["seats"][pid]=to
    p=pending["party"]
    event["parties"].append(p)
    event["passes"][p["id"]]=token()
    event["seats"][p["id"]]=pending["target"]
    event["pending"]=None
    event["status"]=p["name"]+" is confirmed at Table "+str(pending["target"])+"."

def propose_again(event,previous,version):
    event["pending"]=None
    party=previous["party"]
    try:
        target,moves=late(event,party,previous.get("front_only",False),previous.get("target_id"))
    except ValueError as error:
        if previous.get("allow_alternative") and previous.get("target_id") is not None:
            propose_again(event,{**previous,"target_id":None},version)
            return
        event["status"]=party["name"]+": "+str(error)
        return
    event["pending"]={**previous,"id":token(),"target":target,"moves":moves,"accepted":False}
    for pid,to in moves.items():
        whatsapp.queue(event,pid,"request",event["seats"][pid],to)
    if not moves:
        commit_booking(event,event["pending"],version)
    else:
        event["status"]="Checking another arrangement for "+party["name"]+"."

def map_data(event):
    tables=venue(event_venue(event))
    occupancy={t["id"]:0 for t in tables}
    for p in event["parties"]:
        occupancy[event["seats"][p["id"]]] += len(p["guests"])
    for t in tables:
        t["used"]=occupancy[t["id"]]
    return tables

def booking_signature(p):
    clean=lambda value:" ".join(value.casefold().split())
    return clean(p["name"]),tuple(sorted(clean(g) for g in p["guests"]))


def account_id(name, code):
    if not isinstance(name,str) or not name.strip() or len(name)>80 or not isinstance(code,str):
        raise ValueError("Enter a name and recovery code.")
    return "profile-"+hashlib.sha256((name.strip().casefold()+"|"+code.strip()).encode()).hexdigest()

def service(body):
    action=body.get("action")
    if action=="providers":return {"google":os.getenv("GOOGLE_CLIENT_ID",""),"phone":identity.phone_config()}
    if action=="sample":
        return {"parties":sample()}
    store=Store()
    if action in ("google","phone"):return identity.sign_in(store,body)
    if action=="login":
        profile=store.read(account_id(body.get("name"),body.get("code")))
        wedding=store.read(profile["wedding"])
        return {"id":wedding["id"],"key":wedding["admin"]}
    if action=="create":
        owner=identity.verify(body.get("credential"))["sub"] if os.getenv("GOOGLE_CLIENT_ID") else None
        custom = "venue" in body
        config = venue_settings(body["venue"]) if custom else DEFAULT_VENUE.copy()
        parties = body.get("parties", [] if custom else sample())
        seats = initial(parties, config, allow_empty=custom)
        names={}
        for field in ("bride","groom"):
            value=body.get(field,"")
            if not isinstance(value,str) or len(value)>80:
                raise ValueError("Enter a name up to 80 characters.")
            names[field]=value.strip()
        if bool(names["bride"]) != bool(names["groom"]):
            raise ValueError("Enter both wedding names.")
        event={"couple":names,"invite":token(),"id":token(),"admin":token(),"version":0,"parties":parties,"seats":seats,"venue":config,
               "passes":{p["id"]:token() for p in parties},"pending":None,"history":[]}
        if owner: event["owner"]=owner
        store.save(event,0)
        return {"id":event["id"],"key":event["admin"]}
    event=store.read(body.get("id",""))
    # Upgrade only untouched legacy sample labels, preserving IDs and pass links.
    if any(p["name"].startswith("Party ") for p in event["parties"]):
        samples={q["id"]:q for q in sample()}
        for p in event["parties"]:
            q=samples.get(p["id"])
            if q and p["name"]=="Party "+str(int(p["id"][1:])) and all(n.endswith(" "+p["name"].split()[-1]) for n in p["guests"]):
                p.update(name=q["name"],guests=q["guests"])
    version=event["version"]
    key=body.get("key")
    if not isinstance(key,str) or not key.isascii():
        raise ValueError("Invalid private link.")
    admin=secrets.compare_digest(event["admin"],key)
    if admin and event.get("owner"):
        if identity.verify(body.get("credential"))["sub"]!=event["owner"]:
            raise ValueError("Only the wedding owner may access organiser settings.")
    pending=event["pending"]
    couple=event.get("couple",{})
    if action in ("booking_info","book","my_booking"):
        if not event.get("invite") or not secrets.compare_digest(key,event["invite"]):
            raise ValueError("Open the wedding booking link.")
        if action=="my_booking":
            subject=identity.verify(body.get("credential"))["sub"]
            pid=event.get("booking_accounts",{}).get(subject)
            return {"key":event["passes"].get(pid),"waiting":bool(pid and pending and pending["party"]["id"]==pid)}
        if action=="booking_info":
            return {"couple":couple,"tables":map_data(event)}
        subject=identity.verify(body.get("credential"))["sub"] if os.getenv("GOOGLE_CLIENT_ID") else None
        if subject and subject in event.get("booking_accounts",{}):
            raise ValueError("You already have a reservation. Open your saved guest pass.")
        receipt=body.get("receipt")
        if not isinstance(receipt,str) or len(receipt)!=36 or not receipt.isascii():
            raise ValueError("A booking receipt is required.")
        receipts=event.setdefault("receipts",{})
        if receipt in receipts:
            return {"saved":True}
        if pending:
            raise ValueError("Another family is reviewing a move. Please try again shortly.")
        p={k:v for k,v in body["party"].items() if k in ("name","guests","wheel","wheel_guests","warm","prefer_warm","front","flex")}
        p.update(id=token(),apart=[])
        target,moves=late(event,p,body.get("front_only") is True,body.get("target_id"))
        if any(booking_signature(p)==booking_signature(q) for q in event["parties"]):
            raise ValueError("This family already has a booking. Open your saved pass.")
        receipts[receipt]=p["id"]
        if subject: event.setdefault("booking_accounts",{})[subject]=p["id"]
        event["pending"]={"id":token(),"party":p,"target":target,"moves":moves,"accepted":False,
                          "target_id":body.get("target_id"),"front_only":body.get("front_only") is True,"allow_alternative":True}
        if moves:
            for pid,to in moves.items():
                whatsapp.queue(event,pid,"request",event["seats"][pid],to)
        else:
            commit_booking(event,event["pending"],version)
        store.save(event,version)
        whatsapp.dispatch(store,event["id"])
        for pid in moves:
            notice.deliver(event,pid,"Placard: a table change needs your approval")
        return {"saved":True}
    if action=="booking_status":
        pid=event.get("receipts",{}).get(key)
        if not pid:
            raise ValueError("Invalid receipt.")
        if pid in event["passes"]:
            return {"key":event["passes"][pid],"state":"confirmed"}
        waiting=pending and pending["party"]["id"]==pid
        return {"state":"waiting" if waiting else "unplaced"}
    if action=="view" and admin and "invite" not in event:
        event["invite"]=token()
        store.save(event,version)
        version=event["version"]
    if action in ("pass","respond","email","flexibility","wa_start","wa_stop","wa_retry"):
        pid=next((i for i,k in event["passes"].items() if secrets.compare_digest(k,key)),None)
        if not pid:
            raise ValueError("Invalid guest pass.")
        p=next(p for p in event["parties"] if p["id"]==pid)
        if action=="wa_retry":
            job=next((j for j in reversed(event.get("wa_jobs",[])) if j["pid"]==pid),None)
            if not job or job["state"] not in ("failed","queued") or pid not in event.get("wa_numbers",{}):
                raise ValueError("No retry available.")
            if job["kind"]=="request" and (not pending or pending["moves"].get(pid)!=job["new"]):
                raise ValueError("This move request is no longer active.")
            job["state"]="queued"
            store.save(event,version)
            whatsapp.dispatch(store,event["id"])
            return {"ok":True}
        if action=="wa_start":
            url=whatsapp.start(event,pid)
            store.save(event,version)
            return {"url":url}
        if action=="wa_stop":
            event.get("wa_numbers",{}).pop(pid,None)
            event.get("wa_codes",{}).pop(pid,None)
            store.save(event,version)
        if action=="flexibility":
            if type(body.get("flex")) is not bool:
                raise ValueError("Invalid preference.")
            p["flex"]=body["flex"]
            if not p["flex"] and pending and pid in pending["moves"]:
                propose_again(event,pending,version)
                pending=event["pending"]
            store.save(event,version)
            if not p["flex"] and pending:
                whatsapp.dispatch(store,event["id"])
                for other in pending["moves"]:
                    notice.deliver(event,other,"Placard: a table change needs your approval")
        if action=="email":
            email=body.get("email","")
            if email:
                event.setdefault("emails",{})[pid]=notice.subscribe(email)
            else:
                event.setdefault("emails",{}).pop(pid,None)
            store.save(event,version)
        move=pending and pending["moves"].get(pid)
        if action=="respond":
            if not move or pending["id"]!=body.get("proposal") or type(body.get("accept")) is not bool:
                raise ValueError("This request is no longer active.")
            if body["accept"]:
                commit_booking(event,pending,version)
            else:
                p["flex"]=False
                propose_again(event,pending,version)
            store.save(event,version)
            whatsapp.dispatch(store,event["id"])
            if body["accept"]:
                notice.deliver(event,pid,"Placecard: your new table is confirmed")
            elif event["pending"]:
                for other in event["pending"]["moves"]:
                    notice.deliver(event,other,"Placecard: a table change needs your approval")
            pending=event["pending"]
            move=pending and pending["moves"].get(pid)
        p=next(p for p in event["parties"] if p["id"]==pid)
        return {"couple":couple,"whatsapp":whatsapp.ready(),"wa_connected":pid in event.get("wa_numbers",{}),"wa_state":next((j["state"] for j in reversed(event.get("wa_jobs",[])) if j["pid"]==pid),None),"tables":map_data(event),"flex":p["flex"],"email_available":notice.ready(),"subscribed":pid in event.get("emails",{}),"party":p["name"],"guests":p["guests"],"table":event["seats"][pid],
                "request":({"id":pending["id"],"to":move,"accepted":pending["accepted"]} if move and event["pending"] else None),
                "updates":[h for h in event["history"] if h["party"]==pid]}
    if not admin:
        raise ValueError("A private organiser link is required.")
    if action=="view":
        return {k:event[k] for k in ("parties","seats","passes","pending","version","history")} | {"invite":event["invite"],"couple":couple,"tables":map_data(event),"venue":event_venue(event),"status":event.get("status","")}
    if action=="profile":
        code=secrets.token_urlsafe(16)
        name=body.get("name")
        store.save({"id":account_id(name,code),"wedding":event["id"]},0)
        return {"name":name,"code":code}
    if body.get("version")!=version:
        raise ValueError("The event changed. Refresh the floor and try again.")
    if action=="configure":
        if pending:
            raise ValueError("Finish the pending booking before editing the hall.")
        config=venue_settings(body.get("venue"))
        couple={field:body.get(field) for field in ("bride","groom")}
        if any(not isinstance(v,str) or not v.strip() or len(v)>80 for v in couple.values()):
            raise ValueError("Enter both names, up to 80 characters each.")
        tables={t["id"]:t for t in venue(config)}
        rows={i:[] for i in tables}
        for p in event["parties"]:
            i=event["seats"][p["id"]]
            if i not in tables or not fits(p,tables[i],rows[i]):
                raise ValueError("This layout would displace a confirmed family. Keep their table and enough seats.")
            rows[i].append(p)
        event.update(venue=config,couple={k:v.strip() for k,v in couple.items()})
    elif action=="propose":
        if pending:
            raise ValueError("Resolve the current proposal first.")
        p=body["party"]
        from_key=booking_signature(p)
        if any(booking_signature(q)==from_key for q in event["parties"]):
            raise ValueError("These guests already have a booking under this name. Open their existing pass in the directory.")
        target,moves=late(event,p,body.get("front_only") is True,body.get("target_id"))
        event["pending"]={"id":token(),"party":p,"target":target,"moves":moves,"accepted":False,"front_only":body.get("front_only") is True,"target_id":body.get("target_id")}
        for pid,to in moves.items():
            whatsapp.queue(event,pid,"request",event["seats"][pid],to)
        event["status"]=""
    elif action=="remove_copy":
        if pending:
            raise ValueError("Finish the current proposal before reviewing duplicate bookings.")
        pid=body.get("party_id")
        match=next((q for q in event["parties"] if q["id"]==pid),None)
        if not match or not any(q["id"]!=pid and booking_signature(q)==booking_signature(match) for q in event["parties"]):
            raise ValueError("This booking has no identical copy.")
        if any(pid in q["apart"] for q in event["parties"]):
            raise ValueError("This booking is used in a seating constraint; keep this copy.")
        event["parties"].remove(match)
        for field in ("seats","passes","emails"):
            event.get(field,{}).pop(pid,None)
        event["status"]="Duplicate removed. Other bookings keep their seats."
    elif action=="cancel":
        event["pending"]=None
    elif action=="confirm":
        if not pending or (pending["moves"] and not pending["accepted"]):
            raise ValueError("Wait for the booking holder to accept the move.")
        commit_booking(event,pending,version)
    else:
        raise ValueError("Unknown action.")
    store.save(event,version)
    whatsapp.dispatch(store,event["id"])
    if action=="propose":
        for pid in moves:
            notice.deliver(event,pid,"Placecard: a table change needs your approval")
    if action=="confirm":
        for pid in pending["moves"]:
            notice.deliver(event,pid,"Placecard: your new table is confirmed")
    return {"saved":True}
