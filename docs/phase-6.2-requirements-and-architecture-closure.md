# RouteX Phase 6.2: Requirements and Architecture Closure

## Document purpose

This document records the requirements and architecture decisions required
before RouteX Phase 6.3 backend foundation development.

Decision labels:

- **APPROVED** — confirmed by the project owner or existing approved scope.
- **RECOMMENDED** — an engineering implementation recommendation that supports
  an approved requirement.
- **REQUIRES EXTERNAL VERIFICATION** — an approved RouteX decision whose final
  operation depends on legal, regulatory, infrastructure, or operational
  verification outside this document.

No application code, business SQLAlchemy model, database table, PostgreSQL
enum, or Alembic migration is created by this document update.

## Owner approval

**Approval status:** APPROVED — all Phase 6.2 business and architecture
decisions in Groups A through F have been approved by the project owner.

**Approval date:** 2026-12-22

The approved decisions are recorded in the final decision table in Section 11.
The technical recommendations remain implementation guidance and must not be
read as additional business requirements.

## 1. Documentation inspected

The following repository documentation was reviewed:

- [`README.md`](../README.md)
- [`docs/project-setup.md`](project-setup.md)
- [`docs/development-guide.md`](development-guide.md)
- [`docs/environment-configuration.md`](environment-configuration.md)
- [`docs/infrastructure-guide.md`](infrastructure-guide.md)
- [`docs/testing-guide.md`](testing-guide.md)

The repository contains no SRS, ERD, UML diagram, system-analysis document, or
detailed business-domain design document. The approved domain baseline is
therefore this document, the Phase 6.2 brief, the Phase 6.1 audit, and the
high-level scope statements in `README.md`.

### Existing documentation findings

- **APPROVED:** RouteX uses a modular monolith with separate frontend and
  backend applications.
- **APPROVED:** V1 supports one logistics company and one central warehouse.
- **APPROVED:** Vehicles are company-owned and drivers are company-employed.
- **APPROVED:** Customers are registered by employees and do not require online
  login accounts.
- **APPROVED:** The current backend is a foundation only. It has root and health
  endpoints, SQLAlchemy connectivity, Alembic scaffolding, and a sample Celery
  task, but no business models or business routes.
- **APPROVED:** External payment gateways, SMS notifications, international
  shipping, and AI features are outside the stated V1 scope.

### Repository implementation notes

These are implementation concerns, not new business requirements:

- `backend/app/db/main.py` is a duplicate, unreferenced FastAPI application in
  the current working tree. The documented and container entry point remains
  `backend/app/main.py`.
- `backend/app/models/`, `backend/app/schemas/`, `backend/app/services/`, and
  `backend/app/api/` contain no business implementations.
- No Alembic revision files exist.
- `backend/Dockerfile` copies `app/` but not `migrations/` or `alembic.ini`.
  Migrations will therefore require a dedicated migration job or deployment
  step with access to those files.
- The development Compose stack runs Uvicorn with reload, has no Redis
  authentication, and is not a production deployment configuration.
- The backend test suite uses a mocked database session and does not validate
  PostgreSQL, models, constraints, migrations, or Celery integration.

## 2. Confirmed business requirements

| Requirement | Status |
|---|---|
| Modular monolith architecture | **APPROVED** |
| Separate frontend and backend deployments | **APPROVED** |
| One logistics company in V1 | **APPROVED** |
| One central warehouse in V1 | **APPROVED** |
| Company-owned vehicles | **APPROVED** |
| Company-employed drivers | **APPROVED** |
| Internal operational users | **APPROVED** |
| Customers registered by company employees | **APPROVED** |
| Customers do not require online login accounts | **APPROVED** |
| One shipment can contain multiple packages | **APPROVED** |
| Every shipment has one unique tracking number | **APPROVED** |
| Every shipment has one invoice | **APPROVED** |
| An invoice can have multiple payment records | **APPROVED** |
| External payment gateways excluded from V1 | **APPROVED** |
| Multi-tenancy excluded from V1 | **APPROVED** |
| Multiple independent warehouses excluded from V1 | **APPROVED** |

## 3. Approved entity relationships

No business entities currently exist in the codebase. The following are the
approved future relationships.

| Relationship | Approved decision |
|---|---|
| Customer to Shipment | Every shipment belongs to exactly one registered customer. A customer may have multiple shipments. A customer may be archived while historical shipments remain preserved. |
| Shipment to Package | Each package belongs to one shipment. Reassignment, split, merge, or other corrections require a controlled audited operation. |
| Shipment to Invoice | A shipment has exactly one invoice. Shipment and invoice are created atomically in one transaction. |
| Invoice to Payment | An invoice may have multiple payments. Multiple partial payments are supported, and each payment belongs to exactly one invoice. |
| User to Role | Users may hold multiple roles through role assignments. Authorization is least privilege and deny-by-default. |
| User to Driver | A driver has an employee profile and may optionally have an internal system account. |
| Driver to Vehicle | Driver and vehicle assignments use dated records. Overlapping active assignments are prevented unless an authorized exception is recorded. |
| Vehicle to Dispatch | A dispatch may be planned before vehicle assignment, but a vehicle is required before dispatch execution. Assignment changes are controlled and audited. |
| Shipment to Warehouse Events | Warehouse events may be recorded at shipment and package level where operational handling requires it. |
| Shipment to Delivery | Each shipment has one delivery lifecycle. Multiple delivery attempts are recorded within that lifecycle. |
| Delivery to Proof of Delivery | Multiple proof-of-delivery submissions are allowed, with one accepted proof for a completed delivery. |
| User to Audit Log | User-caused events record the acting user. System-generated events use an explicit system actor. |

The V1 model must not introduce `tenant_id`, independent company ownership, or a
general multi-warehouse abstraction. Any warehouse entity remains limited to
the one central warehouse.

## 4. Identity and access management

### 4.1 Identity and authentication

- Employee login uses a unique employee number and username.
- Work email is optional and is not required as the login identifier.
- Customers remain database entities only and do not receive login accounts.
- Authentication uses secure server-side sessions and HTTP-only cookies.
- Passwords are hashed with Argon2id and are never stored in plaintext.
- Sessions support expiration, revocation, and controlled multiple active
  sessions.
- Account reset, lockout, recovery, disablement, and reactivation operations
  must be audited and permission-controlled.

The implementation must include appropriate secure-cookie and CSRF protections
for the selected session architecture. These are technical security controls,
not changes to the approved business scope.

### 4.2 Approved roles

| Role | Classification |
|---|---|
| Administrator | Authenticated internal employee |
| Dispatcher | Authenticated internal employee |
| Warehouse Officer | Authenticated internal employee |
| Driver | Employee profile; optional internal system account |
| Fleet Manager | Authenticated internal employee |
| Customer | Database entity only; no login |

### 4.3 Approved role-permission matrix

Authorization is least privilege and deny-by-default. The following matrix is
the approved baseline; any exception must be explicit and audited.

| Capability | Administrator | Dispatcher | Warehouse Officer | Driver | Fleet Manager | Customer |
|---|---|---|---|---|---|---|
| Manage users and roles | Full | No | No | No | No | No login |
| View customers | Full | Read | Operational read | Assigned customers only | Operational read | No login |
| Register/update customers | Full | Yes | No | No | No | No login |
| Create/update shipments | Full | Yes | No | No | No | No login |
| View packages | Full | Read | Read/update handling | Assigned work only | Read | No login |
| Record warehouse events | Full | Read | Full | No | Read | No login |
| Create dispatch assignments | Full | Full | No | No | Read; approved override only | No login |
| View assigned work | Full | Full | Assigned warehouse work | Own assignments only | Fleet-related work | No login |
| Update delivery events | Full | Read; approved override only | No | Own delivery events | No | No login |
| Submit proof of delivery | Full; override | Read | No | Own deliveries | No | No login |
| Manage vehicles and maintenance | Full | Read | No | No | Full | No login |
| Manage driver profiles | Full | Read | No | Own profile only | Full | No login |
| Manage invoices and payments | Full | Read-only | No | No | Read-only | No login |
| View audit records | Full | Limited operational view | Limited operational view | Own relevant events | Limited fleet view | No login |
| Override business state | Full; audited | No by default | No by default | No | No by default | No login |

Sensitive administrator actions require a second authorized approval. This
applies at minimum to irreversible financial changes, role changes, security
changes, and terminal-state overrides.

## 5. Approved statuses and workflows

The following lifecycles are approved. Implementation may represent them using
application enums and database validation after the model design is reviewed.

### Shipment

```text
REGISTERED -> IN_WAREHOUSE -> DISPATCHED -> OUT_FOR_DELIVERY -> DELIVERED
```

`CANCELLED` is an approved exception/terminal state when authorized and
audited. Delivery completion cannot occur before dispatch. Terminal states
cannot be changed without an audited authorized correction.

### Package

```text
CREATED -> RECEIVED -> STORED -> RELEASED -> DELIVERED
```

`CANCELLED` and `LOST` are approved exception states when operationally
applicable. Release cannot occur before receipt without an authorized exception.

### Warehouse operation

```text
EXPECTED -> RECEIVED -> STORED -> RELEASED
```

Warehouse exceptions are recorded as controlled events. Handling history is not
silently deleted.

### Dispatch

```text
UNASSIGNED -> ASSIGNED -> ACCEPTED -> IN_PROGRESS -> COMPLETED
```

`CANCELLED` is an approved exception/terminal state. Execution cannot begin
before assignment and acceptance. Reassignment after completion requires an
audited correction process.

### Delivery

```text
PENDING -> OUT_FOR_DELIVERY -> DELIVERED
```

`FAILED` and `RETURNED` are approved exception/terminal states. Multiple
delivery attempts are recorded within the shipment's one delivery lifecycle.

### Vehicle

```text
AVAILABLE -> ASSIGNED -> IN_SERVICE -> AVAILABLE
```

Vehicles may move to `MAINTENANCE` from an active state and return to
`AVAILABLE`. `RETIRED` is terminal unless an authorized reactivation process is
recorded.

### Invoice

```text
DRAFT -> ISSUED -> PARTIALLY_PAID -> PAID
```

`VOID` and `CANCELLED` are approved exception/terminal states. A void invoice
cannot receive a payment. Voided invoices are preserved.

### Payment

```text
PENDING -> POSTED
```

`REVERSED` and `REFUNDED` are approved correction states. Posted payments are
not edited or deleted; corrections create a separate auditable record.

## 6. Approved finance and invoice decisions

- Shipment and invoice creation is atomic in one transaction.
- Invoice numbers are unique, human-readable, immutable, and never reused.
- Multiple partial payments are supported.
- Each payment belongs to exactly one invoice.
- V1 payment methods are manually recorded cash, bank transfer, and mobile
  money.
- No external payment gateway is included in V1.
- The V1 operating currency is **USD**.
- Automatic tax calculation is excluded unless required by applicable law or a
  confirmed business requirement.
- Discounts are excluded from V1.
- Monetary values use exact decimal or integer minor-unit calculations; floating
  point values are prohibited for monetary calculations.
- Finance V1 includes invoices, payments, and approved correction records. It
  does not include a general ledger.
- Voided invoices and financial history are retained.
- Financial changes, corrections, voids, refunds, and reversals are permission-
  controlled and audited.

## 7. Approved database architecture decisions

| Area | Approved decision |
|---|---|
| Primary keys | Business entities use UUID primary keys. |
| ID generation | UUIDs are generated application-side using one consistent strategy. |
| Table names | Lowercase plural snake_case names. |
| Python model names | Singular PascalCase names. |
| Column names | Lowercase snake_case names. |
| Foreign keys | `<referenced_entity>_id` naming with explicit constraints. |
| Constraint names | Predictable `pk_`, `fk_`, `uq_`, `ck_`, and `ix_` prefixes. |
| Timestamps | Consistent `created_at` and `updated_at` fields on mutable records. |
| Time zone | UTC-aware PostgreSQL timestamps and explicit serialization. |
| Tracking number | Non-null and unique for every shipment. |
| Shipment/invoice | One-to-one relationship enforced by a unique foreign key. |
| Checks | Add checks supported by approved requirements, including exact monetary validation. |
| Indexing | Index foreign keys, unique lookup fields, and query-supported status/time fields. |
| Foreign-key deletion | Restrict deletion for financial, audit, delivery, and historical shipment records. Cascade only for dependent records with no independent business value. |
| Soft deletion | No global soft deletion. Use entity-specific archive or status behavior. |
| Status validation | Use approved application status values with database validation. |
| Transactions | Service methods own transactions; multi-record business operations commit or roll back together. |
| Migration strategy | Use small, reviewed Alembic revisions in dependency order. |

## 8. Approved security and audit requirements

### Authentication and authorization

- Only internal employee identities authenticate to the operational backend.
- Customers do not authenticate.
- Argon2id is the approved password hashing algorithm.
- Sessions use secure server-side session handling and HTTP-only cookies.
- Sessions expire, can be revoked, and support controlled multiple sessions.
- Authorization is least privilege and deny-by-default.
- Permission checks are enforced in backend services, not only in the frontend.
- Sensitive administrator actions require a second authorized approval.

### Audit scope

Audit events cover authentication and important business mutations, including:

- Authentication success, failure, logout, reset, disablement, and reactivation.
- User, role, and permission changes.
- Customer registration and sensitive customer-data changes.
- Shipment and package creation, status changes, and tracking changes.
- Warehouse receiving, handling, storage, release, and corrections.
- Driver, vehicle, maintenance, and assignment changes.
- Dispatch assignment and reassignment.
- Delivery events and proof-of-delivery submissions or replacements.
- Invoice creation, issue, void, cancellation, and correction.
- Payment posting, reversal, refund, and correction.
- Administrator overrides and second approvals.

### Audit structure and protection

- User-caused events record the acting user.
- System-generated events use an explicit system actor.
- Audit records include structured, redacted before-and-after changes.
- Audit records include actor, UTC timestamp, action, entity, outcome, and
  correlation context where available.
- Passwords, tokens, secrets, and full payment credentials are never recorded.
- Sensitive information is classified and redacted.
- Audit records are append-only with restricted access.
- Audit retention is five years, subject to applicable legal requirements.

Financial, audit, delivery, and historical shipment records are retained.

## 9. Modular architecture boundaries

The modular monolith is retained. Modules share one application and database;
they are not separate services or databases.

| Module | Responsibilities | Dependencies |
|---|---|---|
| Identity and Access Management | Users, roles, credentials, sessions, authentication, authorization | Shared database and security infrastructure |
| Customer Management | Customer records, contacts, addresses, registration accountability | IAM; Shipment after customer relationship validation |
| Shipment and Package Management | Shipment identity, tracking, packages, lifecycle | IAM, Customer, Finance orchestration |
| Warehouse Management | Receiving, handling, storage, release, warehouse events | IAM, Shipment/Package |
| Fleet Management | Driver profiles, vehicles, maintenance, dated assignments | IAM |
| Dispatch and Delivery Management | Dispatch assignments, delivery lifecycle, attempts, proof of delivery | IAM, Shipment/Package, Fleet, Warehouse |
| Finance and Reporting | Invoices, payments, corrections, finance permissions, reporting queries | IAM, Shipment |
| Shared Audit Services | Audit event creation, redaction, persistence, restricted access | IAM; consumed by mutating modules |

Approved dependency rules:

- Routers depend on services and schemas, not on other routers.
- Services depend on models and explicit module interfaces, not HTTP code.
- Cross-module writes are orchestrated by a service boundary with one
  transaction.
- Reporting reads use explicit query services.
- Business modules remain within one deployable modular monolith.
- Multi-tenancy and independent multi-warehouse deployment are not introduced.

## 10. Owner-approved implementation principles

- Business models must not be created until shared SQLAlchemy conventions,
  transaction handling, and authorization boundaries are established.
- Audit support must exist before mutating business workflows are implemented.
- Shipment, package, and invoice design must be coordinated because their
  lifecycle is atomic.
- Alembic migrations are executed through a dedicated migration job or
  deployment step, not independently by every API process.
- Migrations are created incrementally after each approved model batch.
- PostgreSQL integration, migration, authorization, transaction, and audit
  tests are required before the database foundation is considered complete.

## 11. Final owner-approved decision table

All decisions below are approved as of 2026-12-22. The outcome is a
requirements decision; implementation details remain subject to code review and
technical testing.

| ID | Decision | Approved outcome |
|---|---|---|
| A-01 | User identity and login fields | Employee number and username are required for employee login; work email is optional. |
| A-02 | Role assignment cardinality | Users may hold multiple roles. |
| A-03 | Role-permission matrix | Least privilege and deny-by-default are required. |
| A-04 | Administrator overrides | Sensitive administrator actions require a second authorized approval. |
| A-05 | Authentication mechanism | Secure server-side sessions with HTTP-only cookies. |
| A-06 | Password/account lifecycle | Argon2id hashing; reset, lockout, disablement, and recovery are controlled and audited. |
| A-07 | Session lifecycle | Expiration, revocation, and controlled multiple sessions are supported. |
| B-01 | Customer-to-shipment cardinality | Every shipment belongs to one registered customer; customers may have multiple shipments. |
| B-02 | Customer timing and archival | Customer registration precedes shipment creation; archived customers retain historical shipments. |
| B-03 | Customer contacts and addresses | Customers may have multiple contacts and addresses, with an operational primary record. |
| B-04 | Package ownership and corrections | Each package belongs to one shipment; corrections use controlled audited operations. |
| B-05 | Shipment lifecycle | Registered, warehouse, dispatched, out-for-delivery, delivered, and authorized cancelled/exception states. |
| B-06 | Package lifecycle | Created, received, stored, released, delivered, and authorized cancelled/lost exception states. |
| C-01 | Driver/user relationship | Drivers have employee profiles and may optionally have system accounts. |
| C-02 | Warehouse event granularity | Warehouse events may be recorded at shipment and package level as operationally required. |
| C-03 | Warehouse lifecycle | Expected, received, stored, released, with controlled exception events. |
| C-04 | Driver/vehicle assignments | Dated records prevent overlapping active assignments unless an authorized exception is recorded. |
| C-05 | Vehicle lifecycle | Available, assigned, in service, maintenance, and retired states. |
| C-06 | Vehicle requirement for dispatch | Vehicle assignment may be deferred during planning but is required before execution. |
| C-07 | Dispatch lifecycle | Unassigned, assigned, accepted, in progress, completed, and authorized cancelled states. |
| C-08 | Shipment/delivery cardinality | One delivery lifecycle per shipment with multiple delivery attempts. |
| C-09 | Delivery lifecycle | Pending, out for delivery, delivered, failed, and returned states. |
| C-10 | Delivery/POD cardinality | Multiple POD submissions are allowed; one accepted proof completes the delivery evidence. |
| C-11 | POD storage and retention | Store POD metadata and secured object references with restricted access and retention controls. |
| D-01 | Shipment/invoice lifecycle | Shipment and invoice are created atomically in one transaction with one unique relationship. |
| D-02 | Invoice numbering | Invoice numbers are unique, human-readable, immutable, and never reused. |
| D-03 | Invoice lifecycle | Draft, issued, partially paid, paid, void, and cancelled states. |
| D-04 | Payment lifecycle | Pending, posted, reversed, and refunded states; posted payments are not edited. |
| D-05 | Payment exceptions | Multiple partial payments are supported; corrections use reversal/refund records. |
| D-06 | Payment methods | Manually recorded cash, bank transfer, and mobile money; no V1 gateway. |
| D-07 | Payment allocation | Each payment belongs to one invoice. |
| D-08 | Currency | V1 operating currency is **USD**. |
| D-09 | Tax | Automatic tax calculation is excluded unless required by applicable law or confirmed business need. |
| D-10 | Discounts | Discounts are excluded from V1. |
| D-11 | Precision and rounding | Exact decimal or integer minor-unit calculations; never floating point. |
| D-12 | Financial scope | Invoices, payments, and approved corrections; no general ledger. |
| D-13 | Invoice voiding and history | Voided invoices and financial history are preserved and audited. |
| E-01 | Audit event scope | Authentication and important business mutations are audited. |
| E-02 | Audit actor | System-generated events use an explicit system actor; user events record the user. |
| E-03 | Audit data | Structured, redacted before-and-after changes; no credentials or secrets. |
| E-04 | Audit retention/access | Append-only records with restricted access; five-year retention subject to applicable legal requirements. |
| E-05 | Sensitive-data policy | Sensitive information is classified and redacted. |
| E-06 | Record retention/deletion | Financial, audit, delivery, and historical shipment records are retained. |
| F-01 | Primary keys | Business entities use UUID primary keys. |
| F-02 | ID generation | UUIDs are generated application-side. |
| F-03 | Naming and constraints | Approved snake_case naming, explicit foreign keys, predictable constraint names, and query-supported indexes. |
| F-04 | Timestamps | UTC-aware timestamps with consistent created/updated fields. |
| F-05 | Foreign-key deletion | Restrict deletion of financial, audit, delivery, and historical records; cascade only dependent records without independent value. |
| F-06 | Soft deletion | No global soft deletion; use entity-specific archive or status behavior. |
| F-07 | Status storage | Approved status values must be validated in application and database layers. |
| F-08 | Transaction boundaries | Service-owned transactions; multi-record business operations commit or roll back together. |
| F-09 | Migration execution | Alembic runs through a dedicated migration job or deployment step. |
| F-10 | Module boundaries | Maintain the modular monolith with explicit module responsibilities and dependencies. |
| F-11 | Implementation sequencing | Implement modules incrementally with reviewed migrations after approved model batches. |

## 12. Phase 6.3 implementation readiness

### Readiness status

**READY FOR PHASE 6.3 BACKEND FOUNDATION DEVELOPMENT**, subject to the
external verification items in Section 14 and normal engineering review.

The business approval gate is complete. Phase 6.3 may begin with shared
database, transaction, authentication, authorization, and audit foundations.
Business models must still be implemented incrementally and validated with
tests; this approval does not claim that the current codebase is production
ready.

### Required Phase 6.3 sequence

1. Resolve the duplicate/unreferenced application entry point and establish the
   canonical application structure.
2. Establish shared SQLAlchemy base, metadata naming conventions, UUID
   generation, UTC timestamps, foreign-key behavior, and transaction handling.
3. Implement IAM foundation: employee identity, roles, sessions, Argon2id
   password hashing, authorization, and approval controls.
4. Implement append-only audit infrastructure and sensitive-data redaction.
5. Implement customer, contact, and address records.
6. Implement shipment, package, and atomic invoice creation together.
7. Implement warehouse workflows within the single-central-warehouse scope.
8. Implement drivers, vehicles, dated assignments, and maintenance.
9. Implement dispatch, delivery attempts, and proof-of-delivery references.
10. Complete payments and approved financial correction workflows.
11. Create incremental Alembic revisions through the dedicated migration job.
12. Add PostgreSQL integration, migration, authorization, transaction, and audit
    tests before declaring the foundation complete.

## 13. Technical implementation recommendations

The following remain engineering recommendations rather than new owner-level
business decisions:

- Use a typed shared SQLAlchemy declarative base and explicit metadata naming
  conventions.
- Keep routers thin and place business invariants in service methods.
- Use explicit application/service interfaces for cross-module operations.
- Use a dedicated migration image or job containing `alembic.ini` and
  `migrations/`.
- Do not have every API replica independently run migrations.
- Use PostgreSQL integration tests for unique constraints, foreign keys,
  transaction rollback, status validation, and migration upgrades.
- Add secure-cookie, CSRF, authorization, and audit-redaction tests.
- Keep production container settings separate from the development Compose
  configuration.

## 14. Legal and operational verification still required

The following are not unresolved RouteX business decisions, but they must be
verified before production operation. This document does not make legal claims
or invent regulatory requirements.

1. Confirm with the owner or qualified legal adviser whether applicable law
   requires tax calculation or tax fields despite the V1 exclusion.
2. Confirm whether any applicable legal or contractual obligation requires
   audit or financial retention longer than five years.
3. Confirm privacy and data-protection handling for customer contacts, addresses,
   delivery evidence, and stored object references.
4. Confirm approved storage, access-control, backup, and recovery procedures for
   proof-of-delivery objects.
5. Confirm that cash, bank-transfer, and mobile-money reconciliation procedures
   are operationally available before finance workflows are enabled.
6. Confirm that USD is the actual V1 operating currency for all intended
   customer and finance operations and that no second currency is required.
7. Confirm the staff roster, role assignments, second-approval availability,
   and account-support process for the approved authorization model.

## 15. Conclusion

The owner-approved RouteX Phase 6.2 requirements and architecture decisions are
now recorded. Approved business relationships, workflows, security controls,
finance rules, audit requirements, database conventions, and modular boundaries
are separated from technical implementation guidance.

RouteX is cleared to begin Phase 6.3 backend foundation development. Phase 6.3
must preserve this document as its requirements baseline and must not silently
introduce new cardinalities, statuses, permissions, financial rules, or
retention behavior.
