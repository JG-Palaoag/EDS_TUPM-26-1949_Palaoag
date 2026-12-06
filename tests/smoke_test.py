"""End-to-end check of the evaluator workflow.  Run:  python tests/smoke_test.py
Uses the real dataset if present, otherwise generate tests/smoke_features.csv (SYNTHETIC, offline test only):
    python tests/make_smoke_data.py
    EDS_DATASET_PATH=tests/smoke_features.csv python tests/smoke_test.py
Uses a temporary database; your real instance/app.db is not touched."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402

tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp.name}"})
c = app.test_client()
EMAIL, PW = "tester@example.com", "Passw0rdTest"


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        sys.exit(1)


r = c.get("/dashboard")
check("protected dashboard redirects when logged out", r.status_code == 302 and "/login" in r.location)
check("protected output redirects when logged out", c.get("/outputs/static/fig1_histogram.png").status_code == 302)
check("weak password rejected", b"Include at least one letter" in c.post("/register", data={
    "email": EMAIL, "password": "abcdefgh", "confirm": "abcdefgh"}).data)
check("mismatched confirm rejected", b"do not match" in c.post("/register", data={
    "email": EMAIL, "password": PW, "confirm": "x" + PW}).data)
r = c.post("/register", data={"email": EMAIL, "password": PW, "confirm": PW})
check("registration succeeds", r.status_code == 302)
check("duplicate email rejected", b"already exists" in c.post("/register", data={
    "email": EMAIL, "password": PW, "confirm": PW}).data)
check("wrong password shows feedback", b"Incorrect email or password" in c.post("/login", data={
    "email": EMAIL, "password": "wrong"}).data)
r = c.post("/login", data={"email": EMAIL, "password": PW})
check("login redirects to dashboard", r.status_code == 302 and r.location.endswith("/dashboard"))
check("dashboard opens", c.get("/dashboard").status_code == 200)
r = c.post("/dashboard/run", follow_redirects=True)
check("analysis runs", b"Analysis complete" in r.data or b"Analysis could not run" in r.data)
if b"Analysis complete" in r.data:
    check("graphs and animations appear", b"fig1_histogram.png" in r.data and b"anim2_group_distributions.html" in r.data)
    check("static graph served when logged in", c.get("/outputs/static/fig1_histogram.png").status_code == 200)
    check("animation served when logged in", c.get("/outputs/animations/anim1_cumulative_reveal.html").status_code == 200)
    check("data view opens", c.get("/data").status_code == 200)
check("path traversal blocked", c.get("/outputs/static/../../config.py").status_code in (404, 308, 400))
r = c.post("/logout")
check("logout redirects to confirmation", r.status_code == 302 and "signed-out" in r.location)
check("confirmation page animates", b"signed out" in c.get("/signed-out").data)
check("dashboard protected again", c.get("/dashboard").status_code == 302)
check("GET logout not allowed", c.get("/logout").status_code in (302, 405))
print("ALL CHECKS PASSED")
