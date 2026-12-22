from datetime import datetime,timezone
from sqlalchemy import String,DateTime,Boolean,ForeignKey,JSON,Text
from sqlalchemy.orm import Mapped,mapped_column,relationship
from .database import Base
def utcnow(): return datetime.now(timezone.utc)
class Employee(Base):
    __tablename__="employees"
    id:Mapped[int]=mapped_column(primary_key=True)
    email:Mapped[str]=mapped_column(String(255),unique=True,index=True)
    full_name:Mapped[str]=mapped_column(String(160))
    department:Mapped[str]=mapped_column(String(100))
    status:Mapped[str]=mapped_column(String(20),default="active",index=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    grants:Mapped[list["AccessGrant"]]=relationship(back_populates="employee")
class AccessGrant(Base):
    __tablename__="access_grants"
    id:Mapped[int]=mapped_column(primary_key=True)
    employee_id:Mapped[int]=mapped_column(ForeignKey("employees.id"),index=True)
    role:Mapped[str]=mapped_column(String(80))
    permissions:Mapped[list]=mapped_column(JSON,default=list)
    justification:Mapped[str]=mapped_column(Text)
    granted_by:Mapped[str]=mapped_column(String(160))
    active:Mapped[bool]=mapped_column(Boolean,default=True,index=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    revoked_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
    employee:Mapped[Employee]=relationship(back_populates="grants")
class ServiceIdentity(Base):
    __tablename__="service_identities"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(120),unique=True)
    owner_team:Mapped[str]=mapped_column(String(120))
    purpose:Mapped[str]=mapped_column(Text)
    credential_expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    active:Mapped[bool]=mapped_column(Boolean,default=True)
class Certificate(Base):
    __tablename__="certificates"
    id:Mapped[int]=mapped_column(primary_key=True)
    common_name:Mapped[str]=mapped_column(String(255),index=True)
    environment:Mapped[str]=mapped_column(String(40))
    owner_team:Mapped[str]=mapped_column(String(120))
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    status:Mapped[str]=mapped_column(String(20),default="tracked")
class AuditEvent(Base):
    __tablename__="audit_events"
    id:Mapped[int]=mapped_column(primary_key=True)
    actor:Mapped[str]=mapped_column(String(160))
    action:Mapped[str]=mapped_column(String(100),index=True)
    resource_type:Mapped[str]=mapped_column(String(80))
    resource_id:Mapped[str]=mapped_column(String(80))
    details:Mapped[dict]=mapped_column(JSON,default=dict)
    occurred_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,index=True)
