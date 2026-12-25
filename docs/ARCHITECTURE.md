# NAGARIX: requirements and architecture

## Problem and scope
Complaints can be logged today (for example CPGRAMS and municipal apps). Our hypothesis, to be tested with a municipality, is that the gaps are duplicate reports, unexplained prioritisation, weak proof of repair and repeat failures.

**First release:** one city, potholes and garbage, English and Hindi. A report goes through AI suggestion, supervisor approval, field repair, verification and notification.
**Later:** other defect types, video, voice, forecasting, route optimisation, expenditure.

## Requirements
| ID | Requirement | Acceptance check |
|---|---|---|
| R1 | Citizen reports with photo and location | Retried submission creates one incident |
| R2 | Tenant isolation | Cross-tenant reads return nothing, even if app filtering is omitted |
| R3 | Duplicate suggestion | Precision and recall measured on labelled pairs |
| R4 | Human approves assignment | No work order without a supervisor action |
| R5 | Offline field updates | Replayed sync is idempotent; conflicts are shown |
| R6 | Audit trail | Every state change records actor, time and reason |

## Components
```mermaid
flowchart LR
  Web[Next.js PWA] --> API[FastAPI modular monolith]
  API --> DB[(PostgreSQL + PostGIS)]
  API --> S3[(Object storage)]
  DB --> Relay[Outbox relay] --> Redis[(Redis)] --> Worker[Celery workers]
  Worker --> DB
  Worker --> S3
  Worker --> Notify[Notification adapters]
```

## Decisions
| Decision | Reason | Trade-off |
|---|---|---|
| Modular monolith | One team, one transaction boundary | Modules need enforced boundaries |
| Transactional outbox | A committed report is never lost before queuing | Consumers must be idempotent |
| No Kafka or RabbitMQ yet | No measured need | Revisit after load tests |
| Postgres row-level security | Isolation survives a missed filter | Tenant must be set per transaction; app role must not bypass RLS |
| AI is asynchronous and advisory | Reporting works if a model fails | Results arrive later |

## Data model
```mermaid
erDiagram
  TENANT ||--o{ USER : has
  TENANT ||--o{ WARD : contains
  TENANT ||--o{ INCIDENT : owns
  USER ||--o{ REPORT : submits
  INCIDENT ||--o{ REPORT : groups
  REPORT ||--o{ EVIDENCE : includes
  INCIDENT ||--o{ WORK_ORDER : requires
  INCIDENT ||--o{ AUDIT_EVENT : records
```
Several reports can point to one incident, so merging duplicates never deletes a citizen's report.

## AI plan (none built yet)
- **Vision:** fine-tune a detector on RDD2022 (road damage, includes India). Garbage needs a separate labelled set. Check dataset and model licences first.
- **Duplicates:** PostGIS radius and time filter, then image and text similarity.
- **Text:** multilingual embeddings with a classifier, compared against a keyword baseline.
- **Retrieval:** cite incident IDs; say when evidence is insufficient.
- **Evaluation:** split by location and time to avoid leakage; report precision, recall and F1 per class.

## Priority score
Weighted sum of values from 0 to 1: severity .30, safety .30, recurrence .15, reach .15, age .10. The weights are **unvalidated placeholders** to calibrate with supervisors.

## Security threats to design for
Cross-tenant access, malicious uploads, fake or spam reports, spoofed GPS or reused completion photos, stolen refresh tokens, personal data in photos (faces, number plates; review DPDP Act obligations).

## Stages remaining
2 schema and auth; 3 reporting APIs; 4 AI and geospatial; 5 work orders; 6 frontend; 7 notifications and analytics; 8 security and load tests; 9 deployment; 10 full documentation.
