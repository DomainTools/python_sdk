"""
Advanced NOH polling example: monitor newly observed hostnames containing "bank",
using a session ID for incremental results and polling every 60 seconds.

How it works:
- First call seeds the session with after=-60 (last 60 seconds of data).
- Subsequent calls omit `after`; the server uses the session ID to return only
  records observed since the last completed request.
- HTTP 206 (partial content) means the result set exceeded the server's batch
  limit. response() handles this automatically: it keeps issuing requests with
  the same session ID until it receives a 200, then yields all lines in order.
  No manual 206 detection is needed.
"""

import time

from domaintools import API

SESSION_ID = "noh-bank-monitor-1"
FILTER = "*bank*"
POLL_INTERVAL = 60

api = API(USER_NAME, KEY)

first_poll = True
while True:
    # top=50 caps each server response at 50 records to keep output manageable
    # and avoid exhausting rate limits during testing.
    kwargs = {"sessionID": SESSION_ID, "domain": FILTER, "top": 50}
    if first_poll:
        # Seed the session cursor at 60 seconds ago so the first poll has a
        # defined starting point. Omit `after` on all subsequent calls.
        kwargs["after"] = -60
        first_poll = False

    feed = api.noh(**kwargs)

    # response() is a generator that yields one raw JSON string per hostname
    # record. It re-requests automatically on HTTP 206 until the server returns
    # 200, so the full page set is drained before the next sleep.
    count = 0
    for line in feed.response():
        if not line:
            continue
        print(line)
        count += 1

    print(f"[poll complete] {count} records")
    time.sleep(POLL_INTERVAL)
