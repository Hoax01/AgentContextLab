"""Manage a local llama.cpp server while running the paired experiment CLI."""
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
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("--server", default=r"E:\SteamCloudSmokeTest\llama\llama-server.exe")
    parser.add_argument("--model", default=r"E:\SteamCloudSmokeTest\qwen.gguf")
    parser.add_argument("--port", type=int, default=19003)
    parser.add_argument("--repo-manifest", type=Path, help="Run the trusted repository adapter")
    parser.add_argument("--server-help", action="help")
    args, experiment_args = parser.parse_known_args()
    for path in (args.server, args.model):
        if not Path(path).is_file():
            parser.error(f"Missing file {path}")
    if "--url" in experiment_args:
        parser.error("The managed launcher supplies --url")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", args.port))
    tmp = ROOT / "tmp"
    tmp.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update(TEMP=str(tmp), TMP=str(tmp), PYTHONDONTWRITEBYTECODE="1")
    log_path = ROOT / f"agent-server-{args.port}.log"
    with log_path.open("w", encoding="utf-8") as log:
        server = subprocess.Popen([args.server, "-m", args.model, "--host", "127.0.0.1",
                                   "--port", str(args.port), "-c", "8192", "-np", "1"],
                                  stdout=log, stderr=subprocess.STDOUT, env=env, cwd=ROOT)
        try:
            url = f"http://127.0.0.1:{args.port}"
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError(f"Server exited. See {log_path}")
                try:
                    with urllib.request.urlopen(url + "/health", timeout=2) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError(f"Server startup timed out. See {log_path}")
            if args.repo_manifest:
                module = ["agentlab.repo", str(args.repo_manifest.resolve())]
            else:
                module = ["agentlab.experiment"]
            return subprocess.call([sys.executable, "-B", "-m", *module,
                                    "--url", url, *experiment_args], cwd=ROOT, env=env)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    sys.exit(main())
