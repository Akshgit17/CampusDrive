import React, { useEffect, useState } from "react"
import { AppShell } from "./layouts/AppShell"
import type { RoleType } from "./components/shell/RoleSwitcher"
import { DashboardOverview } from "./pages/DashboardOverview"
import { AnalyticsPage } from "./pages/AnalyticsPage"
import { DrivesPage } from "./pages/DrivesPage"
import { KanbanBoard } from "./components/pipeline/KanbanBoard"
import { AttendanceCockpit } from "./components/cockpit/AttendanceCockpit"
import { StudentsPage } from "./pages/StudentsPage"
import { PolicySimulator } from "./components/simulator/PolicySimulator"
import { OffersPage } from "./pages/OffersPage"
import { AuditLogsPage } from "./pages/AuditLogsPage"
import { SuperAdminPage } from "./pages/SuperAdminPage"
import { CompaniesPage } from "./pages/CompaniesPage"
import { LoginPage } from "./pages/LoginPage"
import { MyApplicationsPage } from "./pages/MyApplicationsPage"
import { ShieldAlert } from "lucide-react"

export const App: React.FC = () => {
  const [authUser, setAuthUser] = useState<any | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [activePath, setActivePath] = useState<string>("/dashboard")
  const [loadingSession, setLoadingSession] = useState<boolean>(true)
  const [targetCompanyIdForDrive, setTargetCompanyIdForDrive] = useState<number | null>(null)
  const [targetDriveIdForAttendance, setTargetDriveIdForAttendance] = useState<number | null>(null)

  useEffect(() => {
    // Attempt to load existing user session from localStorage
    const savedToken = localStorage.getItem("campusdrive_token")
    if (savedToken) {
      setToken(savedToken)
      fetch("/api/v1/auth/me", {
        headers: { Authorization: `Bearer ${savedToken}` },
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.success && data.data) {
            setAuthUser(data.data)
            if (data.data.role === "SUPER_ADMIN") {
              setActivePath("/super-admin")
            }
          } else {
            localStorage.removeItem("campusdrive_token")
            setToken(null)
          }
        })
        .catch(() => {
          localStorage.removeItem("campusdrive_token")
          setToken(null)
        })
        .finally(() => {
          setLoadingSession(false)
        })
    } else {
      setLoadingSession(false)
    }
  }, [])

  const mapBackendRoleToDisplay = (backendRole?: string): RoleType => {
    switch (backendRole) {
      case "SUPER_ADMIN":
        return "Super Admin"
      case "INSTITUTION_ADMIN":
        return "College Admin"
      case "PLACEMENT_OFFICER":
        return "Placement Officer"
      case "FACULTY_COORDINATOR":
        return "Faculty Coordinator"
      case "STUDENT":
      default:
        return "Student"
    }
  }

  const currentRole: RoleType = mapBackendRoleToDisplay(authUser?.role)
  const isSuperAdmin = currentRole === "Super Admin"
  const isStudent = currentRole === "Student"
  const isFaculty = currentRole === "Faculty Coordinator"
  const isTpoOrAdmin = currentRole === "College Admin" || currentRole === "Placement Officer"

  const handleAuthSuccess = (user: any, accessToken: string) => {
    setAuthUser(user)
    setToken(accessToken)
    localStorage.setItem("campusdrive_token", accessToken)
    if (user.role === "SUPER_ADMIN") {
      setActivePath("/super-admin")
    } else {
      setActivePath("/dashboard")
    }
  }

  const handleLogout = async () => {
    if (token) {
      try {
        await fetch("/api/v1/auth/logout", {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        })
      } catch {
        // Continue with client logout
      }
    }
    setAuthUser(null)
    setToken(null)
    localStorage.removeItem("campusdrive_token")
    setActivePath("/dashboard")
  }

  const renderAccessDenied = (requiredRoleDesc: string) => (
    <div className="bg-white border border-[#EEEDF5] rounded-3xl p-10 text-center max-w-lg mx-auto my-12 shadow-xs space-y-4">
      <div className="w-12 h-12 rounded-2xl bg-[#FFF1F2] text-[#E11D48] flex items-center justify-center mx-auto">
        <ShieldAlert className="w-6 h-6" />
      </div>
      <div>
        <h3 className="text-base font-bold text-[#141632]">Access Restricted</h3>
        <p className="text-xs text-[#6B6E8C] mt-1 leading-relaxed">
          Your active account role (<strong>{currentRole}</strong>) does not have authorization to view this area.
          This section requires {requiredRoleDesc}. Institutional role separation strictly enforces data confidentiality.
        </p>
      </div>
      <button
        onClick={() => setActivePath(isSuperAdmin ? "/super-admin" : "/dashboard")}
        className="px-4 py-2 bg-[#2E5BFF] hover:bg-[#2348E6] text-white font-semibold text-xs rounded-xl shadow-xs transition-colors cursor-pointer"
      >
        Return to My Workspace
      </button>
    </div>
  )

  const renderActiveView = () => {
    switch (activePath) {
      case "/dashboard":
        return <DashboardOverview currentRole={currentRole} onNavigate={setActivePath} />

      case "/super-admin":
        if (!isSuperAdmin) return renderAccessDenied("Super Administrator privileges")
        return <SuperAdminPage />

      case "/audit-logs":
        if (!isSuperAdmin && !isTpoOrAdmin) return renderAccessDenied("Institutional Administrator or Super Admin access")
        return <AuditLogsPage />

      case "/students":
      case "/my-profile":
        return <StudentsPage currentRole={currentRole} />

      case "/analytics":
        if (!isTpoOrAdmin && !isSuperAdmin) return renderAccessDenied("Placement Officer or Institution Administrator rights")
        return <AnalyticsPage />

      case "/companies":
        if (!isTpoOrAdmin && !isSuperAdmin && !isFaculty) return renderAccessDenied("Placement Officer or Institution Administrator rights")
        return (
          <CompaniesPage
            onNavigateToDrives={(companyId?: number) => {
              if (companyId) setTargetCompanyIdForDrive(companyId)
              setActivePath("/drives")
            }}
          />
        )

      case "/drives":
        return (
          <DrivesPage
            currentRole={currentRole}
            initialCompanyId={targetCompanyIdForDrive}
            onClearInitialCompany={() => setTargetCompanyIdForDrive(null)}
            onNavigateToProfile={() => setActivePath("/my-profile")}
            onNavigateToAttendance={(driveId?: number) => {
              if (driveId) setTargetDriveIdForAttendance(driveId)
              setActivePath("/attendance")
            }}
          />
        )

      case "/pipeline":
      case "/my-applications":
        if (isStudent) {
          return <MyApplicationsPage onNavigateToDrives={() => setActivePath("/drives")} />
        }
        return <KanbanBoard />

      case "/attendance":
        if (isStudent) return renderAccessDenied("Recruiter, Faculty, or Coordinator authorization")
        return (
          <AttendanceCockpit
            initialDriveId={targetDriveIdForAttendance}
            onNavigate={setActivePath}
          />
        )

      case "/policy-simulator":
        return <PolicySimulator />

      case "/offers":
        return <OffersPage />

      default:
        return <DashboardOverview currentRole={currentRole} onNavigate={setActivePath} />
    }
  }

  // Session loading screen
  if (loadingSession) {
    return (
      <div className="min-h-screen bg-[#F7F6FB] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#2E5BFF] to-[#8B5CF6] text-white flex items-center justify-center font-bold text-lg animate-pulse">
            C
          </div>
          <span className="text-xs font-semibold text-[#6B6E8C]">Loading CampusDrive workspace...</span>
        </div>
      </div>
    )
  }

  // Not authenticated: render dedicated Login Page
  if (!token || !authUser) {
    return <LoginPage onLoginSuccess={handleAuthSuccess} />
  }

  // Authenticated: render AppShell with strict role scoping
  return (
    <AppShell
      currentRole={currentRole}
      currentWorkspace={isSuperAdmin ? "Global HQ" : "Campus Tenant"}
      activePath={activePath}
      onNavigate={setActivePath}
      currentUser={authUser}
      onLogout={handleLogout}
    >
      {renderActiveView()}
    </AppShell>
  )
}

export default App