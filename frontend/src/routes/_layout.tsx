import { useQuery } from "@tanstack/react-query"
import {
  createFileRoute,
  Outlet,
  redirect,
  useLocation,
} from "@tanstack/react-router"

import { ConsentService } from "@/client"
import { Footer } from "@/components/Common/Footer"
import { getProfileQueryOptions } from "@/components/Profile/queries"
import SexGate from "@/components/Profile/SexGate"
import AppSidebar from "@/components/Sidebar/AppSidebar"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout")({
  component: Layout,
  beforeLoad: async () => {
    if (!isLoggedIn()) {
      throw redirect({
        to: "/login",
      })
    }
  },
})

/**
 * The screen of the route, unless the patient still owes their sex (asked
 * once, after the consent). /settings stays open: deleting the account must not
 * require answering.
 */
function Content() {
  const { pathname } = useLocation()
  const { data: consent, isLoading: consentLoading } = useQuery({
    queryKey: ["consent"],
    queryFn: async () =>
      (await ConsentService.readConsent({ throwOnError: false })).data ?? null,
    retry: false,
  })
  const { data: profile, isLoading: profileLoading } = useQuery({
    ...getProfileQueryOptions(),
    enabled: !consentLoading && !!consent,
  })

  if (pathname === "/settings") return <Outlet />
  if (consentLoading || profileLoading) return null
  const owesSex =
    !!consent && !!profile && !["female", "male"].includes(profile.sex ?? "")
  return owesSex ? <SexGate /> : <Outlet />
}

function Layout() {
  return (
    <SidebarProvider>
      <AppSidebar />
      <SidebarInset>
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-2 border-b bg-background px-4">
          <SidebarTrigger className="-ml-1 text-muted-foreground" />
        </header>
        <main className="flex-1 p-6 md:p-8">
          <div className="mx-auto max-w-7xl">
            <Content />
          </div>
        </main>
        <Footer />
      </SidebarInset>
    </SidebarProvider>
  )
}
