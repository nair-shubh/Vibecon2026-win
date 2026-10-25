"""Drives the teaching-call pipeline with the test hooks (no phone). Owner B must have a studied card (run study_e2e.py first)."""
import os
import requests

BASE = os.environ.get("API", "http://localhost:8001/api")
H = {"Authorization": f"Bearer {os.environ.get('TOKEN', 'test_session_owner_b_phase1')}"}
SIM = {**H, "X-Simulate-Retell": "1"}


def start(sim=True):
    return requests.post(f"{BASE}/calls/start", headers=SIM if sim else H)


def inject(call_id, outcome, transcript=None):
    r = requests.post(f"{BASE}/test/calls/{call_id}/inject", headers=H, json={"outcome": outcome, "transcript_object": transcript or []})
    r.raise_for_status()
    return r.json()


def card():
    return requests.get(f"{BASE}/card", headers=H).json()["card"]


def transcript(questions, answers, made_up=None):
    t = [{"role": "agent", "content": "Hi, this is Ava, an AI assistant for the business. This call is recorded."}]
    for q in questions:
        if q["qid"] in answers:
            t += [{"role": "agent", "content": q["text"]}, {"role": "user", "content": answers[q["qid"]]}]
    if made_up:
        t.append({"role": "agent", "content": made_up})
        t.append({"role": "user", "content": "Okay, thanks, bye."})
    return t


def main():
    if not requests.get(f"{BASE}/calls/state", headers=H).json()["configured"]:
        r = start(sim=False)
        print("real start (no key):", r.status_code, r.json())
    c = start().json()
    print("sim start:", c["status"], "| second start same call:", start().json()["call_id"] == c["call_id"])
    qs = c["questions"]
    for q in qs:
        print("  ", q["qid"], q["kind"], q["text"][:110])
    answers = {}
    for q in qs:
        if q["kind"] == "conflict":
            answers[q["qid"]] = "The right one is 125 dollars, that's what we charge now."
        elif q["kind"] == "missing" and not any(v == "UNCLEAR" for v in answers.values()):
            answers[q["qid"]] = "Hmm, I'm not sure, maybe, it depends, let me think about it."
        elif q["kind"] == "missing":
            answers[q["qid"]] = "We cover the whole county and the two next to it."
        elif q["kind"] == "emergency":
            answers[q["qid"]] = "Yes, we do emergencies 24/7 and after hours there's a 75 dollar extra charge."
        elif q["kind"] == "never_promise":
            answers[q["qid"]] = "Never promise a same-day finish, and never quote a final price over the phone."
        elif q["kind"] == "say_no":
            answers[q["qid"]] = "Usually the price, or when we can't come within two days."
        else:
            answers[q["qid"]] = "Yes, that's right."
    res = inject(c["call_id"], "completed", transcript(qs, answers, made_up="We also offer a free lifetime warranty on everything."))
    print("completed ->", res["call"]["status"], res["call"]["merge"])
    cd = card()
    call_facts = [f for f in cd["facts"] if f["source_type"] == "call"]
    for f in call_facts:
        print("   CALL", f["section"], f["label"], "=", f["value"], "| quote:", f["evidence_quote"])
    print("   please_confirm:", [p["label"] for p in cd["please_confirm"]], "| made-up warranty on card:",
          any("lifetime" in f["value"].lower() for f in cd["facts"]))
    print("   looks right:", requests.post(f"{BASE}/card/confirm", headers=H).json())

    c = start().json()
    res = inject(c["call_id"], "no_answer")
    print("no answer ->", res["call"]["status"], res["call"]["retry_at"])
    requests.post(f"{BASE}/test/calls/{c['call_id']}/retry-now", headers=H)
    import time
    for _ in range(10):
        latest = requests.get(f"{BASE}/calls/state", headers=H).json()["latest"]
        if latest["kind"] == "retry":
            break
        time.sleep(1)
    print("retry placed:", latest["kind"], latest["status"])
    res = inject(latest["call_id"], "voicemail")
    print("retry voicemail ->", res["call"]["status"], res["call"]["message"])

    c = start().json()
    qs = c["questions"]
    two = {q["qid"]: "We work Monday to Friday, 8 to 5." if i == 0 else "No, I'd say price mostly." for i, q in enumerate(qs[:2])}
    res = inject(c["call_id"], "dropped", transcript(qs, two))
    print("dropped ->", res["call"]["status"], res["call"]["message"], "| callback:", res["latest"]["kind"],
          len(res["latest"]["questions"]), "of", len(qs), "questions")


if __name__ == "__main__":
    main()
