"""Lokaler Update-Server für den Update-Test: liefert einen Build-Ordner (dist\\) aus wie ein Gitea-Release.

  .venv\\Scripts\\python.exe tools\\update_testserver.py dist [--port 8765]

Dazu einen Testbuild mit älterer Version und dieser Adresse installieren (Ablauf: docs/RELEASE.md):
  tools\\build.py --version 0.3.99 --first-check 5 --out dist-test
                  --update-url http://127.0.0.1:8765/api/v1/repos/Max/etikettomat/releases/latest
Der Ordner muss update.json und update.json.sig (build.py --sign) sowie das Setup enthalten.
"""
import argparse
import http.server
import json
import os
import sys
from datetime import datetime

REPO = "/Max/etikettomat"


def main():
    for stream in (sys.stdout, sys.stderr):           # Umleitung in Datei/Pipe: Sonderzeichen nicht abstuerzen lassen
        stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    folder = os.path.abspath(args.folder)
    with open(os.path.join(folder, "update.json"), encoding="utf-8") as f:
        man = json.load(f)
    tag = f"v{man['version']}"
    base = f"http://127.0.0.1:{args.port}"
    names = [man["file"], "update.json", "update.json.sig"]
    release = {"tag_name": tag, "name": f"Etikettomat {man['version']} (Test)", "draft": False, "prerelease": False,
               "body": "Lokaler Update-Test", "html_url": f"{base}{REPO}/releases/tag/{tag}",
               "assets": [{"name": n, "size": os.path.getsize(os.path.join(folder, n)),
                           "browser_download_url": f"{base}{REPO}/releases/download/{tag}/{n}"} for n in names]}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == f"/api/v1/repos{REPO}/releases/latest":
                body = json.dumps(release).encode()
            elif self.path.startswith(f"{REPO}/releases/download/{tag}/") and self.path.rsplit("/", 1)[1] in names:
                with open(os.path.join(folder, self.path.rsplit("/", 1)[1]), "rb") as f:
                    body = f.read()
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *a):
            print(f"{datetime.now():%H:%M:%S} {self.client_address[0]} {fmt % a}", flush=True)

    print(f"Update-Testserver: {base}/api/v1/repos{REPO}/releases/latest -> {tag} ({folder})", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
