"""Opt in from the holder's WhatsApp number; verify Meta callbacks before use."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from urllib.request import Request,urlopen
from urllib.parse import quote


def ready():
    return all(os.getenv(k) for k in ("WA_BUSINESS_NUMBER","WA_PHONE_ID","WA_TOKEN","WA_APP_SECRET","WA_VERIFY_TOKEN","WA_GRAPH_VERSION","WA_REQUEST_TEMPLATE","WA_CHANGE_TEMPLATE"))


def start(event,pid):
    if not ready():
        raise ValueError("WhatsApp is not configured on this server.")
    code=secrets.token_urlsafe(18)
    event.setdefault("wa_codes",{})[pid]={"hash":hashlib.sha256(code.encode()).hexdigest(),"until":int(time.time())+600}
    text="JOIN "+event["id"]+" "+code
    return "https://wa.me/"+os.environ["WA_BUSINESS_NUMBER"].lstrip("+")+"?text="+quote(text)


def queue(event,pid,kind,old,new):
    if pid in event.get("wa_numbers",{}):
        event.setdefault("wa_jobs",[]).append({"id":(jid:=secrets.token_hex(12)),"callback":event["id"]+":"+jid,"pid":pid,"kind":kind,"old":old,"new":new,"state":"queued"})


def send(number,job):
    name=os.environ["WA_REQUEST_TEMPLATE" if job["kind"]=="request" else "WA_CHANGE_TEMPLATE"]
    payload={"messaging_product":"whatsapp","biz_opaque_callback_data":job["callback"],"to":number,"type":"template","template":{"name":name,
        "language":{"code":os.getenv("WA_LANGUAGE","en_US")},"components":[{"type":"body","parameters":[
        {"type":"text","text":str(job[k])} for k in ("old","new")]}]}}
    url=f'https://graph.facebook.com/{os.environ["WA_GRAPH_VERSION"]}/{os.environ["WA_PHONE_ID"]}/messages'
    req=Request(url,data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["WA_TOKEN"],"Content-Type":"application/json"})
    with urlopen(req,timeout=5) as r:
        return json.load(r)["messages"][0]["id"]


def dispatch(store,event_id):
    event=store.read(event_id)
    for job in event.get("wa_jobs",[]):
        if job["state"]!="queued":continue
        number=event.get("wa_numbers",{}).get(job["pid"])
        job["state"]="sending" if number else "cancelled"
        store.save(event,event["version"])
        if not number:continue
        try:
            message_id=send(number,job)
            result={"state":"submitted","message_id":message_id}
        except Exception:
            result={"state":"failed"}
        # Re-read to preserve changes made while the provider call was in flight.
        event=store.read(event_id)
        saved=next(j for j in event["wa_jobs"] if j["id"]==job["id"])
        if saved["state"]=="sending":saved.update(result)
        store.save(event,event["version"])
        return


def webhook(store,raw,signature):
    secret=os.getenv("WA_APP_SECRET")
    if not secret or not hmac.compare_digest(signature,"sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()):
        raise ValueError("Invalid webhook signature.")
    for entry in json.loads(raw).get("entry",[]):
        for change in entry.get("changes",[]):
            value=change.get("value",{})
            if value.get("metadata",{}).get("phone_number_id")!=os.getenv("WA_PHONE_ID"):continue
            stages={"submitted":0,"sent":1,"delivered":2,"read":3}
            for status in value.get("statuses",[]):
                ref=status.get("biz_opaque_callback_data","").split(":")
                if len(ref)!=2:continue
                event=store.optional(ref[0])
                if not event:continue
                job=next((j for j in event.get("wa_jobs",[]) if j["id"]==ref[1]),None)
                new=status.get("status")
                if job and ((new=="failed" and job["state"] not in ("read","delivered")) or (new in stages and stages[new]>stages.get(job["state"],-1))):
                    job.update(state=new,message_id=status.get("id"))
                    store.save(event,event["version"])
            for msg in value.get("messages",[]):
                command=msg.get("text",{}).get("body","").strip().split()
                if len(command)!=3 or command[0]!="JOIN" or not re.fullmatch(r"[0-9]{6,15}",msg.get("from","")):continue
                event=store.optional(command[1])
                if not event or "admin" not in event:continue
                digest=hashlib.sha256(command[2].encode()).hexdigest()
                for pid,c in list(event.get("wa_codes",{}).items()):
                    if c["until"]>=time.time() and hmac.compare_digest(c["hash"],digest):
                        del event["wa_codes"][pid]
                        event.setdefault("wa_numbers",{})[pid]=msg["from"]
                        store.save(event,event["version"])
                        break
