import json
import os
import pathlib
import signal
import socket
import subprocess as sp
import time
import urllib.request

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
url = "http://127.0.0.1:" + str(port)
env = dict(
    HOME=os.environ["HOME"],
    PATH=os.environ["PATH"],
    OLLAMA_HOST=url,
    OLLAMA_NO_CLOUD="1",
    OLLAMA_NUM_PARALLEL="1",
    OLLAMA_CONTEXT_LENGTH="32768",
    OLLAMA_KEEP_ALIVE="30m",
    OLLAMA_NOPRUNE="1",
)
p = sp.Popen(
    ["ollama", "serve"],
    env=env,
    stdout=sp.DEVNULL,
    stderr=sp.DEVNULL,
    start_new_session=True,
)
try:
    time.sleep(1)
    assert p.poll() is None

    def post(route, data):
        return json.load(
            urllib.request.urlopen(
                urllib.request.Request(
                    url + route,
                    json.dumps(data).encode(),
                    {"Content-Type": "application/json"},
                ),
                timeout=120,
            )
        )

    for model in ["qwen4:latest", "granite3.3:8b"]:
        print(model, post("/api/show", dict(model=model))["capabilities"], flush=True)
    print(
        post(
            "/api/generate",
            dict(model="qwen4:latest", stream=False, prompt="", keep_alive="30m"),
        )["done"],
        flush=True,
    )
    pathlib.Path("endpoint").write_text(url)
    while not pathlib.Path("stop").exists() and p.poll() is None:
        time.sleep(1)
finally:
    if p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)
