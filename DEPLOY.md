# Deploy Placard when ready

This package targets AWS SAM, an API Gateway HTTP API with a root URL, Lambda (Python 3.12) and DynamoDB. The table is retained on stack deletion/replacement. Development uses SQLite. Local events are separate from hosted events; create the sample or import the guest list on the hosted site. Keep the same stack, region and logical table on updates.

## At home
1. Install AWS CLI, AWS SAM CLI and Python 3.12, and authenticate to the AWS account and region approved for the event. Check the plan and available credits before deploying. Confirm the identity with `aws sts get-caller-identity`.
2. From the folder containing template.yaml run `python3 -m unittest -v`, `sam validate --lint`, then `sam build` (or `sam build --use-container` with Docker).
3. Run `sam deploy --guided`. Choose a stack name such as placard-winter and save the configuration. Start with EnableWhatsApp=false. The web endpoint must be publicly reachable. Review the change set before confirming.
4. Open the Website output. Create a fictional sample wedding, inspect its floor, and try a guest link in a second browser. Preserve the private organiser URL.
5. For Google, register the Website HTTPS origin in the Google OAuth web client, then set GoogleClientId via guided deployment. Verify a real sign-in and a return visit.
6. For WhatsApp, create an SSM Parameter Store Standard SecureString using the AWS-managed default key at /placard/providers. Its value is a JSON object containing the eight WA_* settings listed in ACCOUNT-SETUP.md; WA_LANGUAGE is optional. Use strings for all entries. Avoid putting secrets in shell history or Git. Set EnableWhatsApp=true when deploying the same stack. The Lambda reads that single parameter at cold start. Register the WhatsAppWebhook output URL and verify token in Meta, subscribe to messages, then test opt-in, an actual change and its delivery callback with a consenting test participant.
7. For later code changes run `sam build && sam deploy` from the same project with the saved configuration. Check stack outputs, the existing wedding and its guest link after each update. If you rotate the SSM values, recycle the Lambda execution environments so the new configuration is read.

## Local runnable
The included placard.pyz runs with Python 3.10+ at http://127.0.0.1:8000. Stop any earlier server on port 8000 first. Optional integrations need their Python dependencies and provider configuration. Meta's servers cannot reach a callback on your laptop's loopback address.

## Visual credits
Header motif supplied by the organiser. Confirm permission for public reuse before publishing. The reception photo (Candle Room, CC0 per the supplied credits) is from uiCookies' Saffron wedding template: https://stocksnap.io/photo/candle-room-H9O0VTTYGQ . The word inside the mark is intentionally “Placard”.
