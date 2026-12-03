# CampusDrive — Functional & Non-Functional Requirements Specification

---

## 1. System Actor & Access Matrix

| Role Code | Role Name | System Scope | Key Authorizations |
| :--- | :--- | :--- | :--- |
| `SUPER_ADMIN` | Platform Super Admin | Global (All Tenants) | Manage institutions, administrative license limits, global company registry, platform audit logs. |
| `INSTITUTION_ADMIN` | Institution Admin | Single Tenant | Manage departments, batches, staff accounts, institutional placement policies, NAAC exports. |
| `PLACEMENT_OFFICER` | Placement Officer (TPO) | Single Tenant | Send company invitations (Option A), create drives, configure eligibility rules, oversee interview day attendance, issue offers. |
| `FACULTY_COORDINATOR`| Department Coordinator | Single Tenant (Dept Scoped) | Verify department student profiles, semester marks, and documents; mark interview day student attendance; monitor department placement KPIs. |
| `STUDENT` | Student Candidate | Single Tenant (Self Scoped) | Maintain profile, upload resumes, run pre-application policy simulation, view eligible drives, apply, check in for interviews, accept offers. |
| `COMPANY_ADMIN` | Company Administrator | Company Scope (Partnered) | Accept institution invite, submit corporate verification KYC, invite recruiters, manage global company profile. |
| `RECRUITER` | Recruiter Member | Drive Scoped (Assigned Only) | Review assigned drive applicants, access authorized resumes, view live checked-in interview queue, submit round scores, issue job offers. |

---

## 2. Functional Requirements by Module

### Module 1: Authentication, Authorization & Security
- **REQ-1.1 Password Security**: Argon2id password hashing with custom salt and memory-hard parameter configuration (`time_cost=3`, `memory_cost=65536`, `parallelism=4`).
- **REQ-1.2 Token Architecture**: Short-lived JWT access tokens (15-minute expiry) paired with cryptographically secure, rotating refresh tokens (7-day expiry) stored in HTTP-only, SameSite cookies.
- **REQ-1.3 Token Revocation**: Token blacklist using Redis or database revocation table for immediate session invalidation on logout or security events.
- **REQ-1.4 Two-Factor Authentication (2FA)**: Time-based One-Time Password (TOTP, RFC 6238) support with encrypted backup recovery codes.
- **REQ-1.5 Password Recovery**: Secure, signed, single-use password reset tokens with a 15-minute TTL.
- **REQ-1.6 Role & Resource Authorization**: Backend dependency middleware enforcing both role enum checks and tenant/department/drive resource ownership checks before executing any database mutation.

### Module 2: Multi-Tenancy & Tenant Governance
- **REQ-2.1 Tenant Isolation Model**: Shared-database, shared-schema pattern where every institutional entity contains a foreign key `institution_id`.
- **REQ-2.2 Subdomain & Header Tenant Resolution**: Resolve tenant context via request host subdomain (e.g., `sit.campusdrive.in`) or verified session claims. Never trust a client-supplied query parameter or body field for tenant identification.
- **REQ-2.3 Cross-Tenant Query Hardening**: ORM session listeners or repository scopes automatically injecting `WHERE institution_id = :current_tenant_id` on all tenant-aware queries.
- **REQ-2.4 Administrative Licensing**: Simple institution-level seat allocations and feature tiers configured directly by Platform Super Admin (avoiding complex self-serve B2B credit card/Stripe billing).
- **REQ-2.5 Tenant Lifecycle**: Support tenant states `ONBOARDING`, `ACTIVE`, `SUSPENDED`, `ARCHIVED`. Suspended tenants immediately block all user logins for that college.

### Module 3: Student Profile & Academic Management
- **REQ-3.1 Personal & Identity Records**: Student full name, institutional email, phone number, gender, date of birth, category, enrollment / roll number.
- **REQ-3.2 Academic Records**: Current CGPA, 10th standard percentage/board, 12th standard percentage/board, diploma marks (if lateral entry), active backlogs count, historical backlogs count, semester-by-semester SGPA history.
- **REQ-3.3 Professional Portfolio**: Technical skills tags, verified GitHub/LinkedIn/portfolio URLs, project descriptions, work experience/internships, certifications.
- **REQ-3.4 Resume Versioning**: Support multiple tailored resumes (PDF format, max 5MB) with active default flag and ATS-friendly parsing metadata.
- **REQ-3.5 Academic Verification Workflow**: Strict lock mechanism. Once student marks are verified by a Faculty Coordinator, fields become read-only. Updates require an explicit change request with proof documents.
- **REQ-3.6 Universal CSV/Excel Bulk Import Wizard**: Hardened bulk import replacing fragile custom ERP connectors: auto-detects column headers (e.g. Roll No, Registration ID), performs pre-validation dry runs, detects duplicate records or malformed GPAs, and exports downloadable error CSVs for inline correction.

### Module 4: Company Onboarding (Option A — Institution-Initiated Only)
- **REQ-4.1 Zero Public Self-Registration**: No public registration form exists for companies. Companies cannot initiate partnership requests.
- **REQ-4.2 Institution Invitation Issuance**:
  - Only authorized Institution Admins or Placement Officers can trigger a company invitation.
  - Required payload: Company legal name, official contact email, contact person name, authorized industry domain, invitation TTL (e.g., 7 days).
  - Single-use, cryptographically secure 256-bit invitation token generated and emailed.
  - Invitation states: `PENDING`, `ACCEPTED`, `EXPIRED`, `REVOKED`.
- **REQ-4.3 Existing Company Deduplication**:
  - If the invited company domain or legal registration already exists globally in CampusDrive, accepting the invitation links the existing company to the new institution partnership rather than creating a duplicate company entity.
- **REQ-4.4 Corporate KYC Verification**:
  - The first company user becomes the initial `COMPANY_ADMIN`.
  - Must complete legal entity verification supporting Indian business types: Private Limited, Public Limited, LLP, Partnership, Proprietorship. (Note: GST is not mandatory for unregistered entities; support PAN, CIN, LLPIN, or Trade License).
  - Corporate email verification via official domain OTP check.
  - Upload proof of authority / authorization letter for the representative.
  - Verification states: `PENDING`, `DOCUMENTS_REQUIRED`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `SUSPENDED`.
- **REQ-4.5 Partnership Approval Gate**:
  - Corporate verification and institution partnership approval are decoupled.
  - Even after global verification, the inviting institution's Placement Officer must formally approve the partnership before any drives or jobs can be created.
- **REQ-4.6 Recruiter Memberships & Scoped Authorization**:
  - Verified Company Admin can invite additional recruiters to the company.
  - Recruiters have zero default access to institutional student rosters.
  - Recruiter access is granted strictly on a **per-drive basis** (`drive_recruiters`).
  - Candidate data access logging: Every time a recruiter views or downloads a student profile or resume, an immutable log entry is generated (`candidate_data_access_logs`).

### Module 5: Placement Drive Lifecycle Management
- **REQ-5.1 Drive Parameters**: Job title, description, job profile category (e.g., Software Engineering, Core, Consulting), employment type (Full-Time, Internship, Internship+PPO), work locations, CTC package breakdown (base, bonus, stock, total CTC), drive dates, application deadlines.
- **REQ-5.2 Strict Lifecycle State Machine**:
  - `DRAFT`: Editable by TPO. Ineligible to students.
  - `PUBLISHED`: Open for student discovery and eligibility evaluation.
  - `REGISTRATION_CLOSED`: Applications locked. No new submissions or withdrawals allowed.
  - `IN_PROGRESS`: Shortlisting, assessments, and interview rounds actively running.
  - `COMPLETED`: Final selections confirmed and drive archived.
  - `CANCELLED` / `POSTPONED`: Retains full audit log; alerts all registered candidates.
- **REQ-5.3 Immutability of Published Rules**: Modifying eligibility criteria after a drive is published requires a formal rule version increment and re-evaluates all applicants while preserving prior evaluation snapshots.

### Module 6: Configurable Eligibility & Rule Evaluation Engine
- **REQ-6.1 Safe AST Representation**: Declarative JSON-based abstract syntax tree (AST). Under no circumstances will raw Python `eval()` or dynamic code execution be used.
- **REQ-6.2 Supported Operators**:
  - Numeric/Comparison: `EQUALS`, `NOT_EQUALS`, `GREATER_THAN`, `GREATER_THAN_OR_EQUAL`, `LESS_THAN`, `LESS_THAN_OR_EQUAL`, `BETWEEN`.
  - Set/Inclusion: `IN`, `NOT_IN`, `CONTAINS_ALL`, `CONTAINS_ANY`.
  - Logical Groups: `AND`, `OR`, `NOT`, with arbitrary nesting levels.
- **REQ-6.3 Supported Criteria Fields**:
  - `current_cgpa`, `tenth_percentage`, `twelfth_percentage`, `diploma_percentage`.
  - `active_backlogs`, `historical_backlogs`.
  - `department_id`, `degree_program_id`, `graduation_year`.
  - `gender`, `required_skills`, `student_placement_status`.
- **REQ-6.4 Explainable Result Snapshots**:
  - Every evaluation returns a structured Boolean breakdown: overall pass/fail, plus individual criteria results showing `required_value`, `actual_value`, and `status: PASSED | FAILED`.
  - Snapshots are persisted with evaluation timestamp and rule version, ensuring historical decisions remain explainable even if a student's marks change subsequently.
- **REQ-6.5 Manual Overrides**: Authorized Placement Officers can record an eligibility override with a mandatory audit reason.

### Module 7: Institutional Placement Policy Engine & Student Policy Simulator
- **REQ-7.1 Distinction from Job Eligibility**: Company criteria define who the employer wants; institutional policies define which students the college permits to participate.
- **REQ-7.2 Policy Rules Supported**:
  - **One Student, One Job Policy**: A student who accepts a job offer is barred from applying to further drives, unless the new drive qualifies as a higher category tier.
  - **Tier-Based CTC Bands**: Configurable tiers (e.g., Tier 3: < ₹6 LPA, Tier 2: ₹6–₹12 LPA, Tier 1 / Dream: ₹12–₹20 LPA, Super-Dream: > ₹20 LPA). Students with an existing offer can only apply to drives offering a higher tier or a configurable percentage CTC increase (e.g., +50%).
  - **Application Limits**: Cap on simultaneous active applications per student to prevent interview bottlenecks.
  - **Debarment & Opt-Out**: Automatic or manual debarment for unexcused interview no-shows or code of conduct violations.
- **REQ-7.3 Tri-State Eligibility Synthesis**:
  - Candidate is evaluated for: (1) Company Criteria, (2) Institutional Policy, (3) Final Eligibility (`is_eligible = company_eligible AND policy_eligible`).
- **REQ-7.4 Student Policy Impact Simulator (Pre-Application Clarity)**:
  - An interactive pre-application simulator that runs before a student submits an application.
  - Explains the exact consequences:
    1. How this application impacts their active concurrent application quota.
    2. Which placement tiers will become locked if an offer is received from this drive.
    3. Any policy conditions (e.g. mandatory acceptance clauses) governing this opportunity.

### Module 8: Application Management & Pipeline
- **REQ-8.1 Database-Level Duplicate Prevention**: Composite unique constraint `UNIQUE(drive_id, student_id)` on the applications table.
- **REQ-8.2 Application Lifecycle States**:
  - `APPLIED` -> `SHORTLISTED` -> `IN_ASSESSMENT` -> `IN_INTERVIEW` -> `SELECTED` -> `OFFER_ISSUED`.
  - Terminal/Alternative states: `REJECTED`, `WITHDRAWN`, `ON_HOLD`, `OFFER_ACCEPTED`, `OFFER_DECLINED`.
- **REQ-8.3 Candidate Withdrawal Rules**: Allowed only while drive is in `PUBLISHED` state before `application_deadline`. Forbidden once registration is closed.
- **REQ-8.4 Kanban & Table Views**: TPO and authorized recruiters can view and manage candidate stages with bulk transition support.

### Module 9: Recruitment Rounds & Stage Progression
- **REQ-9.1 Configurable Sequential Rounds**: Examples: Round 1 (Online Assessment), Round 2 (Technical Interview), Round 3 (HR Interview). Each round has an order sequence index.
- **REQ-9.2 Candidate Progression Invariants**: Candidates can only be assigned to Round $N+1$ if they have been marked `PASSED` in Round $N$.
- **REQ-9.3 Bulk Result Import**: Recruiter or TPO can upload CSV with candidate roll numbers and marks/cutoff statuses; the system automatically progresses qualified candidates to the next round.

### Module 10: Flexible Interview Sessions & Live Attendance Marking Cockpit
- **REQ-10.1 Flexible Session-Based Scheduling**:
  - Eliminates rigid micro-minute timing (`10:15 - 10:35` appointments removed, recognizing actual interview durations fluctuate).
  - Drives organize candidate interviews into **Sessions** (Drive Date, Window/Shift e.g. "Morning Session 9:00 AM – 1:00 PM" or "Afternoon Session 2:00 PM – 6:00 PM", Venue/Lab Room, and Panel).
  - Candidates are ordered in a sequential queue within the session.
- **REQ-10.2 TPO/Coordinator Attendance Marking Cockpit**:
  - Dedicated operational screen for interview day coordination.
  - Rapid student check-in by roll number or list search.
  - Candidate operational states: `SCHEDULED`, `CHECKED_IN`, `IN_INTERVIEW`, `COMPLETED`, `ABSENT`.
  - Provides real-time metrics: Total scheduled, Checked-in & waiting, Currently in interview, Completed, and No-shows.
- **REQ-10.3 Session Conflict Detection**:
  - Conflict checking operates at the session/date level:
    1. A student cannot be assigned to two different placement drives within overlapping interview sessions.
    2. An interview venue (room/lab) cannot be allocated to two distinct drives during the same session window.
    3. An interviewer panel cannot be assigned to multiple drives on the same session.

### Module 11: Offer & Placement Lifecycle
- **REQ-11.1 Selection vs Offer Distinction**:
  - Being `SELECTED` in a recruitment drive marks academic success.
  - An `OFFER_ISSUED` represents an official legal letter with compensation terms and a decision deadline.
  - An `OFFER_ACCEPTED` constitutes a verified placement.
- **REQ-11.2 Offer Package Schema**: Base salary, variable pay, performance bonus, stock/ESOP value, total CTC, bond requirements, expected joining date, response deadline.
- **REQ-11.3 Offer Document Verification**: Upload and validation of official offer letters by Placement Officers before status confirmation.
- **REQ-11.4 Joining Tracker**: Post-placement verification tracking onboarding confirmation, background verification completion, and official joining date.

### Module 12: Notifications & Official Announcements (No P2P Chat)
- **REQ-12.1 Purpose-Built Communication**: Strictly avoids peer-to-peer student chat or social networking distractions. Focuses exclusively on operational announcements and transactional alerts.
- **REQ-12.2 Multi-Channel Support**: In-app notifications with real-time badges, complemented by transactional email delivery (SMTP/SES).
- **REQ-12.3 Critical Event Triggers**:
  - Student: Drive published, application shortlisted, interview session scheduled, offer issued, response deadline reminder (48h/24h).
  - TPO/Coordinator: Student verification requested, company accepted invite, KYC documents uploaded, interview room collision detected.
  - Recruiter: Candidate pool ready, schedule confirmed, live checked-in attendance queue ready, offer accepted/declined.
- **REQ-12.4 Official Broadcasts**: Placement Officers and Coordinators broadcast pinned announcements to specific batches or departments with reach tracking.

### Module 13: Analytics, Reporting & Accreditations
- **REQ-13.1 Real-Time Metrics**: Live computation of:
  - Total eligible vs placed students.
  - Department-wise placement percentage:
    $$\text{Placement \%} = \frac{\text{Unique Placed Students}}{\text{Total Registered Eligible Students}} \times 100$$
  - Median CTC, average CTC, highest domestic and international CTC.
  - Recruiter conversion funnels (Applied -> Shortlisted -> Interviewed -> Selected).
- **REQ-13.2 Regulatory Compliance**: Pre-formatted reporting compliant with Indian statutory bodies:
  - **NAAC** (Criterion 5.2.1: Placement of outgoing students).
  - **NIRF** (Higher Education Data: Metric for Median Salary & Placed Students).
- **REQ-13.3 Export Formats**: Clean tabular exports in CSV, Excel, and printable PDF formats.

### Module 14: Audit Logs & Tamper-Evident History
- **REQ-14.1 Scope of Auditing**: Mandatory audit record creation on:
  - User creation, role changes, session deactivations.
  - Student profile verification and academic record edits.
  - Option A company invitations, KYC submissions, and partnership approvals.
  - Drive creation, publication, and cancellation.
  - Eligibility rule changes and manual student overrides.
  - Application stage transitions, offer issuances, and offer acceptances.
  - Recruiter candidate profile and resume views (`candidate_data_access_logs`).
- **REQ-14.2 Audit Record Schema**:
  - `actor_id`, `actor_role`, `institution_id`, `action`, `resource_type`, `resource_id`, `before_state` (JSON), `after_state` (JSON), `ip_address`, `user_agent`, `timestamp`.
- **REQ-14.3 Tamper Prevention**: Audit log records are append-only. No API endpoint or application user role (including Super Admin) can modify or delete audit log entries.

---

## 3. Non-Functional Requirements

### 3.1 Performance & Scalability
- **NFR-1 Response Time**: P95 API response times $< 200\text{ms}$ for read queries and $< 500\text{ms}$ for standard write operations.
- **NFR-2 Bulk Evaluation Performance**: Eligibility engine must evaluate 1,000 students against complex nested rules in $< 1.5\text{ seconds}$.
- **NFR-3 Database Pagination**: Strict server-side pagination (default 20, max 100) on all directory and listing endpoints; zero unbounded `SELECT *` queries.

### 3.2 Security & Data Protection
- **NFR-4 Multi-Tenant Boundary**: Zero data leakage across colleges. Every SQL query dynamically enforces institutional boundary checks.
- **NFR-5 Password & Secret Safety**: OWASP-compliant credential storage using Argon2id. Secrets passed exclusively via environment variables.
- **NFR-6 File Security**: File upload validation with magic byte MIME-type verification, extension whitelisting, file size restrictions (resumes $\le 5\text{MB}$, offer letters $\le 10\text{MB}$), and randomized storage filenames.

### 3.3 Reliability & Transactional Integrity
- **NFR-7 Atomic Operations**: Multi-record state modifications (e.g., student offer acceptance triggering policy debarment and application state updates) must execute within an atomic ACID database transaction.
- **NFR-8 Graceful Degradation**: Outbound email notification failure must never block or roll back the primary business transaction.

### 3.4 Accessibility & UX Quality
- **NFR-9 WCAG 2.2 AA Compliance**: Contrast ratio minimum 4.5:1 for normal text and 3:1 for large display text.
- **NFR-10 Keyboard & Screen Reader Accessibility**: Full keyboard navigation across data tables, modals, dropdown menus, and multi-step forms.