# IAM Guardian

**A practical IAM operations reference service for identity lifecycle and access governance.**

IAM Guardian models common identity operations workflows: joiner/mover/leaver (JML), role-based access grants, service identity and certificate expiry tracking, access reviews and audit events.

## Capabilities

- Onboard employees with an allow-listed initial role.
- Grant additional roles with a recorded justification and actor.
- Move employees between departments while revoking existing grants before assigning the new role.
- Offboard employees and revoke active grants.
- Register non-human service identities and track credential expiry metadata.
- Register certificate metadata and identify items approaching expiry.
- Review active access grants; flag privileged IAM-admin access for human review.
- Inspect an append-only-style audit event history.
- FastAPI, SQLAlchemy, SQLite by default, pytest and GitHub Actions.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs.

Set `DATABASE_URL` to use another SQLAlchemy-supported database. The default is a local SQLite file named `identityops.db`.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service health |
| GET | `/roles` | Role and permission catalogue |
| POST | `/employees` | Joiner / onboarding |
| POST | `/employees/{id}/grants` | Grant an allow-listed role |
| POST | `/employees/{id}/move` | Mover / department transfer |
| POST | `/employees/{id}/offboard` | Leaver / revoke access |
| POST | `/service-identities` | Register service identity metadata |
| POST | `/certificates` | Register certificate metadata |
| GET | `/operations/expiring` | Find expiring credentials and certificates |
| GET | `/access-reviews` | List active grants for review |
| GET | `/audit-events` | Inspect audit events |

## Example: onboard an employee

```json
{
  "email": "asha@example.test",
  "full_name": "Asha Rao",
  "department": "Finance",
  "initial_role": "analyst",
  "requested_by": "hr-workflow"
}
```

## Tests

```bash
pytest -q
```

## Security boundary and limitations

This is a local portfolio reference implementation, not a production IAM or IGA platform. The role catalogue is illustrative and the API does not yet authenticate callers or enforce operator permissions. Credential and certificate *metadata* is stored; secrets and private keys are never stored. SQLite is the default development database. The audit log is application-level and is not tamper-proof.

A production implementation would need OIDC/SSO authentication, authorization and separation of duties, approval workflows, integration with an enterprise IdP/IGA platform, vault-backed secret rotation, certificate issuance/deployment integrations, durable tamper-evident audit storage, database migrations, alerting, backup/DR and security review.

## Architecture

```text
HR / service owner / certificate owner
                 |
              FastAPI
                 |
       JML and access workflows
                 |
        SQLAlchemy data layer
                 |
   Employees / grants / identities / certs
                 |
       Expiry checks + reviews
                 |
          Audit events
```

## License

MIT
