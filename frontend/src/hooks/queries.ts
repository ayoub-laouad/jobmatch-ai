import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";
import type {
  Application, ApplicationSummary, CVDraft, FullProfile, Health, InterviewSession, InterviewSummary, JobDetail,
  JobPage, JobSource, Profile, SkillSuggestion,
} from "@/api/types";

export const keys = {
  profile: ["profile"] as const,
  suggestions: ["profile", "suggestions"] as const,
  jobs: (params: Record<string, string | number>) => ["jobs", params] as const,
  job: (id: number) => ["job", id] as const,
  sources: ["jobs", "sources"] as const,
  health: ["health"] as const,
  applications: ["applications"] as const,
  application: (id: number) => ["application", id] as const,
  interviews: ["interviews"] as const,
  interview: (id: number) => ["interview", id] as const,
  mailStatus: ["mail-status"] as const,
};

export const useHealth = () =>
  useQuery({ queryKey: keys.health, queryFn: () => api<Health>("/health"), refetchInterval: 30_000 });

export const useProfile = () => useQuery({ queryKey: keys.profile, queryFn: () => api<FullProfile>("/profile") });

export const useSkillSuggestions = () =>
  useQuery({ queryKey: keys.suggestions, queryFn: () => api<SkillSuggestion[]>("/profile/skills/suggestions") });

/** Après toute modification du profil, les scores des offres changent : on invalide les deux. */
function useInvalidateProfile() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: keys.profile });
    qc.invalidateQueries({ queryKey: ["jobs"] });
    qc.invalidateQueries({ queryKey: ["job"] });
  };
}

export function useUpdateProfile() {
  const invalidate = useInvalidateProfile();
  return useMutation({
    mutationFn: (p: Profile) => api<FullProfile>("/profile", { method: "PUT", json: p }),
    onSuccess: invalidate,
  });
}

/** Mutation générique sur le profil (compétences, expériences...). */
export function useProfileMutation<TVars>(fn: (v: TVars) => Promise<unknown>) {
  const invalidate = useInvalidateProfile();
  return useMutation({ mutationFn: fn, onSuccess: invalidate });
}

export const useJobs = (params: Record<string, string | number>) =>
  useQuery({
    queryKey: keys.jobs(params),
    queryFn: () => {
      const qs = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]));
      return api<JobPage>(`/jobs?${qs}`);
    },
    placeholderData: (prev) => prev,
  });

export const useJob = (id: number) => useQuery({ queryKey: keys.job(id), queryFn: () => api<JobDetail>(`/jobs/${id}`) });

export const useSources = () => useQuery({ queryKey: keys.sources, queryFn: () => api<JobSource[]>("/jobs/sources") });

export function useCvParse() {
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api<CVDraft>("/cv/parse", { method: "POST", body: form });
    },
  });
}

export const useApplications = () =>
  useQuery({ queryKey: keys.applications, queryFn: () => api<ApplicationSummary[]>("/applications") });

export const useApplication = (id: number) =>
  useQuery({ queryKey: keys.application(id), queryFn: () => api<Application>(`/applications/${id}`) });

export const useMailStatus = () =>
  useQuery({ queryKey: keys.mailStatus, queryFn: () => api<{ configured: boolean; from: string | null }>("/applications/mail-status") });

export const useInterviews = () =>
  useQuery({ queryKey: keys.interviews, queryFn: () => api<InterviewSummary[]>("/interviews") });

export const useInterview = (id: number) =>
  useQuery({ queryKey: keys.interview(id), queryFn: () => api<InterviewSession>(`/interviews/${id}`) });
