// Types alignés sur les schémas Pydantic du backend (backend/app/modules/*/schemas.py)

export type Level = "beginner" | "intermediate" | "advanced" | "expert";
export type SkillCategory = "technical" | "language" | "soft" | "managerial" | "other";
export type Band = "strong" | "medium" | "weak";

export interface User { id: number; email: string; full_name: string }
export interface TokenOut { access_token: string; token_type: string; user: User }

export interface Profile {
  first_name: string; last_name: string; email: string; phone: string; city: string; country: string;
  nationality: string; birth_date: string; linkedin_url: string; portfolio_url: string;
  headline: string; summary: string; desired_titles: string[]; desired_locations: string[];
  remote_preference: "onsite" | "hybrid" | "remote" | "any"; contract_types: string[];
  languages: { name: string; level: string }[];
}
export interface Skill { id: number; name: string; level: Level; category: SkillCategory; source: string }
interface Timeline { start_date: string; end_date: string; current: boolean; description: string }
export interface Experience extends Timeline { id: number; title: string; company: string; location: string }
export interface Education extends Timeline {
  id: number; school: string; degree: string; field: string; level: string; grade: string;
}
export interface Certificate {
  id: number; name: string; issuer: string; issued_date: string; expiry_date: string; url: string;
}
export interface FullProfile {
  profile: Profile; skills: Skill[]; experiences: Experience[]; education: Education[];
  certificates: Certificate[]; completeness: number; years_of_experience: number;
}
export interface SkillSuggestion { name: string; category: SkillCategory; reason: string }

export interface CVDraft {
  personal: Partial<Profile>;
  skills: { name: string; level: Level; category: SkillCategory }[];
  experiences: Omit<Experience, "id">[];
  education: Omit<Education, "id">[];
  certificates: Omit<Certificate, "id">[];
  languages: { name: string; level: string }[];
  method: "llm" | "rules";
  warnings: string[];
}

export interface MatchSummary { score: number; band: Band; missing_count: number; top_missing: string[] }
export interface Criterion { key: string; label: string; score: number; weight: number; detail: string }
export interface MissingSkill {
  name: string; importance: "critique" | "important" | "souhaitable";
  resources: { label: string; url: string }[];
}
export interface MatchDetail {
  score: number; band: Band; semantic_mode: "semantic" | "lexical"; criteria: Criterion[];
  matched_skills: { name: string; how: "profil" | "déduite"; level: Level | null }[];
  missing_skills: MissingSkill[];
}
export interface JobCard {
  id: number; source: string; title: string; company: string; location: string;
  remote: "onsite" | "hybrid" | "remote" | "unknown"; contract_type: string; salary: string;
  published_at: string | null; created_at: string; required_skills: string[]; is_imported: boolean;
  match: MatchSummary | null;
}
export interface JobDetail extends JobCard {
  url: string; description: string; nice_to_have_skills: string[]; soft_skills: string[]; missions: string[];
  experience_min_years: number | null; education_level: string; summary: string; analyzed_by: "rules" | "llm";
  match_detail: MatchDetail | null;
}
export interface JobPage { items: JobCard[]; total: number; page: number; page_size: number }
export interface JobSource {
  name: string; label: string; requires_key: boolean; available: boolean; count: number;
}
export interface Health {
  status: string;
  llm: { provider: string; model: string | null; configured: boolean; last_error: string | null };
  embeddings: { mode: "semantic" | "lexical" | "loading"; model: string | null; fallback_reason: string | null };
}

// --- Candidatures -----------------------------------------------------------------
export type AppStatus = "draft" | "ready" | "sent" | "interview" | "offer" | "rejected" | "withdrawn";
export interface JobRef { id: number; title: string; company: string; location: string; url: string; source: string }
export interface TailoredExperience {
  id: number; title: string; company: string; location: string; period: string; bullets: string[];
}
export interface TailoredCV {
  headline?: string; summary?: string; skills?: string[]; experiences?: TailoredExperience[];
  education?: { school: string; degree: string; period: string; grade: string }[];
  certificates?: { name: string; issuer: string; date: string }[];
  languages?: { name: string; level: string }[];
}
export interface QA { question: string; answer: string }
export interface Application {
  id: number; status: AppStatus; language: "fr" | "en"; job: JobRef; email_subject: string; cover_letter: string;
  tailored_cv: TailoredCV; answers: QA[]; generated_by: "llm" | "rules" | ""; sent_via: string; sent_to: string;
  sent_at: string | null; follow_up_at: string | null; notes: string; created_at: string; updated_at: string;
  contact_email: string; warning: string;
}
export interface ApplicationSummary {
  id: number; status: AppStatus; job: JobRef; score: number | null; band: Band | null; sent_via: string;
  sent_at: string | null; follow_up_at: string | null; follow_up_due: boolean; updated_at: string;
}

// --- Simulation d'entretien ------------------------------------------------------
export type QuestionType = "technical" | "behavioral" | "situational" | "motivation";
export interface InterviewQuestion {
  id: string; type: QuestionType; question: string; expected_points: string[]; answer: string;
  score: number | null; feedback: string; strengths: string[]; improvements: string[]; improved_answer: string;
  reaction?: string; follow_up?: boolean;
}
export type Interviewer = "hr" | "tech" | "mixed";
export interface InterviewSession {
  id: number; job_id: number | null; role: string; company: string; language: "fr" | "en"; interviewer: Interviewer;
  status: "in_progress" | "completed"; questions: InterviewQuestion[]; overall_score: number | null;
  summary: { verdict?: string; strengths?: string[]; improvements?: string[]; next_steps?: string[] };
  generated_by: string; created_at: string; warning: string;
}
export interface InterviewSummary {
  id: number; job_id: number | null; role: string; company: string; status: string;
  overall_score: number | null; answered: number; total: number; created_at: string;
}
