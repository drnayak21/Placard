# Placecard — winter wedding seating
Set the number of tables and seats per table on the reception setup screen, then start empty or paste a guest list. The separate 400-guest demo uses the original 42 ten-seat tables, leaving 20 seats for late arrivals. A booking is indivisible. Separate families with identical guest names have distinct booking IDs.

## Run in WSL
Run `python3 run.py` and open http://localhost:8000. Use a single browser origin: different ports and hosts produce different pass links. The first page creates an event. Bookmark the resulting private organiser URL. The local backend saves all events in ~/.placecard-wedding.sqlite3. Run `python3 -m unittest -v` for tests. A localhost link works only on the same computer. Publicly reachable guest links require hosting.

## Guest list
Download the sample CSV from the start page. One row represents a booking. The columns are id, name, guests, wheel, warm, front, flex, apart. Separate member names and sit-apart booking IDs with |. wheel counts required wheelchair spaces. warm is a hard requirement for a draught-free table. front is a preference. flex permits the organiser to request a move, subject to later approval. Use true/false for these three flags.

## Seating rules
The initial planner tries three deterministic packing orders, treating each party as one unit. It enforces capacity, warm-table needs, wheelchair spaces and symmetric sit-apart constraints. Front seating is best effort. Search failure does not prove there is no solution. The late planner checks empty seats first, then arrangements requiring one complete existing booking to move. It does not search multi-booking relocation chains. A limited search never authorises a partial family move.

## Guest pass and notification
Search for a name or booking ID, expand its table and give the booking holder ONLY their private pass link. Keep the organiser link private. Possession of a pass authorises decisions for that whole booking. A solo guest can keep their place indefinitely. Declining cancels the proposal and locks that booking until the holder opts back in. Accepting permits a move; the table changes only when the organiser confirms. The printout includes its stable private URL. Paper is a snapshot.

The pass checks for changes while visible and shows the confirmed move history on reopening. Email is optional: configure PLACECARD_SENDER and PLACECARD_PUBLIC_URL on the backend, verify sender and recipient email identities with Amazon SES in the same region, and allow ses:GetIdentityVerificationAttributes and ses:SendEmail on the execution role. Each guest opts in from their pass. Requests and completed moves trigger a best-effort email. The durable pass is authoritative; there is no background email retry queue.

## AWS
template.yaml defines API Gateway, a Python Lambda function and a DynamoDB table. Lambda reads/writes a versioned event snapshot with conditional writes, so a stale organiser cannot overwrite a newer guest response. Local Python uses SQLite. SAM local uses ephemeral /tmp storage; for a repeatable demo across requests use a warm container (`sam local start-api --warm-containers EAGER`). Check the generated console invocation in the video. For AWS deployment use the template under an authorised account and confirm its pricing and region first. Never put credentials in source. Optional SES permissions are separate from the default template. The Vercel adapter requires a persistent DynamoDB table, region and scoped AWS credentials. It cannot use ephemeral SQLite as shared storage.

## Scope and demo
Each wedding saves one generated table layout and supports one active proposal at a time. New weddings support 1–100 tables and 1–20 seats per table. Existing weddings without venue settings retain their original 42 × 10 layout. Google and phone sign-in require provider setup; private links are still supported. Use fictional data for a public hackathon demo. Event creation is unrestricted in the prototype; configure platform abuse controls before opening it to general traffic. No public deployment or email delivery is claimed.

Demo: generate the 400-person wedding, search a booking, show its warm/accessibility constraints, then propose a late arrival. Show a guest pass and the organiser side by side. Demonstrate that a protected booking cannot be displaced. Capture an actual AWS invocation and show the confirmed assignment on reopening the pass.

## Credits
Team VANGUARD. Shaadi Seating Solver prompt from WeMakeDevs Winter Hacks. Minimal v3 interface supplied by the team. Coding assistance: OpenAI ChatGPT/Codex. AWS SAM CLI and boto3 (Apache-2.0), Powertools for AWS Lambda Python (MIT-0), Flask (BSD-3-Clause). Disclose any additional design tools and licensed assets used by the team.

## Returning to the wedding
Open an existing organiser link once in the updated app to remember it on this browser. At the same address, the home page then returns to that wedding. Use Organiser account to create a name and recovery code for access on another device using the same server. Keep the code private. Forget this browser clears the saved shortcut. Guest pass links open individual bookings. Local installations use separate databases.

## Android executable
Run python3 build_mobile.py to produce placecard.pyz. With Termux and Python installed on Android, use termux-setup-storage and run python ~/storage/downloads/placecard.pyz. Leave Termux running and open http://127.0.0.1:8000 in the phone browser. Everything runs on the device. This version uses its own local guest list. To share live reservations between a phone and a laptop, open the same hosted server.

## Publish the existing commit history
Clone the supplied bundle into a clean work folder, then remove its file-based origin. With GitHub CLI authenticated to your own account, run gh repo create drnayak21/Placecard --public --source=. --remote=origin --push. Each later feature can be committed and pushed normally. No credential or guest database belongs in the repository.
