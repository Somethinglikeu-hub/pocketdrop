"""PocketDrop entrypoint: start the LAN server.

Usage:
    python run.py [--port 8080] [--pin 1234] [--host 0.0.0.0]
"""

import argparse

from pocketdrop.net import get_lan_ip
from pocketdrop.server import create_app


def main():
    parser = argparse.ArgumentParser(description="PocketDrop LAN server")
    parser.add_argument("--host", default="0.0.0.0", help="bind address (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="port (default 8080)")
    parser.add_argument("--pin", default=None, help="access PIN (default from env, otherwise random)")
    parser.add_argument("--data", default="./data", help="data dir for uploads + clipboard")
    args = parser.parse_args()

    pin = args.pin
    app = create_app({
        "pin": pin,
        "port": args.port,
        "host": get_lan_ip(),
        "data_dir": args.data,
    })

    lan = get_lan_ip()
    print("\n  PocketDrop is running")
    print(f"  On this device : http://localhost:{args.port}")
    print(f"  On the network : http://{lan}:{args.port}")
    print(f"  PIN            : {app.config['POCKETDROP_PIN']}")
    print("  Scan /qr.png from any device on the same Wi-Fi to connect.\n")

    app.run(host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
