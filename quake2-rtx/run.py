#!/usr/bin/env python3
"""Launch one Quake II RTX game and an auxiliary path tracer on the second GPU."""

import argparse
import os
from pathlib import Path
import select
import signal
import shutil
import socket
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=("single", "split"), default="split")
parser.add_argument("--map", help="Play a level interactively, e.g. demo1")
parser.add_argument("--size", default="1280x720")
parser.add_argument("--output", type=Path)
opts = parser.parse_args()
if opts.mode == "split" and not os.environ.get("Q2RTX_WORKER_DISPLAY"):
    parser.error("set Q2RTX_WORKER_DISPLAY to the X11 display served by GPU1")
if (
    opts.output
    and opts.output.exists()
    and (not opts.output.is_dir() or any(opts.output.iterdir()))
):
    parser.error("--output must point to a new or empty directory")
run = (
    opts.output.resolve()
    if opts.output
    else Path(tempfile.mkdtemp(prefix="q2rtx-", dir=root))
)
run.mkdir(parents=True, exist_ok=True)
geometry = opts.size + "+0+0"
runtime = root / "runtime"
env = dict(
    os.environ,
    DISPLAY=os.environ.get("DISPLAY", ":0"),
    SDL_VIDEODRIVER="x11",
    SDL_AUDIODRIVER="dummy",
    NO_COLOR="1",
)
children = []


def request_shutdown(signum, frame):
    raise SystemExit(128 + signum)


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGHUP, request_shutdown)


def launch(role, sock=None, ready=None):
    xdg = run / role
    xdg.mkdir(exist_ok=True)
    local = dict(env, XDG_DATA_HOME=str(xdg))
    if opts.output:
        local["Q2RTX_SPLIT_AUDIT"] = str(run)
    args = [str(root / "source" / "q2rtx")]
    settings = dict(
        basedir=runtime,
        vid_rtx=1,
        vid_fullscreen=0,
        vid_geometry=geometry,
        vid_vsync=0,
        drs_enable=0,
        viewsize=100,
        s_enable=0,
        sli=0,
        logfile=1,
        logfile_flush=1,
        cl_maxfps=0,
        tm_reinhard=1,
        tm_min_luminance=0.006,
        tm_max_luminance=0.006,
        con_notifytime=0,
    )
    if role != "worker" and os.environ.get("Q2RTX_MASTER_FULLSCREEN") == "1":
        settings.update(vid_fullscreen=1, vid_modelist="desktop")
    fds = []
    if sock:
        local.update(Q2RTX_SPLIT_ROLE=role, Q2RTX_SPLIT_FD=str(sock.fileno()))
        fds.append(sock.fileno())
    if ready is not None:
        local["Q2RTX_SPLIT_READY"] = str(ready)
        fds.append(ready)
    if role == "worker":
        local["DISPLAY"] = os.environ["Q2RTX_WORKER_DISPLAY"]
        level = ["+demo", "split-bootstrap"]
        settings["timedemo"] = 1
    elif opts.map:
        level = ["+map", opts.map]
    else:
        settings.update(timedemo=1, nextserver="quit")
        level = ["+demo", "q2demo1"]
    for k, v in settings.items():
        args += ["+set", k, str(v)]
    with (run / (role + ".stdout")).open("w") as out:
        proc = subprocess.Popen(
            args + level,
            cwd=runtime,
            env=local,
            pass_fds=fds,
            stdout=out,
            stderr=subprocess.STDOUT,
        )
    children.append(proc)
    return proc


try:
    if opts.mode == "single":
        code = launch("master").wait()
    else:
        master_sock, worker_sock = socket.socketpair()
        read, write = os.pipe()
        master = launch("master", master_sock, write)
        master_sock.close()
        os.close(write)
        if not select.select([read], [], [], 120)[0] or os.read(read, 1) != b"B":
            raise RuntimeError("Master did not produce a bootstrap demo")
        os.close(read)
        master_demo = next((run / "master").rglob("split-bootstrap.dm2"))
        worker_demo = run / "worker" / master_demo.relative_to(run / "master")
        worker_demo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(master_demo, worker_demo)
        worker = launch("worker", worker_sock)
        worker_sock.close()
        while master.poll() is None:
            if worker.poll() is not None and master.poll() is None:
                time.sleep(0.75)
                if master.poll() is None:
                    raise RuntimeError(f"Render worker exited ({worker.returncode})")
            time.sleep(0.12)
        code = master.returncode
    raise SystemExit(code)
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
    for child in children:
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
