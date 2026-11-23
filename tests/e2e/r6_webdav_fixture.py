"""Run and mutate the local WsgiDAV collection for the R6 browser journey.

Install WsgiDAV==4.4.1 and cheroot==11.1.2 in a disposable virtual environment.
Use an empty directory from mktemp -d for --root. Run init once, then keep
serve running in the virtual environment while applying the fixture mutations.
"""

import argparse
import json
import secrets
import stat
import tempfile
from pathlib import Path

HOST = "127.0.0.1"
SHARE = "/dav"
USERS = ("inventory", "engineering", "support")
INITIAL = {
    "r6-beacon.md": (
        ("inventory", "engineering"),
        (
            "# Synthetic R6 Connector Beacon\n\n"
            "Production Connector Beacon depends on Production Connector Relay for tokens.\n"
        ),
    ),
    "r6-support.md": (
        ("inventory", "support"),
        "# Synthetic R6 Support\n\nSupport Console depends on Support Queue for routing.\n",
    ),
    "r6-shared.md": (
        USERS,
        "# Synthetic R6 Shared\n\nShared Console depends on Shared Queue for routing.\n",
    ),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_atomic(path, text):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as target:
        temporary = Path(target.name)
        try:
            target.write(text)
            target.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def write_json(path, value):
    write_atomic(path, json.dumps(value, indent=2) + "\n")


def reset(root):
    documents = root / "documents"
    documents.mkdir(exist_ok=True)
    for path in documents.glob("*.md"):
        path.unlink()
    for name, (_, body) in INITIAL.items():
        write_atomic(documents / name, body)
    write_json(root / "acl.json", {name: users for name, (users, _) in INITIAL.items()})


def initialize(root, port):
    credentials = {user: secrets.token_urlsafe(24) for user in USERS}
    write_json(root / "credentials.json", {"port": port, "users": credentials})
    write_atomic(
        root / "connector.env",
        f"AIGNITE_WEBDAV_URL=http://{HOST}:{port}{SHARE}/\n"
        + "".join(
            f"AIGNITE_WEBDAV_{user.upper()}_USER={user}\n"
            f"AIGNITE_WEBDAV_{user.upper()}_PASSWORD={password}\n"
            for user, password in credentials.items()
        ),
    )
    reset(root)


def serve(root, config):
    from cheroot.wsgi import Server
    from wsgidav.fs_dav_provider import FilesystemProvider, FolderResource
    from wsgidav.wsgidav_app import WsgiDAVApp

    class RestrictedFolder(FolderResource):
        def get_member_names(self):
            return [
                name
                for name in super().get_member_names()
                if self.provider.can_read(name, self.environ)
            ]

    class RestrictedProvider(FilesystemProvider):
        @staticmethod
        def can_read(resource, environ):
            principal = environ.get("wsgidav.auth.user_name")
            if "fixture.acl" not in environ:
                environ["fixture.acl"] = read_json(root / "acl.json")
            return principal in environ["fixture.acl"].get(resource, ())

        def get_resource_inst(self, path, environ):
            name = path.strip("/")
            if name and not self.can_read(name, environ):
                return None
            resource = super().get_resource_inst(path, environ)
            if isinstance(resource, FolderResource):
                return RestrictedFolder(path, environ, str(root / "documents"))
            return resource

    app = WsgiDAVApp(
        {
            "provider_mapping": {
                SHARE: RestrictedProvider(str(root / "documents"), readonly=True)
            },
            "http_authenticator": {
                "accept_basic": True,
                "accept_digest": False,
                "default_to_digest": False,
            },
            "simple_dc": {
                "user_mapping": {
                    "*": {
                        user: {"password": password}
                        for user, password in config["users"].items()
                    }
                }
            },
            "dir_browser": {"enable": False},
            "verbose": 1,
        }
    )
    Server((HOST, config["port"]), app).start()


def parse_document(value):
    if Path(value).name != value or Path(value).suffix != ".md":
        raise argparse.ArgumentTypeError("expected a Markdown filename")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init")
    init.add_argument("--port", type=int, default=18761)
    for action in ("reset", "inspect", "serve"):
        commands.add_parser(action)
    edit = commands.add_parser("edit")
    edit.add_argument("document", type=parse_document)
    edit.add_argument("markdown")
    delete = commands.add_parser("delete")
    delete.add_argument("document", type=parse_document)
    for action in ("grant", "revoke"):
        access = commands.add_parser(action)
        access.add_argument("principal", choices=USERS)
        access.add_argument("document", type=parse_document)
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.is_dir() or stat.S_IMODE(root.stat().st_mode) != 0o700:
        parser.error("--root must be a private directory from mktemp -d")
    if args.action == "init":
        if any(root.iterdir()):
            parser.error("init requires an empty --root directory")
        if not 1 <= args.port <= 65535:
            parser.error("--port must be between 1 and 65535")
        initialize(root, args.port)
        return
    if not (root / "credentials.json").is_file():
        parser.error("run init before using this fixture")
    config = read_json(root / "credentials.json")
    documents = root / "documents"
    acl_path = root / "acl.json"
    if args.action == "serve":
        serve(root, config)
    elif args.action == "reset":
        reset(root)
    elif args.action == "inspect":
        print(
            json.dumps(
                {
                    "url": f"http://{HOST}:{config['port']}{SHARE}/",
                    "acl": read_json(acl_path),
                    "documents": sorted(path.name for path in documents.glob("*.md")),
                },
                indent=2,
            )
        )
    elif args.action == "edit":
        write_atomic(documents / args.document, args.markdown)
    elif args.action == "delete":
        (documents / args.document).unlink()
    else:
        acl = read_json(acl_path)
        allowed = set(acl.get(args.document, ()))
        if args.action == "grant":
            allowed.add(args.principal)
        else:
            allowed.discard(args.principal)
        acl[args.document] = sorted(allowed)
        write_json(acl_path, acl)


if __name__ == "__main__":
    main()
