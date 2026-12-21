import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { PageLoader } from "@/components/ui";
import { AppShell } from "@/layouts/AppShell";
import { useAuth } from "@/lib/auth";
import { AdminPage } from "@/features/admin/AdminPage";
import { ApplicationsPage } from "@/features/applications/ApplicationsPage";
import { ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage } from "@/features/auth/AuthPages";
import { CareerProfilePage } from "@/features/career-profile/CareerProfilePage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { ImportPage } from "@/features/import/ImportPage";
import { JobMatchPage } from "@/features/job-match/JobMatchPage";
import { ApplicationPackPage } from "@/features/applications/ApplicationPackPage";
import { CoverLetterEditorPage } from "@/features/cover-letters/CoverLetterEditorPage";
import { CoverLettersPage } from "@/features/cover-letters/CoverLettersPage";
import { OnboardingPage } from "@/features/onboarding/OnboardingPage";
import { HelpPage, PrivacyPage, TermsPage } from "@/features/public/InfoPages";
import { LandingPage } from "@/features/public/LandingPage";
import { ResumeEditorPage } from "@/features/resumes/ResumeEditorPage";
import { ResumesPage } from "@/features/resumes/ResumesPage";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { TemplatesPage } from "@/features/templates/TemplatesPage";

function RequireAuth({ children, allowUnonboarded = false }: { children: ReactNode; allowUnonboarded?: boolean }) {
  const { me, loading } = useAuth();
  const location = useLocation();
  if (loading) return <PageLoader />;
  if (!me) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (!me.user.onboarded && !allowUnonboarded) return <Navigate to="/onboarding" replace />;
  return <>{children}</>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const { me, loading } = useAuth();
  if (loading) return <PageLoader />;
  if (me) return <Navigate to="/app" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/help" element={<HelpPage />} />
      <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
      <Route path="/register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/onboarding" element={<RequireAuth allowUnonboarded><OnboardingPage /></RequireAuth>} />
      <Route path="/app" element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route index element={<DashboardPage />} />
        <Route path="profile" element={<CareerProfilePage />} />
        <Route path="resumes" element={<ResumesPage />} />
        <Route path="import" element={<ImportPage />} />
        <Route path="resumes/:resumeId" element={<ResumeEditorPage />} />
        <Route path="job-match" element={<JobMatchPage />} />
        <Route path="applications" element={<ApplicationsPage />} />
        <Route path="applications/:applicationId" element={<ApplicationPackPage />} />
        <Route path="cover-letters" element={<CoverLettersPage />} />
        <Route path="cover-letters/:letterId" element={<CoverLetterEditorPage />} />
        <Route path="templates" element={<TemplatesPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="admin" element={<AdminPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
