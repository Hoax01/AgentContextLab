"""Download pinned official Qwen GGUF shards into the local models directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
MODELS = {
    "3b": ("Qwen/Qwen2.5-3B-Instruct-GGUF", "7dabda4d13d513e3e842b20f0d435c732f172cbe", [
        ("qwen2.5-3b-instruct-q4_k_m.gguf", "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d")]),
    "7b": ("Qwen/Qwen2.5-7B-Instruct-GGUF", "bb5d59e06d9551d752d08b292a50eb208b07ab1f", [
        ("qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf", "dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db"),
        ("qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf", "539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a")]),
}
SIZES = {
    "qwen2.5-3b-instruct-q4_k_m.gguf": 2104932768,
    "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf": 3993201344,
    "qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf": 689872288,
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, partial, size):
    chunk_size = 16 * 1024 * 1024
    state = partial.with_suffix(".json")
    completed = set(json.loads(state.read_text())) if state.exists() and partial.exists() else set()
    with partial.open("r+b" if partial.exists() else "wb") as f:
        f.truncate(size)

    def fetch(start):
        end = min(size - 1, start + chunk_size - 1)
        for attempt in range(5):
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "AgentContextLab",
                                                               "Range": f"bytes={start}-{end}"})
                with urllib.request.urlopen(request, timeout=90) as response:
                    if response.status != 206 or response.headers.get("Content-Range", "").split("/")[0] != f"bytes {start}-{end}":
                        raise OSError("Server did not honor the requested byte range")
                    data = response.read()
                if len(data) != end - start + 1:
                    raise OSError("Incomplete range")
                with partial.open("r+b") as f:
                    f.seek(start)
                    f.write(data)
                return start
            except OSError:
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)
    starts = [n for n in range(0, size, chunk_size) if n not in completed]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for future in as_completed([pool.submit(fetch, n) for n in starts]):
            completed.add(future.result())
            state.write_text(json.dumps(sorted(completed)), encoding="utf-8")
            print(f"Range {len(completed)}/{(size + chunk_size - 1) // chunk_size}", flush=True)
    state.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", nargs="*", choices=tuple(MODELS), default=list(MODELS))
    args = parser.parse_args()
    dest = ROOT / "models"
    dest.mkdir(exist_ok=True)
    for size in args.sizes:
        repo, revision, files = MODELS[size]
        for name, expected in files:
            path = dest / name
            if path.is_file() and sha256(path) == expected:
                print("Verified", name, flush=True)
                continue
            partial = path.with_suffix(".gguf.part")
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}"
            download(url, partial, SIZES[name])
            if sha256(partial) != expected:
                raise SystemExit("SHA256 mismatch for " + str(partial))
            partial.replace(path)
            print("Verified", name, flush=True)


if __name__ == "__main__":
    main()
