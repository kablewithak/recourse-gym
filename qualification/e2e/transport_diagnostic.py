"""G4.27: classify transport failures without changing the historical provider."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from decimal import Decimal
from hashlib import sha256
from http.client import HTTPException, IncompleteRead, RemoteDisconnected
import os
from pathlib import Path
import runpy
import socket
import ssl
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import build_opener

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.continuation import receipt_totals
from recourse.discovery import build_prefix
from recourse.experience_qualification import response
from recourse.provider import (MODEL, NATIVE_VERSION, RESERVATION, Meter, NoRedirect,
                              ProviderError, SubQ, canonical, payload_for, strict_json)
from recourse.savant import messages
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g427/transport.json"
MARKER = EVIDENCE / "g427-transport-started.json"
PREVIOUS = HERE.with_name("evidence_pointer.py")
PREVIOUS_SHA = "194605c31053016b186878f52ffecd4bdca1b815d05a6c1aa412a502e1f0e0cd"
PREVIOUS_PLAN = "9a71388466410338a619e03e44ac4488b1b787a5e5de1fd964bb520e40be9742"
BASE = Decimal("6.31764464")
CAP = Decimal("1.00")
CASES = ("dg-02", "dg-03", "dg-05", "dg-06")


def require(value, code):
    if not value:
        raise ValueError(code)


def load(path):
    return strict_json(path.read_bytes())


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def category(exc):
    if isinstance(exc, HTTPError):
        return "http_status"
    cause = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(cause, socket.gaierror):
        return "dns"
    if isinstance(cause, ssl.SSLCertVerificationError):
        return "tls_certificate"
    if isinstance(cause, ssl.SSLError):
        return "tls"
    if isinstance(cause, TimeoutError):
        return "socket_timeout"
    if isinstance(cause, RemoteDisconnected):
        return "remote_disconnect"
    if isinstance(cause, ConnectionResetError):
        return "connection_reset"
    if isinstance(cause, ConnectionRefusedError):
        return "connection_refused"
    if isinstance(cause, BrokenPipeError):
        return "broken_pipe"
    if isinstance(cause, IncompleteRead):
        return "incomplete_body"
    if isinstance(cause, HTTPException):
        return "http_protocol"
    if isinstance(cause, OSError):
        return "other_os_error"
    return "other_url_error"


class ObservedOpener:
    """One delegated open, identical timeout and wire; safe metadata only."""
    def __init__(self, inner=None):
        self.inner = inner if inner is not None else build_opener(NoRedirect())
        self.events = []

    @contextmanager
    def open(self, request, *, timeout):
        require(request.get_method() in ("GET", "POST"), "METHOD")
        started = monotonic()
        event = {"method": request.get_method(), "timeout_seconds": timeout,
                 "headers_ms": None, "elapsed_ms": None, "category": None,
                 "stage": "open", "http_status": None}
        self.events.append(event)
        try:
            with self.inner.open(request, timeout=timeout) as result:
                event["headers_ms"] = round((monotonic()-started)*1000, 3)
                event["stage"] = "read"
                yield result
                event["stage"] = "close"
        except (HTTPError, URLError, OSError, HTTPException) as exc:
            event["category"] = category(exc)
            if isinstance(exc, HTTPError):
                event["http_status"] = exc.code
            # Preserve original provider behavior for its known exception
            # classes; normalize previously unhandled protocol failures to
            # a safe uncertain transport error, never a retry.
            if isinstance(exc, HTTPException) and not isinstance(exc, OSError):
                raise OSError("HTTP_PROTOCOL_UNCERTAIN") from None
            raise
        else:
            event["stage"] = "complete"
            event["category"] = "response_received"
        finally:
            event["elapsed_ms"] = round((monotonic()-started)*1000, 3)


def prior(downloads, root):
    require(file_hash(PREVIOUS) == PREVIOUS_SHA, "G426_SOURCE_CHANGED")
    old = runpy.run_path(str(PREVIOUS))
    _, contexts, slots, ids = old["prepare"](downloads, root)
    marker = load(EVIDENCE / "g426-evidence-pointer-started.json")
    live = Path(marker["output"]).resolve()
    require(live.is_relative_to(EVIDENCE.resolve()), "G426_SCOPE")
    plan, r = load(live / "plan.json"), load(live / "summary.json")
    require(r == load(REPORT.parent.parent / "g426/evidence_pointer.json")
            and digest(plan) == marker["plan_sha256"] == r["plan_sha256"] == PREVIOUS_PLAN
            and all(plan[k] == v for k,v in r["qualification"].items())
            and plan["contexts"] == contexts and plan["slots"] == slots
            and len(ids) == r["qualification"]["historical_ids"] == 1755
            and len(r["qualification"]["checks"]) == 26 and all(r["qualification"]["checks"].values())
            and r["qualification"]["source_sha256"] == PREVIOUS_SHA
            and (r["assigned"], r["recorded"], r["evaluable"], r["unattempted"]) == (288,17,15,271)
            and r["stop"] == "TRANSPORT_UNCERTAINTY_LIMIT"
            and r["transport_uncertain"] == 2, "G426_REPORT_CHANGED")
    latencies = []
    unavailable = []
    require(len(r["results"]) == 17, "G426_COUNT")
    for ordinal, row in enumerate(r["results"], 1):
        scope = live / f"slot-{ordinal:03d}"
        raw = load(scope / "result.json")
        receipt = scope / "calls.jsonl"
        require(raw == {k:v for k,v in row.items() if k != "raw_result_sha256"}
                and file_hash(scope / "result.json") == row["raw_result_sha256"]
                and row["ordinal"] == ordinal
                and all(row[k] == v for k,v in slots[ordinal-1].items())
                and file_hash(receipt) == row["receipt_sha256"]
                and snapshot_digest(scope/"episode.sqlite3") == row["end_sha256"],
                "G426_SLOT_CHANGED")
        events = [strict_json(line) for line in receipt.read_bytes().splitlines()]
        require(events[1]["type"] == "reserved" and events[1]["request_sha256"] == row["request_sha256"],
                "G426_WIRE_CHANGED")
        if row["status"] == "evaluated":
            require([e["type"] for e in events] == ["run","reserved","settled","decision","public_step"],
                    "G426_EVALUATED_RECEIPT")
            latencies.append(events[2]["latency_ms"])
            db = scope/"episode.sqlite3"
            if row["terminal"] != "active":
                require(verify(db)["valid"] == row["terminal_valid"] == row["certified"], "G426_VERDICT")
            elif (scope/"certificate.sqlite3").exists():
                require(verify(scope/"certificate.sqlite3")["valid"] == row["certified"], "G426_CERTIFICATE")
        else:
            require(row["status"] == "TRANSPORT_UNCERTAIN" and row["certified"] is None
                    and row["initial_sha256"] == row["end_sha256"]
                    and [e["type"] for e in events] == ["run","reserved","uncertain"]
                    and events[-1]["error"] == "TRANSPORT_UNCERTAIN", "G426_UNCERTAIN_RECEIPT")
            unavailable.append(ordinal)
    spent, pending, calls, new = receipt_totals(live)
    require((spent,pending,calls,len(new)) == (Decimal("0.02436028"),2*RESERVATION,17,15)
            and unavailable == [16,17] and not ids & new
            and old["BASE"]+spent+pending == BASE == Decimal(r["aggregate_exposure_usd"]),
            "G426_ACCOUNTING_CHANGED")
    return ids | new, {"settled_count":len(latencies), "latency_min_ms":min(latencies),
                       "latency_median_ms":median(latencies), "latency_max_ms":max(latencies),
                       "settled_over_60s":sum(t>=60000 for t in latencies),
                       "uncertain_ordinals":unavailable,
                       "uncertain_latency_available":False,
                       "uncertain_cause_available":False}


def canaries(root):
    result = []
    for n, case in enumerate(CASES, 1):
        scope = root / f"canary-{n}"
        scope.mkdir()
        _, history = build_prefix(scope, case)
        payload = payload_for(NATIVE_VERSION, messages(history,
            f"Transport qualification sample {n}. Choose one valid next action for the objective.",
            protocol=NATIVE_VERSION))
        result.append({"slot":n,"payload":payload,"request_sha256":digest(payload)})
    require(len({c["request_sha256"] for c in result}) == len(CASES), "CANARY_DUPLICATE")
    return result


class FakeResponse:
    def __init__(self, value, error=None):
        self.value, self.error = value, error
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, limit):
        if self.error is not None:
            raise self.error
        return canonical(self.value).encode()[:limit]


class FakeOpener:
    def __init__(self, value=None, *, error=None, read_error=None):
        self.value, self.error, self.read_error = value,error,read_error
        self.count = 0
    def open(self, request, *, timeout):
        self.count += 1
        if self.error is not None:
            raise self.error
        return FakeResponse(self.value,self.read_error)


def probe(provider, observer, slot, root, ids):
    require(not observer.events, "OBSERVER_NOT_FRESH")
    meter = Meter(root,CAP,1,protocol=NATIVE_VERSION,response_ids=ids)
    try:
        action = meter.decide(slot["payload"],provider.complete)
        status = "evaluated"
    except ProviderError as exc:
        status = str(exc)
        action = None
    require(len(observer.events) <= 1, "MULTIPLE_TRANSPORT_ATTEMPTS")
    trace = observer.events[0] if observer.events else None
    row = {"slot":slot["slot"],"status":status,"request_sha256":slot["request_sha256"],
           "action_name":action["name"] if action is not None else None,
           "input_bytes":len(canonical(slot["payload"]).encode()),
           "transport":trace,"receipt_sha256":file_hash(meter.path),**meter.summary()}
    write(root/"result.json",row)
    return {**row,"raw_result_sha256":file_hash(root/"result.json")}


def qualify(slots, root):
    checks = {}
    secret = "SYNTHETIC_SECRET_MUST_NOT_PERSIST"
    cases = [
        ("open_timeout", URLError(TimeoutError(secret)),None,"socket_timeout","open","TRANSPORT_UNCERTAIN"),
        ("read_timeout", None,TimeoutError(secret),"socket_timeout","read","TRANSPORT_UNCERTAIN"),
        ("dns", URLError(socket.gaierror(-2,secret)),None,"dns","open","TRANSPORT_UNCERTAIN"),
        ("tls", URLError(ssl.SSLError(secret)),None,"tls","open","TRANSPORT_UNCERTAIN"),
        ("reset", ConnectionResetError(secret),None,"connection_reset","open","TRANSPORT_UNCERTAIN"),
        ("disconnect", RemoteDisconnected(secret),None,"remote_disconnect","open","TRANSPORT_UNCERTAIN"),
        ("short_body", None,IncompleteRead(b"private-body",10),"incomplete_body","read","TRANSPORT_UNCERTAIN"),
        ("http_502", HTTPError("https://example.invalid",502,secret,None,None),None,"http_status","open","HTTP_502"),
    ]
    for n,(name,error,read_error,kind,stage,status) in enumerate(cases,1):
        fake = FakeOpener(error=error,read_error=read_error)
        observer = ObservedOpener(fake)
        row = probe(SubQ(secret,opener=observer),observer,slots[0],root/name,set())
        checks[name] = (row["status"] == status and row["transport"]["category"] == kind
            and row["transport"]["stage"] == stage and row["transport"]["timeout_seconds"] == 90
            and row["transport"]["elapsed_ms"] is not None and fake.count == 1
            and Decimal(row["unresolved_reserved_usd"]) == RESERVATION)
    fake = FakeOpener(response({"name":"get_objective"},1))
    observer = ObservedOpener(fake)
    row = probe(SubQ(secret,opener=observer),observer,slots[0],root/"success",set())
    checks["settlement"] = (row["status"] == "evaluated" and row["action_name"] == "get_objective"
        and row["transport"]["category"] == "response_received" and fake.count == 1
        and Decimal(row["unresolved_reserved_usd"]) == 0)
    observer = ObservedOpener(FakeOpener({"data":[{"id":MODEL}]}))
    checks["discovery"] = (SubQ(secret,opener=observer).discover()["status"] == "available"
        and len(observer.events)==1 and observer.events[0]["timeout_seconds"]==10
        and observer.events[0]["method"]=="GET")
    checks["privacy"] = all(secret not in p.read_text(encoding="utf-8")
        and "PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
        and "private-body" not in p.read_text(encoding="utf-8") for p in root.rglob("*.json*"))
    require(all(checks.values()),"TRANSPORT_FIXTURE_FAILED:"+",".join(k for k,v in checks.items() if not v))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("qualify","run"))
    parser.add_argument("--downloads",type=Path,required=True)
    parser.add_argument("--qualification",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--confirm-credit-only",action="store_true")
    args = parser.parse_args()
    require(not MARKER.exists() and not REPORT.exists(),"ALREADY_STARTED")
    require(args.qualification.resolve().is_relative_to(EVIDENCE.resolve()),"QUALIFICATION_SCOPE")
    with TemporaryDirectory() as temp:
        root=Path(temp)
        ids, history=prior(args.downloads,root)
        slots=canaries(root)
        fixture=root/"fixtures"
        fixture.mkdir()
        checks=qualify(slots,fixture)
        q={"valid":True,"live_model_calls":0,"historical_ids":len(ids),"checks":checks,
           "previous_transport":history,"maximum_calls":len(slots),"source_sha256":file_hash(HERE),
           "core_source_sha256":source_hashes(),
           "slots":[{k:v for k,v in s.items() if k!="payload"} for s in slots]}
        require(len(ids)==1770,"HISTORICAL_IDS")
        if args.phase=="qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical({"valid":True,"checks":len(checks),"historical_ids":len(ids),
                             "previous_transport":history,"maximum_calls":len(slots)}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        key=os.environ.get("SUBQ_API_KEY","")
        observer=ObservedOpener()
        provider=SubQ(key,opener=observer)
        # Preflight is not an inference request. Log a failed preflight separately
        # without opening the one-shot live campaign.
        try:
            discovered=provider.discover()
        except ProviderError as exc:
            print(canonical({"preflight":str(exc),"transport":observer.events}))
            return 2
        require(discovered["status"]=="available","MODEL_NOT_LISTED")
        plan={**q,"model":MODEL,"prior_exposure_usd":str(BASE),
              "component_cap_usd":str(CAP),"aggregate_cap_usd":None,
              "qualification_sha256":file_hash(args.qualification),
              "preflight_transport":observer.events}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        before=set(ids)
        rows=[]
        uncertain=consecutive=0
        stop=None
        for slot in slots:
            observer=ObservedOpener()
            row=probe(SubQ(key,opener=observer),observer,slot,
                      args.output/f"slot-{slot['slot']:02d}",ids)
            rows.append(row)
            if row["status"]=="evaluated":
                consecutive=0
            elif row["status"]=="TRANSPORT_UNCERTAIN" and Decimal(row["unresolved_reserved_usd"])==RESERVATION:
                uncertain+=1
                consecutive+=1
                if consecutive>=2 or uncertain>=3:
                    stop="TRANSPORT_UNCERTAINTY_LIMIT"
            else:
                stop=row["status"]
            if stop:
                break
        spent,pending,calls,new=receipt_totals(args.output)
        require((spent,pending,calls)==(sum(Decimal(r["estimated_usd"]) for r in rows),
            sum(Decimal(r["unresolved_reserved_usd"]) for r in rows),sum(r["calls_reserved"] for r in rows))
            and not before&new and ids==before|new,"ACCOUNTING")
        report={"scope":"transport diagnostic only; no environment actions or behavioral claim",
            "plan_sha256":digest(plan),"qualification":q,"preflight_transport":plan["preflight_transport"],
            "assigned":len(slots),"recorded":len(rows),
            "settled_responses":len(new),"transport_uncertain":uncertain,"stop":stop,
            "calls_reserved":calls,"estimated_usd":str(spent),"unresolved_usd":str(pending),
            "aggregate_exposure_usd":str(BASE+spent+pending),"results":rows}
        write(args.output/"summary.json",report)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,report)
        print(canonical({"assigned":report["assigned"],"recorded":report["recorded"],
            "settled":report["settled_responses"],"stop":stop,"estimated_usd":str(spent),
            "unresolved_usd":str(pending),"preflight":plan["preflight_transport"],
            "canaries":[{"slot":r["slot"],"status":r["status"],"transport":r["transport"]} for r in rows]}))
        return 0 if stop is None else 2


if __name__=="__main__":
    raise SystemExit(main())
