import React, { useEffect, useState, useRef } from "react"
import {
  Search,
  LayoutDashboard,
  Briefcase,
  Users,
  CheckCircle,
  FileText,
  BarChart3,
  Shield,
  Settings,
  Calculator,
  Bell,
  X,
  ArrowRight,
} from "lucide-react"

export interface CommandItem {
  id: string
  title: string
  subtitle: string
  category: "Navigation" | "Workflows" | "Compliance & Reports"
  path: string
  icon: React.ReactNode
}

interface CommandPaletteProps {
  isOpen: boolean
  onClose: () => void
  onNavigate: (path: string) => void
}

const COMMAND_ITEMS: CommandItem[] = [
  {
    id: "dashboard",
    title: "Overview Dashboard",
    subtitle: "Real-time placement KPIs, pending tasks, recent drives",
    category: "Navigation",
    path: "/dashboard",
    icon: <LayoutDashboard className="w-4 h-4 text-[#2E5BFF]" />,
  },
  {
    id: "drives",
    title: "Placement Drives",
    subtitle: "Active corporate recruitment drives and vacancies",
    category: "Navigation",
    path: "/drives",
    icon: <Briefcase className="w-4 h-4 text-[#2E5BFF]" />,
  },
  {
    id: "pipeline",
    title: "Candidate Pipeline (Kanban)",
    subtitle: "Stage progression: Applied, Shortlisted, Interview, Selected",
    category: "Workflows",
    path: "/pipeline",
    icon: <Users className="w-4 h-4 text-[#8B5CF6]" />,
  },
  {
    id: "attendance",
    title: "Live Attendance Marking Cockpit",
    subtitle: "Mark interview candidate check-in and queue status live",
    category: "Workflows",
    path: "/attendance",
    icon: <CheckCircle className="w-4 h-4 text-[#10B981]" />,
  },
  {
    id: "policy-simulator",
    title: "Pre-Application Policy Simulator",
    subtitle: "Evaluate One Student One Job & Dream CTC upgrade rules",
    category: "Workflows",
    path: "/policy-simulator",
    icon: <Calculator className="w-4 h-4 text-[#F59E0B]" />,
  },
  {
    id: "students",
    title: "Student 360° Roster",
    subtitle: "Academic profiles, verified CGPA, and uploaded resumes",
    category: "Navigation",
    path: "/students",
    icon: <Users className="w-4 h-4 text-[#2E5BFF]" />,
  },
  {
    id: "offers",
    title: "Offers & Joining Tracker",
    subtitle: "Issued job offers, student decisions, and onboarding board",
    category: "Navigation",
    path: "/offers",
    icon: <FileText className="w-4 h-4 text-[#10B981]" />,
  },
  {
    id: "analytics",
    title: "Analytics & Accreditations (NAAC & NIRF)",
    subtitle: "Criterion 5.2.1 statutory export, NIRF median CTC reports",
    category: "Compliance & Reports",
    path: "/analytics",
    icon: <BarChart3 className="w-4 h-4 text-[#8B5CF6]" />,
  },
  {
    id: "audit-logs",
    title: "Immutable Audit Trail Explorer",
    subtitle: "Append-only security log with before/after state diffs",
    category: "Compliance & Reports",
    path: "/audit-logs",
    icon: <Shield className="w-4 h-4 text-[#EF4444]" />,
  },
  {
    id: "announcements",
    title: "Broadcast Announcements",
    subtitle: "Official placement office circulars and targeted alerts",
    category: "Workflows",
    path: "/announcements",
    icon: <Bell className="w-4 h-4 text-[#06B6D4]" />,
  },
  {
    id: "settings",
    title: "Settings & Institutional Policies",
    subtitle: "Tier band thresholds, debarment policies, and college profile",
    category: "Navigation",
    path: "/settings",
    icon: <Settings className="w-4 h-4 text-[#6B6E8C]" />,
  },
]

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  isOpen,
  onClose,
  onNavigate,
}) => {
  const [query, setQuery] = useState("")
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        if (isOpen) {
          onClose()
        } else {
          // Open
        }
      }
      if (e.key === "Escape" && isOpen) {
        onClose()
      }
    }
    window.addEventListener("keydown", handleKeyDown)
    return () => window.removeEventListener("keydown", handleKeyDown)
  }, [isOpen, onClose])

  useEffect(() => {
    if (isOpen) {
      setQuery("")
      setSelectedIndex(0)
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }, [isOpen])

  if (!isOpen) return null

  const filteredItems = COMMAND_ITEMS.filter(
    (item) =>
      item.title.toLowerCase().includes(query.toLowerCase()) ||
      item.subtitle.toLowerCase().includes(query.toLowerCase()) ||
      item.category.toLowerCase().includes(query.toLowerCase())
  )

  const handleSelect = (item: CommandItem) => {
    onNavigate(item.path)
    onClose()
  }

  const handleKeyDownOnInput = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault()
      setSelectedIndex((prev) => (prev + 1) % Math.max(1, filteredItems.length))
    } else if (e.key === "ArrowUp") {
      e.preventDefault()
      setSelectedIndex((prev) => (prev - 1 + filteredItems.length) % Math.max(1, filteredItems.length))
    } else if (e.key === "Enter" && filteredItems[selectedIndex]) {
      e.preventDefault()
      handleSelect(filteredItems[selectedIndex])
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4 bg-[#141632]/50 backdrop-blur-xs">
      <div className="w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-[#EEEDF5] overflow-hidden flex flex-col max-h-[75vh]">
        {/* Search header */}
        <div className="h-14 px-4 flex items-center gap-3 border-b border-[#EEEDF5]">
          <Search className="w-5 h-5 text-[#B7B9CC] shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setSelectedIndex(0)
            }}
            onKeyDown={handleKeyDownOnInput}
            placeholder="Type a command or search modules (e.g. attendance, naac, offers)..."
            className="w-full text-sm bg-transparent outline-none text-[#141632] placeholder-[#B7B9CC]"
          />
          {query && (
            <button
              onClick={() => setQuery("")}
              className="text-xs text-[#6B6E8C] hover:text-[#141632] px-1"
            >
              Clear
            </button>
          )}
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:bg-[#F7F6FB] transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Results list */}
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {filteredItems.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#6B6E8C]">
              No matching modules or actions found for "{query}".
            </div>
          ) : (
            filteredItems.map((item, index) => {
              const isSelected = index === selectedIndex
              return (
                <div
                  key={item.id}
                  onClick={() => handleSelect(item)}
                  onMouseEnter={() => setSelectedIndex(index)}
                  className={`flex items-center justify-between p-3 rounded-xl cursor-pointer transition-colors ${
                    isSelected ? "bg-[#EEF2FF] text-[#141632]" : "hover:bg-[#F7F6FB] text-[#3A3D5C]"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                        isSelected ? "bg-white shadow-xs" : "bg-[#F7F6FB]"
                      }`}
                    >
                      {item.icon}
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-[#141632] truncate">
                        {item.title}
                      </div>
                      <div className="text-[11px] text-[#6B6E8C] truncate">
                        {item.subtitle}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-white border border-[#EEEDF5] text-[#6B6E8C]">
                      {item.category}
                    </span>
                    <ArrowRight className="w-3.5 h-3.5 text-[#B7B9CC]" />
                  </div>
                </div>
              )
            })
          )}
        </div>

        {/* Footer shortcuts */}
        <div className="h-10 px-4 bg-[#F7F6FB] border-t border-[#EEEDF5] flex items-center justify-between text-[11px] text-[#6B6E8C]">
          <div className="flex items-center gap-4">
            <span>
              <kbd className="px-1.5 py-0.5 bg-white border border-[#EEEDF5] rounded text-[10px]">↑</kbd>{" "}
              <kbd className="px-1.5 py-0.5 bg-white border border-[#EEEDF5] rounded text-[10px]">↓</kbd> Navigate
            </span>
            <span>
              <kbd className="px-1.5 py-0.5 bg-white border border-[#EEEDF5] rounded text-[10px]">↵</kbd> Select
            </span>
            <span>
              <kbd className="px-1.5 py-0.5 bg-white border border-[#EEEDF5] rounded text-[10px]">Esc</kbd> Close
            </span>
          </div>
          <span className="font-medium text-[#2E5BFF]">CampusDrive Command Palette</span>
        </div>
      </div>
    </div>
  )
}