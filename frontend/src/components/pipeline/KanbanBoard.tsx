import React, { useEffect, useState } from "react"
import {
  ChevronRight,
  XCircle,
  Sparkles,
  Search,
  RefreshCw,
  Building2,
  Briefcase,
  Users,
  FileText,
  RotateCcw,
  ExternalLink,
  Layers,
  ArrowRight,
} from "lucide-react"
import { api } from "../../lib/api"

export interface RoleRegistrationBreakdown {
  position_id: number
  role_title: string
  employment_type?: string
  openings?: number | null
  registered_count: number
  percentage_of_total: number
}

export interface CandidatePipelineItem {
  application_id: number
  student_id: number
  student_name: string
  roll_number: string
  department_code: string
  current_cgpa: number
  active_backlogs: number
  job_position_id?: number | null
  job_position_title?: string | null
  resume_document_id?: number | null
  resume_title?: string | null
  resume_url?: string | null
  status: "APPLIED" | "SHORTLISTED" | "IN_ASSESSMENT" | "IN_INTERVIEW" | "SELECTED" | "REJECTED"
  availability_status: "AVAILABLE" | "INTERVIEWING_ELSEWHERE" | "OFFER_HELD"
  held_offer_summary?: string | null
  applied_at: string
  stage_updated_at?: string | null
}

export interface DrivePipelineData {
  drive_id: number
  drive_title: string
  company_id?: number | null
  company_name?: string | null
  company_logo_url?: string | null
  drive_code?: string | null
  status?: string | null
  total_registered: number
  total_applicants: number
  roles_breakdown: RoleRegistrationBreakdown[]
  stages_count: Record<string, number>
  candidates: CandidatePipelineItem[]
}

export interface DriveOption {
  id: number
  title: string
  drive_code: string
  company_name: string
  company_id: number
  status: string
  company_logo_url?: string | null
}

const STAGES: {
  key: CandidatePipelineItem["status"]
  label: string
  borderColor: string
  badgeColor: string
}[] = [
  { key: "APPLIED", label: "Registered / Applied", borderColor: "border-t-[#2E5BFF]", badgeColor: "bg-[#EEF2FF] text-[#2E5BFF]" },
  { key: "SHORTLISTED", label: "Shortlisted", borderColor: "border-t-[#6366F1]", badgeColor: "bg-[#EEF2FF] text-[#6366F1]" },
  { key: "IN_ASSESSMENT", label: "In Assessment / OA", borderColor: "border-t-[#06B6D4]", badgeColor: "bg-[#ECFEFF] text-[#06B6D4]" },
  { key: "IN_INTERVIEW", label: "In Interview", borderColor: "border-t-[#F59E0B]", badgeColor: "bg-[#FFFBEB] text-[#D97706]" },
  { key: "SELECTED", label: "Selected / Offered", borderColor: "border-t-[#10B981]", badgeColor: "bg-[#ECFDF5] text-[#10B981]" },
  { key: "REJECTED", label: "Rejected / Dropped", borderColor: "border-t-[#EF4444]", badgeColor: "bg-[#FEF2F2] text-[#EF4444]" },
]

export const KanbanBoard: React.FC = () => {
  const [drives, setDrives] = useState<DriveOption[]>([])
  const [selectedDriveId, setSelectedDriveId] = useState<number | null>(null)
  const [selectedPositionId, setSelectedPositionId] = useState<number | null>(null)
  const [pipelineData, setPipelineData] = useState<DrivePipelineData | null>(null)
  const [loadingDrives, setLoadingDrives] = useState<boolean>(true)
  const [loadingPipeline, setLoadingPipeline] = useState<boolean>(false)
  const [transitioningAppId, setTransitioningAppId] = useState<number | null>(null)
  const [searchTerm, setSearchTerm] = useState("")

  // Fetch list of available placement drives
  const fetchDrives = async () => {
    setLoadingDrives(true)
    try {
      const resp = await api.get<any>("/drives")
      const list: DriveOption[] = (Array.isArray(resp) ? resp : resp?.data || []).map((d: any) => ({
        id: d.id,
        title: d.title,
        drive_code: d.drive_code || `DRV-${d.id}`,
        company_name: d.company?.legal_name || d.company_name || "Company",
        company_id: d.company_id || d.company?.id || 0,
        status: d.status || "ACTIVE",
        company_logo_url: d.company?.logo_url || null,
      }))
      setDrives(list)
      if (list.length > 0 && !selectedDriveId) {
        setSelectedDriveId(list[0].id)
      }
    } catch (err) {
      console.error("Failed to load drives for pipeline:", err)
      setDrives([])
    } finally {
      setLoadingDrives(false)
    }
  }

  // Fetch pipeline data for selected drive and position filter
  const fetchPipeline = async (driveId: number, positionId?: number | null) => {
    setLoadingPipeline(true)
    try {
      const url = `/drives/${driveId}/pipeline${positionId ? `?position_id=${positionId}` : ""}`
      const resp = await api.get<any>(url)
      const data: DrivePipelineData = resp?.data || resp
      setPipelineData(data)
    } catch (err) {
      console.error("Failed to load pipeline data:", err)
      setPipelineData(null)
    } finally {
      setLoadingPipeline(false)
    }
  }

  useEffect(() => {
    fetchDrives()
  }, [])

  useEffect(() => {
    if (selectedDriveId) {
      fetchPipeline(selectedDriveId, selectedPositionId)
    }
  }, [selectedDriveId, selectedPositionId])

  const getNextStage = (current: CandidatePipelineItem["status"]): CandidatePipelineItem["status"] | null => {
    switch (current) {
      case "APPLIED":
        return "SHORTLISTED"
      case "SHORTLISTED":
        return "IN_ASSESSMENT"
      case "IN_ASSESSMENT":
        return "IN_INTERVIEW"
      case "IN_INTERVIEW":
        return "SELECTED"
      default:
        return null
    }
  }

  const handleStageTransition = async (applicationId: number, toStage: CandidatePipelineItem["status"]) => {
    setTransitioningAppId(applicationId)
    try {
      await api.put(`/applications/${applicationId}/stage`, { to_stage: toStage })
      // Update local state optimistically
      if (pipelineData) {
        setPipelineData({
          ...pipelineData,
          candidates: pipelineData.candidates.map((c) =>
            c.application_id === applicationId ? { ...c, status: toStage } : c
          ),
          stages_count: {
            ...pipelineData.stages_count,
            [toStage]: (pipelineData.stages_count[toStage] || 0) + 1,
          },
        })
      }
    } catch (err) {
      console.error("Failed to transition application stage:", err)
    } finally {
      setTransitioningAppId(null)
      // Refetch to sync stages_count accurately
      if (selectedDriveId) {
        fetchPipeline(selectedDriveId, selectedPositionId)
      }
    }
  }

  const filteredCandidates = (pipelineData?.candidates || []).filter((c) => {
    const q = searchTerm.toLowerCase().trim()
    if (!q) return true
    return (
      c.student_name.toLowerCase().includes(q) ||
      c.roll_number.toLowerCase().includes(q) ||
      c.department_code.toLowerCase().includes(q) ||
      (c.job_position_title && c.job_position_title.toLowerCase().includes(q))
    )
  })

  const selectedDrive = drives.find((d) => d.id === selectedDriveId)

  return (
    <div className="space-y-6">
      {/* 1. Header & Drive Selector Bar */}
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-5 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-bold text-[#141632] flex items-center gap-2">
              <Building2 className="w-5 h-5 text-[#2E5BFF]" />
              Candidate Pipeline Board
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#EEF2FF] text-[#2E5BFF]">
              Company-Centric Workspace
            </span>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Track student applicants through each recruitment round with role breakdown and cross-company availability.
          </p>
        </div>

        {/* Controls: Drive Select, Search, Refresh */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {/* Drive Selector */}
          <div className="relative">
            <select
              value={selectedDriveId || ""}
              onChange={(e) => {
                const id = Number(e.target.value)
                setSelectedDriveId(id)
                setSelectedPositionId(null) // Reset role filter on drive switch
              }}
              disabled={loadingDrives || drives.length === 0}
              className="h-10 pl-3 pr-8 text-xs font-semibold bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl outline-none focus:border-[#2E5BFF] text-[#141632] cursor-pointer appearance-none min-w-[240px] max-w-[320px] truncate"
            >
              {drives.length === 0 ? (
                <option value="">No drives available</option>
              ) : (
                drives.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.company_name} — {d.title} ({d.drive_code})
                  </option>
                ))
              )}
            </select>
          </div>

          {/* Search bar */}
          <div className="relative w-48 sm:w-64">
            <Search className="w-4 h-4 text-[#6B6E8C] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search name, roll no..."
              className="w-full h-10 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl outline-none focus:border-[#2E5BFF] text-[#141632]"
            />
          </div>

          {/* Refresh button */}
          <button
            onClick={() => {
              if (selectedDriveId) fetchPipeline(selectedDriveId, selectedPositionId)
            }}
            disabled={loadingPipeline}
            className="h-10 px-3.5 rounded-2xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#141632] hover:bg-[#F7F6FB] transition-colors cursor-pointer flex items-center gap-1.5 shrink-0"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loadingPipeline ? "animate-spin" : ""}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </div>

      {/* 2. Company Context & Role Tracks Summary Bar */}
      {pipelineData && (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-5 shadow-xs space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#EEEDF5] pb-4">
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-[#2E5BFF] to-[#8B5CF6] text-white flex items-center justify-center font-bold text-base shadow-xs shrink-0">
                {pipelineData.company_name?.charAt(0) || "C"}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-bold text-[#141632]">{pipelineData.company_name}</h2>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-[#F7F6FB] border border-[#EEEDF5] text-[#6B6E8C]">
                    {pipelineData.drive_code}
                  </span>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF] border border-[#BFDBFE]">
                    {pipelineData.status === "PUBLISHED" ? "ACTIVE" : (pipelineData.status || "ACTIVE")}
                  </span>
                </div>
                <div className="text-xs text-[#6B6E8C] mt-0.5 font-medium">{pipelineData.drive_title}</div>
              </div>
            </div>

            {/* Total Registered KPI Badge */}
            <div className="flex items-center gap-2">
              <div className="px-3.5 py-2 rounded-2xl bg-[#EEF2FF] border border-[#BFDBFE] flex items-center gap-2">
                <Users className="w-4 h-4 text-[#2E5BFF]" />
                <span className="text-xs font-bold text-[#1E40AF]">
                  {pipelineData.total_registered} Registered {pipelineData.total_registered === 1 ? "Student" : "Students"}
                </span>
              </div>
            </div>
          </div>

          {/* Role Segment Pills */}
          <div>
            <div className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-[#2E5BFF]" />
              Role Segment Tracks (Competition Ratio):
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              {/* All Roles Pill */}
              <button
                onClick={() => setSelectedPositionId(null)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5 border ${
                  selectedPositionId === null
                    ? "bg-[#141632] text-white border-[#141632] shadow-2xs"
                    : "bg-[#F7F6FB] text-[#6B6E8C] border-[#EEEDF5] hover:text-[#141632] hover:bg-white"
                }`}
              >
                <span>All Roles</span>
                <span
                  className={`text-[10px] font-bold px-1.5 py-0.2 rounded-md ${
                    selectedPositionId === null ? "bg-white/20 text-white" : "bg-[#EEEDF5] text-[#6B6E8C]"
                  }`}
                >
                  {pipelineData.total_registered}
                </span>
              </button>

              {/* Role-specific pills */}
              {pipelineData.roles_breakdown.map((role) => {
                const isSelected = selectedPositionId === role.position_id
                const ratio = role.openings ? (role.registered_count / role.openings).toFixed(1) : null
                return (
                  <button
                    key={role.position_id}
                    onClick={() => setSelectedPositionId(isSelected ? null : role.position_id)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer flex items-center gap-2 border ${
                      isSelected
                        ? "bg-[#2E5BFF] text-white border-[#2E5BFF] shadow-2xs"
                        : "bg-[#F7F6FB] text-[#3A3D5C] border-[#EEEDF5] hover:text-[#141632] hover:bg-white"
                    }`}
                  >
                    <span>{role.role_title}</span>
                    <span
                      className={`text-[10px] font-mono font-bold px-1.5 py-0.2 rounded-md ${
                        isSelected ? "bg-white/20 text-white" : "bg-[#EEEDF5] text-[#6B6E8C]"
                      }`}
                    >
                      {role.registered_count} apps {role.openings ? `/ ${role.openings} pos (${ratio}x)` : ""}
                    </span>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Conversion Funnel Bar */}
          <div className="pt-2 border-t border-[#EEEDF5]/70">
            <div className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider mb-2">
              Recruitment Conversion Funnel:
            </div>
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs">
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#EEF2FF] text-[#1E40AF] font-bold shrink-0">
                <span>Registered: {pipelineData.total_registered}</span>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-[#B7B9CC] shrink-0" />
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#EEF2FF] text-[#6366F1] font-bold shrink-0">
                <span>Shortlist: {pipelineData.stages_count["SHORTLISTED"] || 0}</span>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-[#B7B9CC] shrink-0" />
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#ECFEFF] text-[#0891B2] font-bold shrink-0">
                <span>Assessment: {pipelineData.stages_count["IN_ASSESSMENT"] || 0}</span>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-[#B7B9CC] shrink-0" />
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FFFBEB] text-[#D97706] font-bold shrink-0">
                <span>Interview: {pipelineData.stages_count["IN_INTERVIEW"] || 0}</span>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-[#B7B9CC] shrink-0" />
              <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#ECFDF5] text-[#059669] font-bold shrink-0">
                <Sparkles className="w-3 h-3 text-[#10B981]" />
                <span>Offers: {pipelineData.stages_count["SELECTED"] || 0}</span>
              </div>
              {(pipelineData.stages_count["REJECTED"] || 0) > 0 && (
                <>
                  <span className="text-[#B7B9CC] px-1">•</span>
                  <div className="flex items-center gap-1 px-2 py-0.5 rounded-lg bg-[#FEF2F2] text-[#DC2626] font-medium text-[11px] shrink-0">
                    <span>Dropped: {pipelineData.stages_count["REJECTED"]}</span>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 3. Empty State if no drives */}
      {!loadingDrives && drives.length === 0 && (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-md mx-auto space-y-3">
          <Briefcase className="w-10 h-10 text-[#EEEDF5] mx-auto" />
          <h3 className="text-sm font-bold text-[#141632]">No recruitment drives found</h3>
          <p className="text-xs text-[#6B6E8C]">
            Create a placement drive on the Drives tab to begin receiving candidate applications and managing this Kanban pipeline.
          </p>
        </div>
      )}

      {/* 4. Loading State */}
      {loadingPipeline && (
        <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2 bg-white border border-[#EEEDF5] rounded-3xl">
          <RefreshCw className="w-6 h-6 text-[#2E5BFF] animate-spin" />
          <span className="font-semibold">Loading live candidate pipeline for {selectedDrive?.company_name || "company"}...</span>
        </div>
      )}

      {/* 5. 6 Live Kanban Columns */}
      {!loadingPipeline && pipelineData && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3.5 overflow-x-auto pb-6">
          {STAGES.map((stage) => {
            const stageCandidates = filteredCandidates.filter((c) => c.status === stage.key)
            return (
              <div
                key={stage.key}
                className={`bg-[#F7F6FB] border border-[#EEEDF5] border-t-4 ${stage.borderColor} rounded-2xl flex flex-col min-h-[550px] shadow-2xs`}
              >
                {/* Column Header */}
                <div className="p-3 border-b border-[#EEEDF5] flex items-center justify-between bg-white rounded-t-xl">
                  <span className="text-xs font-bold text-[#141632] truncate">{stage.label}</span>
                  <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${stage.badgeColor}`}>
                    {stageCandidates.length}
                  </span>
                </div>

                {/* Candidate Cards List */}
                <div className="p-2.5 flex-1 space-y-2.5 overflow-y-auto">
                  {stageCandidates.length === 0 ? (
                    <div className="h-32 border-2 border-dashed border-[#EEEDF5] rounded-xl flex items-center justify-center text-xs text-[#B7B9CC] font-medium text-center p-3">
                      No candidates in {stage.label.toLowerCase()}
                    </div>
                  ) : (
                    stageCandidates.map((cand) => {
                      const nextStage = getNextStage(cand.status)
                      const isTransitioning = transitioningAppId === cand.application_id

                      return (
                        <div
                          key={cand.application_id}
                          className="bg-white border border-[#EEEDF5] p-3.5 rounded-2xl shadow-xs hover:border-[#2E5BFF]/40 transition-all space-y-2.5"
                        >
                          {/* Student Header & CGPA */}
                          <div className="flex items-start justify-between gap-1.5">
                            <div className="min-w-0">
                              <div className="font-bold text-xs text-[#141632] truncate" title={cand.student_name}>
                                {cand.student_name}
                              </div>
                              <div className="font-mono text-[10px] text-[#6B6E8C]">
                                {cand.roll_number}
                              </div>
                            </div>
                            <span className="font-mono font-bold text-[11px] px-1.5 py-0.5 rounded-md bg-[#EEF2FF] text-[#2E5BFF] shrink-0">
                              {cand.current_cgpa ? cand.current_cgpa.toFixed(2) : "—"} CGPA
                            </span>
                          </div>

                          {/* Role Track Tag */}
                          {cand.job_position_title && (
                            <div className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-[#F7F6FB] border border-[#EEEDF5] text-[#3A3D5C] truncate">
                              💼 {cand.job_position_title}
                            </div>
                          )}

                          {/* Department & Backlogs */}
                          <div className="flex items-center justify-between text-[10px] text-[#6B6E8C]">
                            <span className="truncate">{cand.department_code}</span>
                            <span className={cand.active_backlogs > 0 ? "text-[#EF4444] font-bold" : "text-[#10B981]"}>
                              {cand.active_backlogs > 0 ? `${cand.active_backlogs} Backlogs` : "0 Backlogs"}
                            </span>
                          </div>

                          {/* Cross-Company Availability Badge */}
                          <div className="pt-1">
                            {cand.availability_status === "OFFER_HELD" ? (
                              <div
                                className="text-[10px] font-bold px-2 py-1 rounded-lg bg-[#FAF5FF] text-[#7E22CE] border border-[#E9D5FF] flex items-center gap-1"
                                title={cand.held_offer_summary || "Holds offer elsewhere"}
                              >
                                <span className="w-1.5 h-1.5 rounded-full bg-[#9333EA] shrink-0" />
                                <span className="truncate">Offer: {cand.held_offer_summary || "Held"}</span>
                              </div>
                            ) : cand.availability_status === "INTERVIEWING_ELSEWHERE" ? (
                              <div className="text-[10px] font-bold px-2 py-1 rounded-lg bg-[#FFFBEB] text-[#B45309] border border-[#FDE68A] flex items-center gap-1">
                                <span className="w-1.5 h-1.5 rounded-full bg-[#F59E0B] shrink-0" />
                                <span className="truncate">Active In Another Round</span>
                              </div>
                            ) : (
                              <div className="text-[10px] font-bold px-2 py-0.5 rounded-lg bg-[#ECFDF5] text-[#047857] border border-[#A7F3D0] flex items-center gap-1">
                                <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] shrink-0" />
                                <span>Available / Unplaced</span>
                              </div>
                            )}
                          </div>

                          {/* Resume Link & Action Buttons */}
                          <div className="flex items-center justify-between pt-2 border-t border-[#EEEDF5] text-[10px]">
                            {/* Resume View */}
                            {cand.resume_document_id ? (
                              <a
                                href={`/api/v1/students/documents/${cand.resume_document_id}/download`}
                                target="_blank"
                                rel="noreferrer"
                                className="text-[#2E5BFF] hover:underline flex items-center gap-1 font-semibold cursor-pointer"
                              >
                                <FileText className="w-3 h-3" />
                                <span>Resume</span>
                                <ExternalLink className="w-2.5 h-2.5 text-[#B7B9CC]" />
                              </a>
                            ) : (
                              <span className="text-[#B7B9CC]">No PDF</span>
                            )}

                            {/* Stage Action Controls */}
                            <div className="flex items-center gap-1">
                              {/* If in REJECTED column, provide restore action */}
                              {cand.status === "REJECTED" ? (
                                <button
                                  onClick={() => handleStageTransition(cand.application_id, "APPLIED")}
                                  disabled={isTransitioning}
                                  title="Restore candidate to Applied"
                                  className="px-2 py-1 rounded-lg bg-white border border-[#EEEDF5] text-[#2E5BFF] hover:bg-[#EEF2FF] font-semibold flex items-center gap-1 cursor-pointer transition-colors"
                                >
                                  <RotateCcw className="w-3 h-3" /> Restore
                                </button>
                              ) : (
                                <>
                                  {/* Quick Reject button */}
                                  <button
                                    onClick={() => handleStageTransition(cand.application_id, "REJECTED")}
                                    disabled={isTransitioning}
                                    title="Drop / Reject candidate"
                                    className="p-1 rounded-lg text-[#B7B9CC] hover:text-[#EF4444] hover:bg-[#FEE2E2] transition-colors cursor-pointer"
                                  >
                                    <XCircle className="w-3.5 h-3.5" />
                                  </button>

                                  {/* Advance button */}
                                  {nextStage && (
                                    <button
                                      onClick={() => handleStageTransition(cand.application_id, nextStage)}
                                      disabled={isTransitioning}
                                      className="px-2 py-1 rounded-lg bg-[#2E5BFF] hover:bg-[#2348E6] text-white font-semibold transition-colors flex items-center gap-0.5 shadow-2xs cursor-pointer"
                                    >
                                      <span>Advance</span>
                                      <ChevronRight className="w-3 h-3" />
                                    </button>
                                  )}

                                  {/* Final Selected celebration */}
                                  {cand.status === "SELECTED" && (
                                    <span className="text-[#10B981] font-bold flex items-center gap-1 px-1.5 py-0.5 rounded-md bg-[#ECFDF5] border border-[#A7F3D0]">
                                      <Sparkles className="w-3 h-3" /> Offered
                                    </span>
                                  )}
                                </>
                              )}
                            </div>
                          </div>
                        </div>
                      )
                    })
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
