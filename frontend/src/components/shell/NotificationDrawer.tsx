import React, { useEffect, useState } from "react"
import { Bell, CheckCheck, X, Calendar, Briefcase, FileCheck, Info, ExternalLink, RefreshCw } from "lucide-react"
import { api } from "../../lib/api"

export interface NotificationItem {
  id: number
  title: string
  message: string
  category: "DRIVE_ALERT" | "ELIGIBILITY" | "INTERVIEW" | "OFFER" | "SYSTEM"
  priority: "LOW" | "NORMAL" | "HIGH" | "URGENT"
  action_url?: string | null
  is_read: boolean
  created_at: string
}

interface NotificationDrawerProps {
  isOpen: boolean
  onClose: () => void
  onNavigate?: (path: string) => void
}

export const NotificationDrawer: React.FC<NotificationDrawerProps> = ({
  isOpen,
  onClose,
  onNavigate,
}) => {
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState<boolean>(false)

  const fetchNotifications = async () => {
    setLoading(true)
    try {
      const data = await api.get<any[]>("/notifications")
      const mapped: NotificationItem[] = (Array.isArray(data) ? data : []).map((n: any) => ({
        id: n.id,
        title: n.title || "Notification",
        message: n.message || "",
        category: (n.category as any) || "SYSTEM",
        priority: (n.priority as any) || "NORMAL",
        action_url: n.action_url || null,
        is_read: !!n.is_read,
        created_at: n.created_at ? new Date(n.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Recently",
      }))
      setNotifications(mapped)
    } catch {
      setNotifications([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isOpen) {
      fetchNotifications()
    }
  }, [isOpen])

  if (!isOpen) return null

  const unreadCount = notifications.filter((n) => !n.is_read).length

  const handleMarkAllRead = async () => {
    try {
      await api.post("/notifications/mark-all-read", {})
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })))
    } catch {
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })))
    }
  }

  const handleItemClick = async (n: NotificationItem) => {
    try {
      await api.put(`/notifications/${n.id}/read`, {})
    } catch {
      // Continue navigation
    }
    setNotifications((prev) =>
      prev.map((item) => (item.id === n.id ? { ...item, is_read: true } : item))
    )
    if (n.action_url && onNavigate) {
      onNavigate(n.action_url)
      onClose()
    }
  }

  const getCategoryIcon = (category: string) => {
    switch (category) {
      case "INTERVIEW":
        return <Calendar className="w-4 h-4 text-[#8B5CF6]" />
      case "OFFER":
        return <FileCheck className="w-4 h-4 text-[#10B981]" />
      case "DRIVE_ALERT":
        return <Briefcase className="w-4 h-4 text-[#2E5BFF]" />
      default:
        return <Info className="w-4 h-4 text-[#06B6D4]" />
    }
  }

  return (
    <div className="fixed inset-0 z-50 overflow-hidden">
      <div
        className="absolute inset-0 bg-[#141632]/30 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />
      <div className="fixed inset-y-0 right-0 max-w-full flex pl-10">
        <div className="w-screen max-w-md bg-white border-l border-[#EEEDF5] shadow-2xl flex flex-col">
          {/* Header */}
          <div className="h-16 px-6 border-b border-[#EEEDF5] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bell className="w-5 h-5 text-[#2E5BFF]" />
              <h2 className="font-bold text-sm text-[#141632]">Notifications</h2>
              {unreadCount > 0 && (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#EEF2FF] text-[#2E5BFF]">
                  {unreadCount} new
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              {unreadCount > 0 && (
                <button
                  onClick={handleMarkAllRead}
                  className="text-xs text-[#2E5BFF] hover:underline flex items-center gap-1 font-medium cursor-pointer"
                >
                  <CheckCheck className="w-3.5 h-3.5" />
                  Mark all read
                </button>
              )}
              <button
                onClick={onClose}
                className="w-8 h-8 rounded-lg flex items-center justify-center text-[#6B6E8C] hover:bg-[#F7F6FB] transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* List */}
          <div className="flex-1 overflow-y-auto divide-y divide-[#EEEDF5]">
            {loading ? (
              <div className="p-12 text-center text-xs text-[#6B6E8C] flex flex-col items-center justify-center gap-2">
                <RefreshCw className="w-5 h-5 text-[#2E5BFF] animate-spin" />
                <span>Loading notifications...</span>
              </div>
            ) : notifications.length === 0 ? (
              <div className="p-12 text-center flex flex-col items-center justify-center gap-3">
                <div className="w-12 h-12 rounded-2xl bg-[#F7F6FB] border border-[#EEEDF5] flex items-center justify-center text-[#6B6E8C]">
                  <Bell className="w-6 h-6 text-[#B7B9CC]" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[#141632]">You're all caught up!</h3>
                  <p className="text-xs text-[#6B6E8C] mt-1">
                    No new drive announcements, interview alerts, or offer notifications.
                  </p>
                </div>
              </div>
            ) : (
              notifications.map((n) => (
                <div
                  key={n.id}
                  onClick={() => handleItemClick(n)}
                  className={`p-4 cursor-pointer transition-colors ${
                    n.is_read ? "bg-white hover:bg-[#F7F6FB]" : "bg-[#EEF2FF]/40 hover:bg-[#EEF2FF]/70"
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-xl bg-white border border-[#EEEDF5] flex items-center justify-center shrink-0 shadow-xs mt-0.5">
                      {getCategoryIcon(n.category)}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[#141632] truncate">
                          {n.title}
                        </span>
                        {!n.is_read && (
                          <span className="w-2 h-2 rounded-full bg-[#2E5BFF] shrink-0" />
                        )}
                      </div>
                      <p className="text-xs text-[#6B6E8C] mt-1 leading-relaxed">
                        {n.message}
                      </p>
                      <div className="flex items-center justify-between mt-2.5 text-[11px] text-[#B7B9CC]">
                        <span>{n.created_at}</span>
                        {n.action_url && (
                          <span className="text-[#2E5BFF] font-medium flex items-center gap-1">
                            View <ExternalLink className="w-3 h-3" />
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}