from datetime import datetime,timedelta,timezone
from fastapi import FastAPI,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import Base,engine,get_db
from . import models
Base.metadata.create_all(bind=engine)
app=FastAPI(title="IdentityOps",version="0.1.0",description="IAM lifecycle and access governance automation reference service")
ROLE_PERMISSIONS={"employee":["profile:read","directory:read"],"analyst":["profile:read","directory:read","reports:read"],"manager":["profile:read","directory:read","reports:read","team:approve"],"iam-admin":["identity:manage","access:grant","access:revoke","audit:read"]}
class EmployeeIn(BaseModel): email:str; full_name:str=Field(min_length=2); department:str; initial_role:str="employee"; requested_by:str="hr-workflow"
class GrantIn(BaseModel): role:str; justification:str=Field(min_length=8); granted_by:str
class MoveIn(BaseModel): department:str; new_role:str; justification:str=Field(min_length=8); requested_by:str
class ServiceIn(BaseModel): name:str; owner_team:str; purpose:str; credential_expires_at:datetime
class CertificateIn(BaseModel): common_name:str; environment:str; owner_team:str; expires_at:datetime
def audit(db,actor,action,kind,rid,details): db.add(models.AuditEvent(actor=actor,action=action,resource_type=kind,resource_id=str(rid),details=details))
def active_grant(db,eid,role): return db.scalar(select(models.AccessGrant).where(models.AccessGrant.employee_id==eid,models.AccessGrant.role==role,models.AccessGrant.active.is_(True)))
@app.get("/health")
def health(): return {"status":"ok","service":"identityops"}
@app.get("/roles")
def roles(): return ROLE_PERMISSIONS
@app.post("/employees",status_code=201)
def onboard(p:EmployeeIn,db:Session=Depends(get_db)):
    if p.initial_role not in ROLE_PERMISSIONS: raise HTTPException(400,"Unknown role")
    if db.scalar(select(models.Employee).where(models.Employee.email==p.email.lower())): raise HTTPException(409,"Employee email already exists")
    e=models.Employee(email=p.email.lower(),full_name=p.full_name,department=p.department); db.add(e); db.flush()
    db.add(models.AccessGrant(employee_id=e.id,role=p.initial_role,permissions=ROLE_PERMISSIONS[p.initial_role],justification="Initial access from onboarding workflow",granted_by=p.requested_by))
    audit(db,p.requested_by,"employee.onboarded","employee",e.id,{"department":p.department,"role":p.initial_role}); db.commit(); db.refresh(e)
    return {"id":e.id,"email":e.email,"full_name":e.full_name,"department":e.department,"status":e.status}
@app.post("/employees/{eid}/grants",status_code=201)
def grant(eid:int,p:GrantIn,db:Session=Depends(get_db)):
    e=db.get(models.Employee,eid)
    if not e or e.status!="active": raise HTTPException(404,"Active employee not found")
    if p.role not in ROLE_PERMISSIONS: raise HTTPException(400,"Unknown role")
    if active_grant(db,eid,p.role): raise HTTPException(409,"Role already granted")
    g=models.AccessGrant(employee_id=eid,role=p.role,permissions=ROLE_PERMISSIONS[p.role],justification=p.justification,granted_by=p.granted_by); db.add(g); db.flush()
    audit(db,p.granted_by,"access.granted","access_grant",g.id,{"role":p.role,"permissions":ROLE_PERMISSIONS[p.role]}); db.commit(); db.refresh(g)
    return {"id":g.id,"employee_id":eid,"role":g.role,"permissions":g.permissions,"active":g.active}
@app.post("/employees/{eid}/move")
def move(eid:int,p:MoveIn,db:Session=Depends(get_db)):
    e=db.get(models.Employee,eid)
    if not e or e.status!="active": raise HTTPException(404,"Active employee not found")
    if p.new_role not in ROLE_PERMISSIONS: raise HTTPException(400,"Unknown role")
    old=e.department
    for g in e.grants:
        if g.active: g.active=False; g.revoked_at=datetime.now(timezone.utc)
    e.department=p.department; db.add(models.AccessGrant(employee_id=eid,role=p.new_role,permissions=ROLE_PERMISSIONS[p.new_role],justification=p.justification,granted_by=p.requested_by))
    audit(db,p.requested_by,"employee.moved","employee",eid,{"from":old,"to":p.department,"new_role":p.new_role}); db.commit()
    return {"employee_id":eid,"department":e.department,"active_role":p.new_role,"previous_access_revoked":True}
@app.post("/employees/{eid}/offboard")
def offboard(eid:int,requested_by:str="hr-workflow",db:Session=Depends(get_db)):
    e=db.get(models.Employee,eid)
    if not e: raise HTTPException(404,"Employee not found")
    count=0
    for g in e.grants:
        if g.active: g.active=False; g.revoked_at=datetime.now(timezone.utc); count+=1
    e.status="inactive"; audit(db,requested_by,"employee.offboarded","employee",eid,{"revoked_grants":count}); db.commit()
    return {"employee_id":eid,"status":"inactive","revoked_grants":count}
@app.post("/service-identities",status_code=201)
def service_identity(p:ServiceIn,db:Session=Depends(get_db)):
    if p.credential_expires_at.tzinfo is None: raise HTTPException(400,"Expiry timestamp must include timezone")
    if db.scalar(select(models.ServiceIdentity).where(models.ServiceIdentity.name==p.name)): raise HTTPException(409,"Service identity already exists")
    x=models.ServiceIdentity(**p.model_dump()); db.add(x); db.flush(); audit(db,"service-owner","service_identity.registered","service_identity",x.id,{"name":x.name}); db.commit()
    return {"id":x.id,"name":x.name,"credential_expires_at":x.credential_expires_at}
@app.post("/certificates",status_code=201)
def certificate(p:CertificateIn,db:Session=Depends(get_db)):
    if p.expires_at.tzinfo is None: raise HTTPException(400,"Expiry timestamp must include timezone")
    x=models.Certificate(**p.model_dump()); db.add(x); db.flush(); audit(db,"certificate-owner","certificate.registered","certificate",x.id,{"common_name":x.common_name}); db.commit()
    return {"id":x.id,"common_name":x.common_name,"expires_at":x.expires_at}
@app.get("/operations/expiring")
def expiring(within_days:int=30,db:Session=Depends(get_db)):
    if not 0<=within_days<=365: raise HTTPException(400,"within_days must be between 0 and 365")
    now=datetime.now(timezone.utc); cutoff=now+timedelta(days=within_days)
    services=db.scalars(select(models.ServiceIdentity).where(models.ServiceIdentity.active.is_(True),models.ServiceIdentity.credential_expires_at<=cutoff)).all()
    certs=db.scalars(select(models.Certificate).where(models.Certificate.expires_at<=cutoff)).all()
    def state(d):
        if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
        return "expired" if d<=now else "expiring_soon"
    return {"service_identities":[{"id":x.id,"name":x.name,"expires_at":x.credential_expires_at,"status":state(x.credential_expires_at)} for x in services],"certificates":[{"id":x.id,"common_name":x.common_name,"expires_at":x.expires_at,"status":state(x.expires_at)} for x in certs]}
@app.get("/access-reviews")
def reviews(db:Session=Depends(get_db)):
    gs=db.scalars(select(models.AccessGrant).where(models.AccessGrant.active.is_(True))).all()
    return [{"grant_id":g.id,"employee_id":g.employee_id,"employee_email":g.employee.email,"role":g.role,"permissions":g.permissions,"review_required":g.role=="iam-admin","reason":"Privileged role requires human review" if g.role=="iam-admin" else "Validate continuing business need"} for g in gs]
@app.get("/audit-events")
def audit_events(limit:int=100,db:Session=Depends(get_db)):
    if not 1<=limit<=500: raise HTTPException(400,"limit must be between 1 and 500")
    es=db.scalars(select(models.AuditEvent).order_by(models.AuditEvent.id.desc()).limit(limit)).all()
    return [{"id":e.id,"actor":e.actor,"action":e.action,"resource_type":e.resource_type,"resource_id":e.resource_id,"details":e.details,"occurred_at":e.occurred_at} for e in es]
