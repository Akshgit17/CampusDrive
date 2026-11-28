import React, { useEffect, useState } from "react"
import {
  GraduationCap,
  Search,
  CheckCircle,
  CheckCircle2,
  Lock,
  RefreshCw,
  UploadCloud,
  FileText,
  FileCheck,
  AlertCircle,
  Download,
  ExternalLink,
  Eye,
  X,
  ShieldCheck,
  Send,
  UserCheck,
  UserX,
  Clock,
  Plus,
  Trash2,
} from "lucide-react"
import { api } from "../lib/api"
import type { RoleType } from "../components/shell/RoleSwitcher"

export interface SemesterResultItem {
  id?: number
  semester_number: number
  sgpa: number | string
  cgpa_until_semester?: number | string | null
  credits_registered?: number
  credits_earned?: number
  backlogs_in_semester: number | string
  cleared_backlogs?: number | string
  marksheet_document_id?: number | null
}

export interface StudentProfileData {
  id: number
  user_id: number
  roll_number: string
  full_name: string
  email: string
  phone_number?: string | null
  department_name?: string | null
  batch_name?: string | null
  is_verified: boolean
  verification_status: "DRAFT" | "SUBMITTED" | "VERIFIED" | "CHANGES_REQUESTED"
  verification_notes?: string | null
  tenth_percentage?: number | null
  tenth_board?: string | null
  tenth_school_name?: string | null
  tenth_roll_number?: string | null
  tenth_passing_year?: number | null
  twelfth_percentage?: number | null
  twelfth_board?: string | null
  twelfth_school_name?: string | null
  twelfth_stream?: string | null
  twelfth_roll_number?: string | null
  twelfth_passing_year?: number | null
  degree_name?: string | null
  current_semester?: number | null
  cgpa?: number | null
  college_percentage?: number | null
  active_backlogs?: number | null
  dead_backlogs?: number | null
  placement_status?: string | null
  profile_strength_percent?: number
  academic_record?: {
    id: number
    current_cgpa: number
    tenth_percentage: number
    twelfth_percentage?: number | null
    active_backlogs: number
    historical_backlogs: number
    is_locked_for_editing: boolean
    semester_results?: SemesterResultItem[]
  } | null
  documents?: {
    id: number
    document_type: string
    title: string
    file_path: string
    file_size_bytes?: number
    mime_type?: string
    is_default_resume?: boolean
    created_at?: string
  }[]
}

export interface StudentsPageProps {
  currentRole?: RoleType
}

export const StudentsPage: React.FC<StudentsPageProps> = ({ currentRole = "Student" }) => {
  const isStudent = currentRole === "Student" || currentRole === ("STUDENT" as any)

  // =========================================================================
  // STUDENT WORKSPACE STATE
  // =========================================================================
  const [profile, setProfile] = useState<StudentProfileData | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(true)
  const [savingAcademics, setSavingAcademics] = useState(false)
  const [submittingVerification, setSubmittingVerification] = useState(false)
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; msg: string } | null>(null)

  // 10th Standard Form fields (no hardcoded dummy values)
  const [tenthPct, setTenthPct] = useState("")
  const [tenthBoard, setTenthBoard] = useState("")
  const [tenthSchoolName, setTenthSchoolName] = useState("")
  const [tenthRollNumber, setTenthRollNumber] = useState("")
  const [tenthYear, setTenthYear] = useState("")

  // 12th / Diploma Standard Form fields
  const [twelfthPct, setTwelfthPct] = useState("")
  const [twelfthBoard, setTwelfthBoard] = useState("")
  const [twelfthSchoolName, setTwelfthSchoolName] = useState("")
  const [twelfthStream, setTwelfthStream] = useState("")
  const [twelfthRollNumber, setTwelfthRollNumber] = useState("")
  const [twelfthYear, setTwelfthYear] = useState("")

  // College / University Form fields
  const [degreeName, setDegreeName] = useState("")
  const [currentSemester, setCurrentSemester] = useState<number>(6)
  const [collegeCgpa, setCollegeCgpa] = useState("")
  const [collegePct, setCollegePct] = useState("")
  const [activeBacklogs, setActiveBacklogs] = useState("0")
  const [deadBacklogs, setDeadBacklogs] = useState("0")

  // Semester-Wise Results list
  const [semesterList, setSemesterList] = useState<SemesterResultItem[]>([])

  // Uploading state per document type
  const [uploadingDocType, setUploadingDocType] = useState<string | null>(null)

  // =========================================================================
  // TPO / COORDINATOR STATE
  // =========================================================================
  const [activeTab, setActiveTab] = useState<"QUEUE" | "DIRECTORY">("QUEUE")
  const [queueStudents, setQueueStudents] = useState<StudentProfileData[]>([])
  const [directoryStudents, setDirectoryStudents] = useState<StudentProfileData[]>([])
  const [loadingList, setLoadingList] = useState(false)
  const [searchTerm, setSearchTerm] = useState("")
  const [queueFilter, setQueueFilter] = useState<"ALL" | "SUBMITTED" | "CHANGES_REQUESTED" | "VERIFIED">("ALL")

  // Review Modal state
  const [reviewStudent, setReviewStudent] = useState<StudentProfileData | null>(null)
  const [reviewNotes, setReviewNotes] = useState("")
  const [submittingReview, setSubmittingReview] = useState(false)
  const [activePreviewDoc, setActivePreviewDoc] = useState<any | null>(null)

  // =========================================================================
  // FETCH LOGIC
  // =========================================================================
  const fetchMyProfile = async (preserveInputs = false) => {
    if (!preserveInputs && !profile) {
      setLoadingProfile(true)
    }
    try {
      const resp = await api.get<any>("/students/me")
      const p = resp?.data || resp
      if (p) {
        setProfile(p)

        if (!preserveInputs) {
          // Populate 10th - preserve if already typed
          setTenthPct((prev) => prev !== "" ? prev : (p.tenth_percentage && Number(p.tenth_percentage) > 0 ? String(p.tenth_percentage) : ""))
          setTenthBoard((prev) => prev !== "" ? prev : (p.tenth_board || ""))
          setTenthSchoolName((prev) => prev !== "" ? prev : (p.tenth_school_name || ""))
          setTenthRollNumber((prev) => prev !== "" ? prev : (p.tenth_roll_number || ""))
          setTenthYear((prev) => prev !== "" ? prev : (p.tenth_passing_year ? String(p.tenth_passing_year) : ""))

          // Populate 12th - preserve if already typed
          setTwelfthPct((prev) => prev !== "" ? prev : (p.twelfth_percentage && Number(p.twelfth_percentage) > 0 ? String(p.twelfth_percentage) : ""))
          setTwelfthBoard((prev) => prev !== "" ? prev : (p.twelfth_board || ""))
          setTwelfthSchoolName((prev) => prev !== "" ? prev : (p.twelfth_school_name || ""))
          setTwelfthStream((prev) => prev !== "" ? prev : (p.twelfth_stream || ""))
          setTwelfthRollNumber((prev) => prev !== "" ? prev : (p.twelfth_roll_number || ""))
          setTwelfthYear((prev) => prev !== "" ? prev : (p.twelfth_passing_year ? String(p.twelfth_passing_year) : ""))

          // Populate College - preserve if already typed
          setDegreeName((prev) => prev !== "" ? prev : (p.degree_name || ""))
          setCurrentSemester((prev) => prev || p.current_semester || 6)
          setCollegeCgpa((prev) => prev !== "" ? prev : (p.cgpa && Number(p.cgpa) > 0 ? String(p.cgpa) : ""))
          setCollegePct((prev) => prev !== "" ? prev : (p.college_percentage && Number(p.college_percentage) > 0 ? String(p.college_percentage) : ""))
          setActiveBacklogs((prev) => prev !== "" ? prev : (p.active_backlogs !== null && p.active_backlogs !== undefined ? String(p.active_backlogs) : "0"))
          setDeadBacklogs((prev) => prev !== "" ? prev : (p.dead_backlogs !== null && p.dead_backlogs !== undefined ? String(p.dead_backlogs) : "0"))

          // Populate Semester Results - preserve if user has already entered data
          setSemesterList((prev) => {
            const hasUserEnteredSem = prev.some((s) => s.sgpa !== "" || s.cgpa_until_semester !== "")
            if (hasUserEnteredSem) return prev

            const rawSems = p.academic_record?.semester_results || []
            if (rawSems.length > 0) {
              const sorted = [...rawSems].sort((a: any, b: any) => a.semester_number - b.semester_number)
              return sorted.map((s: any) => ({
                id: s.id,
                semester_number: s.semester_number,
                sgpa: s.sgpa,
                cgpa_until_semester: s.cgpa_until_semester ?? "",
                backlogs_in_semester: s.backlogs_in_semester ?? 0,
                cleared_backlogs: s.cleared_backlogs ?? 0,
                marksheet_document_id: s.marksheet_document_id ?? null,
              }))
            } else if (prev.length === 0) {
              const initialSems: SemesterResultItem[] = []
              const maxInit = Math.max(1, (p.current_semester || 6) - 1)
              for (let i = 1; i <= maxInit; i++) {
                initialSems.push({
                  semester_number: i,
                  sgpa: "",
                  cgpa_until_semester: "",
                  backlogs_in_semester: 0,
                  cleared_backlogs: 0,
                })
              }
              return initialSems
            }
            return prev
          })
        }
      }
    } catch {
      // Profile not ready
    } finally {
      setLoadingProfile(false)
    }
  }

  const fetchTpoData = async () => {
    setLoadingList(true)
    try {
      const [queueResp, allResp] = await Promise.all([
        api.get<any>("/students/verification/queue"),
        api.get<any>("/students"),
      ])
      const qList = Array.isArray(queueResp) ? queueResp : queueResp?.data || []
      const aList = Array.isArray(allResp) ? allResp : allResp?.data || allResp?.items || []
      setQueueStudents(qList)
      setDirectoryStudents(aList)
    } catch {
      // Handled
    } finally {
      setLoadingList(false)
    }
  }

  useEffect(() => {
    if (isStudent) {
      fetchMyProfile()
    } else {
      fetchTpoData()
    }
  }, [currentRole])

  // Save student academic marks & semester breakdown
  const handleSaveAcademics = async () => {
    setSavingAcademics(true)
    setFeedback(null)
    try {
      const formattedSems = semesterList
        .filter((s) => s.sgpa !== "" && s.sgpa !== null && s.sgpa !== undefined)
        .map((s) => ({
          semester_number: s.semester_number,
          sgpa: parseFloat(String(s.sgpa)),
          cgpa_until_semester: s.cgpa_until_semester ? parseFloat(String(s.cgpa_until_semester)) : null,
          credits_registered: 20,
          credits_earned: 20,
          backlogs_in_semester: parseInt(String(s.backlogs_in_semester || 0), 10),
          cleared_backlogs: parseInt(String(s.cleared_backlogs || 0), 10),
          marksheet_document_id: s.marksheet_document_id || null,
        }))

      const payload = {
        tenth_percentage: tenthPct ? parseFloat(tenthPct) : null,
        tenth_board: tenthBoard.trim() || null,
        tenth_school_name: tenthSchoolName.trim() || null,
        tenth_roll_number: tenthRollNumber.trim() || null,
        tenth_passing_year: tenthYear ? parseInt(tenthYear, 10) : null,
        twelfth_percentage: twelfthPct ? parseFloat(twelfthPct) : null,
        twelfth_board: twelfthBoard.trim() || null,
        twelfth_school_name: twelfthSchoolName.trim() || null,
        twelfth_stream: twelfthStream.trim() || null,
        twelfth_roll_number: twelfthRollNumber.trim() || null,
        twelfth_passing_year: twelfthYear ? parseInt(twelfthYear, 10) : null,
        degree_name: degreeName.trim() || null,
        current_semester: currentSemester || 6,
        cgpa: collegeCgpa ? parseFloat(collegeCgpa) : null,
        college_percentage: collegePct ? parseFloat(collegePct) : null,
        active_backlogs: activeBacklogs ? parseInt(activeBacklogs, 10) : 0,
        dead_backlogs: deadBacklogs ? parseInt(deadBacklogs, 10) : 0,
        semester_results: formattedSems.length > 0 ? formattedSems : undefined,
      }

      await api.put("/students/me/academic-details", payload)
      setFeedback({ type: "success", msg: "All academic details and semester results saved successfully." })
      await fetchMyProfile(true)
    } catch (err: any) {
      setFeedback({ type: "error", msg: err?.message || "Failed to update academic details." })
    } finally {
      setSavingAcademics(false)
    }
  }

  // Upload student document (Marksheet or Resume)
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>, docType: string, isDefault = false) => {
    const file = e.target.files?.[0]
    if (!file) return

    setUploadingDocType(docType)
    setFeedback(null)

    try {
      const formData = new FormData()
      formData.append("file", file)
      formData.append("document_type", docType)
      formData.append("title", `${file.name}`)
      formData.append("is_default", isDefault ? "true" : "false")

      const uploadResp = await api.post("/students/me/documents", formData)
      const newDoc = uploadResp?.data || uploadResp

      // 1. Immediately merge new document into profile state so badge updates to 'Uploaded'
      if (newDoc && newDoc.id) {
        setProfile((prev: any) => {
          if (!prev) return prev
          const filteredDocs = (prev.documents || []).filter((d: any) => d.id !== newDoc.id && d.document_type !== docType)
          return {
            ...prev,
            documents: [...filteredDocs, newDoc],
          }
        })
      }

      // 2. Auto-save all currently entered academic marks and semester breakdown so backend stays synced
      const formattedSems = semesterList
        .filter((s) => s.sgpa !== "" && s.sgpa !== null && s.sgpa !== undefined)
        .map((s) => ({
          semester_number: s.semester_number,
          sgpa: parseFloat(String(s.sgpa)),
          cgpa_until_semester: s.cgpa_until_semester ? parseFloat(String(s.cgpa_until_semester)) : null,
          credits_registered: 20,
          credits_earned: 20,
          backlogs_in_semester: parseInt(String(s.backlogs_in_semester || 0), 10),
          cleared_backlogs: parseInt(String(s.cleared_backlogs || 0), 10),
          marksheet_document_id: docType.startsWith("SEM_") && docType.includes(`SEM_${s.semester_number}_`) ? newDoc.id : (s.marksheet_document_id || null),
        }))

      const payload = {
        tenth_percentage: tenthPct ? parseFloat(tenthPct) : null,
        tenth_board: tenthBoard.trim() || null,
        tenth_school_name: tenthSchoolName.trim() || null,
        tenth_roll_number: tenthRollNumber.trim() || null,
        tenth_passing_year: tenthYear ? parseInt(tenthYear, 10) : null,
        twelfth_percentage: twelfthPct ? parseFloat(twelfthPct) : null,
        twelfth_board: twelfthBoard.trim() || null,
        twelfth_school_name: twelfthSchoolName.trim() || null,
        twelfth_stream: twelfthStream.trim() || null,
        twelfth_roll_number: twelfthRollNumber.trim() || null,
        twelfth_passing_year: twelfthYear ? parseInt(twelfthYear, 10) : null,
        degree_name: degreeName.trim() || null,
        current_semester: currentSemester || 6,
        cgpa: collegeCgpa ? parseFloat(collegeCgpa) : null,
        college_percentage: collegePct ? parseFloat(collegePct) : null,
        active_backlogs: activeBacklogs ? parseInt(activeBacklogs, 10) : 0,
        dead_backlogs: deadBacklogs ? parseInt(deadBacklogs, 10) : 0,
        semester_results: formattedSems.length > 0 ? formattedSems : undefined,
      }

      const hasAnyField = tenthPct || tenthBoard || twelfthPct || twelfthBoard || collegeCgpa || degreeName || formattedSems.length > 0
      if (hasAnyField) {
        try {
          await api.put("/students/me/academic-details", payload)
        } catch {
          // Non-blocking background sync
        }
      }

      setFeedback({ type: "success", msg: `${docType.replace(/_/g, " ")} uploaded successfully!` })
      // 3. Re-fetch profile preserving all inputs without unmounting or resetting form
      await fetchMyProfile(true)
    } catch (err: any) {
      setFeedback({ type: "error", msg: err?.message || `Failed to upload ${docType}.` })
    } finally {
      setUploadingDocType(null)
      e.target.value = ""
    }
  }

  // Submit profile for verification
  const handleSubmitForVerification = async () => {
    setSubmittingVerification(true)
    setFeedback(null)
    try {
      await api.post("/students/me/submit-for-verification", {})
      setFeedback({
        type: "success",
        msg: "Profile, 10th/12th/College marksheets, and semester details submitted for TPO / Coordinator verification!",
      })
      await fetchMyProfile(true)
    } catch (err: any) {
      setFeedback({ type: "error", msg: err?.message || "Failed to submit for verification." })
    } finally {
      setSubmittingVerification(false)
    }
  }

  // TPO / Faculty Coordinator Review Action
  const handleReviewDecision = async (decision: "VERIFIED" | "CHANGES_REQUESTED") => {
    if (!reviewStudent) return
    if (decision === "CHANGES_REQUESTED" && !reviewNotes.trim()) {
      alert("Please provide feedback notes explaining what the student needs to correct or re-upload.")
      return
    }

    setSubmittingReview(true)
    try {
      await api.post(`/students/${reviewStudent.id}/review-verification`, {
        decision,
        notes: reviewNotes.trim() || undefined,
      })
      alert(`Student verification status updated to '${decision}'.`)
      setReviewStudent(null)
      setReviewNotes("")
      setActivePreviewDoc(null)
      fetchTpoData()
    } catch (err: any) {
      alert(`Review action failed: ${err.message}`)
    } finally {
      setSubmittingReview(false)
    }
  }

  // Document Helpers
  const getDoc = (docType: string) => {
    return (profile?.documents || []).find((d) => d.document_type === docType)
  }

  const hasTenthMarksheet = !!getDoc("TENTH_MARKSHEET")
  const hasTwelfthMarksheet = !!getDoc("TWELFTH_MARKSHEET")
  const hasCollegeMarksheet = !!getDoc("COLLEGE_MARKSHEET")
  const resumeDocs = (profile?.documents || []).filter((d) => d.document_type === "RESUME")
  const hasResume = resumeDocs.length > 0

  const allDocumentsUploaded = hasTenthMarksheet && hasTwelfthMarksheet && hasCollegeMarksheet && hasResume
  const marksFilled = tenthPct !== "" && twelfthPct !== "" && collegeCgpa !== ""

  const [deletingDocId, setDeletingDocId] = useState<number | null>(null)

  const handleDeleteDocument = async (docId: number) => {
    if (!confirm("Are you sure you want to delete this document?")) return
    setDeletingDocId(docId)
    try {
      await api.delete(`/students/me/documents/${docId}`)
      await fetchMyProfile(true)
      setFeedback({ type: "success", msg: "Document removed successfully." })
    } catch (err: any) {
      setFeedback({ type: "error", msg: err?.message || "Failed to delete document." })
    } finally {
      setDeletingDocId(null)
    }
  }

  const handleClearAllDetails = () => {
    setTenthPct("")
    setTenthBoard("")
    setTenthSchoolName("")
    setTenthRollNumber("")
    setTenthYear("")
    setTwelfthPct("")
    setTwelfthBoard("")
    setTwelfthSchoolName("")
    setTwelfthStream("")
    setTwelfthRollNumber("")
    setTwelfthYear("")
    setDegreeName("")
    setCurrentSemester(6)
    setCollegeCgpa("")
    setCollegePct("")
    setActiveBacklogs("0")
    setDeadBacklogs("0")
    setSemesterList([
      { semester_number: 1, sgpa: "", cgpa_until_semester: "", backlogs_in_semester: 0, cleared_backlogs: 0 },
      { semester_number: 2, sgpa: "", cgpa_until_semester: "", backlogs_in_semester: 0, cleared_backlogs: 0 },
      { semester_number: 3, sgpa: "", cgpa_until_semester: "", backlogs_in_semester: 0, cleared_backlogs: 0 },
      { semester_number: 4, sgpa: "", cgpa_until_semester: "", backlogs_in_semester: 0, cleared_backlogs: 0 },
      { semester_number: 5, sgpa: "", cgpa_until_semester: "", backlogs_in_semester: 0, cleared_backlogs: 0 },
    ])
    setFeedback({ type: "success", msg: "All academic fields have been cleared to blank." })
  }

  // Dynamic Semester handlers
  const handleAddSemester = () => {
    const nextSemNum = semesterList.length > 0 ? semesterList[semesterList.length - 1].semester_number + 1 : 1
    if (nextSemNum > 10) return
    setSemesterList((prev) => [
      ...prev,
      {
        semester_number: nextSemNum,
        sgpa: "",
        cgpa_until_semester: "",
        backlogs_in_semester: 0,
        cleared_backlogs: 0,
      },
    ])
  }

  const handleRemoveSemester = (semNum: number) => {
    setSemesterList((prev) => prev.filter((s) => s.semester_number !== semNum))
  }

  const handleSemesterChange = (semNum: number, field: keyof SemesterResultItem, val: any) => {
    setSemesterList((prev) =>
      prev.map((s) => (s.semester_number === semNum ? { ...s, [field]: val } : s))
    )
  }

  // Token for document previews / downloads
  const authToken = localStorage.getItem("campusdrive_token") || ""

  const getDocUrl = (docId: number) => {
    return `/api/v1/students/documents/${docId}/download?token=${encodeURIComponent(authToken)}`
  }

  // =========================================================================
  // STUDENT WORKSPACE VIEW
  // =========================================================================
  if (isStudent) {
    if (loadingProfile) {
      return (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-lg mx-auto space-y-3">
          <RefreshCw className="w-8 h-8 text-[#2E5BFF] mx-auto animate-spin" />
          <p className="text-xs font-semibold text-[#6B6E8C]">Loading student academic profile & documents...</p>
        </div>
      )
    }

    return (
      <div className="space-y-6 pb-20">
        {/* Header Title */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <GraduationCap className="w-5 h-5 text-[#2E5BFF]" />
              <h1 className="text-xl font-bold text-[#141632]">Academic Profile & Marksheet Verification</h1>
            </div>
            <p className="text-xs text-[#6B6E8C] mt-1">
              Mandatory academic verification gateway. Enter your exact 10th, 12th, college, and semester-wise marks and upload marksheets to unlock campus placement drives.
            </p>
          </div>
          <button
            onClick={() => fetchMyProfile(true)}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer self-start md:self-auto"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh Profile</span>
          </button>
        </div>

        {/* Verification Status Banner */}
        <div
          className={`rounded-3xl p-6 border flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-xs ${profile?.verification_status === "VERIFIED"
            ? "bg-[#ECFDF5] border-[#A7F3D0]"
            : profile?.verification_status === "SUBMITTED"
              ? "bg-[#EFF6FF] border-[#BFDBFE]"
              : profile?.verification_status === "CHANGES_REQUESTED"
                ? "bg-[#FEF2F2] border-[#FECACA]"
                : "bg-[#FFFBEB] border-[#FDE68A]"
            }`}
        >
          <div className="flex items-start gap-3.5">
            <div
              className={`w-10 h-10 rounded-2xl flex items-center justify-center shrink-0 mt-0.5 ${profile?.verification_status === "VERIFIED"
                ? "bg-[#10B981] text-white"
                : profile?.verification_status === "SUBMITTED"
                  ? "bg-[#2563EB] text-white"
                  : profile?.verification_status === "CHANGES_REQUESTED"
                    ? "bg-[#DC2626] text-white"
                    : "bg-[#D97706] text-white"
                }`}
            >
              {profile?.verification_status === "VERIFIED" ? (
                <ShieldCheck className="w-6 h-6" />
              ) : profile?.verification_status === "SUBMITTED" ? (
                <Clock className="w-6 h-6" />
              ) : profile?.verification_status === "CHANGES_REQUESTED" ? (
                <AlertCircle className="w-6 h-6" />
              ) : (
                <Lock className="w-6 h-6" />
              )}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-[#141632]">
                  Verification Status:{" "}
                  {profile?.verification_status === "VERIFIED"
                    ? "Verified & Locked"
                    : profile?.verification_status === "SUBMITTED"
                      ? "Under Placement Cell Review"
                      : profile?.verification_status === "CHANGES_REQUESTED"
                        ? "Changes Requested"
                        : "Draft / Action Required"}
                </span>
              </div>
              <p className="text-xs text-[#3A3D5C] mt-1 leading-relaxed">
                {profile?.verification_status === "VERIFIED"
                  ? "Your academic records are currently verified by the Placement Cell. You can edit any details or re-upload marksheets anytime; submitting updates will allow you to request re-verification."
                  : profile?.verification_status === "SUBMITTED"
                    ? "Your academic records and marksheets have been submitted to the TPO / Faculty Coordinator for review. You can still modify and save details if needed."
                    : profile?.verification_status === "CHANGES_REQUESTED"
                      ? `Feedback from Placement Cell: "${profile?.verification_notes || "Please check marksheets."}". Please update your details and re-upload the requested documents.`
                      : "To apply to companies, you must enter your 10th, 12th, and college marks, upload all 3 marksheets (10th, 12th, College) + at least 1 PDF resume, and submit for verification."}
              </p>
            </div>
          </div>

          {/* Action on banner */}
          <div className="shrink-0 flex items-center gap-3">
            {profile?.verification_status === "VERIFIED" && (
              <span className="px-3 py-1.5 rounded-full bg-[#D1FAE5] text-[#047857] text-xs font-bold flex items-center gap-1.5 border border-[#A7F3D0]">
                <CheckCircle2 className="w-4 h-4" />
                <span>Eligibility Unlocked</span>
              </span>
            )}
            {profile?.verification_status === "SUBMITTED" && (
              <span className="px-3 py-1.5 rounded-full bg-[#EFF6FF] text-[#2563EB] text-xs font-bold flex items-center gap-1.5 border border-[#BFDBFE]">
                <Clock className="w-4 h-4" />
                <span>Under Review</span>
              </span>
            )}
            <button
              onClick={handleSubmitForVerification}
              disabled={submittingVerification || !allDocumentsUploaded || !marksFilled}
              className="px-5 py-2.5 rounded-2xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold shadow-xs disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer flex items-center gap-2"
            >
              {submittingVerification ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Submitting...</span>
                </>
              ) : (
                <>
                  <Send className="w-4 h-4" />
                  <span>Submit for Verification</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Feedback alert */}
        {feedback && (
          <div
            className={`p-4 rounded-2xl text-xs font-semibold flex items-center gap-2.5 ${feedback.type === "success"
              ? "bg-[#D1FAE5] text-[#047857] border border-[#A7F3D0]"
              : "bg-[#FEE2E2] text-[#B91C1C] border border-[#FECACA]"
              }`}
          >
            {feedback.type === "success" ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
            <span>{feedback.msg}</span>
          </div>
        )}

        {/* 3 Main Academic Cards: 10th, 12th, College */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Card 1: 10th Standard (Detailed) */}
          <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <FileCheck className="w-4 h-4 text-[#2E5BFF]" />
                <h3 className="text-sm font-bold text-[#141632]">10th Standard (Secondary)</h3>
              </div>
              {hasTenthMarksheet ? (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#D1FAE5] text-[#047857]">
                  Uploaded
                </span>
              ) : (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#B91C1C]">
                  Missing Marksheet
                </span>
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <label className="text-[#6B6E8C] block mb-1 font-semibold">10th Percentage / Score (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={tenthPct}
                  onChange={(e) => setTenthPct(e.target.value)}
                  placeholder="e.g. 88.5"
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-bold text-[#141632] bg-white focus:outline-none focus:border-[#2E5BFF]"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Board *</label>
                  <input
                    type="text"
                    value={tenthBoard}
                    onChange={(e) => setTenthBoard(e.target.value)}
                    placeholder="CBSE / ICSE / State"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Passing Year *</label>
                  <input
                    type="number"
                    value={tenthYear}
                    onChange={(e) => setTenthYear(e.target.value)}
                    placeholder="e.g. 2021"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>
              <div>
                <label className="text-[#6B6E8C] block mb-1 font-semibold">School Name</label>
                <input
                  type="text"
                  value={tenthSchoolName}
                  onChange={(e) => setTenthSchoolName(e.target.value)}
                  placeholder="e.g. St. Paul Higher Secondary School"
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                />
              </div>
              <div>
                <label className="text-[#6B6E8C] block mb-1 font-semibold">10th Roll / Registration No</label>
                <input
                  type="text"
                  value={tenthRollNumber}
                  onChange={(e) => setTenthRollNumber(e.target.value)}
                  placeholder="e.g. 10293847"
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-mono bg-white focus:outline-none focus:border-[#2E5BFF]"
                />
              </div>

              {/* Document upload box */}
              <div className="pt-2 border-t border-[#EEEDF5]">
                <label className="text-[#141632] block mb-1.5 font-bold">10th Marksheet Document *</label>
                {hasTenthMarksheet ? (
                  <div className="flex items-center justify-between p-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] text-xs">
                    <div className="flex items-center gap-2 overflow-hidden">
                      <FileText className="w-4 h-4 text-[#10B981] shrink-0" />
                      <span className="font-semibold text-[#047857] truncate">{getDoc("TENTH_MARKSHEET")?.title}</span>
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <a
                        href={getDocUrl(getDoc("TENTH_MARKSHEET")!.id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#2E5BFF] hover:underline font-bold text-[11px] flex items-center gap-1"
                      >
                        <span>View</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                      <label className="text-[#6B6E8C] hover:text-[#2E5BFF] hover:underline cursor-pointer text-[11px] font-semibold">
                        <span>{uploadingDocType === "TENTH_MARKSHEET" ? "Uploading..." : "Replace"}</span>
                        <input
                          type="file"
                          accept=".pdf, .png, .jpg, .jpeg"
                          disabled={uploadingDocType === "TENTH_MARKSHEET"}
                          onChange={(e) => handleFileUpload(e, "TENTH_MARKSHEET")}
                          className="hidden"
                        />
                      </label>
                    </div>
                  </div>
                ) : (
                  <label className="flex flex-col items-center justify-center p-4 rounded-xl border-2 border-dashed border-[#EEEDF5] hover:border-[#2E5BFF] bg-[#F7F6FB] cursor-pointer transition-colors text-center">
                    <UploadCloud className="w-5 h-5 text-[#6B6E8C] mb-1" />
                    <span className="text-[11px] font-semibold text-[#141632]">
                      {uploadingDocType === "TENTH_MARKSHEET" ? "Uploading..." : "Upload 10th Marksheet"}
                    </span>
                    <span className="text-[10px] text-[#6B6E8C]">PDF, PNG, JPG up to 10MB</span>
                    <input
                      type="file"
                      accept=".pdf, .png, .jpg, .jpeg"
                      disabled={uploadingDocType === "TENTH_MARKSHEET"}
                      onChange={(e) => handleFileUpload(e, "TENTH_MARKSHEET")}
                      className="hidden"
                    />
                  </label>
                )}
              </div>
            </div>
          </div>

          {/* Card 2: 12th / Diploma Standard (Detailed) */}
          <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <FileCheck className="w-4 h-4 text-[#8B5CF6]" />
                <h3 className="text-sm font-bold text-[#141632]">12th / Diploma Standard</h3>
              </div>
              {hasTwelfthMarksheet ? (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#D1FAE5] text-[#047857]">
                  Uploaded
                </span>
              ) : (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#B91C1C]">
                  Missing Marksheet
                </span>
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <label className="text-[#6B6E8C] block mb-1 font-semibold">12th / Diploma Percentage (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={twelfthPct}
                  onChange={(e) => setTwelfthPct(e.target.value)}
                  placeholder="e.g. 84.2"
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-bold text-[#141632] bg-white focus:outline-none focus:border-[#2E5BFF]"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Board / Council *</label>
                  <input
                    type="text"
                    value={twelfthBoard}
                    onChange={(e) => setTwelfthBoard(e.target.value)}
                    placeholder="CBSE / State / BTE"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Passing Year *</label>
                  <input
                    type="number"
                    value={twelfthYear}
                    onChange={(e) => setTwelfthYear(e.target.value)}
                    placeholder="e.g. 2023"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Stream / Branch</label>
                  <input
                    type="text"
                    value={twelfthStream}
                    onChange={(e) => setTwelfthStream(e.target.value)}
                    placeholder="PCM / PCB / CS"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">12th Roll Number</label>
                  <input
                    type="text"
                    value={twelfthRollNumber}
                    onChange={(e) => setTwelfthRollNumber(e.target.value)}
                    placeholder="e.g. 2482910"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-mono bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>
              <div>
                <label className="text-[#6B6E8C] block mb-1 font-semibold">Junior College / School Name</label>
                <input
                  type="text"
                  value={twelfthSchoolName}
                  onChange={(e) => setTwelfthSchoolName(e.target.value)}
                  placeholder="e.g. Medi-Caps Junior College"
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                />
              </div>

              {/* Document upload box */}
              <div className="pt-2 border-t border-[#EEEDF5]">
                <label className="text-[#141632] block mb-1.5 font-bold">12th / Diploma Marksheet *</label>
                {hasTwelfthMarksheet ? (
                  <div className="flex items-center justify-between p-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] text-xs">
                    <div className="flex items-center gap-2 overflow-hidden">
                      <FileText className="w-4 h-4 text-[#10B981] shrink-0" />
                      <span className="font-semibold text-[#047857] truncate">{getDoc("TWELFTH_MARKSHEET")?.title}</span>
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <a
                        href={getDocUrl(getDoc("TWELFTH_MARKSHEET")!.id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#2E5BFF] hover:underline font-bold text-[11px] flex items-center gap-1"
                      >
                        <span>View</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                      <label className="text-[#6B6E8C] hover:text-[#2E5BFF] hover:underline cursor-pointer text-[11px] font-semibold">
                        <span>{uploadingDocType === "TWELFTH_MARKSHEET" ? "Uploading..." : "Replace"}</span>
                        <input
                          type="file"
                          accept=".pdf, .png, .jpg, .jpeg"
                          disabled={uploadingDocType === "TWELFTH_MARKSHEET"}
                          onChange={(e) => handleFileUpload(e, "TWELFTH_MARKSHEET")}
                          className="hidden"
                        />
                      </label>
                    </div>
                  </div>
                ) : (
                  <label className="flex flex-col items-center justify-center p-4 rounded-xl border-2 border-dashed border-[#EEEDF5] hover:border-[#2E5BFF] bg-[#F7F6FB] cursor-pointer transition-colors text-center">
                    <UploadCloud className="w-5 h-5 text-[#6B6E8C] mb-1" />
                    <span className="text-[11px] font-semibold text-[#141632]">
                      {uploadingDocType === "TWELFTH_MARKSHEET" ? "Uploading..." : "Upload 12th Marksheet"}
                    </span>
                    <span className="text-[10px] text-[#6B6E8C]">PDF, PNG, JPG up to 10MB</span>
                    <input
                      type="file"
                      accept=".pdf, .png, .jpg, .jpeg"
                      disabled={uploadingDocType === "TWELFTH_MARKSHEET"}
                      onChange={(e) => handleFileUpload(e, "TWELFTH_MARKSHEET")}
                      className="hidden"
                    />
                  </label>
                )}
              </div>
            </div>
          </div>

          {/* Card 3: College Degree & Overall Marks */}
          <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <GraduationCap className="w-4 h-4 text-[#10B981]" />
                <h3 className="text-sm font-bold text-[#141632]">College / Degree Program</h3>
              </div>
              {hasCollegeMarksheet ? (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#D1FAE5] text-[#047857]">
                  Uploaded
                </span>
              ) : (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#B91C1C]">
                  Missing Marksheet
                </span>
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Degree Program *</label>
                  <input
                    type="text"
                    value={degreeName}
                    onChange={(e) => setDegreeName(e.target.value)}
                    placeholder="e.g. B.Tech"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Current Semester *</label>
                  <select
                    value={currentSemester}
                    onChange={(e) => setCurrentSemester(parseInt(e.target.value, 10))}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white font-semibold focus:outline-none focus:border-[#2E5BFF]"
                  >
                    {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((sem) => (
                      <option key={sem} value={sem}>
                        Semester {sem}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Overall CGPA *</label>
                  <input
                    type="number"
                    step="0.01"
                    value={collegeCgpa}
                    onChange={(e) => setCollegeCgpa(e.target.value)}
                    placeholder="e.g. 8.42"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-bold text-[#2E5BFF] bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Equivalent %</label>
                  <input
                    type="number"
                    step="0.01"
                    value={collegePct}
                    onChange={(e) => setCollegePct(e.target.value)}
                    placeholder="e.g. 84.2"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Active Backlogs *</label>
                  <input
                    type="number"
                    value={activeBacklogs}
                    onChange={(e) => setActiveBacklogs(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-bold text-[#DC2626] bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">Dead Backlogs</label>
                  <input
                    type="number"
                    value={deadBacklogs}
                    onChange={(e) => setDeadBacklogs(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white focus:outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              {/* Document upload box */}
              <div className="pt-2 border-t border-[#EEEDF5]">
                <label className="text-[#141632] block mb-1.5 font-bold">Consolidated College Marksheet *</label>
                {hasCollegeMarksheet ? (
                  <div className="flex items-center justify-between p-2.5 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] text-xs">
                    <div className="flex items-center gap-2 overflow-hidden">
                      <FileText className="w-4 h-4 text-[#10B981] shrink-0" />
                      <span className="font-semibold text-[#047857] truncate">{getDoc("COLLEGE_MARKSHEET")?.title}</span>
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <a
                        href={getDocUrl(getDoc("COLLEGE_MARKSHEET")!.id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#2E5BFF] hover:underline font-bold text-[11px] flex items-center gap-1"
                      >
                        <span>View</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                      <label className="text-[#6B6E8C] hover:text-[#2E5BFF] hover:underline cursor-pointer text-[11px] font-semibold">
                        <span>{uploadingDocType === "COLLEGE_MARKSHEET" ? "Uploading..." : "Replace"}</span>
                        <input
                          type="file"
                          accept=".pdf, .png, .jpg, .jpeg"
                          disabled={uploadingDocType === "COLLEGE_MARKSHEET"}
                          onChange={(e) => handleFileUpload(e, "COLLEGE_MARKSHEET")}
                          className="hidden"
                        />
                      </label>
                    </div>
                  </div>
                ) : (
                  <label className="flex flex-col items-center justify-center p-4 rounded-xl border-2 border-dashed border-[#EEEDF5] hover:border-[#2E5BFF] bg-[#F7F6FB] cursor-pointer transition-colors text-center">
                    <UploadCloud className="w-5 h-5 text-[#6B6E8C] mb-1" />
                    <span className="text-[11px] font-semibold text-[#141632]">
                      {uploadingDocType === "COLLEGE_MARKSHEET" ? "Uploading..." : "Upload Consolidated Marksheet"}
                    </span>
                    <span className="text-[10px] text-[#6B6E8C]">Latest Semester / Cumulative PDF</span>
                    <input
                      type="file"
                      accept=".pdf, .png, .jpg, .jpeg"
                      disabled={uploadingDocType === "COLLEGE_MARKSHEET"}
                      onChange={(e) => handleFileUpload(e, "COLLEGE_MARKSHEET")}
                      className="hidden"
                    />
                  </label>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Section 4: Semester-Wise Breakdown & Semester Marksheets */}
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EEEDF5] pb-3">
            <div>
              <div className="flex items-center gap-2">
                <GraduationCap className="w-4 h-4 text-[#2E5BFF]" />
                <h3 className="text-sm font-bold text-[#141632]">Semester-Wise Academic Breakdown & SGPA / CGPA</h3>
              </div>
              <p className="text-[11px] text-[#6B6E8C] mt-0.5">
                Fill in your SGPA, cumulative CGPA, and backlog counts for each completed semester. You can also upload each semester's individual marksheet.
              </p>
            </div>
            <button
              type="button"
              onClick={handleAddSemester}
              className="px-3 py-1.5 rounded-xl bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#2E5BFF] text-xs font-bold flex items-center gap-1.5 cursor-pointer self-start sm:self-auto transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Semester</span>
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#EEEDF5] bg-[#F7F6FB] text-[#6B6E8C] font-semibold text-[11px]">
                  <th className="py-2.5 px-3 rounded-l-xl">Semester</th>
                  <th className="py-2.5 px-3">SGPA (Score)</th>
                  <th className="py-2.5 px-3">CGPA (Until Sem)</th>
                  <th className="py-2.5 px-3">Active Backlogs</th>
                  <th className="py-2.5 px-3">Cleared Backlogs</th>
                  <th className="py-2.5 px-3">Semester Marksheet</th>
                  <th className="py-2.5 px-3 rounded-r-xl text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {semesterList.map((sem) => {
                  const semDocType = `SEM_${sem.semester_number}_MARKSHEET`
                  const semDoc = getDoc(semDocType)

                  return (
                    <tr key={sem.semester_number} className="hover:bg-[#F7F6FB]/50 text-[#3A3D5C]">
                      <td className="py-2.5 px-3 font-bold text-[#141632]">Semester {sem.semester_number}</td>
                      <td className="py-2.5 px-3">
                        <input
                          type="number"
                          step="0.01"
                          value={sem.sgpa}
                          onChange={(e) => handleSemesterChange(sem.semester_number, "sgpa", e.target.value)}
                          placeholder="e.g. 8.20"
                          className="w-24 px-2 py-1 rounded-lg border border-[#EEEDF5] font-semibold text-[#141632] bg-white focus:outline-none focus:border-[#2E5BFF]"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="number"
                          step="0.01"
                          value={sem.cgpa_until_semester ?? ""}
                          onChange={(e) => handleSemesterChange(sem.semester_number, "cgpa_until_semester", e.target.value)}
                          placeholder="e.g. 8.15"
                          className="w-24 px-2 py-1 rounded-lg border border-[#EEEDF5] font-semibold text-[#2E5BFF] bg-white focus:outline-none focus:border-[#2E5BFF]"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="number"
                          value={sem.backlogs_in_semester}
                          onChange={(e) => handleSemesterChange(sem.semester_number, "backlogs_in_semester", e.target.value)}
                          placeholder="0"
                          className="w-16 px-2 py-1 rounded-lg border border-[#EEEDF5] bg-white focus:outline-none focus:border-[#2E5BFF]"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="number"
                          value={sem.cleared_backlogs ?? 0}
                          onChange={(e) => handleSemesterChange(sem.semester_number, "cleared_backlogs", e.target.value)}
                          placeholder="0"
                          className="w-16 px-2 py-1 rounded-lg border border-[#EEEDF5] bg-white focus:outline-none focus:border-[#2E5BFF]"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        {semDoc ? (
                          <div className="flex items-center gap-1.5">
                            <span className="text-[11px] font-semibold text-[#047857] truncate max-w-[120px]" title={semDoc.title}>
                              {semDoc.title}
                            </span>
                            <a
                              href={getDocUrl(semDoc.id)}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-[#2E5BFF] hover:underline font-bold text-[10px]"
                            >
                              View
                            </a>
                            <label className="text-[#6B6E8C] hover:text-[#2E5BFF] hover:underline cursor-pointer text-[10px] font-semibold ml-1">
                              <span>Replace</span>
                              <input
                                type="file"
                                accept=".pdf, .png, .jpg, .jpeg"
                                disabled={uploadingDocType === semDocType}
                                onChange={(e) => handleFileUpload(e, semDocType)}
                                className="hidden"
                              />
                            </label>
                          </div>
                        ) : (
                          <label className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] cursor-pointer text-[10px] font-semibold text-[#3A3D5C] transition-colors">
                            <UploadCloud className="w-3 h-3 text-[#2E5BFF]" />
                            <span>{uploadingDocType === semDocType ? "Uploading..." : `Upload Sem ${sem.semester_number}`}</span>
                            <input
                              type="file"
                              accept=".pdf, .png, .jpg, .jpeg"
                              disabled={uploadingDocType === semDocType}
                              onChange={(e) => handleFileUpload(e, semDocType)}
                              className="hidden"
                            />
                          </label>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => handleRemoveSemester(sem.semester_number)}
                          className="p-1 rounded-md text-[#6B6E8C] hover:text-[#DC2626] hover:bg-[#FEE2E2] cursor-pointer transition-colors"
                          title="Remove semester"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Resumes & Profile Action Card */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Resumes */}
          <div className="lg:col-span-2 bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#2E5BFF]" />
                <h3 className="text-sm font-bold text-[#141632]">Uploaded Resumes ({resumeDocs.length}/3)</h3>
              </div>
              <label className="px-3 py-1.5 rounded-xl bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#2E5BFF] text-xs font-bold flex items-center gap-1.5 cursor-pointer transition-colors">
                <UploadCloud className="w-3.5 h-3.5" />
                <span>Upload PDF Resume</span>
                <input
                  type="file"
                  accept=".pdf"
                  onChange={(e) => handleFileUpload(e, "RESUME", resumeDocs.length === 0)}
                  className="hidden"
                />
              </label>
            </div>

            {resumeDocs.length > 0 ? (
              <div className="space-y-2">
                {resumeDocs.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between p-3 rounded-2xl border border-[#EEEDF5] bg-[#F7F6FB] text-xs"
                  >
                    <div className="flex items-center gap-2.5 overflow-hidden">
                      <FileText className="w-4 h-4 text-[#2E5BFF] shrink-0" />
                      <div>
                        <span className="font-semibold text-[#141632] block truncate">{doc.title}</span>
                        <span className="text-[10px] text-[#6B6E8C]">PDF Resume Document</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {doc.is_default_resume && (
                        <span className="text-[10px] bg-[#EEEDF5] text-[#2E5BFF] px-2 py-0.5 rounded-md font-bold">
                          Default
                        </span>
                      )}
                      <a
                        href={getDocUrl(doc.id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="p-1.5 rounded-lg border border-[#EEEDF5] hover:bg-white text-[#3A3D5C] cursor-pointer flex items-center gap-1 font-semibold text-[11px]"
                        title="Download Resume"
                      >
                        <Download className="w-3.5 h-3.5 text-[#6B6E8C]" />
                        <span>Download</span>
                      </a>
                      <button
                        type="button"
                        disabled={deletingDocId === doc.id}
                        onClick={() => handleDeleteDocument(doc.id)}
                        className="p-1.5 rounded-lg border border-[#EEEDF5] hover:bg-[#FEE2E2] text-[#6B6E8C] hover:text-[#DC2626] cursor-pointer flex items-center gap-1 font-semibold text-[11px] transition-colors"
                        title="Delete Resume"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Delete</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-6 text-center border-2 border-dashed border-[#EEEDF5] rounded-2xl text-xs text-[#6B6E8C]">
                No resumes uploaded yet. Upload at least one PDF resume to complete verification requirements.
              </div>
            )}
          </div>

          {/* Action Card */}
          <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs flex flex-col justify-between space-y-4">
            <div>
              <h3 className="text-sm font-bold text-[#141632]">Academic Mark Confirmation</h3>
              <p className="text-xs text-[#6B6E8C] mt-1 leading-relaxed">
                Save your entered percentages, CGPA, and semester breakdown to sync with your academic profile. You can modify these details anytime.
              </p>
            </div>

            <div className="space-y-2 pt-4 border-t border-[#EEEDF5]">
              <button
                type="button"
                onClick={handleSaveAcademics}
                disabled={savingAcademics}
                className="w-full py-2.5 rounded-xl bg-[#141632] hover:bg-[#20234a] text-white text-xs font-bold shadow-xs disabled:opacity-50 cursor-pointer flex items-center justify-center gap-2"
              >
                {savingAcademics ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : null}
                <span>Save All Academic Details</span>
              </button>

              <button
                type="button"
                onClick={handleSubmitForVerification}
                disabled={submittingVerification || !allDocumentsUploaded || !marksFilled}
                className="w-full py-2.5 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold shadow-xs disabled:opacity-50 cursor-pointer flex items-center justify-center gap-2"
              >
                {submittingVerification ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                <span>Submit for Verification</span>
              </button>

              <button
                type="button"
                onClick={handleClearAllDetails}
                className="w-full py-2 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#FEE2E2] hover:text-[#DC2626] text-[#6B6E8C] text-xs font-semibold cursor-pointer transition-colors"
              >
                Reset / Clear All Details
              </button>
            </div>
          </div>
        </div>
      </div>
    )
  }

  // =========================================================================
  // TPO & STUDENT COORDINATOR (TEACHER) WORKSPACE VIEW
  // =========================================================================
  const filteredQueue = queueStudents.filter((s) => {
    const matchesSearch =
      s.full_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      s.roll_number?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      s.email?.toLowerCase().includes(searchTerm.toLowerCase())

    if (queueFilter === "ALL") return matchesSearch
    return matchesSearch && s.verification_status === queueFilter
  })

  // Review Modal Document Preview URL
  const previewDocUrl = activePreviewDoc
    ? `/api/v1/students/documents/${activePreviewDoc.id}/download?token=${encodeURIComponent(authToken)}`
    : null

  const isPreviewImage =
    activePreviewDoc?.mime_type?.startsWith("image/") ||
    activePreviewDoc?.file_path?.toLowerCase().endsWith(".png") ||
    activePreviewDoc?.file_path?.toLowerCase().endsWith(".jpg") ||
    activePreviewDoc?.file_path?.toLowerCase().endsWith(".jpeg")

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <GraduationCap className="w-5 h-5 text-[#2E5BFF]" />
            <h1 className="text-xl font-bold text-[#141632]">Student Marksheet Verification Cockpit</h1>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Review student 10th, 12th, college, and semester-wise marksheets side-by-side, verify academic marks, and lock eligibility for placement drives.
          </p>
        </div>
        <button
          onClick={fetchTpoData}
          disabled={loadingList}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loadingList ? "animate-spin" : ""}`} />
          <span>Refresh Queue</span>
        </button>
      </div>

      {/* Tabs: Verification Queue vs Student Directory */}
      <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
        <button
          onClick={() => setActiveTab("QUEUE")}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-2 ${activeTab === "QUEUE"
            ? "bg-[#2E5BFF] text-white shadow-xs"
            : "text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB]"
            }`}
        >
          <Clock className="w-4 h-4" />
          <span>Verification Queue ({queueStudents.filter((s) => s.verification_status === "SUBMITTED").length} pending)</span>
        </button>
        <button
          onClick={() => setActiveTab("DIRECTORY")}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-2 ${activeTab === "DIRECTORY"
            ? "bg-[#2E5BFF] text-white shadow-xs"
            : "text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB]"
            }`}
        >
          <GraduationCap className="w-4 h-4" />
          <span>Student 360° Directory ({directoryStudents.length})</span>
        </button>
      </div>

      {/* Search & Filter Bar */}
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-4 shadow-xs flex flex-col md:flex-row gap-3 items-center justify-between">
        <div className="relative w-full md:w-80">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[#6B6E8C]" />
          <input
            type="text"
            placeholder="Search by student name, roll number, or email..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-2xl bg-[#F7F6FB] border border-transparent focus:border-[#2E5BFF] focus:bg-white text-xs text-[#141632] placeholder-[#6B6E8C] outline-none"
          />
        </div>

        {activeTab === "QUEUE" && (
          <div className="flex items-center gap-1 bg-[#F7F6FB] p-1 rounded-2xl border border-[#EEEDF5] text-xs">
            {(["ALL", "SUBMITTED", "CHANGES_REQUESTED", "VERIFIED"] as const).map((filter) => (
              <button
                key={filter}
                onClick={() => setQueueFilter(filter)}
                className={`px-3 py-1 rounded-xl font-semibold transition-all cursor-pointer ${queueFilter === filter ? "bg-white text-[#141632] shadow-2xs" : "text-[#6B6E8C] hover:text-[#141632]"
                  }`}
              >
                {filter === "ALL" ? "All Queue" : filter.replace(/_/g, " ")}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Queue View */}
      {activeTab === "QUEUE" ? (
        loadingList ? (
          <div className="space-y-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="bg-white border border-[#EEEDF5] rounded-3xl p-6 h-28 animate-pulse" />
            ))}
          </div>
        ) : filteredQueue.length === 0 ? (
          <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-md mx-auto space-y-3">
            <CheckCircle className="w-10 h-10 text-[#10B981] mx-auto" />
            <h3 className="text-sm font-bold text-[#141632]">No pending verification requests</h3>
            <p className="text-xs text-[#6B6E8C]">All submitted student marksheets have been reviewed and approved.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {filteredQueue.map((student) => {
              const docs = student.documents || []
              const tenthDoc = docs.find((d) => d.document_type === "TENTH_MARKSHEET")
              const twelfthDoc = docs.find((d) => d.document_type === "TWELFTH_MARKSHEET")
              const collegeDoc = docs.find((d) => d.document_type === "COLLEGE_MARKSHEET")
              const resumeDoc = docs.find((d) => d.document_type === "RESUME")

              return (
                <div
                  key={student.id}
                  className="bg-white border border-[#EEEDF5] hover:border-[#2E5BFF]/30 rounded-3xl p-5 shadow-xs hover:shadow-md transition-all flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="flex items-start gap-3.5">
                    <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#2E5BFF]/10 to-[#8B5CF6]/10 text-[#2E5BFF] flex items-center justify-center font-bold text-xs shrink-0 mt-0.5">
                      {student.roll_number?.slice(-3) || "STU"}
                    </div>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-bold text-sm text-[#141632]">{student.full_name}</span>
                        <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-md bg-[#F7F6FB] text-[#6B6E8C] border border-[#EEEDF5]">
                          {student.roll_number}
                        </span>
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${student.verification_status === "VERIFIED"
                            ? "bg-[#D1FAE5] text-[#047857]"
                            : student.verification_status === "SUBMITTED"
                              ? "bg-[#EFF6FF] text-[#2563EB]"
                              : student.verification_status === "CHANGES_REQUESTED"
                                ? "bg-[#FEE2E2] text-[#B91C1C]"
                                : "bg-[#FEF3C7] text-[#B45309]"
                            }`}
                        >
                          {student.verification_status}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-xs text-[#6B6E8C] mt-1">
                        <span>{student.department_name || "Department"}</span>
                        <span>•</span>
                        <span>{student.email}</span>
                      </div>

                      {/* Marks Pills */}
                      <div className="flex items-center gap-2 mt-2 flex-wrap text-[11px]">
                        <span className="px-2 py-0.5 rounded-lg bg-[#F7F6FB] border border-[#EEEDF5] text-[#3A3D5C]">
                          10th: <strong>{student.tenth_percentage ?? "—"}%</strong>
                        </span>
                        <span className="px-2 py-0.5 rounded-lg bg-[#F7F6FB] border border-[#EEEDF5] text-[#3A3D5C]">
                          12th: <strong>{student.twelfth_percentage ?? "—"}%</strong>
                        </span>
                        <span className="px-2 py-0.5 rounded-lg bg-[#EEF2FF] border border-[#BFDBFE] text-[#2E5BFF]">
                          CGPA: <strong>{student.cgpa ?? "—"}</strong>
                        </span>
                        <span className="px-2 py-0.5 rounded-lg bg-[#F7F6FB] border border-[#EEEDF5] text-[#3A3D5C]">
                          Backlogs: <strong>{student.active_backlogs ?? 0}</strong>
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Documents & Action */}
                  <div className="flex items-center gap-3 shrink-0 flex-wrap">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`text-[10px] font-bold px-2 py-1 rounded-lg ${tenthDoc ? "bg-[#D1FAE5] text-[#047857]" : "bg-[#FEE2E2] text-[#B91C1C]"
                          }`}
                        title={tenthDoc ? "10th Marksheet uploaded" : "10th Marksheet missing"}
                      >
                        10th
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-1 rounded-lg ${twelfthDoc ? "bg-[#D1FAE5] text-[#047857]" : "bg-[#FEE2E2] text-[#B91C1C]"
                          }`}
                        title={twelfthDoc ? "12th Marksheet uploaded" : "12th Marksheet missing"}
                      >
                        12th
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-1 rounded-lg ${collegeDoc ? "bg-[#D1FAE5] text-[#047857]" : "bg-[#FEE2E2] text-[#B91C1C]"
                          }`}
                        title={collegeDoc ? "College Marksheet uploaded" : "College Marksheet missing"}
                      >
                        College
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-1 rounded-lg ${resumeDoc ? "bg-[#D1FAE5] text-[#047857]" : "bg-[#FEE2E2] text-[#B91C1C]"
                          }`}
                        title={resumeDoc ? "Resume uploaded" : "Resume missing"}
                      >
                        Resume
                      </span>
                    </div>

                    <button
                      onClick={() => {
                        setReviewStudent(student)
                        setReviewNotes(student.verification_notes || "")
                        setActivePreviewDoc(tenthDoc || collegeDoc || twelfthDoc || resumeDoc || null)
                      }}
                      className="px-4 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold shadow-xs transition-colors cursor-pointer flex items-center gap-1.5"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Review Marksheets</span>
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        )
      ) : (
        /* Directory View */
        <div className="bg-white border border-[#EEEDF5] rounded-3xl overflow-hidden shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#EEEDF5] bg-[#F7F6FB] text-[#6B6E8C] font-semibold text-[11px]">
                  <th className="py-3 px-4">Student</th>
                  <th className="py-3 px-4">Roll Number</th>
                  <th className="py-3 px-4">Department</th>
                  <th className="py-3 px-4">10th %</th>
                  <th className="py-3 px-4">12th %</th>
                  <th className="py-3 px-4">CGPA</th>
                  <th className="py-3 px-4">Backlogs</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {directoryStudents.map((st) => (
                  <tr key={st.id} className="hover:bg-[#F7F6FB]/50 text-[#3A3D5C]">
                    <td className="py-3 px-4 font-semibold text-[#141632]">{st.full_name}</td>
                    <td className="py-3 px-4 font-mono">{st.roll_number}</td>
                    <td className="py-3 px-4">{st.department_name || "—"}</td>
                    <td className="py-3 px-4">{st.tenth_percentage ?? "—"}%</td>
                    <td className="py-3 px-4">{st.twelfth_percentage ?? "—"}%</td>
                    <td className="py-3 px-4 font-bold text-[#2E5BFF]">{st.cgpa ?? "—"}</td>
                    <td className="py-3 px-4">{st.active_backlogs ?? 0}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${st.verification_status === "VERIFIED"
                          ? "bg-[#D1FAE5] text-[#047857]"
                          : st.verification_status === "SUBMITTED"
                            ? "bg-[#EFF6FF] text-[#2563EB]"
                            : "bg-[#FEF3C7] text-[#B45309]"
                          }`}
                      >
                        {st.verification_status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => {
                          setReviewStudent(st)
                          setReviewNotes(st.verification_notes || "")
                          const docs = st.documents || []
                          setActivePreviewDoc(docs[0] || null)
                        }}
                        className="text-[#2E5BFF] hover:underline font-bold cursor-pointer"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* REVIEW & VERIFY MODAL: Side-by-Side Inspection & Decision                 */}
      {/* ========================================================================= */}
      {reviewStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-5xl p-6 space-y-5 shadow-2xl my-8 max-h-[94vh] flex flex-col">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3 shrink-0">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-2xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center font-bold">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[#141632]">
                    Verify Student Academic Marksheets — {reviewStudent.full_name}
                  </h3>
                  <p className="text-[11px] text-[#6B6E8C]">
                    PRN: {reviewStudent.roll_number} • {reviewStudent.department_name} • {reviewStudent.email}
                  </p>
                </div>
              </div>
              <button onClick={() => setReviewStudent(null)} className="p-1 rounded-lg text-[#6B6E8C] cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Modal Body: Left Details & Right Document Preview */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 flex-1 overflow-y-auto pr-1">
              {/* Left Column: Academic Declared Details + Semester breakdown */}
              <div className="space-y-4">
                <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4 space-y-3 text-xs">
                  <span className="font-bold text-[#141632] block">Declared Academic Information</span>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <span className="text-[#6B6E8C] block text-[11px]">10th Standard:</span>
                      <span className="font-bold text-sm text-[#141632]">{reviewStudent.tenth_percentage ?? "—"}%</span>
                      <span className="text-[10px] text-[#6B6E8C] block">
                        Board: {reviewStudent.tenth_board || "N/A"} ({reviewStudent.tenth_passing_year || "N/A"})
                      </span>
                      {reviewStudent.tenth_school_name && (
                        <span className="text-[10px] text-[#6B6E8C] block truncate">School: {reviewStudent.tenth_school_name}</span>
                      )}
                    </div>
                    <div>
                      <span className="text-[#6B6E8C] block text-[11px]">12th / Diploma:</span>
                      <span className="font-bold text-sm text-[#141632]">{reviewStudent.twelfth_percentage ?? "—"}%</span>
                      <span className="text-[10px] text-[#6B6E8C] block">
                        Board: {reviewStudent.twelfth_board || "N/A"} ({reviewStudent.twelfth_passing_year || "N/A"})
                      </span>
                      {reviewStudent.twelfth_stream && (
                        <span className="text-[10px] text-[#6B6E8C] block">Stream: {reviewStudent.twelfth_stream}</span>
                      )}
                    </div>
                    <div>
                      <span className="text-[#6B6E8C] block text-[11px]">College CGPA:</span>
                      <span className="font-bold text-sm text-[#2E5BFF]">{reviewStudent.cgpa ?? "—"} CGPA</span>
                      <span className="text-[10px] text-[#6B6E8C] block">
                        Degree: {reviewStudent.degree_name || reviewStudent.department_name || "Engineering"}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#6B6E8C] block text-[11px]">Backlog Records:</span>
                      <span className="font-bold text-sm text-[#DC2626]">{reviewStudent.active_backlogs ?? 0} Active</span>
                      <span className="text-[10px] text-[#6B6E8C] block">Cleared / Dead: {reviewStudent.dead_backlogs ?? 0}</span>
                    </div>
                  </div>
                </div>

                {/* Semester Results Table */}
                {reviewStudent.academic_record?.semester_results && reviewStudent.academic_record.semester_results.length > 0 && (
                  <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-3.5 space-y-2 text-xs">
                    <span className="font-bold text-[#141632] block">Semester-Wise Performance Breakdown</span>
                    <div className="overflow-x-auto max-h-44 overflow-y-auto">
                      <table className="w-full text-left text-[11px]">
                        <thead>
                          <tr className="border-b border-[#EEEDF5] text-[#6B6E8C] font-semibold">
                            <th className="py-1 px-2">Sem</th>
                            <th className="py-1 px-2">SGPA</th>
                            <th className="py-1 px-2">CGPA</th>
                            <th className="py-1 px-2">Active</th>
                            <th className="py-1 px-2">Marksheet</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#EEEDF5]">
                          {reviewStudent.academic_record.semester_results.map((sem) => {
                            const semDoc = (reviewStudent.documents || []).find(
                              (d) => d.document_type === `SEM_${sem.semester_number}_MARKSHEET`
                            )
                            return (
                              <tr key={sem.semester_number}>
                                <td className="py-1.5 px-2 font-bold text-[#141632]">Sem {sem.semester_number}</td>
                                <td className="py-1.5 px-2 font-semibold text-[#141632]">{sem.sgpa}</td>
                                <td className="py-1.5 px-2 font-semibold text-[#2E5BFF]">{sem.cgpa_until_semester ?? "—"}</td>
                                <td className="py-1.5 px-2 text-[#DC2626] font-semibold">{sem.backlogs_in_semester ?? 0}</td>
                                <td className="py-1.5 px-2">
                                  {semDoc ? (
                                    <button
                                      type="button"
                                      onClick={() => setActivePreviewDoc(semDoc)}
                                      className="text-[10px] font-bold text-[#2E5BFF] hover:underline cursor-pointer flex items-center gap-1"
                                    >
                                      <span>Inspect</span>
                                      <Eye className="w-3 h-3" />
                                    </button>
                                  ) : (
                                    <span className="text-[10px] text-[#6B6E8C]">—</span>
                                  )}
                                </td>
                              </tr>
                            )
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Uploaded Documents List / Switcher */}
                <div className="space-y-2">
                  <span className="font-bold text-xs text-[#141632] block">Attached Marksheets & Resumes</span>
                  <div className="space-y-1.5 max-h-48 overflow-y-auto">
                    {(reviewStudent.documents || []).map((doc) => {
                      const isSelected = activePreviewDoc?.id === doc.id
                      return (
                        <div
                          key={doc.id}
                          onClick={() => setActivePreviewDoc(doc)}
                          className={`flex items-center justify-between p-2.5 rounded-xl border text-xs cursor-pointer transition-colors ${isSelected
                            ? "border-[#2E5BFF] bg-[#EEF2FF]/60 text-[#2E5BFF]"
                            : "border-[#EEEDF5] hover:bg-[#F7F6FB] text-[#3A3D5C]"
                            }`}
                        >
                          <div className="flex items-center gap-2 overflow-hidden">
                            <FileText className="w-4 h-4 shrink-0" />
                            <span className="font-semibold truncate">{doc.title}</span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <span className="text-[10px] uppercase font-bold bg-white px-2 py-0.5 rounded border border-[#EEEDF5]">
                              {doc.document_type.replace(/_/g, " ")}
                            </span>
                            <a
                              href={getDocUrl(doc.id)}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              className="text-[#2E5BFF] hover:underline"
                              title="Open original file in new tab"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                            </a>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>

                {/* Coordinator Review Feedback Notes */}
                <div>
                  <label className="font-bold text-xs text-[#141632] block mb-1">
                    Coordinator Notes / Feedback
                  </label>
                  <textarea
                    rows={2}
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    placeholder="Enter approval remark or reason for requesting changes..."
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632] focus:border-[#2E5BFF] outline-none"
                  />
                </div>
              </div>

              {/* Right Column: Embedded Document Viewer (PDF or Image with query token) */}
              <div className="border border-[#EEEDF5] rounded-2xl bg-[#F7F6FB] p-3 flex flex-col justify-between min-h-[420px]">
                {activePreviewDoc && previewDocUrl ? (
                  <div className="h-full flex flex-col">
                    <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#EEEDF5] text-xs">
                      <div className="flex items-center gap-2 overflow-hidden">
                        <FileText className="w-4 h-4 text-[#2E5BFF] shrink-0" />
                        <span className="font-bold text-[#141632] truncate">{activePreviewDoc.title}</span>
                      </div>
                      <a
                        href={previewDocUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs font-semibold text-[#2E5BFF] flex items-center gap-1 hover:underline shrink-0"
                      >
                        <span>Open in New Tab</span>
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>

                    <div className="flex-1 flex items-center justify-center bg-white rounded-xl border border-[#EEEDF5] overflow-hidden">
                      {isPreviewImage ? (
                        <img
                          src={previewDocUrl}
                          alt={activePreviewDoc.title}
                          className="max-w-full max-h-[480px] object-contain p-2"
                        />
                      ) : (
                        <iframe
                          src={previewDocUrl}
                          title={activePreviewDoc.title}
                          className="w-full h-full min-h-[460px] rounded-xl border-none"
                        />
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="text-center my-auto text-xs text-[#6B6E8C]">
                    <FileText className="w-10 h-10 text-[#EEEDF5] mx-auto mb-2" />
                    <span>Select an uploaded marksheet or resume from the list to preview</span>
                  </div>
                )}
              </div>
            </div>

            {/* Modal Actions */}
            <div className="flex items-center justify-between pt-3 border-t border-[#EEEDF5] shrink-0">
              <button
                type="button"
                onClick={() => setReviewStudent(null)}
                className="px-4 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                Cancel
              </button>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleReviewDecision("CHANGES_REQUESTED")}
                  disabled={submittingReview}
                  className="px-4 py-2 rounded-xl bg-[#FEE2E2] hover:bg-[#FECACA] text-[#B91C1C] text-xs font-bold shadow-2xs transition-colors cursor-pointer flex items-center gap-1.5"
                >
                  <UserX className="w-4 h-4" />
                  <span>Request Changes</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleReviewDecision("VERIFIED")}
                  disabled={submittingReview}
                  className="px-5 py-2 rounded-xl bg-[#10B981] hover:bg-[#059669] text-white text-xs font-bold shadow-xs transition-colors cursor-pointer flex items-center gap-1.5"
                >
                  <UserCheck className="w-4 h-4" />
                  <span>Approve & Lock Eligibility</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default StudentsPage
