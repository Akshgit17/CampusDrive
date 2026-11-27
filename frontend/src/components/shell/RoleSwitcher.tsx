import React from "react"

export type RoleType =
  | "Super Admin"
  | "College Admin"
  | "Placement Officer"
  | "Faculty Coordinator"
  | "Student"

interface RoleSwitcherProps {
  currentRole: RoleType
  onSelectRole: (role: RoleType) => void
}

const ROLES: RoleType[] = [
  "Student",
  "Placement Officer",
  "Faculty Coordinator",
  "College Admin",
  "Super Admin",
]

export const RoleSwitcher: React.FC<RoleSwitcherProps> = ({ currentRole, onSelectRole }) => {
  return (
    <div className="fixed bottom-4 left-1/2 -translate-x-1/2 z-50">
      <div className="bg-[#141632] text-white px-3 py-1.5 rounded-full shadow-2xl flex items-center gap-1.5 text-xs border border-white/10 backdrop-blur-md">
        <span className="text-[#B7B9CC] pl-2 font-medium">Preview as</span>
        <div className="flex items-center gap-1">
          {ROLES.map((role) => {
            const isActive = currentRole === role
            return (
              <button
                key={role}
                onClick={() => onSelectRole(role)}
                className={`px-3 py-1 rounded-full text-xs font-semibold transition-all ${
                  isActive
                    ? "bg-white text-[#141632] shadow-xs"
                    : "text-[#B7B9CC] hover:text-white hover:bg-white/10"
                }`}
              >
                {role}
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}