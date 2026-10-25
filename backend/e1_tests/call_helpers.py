import time
from conftest import make_owner
from study_helpers import setup_business, complete_and_wait
FILES = [("tscheck_fee.txt", b"Service and diagnostic fee: $99\nWe serve Kingwood, Humble and Spring, TX.\nDrain cleaning starts at $150. Water heater install starts at $1200.\n"),
         ("tscheck_prices.txt", b"Price sheet 2026\nService and diagnostic fee: $125\nDrain cleaning starts at $150.\nHours: Monday to Friday 8am to 5pm.\n")]
SIM = {"X-Simulate-Retell": "1"}


def studied_owner(slug):
    c, uid, tok = make_owner(slug)
    setup_business(c, "tscheck-nosite.invalid", FILES)
    run, _ = complete_and_wait(c)
    cd = card(c)
    assert cd and cd['conflicts'] and cd['missing'], f'precondition: study gave no conflict/missing: {run}'
    return c, uid, tok


def start(c):
    r = c.post("/calls/start", headers=SIM)
    assert r.status_code == 200, r.text
    return r.json()


def inject(c, cid, outcome, transcript=None):
    r = c.post(f"/test/calls/{cid}/inject", json={"outcome": outcome, "transcript_object": transcript or []}, timeout=180)
    assert r.status_code == 200, r.text
    return r.json()


def transcript(questions, answers, extra=()):
    t = [{"role": "agent", "content": "Hi, this is the AI assistant. This call is recorded so I can learn."}]
    for q in questions:
        if q["qid"] in answers:
            t += [{"role": "agent", "content": q["text"]}, {"role": "user", "content": answers[q["qid"]]}]
    return t + list(extra)


def card(c):
    return c.get("/card").json()["card"]


def wait_latest(c, pred, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        l = c.get("/calls/state").json()["latest"]
        if pred(l):
            return l
        time.sleep(1)
    raise AssertionError(f"state never matched: {l}")
