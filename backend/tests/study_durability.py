"""Edit durability across re-study (Q-12) + isolation (Q-13) against owner B's existing card. Run after study_e2e.py."""
import os
import time
import requests

BASE = os.environ.get("API", "http://localhost:8001/api")
B = {"Authorization": "Bearer test_session_owner_b_phase1"}
A = {"Authorization": "Bearer test_session_owner_a_phase1"}


def card():
    return requests.get(f"{BASE}/card", headers=B).json()["card"]


def restudy():
    requests.post(f"{BASE}/study/start", headers=B).raise_for_status()
    second = requests.post(f"{BASE}/study/start", headers=B).json()
    while True:
        run = requests.get(f"{BASE}/study/current", headers=B).json()["run"]
        if not run["active"]:
            return run, second
        time.sleep(2)


def main():
    c = card()
    ai = [f for f in c["facts"] if f["source_type"] != "owner"]
    e1, e2, gone = ai[0], ai[1], ai[2]
    for f, v in ((e1, "EDITED ONE"), (e2, "EDITED TWO")):
        r = requests.patch(f"{BASE}/card/facts/{f['fact_id']}", headers=B, json={"value": v})
        assert r.json()["fact"]["source_type"] == "owner", r.text
    requests.delete(f"{BASE}/card/facts/{gone['fact_id']}", headers=B).raise_for_status()
    added = requests.post(f"{BASE}/card/facts", headers=B, json={"section": "hours", "label": "Holiday hours", "value": "Closed Dec 25"}).json()["fact"]
    if c["missing"]:
        m = c["missing"][0]
        requests.post(f"{BASE}/card/missing/{m['missing_id']}/fill", headers=B, json={"value": "Owner typed"}).raise_for_status()
    picked = None
    if c["conflicts"]:
        conf = c["conflicts"][0]
        picked = conf["options"][-1]
        requests.post(f"{BASE}/card/conflicts/{conf['conflict_id']}/resolve", headers=B, json={"option_id": picked["option_id"]}).raise_for_status()
    # isolation
    for method, path in (("patch", f"/card/facts/{added['fact_id']}"), ("delete", f"/card/facts/{added['fact_id']}")):
        r = getattr(requests, method)(f"{BASE}{path}", headers=A, json={"value": "hack"})
        print("owner A", method, path, r.status_code)
    hook = requests.post(f"{BASE}/card/facts", headers={**B, "X-Simulate-Save-Failure": "1"}, json={"section": "hours", "label": "x", "value": "y"})
    print("save-failure hook:", hook.status_code, hook.json())

    run, second = restudy()
    print("second start returned same run:", second["run_id"] == run["run_id"], "| restudy", run["status"], run["duration_s"], "s")
    c2 = card()
    by_id = {f["fact_id"]: f for f in c2["facts"]}
    print("edit 1 kept:", by_id.get(e1["fact_id"], {}).get("value"), "| edit 2 kept:", by_id.get(e2["fact_id"], {}).get("value"))
    print("added kept:", added["fact_id"] in by_id, "| deleted stays deleted:",
          not any(f["label"] == gone["label"] and f["value"] == gone["value"] for f in c2["facts"]))
    print("conflicts mentioning edits:", [c["label"] for c in c2["conflicts"] if any(o.get("fact_id") in (e1["fact_id"], e2["fact_id"]) for o in c["options"])])
    if picked:
        print("picked value still on card:", any(f["value"] == picked["value"] for f in c2["facts"]))


if __name__ == "__main__":
    main()
