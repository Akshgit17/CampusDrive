import React, { useEffect, useState } from "react"
import {
  Briefcase,
  Search,
  CheckCircle,
  CheckCircle2,
  ChevronRight,
  ShieldCheck,
  RefreshCw,
  Plus,
  X,
  AlertCircle,
  Building2,
  Send,
  Check,
  Clock,
  FileText,
  UploadCloud,
  GraduationCap,
  Sparkles,
  Download,
  ArrowLeft,
  Paperclip,
  XCircle,
  Award,
  FileSpreadsheet,
  Lock,
  Unlock,
  Trash2,
  Edit3,
  Calendar,
  Ban,
  ListOrdered,
  UserCheck,
  PlayCircle,
} from "lucide-react"
import { api } from "../lib/api"
import type { RoleType } from "../components/shell/RoleSwitcher"
import { RoundsManagerModal } from "../components/drives/RoundsManagerModal"
import { StudentRoundTimeline } from "../components/drives/StudentRoundTimeline"

export interface SalaryComponent {
  component: string
  monthly: string
  annual: string
}

export interface JobPosition {
  id: number
  title: string
  job_type?: string
  location?: string
  ctc_display?: string
  ctc_min?: number
  ctc_max?: number
  stipend_per_month?: number
  joining_date_text?: string
  description?: string
  required_skills?: string[]
  salary_annexure?: SalaryComponent[]
  openings?: number
}

export interface DriveAttachment {
  id: number
  title: string
  document_kind: string
  file_path: string
  file_name: string
  file_size_bytes: number
  created_at?: string
}

export interface DriveCardItem {
  id: number
  company_id: number
  title: string
  drive_code: string
  subtitle?: string
  drive_mode?: string
  company_name: string
  company_logo_url?: string | null
  tier: "Super Dream" | "Dream" | "Regular"
  ctc_range: string
  locations: string
  deadline: string
  withdrawal_deadline?: string | null
  status: string
  total_vacancies?: number | null
  positions_count: number
  positions?: JobPosition[]
  documents?: DriveAttachment[]
  eligible_courses?: string[]
  min_tenth_percentage?: number | null
  min_twelfth_percentage?: number | null
  min_cgpa?: number | null
  max_active_backlogs?: number | null
  is_applied?: boolean
  application_id?: number | null
  application_status?: string | null
  applied_position_id?: number | null
  applied_position_title?: string | null
  applied_at?: string | null
  bond_required?: boolean
  bond_duration_months?: number | null
  bond_amount?: number | null
  bond_duration_text?: string | null
  bond_amount_text?: string | null
  bond_details?: string | null
  company_overview?: string | null
  selection_process?: string | null
  created_at?: string
}

export interface StudentProfileData {
  id: number
  roll_number: string
  full_name: string
  email: string
  is_verified: boolean
  verification_status: "DRAFT" | "SUBMITTED" | "VERIFIED" | "CHANGES_REQUESTED"
  verification_notes?: string | null
  tenth_percentage?: number | null
  twelfth_percentage?: number | null
  diploma_percentage?: number | null
  cgpa?: number | null
  college_percentage?: number | null
  active_backlogs?: number | null
  dead_backlogs?: number | null
  department_name?: string | null
  documents?: {
    id: number
    document_type: string
    title: string
    is_default_resume?: boolean
  }[]
}

export interface DrivesPageProps {
  currentRole?: RoleType
  initialCompanyId?: number | null
  onClearInitialCompany?: () => void
  onNavigateToProfile?: () => void
  onNavigateToAttendance?: (driveId?: number) => void
}

export const DrivesPage: React.FC<DrivesPageProps> = ({
  currentRole = "Student",
  initialCompanyId,
  onClearInitialCompany,
  onNavigateToProfile,
  onNavigateToAttendance,
}) => {
  const isStudent = currentRole === "Student" || currentRole === ("STUDENT" as any)
  const isTpoOrFaculty =
    currentRole === "Placement Officer" ||
    currentRole === "Faculty Coordinator" ||
    currentRole === "College Admin" ||
    currentRole === "Super Admin"

  // Student Navigation Tabs
  const [studentTab, setStudentTab] = useState<"OPPORTUNITIES" | "APPLICATIONS" | "OFFERS">("OPPORTUNITIES")

  // Drive state
  const [drives, setDrives] = useState<DriveCardItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState("")
  const [selectedTier, setSelectedTier] = useState("ALL")
  const [selectedStatus, setSelectedStatus] = useState("ALL")

  // Selected Drive for Detail View
  const [selectedDrive, setSelectedDrive] = useState<DriveCardItem | null>(null)
  const [activeRoleIndex, setActiveRoleIndex] = useState<number>(0)

  // Student Profile state
  const [studentProfile, setStudentProfile] = useState<StudentProfileData | null>(null)

  // Companies for drive creation dropdown
  const [partnerCompanies, setPartnerCompanies] = useState<any[]>([])
  const [loadingCompanies, setLoadingCompanies] = useState(false)

  // Modals
  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [isApplyModalOpen, setIsApplyModalOpen] = useState(false)
  const [isUploadDocModalOpen, setIsUploadDocModalOpen] = useState(false)
  const [isUploadSheetModalOpen, setIsUploadSheetModalOpen] = useState(false)
  const [isRoundsModalOpen, setIsRoundsModalOpen] = useState(false)
  const [sheetType, setSheetType] = useState<"SHORTLIST" | "RESULTS">("SHORTLIST")

  // Application submission state
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null)
  const [selectedApplyRoleId, setSelectedApplyRoleId] = useState<number | null>(null)
  const [agreedToTerms, setAgreedToTerms] = useState(false)
  const [agreedToBond, setAgreedToBond] = useState(false)
  const [submittingApp, setSubmittingApp] = useState(false)
  const [appFeedback, setAppFeedback] = useState<{ type: "success" | "error"; msg: string } | null>(null)

  // Auth token for document preview / download
  const authToken = localStorage.getItem("campusdrive_token") || ""

  // TPO Sheet Upload state
  const [sheetFile, setSheetFile] = useState<File | null>(null)
  const [sheetRoundName, setSheetRoundName] = useState("Technical Round 1")
  const [uploadingSheet, setUploadingSheet] = useState(false)

  // TPO Document Upload state
  const [docFile, setDocFile] = useState<File | null>(null)
  const [docKind, setDocKind] = useState("JD_BROCHURE")
  const [docTitle, setDocTitle] = useState("")
  const [uploadingDoc, setUploadingDoc] = useState(false)

  // Helper to generate a fresh empty role
  const createEmptyRole = () => ({
    title: "",
    job_type: "",
    location: "",
    ctc_display: "",
    openings: "",
    joining_date_text: "",
    description: "",
    required_skills: "",
  })

  // New Drive Form state (NO HARDCODED VALUES - all start blank)
  const [formCompanyId, setFormCompanyId] = useState<number>(0)
  const [formTitle, setFormTitle] = useState("")
  const [formDriveCode, setFormDriveCode] = useState("")
  const [formSubtitle, setFormSubtitle] = useState("")
  const [formDriveMode, setFormDriveMode] = useState("On Campus")
  const [formTier, setFormTier] = useState<"Regular" | "Dream" | "Super Dream">("Regular")
  const [formDeadline, setFormDeadline] = useState("")
  const [formWithdrawalDeadline, setFormWithdrawalDeadline] = useState("")
  const [formCompanyOverview, setFormCompanyOverview] = useState("")
  const [formSelectionProcess, setFormSelectionProcess] = useState("")
  const [formJobDescription, setFormJobDescription] = useState("")
  const [formJdFile, setFormJdFile] = useState<File | null>(null)
  const [formMinTenth, setFormMinTenth] = useState("")
  const [formMinTwelfth, setFormMinTwelfth] = useState("")
  const [formMinCgpa, setFormMinCgpa] = useState("")
  const [formMaxBacklogs, setFormMaxBacklogs] = useState("")
  const [formBondRequired, setFormBondRequired] = useState(false)
  const [formBondDurationText, setFormBondDurationText] = useState("")
  const [formBondAmountText, setFormBondAmountText] = useState("")
  const [formBondDetails, setFormBondDetails] = useState("")
  const [formRoles, setFormRoles] = useState<any[]>([
    {
      title: "",
      job_type: "Full Time",
      location: "",
      ctc_display: "",
      openings: "",
      joining_date_text: "",
      description: "",
      required_skills: "",
    },
  ])
  const [submittingDrive, setSubmittingDrive] = useState(false)
  const [isEditOpen, setIsEditOpen] = useState(false)
  const [isChangeDateOpen, setIsChangeDateOpen] = useState(false)
  const [newDeadlineDate, setNewDeadlineDate] = useState("")
  const [actionLoading, setActionLoading] = useState(false)

  // Fetch drives
  const fetchDrives = async () => {
    setLoading(true)
    try {
      const response = await api.get<any>("/drives")
      const rawList = Array.isArray(response) ? response : response?.items || response?.data || []
      
      const mapped: DriveCardItem[] = rawList.map((d: any) => {
        const positions: JobPosition[] = (d.positions || []).map((p: any) => ({
          id: p.id,
          title: p.title || p.role_title || "Job Position",
          job_type: p.job_type || p.employment_type_label || "Full Time",
          location: p.location || "On Campus",
          ctc_display: p.ctc_display || (p.total_ctc ? `INR ${p.total_ctc.toLocaleString("en-IN")}` : (p.ctc_min ? `INR ${p.ctc_min.toLocaleString("en-IN")}` : "Competitive")),
          ctc_min: p.ctc_min,
          ctc_max: p.ctc_max,
          stipend_per_month: p.stipend_per_month,
          joining_date_text: p.joining_date_text || null,
          description: p.description || p.role_description || "",
          required_skills: Array.isArray(p.required_skills)
            ? p.required_skills
            : [],
          salary_annexure: Array.isArray(p.salary_annexure) ? p.salary_annexure : [],
          openings: p.openings || null,
        }))

        // Derive ctc_range
        let ctcDisplay = "Competitive"
        if (positions.length > 0 && positions[0].ctc_display) {
          ctcDisplay = positions[0].ctc_display
        } else if (d.ctc_min && d.ctc_max) {
          ctcDisplay = `INR ${d.ctc_min.toLocaleString("en-IN")} - INR ${d.ctc_max.toLocaleString("en-IN")}`
        }

        const primaryRole = positions[0]?.title || d.title || "Campus Recruitment Drive"

        return {
          id: d.id,
          company_id: d.company_id,
          title: primaryRole,
          drive_code: d.drive_code || `DRV-${d.id}`,
          subtitle: d.subtitle || "CAMPUS DRIVE",
          drive_mode: d.drive_mode || "On Campus",
          company_name: d.company?.name || d.company_name || "Partner Company",
          company_logo_url: d.company?.logo_url || null,
          tier: (d.tier as any) || "Regular",
          ctc_range: ctcDisplay,
          locations: positions[0]?.location || d.locations || "On Campus",
          deadline: d.registration_deadline || d.application_deadline || d.deadline || new Date().toISOString(),
          withdrawal_deadline: d.withdrawal_deadline || null,
          status: (() => {
            const raw = d.status || "ACTIVE"
            const dl = d.registration_deadline || d.application_deadline || d.deadline
            const isPast = dl ? new Date(dl).getTime() < Date.now() : false
            if ((raw === "PUBLISHED" || raw === "ACTIVE") && isPast) {
              return "REGISTRATION_CLOSED"
            }
            return raw
          })(),
          total_vacancies: d.total_vacancies || (positions.reduce((acc, pos) => acc + (pos.openings || 0), 0) || null),
          positions_count: positions.length || 1,
          positions: positions,
          documents: d.documents || [],
          eligible_courses: d.eligible_courses || [],
          min_tenth_percentage: d.min_tenth_percentage ?? null,
          min_twelfth_percentage: d.min_twelfth_percentage ?? null,
          min_cgpa: d.min_cgpa ?? null,
          max_active_backlogs: d.max_active_backlogs ?? null,
          is_applied: !!d.is_applied,
          application_id: d.application_id || null,
          application_status: d.application_status || null,
          applied_position_id: d.applied_position_id || null,
          applied_position_title: d.applied_position_title || null,
          applied_at: d.applied_at || null,
          bond_required: !!d.bond_required,
          bond_duration_months: d.bond_duration_months || null,
          bond_amount: d.bond_amount || null,
          bond_duration_text: d.bond_duration_text || null,
          bond_amount_text: d.bond_amount_text || null,
          bond_details: d.bond_details || null,
          company_overview: d.company_overview || d.company?.overview || null,
          selection_process: d.selection_process || null,
          created_at: d.created_at || new Date().toISOString(),
        }
      })

      setDrives(mapped)
      // Keep selectedDrive in sync if currently open
      setSelectedDrive((currentSelected) => {
        if (!currentSelected) return null
        const refreshedSelected = mapped.find((m) => m.id === currentSelected.id)
        return refreshedSelected || currentSelected
      })
    } catch {
      setDrives([])
    } finally {
      setLoading(false)
    }
  }

  // Fetch Student Profile & Marksheet verification state
  const fetchStudentProfile = async () => {
    if (!isStudent) return
    try {
      const resp = await api.get<any>("/students/me")
      const p = resp?.data || resp
      if (p) {
        setStudentProfile({
          id: p.id,
          roll_number: p.roll_number || "",
          full_name: p.full_name || "",
          email: p.email || "",
          is_verified: !!p.is_verified,
          verification_status: p.verification_status || (p.is_verified ? "VERIFIED" : "DRAFT"),
          verification_notes: p.verification_notes || null,
          tenth_percentage: p.tenth_percentage ?? (p.academic_record?.tenth_percentage ?? null),
          twelfth_percentage: p.twelfth_percentage ?? (p.academic_record?.twelfth_percentage ?? null),
          cgpa: p.cgpa ?? (p.academic_record?.current_cgpa ?? null),
          college_percentage: p.college_percentage ?? null,
          active_backlogs: p.active_backlogs ?? (p.academic_record?.active_backlogs ?? 0),
          dead_backlogs: p.dead_backlogs ?? 0,
          department_name: p.department_name || null,
          documents: p.documents || [],
        })

        // Pick default resume if available
        const defaultRes = (p.documents || []).find((d: any) => d.is_default_resume && d.document_type === "RESUME")
        if (defaultRes) {
          setSelectedResumeId(defaultRes.id)
        } else {
          const anyRes = (p.documents || []).find((d: any) => d.document_type === "RESUME")
          if (anyRes) setSelectedResumeId(anyRes.id)
        }
      }
    } catch {
      // Profile not provisioned yet or non-student
    }
  }

  // Load Companies for creation modal
  const fetchCompanies = async () => {
    if (!isTpoOrFaculty) return
    setLoadingCompanies(true)
    try {
      const resp = await api.get<any>("/companies")
      const list = Array.isArray(resp) ? resp : resp?.items || resp?.data || []
      setPartnerCompanies(list)
      if (list.length > 0 && !formCompanyId) {
        setFormCompanyId(list[0].id)
      }
    } catch {
      setPartnerCompanies([])
    } finally {
      setLoadingCompanies(false)
    }
  }

  useEffect(() => {
    fetchDrives()
    fetchStudentProfile()
    fetchCompanies()
  }, [])

  // Auto-open creation modal if routed with initialCompanyId
  useEffect(() => {
    if (initialCompanyId && partnerCompanies.length > 0) {
      setFormCompanyId(initialCompanyId)
      setIsCreateOpen(true)
      if (onClearInitialCompany) onClearInitialCompany()
    }
  }, [initialCompanyId, partnerCompanies])

  // Eligibility Evaluation helper
  const evaluateEligibility = (drive: DriveCardItem) => {
    if (!studentProfile) {
      return {
        status: "VERIFICATION_PENDING",
        isEligible: false,
        reasons: ["Profile not loaded"],
      }
    }

    if (studentProfile.verification_status !== "VERIFIED") {
      return {
        status: "VERIFICATION_PENDING",
        isEligible: false,
        reasons: [
          studentProfile.verification_status === "SUBMITTED"
            ? "Your marksheets are currently under review by the Placement Cell."
            : studentProfile.verification_status === "CHANGES_REQUESTED"
            ? `Changes requested: ${studentProfile.verification_notes || "Please re-upload marksheet."}`
            : "10th, 12th, and College marksheets must be verified and approved by the TPO before you can apply.",
        ],
      }
    }

    const reasons: string[] = []
    const tenth = Number(studentProfile.tenth_percentage ?? 0)
    const twelfth = Number(studentProfile.twelfth_percentage ?? studentProfile.diploma_percentage ?? 0)
    const cgpa = Number(studentProfile.cgpa ?? 0)
    const backlogs = Number(studentProfile.active_backlogs ?? 0)

    if (drive.min_tenth_percentage !== null && drive.min_tenth_percentage !== undefined && tenth < Number(drive.min_tenth_percentage)) {
      reasons.push(`10th standard requires min ${drive.min_tenth_percentage}% (you have ${tenth}%)`)
    }
    if (drive.min_twelfth_percentage !== null && drive.min_twelfth_percentage !== undefined && twelfth < Number(drive.min_twelfth_percentage)) {
      reasons.push(`12th standard requires min ${drive.min_twelfth_percentage}% (you have ${twelfth}%)`)
    }
    if (drive.min_cgpa !== null && drive.min_cgpa !== undefined && cgpa < Number(drive.min_cgpa)) {
      reasons.push(`Min College CGPA required is ${drive.min_cgpa} (you have ${cgpa})`)
    }
    if (drive.max_active_backlogs !== null && drive.max_active_backlogs !== undefined && backlogs > Number(drive.max_active_backlogs)) {
      reasons.push(`Max allowed active backlogs is ${drive.max_active_backlogs} (you have ${backlogs})`)
    }

    if (reasons.length > 0) {
      return {
        status: "NOT_ELIGIBLE",
        isEligible: false,
        reasons,
      }
    }

    return {
      status: "ELIGIBLE",
      isEligible: true,
      reasons: ["You satisfy all academic cutoff criteria."],
    }
  }

  // Handle Student Apply
  const handleApply = async () => {
    if (!selectedDrive) return

    const elig = evaluateEligibility(selectedDrive)
    if (!elig.isEligible) {
      setAppFeedback({
        type: "error",
        msg: `Cannot apply: You do not meet the drive eligibility criteria (${elig.reasons.join("; ")})`,
      })
      return
    }

    // If drive has multiple roles, ensure a role is explicitly picked
    if (selectedDrive.positions && selectedDrive.positions.length > 1 && !selectedApplyRoleId) {
      setAppFeedback({
        type: "error",
        msg: "Please select which role you are applying for.",
      })
      return
    }

    const positionIdToApply =
      selectedApplyRoleId ||
      (selectedDrive.positions && selectedDrive.positions.length === 1 ? selectedDrive.positions[0].id : undefined)

    if (studentProfile?.verification_status !== "VERIFIED") {
      setAppFeedback({
        type: "error",
        msg: "Cannot apply: Your profile and marksheets must be approved and locked by the TPO or Student Coordinator first.",
      })
      return
    }

    if (!agreedToTerms) {
      setAppFeedback({ type: "error", msg: "Please confirm that your profile details and marks are accurate." })
      return
    }

    if (selectedDrive.bond_required && !agreedToBond) {
      setAppFeedback({ type: "error", msg: "Please agree to the service agreement / bond requirements." })
      return
    }

    setSubmittingApp(true)
    setAppFeedback(null)

    try {
      const payload: any = {
        drive_id: selectedDrive.id,
        resume_document_id: selectedResumeId || undefined,
        job_position_id: positionIdToApply,
        details_acknowledged: agreedToTerms,
        bond_acknowledged: agreedToBond,
      }

      await api.post(`/drives/${selectedDrive.id}/apply`, payload)
      setAppFeedback({ type: "success", msg: "Application submitted successfully! Good luck with the drive." })
      await fetchDrives()
      setTimeout(() => {
        setIsApplyModalOpen(false)
        setAppFeedback(null)
      }, 1500)
    } catch (err: any) {
      const errMsg = err?.message || "Failed to submit application. Please check your eligibility."
      setAppFeedback({ type: "error", msg: errMsg })
    } finally {
      setSubmittingApp(false)
    }
  }

  // Export Applicants CSV
  const handleExportCsv = async (driveId: number, code: string) => {
    try {
      const token = localStorage.getItem("campusdrive_token")
      const resp = await fetch(`/api/v1/drives/${driveId}/export-applicants-csv`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!resp.ok) throw new Error("Export failed")
      const blob = await resp.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = `${code}_applicants.csv`
      a.click()
    } catch (err: any) {
      alert(`Export failed: ${err.message}`)
    }
  }

  // Export Resumes ZIP
  const handleExportResumesZip = async (driveId: number, code: string) => {
    try {
      const token = localStorage.getItem("campusdrive_token")
      const resp = await fetch(`/api/v1/drives/${driveId}/export-resumes-zip`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!resp.ok) throw new Error("Resume ZIP export failed")
      const blob = await resp.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = `${code}_resumes.zip`
      a.click()
    } catch (err: any) {
      alert(`ZIP export failed: ${err.message}`)
    }
  }

  // Upload Shortlist or Round Results Sheet
  const handleUploadCompanySheet = async () => {
    if (!selectedDrive || !sheetFile) return
    setUploadingSheet(true)
    try {
      const formData = new FormData()
      formData.append("file", sheetFile)

      const endpoint =
        sheetType === "SHORTLIST"
          ? `/drives/${selectedDrive.id}/upload-shortlist-sheet`
          : `/drives/${selectedDrive.id}/upload-round-results-sheet?round_name=${encodeURIComponent(sheetRoundName)}`

      const resp = await api.post<any>(endpoint, formData)
      const summary = resp?.data?.summary
      let msg = resp?.message || "Company result sheet uploaded and processed successfully!"
      if (summary) {
        msg += `\n- Valid/Updated candidates: ${summary.valid_count || 0}\n- Already in status: ${summary.skipped_count || 0}\n- Errors: ${summary.error_count || 0}`
      }
      alert(msg)
      setIsUploadSheetModalOpen(false)
      setSheetFile(null)
      fetchDrives()
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.response?.data?.message || err.message
      alert(`Sheet upload failed: ${detail}`)
    } finally {
      setUploadingSheet(false)
    }
  }

  // Helper to download sample shortlist CSV template
  const handleDownloadSampleSheet = () => {
    const csvContent =
      sheetType === "SHORTLIST"
        ? "Roll Number,Status\nEN23CS301,SHORTLISTED\nEN23CS117,SHORTLISTED\n"
        : "Roll Number,Status,Score\nEN23CS301,PASSED,85.5\nEN23CS117,PASSED,92.0\n"
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = sheetType === "SHORTLIST" ? "sample_shortlist_template.csv" : "sample_round_results_template.csv"
    link.click()
    URL.revokeObjectURL(url)
  }

  // Upload Drive PDF Document
  const handleUploadDriveDoc = async () => {
    if (!selectedDrive || !docFile) return
    setUploadingDoc(true)
    try {
      const formData = new FormData()
      formData.append("file", docFile)
      formData.append("document_kind", docKind)
      formData.append("title", docTitle || docFile.name)

      await api.post(`/drives/${selectedDrive.id}/documents`, formData)
      alert("Document attached to drive successfully!")
      setIsUploadDocModalOpen(false)
      setDocFile(null)
      setDocTitle("")
      fetchDrives()
    } catch (err: any) {
      alert(`Document upload failed: ${err.message}`)
    } finally {
      setUploadingDoc(false)
    }
  }

  // Multi-Role helper handlers for TPO Drive Creation
  const handleAddRole = () => {
    setFormRoles((prev) => [...prev, createEmptyRole()])
  }

  const handleRemoveRole = (index: number) => {
    if (formRoles.length <= 1) return
    setFormRoles((prev) => prev.filter((_, i) => i !== index))
  }

  const handleUpdateRole = (index: number, field: string, value: any) => {
    setFormRoles((prev) => {
      const copy = [...prev]
      copy[index] = { ...copy[index], [field]: value }
      return copy
    })
  }

  // Create Drive Handler (TPO / Faculty)
  const handleCreateDrive = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!formCompanyId) {
      alert("Please select a partner company.")
      return
    }

    if (!formTitle.trim()) {
      alert("Please enter a drive title.")
      return
    }

    if (!formDeadline) {
      alert("Please specify the registration deadline.")
      return
    }

    // Validate roles: at least 1 role with a valid title
    const validRoles = formRoles.filter((r) => r.title && r.title.trim().length > 0)
    if (validRoles.length === 0) {
      alert("Please enter at least one job role with a title.")
      return
    }

    setSubmittingDrive(true)
    try {
      const payload = {
        company_id: Number(formCompanyId),
        title: formTitle.trim(),
        drive_code: formDriveCode.trim().toUpperCase() || undefined,
        subtitle: formSubtitle.trim() || "CAMPUS RECRUITMENT",
        drive_mode: formDriveMode,
        tier: formTier,
        deadline: new Date(formDeadline).toISOString(),
        withdrawal_deadline: formWithdrawalDeadline ? new Date(formWithdrawalDeadline).toISOString() : null,
        company_overview: formCompanyOverview.trim() || undefined,
        selection_process: formSelectionProcess.trim() || undefined,
        other_terms: formJobDescription.trim() || undefined,
        min_tenth_percentage: formMinTenth ? parseFloat(formMinTenth) : undefined,
        min_twelfth_percentage: formMinTwelfth ? parseFloat(formMinTwelfth) : undefined,
        min_cgpa: formMinCgpa ? parseFloat(formMinCgpa) : undefined,
        max_active_backlogs: formMaxBacklogs !== "" ? parseInt(formMaxBacklogs, 10) : undefined,
        bond_required: formBondRequired,
        bond_duration_text: formBondRequired ? formBondDurationText.trim() : undefined,
        bond_amount_text: formBondRequired ? formBondAmountText.trim() : undefined,
        bond_details: formBondRequired ? formBondDetails.trim() : undefined,
        positions: validRoles.map((r) => ({
          role_title: r.title.trim(),
          job_type: r.job_type || "FULL_TIME",
          location: r.location?.trim() || undefined,
          ctc_display: r.ctc_display?.trim() || undefined,
          openings: r.openings ? parseInt(r.openings, 10) : undefined,
          joining_date_text: r.joining_date_text?.trim() || undefined,
          description: r.description?.trim() || "Standard job responsibilities and requirements.",
          required_skills: typeof r.required_skills === "string"
            ? r.required_skills.split(",").map((s: string) => s.trim()).filter(Boolean)
            : Array.isArray(r.required_skills)
            ? r.required_skills
            : [],
        })),
      }

      const resp: any = await api.post("/drives", payload)
      const createdDrive = resp?.data || resp

      // Automatically attach Job Description (JD) PDF brochure if uploaded during creation
      if (formJdFile && createdDrive?.id) {
        try {
          const docFormData = new FormData()
          docFormData.append("file", formJdFile)
          docFormData.append("document_kind", "JD_BROCHURE")
          docFormData.append("title", formJdFile.name || "Job Description Brochure")
          await api.post(`/drives/${createdDrive.id}/documents`, docFormData)
        } catch (docErr: any) {
          console.error("Failed to attach JD PDF document:", docErr)
          alert(`Drive created, but JD document upload had an issue: ${docErr.message}`)
        }
      }

      alert("Campus recruitment drive created and published successfully!")
      setIsCreateOpen(false)

      // Reset form to blank
      setFormTitle("")
      setFormDriveCode("")
      setFormSubtitle("")
      setFormDeadline("")
      setFormWithdrawalDeadline("")
      setFormJobDescription("")
      setFormCompanyOverview("")
      setFormSelectionProcess("")
      setFormMinTenth("")
      setFormMinTwelfth("")
      setFormMinCgpa("")
      setFormMaxBacklogs("")
      setFormBondRequired(false)
      setFormBondDurationText("")
      setFormBondAmountText("")
      setFormBondDetails("")
      setFormRoles([createEmptyRole()])
      setFormJdFile(null)

      fetchDrives()
    } catch (err: any) {
      alert(`Drive creation failed: ${err.message}`)
    } finally {
      setSubmittingDrive(false)
    }
  }

  // Open Edit Drive Modal pre-populated with selectedDrive
  const handleOpenEditModal = (drive: DriveCardItem) => {
    setFormCompanyId(drive.company_id || 0)
    setFormTitle(drive.title || "")
    setFormDriveCode(drive.drive_code || "")
    setFormSubtitle(drive.subtitle || "")
    setFormDriveMode(drive.drive_mode || "On Campus")
    setFormTier(drive.tier || "Regular")

    if (drive.deadline) {
      try {
        const d = new Date(drive.deadline)
        const localIso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
        setFormDeadline(localIso)
      } catch {
        setFormDeadline("")
      }
    } else {
      setFormDeadline("")
    }

    if (drive.withdrawal_deadline) {
      try {
        const d = new Date(drive.withdrawal_deadline)
        const localIso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
        setFormWithdrawalDeadline(localIso)
      } catch {
        setFormWithdrawalDeadline("")
      }
    } else {
      setFormWithdrawalDeadline("")
    }

    setFormCompanyOverview(drive.company_overview || "")
    setFormSelectionProcess(drive.selection_process || "")
    setFormJobDescription("")
    setFormJdFile(null)
    setFormMinTenth(drive.min_tenth_percentage != null ? String(drive.min_tenth_percentage) : "")
    setFormMinTwelfth(drive.min_twelfth_percentage != null ? String(drive.min_twelfth_percentage) : "")
    setFormMinCgpa(drive.min_cgpa != null ? String(drive.min_cgpa) : "")
    setFormMaxBacklogs(drive.max_active_backlogs != null ? String(drive.max_active_backlogs) : "")
    setFormBondRequired(!!drive.bond_required)
    setFormBondDurationText(drive.bond_duration_text || "")
    setFormBondAmountText(drive.bond_amount_text || "")
    setFormBondDetails(drive.bond_details || "")

    if (drive.positions && drive.positions.length > 0) {
      setFormRoles(
        drive.positions.map((p) => ({
          id: p.id,
          title: p.title || "",
          job_type: p.job_type || "Full Time",
          location: p.location || "",
          ctc_display: p.ctc_display || "",
          openings: p.openings != null ? String(p.openings) : "",
          joining_date_text: p.joining_date_text || "",
          description: p.description || "",
          required_skills: Array.isArray(p.required_skills) ? p.required_skills.join(", ") : (p.required_skills || ""),
        }))
      )
    } else {
      setFormRoles([createEmptyRole()])
    }

    setIsEditOpen(true)
  }

  // Handle Update Drive (PUT /drives/:id)
  const handleUpdateDrive = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedDrive) return

    if (!formTitle.trim()) {
      alert("Please enter a drive title.")
      return
    }

    setSubmittingDrive(true)
    try {
      const validRoles = formRoles.filter((r) => r.title.trim().length > 0)
      const payload: any = {
        title: formTitle.trim(),
        subtitle: formSubtitle.trim() || undefined,
        drive_mode: formDriveMode,
        application_deadline: formDeadline ? new Date(formDeadline).toISOString() : undefined,
        registration_deadline: formDeadline ? new Date(formDeadline).toISOString() : undefined,
        withdrawal_deadline: formWithdrawalDeadline ? new Date(formWithdrawalDeadline).toISOString() : null,
        company_overview: formCompanyOverview.trim() || undefined,
        selection_process: formSelectionProcess.trim() || undefined,
        other_terms: formJobDescription.trim() || undefined,
        min_tenth_percentage: formMinTenth ? parseFloat(formMinTenth) : null,
        min_twelfth_percentage: formMinTwelfth ? parseFloat(formMinTwelfth) : null,
        min_cgpa: formMinCgpa ? parseFloat(formMinCgpa) : null,
        max_active_backlogs: formMaxBacklogs !== "" ? parseInt(formMaxBacklogs, 10) : null,
        bond_required: formBondRequired,
        bond_duration_text: formBondRequired ? formBondDurationText.trim() : null,
        bond_amount_text: formBondRequired ? formBondAmountText.trim() : null,
        bond_details: formBondRequired ? formBondDetails.trim() : null,
        positions: validRoles.map((r) => ({
          id: r.id || undefined,
          role_title: r.title.trim(),
          job_type: r.job_type || "FULL_TIME",
          location: r.location?.trim() || undefined,
          ctc_display: r.ctc_display?.trim() || undefined,
          openings: r.openings ? parseInt(r.openings, 10) : undefined,
          joining_date_text: r.joining_date_text?.trim() || undefined,
          description: r.description?.trim() || "Standard specifications.",
          required_skills: typeof r.required_skills === "string"
            ? r.required_skills.split(",").map((s: string) => s.trim()).filter(Boolean)
            : Array.isArray(r.required_skills)
            ? r.required_skills
            : [],
        })),
      }

      await api.put(`/drives/${selectedDrive.id}`, payload)

      if (formJdFile) {
        try {
          const docFormData = new FormData()
          docFormData.append("file", formJdFile)
          docFormData.append("document_kind", "JD_BROCHURE")
          docFormData.append("title", formJdFile.name || "Job Description Brochure")
          await api.post(`/drives/${selectedDrive.id}/documents`, docFormData)
        } catch (docErr: any) {
          console.error("Failed to attach JD document:", docErr)
        }
      }

      alert("Placement drive specifications updated successfully!")
      setIsEditOpen(false)
      await fetchDrives()
    } catch (err: any) {
      alert(err.message || "Failed to update placement drive.")
    } finally {
      setSubmittingDrive(false)
    }
  }

  // Open Quick Change Registration Date Modal
  const handleOpenChangeDateModal = (drive: DriveCardItem) => {
    if (drive.deadline) {
      try {
        const d = new Date(drive.deadline)
        const localIso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
        setNewDeadlineDate(localIso)
      } catch {
        setNewDeadlineDate("")
      }
    } else {
      setNewDeadlineDate("")
    }
    setIsChangeDateOpen(true)
  }

  // Change Registration Date Handler
  const handleChangeRegistrationDate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedDrive || !newDeadlineDate) return

    setActionLoading(true)
    try {
      const iso = new Date(newDeadlineDate).toISOString()
      await api.put(`/drives/${selectedDrive.id}`, {
        registration_deadline: iso,
        application_deadline: iso,
      })
      alert("Registration deadline updated successfully!")
      setIsChangeDateOpen(false)
      await fetchDrives()
    } catch (err: any) {
      alert(err.message || "Failed to update registration deadline.")
    } finally {
      setActionLoading(false)
    }
  }

  // Close Registration Handler
  const handleCloseRegistration = async (driveId: number) => {
    if (!window.confirm("Are you sure you want to close registrations for this placement drive? Students will no longer be able to apply.")) {
      return
    }
    setActionLoading(true)
    try {
      await api.post(`/drives/${driveId}/close-registration`, {})
      alert("Registrations have been closed.")
      await fetchDrives()
    } catch (err: any) {
      alert(err.message || "Failed to close registrations.")
    } finally {
      setActionLoading(false)
    }
  }

  // Reopen Registration Handler
  const handleReopenRegistration = async (driveId: number) => {
    if (!window.confirm("Are you sure you want to reopen candidate registrations for this placement drive?")) {
      return
    }
    setActionLoading(true)
    try {
      await api.post(`/drives/${driveId}/reopen-registration`, {})
      alert("Registrations have been reopened.")
      await fetchDrives()
    } catch (err: any) {
      alert(err.message || "Failed to reopen registrations.")
    } finally {
      setActionLoading(false)
    }
  }

  // Start Recruitment Process (Move to In Progress) Handler
  const handleStartProcess = async (driveId: number) => {
    if (!window.confirm("Start recruitment process for this drive? This will move the drive to IN PROGRESS (rounds underway).")) {
      return
    }
    setActionLoading(true)
    try {
      await api.post(`/drives/${driveId}/start-progress`, {})
      alert("Recruitment process started. Drive is now IN PROGRESS.")
      await fetchDrives()
    } catch (err: any) {
      try {
        await api.post(`/drives/${driveId}/transition`, { action: "START_PROGRESS" })
        alert("Recruitment process started. Drive is now IN PROGRESS.")
        await fetchDrives()
      } catch (fallbackErr: any) {
        alert(fallbackErr.message || err.message || "Failed to start recruitment process.")
      }
    } finally {
      setActionLoading(false)
    }
  }

  // Cancel Placement Process Handler
  const handleCancelDrive = async (driveId: number, companyName: string) => {
    const confirmation = window.prompt(
      `CAUTION: Are you sure you want to cancel the placement process for ${companyName}?\n\nThis will mark the drive as CANCELLED and stop all further candidate selection.\n\nType CANCEL below to confirm:`
    )
    if (confirmation !== "CANCEL") {
      return
    }
    setActionLoading(true)
    try {
      await api.post(`/drives/${driveId}/cancel`, {})
      alert(`The placement process for ${companyName} has been cancelled.`)
      await fetchDrives()
    } catch (err: any) {
      alert(err.message || "Failed to cancel placement process.")
    } finally {
      setActionLoading(false)
    }
  }

  const statusOptions = [
    { value: "ALL", label: "All Status" },
    { value: "ACTIVE", label: "Active" },
    { value: "IN_PROGRESS", label: "Rounds in Progress" },
    { value: "REGISTRATION_CLOSED", label: "Registrations Closed" },
    { value: "COMPLETED", label: "Completed" },
    ...(isTpoOrFaculty ? [{ value: "DRAFT", label: "Drafts" }, { value: "CANCELLED", label: "Cancelled" }] : []),
  ]

  // Status Display Formatter helper
  const formatDriveStatus = (status?: string | null): string => {
    if (!status) return "ACTIVE"
    switch (status.toUpperCase()) {
      case "PUBLISHED":
      case "ACTIVE":
        return "ACTIVE"
      case "REGISTRATION_CLOSED":
      case "CLOSED":
        return "REGISTRATION CLOSED"
      case "IN_PROGRESS":
        return "IN PROGRESS"
      case "COMPLETED":
        return "COMPLETED"
      case "CANCELLED":
        return "CANCELLED"
      case "DRAFT":
        return "DRAFT"
      default:
        return status
    }
  }

  // Status Badge color style helper
  const getDriveStatusBadgeStyle = (status?: string | null): string => {
    const s = status?.toUpperCase() || "ACTIVE"
    if (s === "PUBLISHED" || s === "ACTIVE") {
      return "bg-[#EEF2FF] text-[#2E5BFF] border-[#BFDBFE]"
    }
    if (s === "IN_PROGRESS") {
      return "bg-[#F5F3FF] text-[#7C3AED] border-[#DDD6FE]"
    }
    if (s === "REGISTRATION_CLOSED" || s === "CLOSED") {
      return "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]"
    }
    if (s === "COMPLETED") {
      return "bg-[#ECFDF5] text-[#047857] border-[#A7F3D0]"
    }
    if (s === "CANCELLED") {
      return "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]"
    }
    return "bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]"
  }

  // Filtering
  const filteredDrives = drives.filter((d) => {
    const matchesSearch =
      d.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      d.company_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      d.drive_code.toLowerCase().includes(searchTerm.toLowerCase())
    const matchesTier = selectedTier === "ALL" || d.tier === selectedTier
    const matchesStatus =
      selectedStatus === "ALL" ||
      d.status === selectedStatus ||
      (selectedStatus === "ACTIVE" && (d.status === "ACTIVE" || d.status === "PUBLISHED")) ||
      (selectedStatus === "PUBLISHED" && (d.status === "ACTIVE" || d.status === "PUBLISHED")) ||
      (selectedStatus === "REGISTRATION_CLOSED" && (d.status === "REGISTRATION_CLOSED" || d.status === "CLOSED")) ||
      (selectedStatus === "IN_PROGRESS" && d.status === "IN_PROGRESS")

    if (isStudent) {
      if (studentTab === "APPLICATIONS") return d.is_applied && matchesSearch
      if (studentTab === "OFFERS") return d.application_status === "OFFERED" && matchesSearch
    }

    return matchesSearch && matchesTier && matchesStatus
  })

  // Format date relative or human readable
  const formatTimeAgo = (dateStr?: string) => {
    if (!dateStr) return "Recently"
    const diff = Date.now() - new Date(dateStr).getTime()
    const days = Math.floor(diff / (1000 * 60 * 60 * 24))
    if (days <= 0) return "Today"
    if (days === 1) return "1 day ago"
    return `${days} days ago`
  }

  const formatDeadline = (dateStr?: string) => {
    if (!dateStr) return "No deadline specified"
    const d = new Date(dateStr)
    const isPast = d.getTime() < Date.now()
    const formatted = d.toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    })
    return isPast ? `Registrations closed on ${formatted}` : `Registrations open till ${formatted}`
  }

  // =========================================================================
  // VIEW: CAMPUS DRIVE DETAIL VIEW
  // =========================================================================
  if (selectedDrive) {
    const activePosition = selectedDrive.positions?.[activeRoleIndex] || selectedDrive.positions?.[0]
    const eligibility = evaluateEligibility(selectedDrive)
    const isPastDeadline = new Date(selectedDrive.deadline).getTime() < Date.now()

    return (
      <div className="space-y-6 pb-24">
        {/* Navigation Breadcrumb / Back button */}
        <button
          onClick={() => setSelectedDrive(null)}
          className="inline-flex items-center gap-2 text-xs font-semibold text-[#6B6E8C] hover:text-[#141632] transition-colors cursor-pointer group"
        >
          <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-1" />
          <span>Back to Opportunities Feed</span>
        </button>

        {/* Sticky Drive Header Card */}
        {/* Cancellation Alert Banner */}
        {selectedDrive.status === "CANCELLED" && (
          <div className="bg-[#FEE2E2] border border-[#FECACA] rounded-3xl p-5 flex items-center gap-3.5 text-xs text-[#B91C1C] shadow-xs">
            <Ban className="w-6 h-6 shrink-0 text-[#DC2626]" />
            <div>
              <div className="font-bold text-sm text-[#991B1B]">Placement Process Cancelled</div>
              <div className="text-[11px] text-[#DC2626] mt-0.5">
                The placement process for {selectedDrive.company_name} has been cancelled by the Placement Cell. Registrations and evaluations are suspended.
              </div>
            </div>
          </div>
        )}

        {/* DRIVE HEADER CARD */}
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-[#2E5BFF]/10 to-[#8B5CF6]/10 border border-[#EEEDF5] flex items-center justify-center shrink-0">
                {selectedDrive.company_logo_url ? (
                  <img src={selectedDrive.company_logo_url} alt="" className="w-10 h-10 object-contain rounded-xl" />
                ) : (
                  <Building2 className="w-7 h-7 text-[#2E5BFF]" />
                )}
              </div>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 className="text-xl font-bold text-[#141632]">{selectedDrive.company_name}</h1>
                  <span className="text-[11px] font-bold tracking-wider px-2.5 py-0.5 rounded-full bg-[#EEF2FF] text-[#2E5BFF] uppercase">
                    {selectedDrive.subtitle || "CAMPUS DRIVE"}
                  </span>
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-[#F7F6FB] text-[#6B6E8C] border border-[#EEEDF5]">
                    {selectedDrive.drive_code}
                  </span>
                  <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${getDriveStatusBadgeStyle(selectedDrive.status)}`}>
                    {formatDriveStatus(selectedDrive.status)}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-[#6B6E8C] mt-1">
                  <span>{selectedDrive.drive_mode || "On Campus"}</span>
                  <span>•</span>
                  <span>Posted {formatTimeAgo(selectedDrive.created_at)}</span>
                  <span>•</span>
                  <span>{selectedDrive.tier} Recruitment</span>
                </div>
              </div>
            </div>

            {/* Quick Action Toolbar (JD PDF Viewer & TPO Authority Tools) */}
            <div className="flex items-center gap-2 flex-wrap">
              {(() => {
                const jdDoc = (selectedDrive.documents || []).find((d) => d.document_kind === "JD_BROCHURE") || selectedDrive.documents?.[0]
                if (!jdDoc) return null
                return (
                  <a
                    href={`/api/v1/drives/${selectedDrive.id}/documents/${jdDoc.id}/download?token=${encodeURIComponent(authToken)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#2E5BFF] text-xs font-bold transition-colors shadow-2xs border border-[#BFDBFE]"
                    title="Open official Job Description PDF brochure"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    <span>View JD (PDF)</span>
                  </a>
                )
              })()}

              {isTpoOrFaculty && (
                <>
                  <button
                    onClick={() => handleOpenEditModal(selectedDrive)}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-bold text-[#141632] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Edit Everything in this Placement Drive (Deadlines, Roles, Cutoffs, Bond, Details)"
                  >
                    <Edit3 className="w-3.5 h-3.5 text-[#2E5BFF]" />
                    <span>Edit Drive</span>
                  </button>

                  <button
                    onClick={() => handleOpenChangeDateModal(selectedDrive)}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Change or Extend Registration Deadline"
                  >
                    <Calendar className="w-3.5 h-3.5 text-[#8B5CF6]" />
                    <span>Change Date</span>
                  </button>

                  <button
                    onClick={() => setIsRoundsModalOpen(true)}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-bold text-[#141632] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Manage Recruitment Rounds, Schedule, Venues, and Instructions"
                  >
                    <ListOrdered className="w-3.5 h-3.5 text-[#2E5BFF]" />
                    <span>Manage Rounds</span>
                  </button>

                  <button
                    onClick={() => {
                      if (onNavigateToAttendance && selectedDrive) {
                        onNavigateToAttendance(selectedDrive.id)
                      }
                    }}
                    className="px-3 py-1.5 rounded-xl border border-[#10B981]/30 bg-[#ECFDF5] hover:bg-[#10B981] hover:text-white text-xs font-bold text-[#065F46] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Open Round Attendance Cockpit for this drive"
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    <span>Take Attendance</span>
                  </button>

                  {selectedDrive.status === "PUBLISHED" || selectedDrive.status === "ACTIVE" ? (
                    <button
                      onClick={() => handleCloseRegistration(selectedDrive.id)}
                      disabled={actionLoading}
                      className="px-3 py-1.5 rounded-xl border border-[#FDE68A] bg-[#FEF3C7] hover:bg-[#FDE68A] text-xs font-semibold text-[#B45309] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                      title="Close Student Registrations"
                    >
                      <Lock className="w-3.5 h-3.5" />
                      <span>Close Registration</span>
                    </button>
                  ) : selectedDrive.status === "REGISTRATION_CLOSED" ? (
                    <button
                      onClick={() => handleReopenRegistration(selectedDrive.id)}
                      disabled={actionLoading}
                      className="px-3 py-1.5 rounded-xl border border-[#A7F3D0] bg-[#D1FAE5] hover:bg-[#A7F3D0] text-xs font-semibold text-[#047857] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                      title="Reopen Student Registrations"
                    >
                      <Unlock className="w-3.5 h-3.5" />
                      <span>Reopen Registration</span>
                    </button>
                  ) : null}

                  {selectedDrive.status !== "IN_PROGRESS" && selectedDrive.status !== "COMPLETED" && selectedDrive.status !== "CANCELLED" && (
                    <button
                      onClick={() => handleStartProcess(selectedDrive.id)}
                      disabled={actionLoading}
                      className="px-3 py-1.5 rounded-xl border border-[#C4B5FD] bg-[#F5F3FF] hover:bg-[#EDE9FE] text-xs font-bold text-[#6D28D9] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                      title="Move drive status to In Progress (Recruitment rounds underway)"
                    >
                      <PlayCircle className="w-3.5 h-3.5" />
                      <span>Start Process</span>
                    </button>
                  )}

                  {selectedDrive.status !== "CANCELLED" && (
                    <button
                      onClick={() => handleCancelDrive(selectedDrive.id, selectedDrive.company_name)}
                      disabled={actionLoading}
                      className="px-3 py-1.5 rounded-xl border border-[#FECACA] bg-[#FEE2E2] hover:bg-[#FCA5A5] text-xs font-bold text-[#B91C1C] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                      title="Cancel the Placement Process for this Company"
                    >
                      <Ban className="w-3.5 h-3.5" />
                      <span>Cancel Process</span>
                    </button>
                  )}

                  <button
                    onClick={() => handleExportCsv(selectedDrive.id, selectedDrive.drive_code)}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Export Registered Applicants to CSV"
                  >
                    <Download className="w-3.5 h-3.5 text-[#2E5BFF]" />
                    <span>Export CSV</span>
                  </button>
                  <button
                    onClick={() => handleExportResumesZip(selectedDrive.id, selectedDrive.drive_code)}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Download All Applicant Resumes in ZIP archive"
                  >
                    <FileText className="w-3.5 h-3.5 text-[#8B5CF6]" />
                    <span>Resumes ZIP</span>
                  </button>
                  <button
                    onClick={() => {
                      setSheetType("SHORTLIST")
                      setIsUploadSheetModalOpen(true)
                    }}
                    className="px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white hover:bg-[#F7F6FB] text-xs font-semibold text-[#3A3D5C] flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer"
                    title="Upload initial candidate shortlist sheet to progress applicants to rounds"
                  >
                    <FileSpreadsheet className="w-3.5 h-3.5 text-[#2E5BFF]" />
                    <span>Upload Shortlist</span>
                  </button>
                  <button
                    onClick={() => setIsUploadDocModalOpen(true)}
                    className="p-1.5 rounded-xl border border-[#EEEDF5] hover:bg-[#F7F6FB] text-[#3A3D5C] transition-colors cursor-pointer"
                    title="Attach Drive Document / Brochure"
                  >
                    <Paperclip className="w-4 h-4 text-[#6B6E8C]" />
                  </button>
                </>
              )}
            </div>
          </div>

          {/* Horizontal Role Switcher Tabs (For Multi-Role Drives) */}
          {selectedDrive.positions && selectedDrive.positions.length > 0 && (
            <div className="mt-6 pt-4 border-t border-[#EEEDF5]">
              <div className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider mb-2">
                Available Positions & Tracks ({selectedDrive.positions.length})
              </div>
              <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
                {selectedDrive.positions.map((pos, idx) => {
                  const isActive = idx === activeRoleIndex
                  return (
                    <button
                      key={pos.id || idx}
                      onClick={() => setActiveRoleIndex(idx)}
                      className={`px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all cursor-pointer flex items-center gap-2 ${
                        isActive
                          ? "bg-[#141632] text-white shadow-xs"
                          : "bg-[#F7F6FB] text-[#6B6E8C] hover:text-[#141632] hover:bg-[#EEEDF5]"
                      }`}
                    >
                      <span>{pos.title}</span>
                      {pos.openings ? (
                        <span
                          className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                            isActive ? "bg-white/20 text-white" : "bg-[#EEEDF5] text-[#3A3D5C]"
                          }`}
                        >
                          {pos.openings} open
                        </span>
                      ) : null}
                    </button>
                  )
                })}
              </div>
            </div>
          )}
        </div>

        {/* Role Overview Metadata Pills */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
          <div className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold text-[#6B6E8C] uppercase tracking-wider block">Drive Mode</span>
            <div className="flex items-center gap-1.5 mt-1 font-bold text-xs text-[#141632]">
              <span className="w-2 h-2 rounded-full bg-[#10B981]"></span>
              <span>{selectedDrive.drive_mode || "On Campus"}</span>
            </div>
          </div>
          <div className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold text-[#6B6E8C] uppercase tracking-wider block">Employment Type</span>
            <div className="font-bold text-xs text-[#141632] mt-1 truncate">
              {activePosition?.job_type || "Full Time"}
            </div>
          </div>
          <div className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold text-[#6B6E8C] uppercase tracking-wider block">Location</span>
            <div className="font-bold text-xs text-[#141632] mt-1 truncate">
              {activePosition?.location || selectedDrive.locations}
            </div>
          </div>
          <div className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold text-[#6B6E8C] uppercase tracking-wider block">Cost to Company</span>
            <div className="font-bold text-xs text-[#2E5BFF] mt-1 truncate">
              {activePosition?.ctc_display || selectedDrive.ctc_range}
            </div>
          </div>
          <div className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold text-[#6B6E8C] uppercase tracking-wider block">Expected Joining</span>
            <div className="font-bold text-xs text-[#141632] mt-1 truncate">
              {activePosition?.joining_date_text || "Q1 2027"}
            </div>
          </div>
        </div>

        {/* Grid Layout: Main Role Details + Side Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Left Column (2 Cols) */}
          <div className="lg:col-span-2 space-y-6">
            {/* About the Role */}
            <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
                <Briefcase className="w-4 h-4 text-[#2E5BFF]" />
                <h2 className="text-sm font-bold text-[#141632]">About the Role — {activePosition?.title}</h2>
              </div>
              <p className="text-xs text-[#3A3D5C] leading-relaxed whitespace-pre-line">
                {activePosition?.description ||
                  "Candidates will work on enterprise grade mission-critical architectures, collaborate with cross-functional product and engineering leads, and deliver high performance scalable software."}
              </p>

              {/* Skills Tags */}
              {activePosition?.required_skills && activePosition.required_skills.length > 0 && (
                <div className="pt-2">
                  <span className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider block mb-2">
                    Key Competencies & Technologies
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {activePosition.required_skills.map((s: string, i: number) => (
                      <span
                        key={i}
                        className="px-2.5 py-1 rounded-xl bg-[#F7F6FB] border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C]"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Components & Annexure Card (Salary Breakdown Table) */}
            <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#10B981]" />
                  <h2 className="text-sm font-bold text-[#141632]">Salary Components & Annexure Breakdown</h2>
                </div>
                <span className="text-[11px] font-semibold text-[#6B6E8C]">Currency: Indian Rupee (INR)</span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#EEEDF5] bg-[#F7F6FB] text-[#6B6E8C] font-semibold text-[11px]">
                      <th className="py-2.5 px-4 rounded-l-xl">Salary Component</th>
                      <th className="py-2.5 px-4">Monthly (Amount in INR)</th>
                      <th className="py-2.5 px-4 rounded-r-xl">Annual (Amount in INR)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEEDF5]">
                    {(activePosition?.salary_annexure || []).map((row, idx) => {
                      const isCtcRow = row.component.toLowerCase().includes("cost to company") || row.component.toLowerCase().includes("ctc")
                      return (
                        <tr
                          key={idx}
                          className={isCtcRow ? "bg-[#EEF2FF]/60 font-bold text-[#2E5BFF]" : "text-[#3A3D5C] hover:bg-[#F7F6FB]/50"}
                        >
                          <td className="py-3 px-4">{row.component}</td>
                          <td className="py-3 px-4 font-medium">{row.monthly}</td>
                          <td className="py-3 px-4 font-medium">{row.annual}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Bond Details Card */}
            <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
                <ShieldCheck className="w-4 h-4 text-[#8B5CF6]" />
                <h2 className="text-sm font-bold text-[#141632]">Bond & Service Agreement Terms</h2>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div className="p-3 bg-[#F7F6FB] rounded-2xl border border-[#EEEDF5]">
                  <span className="text-[10px] font-bold text-[#6B6E8C] uppercase tracking-wider block">Service Agreement</span>
                  <span className="font-bold text-sm text-[#141632] mt-1 block">
                    {selectedDrive.bond_required ? "YES" : "NO"}
                  </span>
                </div>
                <div className="p-3 bg-[#F7F6FB] rounded-2xl border border-[#EEEDF5]">
                  <span className="text-[10px] font-bold text-[#6B6E8C] uppercase tracking-wider block">Bond Duration</span>
                  <span className="font-semibold text-xs text-[#141632] mt-1 block">
                    {selectedDrive.bond_duration_text || (selectedDrive.bond_duration_months ? `${selectedDrive.bond_duration_months} Months` : "N/A")}
                  </span>
                </div>
                <div className="p-3 bg-[#F7F6FB] rounded-2xl border border-[#EEEDF5]">
                  <span className="text-[10px] font-bold text-[#6B6E8C] uppercase tracking-wider block">Bond Amount / Terms</span>
                  <span className="font-semibold text-xs text-[#141632] mt-1 block">
                    {selectedDrive.bond_amount_text || (selectedDrive.bond_amount ? `INR ${selectedDrive.bond_amount.toLocaleString("en-IN")}` : "N/A")}
                  </span>
                </div>
              </div>
              {selectedDrive.bond_details && (
                <p className="text-xs text-[#6B6E8C] leading-relaxed pt-1">
                  <strong>Notes:</strong> {selectedDrive.bond_details}
                </p>
              )}
            </div>

            {/* Recruitment Rounds & Schedule Timeline Stepper */}
            <StudentRoundTimeline
              driveId={selectedDrive.id}
              companyName={selectedDrive.company_name}
              isApplied={selectedDrive.is_applied}
            />
          </div>

          {/* Side Right Column (1 Col) */}
          <div className="space-y-6">
            {/* Eligible Courses & Cutoffs Card */}
            <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
                <GraduationCap className="w-4 h-4 text-[#2E5BFF]" />
                <h3 className="text-sm font-bold text-[#141632]">Eligibility & Cutoff Criteria</h3>
              </div>

              <div className="space-y-3 text-xs">
                <div className="flex justify-between items-center py-1 border-b border-[#EEEDF5]">
                  <span className="text-[#6B6E8C]">Min 10th Marks:</span>
                  <span className="font-bold text-[#141632]">
                    {selectedDrive.min_tenth_percentage !== null && selectedDrive.min_tenth_percentage !== undefined
                      ? `${selectedDrive.min_tenth_percentage}%`
                      : "No Minimum"}
                  </span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#EEEDF5]">
                  <span className="text-[#6B6E8C]">Min 12th / Diploma:</span>
                  <span className="font-bold text-[#141632]">
                    {selectedDrive.min_twelfth_percentage !== null && selectedDrive.min_twelfth_percentage !== undefined
                      ? `${selectedDrive.min_twelfth_percentage}%`
                      : "No Minimum"}
                  </span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#EEEDF5]">
                  <span className="text-[#6B6E8C]">Min College CGPA:</span>
                  <span className="font-bold text-[#2E5BFF]">
                    {selectedDrive.min_cgpa !== null && selectedDrive.min_cgpa !== undefined
                      ? `${selectedDrive.min_cgpa} CGPA`
                      : "No Minimum"}
                  </span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#EEEDF5]">
                  <span className="text-[#6B6E8C]">Max Active Backlogs:</span>
                  <span className="font-bold text-[#141632]">
                    {selectedDrive.max_active_backlogs !== null && selectedDrive.max_active_backlogs !== undefined
                      ? selectedDrive.max_active_backlogs
                      : "No Limit"}
                  </span>
                </div>
              </div>

              {/* Eligible Courses */}
              <div className="pt-2">
                <span className="text-[10px] font-bold text-[#6B6E8C] uppercase tracking-wider block mb-2">
                  Eligible Courses / Departments
                </span>
                <div className="flex flex-col gap-1.5">
                  {(selectedDrive.eligible_courses || []).map((course, i) => (
                    <div
                      key={i}
                      className="px-2.5 py-1.5 rounded-xl bg-[#F7F6FB] border border-[#EEEDF5] text-[11px] font-medium text-[#3A3D5C] flex items-center gap-2"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#10B981] shrink-0" />
                      <span>{course}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Attachments Section */}
            <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2">
                  <Paperclip className="w-4 h-4 text-[#8B5CF6]" />
                  <h3 className="text-sm font-bold text-[#141632]">
                    Attachments ({selectedDrive.documents?.length || 0})
                  </h3>
                </div>
                {isTpoOrFaculty && (
                  <button
                    onClick={() => setIsUploadDocModalOpen(true)}
                    className="text-xs font-semibold text-[#2E5BFF] hover:underline cursor-pointer"
                  >
                    + Add
                  </button>
                )}
              </div>

              {selectedDrive.documents && selectedDrive.documents.length > 0 ? (
                <div className="space-y-2">
                  {selectedDrive.documents.map((doc) => (
                    <a
                      key={doc.id}
                      href={`/api/v1/drives/${selectedDrive.id}/documents/${doc.id}/download?token=${encodeURIComponent(authToken)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center justify-between p-3 rounded-2xl border border-[#EEEDF5] bg-[#F7F6FB] hover:bg-[#EEF2FF] transition-colors group cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5 overflow-hidden">
                        <FileText className="w-4 h-4 text-[#2E5BFF] shrink-0" />
                        <div className="overflow-hidden">
                          <span className="text-xs font-semibold text-[#141632] block truncate group-hover:text-[#2E5BFF]">
                            {doc.title || doc.file_name}
                          </span>
                          <span className="text-[10px] text-[#6B6E8C] block uppercase">{doc.document_kind}</span>
                        </div>
                      </div>
                      <Download className="w-3.5 h-3.5 text-[#6B6E8C] group-hover:text-[#2E5BFF] shrink-0" />
                    </a>
                  ))}
                </div>
              ) : (
                <div className="text-center py-6 text-xs text-[#6B6E8C]">
                  <FileText className="w-8 h-8 text-[#EEEDF5] mx-auto mb-1.5" />
                  <span>No PDF brochures attached yet.</span>
                </div>
              )}
            </div>

            {/* Selection Process Overview */}
            {selectedDrive.selection_process && (
              <div className="bg-white border border-[#EEEDF5] rounded-3xl p-6 shadow-xs space-y-3">
                <span className="text-[10px] font-bold text-[#6B6E8C] uppercase tracking-wider block">
                  Selection Procedure
                </span>
                <p className="text-xs text-[#3A3D5C] leading-relaxed">{selectedDrive.selection_process}</p>
              </div>
            )}
          </div>
        </div>

        {/* ========================================================================= */}
        {/* STICKY BOTTOM BAR: Live Eligibility & Apply Action                        */}
        {/* ========================================================================= */}
        {isStudent && (
          <div className="fixed bottom-0 left-0 right-0 z-30 bg-white/95 backdrop-blur-md border-t border-[#EEEDF5] p-4 shadow-lg">
            <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
              {/* Left Status summary */}
              <div className="flex items-center gap-3">
                {selectedDrive.status === "CANCELLED" ? (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#B91C1C] bg-[#FEE2E2] px-3 py-2 rounded-2xl border border-[#FECACA]">
                    <Ban className="w-4 h-4 shrink-0 text-[#DC2626]" />
                    <span>Placement process has been cancelled by the Placement Cell.</span>
                  </div>
                ) : selectedDrive.status === "REGISTRATION_CLOSED" || isPastDeadline ? (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#6B6E8C] bg-[#EEEDF5] px-3 py-2 rounded-2xl border border-[#E5E7EB]">
                    <Clock className="w-4 h-4 shrink-0" />
                    <span>Registrations for this placement drive have closed.</span>
                  </div>
                ) : studentProfile?.verification_status !== "VERIFIED" ? (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#B45309] bg-[#FEF3C7] px-3 py-2 rounded-2xl border border-[#FDE68A]">
                    <Lock className="w-4 h-4 shrink-0" />
                    <span>
                      {studentProfile?.verification_status === "SUBMITTED"
                        ? "Marksheets submitted. Verification pending with Placement Cell."
                        : studentProfile?.verification_status === "CHANGES_REQUESTED"
                        ? `Verification rejected: ${studentProfile?.verification_notes || "Please re-upload marksheet."}`
                        : "Marksheet verification required: upload 10th, 12th & college marksheets to unlock applications."}
                    </span>
                  </div>
                ) : selectedDrive.is_applied ? (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#2563EB] bg-[#EFF6FF] px-3 py-2 rounded-2xl border border-[#BFDBFE]">
                    <CheckCircle className="w-4 h-4 shrink-0" />
                    <span>
                      You applied for <strong>{selectedDrive.applied_position_title || activePosition?.title}</strong>. Status:{" "}
                      <strong>{selectedDrive.application_status || "SUBMITTED"}</strong>
                    </span>
                  </div>
                ) : eligibility.isEligible ? (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#047857] bg-[#D1FAE5] px-3 py-2 rounded-2xl border border-[#A7F3D0]">
                    <CheckCircle2 className="w-4 h-4 shrink-0" />
                    <span>You satisfy all academic cutoff criteria for this drive.</span>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#B91C1C] bg-[#FEE2E2] px-3 py-2 rounded-2xl border border-[#FECACA]">
                    <XCircle className="w-4 h-4 shrink-0" />
                    <span>Not eligible: {eligibility.reasons.join(", ")}</span>
                  </div>
                )}
              </div>

              {/* Right CTA button */}
              <div className="flex items-center gap-3 shrink-0">
                {selectedDrive.status === "CANCELLED" ? (
                  <button
                    disabled
                    className="px-5 py-2.5 rounded-2xl bg-[#FEE2E2] text-[#B91C1C] text-xs font-bold cursor-not-allowed flex items-center gap-1.5"
                  >
                    <Ban className="w-4 h-4" />
                    <span>Drive Cancelled</span>
                  </button>
                ) : selectedDrive.is_applied ? (
                  <button
                    disabled
                    className="px-5 py-2.5 rounded-2xl bg-[#EEF2FF] text-[#2E5BFF] text-xs font-bold cursor-not-allowed flex items-center gap-2"
                  >
                    <Check className="w-4 h-4" />
                    <span>Application Submitted</span>
                  </button>
                ) : selectedDrive.status === "REGISTRATION_CLOSED" ||
                  selectedDrive.status === "IN_PROGRESS" ||
                  selectedDrive.status === "COMPLETED" ||
                  isPastDeadline ? (
                  <button
                    disabled
                    className="px-5 py-2.5 rounded-2xl bg-[#EEEDF5] text-[#6B6E8C] text-xs font-bold cursor-not-allowed flex items-center gap-1.5"
                  >
                    <Clock className="w-4 h-4" />
                    <span>
                      {selectedDrive.status === "IN_PROGRESS"
                        ? "Rounds In Progress (Registrations Closed)"
                        : selectedDrive.status === "COMPLETED"
                        ? "Drive Completed"
                        : "Registrations Closed"}
                    </span>
                  </button>
                ) : studentProfile?.verification_status !== "VERIFIED" ? (
                  <button
                    onClick={() => {
                      if (onNavigateToProfile) onNavigateToProfile()
                      else alert("Please navigate to 'My Profile & Marksheets' in the sidebar to upload your marksheets.")
                    }}
                    className="px-5 py-2.5 rounded-2xl bg-[#D97706] hover:bg-[#B45309] text-white text-xs font-bold shadow-xs transition-colors cursor-pointer flex items-center gap-2"
                  >
                    <UploadCloud className="w-4 h-4" />
                    <span>Upload & Verify Marksheets</span>
                  </button>
                ) : eligibility.isEligible ? (
                  <button
                    onClick={() => {
                      setAppFeedback(null)
                      if (selectedDrive.positions && selectedDrive.positions.length > 0) {
                        setSelectedApplyRoleId(
                          selectedDrive.positions[activeRoleIndex]?.id || selectedDrive.positions[0]?.id || null
                        )
                      }
                      setIsApplyModalOpen(true)
                    }}
                    className="px-6 py-2.5 rounded-2xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-bold shadow-xs transition-colors cursor-pointer flex items-center gap-2"
                  >
                    <Send className="w-4 h-4" />
                    <span>
                      {selectedDrive.positions && selectedDrive.positions.length > 1
                        ? "Select Role & Apply"
                        : `Apply for ${activePosition?.title || "Role"}`}
                    </span>
                  </button>
                ) : (
                  <button
                    disabled
                    className="px-5 py-2.5 rounded-2xl bg-[#FEE2E2] text-[#B91C1C] text-xs font-bold cursor-not-allowed"
                  >
                    Criteria Not Met
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* APPLICATION MODAL: Confirmation, Resume Picker, Terms                     */}
        {/* ========================================================================= */}
        {isApplyModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 overflow-y-auto">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-lg p-6 space-y-5 shadow-xl my-8">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center font-bold">
                    <Send className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-[#141632]">Submit Application</h3>
                    <p className="text-[11px] text-[#6B6E8C]">
                      {selectedDrive.company_name} • {activePosition?.title}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setIsApplyModalOpen(false)}
                  className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {appFeedback && (
                <div
                  className={`p-3 rounded-2xl text-xs font-medium flex items-center gap-2 ${
                    appFeedback.type === "success"
                      ? "bg-[#D1FAE5] text-[#047857] border border-[#A7F3D0]"
                      : "bg-[#FEE2E2] text-[#B91C1C] border border-[#FECACA]"
                  }`}
                >
                  {appFeedback.type === "success" ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                  <span>{appFeedback.msg}</span>
                </div>
              )}

              {/* Role Selection when Drive has multiple roles */}
              {selectedDrive.positions && selectedDrive.positions.length > 1 ? (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-[#141632] flex items-center gap-1.5">
                      <Briefcase className="w-3.5 h-3.5 text-[#2E5BFF]" />
                      <span>Which role are you applying for? *</span>
                    </label>
                    <span className="text-[10px] text-[#2E5BFF] bg-[#EEF2FF] px-2 py-0.5 rounded-full font-bold">
                      {selectedDrive.positions.length} Options Available
                    </span>
                  </div>

                  <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                    {selectedDrive.positions.map((pos) => {
                      const isSelected = selectedApplyRoleId === pos.id
                      return (
                        <div
                          key={pos.id}
                          onClick={() => setSelectedApplyRoleId(pos.id)}
                          className={`p-3 rounded-2xl border text-xs cursor-pointer transition-all ${
                            isSelected
                              ? "border-[#2E5BFF] bg-[#EEF2FF]/60 shadow-xs ring-1 ring-[#2E5BFF]"
                              : "border-[#EEEDF5] hover:border-[#2E5BFF]/40 bg-white hover:bg-[#F7F6FB]"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="space-y-1">
                              <div className="flex items-center gap-2">
                                <input
                                  type="radio"
                                  name="apply_role_selection"
                                  checked={isSelected}
                                  onChange={() => setSelectedApplyRoleId(pos.id)}
                                  className="text-[#2E5BFF] accent-[#2E5BFF] cursor-pointer"
                                />
                                <span className="font-bold text-sm text-[#141632]">{pos.title}</span>
                                {pos.job_type && (
                                  <span className="text-[10px] px-2 py-0.5 rounded-md bg-[#F7F6FB] border border-[#EEEDF5] text-[#6B6E8C] font-semibold">
                                    {pos.job_type}
                                  </span>
                                )}
                              </div>
                              <div className="flex items-center gap-3 text-[11px] text-[#6B6E8C] ml-6 flex-wrap">
                                {pos.ctc_display && (
                                  <span className="font-bold text-[#2E5BFF]">{pos.ctc_display}</span>
                                )}
                                {pos.location && <span>• {pos.location}</span>}
                                {pos.openings && <span>• {pos.openings} Openings</span>}
                              </div>
                              {pos.description && (
                                <p className="text-[11px] text-[#6B6E8C] ml-6 line-clamp-1">{pos.description}</p>
                              )}
                            </div>
                            {isSelected && (
                              <span className="text-[10px] font-bold text-[#2E5BFF] bg-white px-2 py-0.5 rounded-full border border-[#2E5BFF]/30 shrink-0">
                                Selected
                              </span>
                            )}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              ) : selectedDrive.positions && selectedDrive.positions.length === 1 ? (
                <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-3.5 space-y-1">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#6B6E8C]">Applying for Role</span>
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-[#141632]">{selectedDrive.positions[0].title}</span>
                    {selectedDrive.positions[0].ctc_display && (
                      <span className="text-xs font-bold text-[#2E5BFF]">{selectedDrive.positions[0].ctc_display}</span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 text-[11px] text-[#6B6E8C]">
                    <span>{selectedDrive.positions[0].job_type || "Full Time"}</span>
                    {selectedDrive.positions[0].location && <span>• {selectedDrive.positions[0].location}</span>}
                    {selectedDrive.positions[0].openings && <span>• {selectedDrive.positions[0].openings} Vacancies</span>}
                  </div>
                </div>
              ) : null}

              {/* Verified Marksheet Details Confirmation */}
              <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-3.5 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-[#141632]">Verified Academic Profile</span>
                  <span className="text-[10px] font-bold text-[#10B981] bg-[#D1FAE5] px-2 py-0.5 rounded-full">
                    TPO VERIFIED
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px] pt-1">
                  <div>
                    <span className="text-[#6B6E8C] block">10th Marks</span>
                    <span className="font-bold text-[#141632]">{studentProfile?.tenth_percentage}%</span>
                  </div>
                  <div>
                    <span className="text-[#6B6E8C] block">12th Marks</span>
                    <span className="font-bold text-[#141632]">{studentProfile?.twelfth_percentage}%</span>
                  </div>
                  <div>
                    <span className="text-[#6B6E8C] block">College CGPA</span>
                    <span className="font-bold text-[#2E5BFF]">{studentProfile?.cgpa} CGPA</span>
                  </div>
                </div>
              </div>

              {/* Select Resume Section */}
              <div className="space-y-2">
                <span className="text-xs font-bold text-[#141632] block">Select Resume for Submission</span>
                {studentProfile?.documents && studentProfile.documents.filter((d) => d.document_type === "RESUME").length > 0 ? (
                  <div className="space-y-1.5 max-h-36 overflow-y-auto">
                    {studentProfile.documents
                      .filter((d) => d.document_type === "RESUME")
                      .map((doc) => (
                        <label
                          key={doc.id}
                          className={`flex items-center justify-between p-2.5 rounded-xl border text-xs cursor-pointer transition-all ${
                            selectedResumeId === doc.id
                              ? "border-[#2E5BFF] bg-[#EEF2FF]/60 text-[#141632]"
                              : "border-[#EEEDF5] hover:bg-[#F7F6FB] text-[#3A3D5C]"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <input
                              type="radio"
                              name="selected_resume"
                              checked={selectedResumeId === doc.id}
                              onChange={() => setSelectedResumeId(doc.id)}
                              className="text-[#2E5BFF]"
                            />
                            <span className="font-medium">{doc.title}</span>
                          </div>
                          {doc.is_default_resume && (
                            <span className="text-[10px] bg-[#EEEDF5] text-[#6B6E8C] px-1.5 py-0.5 rounded-md font-semibold">
                              Default
                            </span>
                          )}
                        </label>
                      ))}
                  </div>
                ) : (
                  <div className="text-xs text-[#DC2626] bg-[#FEE2E2] p-2.5 rounded-xl">
                    No PDF resumes found on your profile. Please upload one first.
                  </div>
                )}
              </div>

              {/* Agreements & Checkboxes */}
              <div className="space-y-2.5 pt-1 text-xs">
                <label className="flex items-start gap-2 text-[#3A3D5C] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={agreedToTerms}
                    onChange={(e) => setAgreedToTerms(e.target.checked)}
                    className="mt-0.5 rounded text-[#2E5BFF]"
                  />
                  <span>
                    I confirm that my verified academic records and contact details are accurate and complete.
                  </span>
                </label>
                {selectedDrive.bond_required && (
                  <label className="flex items-start gap-2 text-[#3A3D5C] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={agreedToBond}
                      onChange={(e) => setAgreedToBond(e.target.checked)}
                      className="mt-0.5 rounded text-[#2E5BFF]"
                    />
                    <span>
                      I have read and agree to the <strong>{selectedDrive.bond_duration_text}</strong> service agreement /
                      bond terms.
                    </span>
                  </label>
                )}
              </div>

              {/* Modal Actions */}
              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#EEEDF5]">
                <button
                  type="button"
                  onClick={() => setIsApplyModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleApply}
                  disabled={submittingApp}
                  className="px-5 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs disabled:opacity-50 cursor-pointer flex items-center gap-1.5"
                >
                  {submittingApp ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Submitting...</span>
                    </>
                  ) : (
                    <>
                      <Send className="w-3.5 h-3.5" />
                      <span>Confirm & Apply</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* TPO Document Upload Modal */}
        {isUploadDocModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-md p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <h3 className="text-sm font-bold text-[#141632]">Attach PDF Brochure / Document</h3>
                <button onClick={() => setIsUploadDocModalOpen(false)} className="p-1 rounded-lg text-[#6B6E8C]">
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="space-y-3 text-xs">
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Document Title</label>
                  <input
                    type="text"
                    value={docTitle}
                    onChange={(e) => setDocTitle(e.target.value)}
                    placeholder="e.g. Job Description & Salary Brochure"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                  />
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Document Kind</label>
                  <select
                    value={docKind}
                    onChange={(e) => setDocKind(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white"
                  >
                    <option value="JD_BROCHURE">JD Brochure</option>
                    <option value="BOND">Bond Agreement</option>
                    <option value="OTHER">Other Information</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Select PDF File</label>
                  <input
                    type="file"
                    accept=".pdf"
                    onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                    className="w-full text-xs"
                  />
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#EEEDF5]">
                <button
                  onClick={() => setIsUploadDocModalOpen(false)}
                  className="px-3.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs font-semibold"
                >
                  Cancel
                </button>
                <button
                  onClick={handleUploadDriveDoc}
                  disabled={uploadingDoc || !docFile}
                  className="px-4 py-1.5 rounded-xl bg-[#2E5BFF] text-white text-xs font-semibold disabled:opacity-50"
                >
                  {uploadingDoc ? "Uploading..." : "Upload Document"}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* TPO Company Sheet Upload Modal */}
        {isUploadSheetModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-md p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <h3 className="text-sm font-bold text-[#141632]">
                  {sheetType === "SHORTLIST" ? "Upload Candidate Shortlist Sheet" : "Upload Round Results Sheet"}
                </h3>
                <button onClick={() => setIsUploadSheetModalOpen(false)} className="p-1 rounded-lg text-[#6B6E8C]">
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="space-y-3 text-xs">
                {sheetType === "RESULTS" && (
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Round Name</label>
                    <input
                      type="text"
                      value={sheetRoundName}
                      onChange={(e) => setSheetRoundName(e.target.value)}
                      placeholder="e.g. Technical Interview 1"
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                    />
                  </div>
                )}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="font-semibold text-[#3A3D5C]">Select Excel / CSV File</label>
                    <button
                      type="button"
                      onClick={handleDownloadSampleSheet}
                      className="text-[11px] text-[#2E5BFF] hover:underline font-medium cursor-pointer"
                    >
                      Download Sample Template
                    </button>
                  </div>
                  <input
                    type="file"
                    accept=".csv, .xlsx, .xls"
                    onChange={(e) => setSheetFile(e.target.files?.[0] || null)}
                    className="w-full text-xs p-2 rounded-xl border border-[#EEEDF5] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-[#EEF2FF] file:text-[#2E5BFF] hover:file:bg-[#E0E7FF] cursor-pointer"
                  />
                  <div className="mt-2 p-2.5 rounded-xl bg-[#F7F6FB] border border-[#EEEDF5] space-y-1">
                    <p className="text-[11px] text-[#3A3D5C] font-medium">
                      Accepted formats: <code>.xlsx</code>, <code>.csv</code>
                    </p>
                    <p className="text-[10px] text-[#6B6E8C] leading-relaxed">
                      Accepts columns: <code>Roll Number / PRN</code>, <code>Status (PASSED/FAILED)</code>, <code>Score</code>.<br />
                      <em>Tip: Even a simple sheet with just student roll numbers (e.g. <code>EN23CS301</code>) with or without headers is automatically detected!</em>
                    </p>
                  </div>
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#EEEDF5]">
                <button
                  onClick={() => setIsUploadSheetModalOpen(false)}
                  className="px-3.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs font-semibold"
                >
                  Cancel
                </button>
                <button
                  onClick={handleUploadCompanySheet}
                  disabled={uploadingSheet || !sheetFile}
                  className="px-4 py-1.5 rounded-xl bg-[#2E5BFF] text-white text-xs font-semibold disabled:opacity-50"
                >
                  {uploadingSheet ? "Processing Sheet..." : "Upload & Sync Results"}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TPO EDIT PLACEMENT DRIVE MODAL (FULL AUTHORITY TO EDIT EVERYTHING)        */}
        {/* ========================================================================= */}
        {isEditOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 overflow-y-auto">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-2xl p-6 space-y-5 shadow-2xl my-8 max-h-[90vh] overflow-y-auto">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center font-bold">
                    <Edit3 className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-[#141632]">Edit Placement Drive — {selectedDrive.company_name}</h3>
                    <p className="text-[11px] text-[#6B6E8C]">
                      Update all placement drive specifications, deadlines, cutoffs, bond terms, and track roles.
                    </p>
                  </div>
                </div>
                <button onClick={() => setIsEditOpen(false)} className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer">
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleUpdateDrive} className="space-y-4 text-xs">
                {/* Drive Title & Subtitle */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-[#141632] block mb-1">Drive Title *</label>
                    <input
                      type="text"
                      required
                      value={formTitle}
                      onChange={(e) => setFormTitle(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Subtitle / Badge</label>
                    <input
                      type="text"
                      value={formSubtitle}
                      onChange={(e) => setFormSubtitle(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                </div>

                {/* Drive Mode & Deadlines */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Drive Mode</label>
                    <select
                      value={formDriveMode}
                      onChange={(e) => setFormDriveMode(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] bg-white text-xs"
                    >
                      <option value="On Campus">On Campus</option>
                      <option value="Virtual">Virtual</option>
                      <option value="Hybrid">Hybrid</option>
                    </select>
                  </div>
                  <div>
                    <label className="font-bold text-[#141632] block mb-1">Registration Deadline *</label>
                    <input
                      type="datetime-local"
                      value={formDeadline}
                      onChange={(e) => setFormDeadline(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Withdrawal Deadline</label>
                    <input
                      type="datetime-local"
                      value={formWithdrawalDeadline}
                      onChange={(e) => setFormWithdrawalDeadline(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                </div>

                {/* Job Positions / Tracks Management */}
                <div className="border border-[#EEEDF5] rounded-2xl p-4 bg-[#FAFAFC] space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Briefcase className="w-4 h-4 text-[#2E5BFF]" />
                      <span className="font-bold text-[#141632]">Available Job Positions / Roles</span>
                      <span className="text-[10px] text-[#2E5BFF] bg-[#EEF2FF] px-2 py-0.5 rounded-full font-bold">
                        {formRoles.length} {formRoles.length === 1 ? "Role" : "Roles"}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setFormRoles([...formRoles, createEmptyRole()])}
                      className="text-xs font-semibold text-[#2E5BFF] hover:underline flex items-center gap-1 cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Add Role</span>
                    </button>
                  </div>

                  <div className="space-y-3">
                    {formRoles.map((role, idx) => (
                      <div key={idx} className="bg-white border border-[#EEEDF5] rounded-2xl p-3.5 space-y-2.5 shadow-2xs relative">
                        {formRoles.length > 1 && (
                          <button
                            type="button"
                            onClick={() => setFormRoles(formRoles.filter((_, i) => i !== idx))}
                            className="absolute top-2.5 right-2.5 p-1 text-[#DC2626] hover:bg-[#FEE2E2] rounded-lg transition-colors cursor-pointer"
                            title="Remove this role"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                          <div className="md:col-span-2">
                            <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">Role Title *</label>
                            <input
                              type="text"
                              required
                              value={role.title}
                              onChange={(e) => {
                                const updated = [...formRoles]
                                updated[idx].title = e.target.value
                                setFormRoles(updated)
                              }}
                              className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                            />
                          </div>
                          <div>
                            <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">Employment Type</label>
                            <select
                              value={role.job_type}
                              onChange={(e) => {
                                const updated = [...formRoles]
                                updated[idx].job_type = e.target.value
                                setFormRoles(updated)
                              }}
                              className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs"
                            >
                              <option value="FULL_TIME">Full Time</option>
                              <option value="INTERNSHIP">Internship</option>
                              <option value="INTERN_PLUS_FTE">Intern + FTE</option>
                            </select>
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                          <div>
                            <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">CTC / Package Display</label>
                            <input
                              type="text"
                              value={role.ctc_display}
                              onChange={(e) => {
                                const updated = [...formRoles]
                                updated[idx].ctc_display = e.target.value
                                setFormRoles(updated)
                              }}
                              className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                            />
                          </div>
                          <div>
                            <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">Job Location(s)</label>
                            <input
                              type="text"
                              value={role.location}
                              onChange={(e) => {
                                const updated = [...formRoles]
                                updated[idx].location = e.target.value
                                setFormRoles(updated)
                              }}
                              className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                            />
                          </div>
                          <div>
                            <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">Openings / Vacancies</label>
                            <input
                              type="number"
                              value={role.openings}
                              onChange={(e) => {
                                const updated = [...formRoles]
                                updated[idx].openings = e.target.value
                                setFormRoles(updated)
                              }}
                              className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                            />
                          </div>
                        </div>

                        <div>
                          <label className="text-[11px] font-semibold text-[#3A3D5C] block mb-1">Role Description</label>
                          <textarea
                            rows={2}
                            value={role.description}
                            onChange={(e) => {
                              const updated = [...formRoles]
                              updated[idx].description = e.target.value
                              setFormRoles(updated)
                            }}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Eligibility Cutoffs */}
                <div className="border border-[#EEEDF5] rounded-2xl p-4 bg-[#FAFAFC] space-y-3">
                  <div className="flex items-center gap-2">
                    <GraduationCap className="w-4 h-4 text-[#2E5BFF]" />
                    <span className="font-bold text-[#141632]">Academic Cutoff Criteria</span>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Min 10th %</label>
                      <input
                        type="number"
                        step="0.1"
                        value={formMinTenth}
                        onChange={(e) => setFormMinTenth(e.target.value)}
                        placeholder="e.g. 60.0"
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Min 12th / Diploma %</label>
                      <input
                        type="number"
                        step="0.1"
                        value={formMinTwelfth}
                        onChange={(e) => setFormMinTwelfth(e.target.value)}
                        placeholder="e.g. 60.0"
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Min College CGPA</label>
                      <input
                        type="number"
                        step="0.01"
                        value={formMinCgpa}
                        onChange={(e) => setFormMinCgpa(e.target.value)}
                        placeholder="e.g. 6.5"
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Max Active Backlogs</label>
                      <input
                        type="number"
                        value={formMaxBacklogs}
                        onChange={(e) => setFormMaxBacklogs(e.target.value)}
                        placeholder="e.g. 0"
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                  </div>
                </div>

                {/* Service Agreement / Bond Details */}
                <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4 space-y-3">
                  <label className="flex items-center gap-2 font-bold text-[#141632] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={formBondRequired}
                      onChange={(e) => setFormBondRequired(e.target.checked)}
                      className="rounded text-[#2E5BFF] accent-[#2E5BFF]"
                    />
                    <span>Service Agreement / Bond Required</span>
                  </label>
                  {formBondRequired && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                      <div>
                        <label className="text-[#6B6E8C] block mb-1">Bond Duration Text</label>
                        <input
                          type="text"
                          value={formBondDurationText}
                          onChange={(e) => setFormBondDurationText(e.target.value)}
                          placeholder="e.g. 1.5 Years post confirmation"
                          className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                        />
                      </div>
                      <div>
                        <label className="text-[#6B6E8C] block mb-1">Bond Amount / Terms Text</label>
                        <input
                          type="text"
                          value={formBondAmountText}
                          onChange={(e) => setFormBondAmountText(e.target.value)}
                          placeholder="e.g. INR 1,50,000"
                          className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                        />
                      </div>
                      <div className="md:col-span-2">
                        <label className="text-[#6B6E8C] block mb-1">Bond & Service Agreement Notes</label>
                        <input
                          type="text"
                          value={formBondDetails}
                          onChange={(e) => setFormBondDetails(e.target.value)}
                          placeholder="Terms and conditions regarding the bond..."
                          className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* Company Overview & Selection Process */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Company Overview</label>
                    <textarea
                      rows={2}
                      value={formCompanyOverview}
                      onChange={(e) => setFormCompanyOverview(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-[#3A3D5C] block mb-1">Selection Procedure</label>
                    <textarea
                      rows={2}
                      value={formSelectionProcess}
                      onChange={(e) => setFormSelectionProcess(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                </div>

                {/* Upload New JD Brochure PDF */}
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Attach Updated Job Description PDF (Optional)</label>
                  <input
                    type="file"
                    accept=".pdf"
                    onChange={(e) => setFormJdFile(e.target.files?.[0] || null)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632] file:mr-3 file:py-1 file:px-2.5 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-[#EEF2FF] file:text-[#2E5BFF]"
                  />
                </div>

                {/* Form Buttons */}
                <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#EEEDF5]">
                  <button
                    type="button"
                    onClick={() => setIsEditOpen(false)}
                    className="px-4 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submittingDrive}
                    className="px-5 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs disabled:opacity-50 cursor-pointer"
                  >
                    {submittingDrive ? "Saving Changes..." : "Save Drive Changes"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TPO QUICK CHANGE REGISTRATION DEADLINE MODAL                              */}
        {/* ========================================================================= */}
        {isChangeDateOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 overflow-y-auto">
            <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-md p-6 space-y-4 shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center font-bold">
                    <Calendar className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-[#141632]">Change Registration Deadline</h3>
                    <p className="text-[11px] text-[#6B6E8C]">{selectedDrive.company_name}</p>
                  </div>
                </div>
                <button onClick={() => setIsChangeDateOpen(false)} className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer">
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleChangeRegistrationDate} className="space-y-4 text-xs">
                <div>
                  <label className="text-[#6B6E8C] block mb-1">Current Deadline</label>
                  <div className="p-2.5 bg-[#F7F6FB] rounded-xl border border-[#EEEDF5] font-semibold text-[#141632]">
                    {formatDeadline(selectedDrive.deadline)}
                  </div>
                </div>

                <div>
                  <label className="font-bold text-[#141632] block mb-1">New Registration Deadline *</label>
                  <input
                    type="datetime-local"
                    required
                    value={newDeadlineDate}
                    onChange={(e) => setNewDeadlineDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                  />
                  <span className="text-[10px] text-[#6B6E8C] mt-1 block">
                    Setting a future date will keep or reopen student registrations automatically.
                  </span>
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#EEEDF5]">
                  <button
                    type="button"
                    onClick={() => setIsChangeDateOpen(false)}
                    className="px-4 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={actionLoading}
                    className="px-5 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs disabled:opacity-50 cursor-pointer"
                  >
                    {actionLoading ? "Updating..." : "Update Deadline"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
        {/* Manage Rounds & Schedule Modal */}
        {isRoundsModalOpen && selectedDrive && (
          <RoundsManagerModal
            isOpen={isRoundsModalOpen}
            onClose={() => setIsRoundsModalOpen(false)}
            driveId={selectedDrive.id}
            driveTitle={selectedDrive.title}
            companyName={selectedDrive.company_name}
            onRoundsUpdated={fetchDrives}
          />
        )}
      </div>
    )
  }

  // =========================================================================
  // VIEW: MAIN DRIVES FEED (OPPORTUNITIES / APPLICATIONS / OFFERS)
  // =========================================================================
  return (
    <div className="space-y-6">
      {/* Student 3 Navigation Tabs */}
      {isStudent ? (
        <div className="flex items-center gap-2 border-b border-[#EEEDF5] pb-3">
          <button
            onClick={() => setStudentTab("OPPORTUNITIES")}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-2 ${
              studentTab === "OPPORTUNITIES"
                ? "bg-[#2E5BFF] text-white shadow-xs"
                : "text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB]"
            }`}
          >
            <Briefcase className="w-4 h-4" />
            <span>Opportunities ({drives.length})</span>
          </button>
          <button
            onClick={() => setStudentTab("APPLICATIONS")}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-2 ${
              studentTab === "APPLICATIONS"
                ? "bg-[#2E5BFF] text-white shadow-xs"
                : "text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB]"
            }`}
          >
            <Send className="w-4 h-4" />
            <span>Applications ({drives.filter((d) => d.is_applied).length})</span>
          </button>
          <button
            onClick={() => setStudentTab("OFFERS")}
            className={`px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-2 ${
              studentTab === "OFFERS"
                ? "bg-[#2E5BFF] text-white shadow-xs"
                : "text-[#6B6E8C] hover:text-[#141632] hover:bg-[#F7F6FB]"
            }`}
          >
            <Award className="w-4 h-4" />
            <span>Offers & Decisions ({drives.filter((d) => d.application_status === "OFFERED").length})</span>
          </button>
        </div>
      ) : (
        /* TPO Header */
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Briefcase className="w-5 h-5 text-[#2E5BFF]" />
              <h1 className="text-xl font-bold text-[#141632]">Placement Drives Workspace</h1>
            </div>
            <p className="text-xs text-[#6B6E8C] mt-1">
              Active campus recruitment drives, verified employer opportunities, and multi-track applicant pipelines.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={fetchDrives}
              disabled={loading}
              className="p-2 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
              title="Refresh drives"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            </button>
            <button
              onClick={() => setIsCreateOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-xs font-semibold text-white shadow-xs transition-colors cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              <span>Launch New Drive</span>
            </button>
          </div>
        </div>
      )}

      {/* Marksheet Verification Alert Banner for Students */}
      {isStudent && studentProfile && studentProfile.verification_status !== "VERIFIED" && (
        <div className="bg-[#FFFBEB] border border-[#FDE68A] rounded-3xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-2xl bg-[#F59E0B]/20 text-[#D97706] flex items-center justify-center shrink-0 mt-0.5">
              <Lock className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-xs font-bold text-[#92400E]">
                {studentProfile.verification_status === "SUBMITTED"
                  ? "Marksheets Under Review by Placement Cell"
                  : studentProfile.verification_status === "CHANGES_REQUESTED"
                  ? "Changes Requested on Your Marksheets"
                  : "Mandatory Marksheet Verification Required to Apply"}
              </h4>
              <p className="text-xs text-[#B45309] mt-0.5 leading-relaxed">
                {studentProfile.verification_status === "SUBMITTED"
                  ? "Your 10th, 12th, and College marksheets have been submitted and are pending review by the TPO or Student Coordinator."
                  : studentProfile.verification_status === "CHANGES_REQUESTED"
                  ? `Coordinator notes: "${studentProfile.verification_notes || "Please re-upload clearer marksheets"}". Please update details and resubmit.`
                  : "You can explore active drives, but applying requires your 10th, 12th, and College marksheets to be verified and approved."}
              </p>
            </div>
          </div>
          <button
            onClick={() => {
              if (onNavigateToProfile) onNavigateToProfile()
              else alert("Please click 'My Profile & Marksheets' in the sidebar.")
            }}
            className="px-4 py-2 rounded-xl bg-[#D97706] hover:bg-[#B45309] text-white text-xs font-bold shrink-0 shadow-xs cursor-pointer"
          >
            {studentProfile.verification_status === "SUBMITTED" ? "View My Marksheets" : "Complete & Upload Marksheets"}
          </button>
        </div>
      )}

      {/* Search & Filter Bar */}
      <div className="bg-white border border-[#EEEDF5] rounded-3xl p-4 shadow-xs flex flex-col md:flex-row gap-3 items-center justify-between">
        <div className="relative w-full md:w-80">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[#6B6E8C]" />
          <input
            type="text"
            placeholder="Search drives, companies, or drive code..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-2xl bg-[#F7F6FB] border border-transparent focus:border-[#2E5BFF] focus:bg-white text-xs text-[#141632] placeholder-[#6B6E8C] outline-none transition-all"
          />
        </div>

        <div className="flex items-center gap-2 flex-wrap w-full md:w-auto">
          {/* Status filters */}
          <div className="flex items-center gap-1 bg-[#F7F6FB] p-1 rounded-2xl border border-[#EEEDF5] text-xs flex-wrap">
            {statusOptions.map((st) => (
              <button
                key={st.value}
                onClick={() => setSelectedStatus(st.value)}
                className={`px-3 py-1 rounded-xl font-semibold transition-all cursor-pointer whitespace-nowrap ${
                  selectedStatus === st.value ? "bg-white text-[#141632] shadow-2xs" : "text-[#6B6E8C] hover:text-[#141632]"
                }`}
              >
                {st.label}
              </button>
            ))}
          </div>

          {/* Tier filters */}
          <div className="flex items-center gap-1 bg-[#F7F6FB] p-1 rounded-2xl border border-[#EEEDF5] text-xs">
            {["ALL", "Super Dream", "Dream", "Regular"].map((t) => (
              <button
                key={t}
                onClick={() => setSelectedTier(t)}
                className={`px-3 py-1 rounded-xl font-semibold transition-all cursor-pointer ${
                  selectedTier === t ? "bg-[#141632] text-white shadow-2xs" : "text-[#6B6E8C] hover:text-[#141632]"
                }`}
              >
                {t === "ALL" ? "All Tiers" : t}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Grid of Opportunity Cards */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="bg-white border border-[#EEEDF5] rounded-3xl p-6 h-52 animate-pulse" />
          ))}
        </div>
      ) : filteredDrives.length === 0 ? (
        <div className="bg-white border border-[#EEEDF5] rounded-3xl p-12 text-center max-w-md mx-auto space-y-3">
          <Briefcase className="w-10 h-10 text-[#EEEDF5] mx-auto" />
          <h3 className="text-sm font-bold text-[#141632]">No recruitment drives found</h3>
          <p className="text-xs text-[#6B6E8C]">
            {isStudent && studentTab !== "OPPORTUNITIES"
              ? "You haven't submitted any applications under this tab yet."
              : "No active drives match the current filter or search criteria."}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredDrives.map((drive) => {
            const eligibility = evaluateEligibility(drive)
            const primaryPos = drive.positions?.[0]
            const moreRolesCount = (drive.positions?.length || 1) - 1

            return (
              <div
                key={drive.id}
                className="bg-white border border-[#EEEDF5] hover:border-[#2E5BFF]/30 rounded-3xl p-5 shadow-xs hover:shadow-md transition-all flex flex-col justify-between space-y-4 group"
              >
                <div>
                  {/* Card Header: Avatar, Role Title, Company, Eligibility badge */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-[#2E5BFF]/10 to-[#8B5CF6]/10 border border-[#EEEDF5] flex items-center justify-center shrink-0 mt-0.5">
                        {drive.company_logo_url ? (
                          <img src={drive.company_logo_url} alt="" className="w-8 h-8 object-contain rounded-xl" />
                        ) : (
                          <Building2 className="w-5 h-5 text-[#2E5BFF]" />
                        )}
                      </div>
                      <div>
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <h3 className="text-sm font-bold text-[#141632] group-hover:text-[#2E5BFF] transition-colors">
                            {primaryPos?.title || drive.title}
                          </h3>
                          {moreRolesCount > 0 && (
                            <span className="text-[10px] font-bold px-2 py-0.2 rounded-full bg-[#EEF2FF] text-[#2E5BFF]">
                              +{moreRolesCount} more
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2 text-xs text-[#6B6E8C] mt-0.5">
                          <span className="font-semibold text-[#3A3D5C]">{drive.company_name}</span>
                          <span>•</span>
                          <span>{formatTimeAgo(drive.created_at)}</span>
                        </div>
                      </div>
                    </div>

                    {/* Status & Eligibility Badges */}
                    <div className="flex items-center gap-1.5 flex-wrap justify-end shrink-0">
                      {/* Drive Lifecycle Status Badge (ACTIVE, IN PROGRESS, REGISTRATION CLOSED, etc.) */}
                      <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border shrink-0 ${getDriveStatusBadgeStyle(drive.status)}`}>
                        {formatDriveStatus(drive.status)}
                      </span>

                      {/* Student Eligibility / Application Status Badge */}
                      {isStudent && (
                        drive.is_applied ? (
                          <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE] shrink-0">
                            Applied
                          </span>
                        ) : studentProfile?.verification_status !== "VERIFIED" ? (
                          <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A] shrink-0">
                            Verification Pending
                          </span>
                        ) : eligibility.isEligible ? (
                          (drive.status === "ACTIVE" || drive.status === "PUBLISHED") ? (
                            <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#D1FAE5] text-[#047857] border border-[#A7F3D0] shrink-0">
                              Eligible
                            </span>
                          ) : (
                            <span
                              className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#F3F4F6] text-[#6B6E8C] border border-[#E5E7EB] shrink-0"
                              title="You met the eligibility criteria for this drive, but registrations are now closed."
                            >
                              Eligible
                            </span>
                          )
                        ) : (
                          <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#FEE2E2] text-[#B91C1C] border border-[#FECACA] shrink-0">
                            Not Eligible
                          </span>
                        )
                      )}
                    </div>
                  </div>

                  {/* Key Metadata 3-col Grid */}
                  <div className="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-[#EEEDF5] text-xs">
                    <div>
                      <span className="text-[10px] font-medium text-[#6B6E8C] block">Job Type</span>
                      <span className="font-bold text-[#141632] truncate block">
                        {primaryPos?.job_type || "Full Time"}
                      </span>
                    </div>
                    <div>
                      <span className="text-[10px] font-medium text-[#6B6E8C] block">CTC</span>
                      <span className="font-bold text-[#2E5BFF] truncate block">
                        {primaryPos?.ctc_display || drive.ctc_range}
                      </span>
                    </div>
                    <div>
                      <span className="text-[10px] font-medium text-[#6B6E8C] block">Location</span>
                      <span className="font-bold text-[#141632] truncate block">
                        {primaryPos?.location || drive.locations}
                      </span>
                    </div>
                  </div>

                  {/* Skill Tag Pills */}
                  {primaryPos?.required_skills && primaryPos.required_skills.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-3">
                      {primaryPos.required_skills.slice(0, 4).map((skill, idx) => (
                        <span
                          key={idx}
                          className="px-2 py-0.5 rounded-lg bg-[#F7F6FB] border border-[#EEEDF5] text-[10px] font-medium text-[#6B6E8C]"
                        >
                          {skill}
                        </span>
                      ))}
                      {primaryPos.required_skills.length > 4 && (
                        <span className="px-1.5 py-0.5 text-[10px] text-[#6B6E8C] font-semibold">
                          +{primaryPos.required_skills.length - 4}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {/* Footer: Registration deadline pill + View Details button */}
                <div className="pt-3 border-t border-[#EEEDF5] flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-[11px] text-[#6B6E8C] bg-[#F7F6FB] px-2.5 py-1 rounded-xl">
                    <Clock className="w-3.5 h-3.5 text-[#6B6E8C]" />
                    <span className="truncate">{formatDeadline(drive.deadline)}</span>
                  </div>

                  <button
                    onClick={() => {
                      setSelectedDrive(drive)
                      setActiveRoleIndex(0)
                    }}
                    className="text-xs font-bold text-[#2E5BFF] hover:text-[#2348E6] flex items-center gap-1 cursor-pointer group-hover:translate-x-0.5 transition-transform"
                  >
                    <span>View details</span>
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TPO LAUNCH NEW DRIVE MODAL (Multi-Role, Annexure, Bond text)               */}
      {/* ========================================================================= */}
      {isCreateOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white border border-[#EEEDF5] rounded-3xl w-full max-w-2xl p-6 space-y-5 shadow-2xl my-8 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center font-bold">
                  <Plus className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[#141632]">Launch Campus Recruitment Drive</h3>
                  <p className="text-[11px] text-[#6B6E8C]">
                    Create multi-role drive with salary breakdown annexure, bond details, and academic cutoffs.
                  </p>
                </div>
              </div>
              <button onClick={() => setIsCreateOpen(false)} className="p-1 rounded-lg text-[#6B6E8C]">
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateDrive} className="space-y-4 text-xs">
              {/* Partner Company Selector */}
              <div>
                <label className="font-bold text-[#141632] block mb-1">Partner Company *</label>
                <select
                  value={formCompanyId}
                  onChange={(e) => setFormCompanyId(Number(e.target.value))}
                  required
                  disabled={loadingCompanies}
                  className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] bg-white text-xs"
                >
                  <option value={0}>{loadingCompanies ? "Loading partner companies..." : "Select a verified company..."}</option>
                  {partnerCompanies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.industry || "General IT"})
                    </option>
                  ))}
                </select>
              </div>

              {/* Title & Drive Code */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-[#141632] block mb-1">Drive Title *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Campus Recruitment 2026-27"
                    value={formTitle}
                    onChange={(e) => setFormTitle(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                  />
                </div>
                <div>
                  <label className="font-bold text-[#141632] block mb-1">Drive Code *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. TCS-2026-SWE"
                    value={formDriveCode}
                    onChange={(e) => setFormDriveCode(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs font-mono uppercase"
                  />
                </div>
              </div>

              {/* Subtitle & Drive Mode */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Header Subtitle</label>
                  <input
                    type="text"
                    value={formSubtitle}
                    onChange={(e) => setFormSubtitle(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                  />
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Drive Mode</label>
                  <select
                    value={formDriveMode}
                    onChange={(e) => setFormDriveMode(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white"
                  >
                    <option value="On Campus">On Campus</option>
                    <option value="Virtual">Virtual</option>
                    <option value="Pool Campus">Pool Campus</option>
                    <option value="Off Campus">Off Campus</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Recruitment Tier</label>
                  <select
                    value={formTier}
                    onChange={(e) => setFormTier(e.target.value as any)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs bg-white"
                  >
                    <option value="Regular">Regular</option>
                    <option value="Dream">Dream</option>
                    <option value="Super Dream">Super Dream</option>
                  </select>
                </div>
              </div>

              {/* Deadlines */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-[#141632] block mb-1">Registration Deadline *</label>
                  <input
                    type="datetime-local"
                    required
                    value={formDeadline}
                    onChange={(e) => setFormDeadline(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                  />
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Withdrawal Deadline</label>
                  <input
                    type="datetime-local"
                    value={formWithdrawalDeadline}
                    onChange={(e) => setFormWithdrawalDeadline(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs"
                  />
                </div>
              </div>

              {/* Job Description & Drive Overview + JD PDF Upload */}
              <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4 space-y-3">
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-[#2E5BFF]" />
                  <span className="font-bold text-[#141632] block">Job Description & Drive Overview</span>
                </div>

                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold">
                    Drive Description / Job Profile Overview
                  </label>
                  <textarea
                    rows={3}
                    value={formJobDescription}
                    onChange={(e) => setFormJobDescription(e.target.value)}
                    placeholder="Detailed description of the recruitment drive, company culture, work profile, responsibilities, and qualifications..."
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632] focus:border-[#2E5BFF] outline-none"
                  />
                </div>

                {/* Upload PDF of JD at the time of creation */}
                <div>
                  <label className="text-[#6B6E8C] block mb-1 font-semibold flex items-center justify-between">
                    <span>Upload Job Description (JD) PDF Brochure (Optional)</span>
                    <span className="text-[10px] text-[#6B6E8C]">PDF up to 10MB</span>
                  </label>
                  <div className="flex items-center gap-3 bg-white p-3 rounded-xl border border-[#EEEDF5]">
                    <input
                      type="file"
                      id="jd-pdf-upload"
                      accept=".pdf"
                      onChange={(e) => setFormJdFile(e.target.files?.[0] || null)}
                      className="hidden"
                    />
                    <label
                      htmlFor="jd-pdf-upload"
                      className="px-3 py-1.5 rounded-lg bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#2E5BFF] font-semibold text-xs cursor-pointer flex items-center gap-1.5 shrink-0 transition-colors"
                    >
                      <UploadCloud className="w-3.5 h-3.5" />
                      <span>{formJdFile ? "Change JD PDF" : "Choose JD PDF"}</span>
                    </label>

                    {formJdFile ? (
                      <div className="flex items-center justify-between flex-1 overflow-hidden">
                        <span className="text-xs font-semibold text-[#141632] truncate">{formJdFile.name}</span>
                        <button
                          type="button"
                          onClick={() => setFormJdFile(null)}
                          className="text-[#B91C1C] hover:text-[#991B1B] text-xs font-bold p-1 cursor-pointer shrink-0 ml-2"
                          title="Remove JD PDF"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <span className="text-xs text-[#6B6E8C] italic">No JD brochure selected yet</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Multi-Role Positions Builder */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-bold text-[#141632] block">
                      Job Roles & Positions ({formRoles.length})
                    </span>
                    <p className="text-[11px] text-[#6B6E8C]">
                      Company can hire for multiple roles. Students will choose their desired role during application.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={handleAddRole}
                    className="px-3 py-1.5 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold flex items-center gap-1.5 shadow-2xs transition-colors cursor-pointer shrink-0"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Another Role</span>
                  </button>
                </div>

                <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
                  {formRoles.map((role, idx) => (
                    <div key={idx} className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4 space-y-3">
                      <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-2">
                        <div className="flex items-center gap-2">
                          <span className="w-5 h-5 rounded-full bg-[#2E5BFF] text-white flex items-center justify-center text-[10px] font-bold">
                            {idx + 1}
                          </span>
                          <span className="font-bold text-[#141632] text-xs">
                            {role.title ? role.title : `Role #${idx + 1}`}
                          </span>
                        </div>
                        {formRoles.length > 1 && (
                          <button
                            type="button"
                            onClick={() => handleRemoveRole(idx)}
                            className="text-[#B91C1C] hover:text-[#991B1B] text-[11px] font-semibold flex items-center gap-1 cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            <span>Remove</span>
                          </button>
                        )}
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">Role Title *</label>
                          <input
                            type="text"
                            required
                            placeholder="e.g. Software Engineer"
                            value={role.title}
                            onChange={(e) => handleUpdateRole(idx, "title", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          />
                        </div>
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">Employment Type</label>
                          <select
                            value={role.job_type}
                            onChange={(e) => handleUpdateRole(idx, "job_type", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          >
                            <option value="Full Time">Full Time</option>
                            <option value="Internship">Internship</option>
                            <option value="Internship + PPO">Internship + PPO</option>
                            <option value="Contract">Contract</option>
                          </select>
                        </div>
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">Location</label>
                          <input
                            type="text"
                            placeholder="e.g. Bengaluru / Hybrid"
                            value={role.location}
                            onChange={(e) => handleUpdateRole(idx, "location", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          />
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">CTC Display (INR)</label>
                          <input
                            type="text"
                            placeholder="e.g. INR 8,50,000"
                            value={role.ctc_display}
                            onChange={(e) => handleUpdateRole(idx, "ctc_display", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          />
                        </div>
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">Openings / Vacancies</label>
                          <input
                            type="number"
                            min={1}
                            placeholder="e.g. 15"
                            value={role.openings}
                            onChange={(e) => handleUpdateRole(idx, "openings", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          />
                        </div>
                        <div>
                          <label className="text-[#6B6E8C] block mb-1">Joining Date / Window</label>
                          <input
                            type="text"
                            placeholder="e.g. July 2027"
                            value={role.joining_date_text}
                            onChange={(e) => handleUpdateRole(idx, "joining_date_text", e.target.value)}
                            className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                          />
                        </div>
                      </div>

                      <div>
                        <label className="text-[#6B6E8C] block mb-1">Role Description</label>
                        <textarea
                          rows={2}
                          placeholder="Specific day-to-day responsibilities, requirements, and deliverables for this role..."
                          value={role.description}
                          onChange={(e) => handleUpdateRole(idx, "description", e.target.value)}
                          className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                        />
                      </div>

                      <div>
                        <label className="text-[#6B6E8C] block mb-1">Required Skills (Comma separated)</label>
                        <input
                          type="text"
                          placeholder="e.g. Python, SQL, Docker, React"
                          value={role.required_skills}
                          onChange={(e) => handleUpdateRole(idx, "required_skills", e.target.value)}
                          className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Cutoff Criteria */}
              <div className="space-y-1.5">
                <span className="font-bold text-[#141632] block">Academic Eligibility Cutoffs</span>
                <p className="text-[11px] text-[#6B6E8C]">Leave empty if there is no minimum cutoff.</p>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-1">
                  <div>
                    <label className="text-[#6B6E8C] block mb-1">Min 10th %</label>
                    <input
                      type="number"
                      step="0.1"
                      placeholder="e.g. 60.0"
                      value={formMinTenth}
                      onChange={(e) => setFormMinTenth(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="text-[#6B6E8C] block mb-1">Min 12th / Diploma %</label>
                    <input
                      type="number"
                      step="0.1"
                      placeholder="e.g. 60.0"
                      value={formMinTwelfth}
                      onChange={(e) => setFormMinTwelfth(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="text-[#6B6E8C] block mb-1">Min College CGPA</label>
                    <input
                      type="number"
                      step="0.01"
                      placeholder="e.g. 6.5"
                      value={formMinCgpa}
                      onChange={(e) => setFormMinCgpa(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                  <div>
                    <label className="text-[#6B6E8C] block mb-1">Max Active Backlogs</label>
                    <input
                      type="number"
                      placeholder="e.g. 0"
                      value={formMaxBacklogs}
                      onChange={(e) => setFormMaxBacklogs(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                    />
                  </div>
                </div>
              </div>

              {/* Bond Details */}
              <div className="bg-[#F7F6FB] border border-[#EEEDF5] rounded-2xl p-4 space-y-3">
                <label className="flex items-center gap-2 font-bold text-[#141632] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={formBondRequired}
                    onChange={(e) => setFormBondRequired(e.target.checked)}
                    className="rounded text-[#2E5BFF] accent-[#2E5BFF]"
                  />
                  <span>Service Agreement / Bond Required</span>
                </label>
                {formBondRequired && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Bond Duration Text</label>
                      <input
                        type="text"
                        placeholder="e.g. 1.5 Years post confirmation"
                        value={formBondDurationText}
                        onChange={(e) => setFormBondDurationText(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                    <div>
                      <label className="text-[#6B6E8C] block mb-1">Bond Amount / Terms Text</label>
                      <input
                        type="text"
                        placeholder="e.g. INR 1,50,000 / 90 days notice"
                        value={formBondAmountText}
                        onChange={(e) => setFormBondAmountText(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[#6B6E8C] block mb-1">Bond & Service Agreement Notes</label>
                      <input
                        type="text"
                        placeholder="e.g. Standard service agreement applicable post probation confirmation."
                        value={formBondDetails}
                        onChange={(e) => setFormBondDetails(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs text-[#141632]"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* Company Overview & Selection Process */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Company Overview</label>
                  <textarea
                    rows={2}
                    value={formCompanyOverview}
                    onChange={(e) => setFormCompanyOverview(e.target.value)}
                    placeholder="Brief background about the recruiting organization..."
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                  />
                </div>
                <div>
                  <label className="font-semibold text-[#3A3D5C] block mb-1">Selection Procedure</label>
                  <textarea
                    rows={2}
                    value={formSelectionProcess}
                    onChange={(e) => setFormSelectionProcess(e.target.value)}
                    placeholder="e.g. Online Assessment -> Technical Interview -> HR Round"
                    className="w-full px-3 py-2 rounded-xl border border-[#EEEDF5] text-xs text-[#141632]"
                  />
                </div>
              </div>

              {/* Form Buttons */}
              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#EEEDF5]">
                <button
                  type="button"
                  onClick={() => setIsCreateOpen(false)}
                  className="px-4 py-2 rounded-xl border border-[#EEEDF5] text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingDrive}
                  className="px-5 py-2 rounded-xl bg-[#2E5BFF] hover:bg-[#2348E6] text-white text-xs font-semibold shadow-xs disabled:opacity-50 cursor-pointer"
                >
                  {submittingDrive ? "Launching..." : "Publish Drive"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default DrivesPage
