import React, { useEffect, useState } from "react"
import {
  Building2,
  Search,
  Plus,
  Mail,
  CheckCircle2,
  ExternalLink,
  Globe,
  UserCheck,
  Shield,
  Key,
  RefreshCw,
  Briefcase,
  Phone,
  X,
  Copy,
  Check,
} from "lucide-react"
import { api } from "../lib/api"

export interface CompanyItem {
  id: number
  legal_name: string
  trade_name?: string
  website: string
  industry: string
  description?: string
  partnership_status?: string
  partnership_tier?: string
  created_at: string
  contact_person?: string
  contact_email?: string
  contact_phone?: string
  mode?: "MANAGED" | "SELF_SERVE"
  has_active_recruiter?: boolean
  active_drives_count?: number
}

interface CompaniesPageProps {
  onNavigateToDrives?: (companyId?: number) => void
}

export const CompaniesPage: React.FC<CompaniesPageProps> = ({ onNavigateToDrives }) => {
  const [companies, setCompanies] = useState<CompanyItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState("")
  const [modeFilter, setModeFilter] = useState<string>("ALL")
  const [tierFilter, setTierFilter] = useState<string>("ALL")
  const [feedback, setFeedback] = useState<{ message: string; type: "success" | "error" } | null>(null)

  // Modals state
  const [isAddOpen, setIsAddOpen] = useState(false)
  const [isInviteOpen, setIsInviteOpen] = useState(false)
  const [grantAccessComp, setGrantAccessComp] = useState<CompanyItem | null>(null)
  const [generatedInviteLink, setGeneratedInviteLink] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  // Form states
  const [addForm, setAddForm] = useState({
    legal_name: "",
    trade_name: "",
    website: "",
    industry: "Information Technology & Services",
    partnership_tier: "CORE",
    contact_person: "",
    contact_email: "",
    contact_phone: "",
    mode: "MANAGED",
    create_portal_login: false,
    login_password: "",
  })

  const [inviteForm, setInviteForm] = useState({
    company_name: "",
    contact_email: "",
    contact_person: "",
  })

  const [grantForm, setGrantForm] = useState({
    contact_person: "",
    contact_email: "",
    password: "",
    send_invite_only: false,
  })

  const fetchCompanies = async () => {
    setLoading(true)
    try {
      const data = await api.get<CompanyItem[]>("/companies")
      setCompanies(Array.isArray(data) ? data : [])
    } catch (err: any) {
      setCompanies([])
      setFeedback({ message: err.message || "Failed to load partner companies", type: "error" })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchCompanies()
  }, [])

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api.post("/companies/direct", {
        legal_name: addForm.legal_name.trim(),
        trade_name: addForm.trade_name.trim() || undefined,
        website: addForm.website.trim(),
        industry: addForm.industry.trim(),
        partnership_tier: addForm.partnership_tier,
        contact_person: addForm.contact_person.trim() || undefined,
        contact_email: addForm.contact_email.trim() || undefined,
        contact_phone: addForm.contact_phone.trim() || undefined,
        mode: addForm.create_portal_login ? "SELF_SERVE" : addForm.mode,
        create_portal_login: addForm.create_portal_login,
        login_password: addForm.create_portal_login ? addForm.login_password : undefined,
      })
      setFeedback({
        message: `Company '${addForm.legal_name}' onboarded successfully as a partner.`,
        type: "success",
      })
      setIsAddOpen(false)
      setAddForm({
        legal_name: "",
        trade_name: "",
        website: "",
        industry: "Information Technology & Services",
        partnership_tier: "CORE",
        contact_person: "",
        contact_email: "",
        contact_phone: "",
        mode: "MANAGED",
        create_portal_login: false,
        login_password: "",
      })
      fetchCompanies()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to add company", type: "error" })
    }
  }

  const handleInviteSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const res = await api.post<any>("/companies/invitations", {
        company_name: inviteForm.company_name.trim(),
        contact_email: inviteForm.contact_email.trim().toLowerCase(),
        contact_person: inviteForm.contact_person.trim() || undefined,
      })
      const token = res.invitation_token
      const fullUrl = `${window.location.origin}/invite/${token}`
      setGeneratedInviteLink(fullUrl)
      setFeedback({
        message: `Invitation generated for ${inviteForm.company_name}. Link is ready to share.`,
        type: "success",
      })
      fetchCompanies()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to issue company invitation", type: "error" })
    }
  }

  const handleGrantAccessSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!grantAccessComp) return
    try {
      const res = await api.post<any>(`/companies/${grantAccessComp.id}/grant-access`, {
        contact_person: grantForm.contact_person.trim(),
        contact_email: grantForm.contact_email.trim().toLowerCase(),
        password: grantForm.send_invite_only ? undefined : grantForm.password,
        send_invite_only: grantForm.send_invite_only,
      })
      if (res.mode === "INVITED" && res.invitation_token) {
        setGeneratedInviteLink(`${window.location.origin}/invite/${res.invitation_token}`)
      }
      setFeedback({
        message: res.message || `Portal access granted for ${grantAccessComp.legal_name}.`,
        type: "success",
      })
      setGrantAccessComp(null)
      setGrantForm({ contact_person: "", contact_email: "", password: "", send_invite_only: false })
      fetchCompanies()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to grant portal access", type: "error" })
    }
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  // Summary Metrics
  const totalCount = companies.length
  const managedCount = companies.filter((c) => c.mode !== "SELF_SERVE").length
  const selfServeCount = companies.filter((c) => c.mode === "SELF_SERVE").length
  const totalDrives = companies.reduce((acc, curr) => acc + (curr.active_drives_count || 0), 0)

  const filtered = companies.filter((c) => {
    const matchesSearch =
      c.legal_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (c.trade_name && c.trade_name.toLowerCase().includes(searchTerm.toLowerCase())) ||
      c.industry.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (c.contact_email && c.contact_email.toLowerCase().includes(searchTerm.toLowerCase()))

    const matchesMode =
      modeFilter === "ALL" ||
      (modeFilter === "SELF_SERVE" && c.mode === "SELF_SERVE") ||
      (modeFilter === "MANAGED" && c.mode !== "SELF_SERVE")

    const matchesTier = tierFilter === "ALL" || c.partnership_tier === tierFilter

    return matchesSearch && matchesMode && matchesTier
  })

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Building2 className="w-5 h-5 text-[#2E5BFF]" />
            <h1 className="text-xl font-bold text-[#141632]">Companies & Recruiting Partners</h1>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Hybrid corporate directory · Quick TPO manual onboarding and self-service recruiter invitations.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchCompanies}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            onClick={() => {
              setIsInviteOpen(true)
              setGeneratedInviteLink(null)
            }}
            className="px-3.5 py-2 rounded-xl text-xs font-semibold border border-[#2E5BFF]/30 bg-[#EEF2FF] text-[#2E5BFF] hover:bg-[#2E5BFF] hover:text-white flex items-center gap-2 transition-colors cursor-pointer"
          >
            <Mail className="w-3.5 h-3.5" /> Invite Recruiter
          </button>
          <button
            onClick={() => setIsAddOpen(true)}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white flex items-center gap-2 shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" /> Add Company
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`p-3 rounded-xl text-xs flex items-center justify-between border ${
            feedback.type === "success"
              ? "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
              : "bg-[#FFF1F2] border-[#FECDD3] text-[#9F1239]"
          }`}
        >
          <span>{feedback.message}</span>
          <button onClick={() => setFeedback(null)} className="underline text-[11px] cursor-pointer">
            Dismiss
          </button>
        </div>
      )}

      {/* KPI Metric Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border border-[#EEEDF5] rounded-2xl p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#6B6E8C]">
            <span className="text-xs font-medium">Total Partners</span>
            <Building2 className="w-4 h-4 text-[#2E5BFF]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">{totalCount}</div>
          <div className="text-[11px] text-[#6B6E8C] mt-0.5">Active institutional network</div>
        </div>

        <div className="bg-white border border-[#EEEDF5] rounded-2xl p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#6B6E8C]">
            <span className="text-xs font-medium">Managed (TPO-Assisted)</span>
            <Shield className="w-4 h-4 text-[#F59E0B]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">{managedCount}</div>
          <div className="text-[11px] text-[#6B6E8C] mt-0.5">TPO manages drives & shortlists</div>
        </div>

        <div className="bg-white border border-[#EEEDF5] rounded-2xl p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#6B6E8C]">
            <span className="text-xs font-medium">Self-Serve Partners</span>
            <UserCheck className="w-4 h-4 text-[#10B981]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">{selfServeCount}</div>
          <div className="text-[11px] text-[#6B6E8C] mt-0.5">Recruiter portal credentials active</div>
        </div>

        <div className="bg-white border border-[#EEEDF5] rounded-2xl p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#6B6E8C]">
            <span className="text-xs font-medium">Active Drives</span>
            <Briefcase className="w-4 h-4 text-[#8B5CF6]" />
          </div>
          <div className="text-2xl font-bold text-[#141632] mt-1">{totalDrives}</div>
          <div className="text-[11px] text-[#6B6E8C] mt-0.5">Current recruitment operations</div>
        </div>
      </div>

      {/* Directory Table with Search & Filters */}
      <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs">
        <div className="p-4 border-b border-[#EEEDF5] flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 flex-1">
            <div className="w-72 relative">
              <Search className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search companies by name, sector, or HR email..."
                className="w-full h-8 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
              />
            </div>

            <select
              value={modeFilter}
              onChange={(e) => setModeFilter(e.target.value)}
              className="h-8 px-2.5 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#3A3D5C]"
            >
              <option value="ALL">All Modes</option>
              <option value="MANAGED">Managed (TPO)</option>
              <option value="SELF_SERVE">Self-Serve (Portal)</option>
            </select>

            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              className="h-8 px-2.5 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#3A3D5C]"
            >
              <option value="ALL">All Tiers</option>
              <option value="CORE">Core Band</option>
              <option value="DREAM">Dream Band</option>
              <option value="MARQUEE">Marquee Band</option>
              <option value="STANDARD">Standard Band</option>
            </select>
          </div>

          <div className="text-xs text-[#6B6E8C]">
            Showing <strong className="text-[#141632]">{filtered.length}</strong> of {companies.length} companies
          </div>
        </div>

        {loading ? (
          <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
            <RefreshCw className="w-5 h-5 text-[#2E5BFF] animate-spin" />
            <span>Loading company directory from database...</span>
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center flex flex-col items-center justify-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
              <Building2 className="w-6 h-6 text-[#B7B9CC]" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#141632]">No Companies Found</h3>
              <p className="text-xs text-[#6B6E8C] max-w-sm mt-1">
                {searchTerm || modeFilter !== "ALL" || tierFilter !== "ALL"
                  ? "No companies match the selected search or filter criteria."
                  : "No recruiting partner companies have been onboarded yet. Click '+ Add Company' to add your first employer partner."}
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                <tr>
                  <th className="py-3 px-4">Company & Website</th>
                  <th className="py-3 px-4">Industry Sector</th>
                  <th className="py-3 px-4">Partnership Mode</th>
                  <th className="py-3 px-4">Tier Band</th>
                  <th className="py-3 px-4">Primary HR Contact</th>
                  <th className="py-3 px-4">Active Drives</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {filtered.map((comp) => {
                  const isSelfServe = comp.mode === "SELF_SERVE"
                  return (
                    <tr key={comp.id} className="hover:bg-[#F7F6FB]/60 transition-colors">
                      <td className="py-3 px-4">
                        <div className="font-bold text-[#141632] flex items-center gap-1.5">
                          <span>{comp.legal_name}</span>
                          {comp.trade_name && (
                            <span className="text-[10px] font-normal text-[#6B6E8C]">({comp.trade_name})</span>
                          )}
                        </div>
                        <a
                          href={comp.website.startsWith("http") ? comp.website : `https://${comp.website}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-[11px] text-[#2E5BFF] hover:underline flex items-center gap-1 mt-0.5"
                        >
                          <Globe className="w-3 h-3" />
                          <span>{comp.website.replace(/^https?:\/\//, "")}</span>
                          <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      </td>

                      <td className="py-3 px-4 text-[#3A3D5C]">{comp.industry}</td>

                      <td className="py-3 px-4">
                        {isSelfServe ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#10B981] bg-[#ECFDF5] px-2.5 py-0.5 rounded-full">
                            <UserCheck className="w-3 h-3" /> Self-Serve (Portal)
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#6B6E8C] bg-[#F7F6FB] px-2.5 py-0.5 rounded-full border border-[#EEEDF5]">
                            <Shield className="w-3 h-3 text-[#F59E0B]" /> Managed (TPO)
                          </span>
                        )}
                      </td>

                      <td className="py-3 px-4">
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded-md ${
                            comp.partnership_tier === "MARQUEE"
                              ? "bg-[#FAF5FF] text-[#9333EA] border border-[#E9D5FF]"
                              : comp.partnership_tier === "DREAM"
                              ? "bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]"
                              : comp.partnership_tier === "CORE"
                              ? "bg-[#ECFDF5] text-[#059669] border border-[#A7F3D0]"
                              : "bg-[#F7F6FB] text-[#4B5563] border border-[#EEEDF5]"
                          }`}
                        >
                          {comp.partnership_tier || "STANDARD"}
                        </span>
                      </td>

                      <td className="py-3 px-4">
                        {comp.contact_email ? (
                          <div>
                            <div className="font-semibold text-[#141632]">
                              {comp.contact_person || "Corporate HR"}
                            </div>
                            <div className="text-[11px] text-[#6B6E8C] flex items-center gap-1">
                              <Mail className="w-2.5 h-2.5" /> {comp.contact_email}
                            </div>
                            {comp.contact_phone && (
                              <div className="text-[10px] text-[#B7B9CC] flex items-center gap-1">
                                <Phone className="w-2.5 h-2.5" /> {comp.contact_phone}
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-[11px] text-[#B7B9CC]">Not provided</span>
                        )}
                      </td>

                      <td className="py-3 px-4">
                        <span className="font-bold text-xs text-[#141632]">
                          {comp.active_drives_count || 0}
                        </span>{" "}
                        <span className="text-[10px] text-[#6B6E8C]">drives</span>
                      </td>

                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {!isSelfServe && (
                            <button
                              onClick={() => {
                                setGrantAccessComp(comp)
                                setGrantForm({
                                  contact_person: comp.contact_person || "",
                                  contact_email: comp.contact_email || "",
                                  password: "",
                                  send_invite_only: false,
                                })
                              }}
                              title="Upgrade to Self-Serve: Grant Portal Credentials or Invite"
                              className="flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#2E5BFF]/30 bg-[#EEF2FF] text-[#2E5BFF] text-xs font-semibold hover:bg-[#2E5BFF] hover:text-white transition-colors cursor-pointer"
                            >
                              <Key className="w-3 h-3" />
                              <span>Grant Access</span>
                            </button>
                          )}

                          {onNavigateToDrives && (
                            <button
                              onClick={() => onNavigateToDrives(comp.id)}
                              title="Create Placement Drive for this Company"
                              className="flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#EEEDF5] bg-white text-[#3A3D5C] text-xs font-semibold hover:bg-[#F7F6FB] transition-colors cursor-pointer"
                            >
                              <Briefcase className="w-3 h-3 text-[#2E5BFF]" />
                              <span>Create Drive</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ===================== MODAL: QUICK ADD COMPANY (PATH A) ===================== */}
      {isAddOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-lg w-full overflow-hidden">
            <div className="p-5 border-b border-[#EEEDF5] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center">
                  <Building2 className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-[#141632]">Add Recruiting Partner Company</h3>
                  <p className="text-[11px] text-[#6B6E8C]">Quick TPO Manual Onboarding (Scenario C)</p>
                </div>
              </div>
              <button
                onClick={() => setIsAddOpen(false)}
                className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleAddSubmit} className="p-5 space-y-4 max-h-[80vh] overflow-y-auto">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Company Legal Name *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Capgemini India"
                    value={addForm.legal_name}
                    onChange={(e) => setAddForm({ ...addForm, legal_name: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Brand / Trade Name
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Capgemini"
                    value={addForm.trade_name}
                    onChange={(e) => setAddForm({ ...addForm, trade_name: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Official Website URL *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. https://capgemini.com"
                    value={addForm.website}
                    onChange={(e) => setAddForm({ ...addForm, website: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Industry Sector *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. IT Services & Consulting"
                    value={addForm.industry}
                    onChange={(e) => setAddForm({ ...addForm, industry: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Partnership Tier Band *
                </label>
                <select
                  value={addForm.partnership_tier}
                  onChange={(e) => setAddForm({ ...addForm, partnership_tier: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                >
                  <option value="CORE">CORE (Mass / Standard Campus Hiring)</option>
                  <option value="DREAM">DREAM (High Compensation Tier)</option>
                  <option value="MARQUEE">MARQUEE (Premium Tier &gt; ₹15 LPA)</option>
                  <option value="STANDARD">STANDARD (General Partner)</option>
                </select>
              </div>

              {/* HR Contact Section */}
              <div className="pt-2 border-t border-[#EEEDF5]">
                <span className="text-[11px] font-bold text-[#6B6E8C] uppercase tracking-wider block mb-2">
                  Corporate HR Contact Details
                </span>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-[#141632] mb-1">
                      HR Contact Person
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. Ankit Verma"
                      value={addForm.contact_person}
                      onChange={(e) => setAddForm({ ...addForm, contact_person: e.target.value })}
                      className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-[#141632] mb-1">
                      HR Official Email
                    </label>
                    <input
                      type="email"
                      placeholder="e.g. campus.recruiting@capgemini.com"
                      value={addForm.contact_email}
                      onChange={(e) => setAddForm({ ...addForm, contact_email: e.target.value })}
                      className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                  </div>
                </div>

                <div className="mt-3">
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    HR Phone Number (Optional)
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. +91 9876543210"
                    value={addForm.contact_phone}
                    onChange={(e) => setAddForm({ ...addForm, contact_phone: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              {/* Portal Login Checkbox */}
              <div className="p-3 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl space-y-2">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={addForm.create_portal_login}
                    onChange={(e) => setAddForm({ ...addForm, create_portal_login: e.target.checked })}
                    className="rounded text-[#2E5BFF]"
                  />
                  <span className="text-xs font-semibold text-[#141632]">
                    Provision Recruiter Portal Login immediately? (Self-Serve Mode)
                  </span>
                </label>
                {addForm.create_portal_login && (
                  <div className="pt-2">
                    <label className="block text-xs font-semibold text-[#141632] mb-1">
                      Set Initial Recruiter Password *
                    </label>
                    <input
                      type="password"
                      required
                      minLength={8}
                      placeholder="Set password for HR login..."
                      value={addForm.login_password}
                      onChange={(e) => setAddForm({ ...addForm, login_password: e.target.value })}
                      className="w-full h-9 px-3 text-xs bg-white border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                    <span className="text-[10px] text-[#6B6E8C] mt-0.5 block">
                      The recruiter can log in directly using the HR Official Email and this password.
                    </span>
                  </div>
                )}
              </div>

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setIsAddOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Onboard Company
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================== MODAL: INVITE RECRUITER (PATH B) ===================== */}
      {isInviteOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-md w-full overflow-hidden">
            <div className="p-5 border-b border-[#EEEDF5] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center">
                  <Mail className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-[#141632]">Invite Company Recruiter</h3>
                  <p className="text-[11px] text-[#6B6E8C]">Generate Single-Use Corporate Activation Link</p>
                </div>
              </div>
              <button
                onClick={() => {
                  setIsInviteOpen(false)
                  setGeneratedInviteLink(null)
                }}
                className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleInviteSubmit} className="p-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Company Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Amazon Web Services"
                  value={inviteForm.company_name}
                  onChange={(e) => setInviteForm({ ...inviteForm, company_name: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Corporate HR Email Address *
                </label>
                <input
                  type="email"
                  required
                  placeholder="e.g. campus-recruiting@amazon.com"
                  value={inviteForm.contact_email}
                  onChange={(e) => setInviteForm({ ...inviteForm, contact_email: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  HR Contact Name (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Sarah Jenkins (Talent Acquisition Lead)"
                  value={inviteForm.contact_person}
                  onChange={(e) => setInviteForm({ ...inviteForm, contact_person: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              {generatedInviteLink && (
                <div className="p-3 bg-[#ECFDF5] border border-[#A7F3D0] rounded-xl space-y-2">
                  <div className="text-xs font-bold text-[#065F46] flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
                    Invitation Link Generated!
                  </div>
                  <div className="p-2 bg-white rounded-lg border border-[#A7F3D0] text-[11px] font-mono text-[#065F46] break-all">
                    {generatedInviteLink}
                  </div>
                  <button
                    type="button"
                    onClick={() => copyToClipboard(generatedInviteLink)}
                    className="w-full py-1.5 bg-[#10B981] hover:bg-[#059669] text-white text-xs font-semibold rounded-lg flex items-center justify-center gap-1.5 cursor-pointer transition-colors"
                  >
                    {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copied ? "Copied Link!" : "Copy Link to Share"}</span>
                  </button>
                </div>
              )}

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setIsInviteOpen(false)
                    setGeneratedInviteLink(null)
                  }}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Generate Invitation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================== MODAL: GRANT PORTAL ACCESS ===================== */}
      {grantAccessComp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-md w-full overflow-hidden">
            <div className="p-5 border-b border-[#EEEDF5] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center">
                  <Key className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-[#141632]">Grant Portal Access</h3>
                  <p className="text-[11px] text-[#6B6E8C]">{grantAccessComp.legal_name}</p>
                </div>
              </div>
              <button
                onClick={() => setGrantAccessComp(null)}
                className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleGrantAccessSubmit} className="p-5 space-y-4">
              <div className="p-3 bg-[#EEF2FF]/60 border border-[#2E5BFF]/20 rounded-xl text-xs text-[#2E5BFF] flex items-start gap-2">
                <Shield className="w-4 h-4 shrink-0 mt-0.5" />
                <span>
                  Granting portal credentials enables corporate recruiters to log in, review applicant resumes, score rounds, and issue offers.
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Recruiter Contact Person *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Ankit Verma"
                  value={grantForm.contact_person}
                  onChange={(e) => setGrantForm({ ...grantForm, contact_person: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Recruiter Official Email *
                </label>
                <input
                  type="email"
                  required
                  placeholder="e.g. ankit.verma@company.com"
                  value={grantForm.contact_email}
                  onChange={(e) => setGrantForm({ ...grantForm, contact_email: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Initial Password (min 8 characters) *
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  placeholder="Set initial password for recruiter..."
                  value={grantForm.password}
                  onChange={(e) => setGrantForm({ ...grantForm, password: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setGrantAccessComp(null)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Grant Credentials
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}