"""Your key design: how one event becomes DynamoDB item(s), and the keys each route queries.

The three access patterns (BRIEF.md) must each be answered by a Query or a GetItem,
never a Scan:
  P1  every access to building B on UTC day D, oldest first
  P2  the latest N accesses of user U, newest first
  P3  one event by its event_id

Write your design here first (it becomes "Data model" in your README):
+---------+--------------+--------------------------------------+-------------------------------+---------------------------------------------+
| Pattern | Table        | Partition Key (PK)                    | Sort Key (SK)                 | Operation / Parameters                     |
+---------+--------------+--------------------------------------+-------------------------------+---------------------------------------------+
| P1      | Access table | BLDG#<building_code>#<YYY-MM-DD>     | <access_time>#<event_id>      | Query (oldest first)                        |
| P2      | Access table | USER#<user_identity>                 | <access_time>#<event_id>      | Query (ScanIndexForward=False, Limit=N)     |
| P3      | Access table | EVENT#<event_id>                     | EVENT                         | GetItem                                     |
+---------+--------------+--------------------------------------+-------------------------------+---------------------------------------------+

"""
FIELDS = ["event_id", "building_code", "building_door_id", "user_identity", "access_time", "result"]


def items_for(event):
    """TODO A2: the item(s) to write for one valid, normalised event.
    Writing the same event again must produce exactly the same keys (idempotent)."""
    raise NotImplementedError("items_for")


def public(item):
    """The event as the API returns it: the six FIELDS only, without your key attributes."""
    return {f: item[f] for f in FIELDS if f in item}
