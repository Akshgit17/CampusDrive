import React, { useEffect, useState, useMemo } from "react"
import {
  Search,
  CheckCircle2,
  Clock,
  UserCheck,
  UserX,
  MapPin,
  Calendar,
  Filter,
  RefreshCw,
  Users,
  Video,
  ExternalLink,
  Download,
  CheckSquare,
  Square,
  MessageSquare,
  RotateCcw,
  Building2,
  FileText,
  X,
  Layers,
  Plus,
} from "lucide-react"
import { api } from "../../lib/api"
import { RoundsManagerModal } from "../drives/RoundsManagerModal"

export interface RoundCandidateItem {
  result_id: number
  round_id: number
  application_id: number
  student_id: number
  student_name: string
  roll_number: string
  department_code: string
  job_position_title?: string | null
  attendance_status: "UNMARKED" | "PRESENT" | "ABSENT" | "EXCUSED"
  checked_in_at?: string | null
  marked_by_user_id?: number | null
  marked_by_name?: string | null
  attendance_notes?: string | null
  score?: number | null
  result_status: string
}

export interface RoundRosterData {
  round_id: number
  round_number: number
  round_name: string
  round_type: string
  scheduled_date?: string | null
  start_time?: string | null
  end_time?: string | null
  venue_mode: string
  venue_location?: string | null
  meeting_link?: string | null
  instructions?: string | null
  total_candidates: number
  present_count: number
  absent_count: number
  excused_count: number
  unmarked_count: number
  turnout_percentage: number
  candidates: RoundCandidateItem[]
}

export interface DriveSummary {
  id: number
  title: string
  company_name: string
  status: string
}

export interface RoundSummary {
  id: number
  round_number: number
  name: string
  round_type: string
  scheduled_date?: string | null
  start_time?: string | null
  end_time?: string | null
  venue_mode?: string
  venue_location?: string | null
  meeting_link?: string | null
  instructions?: string | null
  status?: string
}

interface AttendanceCockpitProps {
  initialDriveId?: number | null
  initialRoundId?: number | null
  onNavigate?: (path: string) => void
}

export const AttendanceCockpit: React.FC<AttendanceCockpitProps> = ({
  initialDriveId,
  initialRoundId,
  onNavigate,
}) => {
  // Drives & Rounds selection
  const [drives, setDrives] = useState<DriveSummary[]>([])
  const [selectedDriveId, setSelectedDriveId] = useState<number | null>(initialDriveId || null)
  const [rounds, setRounds] = useState<RoundSummary[]>([])
  const [selectedRoundId, setSelectedRoundId] = useState<number | null>(initialRoundId || null)

  // Roster data
  const [roster, setRoster] = useState<RoundRosterData | null>(null)
  const [loadingDrives, setLoadingDrives] = useState<boolean>(true)
  const [loadingRounds, setLoadingRounds] = useState<boolean>(false)
  const [loadingRoster, setLoadingRoster] = useState<boolean>(false)

  // Modals & Panels
  const [isRoundsModalOpen, setIsRoundsModalOpen] = useState(false)

  // Filters & Search
  const [searchTerm, setSearchTerm] = useState("")
  const [filterStatus, setFilterStatus] = useState<string>("ALL")
  const [selectedApplicationIds, setSelectedApplicationIds] = useState<Set<number>>(new Set())

  // Mutating states
  const [actionLoadingIds, setActionLoadingIds] = useState<Set<number>>(new Set())
  const [bulkUpdating, setBulkUpdating] = useState<boolean>(false)

  // Notes Modal state
  const [noteModalTarget, setNoteModalTarget] = useState<RoundCandidateItem | null>(null)
  const [noteInputValue, setNoteInputValue] = useState("")
  const [noteStatusValue, setNoteStatusValue] = useState<"PRESENT" | "ABSENT" | "EXCUSED" | "UNMARKED">("EXCUSED")
  const [savingNote, setSavingNote] = useState(false)

  // 1. Fetch drives on mount
  useEffect(() => {
    const fetchDrives = async () => {
      setLoadingDrives(true)
      try {
        const res = await api.get<any>("/drives")
        const rawList = Array.isArray(res) ? res : res?.items || res?.data || []
        const mapped: DriveSummary[] = rawList.map((d: any) => ({
          id: d.id,
          title: d.title || `Drive #${d.id}`,
          company_name: d.company_name || d.company?.legal_name || d.company?.trade_name || "Company",
          status: d.status || "ACTIVE",
        }))
        setDrives(mapped)

        if (mapped.length > 0) {
          // If initialDriveId passed, use it. Otherwise prioritize in-progress drive or first drive
          const inProgressDrive = mapped.find((d) => d.status === "IN_PROGRESS")
          const matchedDrive = initialDriveId
            ? mapped.find((d) => d.id === initialDriveId)
            : inProgressDrive || mapped[0]
          setSelectedDriveId(matchedDrive ? matchedDrive.id : mapped[0].id)
        } else {
          setSelectedDriveId(null)
        }
      } catch (err) {
        console.error("Failed to load drives:", err)
        setDrives([])
        setSelectedDriveId(null)
      } finally {
        setLoadingDrives(false)
      }
    }
    fetchDrives()
  }, [initialDriveId])

  // Synchronize when initialDriveId prop changes externally
  useEffect(() => {
    if (initialDriveId) {
      setSelectedDriveId(initialDriveId)
    }
  }, [initialDriveId])

  // 2. Fetch rounds when selected drive changes
  const fetchRounds = async () => {
    if (!selectedDriveId) {
      setRounds([])
      setSelectedRoundId(null)
      setRoster(null)
      return
    }

    setLoadingRounds(true)
    try {
      const res = await api.get<any>(`/drives/${selectedDriveId}/rounds`)
      const rawRounds = Array.isArray(res) ? res : res?.data || []
      const mappedRounds: RoundSummary[] = rawRounds.map((r: any) => ({
        id: r.id,
        round_number: r.round_number || 1,
        name: r.name || `Round ${r.round_number}`,
        round_type: r.round_type || "ASSESSMENT",
        scheduled_date: r.scheduled_date || null,
        start_time: r.start_time || null,
        end_time: r.end_time || null,
        venue_mode: r.venue_mode || "OFFLINE",
        venue_location: r.venue_location || null,
        meeting_link: r.meeting_link || null,
        instructions: r.instructions || null,
        status: r.status || "SCHEDULED",
      }))
      setRounds(mappedRounds)

      if (mappedRounds.length > 0) {
        setSelectedRoundId((prev) => {
          if (prev && mappedRounds.some((r) => r.id === prev)) {
            return prev
          }
          const matchedRound = initialRoundId
            ? mappedRounds.find((r) => r.id === initialRoundId)
            : null
          return matchedRound ? matchedRound.id : mappedRounds[0].id
        })
      } else {
        setSelectedRoundId(null)
        setRoster(null)
      }
    } catch (err) {
      console.error("Failed to load rounds:", err)
      setRounds([])
      setSelectedRoundId(null)
      setRoster(null)
    } finally {
      setLoadingRounds(false)
    }
  }

  useEffect(() => {
    fetchRounds()
  }, [selectedDriveId, initialRoundId])

  // 3. Fetch attendance roster when selected round changes
  const fetchRoster = async () => {
    if (!selectedDriveId || !selectedRoundId) {
      setRoster(null)
      return
    }

    setLoadingRoster(true)
    try {
      const data = await api.get<RoundRosterData>(
        `/drives/${selectedDriveId}/rounds/${selectedRoundId}/attendance`
      )
      setRoster(data)
      setSelectedApplicationIds(new Set())
    } catch (err) {
      console.error("Failed to fetch round attendance roster:", err)
      setRoster(null)
    } finally {
      setLoadingRoster(false)
    }
  }

  useEffect(() => {
    fetchRoster()
  }, [selectedDriveId, selectedRoundId])

  // Single candidate attendance update
  const handleSingleUpdate = async (
    candidate: RoundCandidateItem,
    newStatus: "PRESENT" | "ABSENT" | "EXCUSED" | "UNMARKED",
    notes?: string
  ) => {
    if (!selectedDriveId || !selectedRoundId) return

    setActionLoadingIds((prev) => new Set(prev).add(candidate.application_id))
    try {
      const updatedItem = await api.put<RoundCandidateItem>(
        `/drives/${selectedDriveId}/rounds/${selectedRoundId}/attendance/${candidate.application_id}`,
        {
          attendance_status: newStatus,
          attendance_notes: notes !== undefined ? notes : candidate.attendance_notes,
        }
      )

      // Update local roster
      setRoster((prev) => {
        if (!prev) return null
        const newCandidates = prev.candidates.map((c) =>
          c.application_id === candidate.application_id
            ? {
                ...c,
                attendance_status: updatedItem.attendance_status,
                checked_in_at: updatedItem.checked_in_at,
                marked_by_name: updatedItem.marked_by_name,
                attendance_notes: updatedItem.attendance_notes,
                result_status: updatedItem.result_status,
              }
            : c
        )

        // Recalculate tally
        const present = newCandidates.filter((c) => c.attendance_status === "PRESENT").length
        const absent = newCandidates.filter((c) => c.attendance_status === "ABSENT").length
        const excused = newCandidates.filter((c) => c.attendance_status === "EXCUSED").length
        const unmarked = newCandidates.filter((c) => c.attendance_status === "UNMARKED").length
        const total = newCandidates.length
        const turnout_percentage = total > 0 ? Number(((present / total) * 100).toFixed(1)) : 0

        return {
          ...prev,
          candidates: newCandidates,
          present_count: present,
          absent_count: absent,
          excused_count: excused,
          unmarked_count: unmarked,
          turnout_percentage,
        }
      })
    } catch (err) {
      console.error("Failed to update candidate attendance:", err)
      await fetchRoster()
    } finally {
      setActionLoadingIds((prev) => {
        const next = new Set(prev)
        next.delete(candidate.application_id)
        return next
      })
    }
  }

  // Bulk attendance update
  const handleBulkUpdate = async (newStatus: "PRESENT" | "ABSENT" | "EXCUSED") => {
    if (!selectedDriveId || !selectedRoundId || selectedApplicationIds.size === 0) return

    setBulkUpdating(true)
    const appIds = Array.from(selectedApplicationIds)
    try {
      await api.post(
        `/drives/${selectedDriveId}/rounds/${selectedRoundId}/attendance/bulk`,
        {
          application_ids: appIds,
          attendance_status: newStatus,
        }
      )
      await fetchRoster()
      setSelectedApplicationIds(new Set())
    } catch (err) {
      console.error("Failed to update bulk attendance:", err)
      await fetchRoster()
    } finally {
      setBulkUpdating(false)
    }
  }

  // Save notes from modal
  const handleSaveModalNote = async () => {
    if (!noteModalTarget) return
    setSavingNote(true)
    try {
      await handleSingleUpdate(noteModalTarget, noteStatusValue, noteInputValue)
      setNoteModalTarget(null)
    } finally {
      setSavingNote(false)
    }
  }

  // CSV Export
  const handleExportCSV = () => {
    if (!roster || !roster.candidates || roster.candidates.length === 0) return

    const headers = [
      "Roll Number",
      "Candidate Name",
      "Department",
      "Target Role",
      "Attendance Status",
      "Check-in Time",
      "Marked By",
      "Score",
      "Result Status",
      "Notes",
    ]

    const escapeCsv = (val: any) => {
      if (val === null || val === undefined) return '""'
      const str = String(val).replace(/"/g, '""')
      return `"${str}"`
    }

    const rows = roster.candidates.map((c) => [
      escapeCsv(c.roll_number),
      escapeCsv(c.student_name),
      escapeCsv(c.department_code),
      escapeCsv(c.job_position_title || "General"),
      escapeCsv(c.attendance_status),
      escapeCsv(c.checked_in_at ? new Date(c.checked_in_at).toLocaleString() : ""),
      escapeCsv(c.marked_by_name || ""),
      escapeCsv(c.score !== null && c.score !== undefined ? c.score : ""),
      escapeCsv(c.result_status),
      escapeCsv(c.attendance_notes || ""),
    ])

    const csvContent =
      "data:text/csv;charset=utf-8," +
      [headers.join(","), ...rows.map((r) => r.join(","))].join("\n")

    const encodedUri = encodeURI(csvContent)
    const link = document.createElement("a")
    const safeDriveTitle = selectedDrive?.company_name.replace(/[^a-zA-Z0-9]/g, "_") || "Drive"
    const safeRoundName = roster.round_name.replace(/[^a-zA-Z0-9]/g, "_")
    link.setAttribute("href", encodedUri)
    link.setAttribute("download", `${safeDriveTitle}_${safeRoundName}_Attendance.csv`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  }

  // Filter candidates
  const filteredCandidates = useMemo(() => {
    if (!roster || !roster.candidates) return []
    return roster.candidates.filter((c) => {
      const q = searchTerm.toLowerCase()
      const matchesSearch =
        !searchTerm ||
        c.student_name.toLowerCase().includes(q) ||
        c.roll_number.toLowerCase().includes(q) ||
        c.department_code.toLowerCase().includes(q) ||
        (c.job_position_title && c.job_position_title.toLowerCase().includes(q))

      const matchesStatus =
        filterStatus === "ALL" || c.attendance_status === filterStatus

      return matchesSearch && matchesStatus
    })
  }, [roster, searchTerm, filterStatus])

  // Select all visible
  const allVisibleSelected =
    filteredCandidates.length > 0 &&
    filteredCandidates.every((c) => selectedApplicationIds.has(c.application_id))

  const toggleSelectAll = () => {
    if (allVisibleSelected) {
      const next = new Set(selectedApplicationIds)
      filteredCandidates.forEach((c) => next.delete(c.application_id))
      setSelectedApplicationIds(next)
    } else {
      const next = new Set(selectedApplicationIds)
      filteredCandidates.forEach((c) => next.add(c.application_id))
      setSelectedApplicationIds(next)
    }
  }

  const toggleSelectCandidate = (appId: number) => {
    const next = new Set(selectedApplicationIds)
    if (next.has(appId)) {
      next.delete(appId)
    } else {
      next.add(appId)
    }
    setSelectedApplicationIds(next)
  }

  const selectedDrive = drives.find((d) => d.id === selectedDriveId)

  return (
    <div className="space-y-6">
      {/* Header & Context Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-[#141632]">
              Round Attendance Cockpit
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#ECFDF5] text-[#10B981] flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#10B981] animate-ping" />
              Live Sync
            </span>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Real-time candidate reporting, venue check-in verification, and round turnout tracking.
          </p>
        </div>

        {/* Toolbar & Selectors */}
        <div className="flex flex-wrap items-center gap-3">
          {/* Drive Selector */}
          <div className="flex items-center gap-2 px-3 py-1.5 bg-white border border-[#EEEDF5] rounded-xl text-xs shadow-2xs">
            <Building2 className="w-3.5 h-3.5 text-[#2E5BFF] shrink-0" />
            <select
              value={selectedDriveId || ""}
              onChange={(e) => setSelectedDriveId(Number(e.target.value))}
              disabled={loadingDrives || drives.length === 0}
              className="bg-transparent font-semibold text-[#141632] outline-none cursor-pointer max-w-[200px] truncate"
            >
              {drives.length === 0 ? (
                <option value="">No Drives Found</option>
              ) : (
                drives.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.company_name} — {d.title}
                  </option>
                ))
              )}
            </select>
          </div>

          {/* Manage Rounds Button */}
          <button
            onClick={() => setIsRoundsModalOpen(true)}
            disabled={!selectedDriveId}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer disabled:opacity-50"
            title="Configure and manage recruitment rounds for this drive"
          >
            <Layers className="w-3.5 h-3.5 text-[#2E5BFF]" />
            <span>Manage Rounds</span>
          </button>

          {/* Refresh Button */}
          <button
            onClick={fetchRoster}
            disabled={loadingRoster || !selectedRoundId}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer disabled:opacity-50"
            title="Reload attendance roster"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 text-[#6B6E8C] ${loadingRoster ? "animate-spin" : ""}`}
            />
            <span>Refresh</span>
          </button>

          {/* Export to CSV Button */}
          <button
            onClick={handleExportCSV}
            disabled={!roster || !roster.candidates || roster.candidates.length === 0}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#2E5BFF]/30 bg-[#EEF2FF] text-xs font-bold text-[#2E5BFF] hover:bg-[#2E5BFF] hover:text-white transition-all cursor-pointer disabled:opacity-50"
            title="Download full candidate attendance roster as CSV"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </button>
        </div>
      </div>

      {/* Main Viewport Branching */}
      {loadingDrives ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-16 text-center shadow-xs">
          <RefreshCw className="w-8 h-8 text-[#2E5BFF] animate-spin mx-auto mb-3" />
          <p className="text-xs font-semibold text-[#141632]">Loading recruitment drives...</p>
        </div>
      ) : drives.length === 0 ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-xl mx-auto space-y-4 shadow-sm my-8">
          <div className="w-14 h-14 rounded-2xl bg-[#EEF2FF] flex items-center justify-center mx-auto text-[#2E5BFF]">
            <Building2 className="w-7 h-7" />
          </div>
          <h3 className="text-lg font-bold text-[#141632]">No Placement Drives Found</h3>
          <p className="text-xs text-[#6B6E8C] leading-relaxed">
            There are currently no placement drives configured for this institution. Create a placement drive and schedule rounds to monitor real-time candidate attendance.
          </p>
          {onNavigate && (
            <button
              onClick={() => onNavigate("/drives")}
              className="px-4 py-2 bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold rounded-xl shadow-xs transition-colors cursor-pointer inline-flex items-center gap-1.5"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Go to Placement Drives</span>
            </button>
          )}
        </div>
      ) : loadingRounds ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-16 text-center shadow-xs">
          <RefreshCw className="w-8 h-8 text-[#2E5BFF] animate-spin mx-auto mb-3" />
          <p className="text-xs font-semibold text-[#141632]">Loading recruitment rounds...</p>
        </div>
      ) : rounds.length === 0 ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-xl mx-auto space-y-4 shadow-sm my-6">
          <div className="w-14 h-14 rounded-2xl bg-[#FFFBEB] flex items-center justify-center mx-auto text-[#D97706]">
            <Layers className="w-7 h-7" />
          </div>
          <h3 className="text-lg font-bold text-[#141632]">
            No Rounds Configured for {selectedDrive?.title || "this Drive"}
          </h3>
          <p className="text-xs text-[#6B6E8C] leading-relaxed">
            To record student attendance and monitor turnout, this drive needs at least one recruitment round (e.g., Pre-Placement Talk, Online Assessment, Technical Interview).
          </p>
          <div className="flex items-center justify-center gap-3 pt-2">
            <button
              onClick={() => setIsRoundsModalOpen(true)}
              className="px-4 py-2 bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold rounded-xl shadow-xs transition-colors cursor-pointer inline-flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Schedule Recruitment Round</span>
            </button>
            {onNavigate && (
              <button
                onClick={() => onNavigate("/drives")}
                className="px-4 py-2 bg-[#F7F6FB] hover:bg-[#EEEDF5] text-[#3A3D5C] text-xs font-semibold rounded-xl border border-[#EEEDF5] transition-colors cursor-pointer inline-flex items-center gap-1.5"
              >
                <span>View in Placement Drives</span>
              </button>
            )}
          </div>
        </div>
      ) : (
        <>
          {/* Round Selection Tabs */}
          <div className="bg-white border border-[#EEEDF5] p-2 rounded-2xl flex items-center gap-2 overflow-x-auto shadow-2xs">
            <span className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider px-2 shrink-0 flex items-center gap-1">
              <Layers className="w-3.5 h-3.5 text-[#2E5BFF]" /> Rounds:
            </span>
            {rounds.map((r) => {
              const isSelected = r.id === selectedRoundId
              return (
                <button
                  key={r.id}
                  onClick={() => setSelectedRoundId(r.id)}
                  className={`flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition-all cursor-pointer ${
                    isSelected
                      ? "bg-[#141632] text-white shadow-xs"
                      : "bg-[#F7F6FB] text-[#3A3D5C] hover:bg-[#EEEDF5]"
                  }`}
                >
                  <span>
                    Round {r.round_number}: {r.name}
                  </span>
                  <span
                    className={`text-[10px] px-1.5 py-0.5 rounded font-mono font-medium ${
                      isSelected
                        ? "bg-white/20 text-white"
                        : "bg-[#EEEDF5] text-[#6B6E8C]"
                    }`}
                  >
                    {r.round_type.replace(/_/g, " ")}
                  </span>
                </button>
              )
            })}
          </div>

      {/* Round Logistics Banner */}
      {roster && (
        <div className="bg-white border border-[#EEEDF5] p-4 rounded-2xl shadow-2xs space-y-3">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="text-sm font-bold text-[#141632]">
                Round {roster.round_number}: {roster.round_name}
              </span>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF] border border-[#2E5BFF]/20">
                {roster.round_type.replace(/_/g, " ")}
              </span>
              <span
                className={`text-[11px] font-semibold px-2 py-0.5 rounded-full flex items-center gap-1 ${
                  roster.venue_mode === "VIRTUAL"
                    ? "bg-[#EFF6FF] text-[#3B82F6] border border-[#BFDBFE]"
                    : roster.venue_mode === "HYBRID"
                    ? "bg-[#FAF5FF] text-[#8B5CF6] border border-[#E9D5FF]"
                    : "bg-[#F3F4F6] text-[#4B5563] border border-[#E5E7EB]"
                }`}
              >
                {roster.venue_mode === "VIRTUAL" ? (
                  <Video className="w-3 h-3 text-[#3B82F6]" />
                ) : (
                  <MapPin className="w-3 h-3 text-[#4B5563]" />
                )}
                {roster.venue_mode}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-[#3A3D5C]">
              <div className="flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-[#2E5BFF]" />
                <span className="font-semibold">
                  {roster.scheduled_date
                    ? new Date(roster.scheduled_date).toLocaleDateString(undefined, {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                      })
                    : "Date: To be scheduled"}
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-[#8B5CF6]" />
                <span className="font-semibold">
                  {roster.start_time && roster.end_time
                    ? `${roster.start_time} - ${roster.end_time}`
                    : roster.start_time
                    ? `Starts at ${roster.start_time}`
                    : "Time: TBA"}
                </span>
              </div>
            </div>
          </div>

          {/* Location or Meeting Link */}
          {(roster.venue_location || roster.meeting_link || roster.instructions) && (
            <div className="pt-2 border-t border-[#EEEDF5] flex flex-col md:flex-row items-start md:items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2 text-[#3A3D5C]">
                {roster.venue_location && (
                  <div className="flex items-center gap-1 font-medium bg-[#F7F6FB] px-2.5 py-1 rounded-lg">
                    <MapPin className="w-3.5 h-3.5 text-[#2E5BFF]" />
                    <span>Venue: {roster.venue_location}</span>
                  </div>
                )}
                {roster.meeting_link && (
                  <a
                    href={roster.meeting_link}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 font-semibold text-[#2E5BFF] hover:underline bg-[#EEF2FF] px-2.5 py-1 rounded-lg transition-colors"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    <span>Join Virtual Session</span>
                  </a>
                )}
              </div>
              {roster.instructions && (
                <div className="text-[#6B6E8C] italic text-[11px] max-w-xl truncate">
                  <span className="font-semibold not-italic text-[#3A3D5C]">Instructions:</span>{" "}
                  {roster.instructions}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* KPI Turnout Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {/* Total Candidates */}
        <div className="bg-white border border-[#EEEDF5] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#6B6E8C] uppercase tracking-wider flex items-center justify-between">
            <span>Total Enrolled</span>
            <Users className="w-3.5 h-3.5 text-[#6B6E8C]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">
            {roster ? roster.total_candidates : 0}
          </div>
          <div className="text-[11px] text-[#6B6E8C] mt-1">Round candidates</div>
        </div>

        {/* Turnout Percentage */}
        <div className="bg-[#EFF6FF] border border-[#BFDBFE] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#1E40AF] uppercase tracking-wider flex items-center justify-between">
            <span>Turnout Rate</span>
            <span className="text-xs font-bold">{roster ? roster.turnout_percentage : 0}%</span>
          </div>
          <div className="text-2xl font-bold text-[#1E40AF] mt-1">
            {roster ? `${roster.turnout_percentage}%` : "0%"}
          </div>
          {/* Mini Progress Bar */}
          <div className="w-full h-1.5 bg-[#DBEAFE] rounded-full mt-2 overflow-hidden">
            <div
              className="h-full bg-[#2E5BFF] rounded-full transition-all duration-500"
              style={{ width: `${roster ? roster.turnout_percentage : 0}%` }}
            />
          </div>
        </div>

        {/* Present Count */}
        <div className="bg-[#ECFDF5] border border-[#A7F3D0] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#065F46] uppercase tracking-wider flex items-center justify-between">
            <span>Present</span>
            <UserCheck className="w-3.5 h-3.5 text-[#10B981]" />
          </div>
          <div className="text-2xl font-bold text-[#065F46] mt-1">
            {roster ? roster.present_count : 0}
          </div>
          <div className="text-[11px] text-[#065F46]/80 mt-1">Checked in & verified</div>
        </div>

        {/* Absent Count */}
        <div className="bg-[#FEF2F2] border border-[#FECACA] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#991B1B] uppercase tracking-wider flex items-center justify-between">
            <span>Absent</span>
            <UserX className="w-3.5 h-3.5 text-[#EF4444]" />
          </div>
          <div className="text-2xl font-bold text-[#991B1B] mt-1">
            {roster ? roster.absent_count : 0}
          </div>
          <div className="text-[11px] text-[#991B1B]/80 mt-1">No-shows recorded</div>
        </div>

        {/* Excused Count */}
        <div className="bg-[#FFFBEB] border border-[#FDE68A] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#92400E] uppercase tracking-wider flex items-center justify-between">
            <span>Excused</span>
            <Clock className="w-3.5 h-3.5 text-[#F59E0B]" />
          </div>
          <div className="text-2xl font-bold text-[#92400E] mt-1">
            {roster ? roster.excused_count : 0}
          </div>
          <div className="text-[11px] text-[#92400E]/80 mt-1">Authorized absence</div>
        </div>

        {/* Unmarked Count */}
        <div className="bg-[#F7F6FB] border border-[#EEEDF5] p-3.5 rounded-2xl shadow-2xs">
          <div className="text-[11px] font-semibold text-[#6B6E8C] uppercase tracking-wider flex items-center justify-between">
            <span>Unmarked</span>
            <Users className="w-3.5 h-3.5 text-[#6B6E8C]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">
            {roster ? roster.unmarked_count : 0}
          </div>
          <div className="text-[11px] text-[#6B6E8C] mt-1">Awaiting check-in</div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white border border-[#EEEDF5] p-3 rounded-2xl flex flex-col md:flex-row items-center justify-between gap-3 shadow-2xs">
        <div className="w-full md:w-80 relative">
          <Search className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search candidate by name, roll, or role..."
            className="w-full h-9 pl-9 pr-8 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
          />
          {searchTerm && (
            <button
              onClick={() => setSearchTerm("")}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6B6E8C] hover:text-[#141632]"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="flex items-center gap-1.5 overflow-x-auto w-full md:w-auto">
          <span className="text-xs text-[#6B6E8C] font-semibold flex items-center gap-1 pl-1 shrink-0">
            <Filter className="w-3.5 h-3.5" />
            Filter:
          </span>
          {[
            { id: "ALL", label: "All" },
            { id: "PRESENT", label: "Present" },
            { id: "ABSENT", label: "Absent" },
            { id: "EXCUSED", label: "Excused" },
            { id: "UNMARKED", label: "Unmarked" },
          ].map((st) => {
            const count =
              st.id === "ALL"
                ? roster?.total_candidates || 0
                : st.id === "PRESENT"
                ? roster?.present_count || 0
                : st.id === "ABSENT"
                ? roster?.absent_count || 0
                : st.id === "EXCUSED"
                ? roster?.excused_count || 0
                : roster?.unmarked_count || 0

            return (
              <button
                key={st.id}
                onClick={() => setFilterStatus(st.id)}
                className={`px-3 py-1 rounded-full text-xs font-bold whitespace-nowrap transition-colors cursor-pointer flex items-center gap-1.5 ${
                  filterStatus === st.id
                    ? "bg-[#141632] text-white shadow-2xs"
                    : "bg-[#F7F6FB] text-[#6B6E8C] hover:bg-[#EEEDF5]"
                }`}
              >
                <span>{st.label}</span>
                <span
                  className={`text-[10px] px-1.5 py-0.2 rounded font-mono ${
                    filterStatus === st.id ? "bg-white/20 text-white" : "bg-[#EEEDF5] text-[#3A3D5C]"
                  }`}
                >
                  {count}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Floating Bulk Action Bar */}
      {selectedApplicationIds.size > 0 && (
        <div className="bg-[#141632] text-white p-3 rounded-2xl flex flex-wrap items-center justify-between gap-3 shadow-lg animate-in fade-in slide-in-from-top-2 duration-200">
          <div className="flex items-center gap-2 pl-2">
            <CheckSquare className="w-4 h-4 text-[#10B981]" />
            <span className="text-xs font-bold">
              {selectedApplicationIds.size} candidate{selectedApplicationIds.size > 1 ? "s" : ""} selected
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => handleBulkUpdate("PRESENT")}
              disabled={bulkUpdating}
              className="px-3 py-1.5 rounded-xl font-bold text-xs bg-[#10B981] hover:bg-[#059669] text-white transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <UserCheck className="w-3.5 h-3.5" />
              <span>Mark Present</span>
            </button>
            <button
              onClick={() => handleBulkUpdate("ABSENT")}
              disabled={bulkUpdating}
              className="px-3 py-1.5 rounded-xl font-bold text-xs bg-[#EF4444] hover:bg-[#DC2626] text-white transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <UserX className="w-3.5 h-3.5" />
              <span>Mark Absent</span>
            </button>
            <button
              onClick={() => handleBulkUpdate("EXCUSED")}
              disabled={bulkUpdating}
              className="px-3 py-1.5 rounded-xl font-bold text-xs bg-[#F59E0B] hover:bg-[#D97706] text-white transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <Clock className="w-3.5 h-3.5" />
              <span>Mark Excused</span>
            </button>
            <button
              onClick={() => setSelectedApplicationIds(new Set())}
              disabled={bulkUpdating}
              className="px-3 py-1.5 rounded-xl text-xs font-semibold text-[#B7B9CC] hover:text-white transition-colors cursor-pointer"
            >
              Deselect All
            </button>
          </div>
        </div>
      )}

      {/* Candidates Live Table */}
      <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-2xs">
        {loadingRoster ? (
          <div className="p-16 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
            <RefreshCw className="w-6 h-6 text-[#2E5BFF] animate-spin" />
            <span className="font-semibold text-[#141632]">Loading candidate attendance roster...</span>
          </div>
        ) : !selectedRoundId ? (
          <div className="p-16 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
            <Layers className="w-8 h-8 text-[#B7B9CC]" />
            <span className="font-bold text-[#141632] text-sm">No Round Selected</span>
            <span>Please select a round from above to inspect or mark attendance.</span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                <tr>
                  <th className="px-4 py-3.5 w-10">
                    <button
                      onClick={toggleSelectAll}
                      className="cursor-pointer text-[#6B6E8C] hover:text-[#141632]"
                      title={allVisibleSelected ? "Deselect all" : "Select all visible"}
                    >
                      {allVisibleSelected ? (
                        <CheckSquare className="w-4 h-4 text-[#2E5BFF]" />
                      ) : (
                        <Square className="w-4 h-4" />
                      )}
                    </button>
                  </th>
                  <th className="px-4 py-3.5">Candidate</th>
                  <th className="px-4 py-3.5">Department & Role</th>
                  <th className="px-4 py-3.5">Result Status</th>
                  <th className="px-4 py-3.5">Attendance Status</th>
                  <th className="px-4 py-3.5">Check-in Details</th>
                  <th className="px-5 py-3.5 text-right">Attendance Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {filteredCandidates.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-16 text-xs text-[#6B6E8C]">
                      <div className="flex flex-col items-center justify-center gap-2">
                        <Users className="w-7 h-7 text-[#B7B9CC]" />
                        <span className="font-bold text-[#141632]">No Candidates Found</span>
                        <span className="max-w-md">
                          {searchTerm || filterStatus !== "ALL"
                            ? "No candidates match your current search or filter criteria."
                            : roster && roster.round_number > 1
                            ? `No candidates have qualified and checked into Round ${roster.round_number} yet. Candidates advance automatically when marked PASSED (shortlisted) and PRESENT in Round ${roster.round_number - 1}.`
                            : "No candidates are enrolled in this round yet."}
                        </span>
                      </div>
                    </td>
                  </tr>
                ) : (
                  filteredCandidates.map((c) => {
                    const isSelected = selectedApplicationIds.has(c.application_id)
                    const isMutating = actionLoadingIds.has(c.application_id)
                    const hasNextRound = Boolean(roster && rounds.some((r) => r.round_number === roster.round_number + 1))

                    return (
                      <tr
                        key={c.result_id}
                        className={`hover:bg-[#F7F6FB]/70 transition-colors ${
                          isSelected ? "bg-[#EEF2FF]/40" : ""
                        }`}
                      >
                        {/* Checkbox */}
                        <td className="px-4 py-3.5">
                          <button
                            onClick={() => toggleSelectCandidate(c.application_id)}
                            className="cursor-pointer text-[#6B6E8C] hover:text-[#141632]"
                          >
                            {isSelected ? (
                              <CheckSquare className="w-4 h-4 text-[#2E5BFF]" />
                            ) : (
                              <Square className="w-4 h-4" />
                            )}
                          </button>
                        </td>

                        {/* Candidate Name & Roll */}
                        <td className="px-4 py-3.5">
                          <div className="font-bold text-[#141632]">{c.student_name}</div>
                          <div className="font-mono text-[11px] text-[#6B6E8C] mt-0.5">
                            {c.roll_number}
                          </div>
                        </td>

                        {/* Department & Role */}
                        <td className="px-4 py-3.5">
                          <div className="font-semibold text-[#3A3D5C]">{c.department_code}</div>
                          <div className="text-[11px] text-[#6B6E8C] truncate max-w-[160px]">
                            {c.job_position_title || "General Application"}
                          </div>
                        </td>

                        {/* Result Status & Score */}
                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-1.5">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                c.result_status === "PASSED" || c.result_status === "QUALIFIED"
                                  ? "bg-[#ECFDF5] text-[#065F46]"
                                  : c.result_status === "FAILED" || c.result_status === "ELIMINATED"
                                  ? "bg-[#FEF2F2] text-[#991B1B]"
                                  : "bg-[#F7F6FB] text-[#6B6E8C]"
                              }`}
                            >
                              {c.result_status}
                            </span>
                            {c.score !== null && c.score !== undefined && (
                              <span className="font-mono font-bold text-xs text-[#141632]">
                                {c.score} pts
                              </span>
                            )}
                          </div>
                          {/* Progression Status Indicator */}
                          <div className="mt-1">
                            {c.result_status === "PASSED" || c.result_status === "QUALIFIED" ? (
                              c.attendance_status === "PRESENT" ? (
                                <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#059669]">
                                  <CheckCircle2 className="w-3 h-3 text-[#10B981]" />
                                  {hasNextRound
                                    ? `Advanced to Round ${(roster?.round_number || 1) + 1}`
                                    : "Final Round Qualified"}
                                </span>
                              ) : c.attendance_status === "ABSENT" ? (
                                <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#DC2626]">
                                  <UserX className="w-3 h-3 text-[#EF4444]" />
                                  Absent (Not Advanced)
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#D97706]">
                                  <Clock className="w-3 h-3 text-[#F59E0B]" />
                                  Check-in to Advance
                                </span>
                              )
                            ) : c.result_status === "FAILED" || c.result_status === "ELIMINATED" ? (
                              <span className="text-[10px] font-medium text-[#991B1B]">
                                Eliminated
                              </span>
                            ) : (
                              <span className="text-[10px] font-medium text-[#8F92A1]">
                                Under Evaluation
                              </span>
                            )}
                          </div>
                        </td>

                        {/* Attendance Status Badge */}
                        <td className="px-4 py-3.5">
                          <span
                            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold ${
                              c.attendance_status === "PRESENT"
                                ? "bg-[#ECFDF5] text-[#065F46] border border-[#A7F3D0]"
                                : c.attendance_status === "ABSENT"
                                ? "bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA]"
                                : c.attendance_status === "EXCUSED"
                                ? "bg-[#FFFBEB] text-[#92400E] border border-[#FDE68A]"
                                : "bg-[#F7F6FB] text-[#6B6E8C] border border-[#EEEDF5]"
                            }`}
                          >
                            {c.attendance_status === "PRESENT" ? (
                              <UserCheck className="w-3.5 h-3.5 text-[#10B981]" />
                            ) : c.attendance_status === "ABSENT" ? (
                              <UserX className="w-3.5 h-3.5 text-[#EF4444]" />
                            ) : c.attendance_status === "EXCUSED" ? (
                              <Clock className="w-3.5 h-3.5 text-[#F59E0B]" />
                            ) : (
                              <span className="w-2 h-2 rounded-full bg-[#B7B9CC]" />
                            )}
                            <span>{c.attendance_status}</span>
                          </span>
                        </td>

                        {/* Check-in Details & Notes */}
                        <td className="px-4 py-3.5">
                          {c.checked_in_at ? (
                            <div className="text-[11px] text-[#3A3D5C]">
                              <div className="flex items-center gap-1 font-semibold text-[#10B981]">
                                <Clock className="w-3 h-3" />
                                {new Date(c.checked_in_at).toLocaleTimeString([], {
                                  hour: "2-digit",
                                  minute: "2-digit",
                                })}
                              </div>
                              {c.marked_by_name && (
                                <div className="text-[10px] text-[#6B6E8C] mt-0.5">
                                  by {c.marked_by_name}
                                </div>
                              )}
                            </div>
                          ) : (
                            <span className="text-[11px] text-[#B7B9CC] italic">Not checked in</span>
                          )}
                          {c.attendance_notes && (
                            <div className="mt-1 text-[10px] text-[#D97706] bg-[#FFFBEB] px-1.5 py-0.5 rounded border border-[#FDE68A] max-w-[140px] truncate">
                              Note: {c.attendance_notes}
                            </div>
                          )}
                        </td>

                        {/* Single-Click Actions */}
                        <td className="px-5 py-3.5 text-right">
                          <div className="inline-flex items-center gap-1">
                            {/* Mark Present */}
                            <button
                              onClick={() => handleSingleUpdate(c, "PRESENT")}
                              disabled={isMutating}
                              title="Mark Present"
                              className={`p-1.5 rounded-lg font-bold text-xs transition-colors cursor-pointer ${
                                c.attendance_status === "PRESENT"
                                  ? "bg-[#10B981] text-white"
                                  : "bg-[#ECFDF5] hover:bg-[#10B981] text-[#065F46] hover:text-white"
                              }`}
                            >
                              <CheckCircle2 className="w-4 h-4" />
                            </button>

                            {/* Mark Absent */}
                            <button
                              onClick={() => handleSingleUpdate(c, "ABSENT")}
                              disabled={isMutating}
                              title="Mark Absent"
                              className={`p-1.5 rounded-lg font-bold text-xs transition-colors cursor-pointer ${
                                c.attendance_status === "ABSENT"
                                  ? "bg-[#EF4444] text-white"
                                  : "bg-[#FEF2F2] hover:bg-[#EF4444] text-[#991B1B] hover:text-white"
                              }`}
                            >
                              <UserX className="w-4 h-4" />
                            </button>

                            {/* Notes / Excuse Button */}
                            <button
                              onClick={() => {
                                setNoteModalTarget(c)
                                setNoteInputValue(c.attendance_notes || "")
                                setNoteStatusValue(c.attendance_status)
                              }}
                              disabled={isMutating}
                              title="Add Note or Excuse Reason"
                              className="p-1.5 rounded-lg font-bold text-xs bg-[#F7F6FB] hover:bg-[#FFFBEB] text-[#6B6E8C] hover:text-[#D97706] transition-colors cursor-pointer border border-[#EEEDF5]"
                            >
                              <MessageSquare className="w-4 h-4" />
                            </button>

                            {/* Reset to UNMARKED */}
                            {c.attendance_status !== "UNMARKED" && (
                              <button
                                onClick={() => handleSingleUpdate(c, "UNMARKED", "")}
                                disabled={isMutating}
                                title="Reset to Unmarked"
                                className="p-1.5 rounded-lg text-xs bg-[#F7F6FB] hover:bg-[#EEEDF5] text-[#6B6E8C] hover:text-[#141632] transition-colors cursor-pointer"
                              >
                                <RotateCcw className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      </>
      )}

      {/* Rounds Manager Modal */}
      {isRoundsModalOpen && selectedDriveId && selectedDrive && (
        <RoundsManagerModal
          isOpen={isRoundsModalOpen}
          onClose={() => setIsRoundsModalOpen(false)}
          driveId={selectedDriveId}
          driveTitle={selectedDrive.title}
          companyName={selectedDrive.company_name}
          onRoundsUpdated={fetchRounds}
        />
      )}

      {/* Attendance Notes & Excuse Modal */}
      {noteModalTarget && (
        <div className="fixed inset-0 z-50 bg-[#141632]/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl space-y-4 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div>
                <h3 className="font-bold text-sm text-[#141632]">
                  Attendance Note & Verification
                </h3>
                <p className="text-xs text-[#6B6E8C] mt-0.5">
                  {noteModalTarget.student_name} ({noteModalTarget.roll_number})
                </p>
              </div>
              <button
                onClick={() => setNoteModalTarget(null)}
                className="text-[#6B6E8C] hover:text-[#141632] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="text-xs font-semibold text-[#3A3D5C] block mb-1.5">
                  Set Attendance Status
                </label>
                <div className="grid grid-cols-4 gap-2">
                  {(["PRESENT", "ABSENT", "EXCUSED", "UNMARKED"] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setNoteStatusValue(st)}
                      className={`py-1.5 rounded-xl text-xs font-bold transition-colors cursor-pointer ${
                        noteStatusValue === st
                          ? "bg-[#141632] text-white shadow-xs"
                          : "bg-[#F7F6FB] text-[#6B6E8C] hover:bg-[#EEEDF5]"
                      }`}
                    >
                      {st === "PRESENT"
                        ? "Present"
                        : st === "ABSENT"
                        ? "Absent"
                        : st === "EXCUSED"
                        ? "Excused"
                        : "Unmark"}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-[#3A3D5C] block mb-1.5">
                  Remarks / Justification
                </label>
                <textarea
                  rows={3}
                  value={noteInputValue}
                  onChange={(e) => setNoteInputValue(e.target.value)}
                  placeholder="e.g., Medical certificate submitted, Dean permission granted, arrived late..."
                  className="w-full p-2.5 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#EEEDF5]">
              <button
                onClick={() => setNoteModalTarget(null)}
                disabled={savingNote}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-[#6B6E8C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveModalNote}
                disabled={savingNote}
                className="px-4 py-2 rounded-xl text-xs font-bold bg-[#2E5BFF] hover:bg-[#2348E6] text-white transition-colors cursor-pointer flex items-center gap-1.5 shadow-xs"
              >
                {savingNote ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <FileText className="w-3.5 h-3.5" />
                )}
                <span>Save Note</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
