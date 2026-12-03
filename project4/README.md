# Building Numbers Messages 
**Author:** Evelyn Rosales Mendez
**DS 3022 Data Project 4, Fall 2026

## How to run

Everything runs on your laptop against Moto, a local AWS emulator: no AWS account, no credentials, no cost. Every script calls boto3 exactly as it would on AWS. The only difference is one line in .env (AWS_ENDPOINT_URL); remove it and add real credentials and the same code talks to real AWS.

Before starting open up 4 terminals:
T1: Emulator
T2: Lambda (project4)
T3: API (project4/access-events)
T4: Working 

**You'll need Python 3.12 or 3.13**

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

**8. Session 1 setup:**

```bash
python s1_dynamodb/sensor_table.py create
python s1_dynamodb/sensor_table.py batch 500
python s1_dynamodb/sensor_table.py query sensor-003 --latest 5
python s1_dynamodb/sensor_table.py scan --hot 80
python s1_dynamodb/github_commits.py fetch boto/boto3 --offline   # the sample file (the instructor does one live fetch)
python s1_dynamodb/github_commits.py load data/commits_boto_boto3.json
python s1_dynamodb/github_commits.py latest boto/boto3 --design a
python s1_dynamodb/github_commits.py latest boto/boto3 --design b
python s1_dynamodb/watch_changes.py                 # finish early: T2, then put/delete in T3
```

**9. Session 2 setup:**

```bash 
python s1_dynamodb/sensor_table.py create          # if the emulator was restarted
python s2_kinesis/stream.py create
python s2_kinesis/iot_producer.py                   # T3, Ctrl+C to stop
python s2_kinesis/peek.py
python s2_kinesis/sensor_consumer.py                # T2
``` 

**10. Session 3 setup:**

```bash 
python s3_lambda/stack.py create
python s3_lambda/local_lambda.py                    # T2
python s3_lambda/drop_file.py                       # T3
cd s3_lambda/sensor-files
chalice local --stage local --port 8000             # T4, then open http://127.0.0.1:8000/files
pytest -q                                           # tests, no emulator needed
```

## Architecture

_(replace: a diagram (an image in docs/ or a text diagram) of reader files → bucket → trigger → `on_file` → your table(s) → routes, plus the error path (retries, dead-letter queue, redrive). Use your own names.)_

## Data model

_(replace: your table(s) and keys. For each access pattern: the partition key value, the sort key value, the operation (Query or GetItem) and one example item. Example layout:)_

| Pattern | Table | Partition key | Sort key | Operation |
|---|---|---|---|---|
| P1 building + day | access | BLDG#<building_code>#YYYY­MM­DD> | <access_time>#event_id> | Query |
| P2 user, newest first | access | USER#<user_identity> | <access_time>#event_id> | Query |
| P3 one event | access |  EVENT#<event_id> | EVENT | GetItem |

## Design decisions

Answer each in 2-4 sentences, in your own words, with your own numbers.

1. **Keys.** _(replace: why these keys answer P1, P2 and P3 without a Scan. What does a write cost (how many items per event), and why is that worth it? Why was the starting key (event_key + access_time) not enough?)_
The keys answer P1, P2 and P3 without a scan because of ... function, it allows...
2. **Hot partitions.** _(replace: which partition gets the most writes at 08:30 on a Monday? What would you change if the university had 100 times more readers?)_
The partition that gets the most writes at 08:30 on a Monday is ...
3. **Idempotency.** _(replace: what makes two events "the same"? What happens, item by item, on a re-uploaded file, a reader retry and an event repeated inside one file?)_
Making two events the same requires using the same partition key. The count of the events stay the same but...
4. **Data errors vs infrastructure errors.** _(replace: which problems you record and return, which you let raise, and why. Give one example of each from your chaos round.)_
Possible problems that can be encountered in this project come from the chaos round. C1 deals with the use of the same file twice and in doing that we saw that....
5. **Time.** _(replace: why you store UTC, what happens to an event at 00:30+01:00, and how late events (card C6) end up on the right day.)_
I stored UTC because it helps convert the times from different time zones in an easier manner, which in turn reduces mistakes that can be made. For example when...
6. **Cost and limits.** _(replace: at 1 million events a day in files of 50 events, about how many Lambda invocations a month, and what they cost (use the AWS pricing page; cite it). How many DynamoDB writes does your design make, and what do they cost on demand? When would you stop using Lambda for this?)
If we had 1 million events per day...

## Chaos round

| Card | Prediction | What I did | Numbers before → after | Explanation |
|---|---|---|---|---|
| C1 Same file twice | The count will be doubled, the rows will appear one singular file. | python kit/doors.py normal --files 1  | count: 4 /files: 1 | a second REPORT for the same key; the building count does not change; /files still has one row for that key, with a new processed_at. |
| C4 Broken config, DLQ, redrive | The reader sends the same events in a new file.  | python kit/doors.py retry --files 1 | error lines: test_rules[change2-R3] after --go: 14 passed | The test_rules ensure that there is no issue for valid inputs if the numbers can't be validated this causes an issue for the program. |
| C3 Bad rows | The valid rows will be accepted and the bad rows will be rejected.  | python kit/doors.py bad | count: 10                          /files: 1 (10 rejected, 6 valid) | Bad: partial acceptness, 10 valid, 6 rejected, a reason for each rule. broken: rejected, attempt 1 only, no retries. Retrying a broken file would be useless because the format is not going to change and we will receive the same output. |

![Lambda terminal during card C4](docs/lambda_C4.png)

## API

_(replace: one example call and a shortened response for each of the five routes, taken from your own running API.)_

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

_(replace: about 150 words, first person. What did you learn about event-driven and serverless systems that you did not know before Thu 19 Nov? Compare this pipeline with Project 2 or Project 3: when would you choose each style?)_
I learned that...

## Acknowledgements

For this project I really utilized the slideshows that we went through each class, I found it helpful that we had seperate slides per session of this project. It allowed me to make significant progress without feeling overwhelmed. I think that also working with a partner, Shreya K., this time around made the new concepts easier to digest. I think it's easier to fully grasp a topic when you have someone to talk about it with. I also used Claude to breakdown the steps of the chaos round, explain the code from validate.py and test_app.py. I used Claude to understand it's purpose and how it worked in terms of this project more than I asked about syntax.
