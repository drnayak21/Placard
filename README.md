# Placard

**Hundreds of guests. One beautiful celebration. A place for everyone.**

Intelligent wedding seating and consent-based family relocation for India's winter wedding season.

[Live application](https://1ih9gpk286.execute-api.ap-south-1.amazonaws.com/) · [Video demonstration](https://youtu.be/Ogfa-3I_Pd8)

**Team VANGUARD — WeMakeDevs Winter Hacks 2026**

## The problem

Wedding seating is not simply a reservation problem. Families arrive in different sizes, guests have accessibility and warmth requirements, and available seats may be fragmented across tables. Moving individual guests to make room can separate families and disrupt confirmed reservations.

Placard treats each family as an indivisible booking and searches for feasible seating arrangements while respecting guest consent.

## Core innovation: dynamic seating reallocation

Consider a ten-seat table occupied by a family of three. A new family of eight requests that table.

| Arrangement | Table A (10 seats) | Table B (10 seats) |
| --- | --- | --- |
| Before | Family of 3 | Empty |
| Proposed | Family of 8 | Family of 3 |
| After consent | 8 confirmed guests | 3 confirmed guests |

The proposed move is only feasible if the destination satisfies the smaller family's requirements. The existing family must approve before the relocation is committed. If they decline, the planner can search for another feasible arrangement.

### How the algorithm works

1. Validate guest counts, accessibility requirements and seating constraints.
2. Check the requested table (or suitable tables when no exact table is requested) for a direct placement.
3. If direct placement fails, consider relocating one complete existing booking that has opted into move requests.
4. Check that both the new booking and the relocated family fit their proposed tables.
5. Record a pending proposal and notify the affected booking holder where notifications are configured.
6. Commit the arrangement after consent, or search again following a refusal.

Hard constraints include capacity, wheelchair spaces, required warmth and symmetric sit-apart rules. Front seating and preferred warmth influence placement. Initial seating uses three deterministic packing passes; late placement searches zero-move and single-booking relocation arrangements. It does not solve arbitrary multi-family relocation chains or guarantee a globally optimal solution.

## User experience

**Wedding organizers**

- Create a wedding and configure its hall, tables and chairs.
- Monitor occupancy and browse the guest directory.
- Share a guest booking invitation.
- Manage seating proposals and reception settings.

**Guests**

- Sign in using Google when configured.
- Reserve seats for their entire family and specify accessibility preferences.
- Choose a preferred table and whether to receive relocation requests.
- Accept or decline proposed moves.
- View and print a private guest pass.

The interface includes light and dark themes, illustrated hall maps and an introductory landing page.

## AWS architecture

```mermaid
flowchart TD
    U[Organizer and guest browsers] --> A[Amazon API Gateway]
    U --> G[Google Identity]
    A --> L[AWS Lambda - Python]
    L --> P[Constraint-based seating planner]
    L --> D[(Amazon DynamoDB)]
    L --> S[Amazon SES - optional configured sender]
    S --> E[Guest email]
    SAM[AWS SAM CLI] --> CF[AWS CloudFormation]
    SAM --> B[Amazon S3 deployment artifacts]
    CF --> A
    CF --> L
    CF --> D
```

| Service | Responsibility |
| --- | --- |
| AWS Lambda | Python application, authentication verification, seating decisions and reservation processing |
| API Gateway | Public HTTPS application endpoints |
| DynamoDB | Versioned wedding, account and reservation snapshots; conditional writes protect against stale updates |
| Amazon SES | Best-effort transactional seating notifications when configured |
| IAM | Scoped service permissions |
| S3 | SAM deployment artifacts |
| CloudFormation | Infrastructure provisioning and updates |

AWS open-source tools used: AWS SAM CLI, AWS CLI and Boto3 (AWS SDK for Python). The application also uses Python, HTML, CSS, JavaScript, Google Identity, GitHub and WSL.

## Repository guide

| Path | Purpose |
| --- | --- |
| `app/wedding.py` | Seating constraints, initial packing and late-arrival planner |
| `app/service.py` | Reservation workflow, event storage and consent handling |
| `app/identity.py` | Google and optional phone identity verification |
| `app/notice.py` | Optional SES email notifications |
| `app/index.html` | Web interface |
| `app/handler.py` | HTTP and Lambda request handling |
| `template.yaml` | AWS SAM infrastructure definition |
| `run.py` | Local development server |

## Local development

Use Python 3.12 (matching the Lambda runtime).

```bash
git clone https://github.com/drnayak21/Placard.git
cd Placard
python3 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
python run.py
```

Open http://localhost:8000. Local events are stored in SQLite, normally at `~/.placecard-wedding.sqlite3`. Keep the browser origin consistent when testing invitation links. Localhost links are not publicly reachable.

For Google sign-in, configure a Google web OAuth client, authorize the local origin, and set `GOOGLE_CLIENT_ID` before starting the server. Never commit credentials or private guest data.

### AWS deployment

The checked-in SAM template defines the HTTP API, Lambda and DynamoDB resources. Authenticate to your own AWS account, review pricing and resource permissions, and run:

```bash
sam validate --lint
sam build
sam deploy --guided
```

Set the Google client ID when prompted and keep WhatsApp disabled for the demonstrated scope. Authorize the resulting HTTPS origin in the Google OAuth client configuration.

**Deployment reproducibility note:** the hackathon deployment used additional local SAM configuration for SES. The checked-in template does not include those changes. To reproduce email delivery, add a sender and public website URL parameter mapped to `PLACECARD_SENDER` and `PLACECARD_PUBLIC_URL`, and grant the Lambda role the required `ses:SendEmail` and `ses:GetIdentityVerificationAttributes` permissions. Supply the website URL after the initial deployment to avoid a Lambda/API Gateway circular dependency. Verify sender and, while in the SES sandbox, recipient identities in the same region. Email delivery was tested during development; unrestricted production delivery was not verified.

## Sample data and testing

The sample generator in `app/wedding.py` produces 100 fictional family bookings totaling 400 guests for a 42-table, ten-seat-per-table venue. This is a synthetic scenario, not a claim of 400 live users. New venues support 1–100 tables and 1–20 seats per table.

Guest-list CSV columns: `id,name,guests,wheel,warm,front,flex,apart`. Separate guest names and sit-apart booking IDs with a pipe character. Use true/false for Boolean flags. The availability of the CSV import control depends on the interface version.

```bash
env -u GOOGLE_CLIENT_ID python -m unittest discover -v
```

During development, 23 existing regression tests passed, covering capacity, accessibility, family grouping, booking flows, consent and guest permissions. This command runs the legacy suite without Google authentication configured; it does not establish complete authenticated production security or browser coverage.

## Scope and limitations

- One active relocation proposal per wedding; no multi-family relocation chains.
- New authenticated weddings have owner checks; older weddings have not been migrated to the same ownership model.
- Private organizer and guest links contain sensitive access tokens and should not be published.
- Email is best effort, with the durable guest pass serving as the authoritative reservation record.
- WhatsApp and phone authentication were not enabled for the submitted demonstration.
- Independent guest-initiated table editing and full production security testing remain future work.

## Development journey

The project progressed through seating algorithm development, interface iterations, cloud configuration, authentication, booking tests and deployment troubleshooting. Git commit timestamps record when changes were committed, rather than every local experiment or configuration step.

This README is a post-submission documentation update dated December 21, 2026. It describes the hackathon project and its known limitations; no application code is changed by this documentation update.

## Credits

**Team VANGUARD** — Dhruv Ramesha Nayak, team leader and solo participant.

Built for the Shaadi Seating Solver prompt at WeMakeDevs Winter Hacks. AI-assisted development using OpenAI ChatGPT/Codex supported implementation, debugging and interface iteration. AWS SAM CLI and Boto3 are open-source AWS tools.

