import React from "react"

export interface StatusBadgeProps {
  status: string
  className?: string
  size?: "sm" | "md"
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  className = "",
  size = "md",
}) => {
  const normalized = status.toUpperCase().replace(/\s+/g, "_")

  let bgClass = "bg-[#EEEDF5]"
  let textClass = "text-[#3A3D5C]"
  let dotClass = "bg-[#6B6E8C]"
  let label = status

  switch (normalized) {
    case "DRAFT":
      bgClass = "bg-[#EEEDF5]"
      textClass = "text-[#3A3D5C]"
      dotClass = "bg-[#6B6E8C]"
      label = "Draft"
      break
    case "UPCOMING":
    case "SCHEDULED":
      bgClass = "bg-[#ECFEFF]"
      textClass = "text-[#0891B2]"
      dotClass = "bg-[#06B6D4]"
      label = normalized === "SCHEDULED" ? "Scheduled" : "Upcoming"
      break
    case "OPEN":
    case "PUBLISHED":
    case "ACTIVE":
    case "IN_PROGRESS":
      bgClass = "bg-[#EEF2FF]"
      textClass = "text-[#2348E6]"
      dotClass = "bg-[#2E5BFF]"
      label = normalized === "IN_PROGRESS" ? "In Progress" : "Active"
      break
    case "IN_REVIEW":
    case "AWAITING_VERIFICATION":
    case "PENDING":
    case "AWAITING_ONBOARDING":
      bgClass = "bg-[#FFFBEB]"
      textClass = "text-[#B45309]"
      dotClass = "bg-[#F59E0B]"
      label = "In Review"
      break
    case "SHORTLISTED":
    case "IN_INTERVIEW":
    case "IN_ASSESSMENT":
      bgClass = "bg-[#EFEBFF]"
      textClass = "text-[#6D28D9]"
      dotClass = "bg-[#8B5CF6]"
      label = normalized === "IN_INTERVIEW" ? "In Interview" : "Shortlisted"
      break
    case "VERIFIED":
    case "PLACED":
    case "OFFER_ACCEPTED":
    case "ACCEPTED":
    case "CHECKED_IN":
    case "COMPLETED":
    case "JOINED":
      bgClass = "bg-[#ECFDF5]"
      textClass = "text-[#065F46]"
      dotClass = "bg-[#10B981]"
      label = normalized === "CHECKED_IN" ? "Checked In" : normalized === "PLACED" || normalized === "OFFER_ACCEPTED" ? "Placed" : "Verified"
      break
    case "REJECTED":
    case "WITHDRAWN":
    case "FAILED":
    case "ABSENT":
    case "DECLINED":
    case "REVOKED":
    case "DEBARRED":
      bgClass = "bg-[#FFE9DC]"
      textClass = "text-[#C2410C]"
      dotClass = "bg-[#FF7A6B]"
      label = normalized === "ABSENT" ? "Absent" : normalized === "DECLINED" ? "Declined" : "Rejected"
      break
    case "OPTED_OUT":
      bgClass = "bg-[#F3F4F6]"
      textClass = "text-[#4B5563]"
      dotClass = "bg-[#9CA3AF]"
      label = "Higher Studies (Opted Out)"
      break
    default:
      label = status
      break
  }

  const sizeClasses =
    size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs"

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold rounded-full tracking-tight shrink-0 ${bgClass} ${textClass} ${sizeClasses} ${className}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotClass}`} />
      <span>{label}</span>
    </span>
  )
}