import React, { useState } from "react"
import {
  Calculator,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react"

export const PolicySimulator: React.FC = () => {
  const [currentStatus, setCurrentStatus] = useState<"UNPLACED" | "PLACED">("UNPLACED")
  const [existingCtc, setExistingCtc] = useState<number>(6.5)
  const [targetCtc, setTargetCtc] = useState<number>(14.0)
  const [activeApplications, setActiveApplications] = useState<number>(2)
  const [maxApplicationCap] = useState<number>(5)
  const [dreamThresholdMultiplier] = useState<number>(1.5) // Dream upgrade requires 1.5x CTC

  // Simulation Logic
  const isCapExceeded = activeApplications >= maxApplicationCap
  const minRequiredUpgradeCtc = existingCtc * dreamThresholdMultiplier
  const qualifiesDreamUpgrade = targetCtc >= minRequiredUpgradeCtc

  let isAllowed = false
  let decisionTitle = ""
  let explanation = ""

  if (isCapExceeded) {
    isAllowed = false
    decisionTitle = "Blocked: Institutional Application Cap Reached"
    explanation = `You currently have ${activeApplications} active applications, which matches the institutional limit of ${maxApplicationCap}. You must wait for an active drive to conclude or withdraw before applying.`
  } else if (currentStatus === "UNPLACED") {
    isAllowed = true
    decisionTitle = "Permitted: Unplaced Candidate"
    explanation = `You have not yet accepted a placement offer. Under the institutional placement policy, you are eligible to apply for any registered drive within your active application quota.`
  } else {
    // Student already PLACED
    if (qualifiesDreamUpgrade) {
      isAllowed = true
      decisionTitle = "Permitted: Dream Upgrade Eligible"
      explanation = `Your existing accepted offer is ₹${existingCtc.toFixed(1)} LPA. The target offer of ₹${targetCtc.toFixed(1)} LPA exceeds the required Dream upgrade threshold of ₹${minRequiredUpgradeCtc.toFixed(1)} LPA (1.5x multiplier). You are permitted to participate.`
    } else {
      isAllowed = false
      decisionTitle = "Blocked: One Student One Job Policy"
      explanation = `You hold an accepted offer of ₹${existingCtc.toFixed(1)} LPA. The target CTC of ₹${targetCtc.toFixed(1)} LPA does not meet the Dream upgrade threshold (minimum ₹${minRequiredUpgradeCtc.toFixed(1)} LPA required). Institutional policy prevents same-tier or lower-tier applications once placed.`
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2">
          <Calculator className="w-5 h-5 text-[#2E5BFF]" />
          <h1 className="text-xl font-bold text-[#141632]">
            Pre-Application Policy Impact Simulator
          </h1>
        </div>
        <p className="text-xs text-[#6B6E8C] mt-1">
          Simulate institutional placement policy impact before submitting applications (One Student One Job, Dream Upgrade Bands & Quotas).
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Input Configuration */}
        <div className="lg:col-span-6 bg-white border border-[#EEEDF5] p-6 rounded-2xl space-y-5 shadow-xs">
          <h2 className="text-sm font-bold text-[#141632] border-b border-[#EEEDF5] pb-3">
            Candidate & Target Parameters
          </h2>

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#141632] mb-1.5">
                Current Placement Status
              </label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setCurrentStatus("UNPLACED")}
                  className={`py-2 px-3 text-xs font-semibold rounded-xl border transition-all ${
                    currentStatus === "UNPLACED"
                      ? "bg-[#EEF2FF] border-[#2E5BFF] text-[#2E5BFF]"
                      : "bg-[#F7F6FB] border-[#EEEDF5] text-[#3A3D5C]"
                  }`}
                >
                  Unplaced
                </button>
                <button
                  type="button"
                  onClick={() => setCurrentStatus("PLACED")}
                  className={`py-2 px-3 text-xs font-semibold rounded-xl border transition-all ${
                    currentStatus === "PLACED"
                      ? "bg-[#ECFDF5] border-[#10B981] text-[#065F46]"
                      : "bg-[#F7F6FB] border-[#EEEDF5] text-[#3A3D5C]"
                  }`}
                >
                  Placed (Offer Accepted)
                </button>
              </div>
            </div>

            {currentStatus === "PLACED" && (
              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1.5">
                  Current Highest Accepted CTC (in LPA)
                </label>
                <div className="relative">
                  <input
                    type="number"
                    step="0.5"
                    min="1"
                    max="100"
                    value={existingCtc}
                    onChange={(e) => setExistingCtc(parseFloat(e.target.value) || 0)}
                    className="w-full h-10 px-3 text-sm font-mono bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
                  />
                  <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-[#6B6E8C]">
                    LPA
                  </span>
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-[#141632] mb-1.5">
                Target Drive Compensation CTC (in LPA)
              </label>
              <div className="relative">
                <input
                  type="number"
                  step="0.5"
                  min="1"
                  max="150"
                  value={targetCtc}
                  onChange={(e) => setTargetCtc(parseFloat(e.target.value) || 0)}
                  className="w-full h-10 px-3 text-sm font-mono bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
                />
                <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-[#6B6E8C]">
                  LPA
                </span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#141632] mb-1.5">
                Active Ongoing Applications
              </label>
              <div className="flex items-center gap-3">
                <input
                  type="range"
                  min="0"
                  max="7"
                  value={activeApplications}
                  onChange={(e) => setActiveApplications(parseInt(e.target.value, 10))}
                  className="flex-1 accent-[#2E5BFF]"
                />
                <span className="font-mono text-sm font-bold w-12 text-right">
                  {activeApplications} / {maxApplicationCap}
                </span>
              </div>
              <p className="text-[11px] text-[#6B6E8C] mt-1">
                Maximum active application quota configured by institution: {maxApplicationCap}.
              </p>
            </div>
          </div>
        </div>

        {/* Right Simulation Outcome Panel */}
        <div className="lg:col-span-6 flex flex-col">
          <div
            className={`flex-1 border p-6 rounded-2xl flex flex-col justify-between shadow-xs transition-all ${
              isAllowed
                ? "bg-[#ECFDF5]/50 border-[#A7F3D0]"
                : "bg-[#FFE9DC]/50 border-[#FED7AA]"
            }`}
          >
            <div>
              <div className="flex items-center gap-2 mb-3">
                {isAllowed ? (
                  <CheckCircle2 className="w-6 h-6 text-[#10B981]" />
                ) : (
                  <AlertTriangle className="w-6 h-6 text-[#FF7A6B]" />
                )}
                <span
                  className={`text-xs font-bold uppercase tracking-wider ${
                    isAllowed ? "text-[#065F46]" : "text-[#C2410C]"
                  }`}
                >
                  Simulation Verdict
                </span>
              </div>

              <h3 className="text-base font-bold text-[#141632] mb-2">{decisionTitle}</h3>
              <p className="text-xs text-[#3A3D5C] leading-relaxed mb-6">{explanation}</p>

              <div className="bg-white/80 border border-[#EEEDF5] rounded-xl p-4 space-y-2.5 text-xs">
                <div className="flex justify-between text-[#6B6E8C]">
                  <span>Target Compensation</span>
                  <span className="font-mono font-bold text-[#141632]">
                    ₹ {targetCtc.toFixed(1)} LPA
                  </span>
                </div>
                {currentStatus === "PLACED" && (
                  <>
                    <div className="flex justify-between text-[#6B6E8C]">
                      <span>Current Accepted CTC</span>
                      <span className="font-mono font-bold text-[#141632]">
                        ₹ {existingCtc.toFixed(1)} LPA
                      </span>
                    </div>
                    <div className="flex justify-between text-[#6B6E8C]">
                      <span>Required Upgrade Threshold (1.5x)</span>
                      <span className="font-mono font-bold text-[#2E5BFF]">
                        ₹ {minRequiredUpgradeCtc.toFixed(1)} LPA
                      </span>
                    </div>
                  </>
                )}
                <div className="flex justify-between text-[#6B6E8C] pt-2 border-t border-[#EEEDF5]">
                  <span>Application Cap Status</span>
                  <span className="font-mono font-bold text-[#141632]">
                    {activeApplications} of {maxApplicationCap} used
                  </span>
                </div>
              </div>
            </div>

            <div className="mt-6 pt-4 border-t border-[#EEEDF5]/70 flex items-center justify-between text-xs text-[#6B6E8C]">
              <span className="flex items-center gap-1">
                <ShieldCheck className="w-4 h-4 text-[#2E5BFF]" />
                SIT Institutional Policy Engine v2.1
              </span>
              <span className="text-[11px] font-semibold text-[#141632]">
                Instant Dry-Run
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}