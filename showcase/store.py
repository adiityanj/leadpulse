"""One local writer. The approved request itself is the durable outbox row."""

import asyncio
import json
import sqlite3
from contextlib import contextmanager, closing
from time import time
from uuid import uuid4
from fastapi import HTTPException

from .policy import SAMPLES


def is_busy(exc):
    # Extended SQLite error codes carry the primary result in the low byte.
    return (getattr(exc, "sqlite_errorcode", 0) & 0xFF) in (
        sqlite3.SQLITE_BUSY,
        sqlite3.SQLITE_LOCKED,
    )


def event(row, message):
    row["history"].append(dict(at=time(), message=message))


class Store:
    def __init__(self, path):
        self.path = path
        with self.tx() as db:
            db.executescript("""
        CREATE TABLE IF NOT EXISTS requests(
         tenant TEXT, id TEXT, body TEXT NOT NULL, PRIMARY KEY(tenant,id));
        CREATE TABLE IF NOT EXISTS tickets(
         tenant TEXT, job TEXT, payload TEXT NOT NULL, PRIMARY KEY(tenant,job));
        """)

    @contextmanager
    def tx(self, *, write=True):
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    def get(self, db, t, i):
        hit = db.execute("SELECT body FROM requests WHERE tenant=? AND id=?", (t, i)).fetchone()
        if hit:
            return json.loads(hit[0])

    def save(self, db, t, row):
        db.execute(
            "INSERT INTO requests VALUES (?,?,?) ON CONFLICT(tenant,id) DO UPDATE SET body=excluded.body",
            (t, row["id"], json.dumps(row)),
        )

    def rows(self, t):
        with self.tx(write=False) as db:
            return [
                dict(json.loads(body), ticket=json.loads(payload) if payload else None)
                for body, payload in db.execute(
                    """SELECT body,payload FROM requests r
                LEFT JOIN tickets s ON s.tenant=r.tenant AND s.job=json_extract(body,'$.job')
                WHERE r.tenant=? ORDER BY r.rowid DESC""",
                    (t,),
                )
            ]

    def intake(self, t, i, sample, d, mode):
        with self.tx() as db:
            row = self.get(db, t, i)
            if row:
                if row["sample"] != sample:
                    raise HTTPException(409, "Event ID reused with different content")
                event(row, "Duplicate ignored · original preserved")
            else:
                row = dict(
                    id=i,
                    sample=sample,
                    text=SAMPLES[sample],
                    mode=mode,
                    state="review",
                    job=None,
                    attempts=0,
                    intent=d.intent,
                    reason=d.reason,
                    sources=d.sources,
                    citation=d.citation,
                    draft=d.answer,
                    route="Billing" if d.intent in ("invoice", "refund") else "Support",
                    history=[],
                )
                event(row, "Consent recorded · synthetic intake")
                event(row, ("Draft ready" if d.answer else "Abstained") + " · " + d.reason)
            self.save(db, t, row)
            return row

    def review(self, t, i, action, route, draft, revision):
        with self.tx() as db:
            r = self.get(db, t, i)
            if not r:
                raise HTTPException(404, "Request unavailable")
            if r["state"] != "review" or revision != len(r["history"]):
                raise HTTPException(409, "Review changed · refresh")
            if action == "reject":
                r["state"] = "rejected"
                event(r, "Staff rejected · no write")
            else:
                if r["route"] != route:
                    r["route"] = route
                    event(r, "Staff routed to " + route)
                if draft != r["draft"]:
                    r["draft"] = draft
                    event(r, "Staff edited draft")
                if action == "approve":
                    if not draft:
                        raise HTTPException(422, "Enter a staff response first")
                    r.update(state="queued", job=str(uuid4()), due=time())
                    event(r, "Staff approved · queued for sandbox")
            self.save(db, t, r)
            return r

    def claim(self):
        # A lease expires after a crash. Never allocate a new effect key.
        with self.tx() as db:
            hit = db.execute(
                """SELECT tenant,body FROM requests
          WHERE json_extract(body,'$.state') IN ('queued','retry','sending')
          AND json_extract(body,'$.due')<=? ORDER BY json_extract(body,'$.due') LIMIT 1""",
                (time(),),
            ).fetchone()
            if not hit:
                return
            t, body = hit
            r = json.loads(body)
            if r["attempts"] >= 3:
                r.update(state="exception")
                event(r, "Lease expired · reconcile sandbox")
                self.save(db, t, r)
                return
            r.update(state="sending", attempts=r["attempts"] + 1, due=time() + 5)
            event(r, f"Sandbox attempt {r['attempts']} of 3")
            self.save(db, t, r)
            return t, r

    async def sandbox(self, t, r):
        if r["sample"] == "Permanent":
            return "exception", "Sandbox rejected · simulated 422"
        payload = dict(id=r["job"], route=r["route"], response=r["draft"])
        with self.tx() as db:
            inserted = db.execute(
                "INSERT INTO tickets VALUES (?,?,?) ON CONFLICT DO NOTHING",
                (t, r["job"], json.dumps(payload)),
            ).rowcount
        if r["sample"] == "Timeout" and r["attempts"] == 1:
            await asyncio.sleep(2)
        return (
            "delivered",
            "Sandbox created ticket" if inserted else "Sandbox confirmed existing ticket",
        )

    async def tick(self):
        claim = self.claim()
        if not claim:
            return
        t, r = claim
        delay = 0
        try:
            state, message = await asyncio.wait_for(self.sandbox(t, r), timeout=0.6)
        except Exception as exc:
            if isinstance(exc, TimeoutError):
                message = "Acknowledgement timed out"
            elif isinstance(exc, sqlite3.OperationalError) and is_busy(exc):
                message = "Sandbox database busy"
            else:
                message = None
            if message is None:
                state, message = "exception", "Connector error · " + type(exc).__name__
            elif r["attempts"] >= 3:
                state, message = "exception", message + " · retry budget exhausted"
            else:
                delay = 2 ** r["attempts"]
                state, message = "retry", f"{message} · retry in {delay}s"
        with self.tx() as db:
            current = self.get(db, t, r["id"])
            if current["state"] != "sending" or current["attempts"] != r["attempts"]:
                return
            current.update(state=state, due=time() + delay if state == "retry" else 0)
            event(current, message)
            self.save(db, t, current)
