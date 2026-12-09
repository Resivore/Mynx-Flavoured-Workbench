"""A local WebView2 document and a small, origin-checked native message protocol."""

import json
import logging
import os
import secrets
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

from tools import workbench_dashboard as dashboard

from .common import atomic, child, fingerprint, import_path, load, plain, require
from .engine import Engine

ASSETS = Path(__file__).parent
logger = logging.getLogger(__name__)
ACTIONS = {
    "refresh": (),
    "client": ("ids",),
    "package": ("ids", "full", "third"),
    "undo": (),
    "zip": (),
    "folder": (),
    "approve": ("ids",),
    "baseline": (),
    "confirm": ("key", "ids"),
    "third": (),
    "rollback": ("key",),
    "rule": ("uid", "side", "enrolled", "pin"),
    "packages": (),
    "logs": (),
}


def document(token):
    script = (ASSETS / "desktop.js").read_text("utf-8").replace("__SESSION__", token)
    components = {
        "HEAD": "<style>" + (ASSETS / "desktop.css").read_text("utf-8") + "</style>",
        "NAV": '<nav id="desk-nav" aria-label="Workbench views"></nav>',
        "VIEW": (ASSETS / "desktop.html").read_text("utf-8"),
        "DETAIL": 'if (project.deployment) cell.appendChild(element("p", "muted", project.deployment));',
        "REFRESH": """
          document.addEventListener("workbench-records", e => {
            for (const kind of ["project", "resource_pack"]) {
              recordsByKind[kind] = e.detail.records.filter(r => r.kind === kind)
                .map((r, defaultIndex) => {
                  const i = e.detail.items.find(item => item.uid === r.uuid);
                  const deployment = i ? "Installed client · " + i.client.installed +
                    (i.client.pending ? " · Update available" : "") +
                    (i.server.pending ? " · Server update " + (e.detail.confirmed ? "available" : "estimated") : "") : "";
                  return {...r, defaultIndex, deployment};
                });
            }
            sourceProvenance.hidden = false;
            sourceProvenance.textContent = "main · " + e.detail.head.slice(0, 7) + " · ";
            generatedElement.textContent = formatLocalDate(Date.now());
            configureTable(); updateViewControls(); render();
          });
        """,
        "SCRIPT": "<script>" + script + "</script>",
    }
    html = dashboard.render_dashboard([], local_components=components)
    policy = (
        "default-src 'none'; script-src 'nonce-" + token + "'; style-src 'unsafe-inline'; "
        "img-src data:; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
    )
    return html.replace(
        "<head>", '<head><meta http-equiv="Content-Security-Policy" content="' + policy + '">'
    ).replace("<script>", '<script nonce="' + token + '">')


def validate_message(source, data, token, trusted):
    require(source == trusted and isinstance(data, dict) and data.get("session") == token, "Untrusted document.")
    action = data.get("action")
    require(isinstance(action, str) and action in ACTIONS, "Unknown desktop action.")
    args = data.get("args")
    require(isinstance(args, dict) and set(args) == set(ACTIONS[action]), "Invalid action arguments.")
    if "ids" in args:
        require(
            isinstance(args["ids"], list)
            and len(args["ids"]) <= 1000
            and all(isinstance(k, str) and len(k) <= 140 for k in args["ids"])
            and len(args["ids"]) == len(set(args["ids"])),
            "Invalid selection.",
        )
    for key in ("enrolled", "full", "third"):
        if key in args:
            require(type(args[key]) is bool, "Invalid option.")
    for key in ("uid", "side", "key", "pin"):
        if key in args and not (key == "pin" and args[key] is None):
            require(isinstance(args[key], str) and len(args[key]) <= 128, "Invalid identifier.")
    return action, args


class Controller:
    def __init__(self, engine, token):
        self.engine, self.token = engine, token
        self.lock = threading.Lock()
        self.snapshot = None

    def stamp(self):
        e = self.engine
        return fingerprint([e.catalog.head, e.rows, e.policy, e.server.state])

    def handle(self, action, args, stamp):
        e = self.engine
        if action in ("packages", "logs"):
            os.startfile(str(e.server.packages if action == "packages" else child(e.local, "desktop.log")))
            return
        if action != "refresh":
            require(stamp == self.snapshot and stamp, "Refresh before applying changes.")
        e.refresh()
        if action == "refresh":
            e.message = ""
            return
        require(self.stamp() == stamp, "Inventory or main changed. Refresh and review the new plan.")
        require(not e.catalog.stale, e.catalog.stale)
        s = e.server

        def confirm(message):
            return self.window.create_confirmation_dialog("Mynx Workbench", message)

        if action == "rule":
            e.rule(**args)
        elif action == "undo":
            if confirm("Restore the last client batch and its pack selection? World data is outside this backup."):
                e.undo()
        elif action in ("package", "client"):
            side = "client" if action == "client" else "server"
            ids = args["ids"]
            failed = [
                i["name"]
                for u, i in e.items.items()
                if "FAIL" in i[side]["runtime"]
                and (u in ids if ids else i[side]["enrolled"] and (i[side]["pending"] or args.get("full")))
            ]
            if failed and not confirm("Proceed despite recorded runtime failures for " + ", ".join(failed) + "?"):
                return
            if action == "client":
                e.client_update(ids, bool(failed))
            else:
                desired = e.selection(ids, side, args["full"], bool(failed))
                key = s.prepare(desired, args["full"], args["third"])
                e.message = "Package prepared · " + key[:8]
        elif action in ("zip", "folder", "third"):
            import webview

            mode = webview.FileDialog.FOLDER if action == "folder" else webview.FileDialog.OPEN
            types = {"zip": ("Server inventory (*.zip)",), "third": ("JAR (*.jar)",)}.get(action, ())
            selected = self.window.create_file_dialog(mode, allow_multiple=False, file_types=types)
            if selected:
                path = import_path(selected[0], e.config)
                if action == "third":
                    if confirm(
                        "Include this manually supplied JAR in a private server package? Confirm server applicability and permission to include these bytes."
                    ):
                        s.add_third(path)
                else:
                    s.scan(path)
                    e.message = "Inventory imported. Review the differences before approving corrections."
        elif action == "baseline" and confirm(
            "Confirm that the recorded Workbench releases and exact filenames match your server? This enables packages from that baseline."
        ):
            s.approve([], manual=True)
        elif action == "approve" and confirm(
            "Record the selected corrections on main and confirm the matching inventory entries?"
        ):
            s.approve(args["ids"])
        elif action == "confirm" and confirm(
            "Confirm that the selected exact changes from this package were actually deployed?"
        ):
            s.confirm(args["key"], args["ids"])
        elif action == "rollback":
            key = s.prepare({}, rollback=args["key"])
            e.message = "Rollback package prepared · " + key[:8]
        e.refresh(remote=action in ("approve", "confirm"))

    def reply(self, response):
        from System import Action

        native = self.window.native
        payload = json.dumps(response, ensure_ascii=True)
        native.BeginInvoke(Action(lambda: native.webview.CoreWebView2.PostWebMessageAsJson(payload)))

    def receive(self, sender, event):
        try:
            raw = str(event.WebMessageAsJson)
            require(len(raw) < 64000, "Request too large.")
            data = json.loads(raw)
            action, args = validate_message(str(event.Source), data, self.token, self.trusted)
        except (TypeError, ValueError):
            logger.warning("Rejected desktop message")
            return
        if not self.lock.acquire(False):
            return

        def work():
            try:
                self.handle(action, args, data.get("stamp"))
                self.snapshot = self.stamp()
                state = self.engine.view()
                state["records"] = [
                    dashboard._project_payload(r) for r in self.engine.catalog.records(self.engine.scanner)
                ]
                self.reply({"state": state, "stamp": self.snapshot})
                logger.info(
                    "Completed %s; client pending %s; server pending %s",
                    action,
                    sum(i["client"]["pending"] for i in state["items"]),
                    sum(i["server"]["pending"] for i in state["items"]),
                )
            except Exception as exc:
                logger.exception("Desktop operation failed: %s", action)
                self.reply({"error": str(exc)[:650] or "Operation failed. See the application log."})
            finally:
                self.lock.release()

        threading.Thread(target=work, daemon=False).start()

    def secure_window(self):
        control = self.window.native.webview
        backend = self.window.native.browser
        control.WebMessageReceived -= backend.on_script_notify

        def navigation(sender, event):
            if str(event.Uri) != self.trusted:
                event.Cancel = True
                open_external(str(event.Uri), getattr(event, "IsUserInitiated", False))

        def ready(sender, event):
            if event is not None and not event.IsSuccess:
                logger.error("WebView2 initialization failed")
                return
            core = control.CoreWebView2
            core.NewWindowRequested -= backend.on_new_window_request

            def popup(sender, event):
                event.Handled = True
                open_external(str(event.Uri), event.IsUserInitiated)

            core.NewWindowRequested += popup
            core.FrameNavigationStarting += lambda sender, event: setattr(event, "Cancel", True)
            core.Settings.AreHostObjectsAllowed = False
            core.Settings.AreDevToolsEnabled = False
            core.Settings.AreDefaultContextMenusEnabled = False
            control.AllowExternalDrop = False
            core.Navigate(self.trusted)

        control.NavigationStarting += navigation
        control.WebMessageReceived += self.receive
        if control.CoreWebView2:
            ready(control, None)
        else:
            control.CoreWebView2InitializationCompleted += ready


def open_external(url, user_initiated):
    parsed = urlsplit(url)
    if user_initiated and parsed.scheme in ("https", "http") and parsed.hostname:
        webbrowser.open(url)


def main(repo):
    import ctypes
    import msvcrt
    from logging.handlers import RotatingFileHandler

    import webview

    local = plain(Path(os.environ["LOCALAPPDATA"]) / "Mynx Workbench")
    local.mkdir(exist_ok=True)
    with child(local, "desktop.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            ctypes.windll.user32.MessageBoxW(None, "Mynx Workbench is already open.", "Mynx Workbench", 0)
            return
        logging.basicConfig(
            level=logging.INFO,
            handlers=[
                RotatingFileHandler(
                    child(local, "desktop.log"), maxBytes=2_000_000, backupCount=2, encoding="utf-8"
                )
            ],
        )
        token = secrets.token_urlsafe(32)
        config = load(child(local, "config.json"))
        engine = Engine(plain(Path(config.get("repository", repo))), local, config)
        controller = Controller(engine, token)
        entry = child(local, "window.html")
        atomic(entry, document(token).encode("utf-8"))
        controller.trusted = entry.as_uri()
        window = webview.create_window(
            "Mynx Workbench",
            html="<html></html>",
            width=1330,
            height=850,
            min_size=(840, 560),
            background_color="#0c2118",
        )
        controller.window = window
        window.events.before_show += controller.secure_window
        window.events.closing += lambda: not controller.lock.locked()
        webview.settings["ALLOW_DOWNLOADS"] = False
        webview.start(
            gui="edgechromium", debug=False, private_mode=True, storage_path=str(child(local, "webview"))
        )
