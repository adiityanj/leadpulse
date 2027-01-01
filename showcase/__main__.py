import argparse
import logging
import os
import secrets
import sys
import uvicorn
from getpass import getpass
from .policy import Gemini
from .server import create

parser = argparse.ArgumentParser()
parser.add_argument(
    "--gemini-model", help="Explicitly enable external checks for synthetic samples"
)
parser.add_argument("--port", type=int, default=8765)
parser.add_argument("--db", default="showcase.db")
args = parser.parse_args()
provider = None
if args.gemini_model:
    if not sys.stdin.isatty():
        parser.error("Gemini requires an interactive private terminal")
    os.environ["REDIS_URL"] = ""
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "false"
    for name in ("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"):
        os.environ[name] = "false"
    logging.getLogger("app.agent.gemini").disabled = True
    key = getpass("Dedicated Gemini key: ").strip()
    if not key:
        parser.error("A dedicated key is required")
    provider = Gemini(key, args.gemini_model)
token = os.environ.get("SHOWCASE_STAFF_KEY") or secrets.token_urlsafe(24)
if not os.environ.get("SHOWCASE_STAFF_KEY"):
    print("Temporary staff key (copy privately):", token, flush=True)
uvicorn.run(
    create(args.db, {token: "kiteboard"}, provider),
    host="127.0.0.1",
    port=args.port,
    access_log=False,
)
