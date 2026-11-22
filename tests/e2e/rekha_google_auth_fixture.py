"""Local simulated Neon service for the Rekha Google sign-in browser check."""

import json
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

APP = "http://localhost:3217"
PREFIX = "__Secure-neon-auth."
NOW = datetime.now(UTC)
TIMESTAMP = NOW.isoformat()
EXPIRES = (NOW + timedelta(hours=1)).isoformat()


def identity(token):
    email = "employee@work.example" if token == "employee" else "outsider@other.example"
    return {
        "session": {
            "id": token,
            "token": token,
            "userId": token,
            "createdAt": TIMESTAMP,
            "updatedAt": TIMESTAMP,
            "expiresAt": EXPIRES,
        },
        "user": {
            "id": token,
            "email": email,
            "name": token,
            "emailVerified": True,
            "createdAt": TIMESTAMP,
            "updatedAt": TIMESTAMP,
        },
    }


class AuthFixture(BaseHTTPRequestHandler):
    def send_json(self, body, status=HTTPStatus.OK, cookie=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if cookie:
            self.send_header(
                "Set-Cookie",
                f"{PREFIX}{cookie}; Secure; HttpOnly; Path=/; SameSite=Lax",
            )
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_POST(self):
        endpoint = urlsplit(self.path).path.removeprefix("/auth/")
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if endpoint == "sign-in/social":
            data = json.loads(raw)
            assert data["provider"] == "google"
            assert data["callbackURL"] == f"{APP}/"
            assert data["errorCallbackURL"] == f"{APP}/login?issue=callback"
            self.send_json(
                {
                    "url": f"{APP}/?neon_auth_session_verifier=approved",
                    "redirect": True,
                },
                cookie="session_challenge=challenge",
            )
        elif endpoint == "sign-out":
            self.send_json({"success": True}, cookie="session_token=; Max-Age=0")
        else:
            self.send_json({"message": "Unknown path"}, HTTPStatus.NOT_FOUND)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/auth/get-session":
            self.send_json({"message": "Unknown path"}, HTTPStatus.NOT_FOUND)
            return
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies.get(PREFIX + "session_token")
        verifier = parse_qs(url.query).get("neon_auth_session_verifier")
        if (
            verifier in (["approved"], ["outsider"])
            and PREFIX + "session_challenge" in cookies
        ):
            account = "employee" if verifier == ["approved"] else "outsider"
            self.send_json(identity(account), cookie=f"session_token={account}")
        elif token and token.value in ("employee", "outsider"):
            self.send_json(identity(token.value))
        else:
            self.send_json(None)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 3218), AuthFixture).serve_forever()
