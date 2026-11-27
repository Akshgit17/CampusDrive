import React, { useEffect, useState } from "react"
import { Bell, Calendar, Search } from "lucide-react"

interface TopBarProps {
  currentRole: string
  currentWorkspace: string
  currentUser?: {
    email: string
    full_name: string
    role: string
  } | null
  onOpenAuth?: () => void
  onLogout?: () => void
  onOpenCommandPalette?: () => void
  onOpenNotifications?: () => void
  unreadNotificationsCount?: number
}

export const TopBar: React.FC<TopBarProps> = ({
  currentRole: _currentRole,
  currentWorkspace,
  currentUser,
  onOpenAuth,
  onLogout,
  onOpenCommandPalette,
  onOpenNotifications,
  unreadNotificationsCount = 3,
}) => {
  const [dbStatus, setDbStatus] = useState<"checking" | "connected" | "disconnected">("checking")

  useEffect(() => {
    fetch("/api/v1/health")
      .then((res) => res.json())
      .then((data) => {
        if (data.success && data.data?.database === "connected") {
          setDbStatus("connected")
        } else {
          setDbStatus("disconnected")
        }
      })
      .catch(() => setDbStatus("disconnected"))
  }, [])

  return (
    <header className="h-16 border-b border-[#EEEDF5] bg-white px-6 flex items-center justify-between sticky top-0 z-30">
      {/* Breadcrumb Context */}
      <div className="flex items-center gap-3">
        <span className="h-7 px-2.5 flex items-center justify-center bg-[#EEF2FF] text-[#2E5BFF] font-semibold text-xs rounded-md">
          {currentWorkspace.slice(0, 3).toUpperCase()}
        </span>
        <div className="flex items-center gap-1.5 text-xs font-medium text-[#6B6E8C]">
          <span className="font-semibold text-[#141632]">{currentWorkspace}</span>
          <span>/</span>
          <span>Workspace</span>
          <span>/</span>
          <span className="text-[#2E5BFF]">CampusDrive</span>
        </div>
      </div>

      {/* Center Search / Command Palette Bar */}
      <div className="w-80 relative hidden md:block">
        <button
          onClick={onOpenCommandPalette}
          className="w-full h-9 pl-9 pr-8 text-xs bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl hover:border-[#2E5BFF]/50 text-left text-[#6B6E8C] transition-all flex items-center justify-between"
        >
          <div className="flex items-center gap-2">
            <Search className="w-4 h-4 text-[#B7B9CC]" />
            <span className="truncate">Search commands, pages, students...</span>
          </div>
          <kbd className="text-[10px] text-[#6B6E8C] bg-white border border-[#EEEDF5] px-1.5 py-0.5 rounded shadow-xs font-mono">
            Ctrl+K
          </kbd>
        </button>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-3">
        {/* Placement Season Pill */}
        <div className="flex items-center gap-2 px-3 py-1.5 bg-[#F7F6FB] border border-[#EEEDF5] rounded-xl text-xs text-[#3A3D5C] font-medium hidden sm:flex">
          <Calendar className="w-3.5 h-3.5 text-[#2E5BFF]" />
          <span>Placement Season 2025-26</span>
        </div>

        {/* Backend Health Status Badge */}
        <div
          title={`Backend status: ${dbStatus}`}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border"
          style={{
            backgroundColor: dbStatus === "connected" ? "#ECFDF5" : "#FFFBEB",
            borderColor: dbStatus === "connected" ? "#A7F3D0" : "#FDE68A",
            color: dbStatus === "connected" ? "#065F46" : "#92400E",
          }}
        >
          <span
            className="w-2 h-2 rounded-full"
            style={{
              backgroundColor: dbStatus === "connected" ? "#10B981" : "#F59E0B",
            }}
          />
          <span className="hidden sm:inline">API {dbStatus}</span>
        </div>

        {/* Notification Bell */}
        <button
          onClick={onOpenNotifications}
          className="relative w-9 h-9 flex items-center justify-center rounded-xl hover:bg-[#F7F6FB] text-[#6B6E8C] transition-colors"
          title="Open Notifications"
        >
          <Bell className="w-4 h-4" />
          {unreadNotificationsCount > 0 && (
            <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-[#FF7A6B] rounded-full ring-2 ring-white" />
          )}
        </button>

        {/* User Profile or Sign In Button */}
        {currentUser ? (
          <div className="flex items-center gap-2 pl-2 border-l border-[#EEEDF5]">
            <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-[#2E5BFF] to-[#8B5CF6] text-white flex items-center justify-center font-bold text-xs shadow-xs">
              {currentUser.full_name ? currentUser.full_name.slice(0, 2).toUpperCase() : "US"}
            </div>
            <div className="hidden sm:block text-left text-xs">
              <div className="font-semibold text-[#141632] leading-tight truncate max-w-[120px]">
                {currentUser.full_name}
              </div>
              <div className="text-[10px] text-[#6B6E8C]">{currentUser.role}</div>
            </div>
            {onLogout && (
              <button
                onClick={onLogout}
                className="text-[11px] font-medium text-[#FF7A6B] hover:underline ml-1"
              >
                Logout
              </button>
            )}
          </div>
        ) : (
          <button
            onClick={onOpenAuth}
            className="px-3.5 py-1.5 bg-[#EEF2FF] hover:bg-[#DCE4FF] text-[#2E5BFF] text-xs font-semibold rounded-xl transition-colors ml-1"
          >
            Sign In
          </button>
        )}
      </div>
    </header>
  )
}