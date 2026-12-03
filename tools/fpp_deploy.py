"""Send the show brain to your FPP controller (Kulp K-series, Falcon, Pi/BeagleBone running FPP) over Wi-Fi.

    python tools/fpp_deploy.py --install             first time: installs it as a service (starts on boot)
    python tools/fpp_deploy.py                       later: updates it (waits for a playing song to end)
    python tools/fpp_deploy.py --host 192.168.1.40   if it can't find the controller by itself

Builds the intermission patterns first if they aren't built yet (tools/kulp_pattern_clips.py + kulp_pictures.py).
"""
import argparse, io, json, subprocess, sys, tarfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def post(url, data, ctype="application/octet-stream", timeout=300):
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": ctype})
    return urllib.request.urlopen(req, timeout=timeout).read().decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--host")
    a = ap.parse_args()
    import kulp_setup as ks
    if a.host:
        (ROOT / "data" / "kulp_ip.txt").write_text("http://" + a.host)
    base = ks.kulp()
    if not ks._alive(base):
        sys.exit(f"No FPP controller answered (tried {base}). Give its address: --host 192.168.x.x")
    print("controller:", base)
    clips = ROOT / "data" / "clips"
    if not (clips / "sets.json").exists():
        print("building the intermission patterns (a few minutes, once)...")
        subprocess.run([sys.executable, str(ROOT / "tools" / "kulp_pattern_clips.py")], check=True)
        subprocess.run([sys.executable, str(ROOT / "tools" / "kulp_pictures.py")], check=True)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for p in sorted((ROOT / "tools").glob("*.py")) + sorted((ROOT / "drivers").glob("*.py")) \
                + sorted((ROOT / "pixel_preview").glob("*")) + sorted(clips.glob("*")):
            tar.add(p, p.relative_to(ROOT).as_posix())
        for name in ["kulp_setup.json", "kulp_songs.json", "show.json", "relay.json", "devices.json"]:
            p = ROOT / "data" / name
            if p.exists():
                tar.add(p, f"data/{name}")
        for show in ks.SONGS.values():                       # your songs' light shows
            for p in [ROOT / "data" / "shows" / f"{show}.json", ROOT / "data" / "shows" / f"{show}_pixels.bin"]:
                if p.exists():
                    tar.add(p, p.relative_to(ROOT).as_posix())
        for p in sorted((ROOT / "data" / "fseq").glob("*.taptap.json")):
            tar.add(p, p.relative_to(ROOT).as_posix())
    blob = buf.getvalue()
    script = "show_install.sh" if a.install else "show_update.sh"
    post(f"{base}/api/file/scripts/{script}", (ROOT / "fpp" / script).read_bytes().replace(b"\r\n", b"\n"))
    print(f"uploading {len(blob) // 1024} KB...")
    print(post(f"{base}/api/file/uploads/show.tgz", blob))
    post(f"{base}/api/command", json.dumps({"command": "Run Script", "args": [script, "", ""]}).encode(),
         "application/json")
    log = f"{base}/api/file/uploads/{script.replace('.sh', '.txt')}"
    for _ in range(150):
        time.sleep(4)
        try:
            txt = urllib.request.urlopen(log, timeout=5).read().decode(errors="replace")
        except Exception:
            continue
        if txt.rstrip().endswith("DONE"):
            print(txt[-600:])
            print(f"done - controls: {base.replace('http://', 'http://')}:8790/lights.html")
            return
    print("still going - check", log)


if __name__ == "__main__":
    main()
