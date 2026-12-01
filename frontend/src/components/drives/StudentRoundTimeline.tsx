import React, { useEffect, useState } from "react"
import {
  Calendar,
  MapPin,
  Video,
  CheckCircle2,
  XCircle,
  FileText,
  ExternalLink,
  Sparkles,
  AlertCircle,
} from "lucide-react"
import { api } from "../../lib/api"

export interface StudentRoundTimelineItem {
  round_id: number
  round_number: number
  name: string
  round_type: string
  description?: string | null
  scheduled_date?: string | null
  start_time?: string | null
  end_time?: string | null
  venue_mode?: string
  venue_location?: string | null
  meeting_link?: string | null
  instructions?: string | null
  round_status: string
  candidate_status?: string | null // NOT_REACHED, PENDING, PASSED, FAILED, ABSENT
  attendance_status: string // UNMARKED, PRESENT, ABSENT, EXCUSED
  score?: number | null
  evaluator_feedback?: string | null
}

interface StudentRoundTimelineProps {
  driveId: number
  companyName: string
  isApplied?: boolean
}

export const StudentRoundTimeline: React.FC<StudentRoundTimelineProps> = ({
  driveId,
  companyName,
  isApplied = false,
}) => {
  const [rounds, setRounds] = useState<StudentRoundTimelineItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const fetchTimeline = async () => {
    setLoading(true)
    setError(null)
    try {
      // 1. Try student-specific rounds endpoint
      const resp = await api.get<any>(`/drives/${driveId}/my-rounds`)
      const data = resp?.data || resp
      if (data && Array.isArray(data.rounds)) {
        setRounds(data.rounds)
      } else {
        // Fallback to general rounds list
        const genResp = await api.get<any>(`/drives/${driveId}/rounds`)
        const genList = Array.isArray(genResp) ? genResp : genResp?.data || []
        const mapped: StudentRoundTimelineItem[] = genList.map((r: any) => ({
          round_id: r.id,
          round_number: r.round_number,
          name: r.name,
          round_type: r.round_type,
          description: r.description,
          scheduled_date: r.scheduled_date,
          start_time: r.start_time,
          end_time: r.end_time,
          venue_mode: r.venue_mode || "OFFLINE",
          venue_location: r.venue_location,
          meeting_link: r.meeting_link,
          instructions: r.instructions,
          round_status: r.status || "SCHEDULED",
          candidate_status: isApplied ? "PENDING" : null,
          attendance_status: "UNMARKED",
        }))
        setRounds(mapped)
      }
    } catch {
      // Fallback to general rounds endpoint if not authenticated as student
      try {
        const genResp = await api.get<any>(`/drives/${driveId}/rounds`)
        const genList = Array.isArray(genResp) ? genResp : genResp?.data || []
        const mapped: StudentRoundTimelineItem[] = genList.map((r: any) => ({
          round_id: r.id,
          round_number: r.round_number,
          name: r.name,
          round_type: r.round_type,
          description: r.description,
          scheduled_date: r.scheduled_date,
          start_time: r.start_time,
          end_time: r.end_time,
          venue_mode: r.venue_mode || "OFFLINE",
          venue_location: r.venue_location,
          meeting_link: r.meeting_link,
          instructions: r.instructions,
          round_status: r.status || "SCHEDULED",
          candidate_status: isApplied ? "PENDING" : null,
          attendance_status: "UNMARKED",
        }))
        setRounds(mapped)
      } catch (e: any) {
        console.error("Failed to load round timeline:", e)
        setError("Unable to load round schedule.")
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (driveId) {
      fetchTimeline()
    }
  }, [driveId, isApplied])

  if (loading) {
    return (
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs text-center text-xs text-[#6B6E8C]">
        Loading recruitment process schedule...
      </div>
    )
  }

  if (rounds.length === 0) {
    return (
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-3">
        <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
          <Calendar className="w-4 h-4 text-[#2E5BFF]" />
          <h2 className="text-sm font-bold text-[#141632]">Recruitment Process & Round Schedule</h2>
        </div>
        <p className="text-xs text-[#6B6E8C]">
          The recruitment round dates, venues, and timings for {companyName} will be scheduled and published by the placement office shortly.
        </p>
      </div>
    )
  }

  return (
    <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3.5">
        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-[#2E5BFF]" />
          <h2 className="text-sm font-bold text-[#141632]">Recruitment Process & Round Schedule</h2>
        </div>
        <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF]">
          {rounds.length} {rounds.length === 1 ? "Round" : "Rounds"} Planned
        </span>
      </div>

      {error && (
        <div className="p-3 bg-[#FEF2F2] border border-[#FCA5A5] rounded-2xl text-xs text-[#DC2626] flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Stepper Timeline */}
      <div className="relative pl-6 space-y-8 before:absolute before:left-3 before:top-3 before:bottom-3 before:w-0.5 before:bg-[#EEEDF5]">
        {rounds.map((round, idx) => {
          const isPassed = round.candidate_status === "PASSED"
          const isFailed = round.candidate_status === "FAILED"
          const isPending = round.candidate_status === "PENDING"
          const isCompletedRound = round.round_status === "COMPLETED"

          return (
            <div key={round.round_id || idx} className="relative group">
              {/* Stepper Indicator Dot */}
              <div
                className={`absolute -left-[30px] top-1 w-6 h-6 rounded-full flex items-center justify-center font-bold text-[11px] border-2 transition-all ${
                  isPassed
                    ? "bg-[#10B981] border-white text-white shadow-xs"
                    : isFailed
                    ? "bg-[#EF4444] border-white text-white shadow-xs"
                    : isPending
                    ? "bg-[#2E5BFF] border-white text-white shadow-xs ring-4 ring-[#2E5BFF]/15"
                    : isCompletedRound
                    ? "bg-[#10B981] border-white text-white shadow-xs"
                    : "bg-white border-[#B7B9CC] text-[#6B6E8C]"
                }`}
              >
                {isPassed ? (
                  <CheckCircle2 className="w-3.5 h-3.5" />
                ) : isFailed ? (
                  <XCircle className="w-3.5 h-3.5" />
                ) : (
                  round.round_number
                )}
              </div>

              {/* Round Details Card */}
              <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4.5 space-y-3 hover:border-[#2E5BFF]/40 transition-all">
                {/* Round Header & Type */}
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-bold text-[#141632]">
                        Round {round.round_number}: {round.name}
                      </span>
                      <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded-full bg-white border border-[#EEEDF5] text-[#6B6E8C]">
                        {round.round_type}
                      </span>
                    </div>
                    {round.description && (
                      <p className="text-xs text-[#6B6E8C] mt-1">{round.description}</p>
                    )}
                  </div>

                  {/* Status Badge */}
                  <div>
                    {isCompletedRound ? (
                      <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#ECFDF5] text-[#10B981] border border-[#A7F3D0]">
                        COMPLETED
                      </span>
                    ) : (
                      <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF] border border-[#BFDBFE]">
                        {round.round_status}
                      </span>
                    )}
                  </div>
                </div>

                {/* Logistics & Timings Pill Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs pt-1">
                  {/* Date & Time */}
                  <div className="bg-white p-2.5 rounded-xl border border-[#EEEDF5] flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-[#2E5BFF] shrink-0" />
                    <div className="truncate">
                      <span className="text-[10px] text-[#6B6E8C] block">Schedule & Time</span>
                      <span className="font-semibold text-[#141632]">
                        {round.scheduled_date || "Date TBA"}
                        {round.start_time ? ` • ${round.start_time} - ${round.end_time || ""}` : ""}
                      </span>
                    </div>
                  </div>

                  {/* Venue / Meeting Link */}
                  <div className="bg-white p-2.5 rounded-xl border border-[#EEEDF5] flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 truncate">
                      {round.venue_mode === "VIRTUAL" ? (
                        <Video className="w-4 h-4 text-[#06B6D4] shrink-0" />
                      ) : (
                        <MapPin className="w-4 h-4 text-[#10B981] shrink-0" />
                      )}
                      <div className="truncate">
                        <span className="text-[10px] text-[#6B6E8C] block">
                          {round.venue_mode === "VIRTUAL" ? "Virtual Online" : "On-Campus Venue"}
                        </span>
                        <span className="font-semibold text-[#141632] truncate block">
                          {round.venue_location || (round.venue_mode === "VIRTUAL" ? "Online Platform" : "College Campus")}
                        </span>
                      </div>
                    </div>

                    {/* Join Meeting Link Button if Virtual */}
                    {round.meeting_link && (
                      <a
                        href={round.meeting_link}
                        target="_blank"
                        rel="noreferrer"
                        className="px-2.5 py-1 rounded-lg bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-[11px] font-semibold shrink-0 flex items-center gap-1 transition-colors shadow-2xs"
                      >
                        <span>Join</span>
                        <ExternalLink className="w-2.5 h-2.5" />
                      </a>
                    )}
                  </div>
                </div>

                {/* Candidate Instructions Box */}
                {round.instructions && (
                  <div className="bg-[#FFFBEB] border border-[#FDE68A] rounded-xl p-3 text-xs text-[#92400E]">
                    <div className="font-bold text-[11px] uppercase tracking-wider mb-0.5 flex items-center gap-1 text-[#B45309]">
                      <FileText className="w-3.5 h-3.5" />
                      Important Candidate Instructions:
                    </div>
                    <div className="leading-relaxed">{round.instructions}</div>
                  </div>
                )}

                {/* Candidate Result & Attendance Status (if student applied) */}
                {isApplied && (
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#EEEDF5] text-xs flex-wrap">
                    {/* Attendance Pill */}
                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] text-[#6B6E8C]">Round Attendance:</span>
                      {round.attendance_status === "PRESENT" ? (
                        <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-[#ECFDF5] text-[#059669] border border-[#A7F3D0]">
                          ✓ Marked Present
                        </span>
                      ) : round.attendance_status === "ABSENT" ? (
                        <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-[#FEF2F2] text-[#DC2626] border border-[#FCA5A5]">
                          ✗ Marked Absent
                        </span>
                      ) : (
                        <span className="text-[11px] font-medium px-2 py-0.5 rounded-md bg-white border border-[#EEEDF5] text-[#6B6E8C]">
                          Check-in at Venue
                        </span>
                      )}
                    </div>

                    {/* Result Progression Pill */}
                    <div>
                      {isPassed ? (
                        <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-md bg-[#ECFDF5] text-[#059669] border border-[#A7F3D0] flex items-center gap-1">
                          <Sparkles className="w-3 h-3 text-[#10B981]" />
                          Cleared Round
                        </span>
                      ) : isFailed ? (
                        <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-md bg-[#FEF2F2] text-[#DC2626] border border-[#FCA5A5]">
                          Did Not Qualify
                        </span>
                      ) : isPending ? (
                        <span className="text-[11px] font-semibold px-2 py-0.5 rounded-md bg-[#EEF2FF] text-[#2E5BFF] border border-[#BFDBFE]">
                          In Evaluation
                        </span>
                      ) : null}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
