"""Make one illustrated chapter again through the API, with the visual director, then move the project
to the admin account. python make_atoms.py <old run id> <ai image limit>"""
import json
import sqlite3
import sys
import time
from pathlib import Path

import httpx

BACKEND = Path(r"C:\Users\cis\Desktop\Project-Agentic\slideshift-backend")
API = "http://127.0.0.1:8000/api/v1"
old_id, limit = sys.argv[1], int(sys.argv[2])
only = int(sys.argv[3]) if len(sys.argv) > 3 else 0      # one chapter of the old run (1 based), 0: all
label = sys.argv[4] if len(sys.argv) > 4 else "storyboard"


def env_value(name: str) -> str:
    for line in (BACKEND / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')
    sys.exit(f"{name} is not set")


client = httpx.Client(base_url=API, timeout=300)
for _ in range(60):
    try:
        client.get("/health")
        break
    except httpx.TransportError:
        time.sleep(1)


def auth() -> dict:
    login = client.post("/auth/login", json={"email": "demo@example.com", "password": env_value("SLIDESHIFT_DEMO_PASSWORD")})
    login.raise_for_status()
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


headers = auth()
old = json.loads((BACKEND / "data" / "runs" / old_id / "run.json").read_text(encoding="utf-8"))
source = next((BACKEND / "data" / "decks" / old["deck_id"]).glob("source.*"))
deck = client.post("/decks", headers=headers, files={"file": (old["deck_name"], source.read_bytes(), "application/pdf")},
                   data={"consent": "true"}).json()
course = client.get("/courses", headers=headers).json()
course_id = (course["items"] if isinstance(course, dict) else course)[0]["id"]
body = {"course_id": course_id, "deck_id": deck["id"], "title": f"{old['deck_name'][:60]} ({label})", "mode": "video",
        "slides": old["slides"],
        "look": {"colors": deck["suggested_colors"] if len(deck["suggested_colors"]) == 4
                 else ["#0b6e85", "#4f9eaf", "#000000", "#ffffff"]},
        "video_ai": {"minutes": int(old["knobs"].get("video_minutes") or 6), "explanations": True, "questions": True,
                     "animation": "illustrated", "voice": "edge", "visuals": "balanced", "ai_images": True,
                     "ai_image_limit": limit,
                     "chapters": [{k: c[k] for k in ("title", "first", "last")} for c in old["video"]["chapters"]][(only - 1 if only else 0):(only or None)]}}
created = client.post("/projects", headers=headers, json=body)
created.raise_for_status()
project = created.json()["project"]["id"]
print("project", project, flush=True)
last = ""
while True:
    response = client.get(f"/projects/{project}/run", headers=headers)
    if response.status_code == 401:
        headers = auth()
        continue
    run = response.json()
    chapters = (run.get("video") or {}).get("chapters") or []
    line = f"{run['status']}: {run.get('message', '')} " + " ".join(f"[{c['number']} {c['state']}/{c['stage']}]" for c in chapters)
    if line != last:
        print(time.strftime("%H:%M:%S"), line, flush=True)
        last = line
    if run["status"] in ("done", "failed", "cancelled"):
        break
    time.sleep(10)
db = sqlite3.connect(BACKEND / "local_dev.db")
with db:
    admin = db.execute("select id from users where email='admin@example.com'").fetchone()[0]
    course_admin = db.execute("select id from courses where owner_id=? limit 1", (admin,)).fetchone()[0]
    pid = project.replace("-", "")
    deck_id = db.execute("select deck_id from projects where id=?", (pid,)).fetchone()[0]
    db.execute("update projects set owner_id=?, course_id=? where id=?", (admin, course_admin, pid))
    db.execute("update runs set owner_id=? where project_id=?", (admin, pid))
    db.execute("update usage_events set user_id=? where project_id=?", (admin, pid))
    db.execute("update decks set owner_id=? where id=?", (admin, deck_id))
print("moved to admin. cost:", run.get("cost_usd"), "| open: http://localhost:4200/projects/" + project + "/video", flush=True)
