import os
os.environ["DATABASE_URL"]="sqlite:///./identityops_test.db"
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base,engine
client=TestClient(app)
def setup_function(): Base.metadata.drop_all(bind=engine); Base.metadata.create_all(bind=engine)
def test_joiner_mover_leaver():
    r=client.post("/employees",json={"email":"asha@example.test","full_name":"Asha Rao","department":"Finance","initial_role":"analyst"}); assert r.status_code==201; eid=r.json()["id"]
    assert client.post(f"/employees/{eid}/grants",json={"role":"manager","justification":"Approves team reporting access","granted_by":"manager"}).status_code==201
    m=client.post(f"/employees/{eid}/move",json={"department":"Risk","new_role":"employee","justification":"Internal transfer to risk team","requested_by":"hr"}); assert m.json()["previous_access_revoked"] is True
    o=client.post(f"/employees/{eid}/offboard"); assert o.json()["status"]=="inactive" and o.json()["revoked_grants"]==1
def test_duplicate_and_unknown_role_rejected():
    p={"email":"asha@example.test","full_name":"Asha Rao","department":"Finance"}; assert client.post("/employees",json=p).status_code==201; assert client.post("/employees",json=p).status_code==409
    assert client.post("/employees",json={**p,"email":"bad@example.test","initial_role":"root"}).status_code==400
def test_service_expiry_and_certificate_audit():
    r=client.post("/service-identities",json={"name":"billing-worker","owner_team":"Payments","purpose":"Settlement batch","credential_expires_at":"2026-12-30T10:00:00+00:00"}); assert r.status_code==201
    c=client.post("/certificates",json={"common_name":"auth.internal.test","environment":"staging","owner_team":"Platform","expires_at":"2027-01-10T00:00:00+00:00"}); assert c.status_code==201
    assert client.get("/operations/expiring?within_days=30").status_code==200
    assert any(x["action"]=="certificate.registered" for x in client.get("/audit-events").json())
