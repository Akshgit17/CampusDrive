import React, { useEffect, useState } from "react"
import {
  Shield,
  Search,
  Filter,
  Eye,
  Lock,
  X,
  FileCode,
  RefreshCw,
} from "lucide-react"
import { api } from "../lib/api"

export interface AuditItem {
  id: number
  action: string
  resource_type: string
  resource_id: string
  actor_name: string
  actor_role: string
  created_at: string
  ip_address: string
  reason?: string | null
  before_state?: any
  after_state?: any
}

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState("")
  const [selectedAction, setSelectedAction] = useState("ALL")
  const [activeDiffModal, setActiveDiffModal] = useState<AuditItem | null>(null)

  const fetchLogs = async () => {
    setLoading(true)
    try {
      const data = await api.get<any[]>("/audit-logs")
      const mapped: AuditItem[] = (Array.isArray(data) ? data : []).map((item: any) => ({
        id: item.id,
        action: item.action || "SYSTEM_EVENT",
        resource_type: item.resource_type || "entity",
        resource_id: String(item.resource_id || "N/A"),
        actor_name: item.actor_name || "System Actor",
        actor_role: item.actor_role || "AUTOMATED",
        created_at: item.created_at ? new Date(item.created_at).toLocaleString() : "Recently",
        ip_address: item.ip_address || "127.0.0.1",
        reason: item.reason,
        before_state: item.before_state,
        after_state: item.after_state,
      }))
      setLogs(mapped)
    } catch {
      setLogs([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchLogs()
  }, [])

  const actions = ["ALL", ...Array.from(new Set(logs.map((l) => l.action).filter(Boolean)))]

  const filteredLogs = logs.filter((item) => {
    const matchesSearch =
      item.action.toLowerCase().includes(searchTerm.toLowerCase()) ||
      item.resource_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      item.actor_name.toLowerCase().includes(searchTerm.toLowerCase())
    const matchesAction = selectedAction === "ALL" || item.action === selectedAction
    return matchesSearch && matchesAction
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#EF4444]" />
            <h1 className="text-xl font-bold text-[#141632]">
              Tamper-Evident System Audit Trail
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#ECFDF5] text-[#065F46] flex items-center gap-1">
              <Lock className="w-3 h-3 text-[#10B981]" />
              Append-Only Ledger
            </span>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Immutable operation ledger capturing actor identities, state diffs, client IPs, and compliance reasons.
          </p>
        </div>

        <button
          onClick={fetchLogs}
          disabled={loading}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white border border-[#EEEDF5] p-3 rounded-2xl flex flex-col md:flex-row items-center justify-between gap-3 shadow-xs">
        <div className="w-full md:w-80 relative">
          <Search className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search action, resource ID, or actor..."
            className="w-full h-9 pl-9 pr-4 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
          />
        </div>

        <div className="flex items-center gap-2 overflow-x-auto w-full md:w-auto">
          <span className="text-xs text-[#6B6E8C] font-medium flex items-center gap-1 pl-1">
            <Filter className="w-3.5 h-3.5" /> Filter:
          </span>
          {actions.map((act) => (
            <button
              key={act}
              onClick={() => setSelectedAction(act)}
              className={`px-3 py-1 rounded-full text-xs font-semibold whitespace-nowrap transition-colors ${
                selectedAction === act
                  ? "bg-[#141632] text-white"
                  : "bg-[#F7F6FB] text-[#6B6E8C] hover:bg-[#EEEDF5]"
              }`}
            >
              {act === "ALL" ? "All Events" : act.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      </div>

      {/* Audit Log Table */}
      <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs">
        {loading ? (
          <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
            <RefreshCw className="w-5 h-5 text-[#2E5BFF] animate-spin" />
            <span>Loading immutable audit ledger...</span>
          </div>
        ) : filteredLogs.length === 0 ? (
          <div className="p-12 text-center flex flex-col items-center justify-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
              <Shield className="w-6 h-6 text-[#B7B9CC]" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#141632]">No Audit Events Recorded</h3>
              <p className="text-xs text-[#6B6E8C] max-w-sm mt-1">
                {searchTerm || selectedAction !== "ALL"
                  ? "No audit events match your search criteria."
                  : "No administrative or state mutation events have been registered in the database ledger yet."}
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                <tr>
                  <th className="py-3 px-4">Event Action</th>
                  <th className="py-3 px-4">Resource Target</th>
                  <th className="py-3 px-4">Actor</th>
                  <th className="py-3 px-4">Timestamp & IP</th>
                  <th className="py-3 px-4">Justification</th>
                  <th className="py-3 px-4 text-right">Audit Diff</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEEDF5]">
                {filteredLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#F7F6FB]/60 transition-colors">
                    <td className="py-3 px-4">
                      <span className="font-mono font-bold text-xs text-[#2E5BFF]">
                        {log.action}
                      </span>
                      <div className="text-[10px] text-[#6B6E8C] font-mono">
                        Log #{log.id}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded-md bg-[#EEEDF5] text-[#3A3D5C] font-mono text-[11px]">
                        {log.resource_id}
                      </span>
                      <div className="text-[10px] text-[#6B6E8C] capitalize mt-0.5">
                        {log.resource_type.replace(/_/g, " ")}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-bold text-[#141632]">{log.actor_name}</div>
                      <div className="text-[10px] text-[#6B6E8C]">{log.actor_role}</div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="text-[#3A3D5C]">{log.created_at}</div>
                      <div className="text-[10px] text-[#6B6E8C] font-mono">{log.ip_address}</div>
                    </td>
                    <td className="py-3 px-4 max-w-xs truncate text-[#6B6E8C]">
                      {log.reason || "System automated state update"}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => setActiveDiffModal(log)}
                        className="px-2.5 py-1 rounded-lg border border-[#EEEDF5] hover:bg-[#EEF2FF] text-[#2E5BFF] font-semibold text-xs transition-colors inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Eye className="w-3.5 h-3.5" /> View Diff
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Diff Inspector Modal */}
      {activeDiffModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#141632]/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-[#EEEDF5] shadow-2xl max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-[#EEEDF5] pb-3">
              <div className="flex items-center gap-2">
                <FileCode className="w-5 h-5 text-[#2E5BFF]" />
                <h3 className="font-bold text-sm text-[#141632]">
                  Audit State Diff — {activeDiffModal.action}
                </h3>
              </div>
              <button
                onClick={() => setActiveDiffModal(null)}
                className="w-7 h-7 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:bg-[#F7F6FB] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="text-xs text-[#6B6E8C] space-y-1">
              <div><strong className="text-[#141632]">Target:</strong> {activeDiffModal.resource_type} ({activeDiffModal.resource_id})</div>
              <div><strong className="text-[#141632]">Authorized Actor:</strong> {activeDiffModal.actor_name} ({activeDiffModal.actor_role})</div>
              <div><strong className="text-[#141632]">Reason:</strong> {activeDiffModal.reason}</div>
            </div>

            <div className="grid grid-cols-2 gap-3 pt-2">
              <div className="space-y-1.5">
                <span className="text-[11px] font-bold text-[#FF7A6B] uppercase tracking-wider">
                  Before State (JSON)
                </span>
                <pre className="p-3 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl text-[11px] font-mono text-[#3A3D5C] overflow-x-auto">
                  {JSON.stringify(activeDiffModal.before_state, null, 2) || "{}"}
                </pre>
              </div>

              <div className="space-y-1.5">
                <span className="text-[11px] font-bold text-[#10B981] uppercase tracking-wider">
                  After State (JSON)
                </span>
                <pre className="p-3 bg-[#ECFDF5]/50 border border-[#A7F3D0] rounded-xl text-[11px] font-mono text-[#065F46] overflow-x-auto">
                  {JSON.stringify(activeDiffModal.after_state, null, 2) || "{}"}
                </pre>
              </div>
            </div>

            <div className="pt-3 border-t border-[#EEEDF5] flex justify-end">
              <button
                onClick={() => setActiveDiffModal(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#141632] text-white hover:bg-[#23274A] cursor-pointer"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}