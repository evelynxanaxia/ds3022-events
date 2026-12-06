# Building Access Events Pipeline 
**Event-Driven Ingestion**
**Author:** Evelyn Rosales Mendez
**DS 3022 Data Project 4, Fall 2026**

## How to run

Everything runs on your laptop against Moto, a local AWS emulator: no AWS account, no credentials, no cost. Every script calls boto3 exactly as it would on AWS. The only difference is one line in .env (AWS_ENDPOINT_URL); remove it and add real credentials and the same code talks to real AWS.

Before starting open up 4 terminals:
T1: Emulator
T2: Lambda (project4)
T3: API (project4/access-events)
T4: Working 

**You'll need Python 3.12 or 3.13 (I have 3.14.7)**

1. Go to github:  https://github.com/evelynxanaxia/ds3022-events
2. Download the repository as a zip file, unzip file
3. Set up all your terminals like this: 
cd ds3022-events
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
4. Turn on your emulator terminal with 'moto_server -p 9324'
5. Turn on your lambda terminal with 'python kit/local_lambda.py'
6. Turn on your API terminal with 'chalice local --stage local --port 8000'
7. Check your emulator in working terminal with 'python check_emulator.py' it should return OK, if not review the pervious steps and make sure they were all done prior to this step
**Remember that if you stop moto_server, your tables, streams, buckets and queues disappear. Start it again and re-run the create step of the session.**

**Terminal  setup commands:**

```bash
moto_server -p 9324 (emulator)
python kit/stack.py create (work terminal, in project4)
python kit/local_lambda.py (Lambda terminal, after the stack)
chalice local --stage local --port 8000 (in project4/access-events)
python kit/doors.py normal, then python kit/check_project.py
pytest -q (in access-events)               # finish early: T2, then put/delete in T3
```

**8. Create the stack** (work terminal, in `project4`):

    cd project4
    python kit/stack.py create

**9. Restart the Lambda terminal** if it started before the stack: Ctrl+C, then
`python kit/local_lambda.py`. You should see `Waiting for files ...`.

**10. Send reader files and run the check** (work terminal, in `project4`):

    python kit/doors.py normal
    python kit/check_project.py

You should see every live check `OK`. Open http://127.0.0.1:8000/files to see the processed files.

**11. Run the tests** (in `project4/access-events`):

    pytest -q

You should see `14 passed`.


## Architecture

![Architecture.png](docs/Architecture.png)

## Data model

| Pattern | Table | Partition key | Sort key | Operation |
|---|---|---|---|---|
| P1 building + day | access | BLDG#<building_code>#< YYYY-MM-DD> | <access_time>#<event_id> | Query |
| P2 user, newest first | access | USER#<user_identity> | <access_time>#<event_id> | Query |
| P3 one event | access |  EVENT#<event_id> | EVENT | GetItem |

**Example.** The event `J10-51-20261203124512-443b` (door 51, user `hi7zwp`, `2026-12-03T12:45:12Z`, granted) is stored as three items:

| PK | SK | other attributes |
|---|---|---|
| `BLDG#J10#2026-12-03` | `2026-12-03T12:45:12Z#J10-51-20261203124512-443b` | the same six fields |
| `USER#hi7zwp` | `2026-12-03T12:45:12Z#J10-51-20261203124512-443b` | the same six fields |
| `EVENT#J10-51-20261203124512-443b` | `EVENT` | the same six fields |

- `event_id` = `J10-51-20261203124512-443b`
- `building_code` = `J10`
-  `building_door_id` = `51`
-  `user_identity` = `hi7zwp`
-  `access_time` = `2026-12-03T12:45:12Z`
-  `result` = `granted`.

## Design decisions

Answer each in 2-4 sentences, in your own words, with your own numbers.

1. **Keys.** 
The keys answer P1, P2 and P3 without a scan as P1 is a Query on `BLDG#J10#2026-12-03`, P2 is a Query on `USER#hi7zwp` , and P3 is a GetItem on `EVENT#J10-51-20261203124512-443b`. A Scan would read the whole table. A starting key was not enough because a single key only has  "events for this key", so building + day and user + newest first would need a Scan. The write costs is 3x because we get 3 items per event (one per pattern). 
3. **Idempotency.** 
Making two events the same requires using the same partition key. The count of the events stay the same because the most recent one overwrites the first event. 
Re-uploaded file: the same 3 items per event are written again with identical values, so nothing is added. We saw this in the browser link /files still has 1 row, with a new processed_at (our values changed C1: 4 --> 4 and 1 --> 1). 
Reader retry: a new file name with the same events. The event items are overwritten, but /files gets a second row!
Repeat inside one file: the same event twice in one batch is written once. Without overwrite_by_pkeys in app.py, DynamoDB would reject the batch with the duplicate-keys. 
4. **Data errors vs infrastructure errors.** 
Possible problems that can be encountered in this project come from the chaos round. C1 deals with the use of the same file twice and in doing that we saw that the count of the events were overwritten by the most recent event-ingestion. Another example we see is a reader resending a file, if the numbers can't be validated this causes an issue for the program. Otherwise the events would simply be overwritten like the C1 circumstance. If a file has bad rows retrying a broken file (C3) would be useless because the format is not going to change and we will receive the same output. A bad row (R1 to R6) giving a partial file, cannot be fiexed by retrying. But an infrastructure error like C4 in which the table name acess gave a ResourceNotFoundException, 3 ERROR lines per file, and GAVE UP can be fixed and retried after name is adjusted. The redrive.py --go would move the 2 files and both gave report  ok. The difference is that retries can help for a broken system (infrastructure errors) but not for bad data.
5. **Time.** 
I stored UTC because it helps convert the times from different time zones in an easier manner, which in turn reduces mistakes that can be made. The day in the building key is the first 10 characters of the UTC time, so every reader agrees on which day an event belongs to. Same-format UTC strings also sort in time order. For example when an event time says 00:30+01:00 we can convert the time zone by simply taking an hour from 00:30 so it becomes 23:30. And since we have the days (`2026-12-03T12:45:12Z`) as well, we ensure that late events also end up on the right day despite how big the time difference is because we take into account that big difference. 

## Chaos round

| Card | Prediction | What I did | Numbers before → after | Explanation |
|---|---|---|---|---|
| C1 Same file twice | The count will be doubled, the rows will appear one singular file. | python kit/doors.py normal --files 1  | count: 4 /files: 1 | a second REPORT for the same key; the building count does not change; /files still has one row for that key, with a new processed_at. |
| C4 Broken config, DLQ, redrive | The reader sends the same events in a new file.  | python kit/doors.py retry --files 1 | error lines: test_rules[change2-R3] after --go: 14 passed | The test_rules ensure that there is no issue for valid inputs if the numbers can't be validated this causes an issue for the program. |
| C3 Bad rows | The valid rows will be accepted and the bad rows will be rejected.  | python kit/doors.py bad | count: 10                          /files: 1 (10 valid, 6 rejected) | Bad: partial acceptness, 10 valid, 6 rejected, a reason for each rule. broken: rejected, attempt 1 only, no retries. Retrying a broken file would be useless because the format is not going to change and we will receive the same output. |

![Lambda terminal during card C4](docs/lambda_C4.png)

## API

**1. Building and day (P1)**

```
GET http://127.0.0.1:8000/buildings/J10/access?date=2026-12-03
```
```json
{"building_code": "J10", "date": "2026-12-03", "count": 4,
 "events": [
   {"event_id": "J10-51-20261203124512-443b", "building_code": "J10",
    "building_door_id": "51", "user_identity": "hi7zwp",
    "access_time": "2026-12-03T12:45:12Z", "result": "granted"},
   ...
 ]}
```

**2. After hours:**  All four J10 swipes that day were inside normal hours, so nothing is returned.

```
GET http://127.0.0.1:8000/buildings/J10/after-hours?date=2026-12-03
```
```json
{"building_code": "J10", "date": "2026-12-03", "count": 0, "events": []}
```

**3. User, newest first (P2):** The newest event comes first, and the two events are from different buildings and days.

```
GET http://127.0.0.1:8000/users/hi7zwp/access?limit=2
```
```json
{"user_identity": "zy9vez", "count": 2,
 "events": [
   {"event_id": "I09-17-20261203132906-4333", "building_code": "I09",
    "building_door_id": "17", "user_identity": "zy9vez",
    "access_time": "2026-12-03T13:29:06Z", "result": "denied"}
 ]}
```

**4. One event (P3)**

```
GET http://127.0.0.1:8000/events/J10-51-20261203124512-443b
```
```json
{"event_id": "J10-51-20261203124512-443b", "building_code": "J10",
 "building_door_id": "51", "user_identity": "hi7zwp",
 "access_time": "2026-12-03T12:45:12Z", "result": "granted"}
```

**5. Files**

```
GET http://127.0.0.1:8000/files
```
```json
[{"file_key": "uploads/I09-17/20261203T134900-94b5.json",
  "processed_at": "2026-12-03T13:49:00+00:00", "status": "partial",
  "valid": 10, "rejected": 6,
  "reasons": ["R6 result not granted/denied", "R3 door not 10-69",
              "R2 unknown building", "R5 access_time in the future",
              "R4 bad user_identity", "R1 missing user_identity"]},
 ...]
```

## Tests

Run the tests from 'project4/access-events' use the function ' pytest -q.'
There are 14 tests: 7 test functions and 7 cases of the parametrized test_rules. 
The helpers ev, drop, doc and get build events (the first four functions in 'access-events/tests/test_app.py'), upload files and call the API for them.
1. The ev function's job is to build a valid event access event, it does so by creating a dictionary with the fields and their corresponding values. 
2. The doc function's job is to rewrap events into a file in the format in which a reader would send them. It does this by using json.dumps to turn the dictionary created into a JSON string. 
3. The drop function's job is to simulate a reader uplaoding a file. It does this by imputting a body into the S3 bucket. It invokes the on_file, which allows the return function to be the lambda result.
4. The get build events function calls the API route and returns the results. It works by sending a GET to the test client and returns the status code and the body. 

Run the tests with 'pytest -q.' They cover the following:
1. test_good_file_then_building_route: this function ensures that the entire path functions for data that is good. It uploads a singular file with 5 events and ensures that lambda responds "ok."
2. test_same_file_twice_and_duplicate_inside_file: ensures that the same event doesn't get stored twice, covers all 3 ways a duplicate can arrive in the program. It does this by ristricting files unless the building count is 2 and the /file has 2 rows. 
2. test_user_route_newest_first: this function returns the newest events first, within the 5 events, there's a limit=2 in the code for the user_id.
3. test_event_route_and_404: Ensures that unknown id'd give the indicator 404. The event is then converted to UTC before anything is returned.
4. test_after_hours: returns the only right swipes. 
5. test_broken_json_is_rejected_not_raised: returns a file that isn't JSON so it doesn't crash the lambda.
6. test_missing_date_is_400: Ensures that the API is checking it's input (checks for HTTP 400).
The following are test_rules R1-R6:
  8. R1: Ensures that user_id is not missing or empty
7. R2: Ensures that the building code is not unknown
8. R3: Ensures tht the door digits are equal to or greater than 10 but also equal to and not greater than 69. 
9. R4: Ensures that the user_id is valid and not invalid
10. R5: access_time is one hour after NOW (in the future)
11. R5: access_time is 2026-11-09 09:00:00 (no time zone)
12. R6: result is "maybe"

**The one I failed purposely was R3.**

![check_project.py output](docs/test_rulesR3.png)

## Reflection

I had a difficult time understanding how the S3 bucket's upload event triggers on_file, and how once those objects were created lambda validated the events inside a file, labeling files with some bad rows as partial and keeping the good events. I saw that serverless systems only run when an event invokes them, so nothing runs between events.

I predicted that uploading the same file twice would double the count, but it stayed the same and the file kept one row, the only change was that the newer one overwrote the first. 

Projects 2 and 3 were similar in that the pipelines don't control when the data arrives, so the data has to be checked: in project 2 we used dbt to check the words, in project 3 the program checked for dropped or malformed messages, and in project 4 we use rules R1 to R6 in validate.py.

I would use a prefect flow for data that needs to be collected, checked thoroughly and assembled, an open WebSocket connection for continuous live data, and event-driven ingestion for data that comes in at unpredictable times in various files, like this project.

## Acknowledgements

For this project I really utilized the slideshows that we went through each class, I found it helpful that we had seperate slides per session of this project. It allowed me to make significant progress without feeling overwhelmed. I think that also working with a partner, Shreya K., this time around made the new concepts easier to digest. I think it's easier to fully grasp a topic when you have someone to talk about it with. I also used Claude to breakdown the steps of the chaos round, explain the code from validate.py and test_app.py. I used Claude to understand it's purpose and how it worked in terms of this project more than I asked about syntax.
