"""Local simulated Neon service for the Rekha Google sign-in browser check."""

import hashlib
import hmac
import json
import os
import time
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
EMAIL_ACCOUNTS = {}


def identity(token):
    if token in EMAIL_ACCOUNTS:
        email = EMAIL_ACCOUNTS[token][0]
    else:
        email = (
            "employee@work.example" if token == "employee" else "outsider@other.example"
        )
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


def valid_personal_credential(authorization):
    key = os.getenv("AIGNITE_WORKSPACE_SIGNING_SECRET")
    if not key or not authorization.startswith("Bearer workspace-v1."):
        return False
    parts = authorization.removeprefix("Bearer ").split(".")
    if len(parts) != 4 or not parts[2].isascii() or not parts[2].isdecimal():
        return False
    _, namespace, expiry, signature = parts
    expected_namespace = hashlib.sha256(
        json.dumps(
            ["http://127.0.0.1:3218/auth", "unassigned"], separators=(",", ":")
        ).encode()
    ).hexdigest()
    expected_signature = hmac.digest(
        key.encode(), ".".join(parts[:3]).encode(), "sha256"
    ).hex()
    now = int(time.time())
    return (
        namespace == expected_namespace
        and now < int(expiry) <= now + 60
        and signature.isascii()
        and hmac.compare_digest(signature, expected_signature)
    )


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
        elif endpoint in ("sign-up/email", "sign-in/email"):
            data = json.loads(raw)
            email, password = data["email"], data["password"]
            user_id = email.split("@")[0]
            if endpoint == "sign-up/email" and user_id not in EMAIL_ACCOUNTS:
                EMAIL_ACCOUNTS[user_id] = (email, password)
            elif endpoint == "sign-up/email" or EMAIL_ACCOUNTS.get(user_id) != (
                email,
                password,
            ):
                self.send_json(
                    {
                        "code": "INVALID_EMAIL_OR_PASSWORD",
                        "message": "Invalid email or password",
                    },
                    HTTPStatus.UNAUTHORIZED,
                )
                return
            self.send_json(
                {"token": user_id, "user": identity(user_id)["user"]},
                cookie=f"session_token={user_id}",
            )
        else:
            self.send_json({"message": "Unknown path"}, HTTPStatus.NOT_FOUND)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/v1/entities":
            authorization = self.headers.get("Authorization", "")
            if (
                authorization == "Bearer synthetic-rekha-source-grant"
                or valid_personal_credential(authorization)
            ):
                self.send_json({"results": [], "next_cursor": None})
            else:
                self.send_json(
                    {"message": "Invalid source grant"}, HTTPStatus.UNAUTHORIZED
                )
            return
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
        elif token and (
            token.value in ("employee", "outsider") or token.value in EMAIL_ACCOUNTS
        ):
            self.send_json(identity(token.value))
        else:
            self.send_json(None)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 3218), AuthFixture).serve_forever()
