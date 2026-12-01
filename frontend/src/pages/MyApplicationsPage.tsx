import React, { useEffect, useState } from "react"
import {
  Briefcase,
  Building2,
  Calendar,
  FileText,
  Layers,
  RefreshCw,
  Search,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
} from "lucide-react"
import { api } from "../lib/api"
import { StudentRoundTimeline } from "../components/drives/StudentRoundTimeline"

export interface ApplicationItem {
  id: number
  drive_id: number
  drive_title: string
  company_name: string
  job_position_id?: number | null
  job_position_title?: string | null
  resume_document_id: number
  resume_title: string
  status: string
  applied_at: string
  total_ctc: number
  withdrawn_at?: string | null
  withdrawal_reason?: string | null
  stage_history?: Array<{
    id: number
    from_stage?: string | null
    to_stage: string
    notes?: string | null
    created_at: string
  }>
}

interface MyApplicationsPageProps {
  onNavigateToDrives?: () => void
}

export const MyApplicationsPage: React.FC<MyApplicationsPageProps> = ({ onNavigateToDrives }) => {
  const [applications, setApplications] = useState<ApplicationItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState<string>("")
  const [statusFilter, setStatusFilter] = useState<string>("ALL")
  const [expandedDriveId, setExpandedDriveId] = useState<number | null>(null)
  const [withdrawingApp, setWithdrawingApp] = useState<ApplicationItem | null>(null)
  const [withdrawReason, setWithdrawReason] = useState<string>("")
  const [withdrawing, setWithdrawing] = useState<boolean>(false)
  const [toastMessage, setToastMessage] = useState<string | null>(null)

  const fetchMyApplications = async () => {
    setLoading(true)
    try {
      const resp = await api.get<any>("/applications/my")
      const list: ApplicationItem[] = Array.isArray(resp) ? resp : resp?.data || []
      setApplications(list)
    } catch (err: any) {
      console.error("Failed to load student applications:", err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchMyApplications()
  }, [])

  const handleWithdraw = async () => {
    if (!withdrawingApp || !withdrawReason.trim()) return
    setWithdrawing(true)
    try {
      await api.post(`/applications/${withdrawingApp.id}/withdraw`, {
        reason: withdrawReason.trim(),
      })
      setToastMessage("Application withdrawn successfully.")
      setWithdrawingApp(null)
      setWithdrawReason("")
      fetchMyApplications()
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || "Failed to withdraw application."
      alert(`Withdrawal failed: ${msg}`)
    } finally {
      setWithdrawing(false)
    }
  }

  const formatStatus = (status: string) => {
    switch (status) {
      case "APPLIED":
        return { label: "Application Submitted", badge: "bg-[#EEF2FF] text-[#2E5BFF] border-[#C7D2FE]" }
      case "SHORTLISTED":
        return { label: "Shortlisted for Rounds", badge: "bg-[#F5F3FF] text-[#7C3AED] border-[#DDD6FE]" }
      case "IN_ASSESSMENT":
        return { label: "Assessment / OA Ongoing", badge: "bg-[#ECFEFF] text-[#0891B2] border-[#A5F3FC]" }
      case "IN_INTERVIEW":
        return { label: "Interview Scheduled", badge: "bg-[#FFFBEB] text-[#D97706] border-[#FDE68A]" }
      case "SELECTED":
      case "OFFER_ISSUED":
      case "OFFER_ACCEPTED":
        return { label: "Selected / Offered", badge: "bg-[#ECFDF5] text-[#059669] border-[#A7F3D0]" }
      case "REJECTED":
        return { label: "Application Closed", badge: "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]" }
      case "WITHDRAWN":
        return { label: "Withdrawn", badge: "bg-[#F1F5F9] text-[#64748B] border-[#CBD5E1]" }
      default:
        return { label: status, badge: "bg-[#F8FAFC] text-[#475569] border-[#E2E8F0]" }
    }
  }

  const filteredApps = applications.filter((app) => {
    const matchesSearch =
      (app.company_name || "").toLowerCase().includes(searchTerm.toLowerCase()) ||
      (app.drive_title || "").toLowerCase().includes(searchTerm.toLowerCase()) ||
      (app.job_position_title || "").toLowerCase().includes(searchTerm.toLowerCase())

    if (!matchesSearch) return false

    if (statusFilter === "ALL") return true
    if (statusFilter === "ACTIVE") {
      return ["APPLIED", "SHORTLISTED", "IN_ASSESSMENT", "IN_INTERVIEW"].includes(app.status)
    }
    if (statusFilter === "OFFERS") {
      return ["SELECTED", "OFFER_ISSUED", "OFFER_ACCEPTED"].includes(app.status)
    }
    if (statusFilter === "CLOSED") {
      return ["REJECTED", "WITHDRAWN"].includes(app.status)
    }
    return app.status === statusFilter
  })

  const stats = {
    total: applications.length,
    active: applications.filter((a) => ["APPLIED", "SHORTLISTED", "IN_ASSESSMENT", "IN_INTERVIEW"].includes(a.status)).length,
    offers: applications.filter((a) => ["SELECTED", "OFFER_ISSUED", "OFFER_ACCEPTED"].includes(a.status)).length,
    closed: applications.filter((a) => ["REJECTED", "WITHDRAWN"].includes(a.status)).length,
  }

  return (
    <div className="space-y-6">
      {/* Toast */}
      {toastMessage && (
        <div className="p-3 bg-[#ECFDF5] border border-[#A7F3D0] rounded-2xl flex items-center justify-between text-xs text-[#065F46] font-medium shadow-xs">
          <span>{toastMessage}</span>
          <button onClick={() => setToastMessage(null)} className="text-[#065F46] font-bold">
            ×
          </button>
        </div>
      )}

      {/* Header & KPI Summary */}
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-[#141632]">My Applications</h1>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#EEF2FF] text-[#2E5BFF]">
                {applications.length} Applied
              </span>
            </div>
            <p className="text-xs text-[#6B6E8C] mt-1">
              Track your real-time recruitment progression, sequential round timelines, and offer updates.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={fetchMyApplications}
              disabled={loading}
              className="px-3.5 py-2 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              <span>Refresh</span>
            </button>
            {onNavigateToDrives && (
              <button
                onClick={onNavigateToDrives}
                className="px-4 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer flex items-center gap-1.5"
              >
                <Briefcase className="w-3.5 h-3.5" />
                <span>Explore Placement Drives</span>
              </button>
            )}
          </div>
        </div>

        {/* Quick KPI Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5 pt-5 border-t border-[#EEEDF5]">
          <div
            onClick={() => setStatusFilter("ALL")}
            className={`p-3 rounded-2xl border transition-all cursor-pointer ${
              statusFilter === "ALL" ? "bg-[#EEF2FF] border-[#2E5BFF]" : "bg-[#F7F6FB] border-[#EEEDF5] hover:bg-white"
            }`}
          >
            <span className="text-[11px] font-semibold text-[#6B6E8C] block">Total Applications</span>
            <span className="text-lg font-bold text-[#141632] mt-0.5 block">{stats.total}</span>
          </div>
          <div
            onClick={() => setStatusFilter("ACTIVE")}
            className={`p-3 rounded-2xl border transition-all cursor-pointer ${
              statusFilter === "ACTIVE" ? "bg-[#EEF2FF] border-[#2E5BFF]" : "bg-[#F7F6FB] border-[#EEEDF5] hover:bg-white"
            }`}
          >
            <span className="text-[11px] font-semibold text-[#0891B2] block">In Progress / Rounds</span>
            <span className="text-lg font-bold text-[#0891B2] mt-0.5 block">{stats.active}</span>
          </div>
          <div
            onClick={() => setStatusFilter("OFFERS")}
            className={`p-3 rounded-2xl border transition-all cursor-pointer ${
              statusFilter === "OFFERS" ? "bg-[#ECFDF5] border-[#10B981]" : "bg-[#F7F6FB] border-[#EEEDF5] hover:bg-white"
            }`}
          >
            <span className="text-[11px] font-semibold text-[#059669] block">Offers Received</span>
            <span className="text-lg font-bold text-[#059669] mt-0.5 block">{stats.offers}</span>
          </div>
          <div
            onClick={() => setStatusFilter("CLOSED")}
            className={`p-3 rounded-2xl border transition-all cursor-pointer ${
              statusFilter === "CLOSED" ? "bg-[#F1F5F9] border-[#94A3B8]" : "bg-[#F7F6FB] border-[#EEEDF5] hover:bg-white"
            }`}
          >
            <span className="text-[11px] font-semibold text-[#64748B] block">Closed / Withdrawn</span>
            <span className="text-lg font-bold text-[#64748B] mt-0.5 block">{stats.closed}</span>
          </div>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-[#6B6E8C]" />
          <input
            type="text"
            placeholder="Search by company or role..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 bg-white rounded-xl border border-[#EEEDF5] text-xs text-[#141632] placeholder-[#6B6E8C] focus:outline-none focus:border-[#2E5BFF]"
          />
        </div>
        <div className="flex items-center gap-1.5 self-start sm:self-auto overflow-x-auto w-full sm:w-auto pb-1 sm:pb-0">
          {[
            { id: "ALL", label: "All" },
            { id: "ACTIVE", label: "In Progress" },
            { id: "SHORTLISTED", label: "Shortlisted" },
            { id: "OFFERS", label: "Selected" },
            { id: "CLOSED", label: "Closed" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                statusFilter === tab.id
                  ? "bg-[#2E5BFF] text-white shadow-2xs"
                  : "bg-white border border-[#EEEDF5] text-[#3A3D5C] hover:bg-[#F7F6FB]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Applications List */}
      {loading ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center shadow-xs">
          <div className="w-8 h-8 rounded-full border-2 border-[#2E5BFF] border-t-transparent animate-spin mx-auto mb-3" />
          <p className="text-xs text-[#6B6E8C] font-medium">Fetching your application history...</p>
        </div>
      ) : filteredApps.length === 0 ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center shadow-xs space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center mx-auto">
            <Briefcase className="w-7 h-7" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-[#141632]">
              {searchTerm || statusFilter !== "ALL" ? "No Matching Applications Found" : "No Applications Submitted Yet"}
            </h3>
            <p className="text-xs text-[#6B6E8C] mt-1 max-w-sm mx-auto leading-relaxed">
              {searchTerm || statusFilter !== "ALL"
                ? "Try clearing your filters or searching with a different keyword."
                : "Explore the live placement drives on campus, review eligibility criteria, and submit your resume to start getting shortlisted."}
            </p>
          </div>
          {onNavigateToDrives && (
            <button
              onClick={onNavigateToDrives}
              className="px-5 py-2.5 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer inline-flex items-center gap-2"
            >
              <Briefcase className="w-4 h-4" />
              <span>Browse Active Placement Drives</span>
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {filteredApps.map((app) => {
            const st = formatStatus(app.status)
            const isExpanded = expandedDriveId === app.drive_id
            return (
              <div
                key={app.id}
                className="bg-white border border-[#EEEDF5] rounded-3xl p-5 shadow-xs hover:border-[#CBD5E1] transition-all space-y-4"
              >
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div className="flex items-start gap-3.5">
                    <div className="w-11 h-11 rounded-2xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center shrink-0 font-bold text-sm">
                      <Building2 className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2.5 flex-wrap">
                        <h3 className="text-sm font-bold text-[#141632]">{app.drive_title}</h3>
                        <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${st.badge}`}>
                          {st.label}
                        </span>
                      </div>
                      <p className="text-xs text-[#3A3D5C] font-medium mt-0.5 flex items-center gap-2">
                        <span>{app.company_name}</span>
                        {app.job_position_title && (
                          <>
                            <span className="text-[#6B6E8C]">•</span>
                            <span className="text-[#2E5BFF] font-semibold">{app.job_position_title}</span>
                          </>
                        )}
                        {app.total_ctc > 0 && (
                          <>
                            <span className="text-[#6B6E8C]">•</span>
                            <span className="text-[#10B981] font-semibold">INR {app.total_ctc.toLocaleString()}</span>
                          </>
                        )}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-start md:self-auto">
                    <button
                      onClick={() => setExpandedDriveId(isExpanded ? null : app.drive_id)}
                      className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer border ${
                        isExpanded
                          ? "bg-[#EEF2FF] border-[#2E5BFF] text-[#2E5BFF]"
                          : "bg-[#F7F6FB] border-[#EEEDF5] text-[#3A3D5C] hover:bg-white"
                      }`}
                    >
                      <Layers className="w-3.5 h-3.5" />
                      <span>{isExpanded ? "Hide Round Timeline" : "View Round Timeline"}</span>
                      {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                    </button>

                    {app.status === "APPLIED" && (
                      <button
                        onClick={() => {
                          setWithdrawingApp(app)
                          setWithdrawReason("")
                        }}
                        className="px-3 py-1.5 rounded-xl border border-[#FEE2E2] hover:bg-[#FEF2F2] text-xs font-semibold text-[#DC2626] transition-colors cursor-pointer"
                        title="Withdraw your application"
                      >
                        Withdraw
                      </button>
                    )}
                  </div>
                </div>

                {/* Subtitle meta */}
                <div className="flex items-center gap-4 text-[11px] text-[#6B6E8C] pt-3 border-t border-[#F7F6FB] flex-wrap">
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5 text-[#8C90A8]" />
                    Applied: {new Date(app.applied_at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}
                  </span>
                  <span className="flex items-center gap-1">
                    <FileText className="w-3.5 h-3.5 text-[#8C90A8]" />
                    Resume: <span className="font-semibold text-[#3A3D5C]">{app.resume_title || "Primary Resume"}</span>
                  </span>
                  {app.withdrawn_at && (
                    <span className="text-[#DC2626] font-medium">
                      Withdrawn on {new Date(app.withdrawn_at).toLocaleDateString()}
                    </span>
                  )}
                </div>

                {/* Expanded Sequential Round Timeline */}
                {isExpanded && (
                  <div className="pt-4 border-t border-[#EEEDF5] animate-in fade-in duration-150">
                    <StudentRoundTimeline
                      driveId={app.drive_id}
                      companyName={app.company_name}
                      isApplied={true}
                    />
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {/* Withdrawal Confirmation Modal */}
      {withdrawingApp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-xl bg-[#FEE2E2] text-[#DC2626] flex items-center justify-center">
                  <AlertTriangle className="w-4 h-4" />
                </div>
                <h3 className="text-sm font-bold text-[#141632]">Withdraw Application</h3>
              </div>
              <button
                onClick={() => setWithdrawingApp(null)}
                className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB]"
              >
                ×
              </button>
            </div>
            <p className="text-xs text-[#6B6E8C] leading-relaxed">
              Are you sure you want to withdraw your application for{" "}
              <strong className="text-[#141632]">{withdrawingApp.drive_title}</strong>? Once withdrawn, you may only re-apply
              if registrations are still active.
            </p>
            <div>
              <label className="block text-xs font-semibold text-[#3A3D5C] mb-1">
                Reason for Withdrawal <span className="text-[#DC2626]">*</span>
              </label>
              <textarea
                value={withdrawReason}
                onChange={(e) => setWithdrawReason(e.target.value)}
                placeholder="e.g. Planning for higher studies / Preparing for core sector..."
                rows={3}
                className="w-full p-2.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632] focus:outline-none focus:border-[#2E5BFF]"
              />
            </div>
            <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#EEEDF5]">
              <button
                onClick={() => setWithdrawingApp(null)}
                className="px-3.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB]"
              >
                Cancel
              </button>
              <button
                onClick={handleWithdraw}
                disabled={withdrawing || !withdrawReason.trim()}
                className="px-4 py-1.5 rounded-xl bg-[#DC2626] hover:bg-[#B91C1C] text-white text-xs font-semibold shadow-xs disabled:opacity-50"
              >
                {withdrawing ? "Withdrawing..." : "Confirm Withdrawal"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
