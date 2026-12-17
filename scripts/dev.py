"""One command starts an aligned local API, worker and frontend. Stops only owned processes."""
import os
import argparse
import ipaddress
import json
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    python=ROOT/".venv/bin/python"
    if python.is_file() and Path(sys.prefix).resolve()!=python.parent.parent.resolve():
        os.execv(str(python),[str(python),str(Path(__file__).resolve()),*sys.argv[1:]])
    from dotenv import load_dotenv
    load_dotenv(ROOT/".env",override=False)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lan",action="store_true",help="Use the Wi-Fi address saved by enable-lan.ps1.")
    args=parser.parse_args()
    env=os.environ.copy()
    lan_host=env.get("DEV_LAN_HOST","")
    if args.lan and not lan_host:
        saved=ROOT/".qa-tools/lan-network.json"
        if not saved.is_file():
            raise SystemExit("Run scripts/enable-lan.ps1 in Windows first, then retry npm run dev:lan.")
        lan_host=json.loads(saved.read_text(encoding="utf-8-sig"))["wifiAddress"]
    if lan_host:
        address=ipaddress.ip_address(lan_host)
        if not address.is_private or address.is_loopback or address.version!=4:
            raise SystemExit("LAN preview needs a private Wi-Fi IPv4 address.")
        if env.get("PAYMENT_MODE")=="daraja-live":
            raise SystemExit("Use HTTPS hosting for real-money operation, not LAN preview.")

    frontend_port=int(env.get("DEV_FRONTEND_PORT","5173"))
    backend_port=int(env.get("PORT","3000"))
    if frontend_port==backend_port:
        raise SystemExit("Frontend and API need different ports.")
    for port in (frontend_port,backend_port):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:
                probe.bind(("127.0.0.1",port))
            except OSError:
                raise SystemExit(f"Port {port} is already in use. Stop the existing app terminal with Ctrl+C first; no process was killed.")
    share_origin=f"http://{lan_host or 'localhost'}:{frontend_port}"
    env.update(APP_ORIGIN=share_origin,HOST="127.0.0.1",PORT=str(backend_port))
    if lan_host:
        env["DEV_ALLOWED_ORIGINS"]=f"http://localhost:{frontend_port},http://127.0.0.1:{frontend_port}"
    # Vite's proxy targets port 3000; custom API ports are explicit through API_TARGET.
    env["API_TARGET"]=f"http://127.0.0.1:{backend_port}"
    interpreter = str(ROOT/".venv/bin/python") if (ROOT/".venv/bin/python").is_file() else sys.executable
    owned=[]
    def stop(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stop)
    try:
        owned.append(subprocess.Popen([interpreter,"backend/server.py"],cwd=ROOT,env=env,start_new_session=True))
        # The API performs migrations before the worker starts.
        for _ in range(100):
            if owned[0].poll() is not None:
                raise SystemExit("API failed to start; check its error above.")
            try:
                with socket.create_connection(("127.0.0.1",backend_port),timeout=.1):
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise SystemExit("API did not become ready.")
        owned.append(subprocess.Popen([interpreter,"backend/worker.py"],cwd=ROOT,env=env,start_new_session=True))
        frontend_args=["npm","run","dev","--","--port",str(frontend_port),"--strictPort"]
        if lan_host:
            frontend_args += ["--host","0.0.0.0"]
        owned.append(subprocess.Popen(frontend_args,cwd=ROOT/"frontend",env=env,start_new_session=True))
        print(f"Open {share_origin} — payment mode: {env.get('PAYMENT_MODE','disabled')}",flush=True)
        while all(process.poll() is None for process in owned):
            time.sleep(.3)
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(owned):
            try:
                os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
        for process in owned:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

if __name__=="__main__":
    main()
