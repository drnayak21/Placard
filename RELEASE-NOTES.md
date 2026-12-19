# Local integration build
Run `python -m pip install -r requirements.txt`, then `python run.py`. Open http://127.0.0.1:8000 (not app/index.html directly). Run `python -m unittest discover -v` for automated tests.

Changes: compact welcome card, themed modal and close button, individual guest names and wheelchair checkboxes, removed demo entry buttons, clearer network and server errors, SQLite connection cleanup, HTTP contract and invite permission regression test.

Not production-ready: organizer access is still a private bearer link, not strictly account-bound. Existing guest booking links are supported. Real Firebase, SES and Meta delivery have not been tested. Vercel needs persistent DynamoDB configuration; local SQLite is not suitable there. AWS SAM currently lacks SES environment and IAM settings. Configure these before live deployment. No live deployment was performed. Browser visual QA remains outstanding.
