"""Start a local llama.cpp server for the duration of an experiment."""
import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default=r"E:\SteamCloudSmokeTest\llama\llama-server.exe")
    parser.add_argument("--model", default=r"E:\SteamCloudSmokeTest\qwen.gguf")
    parser.add_argument("--port", type=int, default=19002)
    args, lab_args = parser.parse_known_args()
    for path in (args.server, args.model):
        if not Path(path).is_file():
            parser.error(f"Missing file {path}")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", args.port))
    tmp = ROOT / "tmp"
    tmp.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update(TEMP=str(tmp), TMP=str(tmp), PYTHONDONTWRITEBYTECODE="1")
    with (ROOT / "server.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen([args.server, "-m", args.model, "--host", "127.0.0.1",
                                   "--port", str(args.port), "-c", "2048", "-np", "1"],
                                  stdout=log, stderr=subprocess.STDOUT, env=env, cwd=ROOT)
        try:
            url = f"http://127.0.0.1:{args.port}"
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("Server exited. See server.log")
                try:
                    with urllib.request.urlopen(url + "/health", timeout=2) as r:
                        if r.status == 200:
                            break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError("Server startup timed out")
            return subprocess.call([sys.executable, "-B", str(ROOT / "lab.py"),
                                    "--url", url, *lab_args], env=env, cwd=ROOT)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    sys.exit(main())
