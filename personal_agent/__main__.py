"""Run from the checkout with python -m personal_agent."""

import argparse
from pathlib import Path

from .models import Guide, ModelError, Qwen
from .store import Store
from .web import Server


def main():
    parser = argparse.ArgumentParser(description="Run the local Personalized Agent chat UI.")
    parser.add_argument("--model", choices=("guide", "qwen"), default="guide")
    parser.add_argument("--port", type=int, default=8765)
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--temporary", action="store_true", help="Keep all chats in RAM until exit.")
    storage.add_argument("--data-dir", type=Path, default=Path.home() / ".local/share/personalized-agent",
                         help="Private storage directory. Use a different one for a separate profile.")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port between 0 and 65535.")
    try:
        model = Qwen() if args.model == "qwen" else Guide()
        store = Store(None if args.temporary else args.data_dir)
        server = Server(store, model, args.port)
    except (ImportError, ModelError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{model.name} · {'temporary storage' if args.temporary else 'local SQLite history'}")
    print(f"Private link: http://127.0.0.1:{server.server_port}/#{server.token}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        store.close()


if __name__ == "__main__":
    main()
