export interface User { id: number; email: string; full_name: string; preferences: Preferences; created_at: string }
export interface Preferences { desired_roles?: string[]; locations?: string[]; remote_only?: boolean; min_salary?: number | null }
export interface Suggestion { priority: "high" | "medium" | "low"; text: string }
export interface Analysis {
  score: number;
  components: Record<string, { score: number; max: number }>;
  sections_found: string[];
  contact: Record<string, boolean>;
  stats: { words: number; bullets: number; quantified_bullets: number; action_verb_bullets: number; skills_detected: number };
  years_experience: number; seniority: string; skills: string[];
  skills_by_category: Record<string, string[]>;
  likely_roles: { role: string; fit: number }[];
  weak_phrases: { line: string; phrase: string }[];
  suggestions: Suggestion[];
}
export interface ResumeSummary { id: number; filename: string; years_experience: number; skills: string[]; is_active: boolean; created_at: string; score: number | null }
export interface Resume extends ResumeSummary { analysis: Analysis; embedding_model: string }
export interface Job {
  id: number; owner_id: number | null; title: string; company: string; location: string; remote: boolean; employment_type: string;
  seniority: string; salary_min: number | null; salary_max: number | null; currency: string; description: string;
  required_skills: string[]; preferred_skills: string[]; min_years: number | null; source: string; url: string; created_at: string;
}
export interface MatchBrief { score: number; label: string }
export interface Match extends MatchBrief {
  components: Record<"skills" | "semantic" | "experience" | "preferences", { score: number; weight: number }>;
  matched_skills: { skill: string; kind: string; required: boolean }[];
  related_skills: { skill: string; via: string; required: boolean }[];
  missing_required: string[]; missing_preferred: string[]; notes: string[];
}
export interface PlanStep { skill: string; category: string; order: number; est_weeks: number; starts_week: number; phase: string; prerequisites: string[]; practice_project: string }
export interface MissingSkill { skill: string; required: boolean; priority: number; market_share?: number | null; adjacent_strength: string | null; category: string }
export interface Gap {
  target: { type: string; title: string; company?: string; id?: number; jobs_analyzed?: number };
  coverage: number | null; strengths: string[]; missing: MissingSkill[]; plan: PlanStep[]; total_weeks: number; data_note?: string;
}
export interface SearchResult { total: number; expanded_with: string[]; has_resume: boolean; items: { job: Job; relevance: number; match: MatchBrief | null }[] }
export interface Application {
  id: number; job_id: number | null; company: string; title: string; status: Status; notes: string; applied_at: string | null;
  next_action: string; next_action_at: string | null; created_at: string; updated_at: string;
}
export interface AppEvent { id: number; from_status: string | null; to_status: string; note: string; created_at: string }
export const STATUSES = ["saved", "applied", "screening", "interview", "offer", "rejected", "withdrawn"] as const;
export type Status = (typeof STATUSES)[number];
export interface Source { type: string; id: number; title: string; text: string; score: number; ref: string }
export interface ChatMsg { id?: number; role: "user" | "assistant"; content: string; sources?: Source[]; mode?: string }
export interface Tailor {
  keyword_alignment: { present: string[]; add_if_true: string[]; nice_to_add_if_true: string[]; advice: string };
  evidence: string[]; cover_letter: string; cover_letter_mode: string;
}
export interface Insights {
  market: {
    jobs: number; remote_share: number | null; highlights: string[];
    top_skills: { skill: string; jobs: number; share: number; have: boolean; category: string }[];
    salary_by_seniority: { seniority: string; count: number; median_min: number; median_max: number }[];
    by_category: { category: string; mentions: number }[];
  };
  personal: {
    total: number; applied: number; interview_rate: number | null; offer_rate: number | null; resume_score: number | null; notes: string[];
    funnel: { status: Status; count: number }[];
    stale: { id: number; company: string; title: string; status: string; days: number }[];
    upcoming: { id: number; company: string; title: string; next_action: string; when: string }[];
  };
}
