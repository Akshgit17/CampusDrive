import React, { useEffect, useState } from "react"
import {
  X,
  Plus,
  Calendar,
  Clock,
  MapPin,
  Video,
  CheckCircle,
  AlertCircle,
  Edit2,
  Check,
  FileSpreadsheet,
  Download,
} from "lucide-react"
import { api } from "../../lib/api"

export interface RecruitmentRoundData {
  id: number
  drive_id: number
  round_number: number
  name: string
  round_type: string
  description?: string | null
  cutoff_score?: number | null
  is_completed: boolean
  scheduled_date?: string | null
  start_time?: string | null
  end_time?: string | null
  venue_mode?: string
  venue_location?: string | null
  meeting_link?: string | null
  instructions?: string | null
  status?: string
  total_candidates?: number
  passed_count?: number
  failed_count?: number
  pending_count?: number
  absent_count?: number
}

interface RoundsManagerModalProps {
  isOpen: boolean
  onClose: () => void
  driveId: number
  driveTitle: string
  companyName: string
  onRoundsUpdated?: () => void
}

const ROUND_TYPES = [
  { value: "ONLINE_TEST", label: "Online Assessment / Coding Test" },
  { value: "TECHNICAL_INTERVIEW", label: "Technical Interview" },
  { value: "HR_INTERVIEW", label: "HR / Behavioral Interview" },
  { value: "GROUP_DISCUSSION", label: "Group Discussion (GD)" },
  { value: "FINAL_INTERVIEW", label: "Final / Leadership Interview" },
  { value: "PRE_PLACEMENT_TALK", label: "Pre-Placement Talk (PPT)" },
  { value: "RESUME_SCREENING", label: "Resume Screening" },
]

export const RoundsManagerModal: React.FC<RoundsManagerModalProps> = ({
  isOpen,
  onClose,
  driveId,
  driveTitle,
  companyName,
  onRoundsUpdated,
}) => {
  const [rounds, setRounds] = useState<RecruitmentRoundData[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [saving, setSaving] = useState<boolean>(false)
  const [completingRoundId, setCompletingRoundId] = useState<number | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  // Form Mode: "LIST", "NEW", "EDIT"
  const [viewMode, setViewMode] = useState<"LIST" | "FORM">("LIST")
  const [editingRoundId, setEditingRoundId] = useState<number | null>(null)

  // Form Fields
  const [roundNumber, setRoundNumber] = useState<number>(1)
  const [name, setName] = useState<string>("")
  const [roundType, setRoundType] = useState<string>("ONLINE_TEST")
  const [description, setDescription] = useState<string>("")
  const [cutoffScore, setCutoffScore] = useState<string>("")
  const [scheduledDate, setScheduledDate] = useState<string>("")
  const [startTime, setStartTime] = useState<string>("10:00 AM")
  const [endTime, setEndTime] = useState<string>("12:00 PM")
  const [venueMode, setVenueMode] = useState<string>("OFFLINE")
  const [venueLocation, setVenueLocation] = useState<string>("")
  const [meetingLink, setMeetingLink] = useState<string>("")
  const [instructions, setInstructions] = useState<string>("")

  // Round Result Sheet Upload state
  const [isUploadModalOpen, setIsUploadModalOpen] = useState<boolean>(false)
  const [uploadTargetRound, setUploadTargetRound] = useState<RecruitmentRoundData | null>(null)
  const [sheetFile, setSheetFile] = useState<File | null>(null)
  const [markUnlistedFailed, setMarkUnlistedFailed] = useState<boolean>(true)
  const [uploadingSheet, setUploadingSheet] = useState<boolean>(false)

  const handleOpenUploadModal = (round: RecruitmentRoundData) => {
    setUploadTargetRound(round)
    setSheetFile(null)
    setMarkUnlistedFailed(true)
    setIsUploadModalOpen(true)
  }

  const handleUploadRoundResults = async () => {
    if (!uploadTargetRound || !sheetFile) return
    setUploadingSheet(true)
    try {
      const formData = new FormData()
      formData.append("file", sheetFile)

      const url = `/drives/${driveId}/upload-round-results-sheet?round_id=${uploadTargetRound.id}${
        markUnlistedFailed ? "&unlisted_action=MARK_FAILED" : ""
      }`
      const resp = await api.post<any>(url, formData)
      const summary = resp?.data?.summary
      let msg = resp?.message || "Round results uploaded and synchronized successfully!"
      if (summary) {
        msg += `\n- Passed/Updated: ${summary.valid_count || 0}\n- Eliminated: ${summary.unlisted_failed_count || summary.error_count || 0}`
      }
      alert(msg)
      setIsUploadModalOpen(false)
      setSheetFile(null)
      fetchRounds()
      if (onRoundsUpdated) onRoundsUpdated()
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.response?.data?.message || err.message
      alert(`Upload failed: ${detail}`)
    } finally {
      setUploadingSheet(false)
    }
  }

  const handleDownloadSampleSheet = () => {
    const csvContent = "Roll Number,Status,Score\nEN23CS301,PASSED,85.5\nEN23CS117,FAILED,42.0\n"
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `round_${uploadTargetRound?.round_number || 1}_results_template.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  const fetchRounds = async () => {
    setLoading(true)
    setErrorMessage(null)
    try {
      const resp = await api.get<any>(`/drives/${driveId}/rounds`)
      const list: RecruitmentRoundData[] = Array.isArray(resp) ? resp : resp?.data || []
      setRounds(list)
    } catch (err: any) {
      console.error("Failed to load rounds:", err)
      setErrorMessage(err.message || "Failed to load recruitment rounds.")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isOpen && driveId) {
      fetchRounds()
      setViewMode("LIST")
      setErrorMessage(null)
      setSuccessMessage(null)
    }
  }, [isOpen, driveId])

  const handleOpenAddForm = () => {
    setEditingRoundId(null)
    const nextNumber = rounds.length > 0 ? Math.max(...rounds.map((r) => r.round_number)) + 1 : 1
    setRoundNumber(nextNumber)
    setName(`Round ${nextNumber}: Assessment`)
    setRoundType(nextNumber === 1 ? "ONLINE_TEST" : "TECHNICAL_INTERVIEW")
    setDescription("")
    setCutoffScore("")
    setScheduledDate("")
    setStartTime("10:00 AM")
    setEndTime("12:00 PM")
    setVenueMode("OFFLINE")
    setVenueLocation("")
    setMeetingLink("")
    setInstructions("")
    setErrorMessage(null)
    setViewMode("FORM")
  }

  const handleOpenEditForm = (round: RecruitmentRoundData) => {
    setEditingRoundId(round.id)
    setRoundNumber(round.round_number)
    setName(round.name)
    setRoundType(round.round_type)
    setDescription(round.description || "")
    setCutoffScore(round.cutoff_score !== null && round.cutoff_score !== undefined ? String(round.cutoff_score) : "")
    setScheduledDate(round.scheduled_date || "")
    setStartTime(round.start_time || "10:00 AM")
    setEndTime(round.end_time || "12:00 PM")
    setVenueMode(round.venue_mode || "OFFLINE")
    setVenueLocation(round.venue_location || "")
    setMeetingLink(round.meeting_link || "")
    setInstructions(round.instructions || "")
    setErrorMessage(null)
    setViewMode("FORM")
  }

  const handleSaveRound = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) {
      setErrorMessage("Please enter a round name.")
      return
    }

    setSaving(true)
    setErrorMessage(null)
    setSuccessMessage(null)

    const payload: any = {
      name: name.trim(),
      description: description.trim() || null,
      cutoff_score: cutoffScore ? parseFloat(cutoffScore) : null,
      scheduled_date: scheduledDate || null,
      start_time: startTime.trim() || null,
      end_time: endTime.trim() || null,
      venue_mode: venueMode,
      venue_location: venueLocation.trim() || null,
      meeting_link: meetingLink.trim() || null,
      instructions: instructions.trim() || null,
    }

    try {
      if (editingRoundId) {
        // Update existing round
        await api.put(`/drives/${driveId}/rounds/${editingRoundId}`, payload)
        setSuccessMessage(`Round ${roundNumber} updated successfully.`)
      } else {
        // Create new round
        payload.round_number = roundNumber
        payload.round_type = roundType
        payload.status = "SCHEDULED"
        await api.post(`/drives/${driveId}/rounds`, payload)
        setSuccessMessage(`Round ${roundNumber} (${name}) created and scheduled.`)
      }

      await fetchRounds()
      setViewMode("LIST")
      if (onRoundsUpdated) onRoundsUpdated()
    } catch (err: any) {
      console.error("Failed to save round:", err)
      setErrorMessage(err.message || "Failed to save recruitment round.")
    } finally {
      setSaving(false)
    }
  }

  const handleCompleteRound = async (roundId: number, roundNum: number) => {
    if (!window.confirm(`Are you sure you want to mark Round ${roundNum} as COMPLETED?\n\nThis will automatically progress all qualifying candidates with passing scores to the next round.`)) {
      return
    }

    setCompletingRoundId(roundId)
    setErrorMessage(null)
    try {
      await api.post(`/rounds/${roundId}/complete`, {})
      setSuccessMessage(`Round ${roundNum} marked completed. Qualifying candidates advanced.`)
      await fetchRounds()
      if (onRoundsUpdated) onRoundsUpdated()
    } catch (err: any) {
      console.error("Failed to complete round:", err)
      setErrorMessage(err.message || "Failed to complete round.")
    } finally {
      setCompletingRoundId(null)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs overflow-y-auto">
      <div className="relative w-full max-w-3xl bg-white border border-[#EEEDF5] rounded-3xl shadow-xl overflow-hidden my-8">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-[#EEEDF5] flex items-center justify-between bg-white">
          <div>
            <div className="flex items-center gap-2">
              <Calendar className="w-5 h-5 text-[#2E5BFF]" />
              <h2 className="text-base font-bold text-[#141632]">Manage Recruitment Rounds & Schedule</h2>
            </div>
            <div className="text-xs text-[#6B6E8C] mt-0.5">
              {companyName} — {driveTitle}
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Alerts */}
        {errorMessage && (
          <div className="mx-6 mt-4 p-3 bg-[#FEF2F2] border border-[#FCA5A5] rounded-2xl flex items-center gap-2 text-xs text-[#DC2626]">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}
        {successMessage && (
          <div className="mx-6 mt-4 p-3 bg-[#ECFDF5] border border-[#6EE7B7] rounded-2xl flex items-center gap-2 text-xs text-[#059669]">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>{successMessage}</span>
          </div>
        )}

        {/* Modal Body */}
        <div className="p-6 max-h-[75vh] overflow-y-auto">
          {viewMode === "LIST" ? (
            <div className="space-y-4">
              {/* Action Toolbar */}
              <div className="flex items-center justify-between gap-3 flex-wrap">
                <span className="text-xs font-bold text-[#141632]">
                  Configured Rounds ({rounds.length})
                </span>
                <button
                  onClick={handleOpenAddForm}
                  className="px-3 py-1.5 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Schedule New Round</span>
                </button>
              </div>

              {/* Rounds List */}
              {loading ? (
                <div className="py-12 text-center text-xs text-[#6B6E8C]">Loading recruitment rounds...</div>
              ) : rounds.length === 0 ? (
                <div className="py-12 text-center border-2 border-dashed border-[#EEEDF5] rounded-2xl space-y-2 p-6">
                  <Calendar className="w-8 h-8 text-[#EEEDF5] mx-auto" />
                  <div className="text-xs font-bold text-[#141632]">No rounds scheduled yet</div>
                  <p className="text-xs text-[#6B6E8C] max-w-sm mx-auto">
                    Define the rounds for this company's hiring process (e.g. Online Test, Technical Interview, HR Interview).
                  </p>
                  <button
                    onClick={handleOpenAddForm}
                    className="mt-2 px-3 py-1.5 rounded-xl bg-[#2E5BFF] text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer shadow-2xs"
                  >
                    <Plus className="w-3.5 h-3.5" /> Schedule Round 1
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {rounds.map((round) => (
                    <div
                      key={round.id}
                      className="p-4 bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl space-y-3 hover:border-[#2E5BFF]/30 transition-all"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <span className="w-7 h-7 rounded-xl bg-[#2E5BFF] text-white font-bold text-xs flex items-center justify-center shrink-0">
                            {round.round_number}
                          </span>
                          <div>
                            <div className="flex items-center gap-2">
                              <h3 className="text-xs font-bold text-[#141632]">{round.name}</h3>
                              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-white border border-[#EEEDF5] text-[#6B6E8C]">
                                {round.round_type}
                              </span>
                              {round.is_completed ? (
                                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#ECFDF5] text-[#10B981] border border-[#A7F3D0]">
                                  COMPLETED
                                </span>
                              ) : (
                                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF] border border-[#BFDBFE]">
                                  {round.status || "SCHEDULED"}
                                </span>
                              )}
                            </div>
                            {round.description && (
                              <p className="text-[11px] text-[#6B6E8C] mt-0.5">{round.description}</p>
                            )}
                          </div>
                        </div>

                        {/* Edit & Complete Actions */}
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={() => handleOpenUploadModal(round)}
                            className="px-2.5 py-1 rounded-lg bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#2E5BFF] text-[11px] font-semibold transition-colors cursor-pointer flex items-center gap-1 border border-[#C7D2FE]"
                            title="Upload result spreadsheet (pass/fail, scores) for this round"
                          >
                            <FileSpreadsheet className="w-3.5 h-3.5" />
                            <span>Upload Results</span>
                          </button>
                          <button
                            onClick={() => handleOpenEditForm(round)}
                            className="p-1.5 rounded-lg bg-white border border-[#EEEDF5] text-[#3A3D5C] hover:text-[#2E5BFF] hover:border-[#2E5BFF] transition-colors cursor-pointer text-xs"
                            title="Edit schedule and logistics"
                          >
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          {!round.is_completed && (
                            <button
                              onClick={() => handleCompleteRound(round.id, round.round_number)}
                              disabled={completingRoundId === round.id}
                              className="px-2.5 py-1 rounded-lg bg-[#10B981] hover:bg-[#059669] text-white text-[11px] font-semibold transition-colors cursor-pointer flex items-center gap-1 shadow-2xs"
                              title="Mark round as completed and progress qualifying candidates"
                            >
                              <Check className="w-3 h-3" />
                              <span>Complete Round</span>
                            </button>
                          )}
                        </div>
                      </div>

                      {/* Scheduling & Venue Badges */}
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] pt-1 border-t border-[#EEEDF5]">
                        <div className="flex items-center gap-1.5 text-[#3A3D5C]">
                          <Calendar className="w-3.5 h-3.5 text-[#2E5BFF]" />
                          <span>{round.scheduled_date || "Date: Not set"}</span>
                        </div>
                        <div className="flex items-center gap-1.5 text-[#3A3D5C]">
                          <Clock className="w-3.5 h-3.5 text-[#8B5CF6]" />
                          <span>{round.start_time ? `${round.start_time} - ${round.end_time || ""}` : "Time: TBA"}</span>
                        </div>
                        <div className="flex items-center gap-1.5 text-[#3A3D5C]">
                          {round.venue_mode === "VIRTUAL" ? (
                            <Video className="w-3.5 h-3.5 text-[#06B6D4]" />
                          ) : (
                            <MapPin className="w-3.5 h-3.5 text-[#10B981]" />
                          )}
                          <span className="truncate">
                            {round.venue_mode} {round.venue_location ? `• ${round.venue_location}` : ""}
                          </span>
                        </div>
                      </div>

                      {/* Candidates Breakdown */}
                      <div className="flex items-center gap-3 text-[10px] text-[#6B6E8C] pt-1">
                        <span className="font-semibold text-[#141632]">
                          Candidates: {round.total_candidates || 0} Total
                        </span>
                        <span className="text-[#10B981] font-bold">Passed: {round.passed_count || 0}</span>
                        <span className="text-[#EF4444] font-bold">Failed: {round.failed_count || 0}</span>
                        <span className="text-[#F59E0B] font-bold">Pending: {round.pending_count || 0}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            /* Round Create/Edit Form */
            <form onSubmit={handleSaveRound} className="space-y-4">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <span className="text-xs font-bold text-[#141632]">
                  {editingRoundId ? `Edit Round ${roundNumber}` : `Schedule New Round (${roundNumber})`}
                </span>
                <button
                  type="button"
                  onClick={() => setViewMode("LIST")}
                  className="text-xs text-[#6B6E8C] hover:text-[#141632] font-semibold cursor-pointer"
                >
                  ← Back to List
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                {/* Round Number */}
                <div>
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Round Number *
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={roundNumber}
                    disabled={!!editingRoundId}
                    onChange={(e) => setRoundNumber(Number(e.target.value))}
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    required
                  />
                </div>

                {/* Round Type */}
                <div>
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Round Stage Type *
                  </label>
                  <select
                    value={roundType}
                    disabled={!!editingRoundId}
                    onChange={(e) => setRoundType(e.target.value)}
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] cursor-pointer"
                  >
                    {ROUND_TYPES.map((rt) => (
                      <option key={rt.value} value={rt.value}>
                        {rt.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Round Name */}
                <div className="md:col-span-2">
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Round Name / Title *
                  </label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Technical Assessment 1 (DSA & Coding)"
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    required
                  />
                </div>

                {/* Scheduled Date */}
                <div>
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Scheduled Date
                  </label>
                  <input
                    type="date"
                    value={scheduledDate}
                    onChange={(e) => setScheduledDate(e.target.value)}
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>

                {/* Timing (Start - End) */}
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                      Start Time
                    </label>
                    <input
                      type="text"
                      value={startTime}
                      onChange={(e) => setStartTime(e.target.value)}
                      placeholder="e.g. 10:00 AM"
                      className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                      End Time
                    </label>
                    <input
                      type="text"
                      value={endTime}
                      onChange={(e) => setEndTime(e.target.value)}
                      placeholder="e.g. 12:00 PM"
                      className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                  </div>
                </div>

                {/* Venue Mode */}
                <div>
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Venue / Assessment Mode
                  </label>
                  <select
                    value={venueMode}
                    onChange={(e) => setVenueMode(e.target.value)}
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] cursor-pointer"
                  >
                    <option value="OFFLINE">Offline (On Campus)</option>
                    <option value="VIRTUAL">Virtual (Online Link / Platform)</option>
                    <option value="HYBRID">Hybrid (Both Offline & Virtual)</option>
                  </select>
                </div>

                {/* Venue Location / Room */}
                <div>
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Venue Room / Campus Location
                  </label>
                  <input
                    type="text"
                    value={venueLocation}
                    onChange={(e) => setVenueLocation(e.target.value)}
                    placeholder="e.g. Auditorium Hall B / CS Lab 3"
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>

                {/* Meeting Link (if Virtual or Hybrid) */}
                <div className="md:col-span-2">
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Virtual Test Link / Meeting URL (Optional)
                  </label>
                  <input
                    type="url"
                    value={meetingLink}
                    onChange={(e) => setMeetingLink(e.target.value)}
                    placeholder="e.g. https://meet.google.com/xyz-abc or HackerRank Test URL"
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>

                {/* Instructions */}
                <div className="md:col-span-2">
                  <label className="block text-[11px] font-semibold text-[#3A3D5C] mb-1">
                    Student Instructions & Guidelines
                  </label>
                  <textarea
                    rows={3}
                    value={instructions}
                    onChange={(e) => setInstructions(e.target.value)}
                    placeholder="e.g. Students must bring their college ID card, hard copy of resume, and laptop with charger. Report 15 mins prior."
                    className="w-full px-3 py-2 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-xs resize-none"
                  />
                </div>
              </div>

              {/* Form Buttons */}
              <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-[#EEEDF5]">
                <button
                  type="button"
                  onClick={() => setViewMode("LIST")}
                  className="px-4 py-2 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-4 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold cursor-pointer shadow-xs transition-colors flex items-center gap-1.5"
                >
                  {saving ? "Saving..." : editingRoundId ? "Update Round Schedule" : "Create & Schedule Round"}
                </button>
              </div>
            </form>
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-3.5 border-t border-[#EEEDF5] bg-[#F7F6FB] flex items-center justify-between text-xs text-[#6B6E8C]">
          <span>Changes are reflected immediately in students' round timelines.</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#141632] hover:bg-[#F7F6FB] cursor-pointer"
          >
            Done
          </button>
        </div>

        {/* Round Result Spreadsheet Upload Overlay Modal */}
        {isUploadModalOpen && uploadTargetRound && (
          <div className="fixed inset-0 z-60 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-lg p-6 space-y-4 shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center">
                    <FileSpreadsheet className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-[#141632]">
                      Upload Results: Round {uploadTargetRound.round_number} ({uploadTargetRound.name})
                    </h3>
                    <p className="text-[11px] text-[#6B6E8C]">
                      Sync candidate scores and progression for this recruitment round.
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setIsUploadModalOpen(false)}
                  className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-3 text-xs">
                {/* File picker */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="font-semibold text-[#3A3D5C]">Select Result Spreadsheet (.xlsx / .csv)</label>
                    <button
                      type="button"
                      onClick={handleDownloadSampleSheet}
                      className="text-[11px] text-[#2E5BFF] hover:underline font-medium cursor-pointer flex items-center gap-1"
                    >
                      <Download className="w-3 h-3" />
                      <span>Download Sample Template</span>
                    </button>
                  </div>
                  <input
                    type="file"
                    accept=".csv, .xlsx, .xls"
                    onChange={(e) => setSheetFile(e.target.files?.[0] || null)}
                    className="w-full text-xs p-2 rounded-xl border border-[#EEEDF5] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-[#EEF2FF] file:text-[#2E5BFF] hover:file:bg-[#E0E7FF] cursor-pointer"
                  />
                </div>

                {/* Unlisted Action Toggle */}
                <div className="p-3.5 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] space-y-2">
                  <label className="flex items-start gap-2.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={markUnlistedFailed}
                      onChange={(e) => setMarkUnlistedFailed(e.target.checked)}
                      className="mt-0.5 rounded text-[#2E5BFF] focus:ring-[#2E5BFF] w-4 h-4 cursor-pointer"
                    />
                    <div>
                      <span className="text-xs font-semibold text-[#141632] block">
                        This sheet contains ONLY Passed candidates
                      </span>
                      <span className="text-[11px] text-[#6B6E8C] block leading-relaxed mt-0.5">
                        Enable this if the company only sent roll numbers of students who cleared this round. Any other active candidate will be automatically marked as <strong>Failed / Eliminated</strong>.
                        <br />
                        <em>(Uncheck this if your sheet already lists both Passed and Failed candidates with a Status column)</em>
                      </span>
                    </div>
                  </label>
                </div>

                {/* Instructions */}
                <div className="text-[11px] text-[#6B6E8C] space-y-1 bg-[#EEF2FF]/40 p-3 rounded-2xl border border-[#C7D2FE]/50">
                  <span className="font-bold text-[#2E5BFF] block">Accepted Sheet Formats:</span>
                  <p>1. <strong>Pass-Only List</strong>: A simple single column of Roll Numbers (e.g. <code>EN23CS301</code>).</p>
                  <p>2. <strong>Detailed Result</strong>: Columns <code>Roll Number</code>, <code>Status (PASSED/FAILED)</code>, and optional <code>Score</code>.</p>
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#EEEDF5]">
                <button
                  type="button"
                  onClick={() => setIsUploadModalOpen(false)}
                  className="px-3.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleUploadRoundResults}
                  disabled={uploadingSheet || !sheetFile}
                  className="px-4 py-1.5 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs disabled:opacity-50 transition-colors cursor-pointer flex items-center gap-1.5"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" />
                  <span>{uploadingSheet ? "Processing Results..." : "Upload & Sync Results"}</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
