# CampusDrive — Enterprise Campus Placement & Recruitment Operations Platform

**CampusDrive** is an enterprise-grade, multi-tenant, policy-driven **Campus Placement & Recruitment Operations SaaS platform** designed for university Training & Placement Cells (TPOs), departmental faculty coordinators, corporate recruiters, and graduating candidates.

Built with a **FastAPI + SQLAlchemy 2.0 (Async)** modular monolith backend and a **React 19 + TypeScript + Tailwind CSS v4** frontend, CampusDrive automates and enforces deterministic academic eligibility, institutional offer policies, sequential round progression, live venue attendance tracking, spreadsheet ingestion, and statutory compliance reporting (NAAC & NIRF).

---

## System Architecture

CampusDrive follows a decoupled, clean modular monolith architecture. The frontend Single Page Application (SPA) communicates over an authenticated JSON REST API with the asynchronous FastAPI service layer, backed by MySQL 8.0 for transactional multi-tenant persistence and isolated local file storage for resumes, marksheets, and offer documents.

```mermaid
flowchart TD
    subgraph ClientTier ["Client Presentation Layer (React 19 + TypeScript)"]
        UI_SPA["React 19 SPA (Vite + Tailwind CSS v4)"]
        UI_ROLES["Role-Based Workspaces\n(Super Admin / TPO / Faculty / Student)"]
        UI_MODULES["Interactive Cockpits & Consoles\n• Round Attendance Cockpit\n• Candidate Pipeline Kanban\n• Policy Impact Simulator\n• Marksheet Verification Queue\n• Quick Command Palette (Ctrl+K)"]
        UI_SPA --> UI_ROLES
        UI_ROLES --> UI_MODULES
    end

    subgraph GatewayTier ["API Gateway & Core Infrastructure"]
        FASTAPI["FastAPI Application (Async Gateway)"]
        AUTH_MW["Security & Auth Middleware\n(Argon2id + JWT Refresh Rotation)"]
        RBAC_MW["Tenant Scoping & Role Permissions Guard"]
        ERR_MW["Global Exception Handlers & Request Tracing"]
        STORAGE_SVC["Local Storage Engine\n(/storage/uploads/resumes, marksheets, jd, offers)"]
        SHEET_SVC["Spreadsheet Engine (OpenPyXL)\n(Excel/CSV Shortlist & Results Ingestion)"]
        
        FASTAPI --> AUTH_MW
        AUTH_MW --> RBAC_MW
        RBAC_MW --> ERR_MW
        FASTAPI --> STORAGE_SVC
        FASTAPI --> SHEET_SVC
    end

    subgraph ServiceTier ["Domain Service Modules (Modular Monolith)"]
        direction TB
        M_INST["Institutions & Tenancy"]
        M_AUTH["Authentication & Users"]
        M_STUD["Students & Marksheet Lock"]
        M_DRIV["Placement Drives & Roles"]
        M_ELIG["Eligibility Rules (AST Evaluator)"]
        M_POLI["Placement Policies (One-Offer / Dream)"]
        M_APPL["Applications & Stage Tracking"]
        M_ROUN["Rounds & Attendance Cockpit"]
        M_OFFR["Offers & Joining Management"]
        M_ANLY["Analytics & NAAC/NIRF Exporters"]
        M_AUDT["Tamper-Evident Audit Ledger"]
    end

    subgraph DataTier ["Persistence & Storage Layer"]
        MYSQL[("MySQL 8.0 Production DB\n(Async SQLAlchemy 2.0 + asyncmy)")]
        SQLITE[("In-Memory SQLite DB\n(aiosqlite for Test Isolation)")]
        FILES[("File Storage System\n(Encrypted Resumes, Marksheets, JD PDFs)")]
    end

    ClientTier -->|"HTTPS / REST API (JSON)"| GatewayTier
    GatewayTier --> ServiceTier
    ServiceTier -->|"Async Sessions"| MYSQL
    ServiceTier -.->|"CI/CD Test Runner"| SQLITE
    STORAGE_SVC --> FILES
```

---

## End-to-End Recruitment Lifecycle

The diagram below details the end-to-end recruitment process: from drive creation and candidate marksheet verification to eligibility evaluation, round attendance check-ins, sheet ingestion, and offer release.

```mermaid
sequenceDiagram
    autonumber
    actor TPO as Training & Placement Officer (TPO)
    actor Student as Student Candidate
    participant API as CampusDrive Gateway & Modules
    participant DB as Relational Database
    actor Recruiter as Corporate Recruiter / Company

    Note over TPO, Student: 1. Onboarding & Marksheet Verification Gate
    Student->>API: Uploads 10th, 12th, College Marksheets & Resumes (up to 3)
    TPO->>API: Inspects Marksheets in Verification Queue & approves record
    API->>DB: Locks Student Academic Record (is_verified = TRUE)

    Note over TPO, Recruiter: 2. Drive Creation & Role Configuration
    TPO->>API: Creates Drive with multi-roles, CTC breakdown & JD PDF
    TPO->>API: Activates Drive (Status: ACTIVE / PUBLISHED)
    API->>DB: Persists Drive & Job Roles

    Note over Student, API: 3. Deterministic Eligibility & Application
    Student->>API: Submits Drive Application with chosen Resume
    API->>API: Evaluates CGPA, Backlogs, Dept, One-Offer & Dream Rules
    alt Student is Ineligible or Debarred
        API-->>Student: Application Rejected with explicit rule rationale
    else Student is Eligible
        API->>DB: Record Application (Stage: APPLIED)
        API-->>Student: Application Confirmed
    end

    Note over TPO, Recruiter: 4. Round Execution & Live Attendance Cockpit
    TPO->>API: Schedules Round 1 (e.g. Online Assessment / PPT)
    Student->>TPO: Reports to venue / logs into assessment
    TPO->>API: Checks in candidate in Live Attendance Cockpit (Status: PRESENT)
    API->>DB: Updates Round Attendance (PRESENT / ABSENT / EXCUSED)

    Note over TPO, Recruiter: 5. Results Upload & Sequential Progression Gate
    Recruiter-->>TPO: Provides Round 1 Shortlist Excel / CSV
    TPO->>API: Uploads Spreadsheet via SpreadsheetService
    API->>DB: Marks Candidate Round Status (PASSED / FAILED)
    Note over API: Sequential Gate: Student must be both PASSED and PRESENT in Round N to qualify for Round N+1
    API->>DB: Automatically advances qualified candidates to Round 2

    Note over TPO, Student: 6. Final Offer Issuance & Acceptance
    TPO->>API: Issues Official Placement Offer with CTC Annexure
    API->>Student: Notifies Student of Offer Letter
    Student->>API: Accepts Offer & Uploads Signed Acceptance
    API->>DB: Updates Placement Status (OFFERED -> ACCEPTED)
    API->>DB: Enforces Institutional One-Offer Policy & locks baseline applications
    API->>DB: Records transaction in Tamper-Evident Audit Ledger
```

---

## Sequential Round Progression State Machine

CampusDrive enforces a strict **Sequential Progression Gate**: candidates must achieve both a shortlisted result (`PASSED`) and a confirmed check-in (`PRESENT`) in Round $N$ before being eligible to appear in Round $N+1$.

```mermaid
flowchart LR
    A["Drive Application (APPLIED)"] --> B{"Round 1 Attendance"}
    B -->|"ABSENT / EXCUSED"| X1["Round Disqualified (No Show)"]
    B -->|"PRESENT"| C{"Round 1 Result (Shortlist Upload)"}
    C -->|"FAILED / UNLISTED"| X2["Eliminated from Drive"]
    C -->|"PASSED"| D["Unlocked Round 2 (Qualified)"]

    D --> E{"Round 2 Attendance"}
    E -->|"ABSENT"| X3["Round Disqualified"]
    E -->|"PRESENT"| F{"Round 2 Result"}
    F -->|"FAILED"| X4["Eliminated"]
    F -->|"PASSED"| G["Unlocked Final Round / HR"]

    G --> H{"Final Decision"}
    H -->|"REJECTED"| X5["Process Ended"]
    H -->|"OFFERED"| I["Offer Released"]
    I --> J{"Student Decision"}
    J -->|"DECLINED"| K["Remains Active for Drives"]
    J -->|"ACCEPTED"| L["Placed (One-Offer / Dream Policy Locked)"]

    style A fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style D fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style G fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style I fill:#fef3c7,stroke:#d97706,stroke-width:2px
    style L fill:#dcfce7,stroke:#16a34a,stroke-width:2px
    style X1 fill:#fee2e2,stroke:#dc2626,stroke-width:1px
    style X2 fill:#fee2e2,stroke:#dc2626,stroke-width:1px
    style X3 fill:#fee2e2,stroke:#dc2626,stroke-width:1px
    style X4 fill:#fee2e2,stroke:#dc2626,stroke-width:1px
    style X5 fill:#fee2e2,stroke:#dc2626,stroke-width:1px
```

---

## Core Capabilities & Feature Matrix

### 1. Multi-Tenant Institutional Governance & RBAC
- Complete data isolation per university institution (`institutions`, `departments`, `degree_programs`, `academic_batches`).
- Fine-grained Role-Based Access Control (RBAC) covering 5 system roles.
- Dedicated user workspaces: Admin overview, TPO operations cockpit, Faculty verification console, and Student career portal.
- Global Command Palette (`Ctrl+K`) for rapid navigation and search across drives, students, and companies.

### 2. Student Marksheet Verification Gate
- Comprehensive academic profiles capturing 10th, 12th, Diploma, semester CGPAs, and active/historical backlogs.
- Mandatory PDF/image marksheet upload and multi-resume repository (up to 3 tailored resumes per student).
- Side-by-side document inspection console for TPOs and Faculty Coordinators with one-click approval (`is_verified=True`) and rejection with revision remarks.
- Hard validation gate: Students cannot apply to any drive until their profile is verified by an authorized officer.

### 3. Placement Drives & Policy Engine
- Multi-role drive architecture: each drive can host multiple positions with itemized compensation annexures (base, variable, perks, total CTC, and stipend).
- Mandatory Job Description (JD) PDF upload enforcement.
- Automated drive lifecycle states: `DRAFT` $\to$ `ACTIVE` $\to$ `REGISTRATION_CLOSED` $\to$ `IN_PROGRESS` $\to$ `COMPLETED` / `CANCELLED`.
- Policy engine enforcing institutional placement rules:
  - **One-Student-One-Offer Rule**: Prevents students from hoarding multiple equal or lower-tier offers.
  - **Dream & Super-Dream Upgrades**: Permits placed students to apply only if the target company's CTC exceeds their existing offer by a configured multiplier (e.g. $1.5\times$ or $2.0\times$).
  - **Debarment & Active Application Caps**: Restricts candidates with excessive no-shows or active interview overload.
  - **Interactive Policy Simulator**: Allows TPOs to model the impact of policy changes on placement volume before deploying.

### 4. Spreadsheet Ingestion & Bulk Operations
- Built-in `SpreadsheetService` (OpenPyXL) capable of parsing both Excel (`.xlsx`) and CSV files.
- Supports both **Passed-Only** candidate lists and **Combined Passed/Failed** result rosters with automatic unlisted-candidate handling.
- Bulk candidate CSV export with automatic CSV formula-injection mitigation (`=`, `+`, `-`, `@` sanitization).
- One-click applicant Resume ZIP bundler automatically organizing resumes formatted as `[ROLL_NO]_[Student_Name].pdf`.

### 5. Live Round Attendance Cockpit & Pipeline Kanban
- Supports In-Person (`OFFLINE`), Virtual (`ONLINE`), and `HYBRID` rounds with venue management and meeting links.
- Real-time **Attendance Cockpit** featuring single and bulk check-in capabilities (`PRESENT`, `ABSENT`, `EXCUSED`), live turnout statistics, and CSV attendance logs.
- Automated sequential progression gate ensuring disqualified or absent candidates cannot skip into subsequent rounds.
- Visual **Candidate Pipeline Board** with per-role candidate breakdowns and cross-drive availability badges (`AVAILABLE`, `INTERVIEWING_ELSEWHERE`, `OFFER_HELD`).

### 6. Offers, Compliance & Audit Reporting
- Official offer letter generation, signed acceptance upload verification, and joining tracking.
- Pre-built **NAAC Criterion 5.2.1** and **NIRF** placement compliance CSV report exports.
- Real-time placement velocity, department-wise placement percentages, and CTC distribution analytics.
- Tamper-evident, immutable audit ledger tracking every state change, document approval, policy override, and user action.

---

## Role-Based Access Control (RBAC) Matrix

| Capability / Module | Super Admin | Institution Admin (Dean) | Placement Officer (TPO) | Faculty Coordinator | Student |
|---|:---:|:---:|:---:|:---:|:---:|
| **Tenant Provisioning & System Config** | Yes | View Only | No | No | No |
| **Institution Staff Management** | Yes | Yes | No | No | No |
| **Drive Creation & Lifecycle Updates** | Yes | Yes | Yes | View Only | View Only |
| **Marksheet Document Verification** | Yes | Yes | Yes | Yes (Dept Scoped) | No |
| **Student Application Submission** | No | No | No | No | Yes (Self) |
| **Spreadsheet Shortlist / Result Upload** | Yes | Yes | Yes | No | No |
| **Round Attendance Cockpit (Check-in)** | Yes | Yes | Yes | Yes | No |
| **Offer Letter Issuance** | Yes | Yes | Yes | No | No |
| **Offer Acceptance / Rejection** | No | No | No | No | Yes (Self) |
| **Policy Rules & CTC Multipliers** | Yes | Yes | Yes | View Only | View Only |
| **NAAC / NIRF Compliance Export** | Yes | Yes | Yes | Yes (Dept Scoped) | No |
| **Audit Ledger Inspection** | Yes | Yes | Yes | No | No |

---

## Domain Entity & Database Architecture

CampusDrive's normalized relational schema consists of 28 core entities categorized across 9 functional domains:

| Domain | Primary Tables | Responsibility |
|---|---|---|
| **Tenancy & Scope** | `institutions`, `departments`, `degree_programs`, `academic_batches` | Multi-tenant hierarchy, department organization, and batch tracking |
| **Identity & Access** | `users`, `user_roles`, `revoked_tokens` | Authentication, Argon2id credentials, RBAC assignment, and session lifecycle |
| **Student Profiles** | `students`, `academic_records`, `student_resumes`, `marksheet_documents` | Student profiles, verified scores, backlogs, marksheet files, and resume vaults |
| **Corporate Directory** | `companies`, `company_contacts` | Corporate directory, KYC verification, and recruiter communication profiles |
| **Placement Drives** | `drives`, `job_positions`, `drive_attachments` | Drives, roles, salary annexures (base, variable, perks, CTC), and JD brochures |
| **Recruitment Rounds** | `recruitment_rounds`, `round_attendances`, `round_results` | Round definitions, live attendance states, scores, and sequential progression gates |
| **Applications & Pipeline** | `applications`, `application_stages` | Candidate drive registrations, current stage, and chronological transition logs |
| **Offers & Placement** | `offers`, `offer_letters`, `student_joining_records` | Issued compensation packages, acceptance status, documents, and joining validation |
| **Governance & Reports** | `placement_policies`, `audit_logs`, `notifications` | Institutional offer rules, immutable audit trail, and real-time alerts |

---

## Domain API Specification

The backend exposes a clean, modular REST API partitioned across 15 domain routers mounted under `/api/v1`:

| Module Router | Base Route | Key Operations |
|---|---|---|
| **Auth** | `/auth` | Login (`/login`), refresh rotation (`/refresh`), logout, password reset |
| **Institutions** | `/institutions` | Tenant configuration, departments, programs, batches, and staff management |
| **Students** | `/students` | Profiles, marksheet upload, verification queue, resume manager, CSV import |
| **Drives** | `/drives` | Drive CRUD, role definitions, JD uploads, sheet uploads, applicant ZIP exports |
| **Rounds** | `/rounds` | Round scheduling, live attendance cockpit check-ins, attendance CSV exports |
| **Applications** | `/applications` | Drive applications, candidate withdrawals, Kanban pipeline telemetry |
| **Eligibility** | `/eligibility` | Preflight eligibility checks, rule evaluation, manual TPO overrides |
| **Policies** | `/policies` | One-offer rules, Dream multipliers, debarment policies, simulation engine |
| **Offers** | `/offers` | Offer package creation, student acceptance/rejection, joining verification |
| **Companies** | `/companies` | Corporate recruitment directory, KYC verification, recruiter contacts |
| **Interviews** | `/interviews` | Venue slotting, interview schedules, calendar conflict detection |
| **Analytics** | `/analytics` | Placement KPI summary, salary distributions, NAAC 5.2.1 & NIRF exporters |
| **Notifications**| `/notifications`| In-app alert dispatch, inbox listing, and mark-as-read toggles |
| **Audit** | `/audit` | Queryable immutable audit trail with actor, action, and target filters |
| **Imports** | `/imports` | Batch upload audit tracking, validation error summaries, and dry-run reviews |

---

## Tech Stack & Technology Rationale

| Layer | Technologies | Key Capabilities |
|---|---|---|
| **Backend Framework** | Python 3.11+, FastAPI, Uvicorn | High-performance asynchronous REST API with automatic OpenAPI (Swagger) generation |
| **Data Access & ORM** | SQLAlchemy 2.0 (Async), Pydantic v2 | Type-safe declarative models, async connection pooling, schema validation |
| **Database** | MySQL 8.0 (`asyncmy` / `pymysql`) | ACID transactional consistency, multi-tenant indexing, JSON data columns |
| **Test Database** | In-Memory SQLite (`aiosqlite`) | Zero-footprint, isolated integration and lifecycle testing (100 tests) |
| **Security & Auth** | Argon2id (`argon2-cffi`), JWT (`pyjwt`) | State-of-the-art password hashing, short-lived access tokens, rotating HTTP-only refresh tokens |
| **Spreadsheet Ingestion** | OpenPyXL | Excel (`.xlsx`) and CSV streaming, header aliasing, candidate shortlist/result processing |
| **Frontend Framework** | React 19, TypeScript, Vite 8 | Strict type checking, modern component architecture, rapid HMR build cycles |
| **Styling & Icons** | Tailwind CSS v4, Lucide React | High-performance atomic CSS, accessible icon library, modern enterprise aesthetic |
| **Code Quality** | Oxlint, ESLint, Pytest, HTTPX AsyncClient | Lightning-fast static linting, 100/100 passing asynchronous integration test coverage |

---

## Project Repository Structure

```text
CampusDrive/
├── backend/
│   ├── app/
│   │   ├── core/                 # Config, security (Argon2/JWT), permissions, storage provider
│   │   ├── database/             # Async SQLAlchemy engine, session maker, declarative base
│   │   ├── modules/              # 15 isolated domain modules:
│   │   │   ├── analytics/        # Placement KPI calculations & NAAC/NIRF CSV exporters
│   │   │   ├── applications/     # Drive applications, pipeline Kanban, stage history
│   │   │   ├── audit/            # Tamper-evident audit logs & filtering endpoints
│   │   │   ├── auth/             # Login, registration, token refresh rotation, sessions
│   │   │   ├── companies/        # Corporate partner directory & KYC verification
│   │   │   ├── drives/           # Placement drives, multi-roles, JD uploads, ZIP bundler
│   │   │   ├── eligibility/      # Eligibility rules, AST criteria evaluator, overrides
│   │   │   ├── imports/          # Bulk import tracking & batch audit history
│   │   │   ├── institutions/     # Tenants, departments, degree programs, batches
│   │   │   ├── interviews/       # Venue allocation & schedule conflict prevention
│   │   │   ├── notifications/    # In-app notification center & read-state tracking
│   │   │   ├── offers/           # Offer issuance, acceptance, joining tracker
│   │   │   ├── policies/         # One-Offer rules, Dream tier multipliers, simulator
│   │   │   ├── rounds/           # Round schedules, scoring, attendance cockpit progression
│   │   │   └── students/         # Student profiles, marksheet lock, resume vault, CSV import
│   │   ├── services/             # SpreadsheetService (Excel/CSV shortlist & results engine)
│   │   ├── shared/               # Standardized API response wrappers & pagination
│   │   └── main.py               # FastAPI application factory & router composition
│   ├── scripts/                  # DB provisioning & CLI admin bootstrap utilities
│   ├── storage/uploads/          # Local file storage (resumes, marksheets, JDs, offer letters)
│   ├── tests/                    # 100 passing unit and asynchronous lifecycle tests
│   ├── .env.example              # Environment variables template for backend
│   └── pyproject.toml            # Dependencies, packaging & pytest configuration
├── frontend/
│   ├── src/
│   │   ├── components/           # Cockpit, Kanban, Verification Queue, Policy Simulator, Shell UI
│   │   ├── layouts/              # Responsive AppShell navigation & topbar
│   │   ├── lib/                  # Authenticated API client wrapper & token interceptors
│   │   ├── pages/                # Role-scoped views (Drives, Students, Offers, Analytics, etc.)
│   │   ├── App.tsx               # Root application router & session state provider
│   │   └── main.tsx              # React DOM mounting entrypoint
│   ├── .env.example              # Environment variables template for frontend Vite
│   ├── package.json              # NPM dependencies & workspace scripts
│   └── vite.config.ts            # Vite build configuration & API reverse proxy
├── .gitignore                    # Minimal ignore rules (dependencies, secrets, uploads, caches)
├── connect-mysql.bat             # Windows automation to initialize MySQL & seed Super Admin
├── create-tpo.bat                # Windows utility to provision an Institution Placement Officer
├── run-local.bat / run-local.ps1 # One-click simultaneous backend + frontend dev launchers
└── start-backend.bat / start-frontend.bat
```

---

## Getting Started (Local Setup)

### System Prerequisites
- **Python 3.11+**
- **Node.js 18+** & `npm`
- **MySQL 8.0** *(recommended for persistent multi-tenant data; or uses in-memory SQLite if preferred)*

---

### Step 1: Clone & Configure Environment

```powershell
# Clone the repository
git clone https://github.com/your-username/CampusDrive.git
cd CampusDrive

# Configure Backend Environment
Copy-Item backend\.env.example backend\.env

# Configure Frontend Environment
Copy-Item frontend\.env.example frontend\.env
```

**Key Backend Variables (`backend/.env`):**
```env
APP_NAME=CampusDrive
ENVIRONMENT=development
DATABASE_URL=mysql+asyncmy://root:your_mysql_password@127.0.0.1:3306/campusdrive
JWT_SECRET_KEY=change-this-to-a-secure-32-character-random-key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
STORAGE_PROVIDER=local
LOCAL_STORAGE_BASE_DIR=storage/uploads
```

---

### Step 2: Install Dependencies

```powershell
# Install Backend Dependencies (in editable mode with dev tools)
cd backend
pip install -e ".[dev]"
cd ..

# Install Frontend Dependencies
cd frontend
npm install
cd ..
```

---

### Step 3: Database Initialization & Initial Admin Setup

#### Option A: MySQL 8.0 (Recommended)
Automatically initializes the `campusdrive` schema, applies all 28 tables, creates necessary foreign keys/indexes, and provisions the default Super Admin:

```powershell
python backend\scripts\connect_mysql.py --password "your_mysql_password"
```
*(On Windows, you can also double-click `connect-mysql.bat`.)*

#### Option B: SQLite (Quickstart)
If you prefer not running MySQL locally, create an empty SQLite schema:

```powershell
python backend\scripts\init_db.py
python backend\scripts\create_super_admin.py
```

#### Provisioning an Institution & TPO Account
Once the initial platform is running, provision a Training & Placement Officer (TPO) for an institution:

```powershell
python backend\scripts\create_tpo.py --institution-id 1 --email tpo@university.edu --password "SecurePassword123!" --name "Dean Placement"
```
*(Or run `create-tpo.bat` on Windows.)*

---

### Step 4: Launch the Application

#### One-Click Launch (Windows)
Double-click `run-local.bat` or run:
```powershell
.\run-local.ps1
```

#### Manual Launch (Cross-Platform)

**Terminal 1 — Backend API Server:**
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Frontend Development Server:**
```powershell
cd frontend
npm run dev
```

#### Access Links
- **Student & TPO Portal**: `http://localhost:5173`
- **Backend API Base**: `http://127.0.0.1:8000/api/v1`
- **Interactive OpenAPI Docs**: `http://127.0.0.1:8000/docs`
- **ReDoc Documentation**: `http://127.0.0.1:8000/redoc`

---

## Verification & Automated Test Suite

CampusDrive includes a complete automated test suite with **100 passing asynchronous integration and lifecycle tests** validating authentication, marksheet locks, drive creation, AST eligibility evaluation, sequential round attendance gates, spreadsheet ingestion, offer issuance, and NAAC/NIRF reporting.

Tests run against an isolated in-memory SQLite database (`aiosqlite`) and isolated temporary file storage to leave your development database and uploads untouched.

```powershell
# Run the full 100-test backend verification suite
pytest backend/tests -c backend/pyproject.toml -v

# Run frontend type-check & production build verification
cd frontend
npm run build
npm run lint
```

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
