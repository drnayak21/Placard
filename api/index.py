"""Public HTTP adapter. SAM invokes the same seating handler directly."""
import base64
import json
from flask import Flask, Response, request
from aws_lambda_powertools import Logger
from app.handler import handler

app = Flask(__name__)
logger = Logger(service="placecard")


@app.route("/", defaults={"path": ""}, methods=["GET", "POST"])
@app.route("/<path:path>", methods=["GET", "POST"])
def seating(path):
    route = request.args.get("route") if path == "api/index" else path
    result = handler({"path": "/" + (route or ""), "httpMethod": request.method,
                      "headers":dict(request.headers),"queryStringParameters":request.args.to_dict(),
                      "body": request.get_data(as_text=True)}, None)
    if route == "plan" and result["statusCode"] == 200:
        plan = json.loads(result["body"])
        logger.info("Seating preview", extra={"feasible": plan["feasible"],
                    "moves": len(plan.get("moves", [])) if plan["feasible"] else None})
    return Response(base64.b64decode(result["body"]) if result.get("isBase64Encoded") else result["body"], status=result["statusCode"], headers=result["headers"])
