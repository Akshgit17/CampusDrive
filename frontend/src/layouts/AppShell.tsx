import React, { useEffect, useState } from "react"
import { Sidebar } from "../components/shell/Sidebar"
import { TopBar } from "../components/shell/TopBar"
import { CommandPalette } from "../components/shell/CommandPalette"
import { NotificationDrawer } from "../components/shell/NotificationDrawer"
import type { RoleType } from "../components/shell/RoleSwitcher"

interface AppShellProps {
  currentRole: RoleType
  currentWorkspace: string
  activePath: string
  onNavigate: (path: string) => void
  currentUser?: {
    email: string
    full_name: string
    role: string
  } | null
  onOpenAuth?: () => void
  onLogout?: () => void
  children: React.ReactNode
}

export const AppShell: React.FC<AppShellProps> = ({
  currentRole,
  currentWorkspace,
  activePath,
  onNavigate,
  currentUser,
  onOpenAuth,
  onLogout,
  children,
}) => {
  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState<boolean>(false)
  const [isNotificationsOpen, setIsNotificationsOpen] = useState<boolean>(false)

  // Listen for global Ctrl+K / Cmd+K shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        setIsCommandPaletteOpen((prev) => !prev)
      }
    }
    window.addEventListener("keydown", handleKeyDown)
    return () => window.removeEventListener("keydown", handleKeyDown)
  }, [])

  return (
    <div className="flex h-screen bg-[#F7F6FB] overflow-hidden text-[#141632]">
      {/* Navigation Sidebar */}
      <Sidebar
        currentRole={currentRole}
        activePath={activePath}
        onNavigate={onNavigate}
        onLogout={onLogout}
        currentUser={currentUser}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopBar
          currentRole={currentRole}
          currentWorkspace={currentWorkspace}
          currentUser={currentUser}
          onOpenAuth={onOpenAuth}
          onLogout={onLogout}
          onOpenCommandPalette={() => setIsCommandPaletteOpen(true)}
          onOpenNotifications={() => setIsNotificationsOpen(true)}
          unreadNotificationsCount={0}
        />
        <main className="flex-1 overflow-y-auto px-8 py-6 pb-20">{children}</main>
      </div>

      {/* Global Command Palette */}
      <CommandPalette
        isOpen={isCommandPaletteOpen}
        onClose={() => setIsCommandPaletteOpen(false)}
        onNavigate={onNavigate}
      />

      {/* Slide-over Notification Drawer */}
      <NotificationDrawer
        isOpen={isNotificationsOpen}
        onClose={() => setIsNotificationsOpen(false)}
        onNavigate={onNavigate}
      />
    </div>
  )
}