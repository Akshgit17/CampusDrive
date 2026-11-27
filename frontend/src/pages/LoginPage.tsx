import React, { useEffect, useState } from "react"
import {
  Lock,
  Mail,
  User,
  Shield,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Building2,
} from "lucide-react"

interface LoginPageProps {
  onLoginSuccess: (user: any, token: string) => void
}

export const LoginPage: React.FC<LoginPageProps> = ({ onLoginSuccess }) => {
  const [isRegister, setIsRegister] = useState(false)
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [fullName, setFullName] = useState("")
  const [role, setRole] = useState("STUDENT")
  const [institutions, setInstitutions] = useState<{ id: number; name: string; code: string }[]>([])
  const [institutionId, setInstitutionId] = useState<string>("")
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  useEffect(() => {
    fetch("/api/v1/institutions/public")
      .then((res) => res.json())
      .then((data) => {
        if (data && data.success && Array.isArray(data.data)) {
          setInstitutions(data.data)
          if (data.data.length > 0) {
            setInstitutionId(String(data.data[0].id))
          }
        }
      })
      .catch(() => {})
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg(null)
    setLoading(true)

    try {
      const endpoint = isRegister ? "/api/v1/auth/register" : "/api/v1/auth/login"
      const payload = isRegister
        ? {
            email,
            password,
            full_name: fullName,
            role,
            institution_id: role !== "RECRUITER" && institutionId ? Number(institutionId) : undefined,
          }
        : { email, password }

      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })

      const text = await res.text()
      let data: any = null
      try {
        data = text ? JSON.parse(text) : null
      } catch {
        data = null
      }

      if (!res.ok) {
        if (res.status === 502 || res.status === 503 || res.status === 504 || !data) {
          throw new Error("Unable to connect to the backend server. Please verify that the backend is running.")
        }
        throw new Error(data?.error?.message || data?.message || data?.detail || `Authentication failed (${res.status})`)
      }

      if (!data || !data.success) {
        throw new Error(data?.error?.message || data?.message || data?.detail || "Authentication request failed")
      }

      onLoginSuccess(data.data.user, data.data.access_token)
    } catch (err: any) {
      setErrorMsg(err.message || "An unexpected authentication error occurred.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F7F6FB] flex flex-col justify-center items-center p-4 selection:bg-[#2E5BFF] selection:text-white">
      <div className="w-full max-w-4xl bg-white border border-[#EEEDF5] rounded-3xl shadow-xl overflow-hidden grid grid-cols-1 md:grid-cols-12 min-h-[580px]">
        {/* Left Hero Branding Section */}
        <div className="md:col-span-5 bg-gradient-to-br from-[#141632] via-[#1B1E45] to-[#2E5BFF] text-white p-8 flex flex-col justify-between relative overflow-hidden">
          <div className="relative z-10 space-y-6">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-2xl bg-white/10 backdrop-blur-md flex items-center justify-center font-bold text-lg text-white border border-white/20">
                C
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight">CampusDrive</h1>
                <p className="text-xs text-white/70">Placement & Recruitment Cloud</p>
              </div>
            </div>

            <div className="space-y-4 pt-4">
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/10 flex items-center justify-center shrink-0 mt-0.5 border border-white/10">
                  <Building2 className="w-4 h-4 text-[#8B5CF6]" />
                </div>
                <div>
                  <h4 className="text-xs font-bold text-white">Multi-Tenant Governance</h4>
                  <p className="text-[11px] text-white/70 mt-0.5 leading-relaxed">
                    Isolated institutional portals, policy engines, and quota controls.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/10 flex items-center justify-center shrink-0 mt-0.5 border border-white/10">
                  <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
                </div>
                <div>
                  <h4 className="text-xs font-bold text-white">Live Attendance Cockpit</h4>
                  <p className="text-[11px] text-white/70 mt-0.5 leading-relaxed">
                    Zero-latency candidate check-in and interview queue dispatching.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-xl bg-white/10 flex items-center justify-center shrink-0 mt-0.5 border border-white/10">
                  <Shield className="w-4 h-4 text-[#2E5BFF]" />
                </div>
                <div>
                  <h4 className="text-xs font-bold text-white">Tamper-Evident Ledger</h4>
                  <p className="text-[11px] text-white/70 mt-0.5 leading-relaxed">
                    Cryptographic audit trail and pre-formatted NAAC/NIRF reporting.
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="relative z-10 pt-6 border-t border-white/10 text-[11px] text-white/60">
            Enterprise Recruitment System · Institutional Separation of Concerns
          </div>
        </div>

        {/* Right Authentication Form Section */}
        <div className="md:col-span-7 p-8 md:p-10 flex flex-col justify-between">
          <div className="space-y-6">
            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold text-[#141632]">
                  {isRegister ? "Create CampusDrive Account" : "Sign In to Your Workspace"}
                </h2>
                <span className="text-xs text-[#2E5BFF] font-semibold">
                  {isRegister ? "New Registration" : "Role Guarded"}
                </span>
              </div>
              <p className="text-xs text-[#6B6E8C] mt-1">
                {isRegister
                  ? "Enter your credentials to register as a student or recruiter."
                  : "Sign in with your designated role credentials to access your specific portal."}
              </p>
            </div>

            {errorMsg && (
              <div className="p-3 bg-[#FFF1F2] border border-[#FECDD3] rounded-2xl flex items-center gap-2.5 text-xs text-[#9F1239]">
                <AlertTriangle className="w-4 h-4 shrink-0 text-[#E11D48]" />
                <span>{errorMsg}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {isRegister && (
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Full Name *
                  </label>
                  <div className="relative">
                    <User className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      placeholder="Enter your full name"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full h-10 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Email Address *
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    required
                    placeholder="Enter your email address"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full h-10 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#141632] mb-1">
                  Password *
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full h-10 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  />
                </div>
              </div>

              {isRegister && (
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Select Your Role *
                  </label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                    className="w-full h-10 px-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF]"
                  >
                    <option value="STUDENT">Student Candidate</option>
                    <option value="RECRUITER">Company Recruiter</option>
                    <option value="FACULTY_COORDINATOR">Faculty Coordinator</option>
                    <option value="PLACEMENT_OFFICER">Placement Officer (TPO)</option>
                  </select>
                </div>
              )}

              {isRegister && role !== "RECRUITER" && (
                <div>
                  <label className="block text-xs font-semibold text-[#141632] mb-1">
                    Select Your Institution / University *
                  </label>
                  <div className="relative">
                    <Building2 className="w-4 h-4 text-[#B7B9CC] absolute left-3 top-1/2 -translate-y-1/2" />
                    <select
                      value={institutionId}
                      onChange={(e) => setInstitutionId(e.target.value)}
                      className="w-full h-10 pl-9 pr-3 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl outline-none focus:border-[#2E5BFF] text-[#141632]"
                    >
                      {institutions.map((inst) => (
                        <option key={inst.id} value={inst.id}>
                          {inst.name} ({inst.code})
                        </option>
                      ))}
                      {institutions.length === 0 && (
                        <option value="">No registered institutions found</option>
                      )}
                    </select>
                  </div>
                  <span className="text-[10px] text-[#6B6E8C] mt-1 block">
                    Your profile will be tied to this university for campus placements.
                  </span>
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full h-10 bg-[#2E5BFF] hover:bg-[#2348E6] text-white font-semibold text-xs rounded-xl shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer mt-2"
              >
                <span>{loading ? "Authenticating..." : isRegister ? "Create Account" : "Sign In to Portal"}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </form>

            <div className="pt-2 text-center">
              <button
                type="button"
                onClick={() => {
                  setIsRegister(!isRegister)
                  setErrorMsg(null)
                }}
                className="text-xs text-[#2E5BFF] hover:underline font-semibold cursor-pointer"
              >
                {isRegister
                  ? "Already have an account? Sign in here"
                  : "Need a new account? Register as a student or recruiter"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}