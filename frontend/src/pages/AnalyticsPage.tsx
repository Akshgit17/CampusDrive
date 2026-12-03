import React, { useEffect, useState } from "react"
import {
  BarChart3,
  Download,
  FileSpreadsheet,
  TrendingUp,
  Award,
  Users,
  RefreshCw,
  Inbox,
} from "lucide-react"
import { api } from "../lib/api"

export const AnalyticsPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<"OVERVIEW" | "NAAC" | "NIRF">("OVERVIEW")
  const [isExporting, setIsExporting] = useState<boolean>(false)
  const [loading, setLoading] = useState<boolean>(true)
  const [overview, setOverview] = useState<any | null>(null)
  const [naacData, setNaacData] = useState<any | null>(null)
  const [nirfData, setNirfData] = useState<any | null>(null)

  const loadData = async () => {
    setLoading(true)
    try {
      const [ov, naac, nirf] = await Promise.all([
        api.get("/analytics/overview").catch(() => null),
        api.get("/analytics/naac").catch(() => null),
        api.get("/analytics/nirf").catch(() => null),
      ])
      setOverview(ov)
      setNaacData(naac)
      setNirfData(nirf)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const handleExportNaac = async () => {
    setIsExporting(true)
    try {
      const res = await fetch("/api/v1/analytics/naac/export")
      if (!res.ok) throw new Error("Export failed")
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = "naac_criterion_5_2_1.csv"
      document.body.appendChild(a)
      a.click()
      a.remove()
    } catch {
      window.open("/api/v1/analytics/naac?format=csv", "_blank")
    } finally {
      setIsExporting(false)
    }
  }

  const handleExportNirf = async () => {
    setIsExporting(true)
    try {
      const res = await fetch("/api/v1/analytics/nirf/export")
      if (!res.ok) throw new Error("Export failed")
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = "nirf_placement_report.csv"
      document.body.appendChild(a)
      a.click()
      a.remove()
    } catch {
      window.open("/api/v1/analytics/nirf?format=csv", "_blank")
    } finally {
      setIsExporting(false)
    }
  }

  const placementRate = overview?.placement_rate_percentage ?? 0
  const medianCtc = overview?.median_ctc ?? 0
  const highestCtc = overview?.highest_ctc ?? 0
  const averageCtc = overview?.average_ctc ?? 0
  const totalOffers = overview?.total_offers_issued ?? 0
  const placedCount = overview?.placed_students ?? 0
  const salaryBands = overview?.salary_bands || []
  const deptMetrics = overview?.department_metrics || []
  const naacRecords = naacData?.records || []
  const nirfPrograms = nirfData?.programs || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-[#8B5CF6]" />
            <h1 className="text-xl font-bold text-[#141632]">
              Analytics, Accreditations & Statutory Compliance
            </h1>
          </div>
          <p className="text-xs text-[#6B6E8C] mt-1">
            Real-time institution KPIs, pre-formatted NAAC Criterion 5.2.1 packages, and NIRF Higher Education placement reports.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadData}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#EEEDF5] bg-white text-xs font-semibold text-[#3A3D5C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#6B6E8C] ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>

          {activeTab === "NAAC" && (
            <button
              onClick={handleExportNaac}
              disabled={isExporting}
              className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#2E5BFF] hover:bg-[#2348E6] text-white transition-colors flex items-center gap-2 shadow-xs cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              {isExporting ? "Generating..." : "Export NAAC 5.2.1 CSV"}
            </button>
          )}

          {activeTab === "NIRF" && (
            <button
              onClick={handleExportNirf}
              disabled={isExporting}
              className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#8B5CF6] hover:bg-[#7C3AED] text-white transition-colors flex items-center gap-2 shadow-xs cursor-pointer"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              {isExporting ? "Generating..." : "Export NIRF CSV"}
            </button>
          )}
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-[#EEEDF5] gap-4">
        <button
          onClick={() => setActiveTab("OVERVIEW")}
          className={`pb-3 text-xs font-bold transition-all relative cursor-pointer ${
            activeTab === "OVERVIEW"
              ? "text-[#2E5BFF]"
              : "text-[#6B6E8C] hover:text-[#141632]"
          }`}
        >
          Institutional Overview
          {activeTab === "OVERVIEW" && (
            <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-[#2E5BFF] rounded-full" />
          )}
        </button>

        <button
          onClick={() => setActiveTab("NAAC")}
          className={`pb-3 text-xs font-bold transition-all relative cursor-pointer ${
            activeTab === "NAAC"
              ? "text-[#2E5BFF]"
              : "text-[#6B6E8C] hover:text-[#141632]"
          }`}
        >
          NAAC Criterion 5.2.1
          {activeTab === "NAAC" && (
            <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-[#2E5BFF] rounded-full" />
          )}
        </button>

        <button
          onClick={() => setActiveTab("NIRF")}
          className={`pb-3 text-xs font-bold transition-all relative cursor-pointer ${
            activeTab === "NIRF"
              ? "text-[#2E5BFF]"
              : "text-[#6B6E8C] hover:text-[#141632]"
          }`}
        >
          NIRF Placement Data
          {activeTab === "NIRF" && (
            <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-[#2E5BFF] rounded-full" />
          )}
        </button>
      </div>

      {/* OVERVIEW TAB */}
      {activeTab === "OVERVIEW" && (
        <div className="space-y-6">
          {/* Top KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs">
              <div className="flex items-center justify-between text-[#6B6E8C] text-xs font-medium">
                <span>Placement Rate</span>
                <TrendingUp className="w-4 h-4 text-[#10B981]" />
              </div>
              <div className="text-3xl font-extrabold text-[#141632] mt-2">
                {placementRate.toFixed(1)}%
              </div>
              <div className="text-[11px] text-[#6B6E8C] mt-1">
                {placedCount} placed candidates
              </div>
            </div>

            <div className="bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs">
              <div className="flex items-center justify-between text-[#6B6E8C] text-xs font-medium">
                <span>Median Compensation</span>
                <Award className="w-4 h-4 text-[#2E5BFF]" />
              </div>
              <div className="text-3xl font-extrabold text-[#141632] mt-2">
                ₹ {medianCtc.toFixed(2)} LPA
              </div>
              <div className="text-[11px] text-[#6B6E8C] mt-1">
                Average: ₹ {averageCtc.toFixed(2)} LPA
              </div>
            </div>

            <div className="bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs">
              <div className="flex items-center justify-between text-[#6B6E8C] text-xs font-medium">
                <span>Highest Package</span>
                <Award className="w-4 h-4 text-[#8B5CF6]" />
              </div>
              <div className="text-3xl font-extrabold text-[#8B5CF6] mt-2">
                ₹ {highestCtc.toFixed(2)} LPA
              </div>
              <div className="text-[11px] text-[#6B6E8C] mt-1">
                Current academic season
              </div>
            </div>

            <div className="bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs">
              <div className="flex items-center justify-between text-[#6B6E8C] text-xs font-medium">
                <span>Total Offers Issued</span>
                <Users className="w-4 h-4 text-[#06B6D4]" />
              </div>
              <div className="text-3xl font-extrabold text-[#141632] mt-2">
                {totalOffers}
              </div>
              <div className="text-[11px] text-[#6B6E8C] mt-1">
                Recorded in database
              </div>
            </div>
          </div>

          {/* Salary Bands Histogram & Department Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-5 bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs space-y-4">
              <h2 className="text-sm font-bold text-[#141632]">
                Compensation Distribution (LPA Bands)
              </h2>
              {salaryBands.length === 0 ? (
                <div className="h-40 flex items-center justify-center text-xs text-[#B7B9CC]">
                  No salary band distributions available yet.
                </div>
              ) : (
                <div className="space-y-3">
                  {salaryBands.map((b: any) => (
                    <div key={b.band_name} className="space-y-1">
                      <div className="flex justify-between text-xs font-medium text-[#3A3D5C]">
                        <span>{b.band_name}</span>
                        <span className="font-mono font-bold text-[#141632]">
                          {b.placed_count} offers ({b.percentage.toFixed(1)}%)
                        </span>
                      </div>
                      <div className="h-2 w-full bg-[#F7F6FB] rounded-full overflow-hidden">
                        <div
                          className="h-full bg-[#2E5BFF] rounded-full"
                          style={{ width: `${b.percentage}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-7 bg-white border border-[#EEEDF5] p-5 rounded-2xl shadow-xs space-y-4">
              <h2 className="text-sm font-bold text-[#141632]">
                Department-Wise Placement Performance
              </h2>
              {deptMetrics.length === 0 ? (
                <div className="h-40 flex items-center justify-center text-xs text-[#B7B9CC]">
                  No department metrics recorded yet.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                      <tr>
                        <th className="py-2.5 px-3">Department</th>
                        <th className="py-2.5 px-3">Enrolled</th>
                        <th className="py-2.5 px-3">Placed</th>
                        <th className="py-2.5 px-3">Placement %</th>
                        <th className="py-2.5 px-3">Avg CTC</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EEEDF5]">
                      {deptMetrics.map((d: any) => (
                        <tr key={d.department_id} className="hover:bg-[#F7F6FB]">
                          <td className="py-2.5 px-3">
                            <span className="font-bold text-[#141632]">{d.department_name}</span>
                            <span className="text-[10px] text-[#6B6E8C] ml-1.5 font-mono">({d.department_code})</span>
                          </td>
                          <td className="py-2.5 px-3 font-mono">{d.total_students}</td>
                          <td className="py-2.5 px-3 font-mono font-semibold text-[#10B981]">{d.placed_students}</td>
                          <td className="py-2.5 px-3 font-mono font-bold text-[#141632]">{d.placement_rate_percentage.toFixed(1)}%</td>
                          <td className="py-2.5 px-3 font-mono text-[#2E5BFF]">₹ {d.average_ctc.toFixed(1)} LPA</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* NAAC CRITERION 5.2.1 TAB */}
      {activeTab === "NAAC" && (
        <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs space-y-4 p-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-[#EEEDF5] pb-4">
            <div>
              <h2 className="text-sm font-bold text-[#141632]">
                Criterion 5.2.1: Placement of Outgoing Students
              </h2>
              <p className="text-xs text-[#6B6E8C]">
                Official statutory audit format with student registration IDs, program titles, and verified employer appointments.
              </p>
            </div>
            <div className="flex items-center gap-4 text-xs font-medium">
              <div>
                <span className="text-[#6B6E8C]">Total Graduating: </span>
                <span className="font-bold text-[#141632]">{naacData?.total_graduating_students ?? 0}</span>
              </div>
              <div>
                <span className="text-[#6B6E8C]">Total Placed: </span>
                <span className="font-bold text-[#10B981]">
                  {naacData?.total_placed_students ?? 0} ({(naacData?.placement_percentage ?? 0).toFixed(1)}%)
                </span>
              </div>
            </div>
          </div>

          {naacRecords.length === 0 ? (
            <div className="p-12 text-center flex flex-col items-center justify-center gap-2">
              <Inbox className="w-6 h-6 text-[#B7B9CC]" />
              <div className="font-semibold text-xs text-[#141632]">No Outgoing Placement Records</div>
              <div className="text-[11px] text-[#6B6E8C]">
                Placed students with accepted employer offers will appear in this NAAC ledger table.
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                  <tr>
                    <th className="py-3 px-3">Year</th>
                    <th className="py-3 px-3">Student Name</th>
                    <th className="py-3 px-3">Roll Number</th>
                    <th className="py-3 px-3">Degree Program</th>
                    <th className="py-3 px-3">Employer Name</th>
                    <th className="py-3 px-3">Package (INR)</th>
                    <th className="py-3 px-3">Package (LPA)</th>
                    <th className="py-3 px-3">Offer Reference</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEEDF5]">
                  {naacRecords.map((row: any, idx: number) => (
                    <tr key={idx} className="hover:bg-[#F7F6FB]">
                      <td className="py-3 px-3 text-[#6B6E8C] font-mono">{row.academic_year}</td>
                      <td className="py-3 px-3 font-bold text-[#141632]">{row.student_name}</td>
                      <td className="py-3 px-3 font-mono text-[#6B6E8C]">{row.roll_number}</td>
                      <td className="py-3 px-3 text-[#3A3D5C]">{row.program_name}</td>
                      <td className="py-3 px-3 font-medium text-[#141632]">{row.employer_name}</td>
                      <td className="py-3 px-3 font-mono">₹ {row.pay_package_ctc.toLocaleString()}</td>
                      <td className="py-3 px-3 font-mono font-bold text-[#2E5BFF]">{row.pay_package_lpa}</td>
                      <td className="py-3 px-3 font-mono text-[11px] text-[#6B6E8C]">{row.offer_letter_reference || "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* NIRF TAB */}
      {activeTab === "NIRF" && (
        <div className="bg-white border border-[#EEEDF5] rounded-2xl overflow-hidden shadow-xs space-y-4 p-5">
          <div className="border-b border-[#EEEDF5] pb-4">
            <h2 className="text-sm font-bold text-[#141632]">
              NIRF Higher Education Placement & Higher Studies Metrics
            </h2>
            <p className="text-xs text-[#6B6E8C]">
              Program-level statutory return reporting median graduate salaries and progression to higher studies.
            </p>
          </div>

          {nirfPrograms.length === 0 ? (
            <div className="p-12 text-center flex flex-col items-center justify-center gap-2">
              <Inbox className="w-6 h-6 text-[#B7B9CC]" />
              <div className="font-semibold text-xs text-[#141632]">No NIRF Program Metrics Available</div>
              <div className="text-[11px] text-[#6B6E8C]">
                Institutional program returns will be calculated once student placement records are uploaded.
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F6FB] text-[#6B6E8C] border-b border-[#EEEDF5] font-semibold">
                  <tr>
                    <th className="py-3 px-3">Academic Year</th>
                    <th className="py-3 px-3">Program Level</th>
                    <th className="py-3 px-3">Graduating Students</th>
                    <th className="py-3 px-3">Students Placed</th>
                    <th className="py-3 px-3">Median Salary (INR)</th>
                    <th className="py-3 px-3">Median Salary (LPA)</th>
                    <th className="py-3 px-3">Higher Studies</th>
                    <th className="py-3 px-3">Placement %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEEDF5]">
                  {nirfPrograms.map((row: any, idx: number) => (
                    <tr key={idx} className="hover:bg-[#F7F6FB]">
                      <td className="py-3 px-3 font-mono text-[#6B6E8C]">{row.academic_year}</td>
                      <td className="py-3 px-3 font-bold text-[#141632]">{row.program_level}</td>
                      <td className="py-3 px-3 font-mono">{row.total_students_graduated}</td>
                      <td className="py-3 px-3 font-mono font-semibold text-[#10B981]">{row.students_placed}</td>
                      <td className="py-3 px-3 font-mono">₹ {row.median_salary_inr.toLocaleString()}</td>
                      <td className="py-3 px-3 font-mono font-bold text-[#8B5CF6]">{row.median_salary_lpa}</td>
                      <td className="py-3 px-3 font-mono text-[#06B6D4] font-medium">{row.students_selected_for_higher_studies}</td>
                      <td className="py-3 px-3 font-mono font-bold text-[#141632]">{row.overall_placement_percentage.toFixed(1)}%</td>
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