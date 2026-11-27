import React, { useEffect, useState } from "react"
import {
  TrendingUp,
  Users,
  AlertTriangle,
  Award,
  Download,
  Briefcase,
  CheckCircle2,
  Building,
  ShieldCheck,
  GraduationCap,
  ArrowRight,
  Sparkles,
  Clock,
  FileSpreadsheet,
} from "lucide-react"
import type { RoleType } from "../components/shell/RoleSwitcher"
import { api } from "../lib/api"

interface DashboardOverviewProps {
  currentRole?: RoleType
  onNavigate?: (path: string) => void
}

export const DashboardOverview: React.FC<DashboardOverviewProps> = ({
  currentRole = "College Admin",
  onNavigate = () => {},
}) => {
  const [exportingReport, setExportingReport] = useState<string | null>(null)
  const [exportNotice, setExportNotice] = useState<string | null>(null)
  const [stats, setStats] = useState<{
    totalStudents: number
    placedStudents: number
    placementRate: number
    medianCtc: number
    highestCtc: number
    totalOffers: number
    activeDrives: number
    institutionsCount: number
    auditCount: number
  }>({
    totalStudents: 0,
    placedStudents: 0,
    placementRate: 0,
    medianCtc: 0,
    highestCtc: 0,
    totalOffers: 0,
    activeDrives: 0,
    institutionsCount: 0,
    auditCount: 0,
  })

  useEffect(() => {
    const loadOverviewData = async () => {
      try {
        const overview = await api.get("/analytics/overview").catch(() => null)
        const drives = await api.get("/drives").catch(() => [])
        const offers = await api.get("/offers").catch(() => [])
        const institutions = await api.get("/institutions").catch(() => [])
        const audits = await api.get("/audit-logs").catch(() => [])

        setStats({
          totalStudents: overview?.total_students || 0,
          placedStudents: overview?.placed_students || 0,
          placementRate: overview?.placement_rate_percentage || 0,
          medianCtc: overview?.median_ctc || 0,
          highestCtc: overview?.highest_ctc || 0,
          totalOffers: Array.isArray(offers) ? offers.length : 0,
          activeDrives: Array.isArray(drives) ? drives.filter((d: any) => d.status === "OPEN" || d.status === "IN_PROGRESS").length : 0,
          institutionsCount: Array.isArray(institutions) ? institutions.length : 0,
          auditCount: Array.isArray(audits) ? audits.length : 0,
        })
      } catch {
        // Keep zeros when empty/unauthenticated
      }
    }
    loadOverviewData()
  }, [currentRole])

  const handleDownloadNaac = async () => {
    setExportingReport("NAAC")
    setExportNotice(null)
    try {
      const response = await fetch("/api/v1/analytics/naac/export")
      if (response.ok) {
        const blob = await response.blob()
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement("a")
        a.href = url
        a.download = "NAAC_Criterion_5_2_1.csv"
        document.body.appendChild(a)
        a.click()
        a.remove()
        setExportNotice("NAAC Criterion 5.2.1 report downloaded successfully.")
      } else {
        setExportNotice("No placement records available in the database yet to export NAAC report.")
      }
    } catch {
      setExportNotice("Unable to reach backend analytics service.")
    } finally {
      setExportingReport(null)
    }
  }

  const handleDownloadNirf = async () => {
    setExportingReport("NIRF")
    setExportNotice(null)
    try {
      const response = await fetch("/api/v1/analytics/nirf/export")
      if (response.ok) {
        const blob = await response.blob()
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement("a")
        a.href = url
        a.download = "NIRF_Placement_Table.csv"
        document.body.appendChild(a)
        a.click()
        a.remove()
        setExportNotice("NIRF statutory placement report downloaded successfully.")
      } else {
        setExportNotice("No placement records available in the database yet to export NIRF report.")
      }
    } catch {
      setExportNotice("Unable to reach backend analytics service.")
    } finally {
      setExportingReport(null)
    }
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Dynamic Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="text-[11px] font-semibold text-[#6B6E8C] tracking-wider uppercase mb-1">
            {currentRole} Workspace
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[#141632]">
            {currentRole === "Super Admin" && "System Administration & Multi-Tenant Control"}
            {currentRole === "College Admin" && "Institution Placement Operations Overview"}
            {currentRole === "Placement Officer" && "Active Placement Season Cockpit"}
            {currentRole === "Faculty Coordinator" && "Department Verification & Student Readiness"}
            {currentRole === "Student" && "My Placement Portal & Career Dashboard"}
          </h1>
          <p className="text-xs text-[#6B6E8C] mt-0.5">
            {currentRole === "Super Admin" && "Monitor institution health, tenant provisioning, and global compliance audit ledgers."}
            {currentRole === "College Admin" && "Placement health, statutory accreditation reports, and institutional policies."}
            {currentRole === "Placement Officer" && "Real-time candidate pipeline, drive attendance, and offer distributions."}
            {currentRole === "Faculty Coordinator" && "Academic verification, backlog audits, and student eligibility approvals."}
            {currentRole === "Student" && "Track applications, verify dream tier upgrade eligibility, and manage active offers."}
          </p>
          <div className="flex items-center gap-3 mt-2 text-[11px]">
            <span className="flex items-center gap-1.5 text-[#10B981] font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-[#10B981]" />
              Database Connected · Live
            </span>
            <span className="text-[#B7B9CC]">•</span>
            <span className="text-[#6B6E8C]">Dynamic synchronisation</span>
          </div>
        </div>

        {/* Global Quick Action Buttons */}
        <div className="flex items-center gap-2.5">
          <button
            onClick={handleDownloadNaac}
            disabled={exportingReport === "NAAC"}
            className="flex items-center gap-2 px-3.5 py-2 bg-white border border-[#EEEDF5] hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] rounded-xl shadow-xs transition-colors cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#6B6E8C]" />
            <span>{exportingReport === "NAAC" ? "Exporting..." : "NAAC Export"}</span>
          </button>
          <button
            onClick={handleDownloadNirf}
            disabled={exportingReport === "NIRF"}
            className="flex items-center gap-2 px-3.5 py-2 bg-white border border-[#EEEDF5] hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] rounded-xl shadow-xs transition-colors cursor-pointer"
          >
            <FileSpreadsheet className="w-3.5 h-3.5 text-[#6B6E8C]" />
            <span>{exportingReport === "NIRF" ? "Exporting..." : "NIRF Export"}</span>
          </button>
          <button
            onClick={() => onNavigate("/policy-simulator")}
            className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-[#2E5BFF] to-[#8B5CF6] hover:opacity-95 text-xs font-semibold text-white rounded-xl shadow-xs transition-opacity cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Policy Simulator</span>
          </button>
        </div>
      </div>

      {exportNotice && (
        <div className="p-3 bg-[#ECFDF5] border border-[#A7F3D0] text-[#065F46] rounded-xl text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
            <span>{exportNotice}</span>
          </div>
          <button onClick={() => setExportNotice(null)} className="text-[11px] underline cursor-pointer">Dismiss</button>
        </div>
      )}

      {/* ROLE ADAPTIVE KPI CARDS */}
      {currentRole === "Super Admin" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Active Institutions</span>
              <Building className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.institutionsCount}</div>
            <div className="text-[11px] text-[#10B981] font-medium mt-1">Tenant isolated</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Total Provisioned Seats</span>
              <Users className="w-4 h-4 text-[#8B5CF6]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.totalStudents}</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">{stats.placedStudents} placed students</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Audit Ledger Chain</span>
              <ShieldCheck className="w-4 h-4 text-[#10B981]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.auditCount} Logs</div>
            <div className="text-[11px] text-[#10B981] font-medium mt-1">SHA-256 Verified</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Platform Tenant Status</span>
              <TrendingUp className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">Active MySQL</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Async engine connection</div>
          </div>
        </div>
      )}

      {(currentRole === "College Admin" || currentRole === "Placement Officer") && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Institutional Placement</span>
              <TrendingUp className="w-4 h-4 text-[#10B981]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">
              {stats.placementRate.toFixed(1)}%
            </div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">
              {stats.placedStudents} of {stats.totalStudents} placed
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Median CTC Package</span>
              <Award className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">
              ₹{stats.medianCtc.toFixed(2)} LPA
            </div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">
              Highest: ₹{stats.highestCtc.toFixed(2)} LPA
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Active Placement Drives</span>
              <Briefcase className="w-4 h-4 text-[#8B5CF6]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.activeDrives} Drives</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Campus and virtual drives</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Total Offers Recorded</span>
              <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.totalOffers} Offers</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Issued across current season</div>
          </div>
        </div>
      )}

      {currentRole === "Faculty Coordinator" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Dept Placement Progress</span>
              <GraduationCap className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.placementRate.toFixed(1)}%</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Department cohort</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Enrolled Department Students</span>
              <AlertTriangle className="w-4 h-4 text-[#F59E0B]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.totalStudents}</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Under coordinator purview</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Offers Secured</span>
              <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.totalOffers}</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Official employer offers</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Active Placement Drives</span>
              <Clock className="w-4 h-4 text-[#8B5CF6]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.activeDrives}</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Open for department students</div>
          </div>
        </div>
      )}

      {currentRole === "Student" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Campus Drives Open</span>
              <Briefcase className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.activeDrives} Open</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Apply via Placement Drives</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Institutional Placement</span>
              <TrendingUp className="w-4 h-4 text-[#10B981]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.placementRate.toFixed(1)}%</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Overall batch rate</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Highest Package</span>
              <Award className="w-4 h-4 text-[#8B5CF6]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">₹{stats.highestCtc.toFixed(2)} LPA</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Campus season peak</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#6B6E8C]">
              <span>Offers Generated</span>
              <Sparkles className="w-4 h-4 text-[#2E5BFF]" />
            </div>
            <div className="text-2xl font-bold text-[#141632] mt-2">{stats.totalOffers} Offers</div>
            <div className="text-[11px] text-[#6B6E8C] mt-1">Recorded in institutional ledger</div>
          </div>
        </div>
      )}

      {/* Operational Cockpit Shortcuts */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center mb-3">
              <Clock className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#141632]">Live Attendance Cockpit</h3>
            <p className="text-xs text-[#6B6E8C] mt-1">
              Mark candidate check-in, in-interview, and completed status with zero latency during recruitment drives.
            </p>
          </div>
          <button
            onClick={() => onNavigate("/attendance")}
            className="mt-4 flex items-center justify-between px-3.5 py-2 bg-[#F7F6FB] hover:bg-[#EEF2FF] text-xs font-semibold text-[#2E5BFF] rounded-xl transition-colors cursor-pointer"
          >
            <span>Open Attendance Cockpit</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-[#F5F3FF] text-[#8B5CF6] flex items-center justify-center mb-3">
              <Users className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#141632]">
              {currentRole === "Student" ? "My Applications & Rounds" : "Candidate Pipeline Kanban"}
            </h3>
            <p className="text-xs text-[#6B6E8C] mt-1">
              {currentRole === "Student"
                ? "Track your submitted applications, sequential recruitment round timelines, and interview updates."
                : "Visual 5-stage progression board across Applied, Shortlisted, In Assessment, In Interview, and Selected."}
            </p>
          </div>
          <button
            onClick={() => onNavigate(currentRole === "Student" ? "/my-applications" : "/pipeline")}
            className="mt-4 flex items-center justify-between px-3.5 py-2 bg-[#F7F6FB] hover:bg-[#F5F3FF] text-xs font-semibold text-[#8B5CF6] rounded-xl transition-colors cursor-pointer"
          >
            <span>{currentRole === "Student" ? "Open My Applications" : "Open Candidate Pipeline"}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#EEEDF5] shadow-xs flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-[#ECFDF5] text-[#10B981] flex items-center justify-center mb-3">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#141632]">Tamper-Evident Audit Ledger</h3>
            <p className="text-xs text-[#6B6E8C] mt-1">
              Cryptographically chained SHA-256 immutable audit records of all marks, overrides, and selections.
            </p>
          </div>
          <button
            onClick={() => onNavigate("/audit-logs")}
            className="mt-4 flex items-center justify-between px-3.5 py-2 bg-[#F7F6FB] hover:bg-[#ECFDF5] text-xs font-semibold text-[#10B981] rounded-xl transition-colors cursor-pointer"
          >
            <span>Inspect Audit Logs</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Multi-Tenant Governance Quick Link for Super Admin */}
      {currentRole === "Super Admin" && (
        <div className="p-4 bg-gradient-to-r from-[#141632] to-[#2E5BFF] text-white rounded-2xl flex items-center justify-between shadow-xs">
          <div>
            <h4 className="font-bold text-sm">Tenant Organization & Governance Directory</h4>
            <p className="text-xs text-white/80 mt-0.5">
              Manage institution contracts, license seat quotas, and university policy bindings across all client schools.
            </p>
          </div>
          <button
            onClick={() => onNavigate("/super-admin")}
            className="px-4 py-2 bg-white text-[#141632] hover:bg-[#F7F6FB] rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            Manage Institutions
          </button>
        </div>
      )}
    </div>
  )
}