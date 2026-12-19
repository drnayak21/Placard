import base64
from urllib.parse import parse_qsl, urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from app.handler import handler


class Preview(BaseHTTPRequestHandler):
    def serve(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > 400000:
            self.send_error(413)
            return
        url=urlsplit(self.path)
        response = handler({"path": url.path,"headers":dict(self.headers),"queryStringParameters":dict(parse_qsl(url.query)), "httpMethod": self.command,
                            "body": self.rfile.read(length).decode("utf-8", errors="replace")}, None)
        self.send_response(response["statusCode"])
        for key, value in response["headers"].items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(base64.b64decode(response["body"]) if response.get("isBase64Encoded") else response["body"].encode("utf-8"))

    do_GET = serve
    do_POST = serve


if __name__ == "__main__":
    print("Open http://127.0.0.1:8000", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8000), Preview).serve_forever()
