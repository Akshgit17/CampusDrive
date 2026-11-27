import React, { useEffect, useState } from "react"
import {
  Building2,
  Search,
  Plus,
  CheckCircle,
  AlertTriangle,
  Globe,
  RefreshCw,
  Edit2,
  Trash2,
  X,
  UserPlus,
  UserCheck,
  Shield,
} from "lucide-react"
import { api } from "../lib/api"

export interface InstitutionRowItem {
  id: number
  name: string
  code: string
  subdomain: string
  subscription_tier: "ENTERPRISE" | "STANDARD" | "TRIAL" | "PRO"
  seat_limit: number
  seats_used: number
  status: "ACTIVE" | "SUSPENDED" | "ONBOARDING"
  created_at?: string
  primary_tpo_name?: string
  primary_tpo_email?: string
}

export const SuperAdminPage: React.FC = () => {
  const [institutions, setInstitutions] = useState<InstitutionRowItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState("")
  const [feedback, setFeedback] = useState<{ message: string; type: "success" | "error" } | null>(null)

  // Modals state
  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [editingInst, setEditingInst] = useState<InstitutionRowItem | null>(null)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [assignTpoInst, setAssignTpoInst] = useState<InstitutionRowItem | null>(null)

  // Form states
  const [tpoForm, setTpoForm] = useState({
    full_name: "",
    email: "",
    password: "",
  })

  const [createForm, setCreateForm] = useState({
    name: "",
    code: "",
    subdomain: "",
    subscription_tier: "ENTERPRISE",
    seat_limit: 3000,
    primary_color: "#2E5BFF",
  })

  const [editForm, setEditForm] = useState({
    name: "",
    subscription_tier: "ENTERPRISE",
    seat_limit: 3000,
    status: "ACTIVE",
  })

  const fetchInstitutions = async () => {
    setLoading(true)
    try {
      const data = await api.get<any[]>("/institutions")
      const mapped: InstitutionRowItem[] = (Array.isArray(data) ? data : []).map((inst: any) => ({
        id: inst.id,
        name: inst.name || "Unnamed Institution",
        code: inst.code || "N/A",
        subdomain: inst.subdomain || "campus",
        subscription_tier: (inst.subscription_tier as any) || "STANDARD",
        seat_limit: inst.seat_limit || 3000,
        seats_used: inst.seats_used || 0,
        status: (inst.status as any) || (inst.is_active ? "ACTIVE" : "SUSPENDED"),
        created_at: inst.created_at ? new Date(inst.created_at).toLocaleDateString() : undefined,
        primary_tpo_name: inst.primary_tpo_name || undefined,
        primary_tpo_email: inst.primary_tpo_email || undefined,
      }))
      setInstitutions(mapped)
    } catch (err: any) {
      setInstitutions([])
      setFeedback({ message: err.message || "Failed to load institutions", type: "error" })
    } finally {
      setLoading(false)
    }
  }

  const handleAssignTpoSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!assignTpoInst) return
    try {
      await api.post(`/institutions/${assignTpoInst.id}/admins`, {
        full_name: tpoForm.full_name.trim(),
        email: tpoForm.email.trim().toLowerCase(),
        password: tpoForm.password,
        role: "INSTITUTION_ADMIN",
      })
      setFeedback({
        message: `Head TPO '${tpoForm.full_name}' successfully provisioned for '${assignTpoInst.name}'. They can now log in using '${tpoForm.email}'.`,
        type: "success",
      })
      setAssignTpoInst(null)
      setTpoForm({ full_name: "", email: "", password: "" })
      fetchInstitutions()
    } catch (err: any) {
      setFeedback({
        message: err.message || "Failed to provision TPO administrator.",
        type: "error",
      })
    }
  }

  useEffect(() => {
    fetchInstitutions()
  }, [])

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api.post("/institutions", {
        name: createForm.name.trim(),
        code: createForm.code.trim().toUpperCase(),
        subdomain: createForm.subdomain.trim().toLowerCase(),
        subscription_tier: createForm.subscription_tier,
        seat_limit: Number(createForm.seat_limit),
        primary_color: createForm.primary_color,
      })
      setFeedback({ message: `Institution '${createForm.name}' onboarded successfully.`, type: "success" })
      setIsCreateOpen(false)
      setCreateForm({
        name: "",
        code: "",
        subdomain: "",
        subscription_tier: "ENTERPRISE",
        seat_limit: 3000,
        primary_color: "#2E5BFF",
      })
      fetchInstitutions()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to onboard institution", type: "error" })
    }
  }

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editingInst) return
    try {
      await api.put(`/institutions/${editingInst.id}`, {
        name: editForm.name.trim(),
        subscription_tier: editForm.subscription_tier,
        seat_limit: Number(editForm.seat_limit),
        status: editForm.status,
      })
      setFeedback({ message: `Institution '${editForm.name}' updated successfully.`, type: "success" })
      setEditingInst(null)
      fetchInstitutions()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to update institution", type: "error" })
    }
  }

  const handleDeleteConfirm = async () => {
    if (!deletingId) return
    try {
      await api.delete(`/institutions/${deletingId}`)
      setFeedback({ message: "Institution deleted successfully from database.", type: "success" })
      setDeletingId(null)
      fetchInstitutions()
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to delete institution", type: "error" })
      setDeletingId(null)
    }
  }

  const handleToggleStatus = async (inst: InstitutionRowItem) => {
    const nextStatus = inst.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE"
    try {
      await api.put(`/institutions/${inst.id}`, { status: nextStatus })
      setInstitutions((prev) =>
        prev.map((item) => (item.id === inst.id ? { ...item, status: nextStatus } : item))
      )
      setFeedback({ message: `Institution status updated to ${nextStatus}.`, type: "success" })
    } catch (err: any) {
      setFeedback({ message: err.message || "Failed to update status", type: "error" })
    }
  }

  const openEditModal = (inst: InstitutionRowItem) => {
    setEditingInst(inst)
    setEditForm({
      name: inst.name,
      subscription_tier: inst.subscription_tier,
      seat_limit: inst.seat_limit,
      status: inst.status,
    })
  }

  const filtered = institutions.filter(
    (i) =>
      i.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      i.code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      i.subdomain.toLowerCase().includes(searchTerm.toLowerCase())
  )

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Building2 className="w-5 h-5 text-[#2E5BFF]" />
            <h1 className="text-xl font-bold text-[#141632]">
              Multi-Tenant Institutional Governance
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#141632] text-white">
              Super Admin
            </span>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Global institution lifecycle management, license quotas, subdomain provisioning, and corporate partnership oversight.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchInstitutions}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            onClick={() => setIsCreateOpen(true)}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white flex items-center gap-2 shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" /> Onboard Institution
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

      {/* Roster Table */}
      <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs">
        <div className="p-4 border-b border-[#EEEDF5] flex items-center justify-between">
          <div className="w-72 relative">
            <Search className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search institutions by name or code..."
              className="w-full h-8 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
            />
          </div>
          <div className="text-xs text-[#6B6E8C]">
            Total onboarded: <strong className="text-[#141632]">{institutions.length}</strong>
          </div>
        </div>

        {loading ? (
          <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
            <RefreshCw className="w-5 h-5 text-[#2E5BFF] animate-spin" />
            <span>Loading registered institutions from database...</span>
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center flex flex-col items-center justify-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
              <Building2 className="w-6 h-6 text-[#B7B9CC]" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#141632]">No Institutions Registered</h3>
              <p className="text-xs text-[#6B6E8C] max-w-sm mt-1">
                {searchTerm
                  ? "No institutions match your search query."
                  : "No tenant institutions exist in the database yet. Click 'Onboard Institution' to create the first campus tenant."}
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                <tr>
                  <th className="py-3 px-4">Institution</th>
                  <th className="py-3 px-4">Subdomain</th>
                  <th className="py-3 px-4">Placement Officer (TPO)</th>
                  <th className="py-3 px-4">Tier & Quota</th>
                  <th className="py-3 px-4">Seat Utilization</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {filtered.map((inst) => {
                  const limit = inst.seat_limit > 0 ? inst.seat_limit : 1
                  const utilPct = Math.min(100, Math.round((inst.seats_used / limit) * 100))
                  return (
                    <tr key={inst.id} className="hover:bg-[#F7F6FB]/60 transition-colors">
                      <td className="py-3 px-4">
                        <div className="font-bold text-[#141632]">{inst.name}</div>
                        <div className="font-mono text-[10px] text-[#6B6E8C]">Code: {inst.code}</div>
                      </td>
                      <td className="py-3 px-4">
                        <span className="font-mono text-xs text-[#2E5BFF] bg-[#EEF2FF] px-2 py-0.5 rounded-md flex items-center gap-1 w-max">
                          <Globe className="w-3 h-3" /> {inst.subdomain}.campusdrive.local
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        {inst.primary_tpo_email ? (
                          <div>
                            <div className="font-semibold text-[#141632] flex items-center gap-1">
                              <UserCheck className="w-3.5 h-3.5 text-[#10B981]" />
                              <span>{inst.primary_tpo_name || "Head TPO"}</span>
                            </div>
                            <div className="font-mono text-[11px] text-[#6B6E8C]">
                              {inst.primary_tpo_email}
                            </div>
                          </div>
                        ) : (
                          <span className="text-[11px] font-medium text-[#FF7A6B] bg-[#FFE9DC] px-2 py-0.5 rounded-md inline-flex items-center gap-1">
                            <AlertTriangle className="w-2.5 h-2.5" /> No TPO Assigned
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        <span className="font-bold text-[11px] text-[#3A3D5C]">
                          {inst.subscription_tier}
                        </span>
                        <div className="text-[10px] text-[#6B6E8C]">
                          Capacity: {inst.seat_limit.toLocaleString()} seats
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <div className="w-24 h-1.5 bg-[#EEEDF5] rounded-full overflow-hidden">
                            <div
                              className="h-full bg-gradient-to-r from-[#2E5BFF] to-[#8B5CF6] rounded-full"
                              style={{ width: `${utilPct}%` }}
                            />
                          </div>
                          <span className="font-mono text-[11px] text-[#6B6E8C]">
                            {inst.seats_used} / {inst.seat_limit} ({utilPct}%)
                          </span>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        {inst.status === "ACTIVE" ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#10B981] bg-[#ECFDF5] px-2.5 py-0.5 rounded-full">
                            <CheckCircle className="w-3 h-3" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#FF7A6B] bg-[#FFE9DC] px-2.5 py-0.5 rounded-full">
                            <AlertTriangle className="w-3 h-3" /> Suspended
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => {
                              setAssignTpoInst(inst)
                              setTpoForm({ full_name: "", email: "", password: "" })
                            }}
                            title="Assign Head TPO Admin"
                            className="flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#2E5BFF]/30 bg-[#EEF2FF] text-[#2E5BFF] text-xs font-semibold hover:bg-[#2E5BFF] hover:text-white transition-colors cursor-pointer"
                          >
                            <UserPlus className="w-3.5 h-3.5" />
                            <span>Assign TPO</span>
                          </button>
                          <button
                            onClick={() => handleToggleStatus(inst)}
                            title={inst.status === "ACTIVE" ? "Suspend Access" : "Activate Access"}
                            className={`px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                              inst.status === "ACTIVE"
                                ? "border-[#EEEDF5] text-[#C2410C] hover:bg-[#FFE9DC]"
                                : "border-[#A7F3D0] text-[#065F46] hover:bg-[#ECFDF5]"
                            }`}
                          >
                            {inst.status === "ACTIVE" ? "Suspend" : "Activate"}
                          </button>
                          <button
                            onClick={() => openEditModal(inst)}
                            title="Edit Details"
                            className="p-1.5 rounded-lg border border-[#EEEDF5] text-[#6B6E8C] hover:text-[#2E5BFF] hover:bg-[#EEF2FF] transition-colors cursor-pointer"
                          >
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => setDeletingId(inst.id)}
                            title="Delete Institution"
                            className="p-1.5 rounded-lg border border-[#EEEDF5] text-[#6B6E8C] hover:text-[#EF4444] hover:bg-[#FFF1F2] transition-colors cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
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

      {/* CREATE INSTITUTION MODAL */}
      {isCreateOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <Building2 className="w-5 h-5 text-[#2E5BFF]" />
                <h3 className="font-bold text-sm text-[#141632]">Onboard New Campus Tenant</h3>
              </div>
              <button
                onClick={() => setIsCreateOpen(false)}
                className="w-7 h-7 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Institution Full Legal Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Sahyadri Institute of Technology"
                  value={createForm.name}
                  onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Institutional Code *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. SIT"
                    value={createForm.code}
                    onChange={(e) => setCreateForm({ ...createForm, code: e.target.value.toUpperCase() })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Subdomain slug *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. sit"
                    value={createForm.subdomain}
                    onChange={(e) => setCreateForm({ ...createForm, subdomain: e.target.value.toLowerCase() })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] font-mono"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Subscription Tier
                  </label>
                  <select
                    value={createForm.subscription_tier}
                    onChange={(e) => setCreateForm({ ...createForm, subscription_tier: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  >
                    <option value="ENTERPRISE">ENTERPRISE</option>
                    <option value="PRO">PRO</option>
                    <option value="STANDARD">STANDARD</option>
                    <option value="TRIAL">TRIAL</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Student Seat Limit
                  </label>
                  <input
                    type="number"
                    min="10"
                    value={createForm.seat_limit}
                    onChange={(e) => setCreateForm({ ...createForm, seat_limit: Number(e.target.value) })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setIsCreateOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Confirm & Provision
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT INSTITUTION MODAL */}
      {editingInst && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <Edit2 className="w-5 h-5 text-[#2E5BFF]" />
                <h3 className="font-bold text-sm text-[#141632]">Edit Institution: {editingInst.code}</h3>
              </div>
              <button
                onClick={() => setEditingInst(null)}
                className="w-7 h-7 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleEditSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Institution Legal Name
                </label>
                <input
                  type="text"
                  required
                  value={editForm.name}
                  onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Subscription Tier
                  </label>
                  <select
                    value={editForm.subscription_tier}
                    onChange={(e) => setEditForm({ ...editForm, subscription_tier: e.target.value })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  >
                    <option value="ENTERPRISE">ENTERPRISE</option>
                    <option value="PRO">PRO</option>
                    <option value="STANDARD">STANDARD</option>
                    <option value="TRIAL">TRIAL</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Seat Limit
                  </label>
                  <input
                    type="number"
                    min="10"
                    value={editForm.seat_limit}
                    onChange={(e) => setEditForm({ ...editForm, seat_limit: Number(e.target.value) })}
                    className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Account Status
                </label>
                <select
                  value={editForm.status}
                  onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                >
                  <option value="ACTIVE">ACTIVE</option>
                  <option value="SUSPENDED">SUSPENDED</option>
                  <option value="ONBOARDING">ONBOARDING</option>
                </select>
              </div>

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setEditingInst(null)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DELETE CONFIRMATION DIALOG */}
      {deletingId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-sm w-full p-6 space-y-4">
            <div className="w-10 h-10 rounded-xl bg-[#FFF1F2] text-[#E11D48] flex items-center justify-center">
              <Trash2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold text-sm text-[#141632]">Delete Institution?</h3>
              <p className="text-xs text-[#6B6E8C] mt-1">
                Are you sure you want to permanently delete this institution? This operation will remove all associated departments and records from the database.
              </p>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setDeletingId(null)}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleDeleteConfirm}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#E11D48] hover:bg-[#BE123C] text-white cursor-pointer"
              >
                Delete Permanently
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ASSIGN TPO MODAL */}
      {assignTpoInst && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-md w-full overflow-hidden">
            <div className="p-5 border-b border-[#EEEDF5] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#EEF2FF] text-[#2E5BFF] flex items-center justify-center">
                  <UserPlus className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-[#141632]">Assign Head TPO</h3>
                  <p className="text-[11px] text-[#6B6E8C]">{assignTpoInst.name}</p>
                </div>
              </div>
              <button
                onClick={() => setAssignTpoInst(null)}
                className="p-1 rounded-lg text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleAssignTpoSubmit} className="p-5 space-y-4">
              <div className="p-3 bg-[#EEF2FF]/60 border border-[#2E5BFF]/20 rounded-xl text-xs text-[#2E5BFF] flex items-start gap-2">
                <Shield className="w-4 h-4 shrink-0 mt-0.5" />
                <span>
                  The Head TPO (Institution Admin) will hold full administrative custody of {assignTpoInst.name}'s placement portal, drives, student rosters, and policies.
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  TPO Officer Full Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Dr. Rajesh Sharma"
                  value={tpoForm.full_name}
                  onChange={(e) => setTpoForm({ ...tpoForm, full_name: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Official Email Address *
                </label>
                <input
                  type="email"
                  required
                  placeholder="e.g. tpo@medicaps.ac.in"
                  value={tpoForm.email}
                  onChange={(e) => setTpoForm({ ...tpoForm, email: e.target.value })}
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
                  placeholder="Set initial password..."
                  value={tpoForm.password}
                  onChange={(e) => setTpoForm({ ...tpoForm, password: e.target.value })}
                  className="w-full h-9 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                />
              </div>

              <div className="pt-3 border-t border-[#EEEDF5] flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setAssignTpoInst(null)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white cursor-pointer"
                >
                  Provision & Grant Access
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}