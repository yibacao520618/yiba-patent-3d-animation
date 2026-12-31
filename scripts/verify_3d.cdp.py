# -*- coding: utf-8 -*-
"""无头 Edge + CDP 验证单文件 3D 演示：加载、阶段状态断言与截图。

用法：
  python verify_3d.cdp.py --dir <产物所在目录> --file <demo.html> --out <截图目录> \
      [--ready window.__READY] [--state window.__STATE] [--steps 0,160,395,500,700,855] \
      [--scrub-id scrub] [--edge "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"]

注意：--user-data-dir 一律放系统临时目录，不可放项目目录（否则部署时 EBUSY）。
依赖：websocket-client。
"""
import argparse
import base64
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--file", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ready", default="window.__READY")
    ap.add_argument("--err", default="window.__ERR||null")
    ap.add_argument("--state", default="window.__STATE?window.__STATE():null")
    ap.add_argument("--steps", default="0,160,395,500,700,855")
    ap.add_argument("--scrub-id", default="scrub")
    ap.add_argument("--view-selector", default="")
    ap.add_argument("--width", type=int, default=1500)
    ap.add_argument("--height", type=int, default=940)
    ap.add_argument("--edge", default=r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    HPORT, PORT = free_port(), free_port()

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=args.dir, **k)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", HPORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    URL = f"http://127.0.0.1:{HPORT}/" + urllib.parse.quote(args.file)
    UD = os.path.join(tempfile.gettempdir(), "wb_verify_3d_" + str(int(time.time())))
    p = subprocess.Popen([
        args.edge, "--headless=new", "--no-sandbox", "--disable-gpu",
        f"--remote-debugging-port={PORT}", f"--user-data-dir={UD}", "--hide-scrollbars",
        f"--window-size={args.width},{args.height}", "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def gj(x):
        for _ in range(160):
            try:
                return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{x}", timeout=1).read())
            except Exception:
                time.sleep(0.25)
        return []

    try:
        time.sleep(1.0)
        tgt = next(t for t in gj("/json/list") if t.get("type") == "page")
        ws = __import__("websocket").create_connection(tgt["webSocketDebuggerUrl"], timeout=300)
        mid = [0]

        def c(method, params=None, timeout=300):
            mid[0] += 1
            ws.send(json.dumps({"id": mid[0], "method": method, "params": params or {}}))
            ws.settimeout(timeout)
            while True:
                z = json.loads(ws.recv())
                if z.get("id") == mid[0]:
                    return z.get("result", {})

        def ev(expr):
            r = c("Runtime.evaluate", {"expression": expr, "returnByValue": True})
            return r.get("result", {}).get("value")

        def shot(name):
            r = c("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False}, timeout=300)
            open(os.path.join(args.out, name), "wb").write(base64.b64decode(r["data"]))
            print("shot", name, flush=True)

        c("Runtime.enable")
        c("Page.enable")
        c("Page.navigate", {"url": URL})
        for _ in range(600):
            time.sleep(0.25)
            if ev("!!" + args.ready):
                break
        print("READY", ev("!!" + args.ready), "ERR", ev(args.err), flush=True)
        if args.view_selector:
            c("Runtime.evaluate", {"expression": f"document.querySelector({json.dumps(args.view_selector)})?.click()"})
            time.sleep(1.6)
        for pct in [int(x) for x in args.steps.split(",") if x.strip()]:
            c("Runtime.evaluate", {"expression":
              f"(()=>{{const s=document.getElementById({json.dumps(args.scrub_id)});"
              f"if(s){{s.value={pct};s.dispatchEvent(new Event('input'));}}}})()"})
            time.sleep(1.6)
            print("pct", pct, "state", ev(args.state), flush=True)
            shot(f"stage_{pct:04d}.png")
        print("errors", ev(args.err), flush=True)
        ws.close()
    finally:
        p.terminate()
        srv.shutdown()


if __name__ == "__main__":
    main()
