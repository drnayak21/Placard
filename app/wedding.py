"""Assign entire bookings to tables; capacities and separation are hard rules."""


DEFAULT_VENUE = {"table_count": 42, "seats_per_table": 10}
MAX_TABLES = 100
MAX_SEATS_PER_TABLE = 20


def venue_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Enter the number of tables and seats per table.")
    count, seats = settings.get("table_count"), settings.get("seats_per_table")
    if type(count) is not int or not 1 <= count <= MAX_TABLES:
        raise ValueError(f"Choose between 1 and {MAX_TABLES} tables.")
    if type(seats) is not int or not 1 <= seats <= MAX_SEATS_PER_TABLE:
        raise ValueError(f"Choose between 1 and {MAX_SEATS_PER_TABLE} seats per table.")
    return {"table_count": count, "seats_per_table": seats}


def event_venue(event):
    # Older weddings were always 42 tables with 10 seats.
    return event.get("venue", DEFAULT_VENUE).copy()


def venue(settings=None):
    config = DEFAULT_VENUE if settings is None else venue_settings(settings)
    seats = config["seats_per_table"]
    return [{"id": i, "capacity": seats, "wheel": min(2, seats) if i % 3 == 1 else 0,
             "warm": i % 4 != 0, "front": i <= 4}
            for i in range(1, config["table_count"] + 1)]


def family_names(i):
    leads = "Mira Dev Zoya Leela Kabir Nila Priya Hari Tara Arjun".split()
    surnames = "Shah Rao Menon Sethi Kumar Iyer Mehta Das Kapoor Joshi".split()
    return leads[i//10], surnames[i%10]


def sample():
    first = ["Mira", "Dev", "Zoya", "Leela", "Kabir", "Nila", "Priya", "Hari"]
    parties = []
    for i in range(100):
        size = [1, 3, 5, 7][i % 4]
        lead,surname=family_names(i)
        members=[lead]+[n for n in first if n!=lead]
        parties.append({"id": f"B{i+1:03}", "name": f"{lead} {surname}’s booking",
                        "guests": [f"{members[j]} {surname}" for j in range(size)],
                        "wheel": int(i % 10 == 0), "prefer_warm": i % 3 == 0 and i % 5 != 0, "warm": i % 5 == 0,
                        "front": i % 11 == 0, "flex": i % 3 != 0,
                        "apart": [f"B{i+2:03}"] if i % 10 == 0 else []})
    return parties


def validate(parties, tables=None, *, allow_empty=False):
    tables = venue() if tables is None else tables
    total = sum(t["capacity"] for t in tables)
    largest = max(t["capacity"] for t in tables)
    if not isinstance(parties, list) or not (0 if allow_empty else 1) <= len(parties) <= total:
        raise ValueError(f"This venue can hold up to {total} single-guest bookings.")
    ids = set()
    for p in parties:
        if not isinstance(p, dict) or any(not isinstance(p.get(k), str) or not 0 < len(p[k].strip()) <= 80 for k in ("id", "name")):
            raise ValueError("Each booking needs a short ID and name.")
        g = p.get("guests")
        if not isinstance(g, list) or not 1 <= len(g) <= largest or any(not isinstance(n, str) or not 0 < len(n.strip()) <= 80 for n in g):
            raise ValueError(f"Each booking needs 1–{largest} named guests so it fits at one table.")
        if type(p.get("wheel")) is not int or not 0 <= p["wheel"] <= len(g):
            raise ValueError("Invalid wheelchair space count.")
        if "wheel_guests" in p:
            indexes=p["wheel_guests"]
            if (not isinstance(indexes,list) or any(type(i) is not int or not 0<=i<len(g) for i in indexes)
                or len(set(indexes))!=len(indexes) or len(indexes)!=p["wheel"]):
                raise ValueError("Select one wheelchair space per named guest who needs one.")
        if any(type(p.get(k)) is not bool for k in ("warm", "front", "flex")):
            raise ValueError("Warmth, front preference and flexibility must be true or false.")
        if type(p.get("prefer_warm",False)) is not bool:
            raise ValueError("Warmth preference must be true or false.")
        if not isinstance(p.get("apart"), list) or any(not isinstance(x,str) for x in p["apart"]):
            raise ValueError("List the booking IDs that must sit apart.")
        if p["id"] in ids:
            raise ValueError("Booking IDs must be unique.")
        ids.add(p["id"])
    for p in parties:
        if p["id"] in p["apart"] or set(p["apart"]) - ids:
            raise ValueError("A sit-apart rule refers to itself or an unknown booking.")
    if sum(len(p["guests"]) for p in parties)> total:
        raise ValueError(f"This venue has {total} seats, and this booking would exceed that capacity.")


def fits(p, table, occupants):
    return ((not p["warm"] or table["warm"])
            and sum(len(q["guests"]) for q in occupants)+len(p["guests"]) <= table["capacity"]
            and sum(q["wheel"] for q in occupants)+p["wheel"] <= table["wheel"]
            and all(q["id"] not in p["apart"] and p["id"] not in q["apart"] for q in occupants))


def initial(parties, settings=None, *, allow_empty=False):
    tables = venue(settings)
    validate(parties, tables, allow_empty=allow_empty)
    for mode in range(3):
        floor = {t["id"]: [] for t in tables}
        ordered = sorted(parties, key=lambda p: (p["warm"],p["wheel"]>0, p["warm"] if mode!=1 else len(p["guests"]), len(p["guests"]), p["front"]), reverse=True)
        for p in ordered:
            choices = [t for t in tables if fits(p,t,floor[t["id"]])]
            if not choices:
                break
            t = min(choices,key=lambda t:(bool(p.get("prefer_warm")) and not t["warm"],p["front"] != t["front"], bool(p["wheel"]) != bool(t["wheel"]), p["warm"] != t["warm"] if mode==2 else False, -sum(len(q["guests"]) for q in floor[t["id"]])))
            floor[t["id"]].append(p)
        else:
            return {p["id"]:i for i,row in floor.items() for p in row}
    raise ValueError("No layout found in three packing passes. Review group sizes, warmth, wheelchair spaces or separation rules.")


def late(event, p, front_only=False, target_id=None):
    parties=event["parties"]
    tables = venue(event_venue(event))
    validate(parties + [p], tables)
    if target_id is not None and (type(target_id) is not int or not any(t["id"] == target_id for t in tables)):
        raise ValueError("Choose a table in this wedding.")
    floor={t["id"]:[] for t in tables}
    for q in parties:
        floor[event["seats"][q["id"]]].append(q)
    targets=sorted(tables,key=lambda t:(p["front"] and not t["front"], p.get("prefer_warm",False) and not t["warm"], t["id"]))
    if target_id is not None:
        targets=[t for t in targets if t["id"]==target_id]
    if front_only:
        targets=[t for t in targets if t["front"]]
    for t in targets:
        if fits(p,t,floor[t["id"]]):
            return t["id"], {}
    # One whole booking can be asked to relocate. Approval is separate.
    for t in targets:
        row=floor[t["id"]]
        for q in sorted(row,key=lambda x:len(x["guests"])):
            if not q["flex"] or not fits(p,t,[x for x in row if x!=q]):
                continue
            for dest in sorted(tables,key=lambda d:q["front"] and not d["front"]):
                if dest!=t and fits(q,dest,floor[dest["id"]]):
                    return t["id"], {q["id"]:dest["id"]}
    raise ValueError("No placement found with zero moves or one consenting booking move. Try all tables or revise the request.")
