import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";

import { Layout } from "@/components/app/Layout";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider, useAuth } from "@/hooks/useAuth";
import ApplicationPage from "@/pages/ApplicationPage";
import ApplicationsPage from "@/pages/ApplicationsPage";
import AuthPage from "@/pages/AuthPage";
import CvImportPage from "@/pages/CvImportPage";
import InterviewPage from "@/pages/InterviewPage";
import InterviewsPage from "@/pages/InterviewsPage";
import JobDetailPage from "@/pages/JobDetailPage";
import JobsPage from "@/pages/JobsPage";
import ProfilePage from "@/pages/ProfilePage";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 30_000 } },
});

function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return null;
  if (!user) return <Navigate to="/connexion" state={{ from: location.pathname }} replace />;
  return <Outlet />;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={200}>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/connexion" element={<AuthPage mode="login" />} />
              <Route path="/inscription" element={<AuthPage mode="register" />} />
              <Route element={<RequireAuth />}>
                <Route element={<Layout />}>
                  <Route index element={<JobsPage />} />
                  <Route path="offres/:id" element={<JobDetailPage />} />
                  <Route path="candidatures" element={<ApplicationsPage />} />
                  <Route path="candidatures/:id" element={<ApplicationPage />} />
                  <Route path="entretiens" element={<InterviewsPage />} />
                  <Route path="entretiens/:id" element={<InterviewPage />} />
                  <Route path="profil" element={<ProfilePage />} />
                  <Route path="profil/import-cv" element={<CvImportPage />} />
                </Route>
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </TooltipProvider>
      <Toaster position="bottom-right" richColors closeButton />
    </QueryClientProvider>
  );
}
