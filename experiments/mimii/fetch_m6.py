"""Resumable parallel download of one MIMII zip from Zenodo, with checksum check."""
import hashlib, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

URL = "https://zenodo.org/api/records/3384388/files/-6_dB_slider.zip/content"
MD5 = "49913eda7d37f182cbf8ed5c984140e0"
OUT = "m6_dB_slider.zip"
CHUNK = 64 * 1024 * 1024
WORKERS = 8
DEADLINE = time.time() + float(sys.argv[1]) if len(sys.argv) > 1 else None

size = int(subprocess.run(
    ["curl", "-sS", "-L", "-r", "0-0", "-D", "-", "-o", "/dev/null", URL],
    capture_output=True, text=True, check=True).stdout.lower().split("content-range: bytes 0-0/")[1].split()[0])
parts = [(i, s, min(s + CHUNK, size) - 1) for i, s in enumerate(range(0, size, CHUNK))]
os.makedirs("parts", exist_ok=True)


def get(part):
    i, a, b = part
    path, want = f"parts/{i:04d}", b - a + 1
    for _ in range(5):
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if have == want:
            return want
        if DEADLINE and time.time() > DEADLINE:
            return 0
        with open(path, "ab") as f:
            subprocess.run(["curl", "-sS", "-L", "-m", "240", "-r", f"{a + have}-{b}", URL], stdout=f, stderr=subprocess.DEVNULL)
    return want if os.path.getsize(path) == want else 0


t = time.time()
with ThreadPoolExecutor(WORKERS) as ex:
    done = sum(f.result() for f in as_completed([ex.submit(get, p) for p in parts]))
have = sum(os.path.getsize(f"parts/{p[0]:04d}") for p in parts if os.path.exists(f"parts/{p[0]:04d}"))
print(f"{have/1e9:.2f} of {size/1e9:.2f} GB after {time.time()-t:.0f}s")
if have == size:
    h = hashlib.md5()
    with open(OUT, "wb") as out:
        for i, _, _ in parts:
            with open(f"parts/{i:04d}", "rb") as f:
                while b := f.read(1 << 22):
                    out.write(b); h.update(b)
            os.remove(f"parts/{i:04d}")
    print("checksum ok" if h.hexdigest() == MD5 else "CHECKSUM MISMATCH")
