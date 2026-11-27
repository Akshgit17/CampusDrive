import React from "react"
import {
  LayoutDashboard,
  BarChart3,
  Briefcase,
  Users,
  CheckSquare,
  GraduationCap,
  Sparkles,
  Award,
  ShieldCheck,
  Building2,
  LogOut,
} from "lucide-react"

interface SidebarProps {
  currentRole: string
  activePath: string
  onNavigate: (path: string) => void
  onLogout?: () => void
  currentUser?: {
    email: string
    full_name: string
    role: string
  } | null
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentRole,
  activePath,
  onNavigate,
  onLogout,
  currentUser,
}) => {
  const isSuperAdmin = currentRole === "Super Admin" || currentRole === "SUPER_ADMIN"
  const isStudent = currentRole === "Student" || currentRole === "STUDENT"
  const isFaculty = currentRole === "Faculty Coordinator" || currentRole === "FACULTY_COORDINATOR"
  const isTpoOrAdmin =
    currentRole === "College Admin" ||
    currentRole === "Placement Officer" ||
    currentRole === "INSTITUTION_ADMIN" ||
    currentRole === "PLACEMENT_OFFICER"

  return (
    <aside className="w-64 border-r border-[#EEEDF5] bg-white flex flex-col h-screen shrink-0 sticky top-0 select-none">
      {/* Brand Logo */}
      <div className="h-16 px-5 flex items-center gap-3 border-b border-[#EEEDF5]">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-[#2E5BFF] to-[#8B5CF6] text-white flex items-center justify-center font-bold text-base shadow-xs">
          C
        </div>
        <div>
          <div className="font-bold text-sm tracking-tight text-[#141632]">CampusDrive</div>
          <div className="text-[10px] text-[#6B6E8C] font-medium tracking-wide uppercase">
            {isSuperAdmin
              ? "Platform Administration"
              : isStudent
              ? "Student Career Portal"
              : isFaculty
              ? "Faculty Coordination"
              : "Placement Operations"}
          </div>
        </div>
      </div>

      {/* Workspace / Context Pill */}
      <div className="p-3 mx-3 my-3 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl flex items-center gap-3">
        <div className="w-8 h-8 rounded-lg bg-[#141632] text-white font-bold text-xs flex items-center justify-center shrink-0">
          {isSuperAdmin ? "SYS" : isStudent ? "STU" : isFaculty ? "FAC" : "TPO"}
        </div>
        <div className="overflow-hidden">
          <div className="text-xs font-semibold text-[#141632] truncate">
            {currentUser?.full_name || "CampusDrive User"}
          </div>
          <div className="text-[10px] text-[#2E5BFF] font-medium truncate">
            {currentRole}
          </div>
        </div>
      </div>

      {/* Role-Specific Navigation Groups */}
      <nav className="flex-1 px-3 space-y-4 overflow-y-auto text-xs py-1">
        {/* ===================== SUPER ADMIN ROUTES ===================== */}
        {isSuperAdmin && (
          <>
            <div>
              <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
                System Governance
              </div>
              <div className="space-y-0.5">
                <button
                  onClick={() => onNavigate("/super-admin")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/super-admin"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Building2 className="w-4 h-4 text-[#2E5BFF]" />
                  <span>Tenant Institutions</span>
                </button>
                <button
                  onClick={() => onNavigate("/companies")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/companies"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Building2 className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Companies & Partners</span>
                </button>
                <button
                  onClick={() => onNavigate("/dashboard")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/dashboard"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <LayoutDashboard className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Platform Overview</span>
                </button>
                <button
                  onClick={() => onNavigate("/audit-logs")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/audit-logs"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <ShieldCheck className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Global Audit Ledger</span>
                </button>
              </div>
            </div>
          </>
        )}

        {/* ===================== STUDENT ROUTES ===================== */}
        {isStudent && (
          <div>
            <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
              My Career & Placement
            </div>
            <div className="space-y-0.5">
              <button
                onClick={() => onNavigate("/dashboard")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/dashboard"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <LayoutDashboard className="w-4 h-4 text-[#2E5BFF]" />
                <span>My Dashboard</span>
              </button>
              <button
                onClick={() => onNavigate("/my-profile")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/my-profile"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <GraduationCap className="w-4 h-4 text-[#2E5BFF]" />
                <span>My Profile & Marksheets</span>
              </button>
              <button
                onClick={() => onNavigate("/drives")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/drives"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Briefcase className="w-4 h-4 text-[#6B6E8C]" />
                <span>Placement Drives</span>
              </button>
              <button
                onClick={() => onNavigate("/my-applications")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/pipeline" || activePath === "/my-applications"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Users className="w-4 h-4 text-[#6B6E8C]" />
                <span>My Applications</span>
              </button>
              <button
                onClick={() => onNavigate("/offers")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/offers"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Award className="w-4 h-4 text-[#6B6E8C]" />
                <span>My Offers & Decisions</span>
              </button>
              <button
                onClick={() => onNavigate("/policy-simulator")}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/policy-simulator"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Sparkles className="w-4 h-4 text-[#8B5CF6]" />
                  <span>Dream Simulator</span>
                </div>
                <span className="text-[10px] bg-[#EEF2FF] text-[#2E5BFF] px-1.5 py-0.5 rounded-full font-semibold">
                  Policy
                </span>
              </button>
            </div>
          </div>
        )}

        {/* ===================== FACULTY COORDINATOR (TEACHER) ROUTES ===================== */}
        {isFaculty && (
          <div>
            <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
              Coordination & Verification
            </div>
            <div className="space-y-0.5">
              <button
                onClick={() => onNavigate("/dashboard")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/dashboard"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <LayoutDashboard className="w-4 h-4 text-[#2E5BFF]" />
                <span>Coordinator Dashboard</span>
              </button>
              <button
                onClick={() => onNavigate("/students")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/students"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <GraduationCap className="w-4 h-4 text-[#6B6E8C]" />
                <span>Verification Queue</span>
              </button>
              <button
                onClick={() => onNavigate("/companies")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/companies"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Building2 className="w-4 h-4 text-[#6B6E8C]" />
                <span>Companies & Partners</span>
              </button>
              <button
                onClick={() => onNavigate("/drives")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/drives"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Briefcase className="w-4 h-4 text-[#6B6E8C]" />
                <span>Placement Drives</span>
              </button>
              <button
                onClick={() => onNavigate("/pipeline")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/pipeline"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <Users className="w-4 h-4 text-[#6B6E8C]" />
                <span>Candidate Pipeline</span>
              </button>
              <button
                onClick={() => onNavigate("/attendance")}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                  activePath === "/attendance"
                    ? "bg-[#EEF2FF] text-[#2E5BFF]"
                    : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                }`}
              >
                <CheckSquare className="w-4 h-4 text-[#6B6E8C]" />
                <span>Session Attendance</span>
              </button>
            </div>
          </div>
        )}

        {/* ===================== CAMPUS TPO / COLLEGE ADMIN ROUTES ===================== */}
        {isTpoOrAdmin && (
          <>
            <div>
              <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
                Overview & Analytics
              </div>
              <div className="space-y-0.5">
                <button
                  onClick={() => onNavigate("/dashboard")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/dashboard"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <LayoutDashboard className="w-4 h-4 text-[#2E5BFF]" />
                  <span>Operations Overview</span>
                </button>
                <button
                  onClick={() => onNavigate("/analytics")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/analytics"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <BarChart3 className="w-4 h-4 text-[#6B6E8C]" />
                  <span>NAAC / NIRF Reports</span>
                </button>
              </div>
            </div>

            <div>
              <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
                Recruitment Execution
              </div>
              <div className="space-y-0.5">
                <button
                  onClick={() => onNavigate("/companies")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/companies"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Building2 className="w-4 h-4 text-[#2E5BFF]" />
                  <span>Companies & Partners</span>
                </button>
                <button
                  onClick={() => onNavigate("/drives")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/drives"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Briefcase className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Placement Drives</span>
                </button>
                <button
                  onClick={() => onNavigate("/pipeline")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/pipeline"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Users className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Candidate Pipeline</span>
                </button>
                <button
                  onClick={() => onNavigate("/attendance")}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/attendance"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <CheckSquare className="w-4 h-4 text-[#6B6E8C]" />
                    <span>Attendance Cockpit</span>
                  </div>
                  <span className="text-[10px] bg-[#ECFDF5] text-[#10B981] px-1.5 py-0.5 rounded-full font-semibold">
                    Live
                  </span>
                </button>
              </div>
            </div>

            <div>
              <div className="px-3 mb-1.5 text-[10px] font-semibold text-[#6B6E8C] tracking-wider uppercase">
                Students & Compliance
              </div>
              <div className="space-y-0.5">
                <button
                  onClick={() => onNavigate("/students")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/students"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <GraduationCap className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Student 360° Directory</span>
                </button>
                <button
                  onClick={() => onNavigate("/offers")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/offers"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <Award className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Offers & Onboarding</span>
                </button>
                <button
                  onClick={() => onNavigate("/policy-simulator")}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/policy-simulator"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <Sparkles className="w-4 h-4 text-[#6B6E8C]" />
                    <span>Policy Simulator</span>
                  </div>
                  <span className="text-[10px] bg-[#EEF2FF] text-[#2E5BFF] px-1.5 py-0.5 rounded-full font-semibold">
                    Dry-run
                  </span>
                </button>
                <button
                  onClick={() => onNavigate("/audit-logs")}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl font-medium transition-colors cursor-pointer ${
                    activePath === "/audit-logs"
                      ? "bg-[#EEF2FF] text-[#2E5BFF]"
                      : "text-[#3A3D5C] hover:bg-[#F7F6FB]"
                  }`}
                >
                  <ShieldCheck className="w-4 h-4 text-[#6B6E8C]" />
                  <span>Audit Ledger</span>
                </button>
              </div>
            </div>
          </>
        )}
      </nav>

      {/* User Footer & Logout */}
      <div className="p-3 border-t border-[#EEEDF5] bg-[#F7F6FB] m-3 rounded-xl flex items-center justify-between">
        <div className="overflow-hidden">
          <div className="text-[11px] font-semibold text-[#141632] truncate">
            {currentUser?.email || "user@campusdrive.local"}
          </div>
          <div className="text-[10px] text-[#6B6E8C]">Active Session</div>
        </div>
        {onLogout && (
          <button
            onClick={onLogout}
            title="Sign Out"
            className="w-8 h-8 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:text-[#EF4444] hover:bg-white transition-colors cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
          </button>
        )}
      </div>
    </aside>
  )
}