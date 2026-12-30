import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { getStoredUser, storeUser } from '../api/client'
import type { UserInfo } from '../api/types'

interface AuthContextValue {
  user: UserInfo | null
  setUser: (u: UserInfo | null) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextValue>({ user: null, setUser: () => {}, logout: () => {} })

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<UserInfo | null>(() => getStoredUser())

  const setUser = useCallback((u: UserInfo | null) => {
    storeUser(u)
    setUserState(u)
  }, [])

  const logout = useCallback(() => {
    storeUser(null)
    setUserState(null)
  }, [])

  const value = useMemo(() => ({ user, setUser, logout }), [user, setUser, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
