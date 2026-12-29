"""Optional short-lived helper for installed adaptive hooks."""

def worker_main():
    import fcntl
    import os
    import socket
    import stat
    import sys
    from pathlib import Path

    path = Path(sys.argv.pop())
    if str(path) != WORKER_PATH:  # noqa: F821
        return
    os.chdir("/")
    folder = path.parent
    st = folder.lstat()
    if (not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid()
            or st.st_mode & 0o077 or folder != Path(__file__).parent):
        return
    # Advisory lock on this exact installed hook. Never unlink a live peer.
    with open(__file__, "rb") as lock, socket.socket(socket.AF_UNIX) as server:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.is_socket() and not path.is_symlink():
            path.unlink()
        os.umask(0o077)
        server.bind(str(path))
        try:
            server.listen(8)
            # Prime only public verified data while the separate cold hook
            # finishes. Missing caches remain retryable on later requests.
            if (folder / INDEX_NAME).is_file():  # noqa: F821
                try:
                    worker_count()
                except (OSError, ValueError, ImportError):
                    pass
            server.settimeout(90)
            while True:
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    return
                with conn:
                    try:
                        serve_one(conn)
                    except Exception:
                        pass  # An incomplete request never affects another event.
        finally:
            path.unlink(missing_ok=True)


def worker_count():
    # Share public ranks only. Each event gets a fresh private piece cache.
    if not hasattr(worker_count, "rank"):
        worker_count.rank = _lookup(_verified_vocab())  # noqa: F821
    return offline_count(worker_count.rank)  # noqa: F821


def serve_one(conn):
    import json
    import os
    import sys

    conn.settimeout(2)
    with conn.makefile('rb') as f:
        header = f.read(5)
        length = int.from_bytes(header[1:], 'big')
        if len(header) != 5 or length > MAX_EVENT or header[0] > 3:  # noqa: F821
            return
        data = f.read(length)
        if len(data) != length:
            return
        os.environ["DOBI_SAVE_AUTO"] = "0" if header[0] & 1 else "1"
        os.environ["TOKEN_USE_HARNESS_DISPLAY"] = "1" if header[0] & 2 else "0"
        reply = adaptive_result(json.loads(data), sys.argv[1], sys.argv[3:], handle, OFF, worker_count)  # noqa: F821
        out = (dump(reply) + "\n").encode() if reply else b""  # noqa: F821
        conn.sendall(len(out).to_bytes(4, 'big') + out)


def launch_worker():
    import os
    import subprocess
    import sys

    keep = ("HOME", "TMPDIR", "TMP", "TEMP", "TIKTOKEN_CACHE_DIR", "DATA_GYM_CACHE_DIR")
    subprocess.Popen([sys.executable, "-I", "-S", "-B", *sys.argv, "--worker", WORKER_PATH],  # noqa: F821
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True, cwd="/",
                     env={k: os.environ[k] for k in keep if k in os.environ})


if __name__ == "__main__":
    import sys
    if sys.argv[-2:-1] == ["--worker"]:
        del sys.argv[-2]
        try:
            worker_main()
        except Exception:
            pass
        sys.exit()
    if sys.argv[-1:] == ["--start-worker"]:
        sys.argv.pop()
        try:
            launch_worker()
        except OSError:
            pass
