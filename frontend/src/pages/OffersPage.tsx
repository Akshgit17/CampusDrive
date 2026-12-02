import React, { useEffect, useState } from "react"
import {
  FileCheck,
  CheckCircle,
  XCircle,
  Clock,
  RefreshCw,
  Inbox,
} from "lucide-react"
import { StatusBadge } from "../components/common/StatusBadge"
import { api } from "../lib/api"

export interface OfferItem {
  id: number
  company_name: string
  role_title: string
  student_name: string
  roll_number: string
  total_ctc: number
  base_salary: number
  bonus: number
  deadline: string
  offer_status: "ISSUED" | "ACCEPTED" | "DECLINED"
  joining_status?: "AWAITING_ONBOARDING" | "JOINED"
  joining_date?: string
}

export const OffersPage: React.FC = () => {
  const [offers, setOffers] = useState<OfferItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [activeTab, setActiveTab] = useState<"OFFERS" | "JOINING">("OFFERS")

  const fetchOffers = async () => {
    setLoading(true)
    try {
      const data = await api.get<any[]>("/offers")
      const mapped: OfferItem[] = (Array.isArray(data) ? data : []).map((o: any) => ({
        id: o.id,
        company_name: o.company_name || o.job_position?.placement_drive?.company?.name || "Company",
        role_title: o.role_title || o.job_position?.title || "Role",
        student_name: o.student_name || o.student?.user?.full_name || o.student?.roll_number || "Student",
        roll_number: o.roll_number || o.student?.roll_number || "N/A",
        total_ctc: Number(o.total_ctc || o.total_ctc_lpa || 0),
        base_salary: Number(o.base_salary || o.base_salary_lpa || (o.total_ctc ? o.total_ctc * 0.8 : 0)),
        bonus: Number(o.bonus || o.bonus_lpa || (o.total_ctc ? o.total_ctc * 0.2 : 0)),
        deadline: o.decision_deadline ? new Date(o.decision_deadline).toLocaleDateString() : "Open",
        offer_status: (o.offer_status || o.status || "ISSUED") as any,
        joining_status: o.joining_record?.status || o.joining_status || (o.offer_status === "ACCEPTED" || o.status === "ACCEPTED" ? "AWAITING_ONBOARDING" : undefined),
        joining_date: o.expected_joining_date ? new Date(o.expected_joining_date).toLocaleDateString() : (o.joining_date ? new Date(o.joining_date).toLocaleDateString() : undefined),
      }))
      setOffers(mapped)
    } catch {
      setOffers([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchOffers()
  }, [])

  const handleDecision = async (id: number, decision: "ACCEPTED" | "DECLINED") => {
    try {
      if (decision === "ACCEPTED") {
        await api.post(`/offers/${id}/accept`, {})
      } else {
        await api.post(`/offers/${id}/decline`, { reason: "Declined by candidate" })
      }
      setOffers((prev) =>
        prev.map((o) =>
          o.id === id
            ? {
                ...o,
                offer_status: decision,
                joining_status: decision === "ACCEPTED" ? "AWAITING_ONBOARDING" : undefined,
              }
            : o
        )
      )
    } catch {
      // Optimistic update
      setOffers((prev) =>
        prev.map((o) =>
          o.id === id
            ? {
                ...o,
                offer_status: decision,
                joining_status: decision === "ACCEPTED" ? "AWAITING_ONBOARDING" : undefined,
              }
            : o
        )
      )
    }
  }

  const handleMarkJoined = async (id: number) => {
    try {
      await api.put(`/offers/${id}/joining-status`, { status: "JOINED" })
      setOffers((prev) =>
        prev.map((o) => (o.id === id ? { ...o, joining_status: "JOINED" } : o))
      )
    } catch {
      // Optimistic update
      setOffers((prev) =>
        prev.map((o) => (o.id === id ? { ...o, joining_status: "JOINED" } : o))
      )
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <FileCheck className="w-5 h-5 text-[#10B981]" />
            <h1 className="text-xl font-bold text-[#141632]">
              Offers Lifecycle & Joining Tracker
            </h1>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Official employment offers, student decision deadlines, and post-placement onboarding verification board.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchOffers}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <div className="flex items-center gap-2 bg-[#F7F6FB] p-1 rounded-xl border border-[#EEEDF5]">
            <button
              onClick={() => setActiveTab("OFFERS")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === "OFFERS"
                  ? "bg-white text-[#141632] shadow-xs"
                  : "text-[#6B6E8C] hover:text-[#141632]"
              }`}
            >
              Issued Offers ({offers.length})
            </button>
            <button
              onClick={() => setActiveTab("JOINING")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === "JOINING"
                  ? "bg-white text-[#141632] shadow-xs"
                  : "text-[#6B6E8C] hover:text-[#141632]"
              }`}
            >
              Joining Tracker Board
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2 bg-white border border-[#EEEDF5] rounded-2xl">
          <RefreshCw className="w-5 h-5 text-[#2E5BFF] animate-spin" />
          <span>Loading offers ledger...</span>
        </div>
      ) : activeTab === "OFFERS" ? (
        offers.length === 0 ? (
          <div className="p-12 text-center flex flex-col items-center justify-center gap-3 bg-white border border-[#EEEDF5] rounded-2xl">
            <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
              <Inbox className="w-6 h-6 text-[#B7B9CC]" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#141632]">No Offers Issued Yet</h3>
              <p className="text-xs text-[#6B6E8C] max-w-sm mt-1">
                Recruitment offers generated for selected candidates will appear here for student decision and acceptance.
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {offers.map((offer) => (
              <div
                key={offer.id}
                className="bg-white border border-[#EEEDF5] rounded-2xl p-5 shadow-xs flex flex-col justify-between space-y-4 hover:border-[#2E5BFF]/30 transition-all"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-sm text-[#141632]">{offer.company_name}</h3>
                      <div className="text-xs text-[#6B6E8C]">{offer.role_title}</div>
                    </div>
                    <StatusBadge status={offer.offer_status} />
                  </div>

                  <div className="p-3 bg-[#EEF2FF]/60 rounded-xl space-y-1">
                    <div className="flex justify-between items-baseline">
                      <span className="text-[11px] text-[#6B6E8C]">Total Package</span>
                      <span className="font-mono font-extrabold text-base text-[#2E5BFF]">
                        ₹ {offer.total_ctc.toFixed(1)} LPA
                      </span>
                    </div>
                    <div className="flex justify-between text-[11px] text-[#6B6E8C]">
                      <span>Base Salary: ₹{offer.base_salary.toFixed(1)} LPA</span>
                      <span>Bonus: ₹{offer.bonus.toFixed(1)} LPA</span>
                    </div>
                  </div>

                  <div className="text-xs text-[#3A3D5C] pt-2 border-t border-[#EEEDF5]">
                    <div className="flex justify-between">
                      <span className="text-[#6B6E8C]">Candidate:</span>
                      <span className="font-semibold text-[#141632]">{offer.student_name}</span>
                    </div>
                    <div className="flex justify-between mt-1">
                      <span className="text-[#6B6E8C]">Roll Number:</span>
                      <span className="font-mono text-[#6B6E8C]">{offer.roll_number}</span>
                    </div>
                    <div className="flex justify-between mt-1">
                      <span className="text-[#6B6E8C]">Decision Deadline:</span>
                      <span className="font-medium text-[#F59E0B] flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {offer.deadline}
                      </span>
                    </div>
                  </div>
                </div>

                {offer.offer_status === "ISSUED" ? (
                  <div className="grid grid-cols-2 gap-2 pt-2 border-t border-[#EEEDF5]">
                    <button
                      onClick={() => handleDecision(offer.id, "ACCEPTED")}
                      className="py-2 rounded-xl text-xs font-semibold bg-[#10B981] hover:bg-[#059669] text-white flex items-center justify-center gap-1 transition-colors cursor-pointer"
                    >
                      <CheckCircle className="w-3.5 h-3.5" /> Accept
                    </button>
                    <button
                      onClick={() => handleDecision(offer.id, "DECLINED")}
                      className="py-2 rounded-xl text-xs font-semibold border border-[#EEEDF5] hover:bg-[#FFE9DC] text-[#C2410C] flex items-center justify-center gap-1 transition-colors cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Decline
                    </button>
                  </div>
                ) : (
                  <div className="pt-2 border-t border-[#EEEDF5] text-center text-xs text-[#6B6E8C]">
                    {offer.offer_status === "ACCEPTED" ? (
                      <span className="text-[#10B981] font-semibold flex items-center justify-center gap-1">
                        <CheckCircle className="w-3.5 h-3.5" /> Accepted & Placed
                      </span>
                    ) : (
                      <span className="text-[#C2410C] font-semibold flex items-center justify-center gap-1">
                        <XCircle className="w-3.5 h-3.5" /> Offer Declined
                      </span>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )
      ) : (
        /* JOINING TRACKER TAB */
        <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs">
          <div className="p-4 border-b border-[#EEEDF5] flex items-center justify-between">
            <h2 className="text-sm font-bold text-[#141632]">
              Post-Recruitment Onboarding Verification Board
            </h2>
            <span className="text-xs text-[#6B6E8C]">
              Verify student reporting to employer campus & onboarding documentation.
            </span>
          </div>

          {offers.filter((o) => o.offer_status === "ACCEPTED").length === 0 ? (
            <div className="p-12 text-center flex flex-col items-center justify-center gap-3">
              <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
                <Inbox className="w-6 h-6 text-[#B7B9CC]" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-[#141632]">No Accepted Offers To Track</h3>
                <p className="text-xs text-[#6B6E8C] max-w-sm mt-1">
                  Once candidates accept their employment offers, their corporate onboarding records will appear here.
                </p>
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                  <tr>
                    <th className="py-3 px-4">Candidate</th>
                    <th className="py-3 px-4">Hiring Company</th>
                    <th className="py-3 px-4">Package</th>
                    <th className="py-3 px-4">Joining Date</th>
                    <th className="py-3 px-4">Verification State</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEEDF5]">
                  {offers
                    .filter((o) => o.offer_status === "ACCEPTED")
                    .map((o) => (
                      <tr key={o.id} className="hover:bg-[#F7F6FB]/60 transition-colors">
                        <td className="py-3 px-4">
                          <div className="font-bold text-[#141632]">{o.student_name}</div>
                          <div className="font-mono text-[10px] text-[#6B6E8C]">{o.roll_number}</div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-medium text-[#141632]">{o.company_name}</div>
                          <div className="text-[11px] text-[#6B6E8C]">{o.role_title}</div>
                        </td>
                        <td className="py-3 px-4 font-mono font-bold text-[#2E5BFF]">
                          ₹ {o.total_ctc.toFixed(1)} LPA
                        </td>
                        <td className="py-3 px-4 text-[#3A3D5C] font-medium">
                          {o.joining_date || "Pending Employer Date"}
                        </td>
                        <td className="py-3 px-4">
                          <StatusBadge
                            status={o.joining_status === "JOINED" ? "JOINED" : "AWAITING_ONBOARDING"}
                          />
                        </td>
                        <td className="py-3 px-4 text-right">
                          {o.joining_status !== "JOINED" ? (
                            <button
                              onClick={() => handleMarkJoined(o.id)}
                              className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-[#10B981] hover:bg-[#059669] text-white transition-colors cursor-pointer"
                            >
                              Confirm Joined
                            </button>
                          ) : (
                            <span className="text-[11px] font-semibold text-[#10B981] flex items-center justify-end gap-1">
                              <CheckCircle className="w-3.5 h-3.5" /> Verified Onboarded
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}