import { useEffect, useState } from "react";
import { Award, Check, ChevronRight, Save } from "lucide-react";
import { forgeApi } from "../api/client";
import type { AssessmentEvidence, LearnerProfile, Skill } from "../types/forge";

export function LearningProfilePage() {
  const [profile, setProfile] = useState<LearnerProfile | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedSkill, setSelectedSkill] = useState<Skill | null>(null);
  const [evidence, setEvidence] = useState<AssessmentEvidence[]>([]);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([forgeApi.getProfile(), forgeApi.getSkills()]).then(
      ([prof, sk]) => {
        setProfile(prof);
        setSkills(sk);
      }
    );
  }, []);

  const handleSelectSkill = async (skill: Skill) => {
    setSelectedSkill(skill);
    const ev = await forgeApi.getSkillEvidence(skill.slug);
    setEvidence(ev);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setSaving(true);
    setSavedMsg(null);
    try {
      const updated = await forgeApi.updateProfile({
        display_name: profile.display_name,
        background: profile.background,
        programming_experience: profile.programming_experience,
        technical_interests: profile.technical_interests,
        learning_objectives: profile.learning_objectives,
        long_term_goals: profile.long_term_goals,
        preferred_teaching_approach: profile.preferred_teaching_approach,
        current_engineering_level: profile.current_engineering_level,
      });
      setProfile(updated);
      setSavedMsg("Profile saved.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-100">
          Learner Profile &amp; Skill Registry
        </h1>
        <p className="text-sm text-slate-400">
          User-provided profile facts are protected from AI overwrites. Skill proficiency is strictly evidence-based.
        </p>
      </div>

      {/* Profile Editor */}
      {profile && (
        <form
          onSubmit={handleSaveProfile}
          className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Engineering Profile
            </h2>
            <div className="flex items-center gap-3">
              {savedMsg && (
                <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                  <Check className="h-3.5 w-3.5" /> {savedMsg}
                </span>
              )}
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-md bg-amber-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? "Saving..." : "Save Profile"}
              </button>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs text-slate-400">Display Name</label>
              <input
                value={profile.display_name}
                onChange={(e) => setProfile({ ...profile, display_name: e.target.value })}
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Current Engineering Level</label>
              <input
                value={profile.current_engineering_level}
                onChange={(e) =>
                  setProfile({ ...profile, current_engineering_level: e.target.value })
                }
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Programming Experience</label>
              <textarea
                rows={2}
                value={profile.programming_experience}
                onChange={(e) =>
                  setProfile({ ...profile, programming_experience: e.target.value })
                }
                placeholder="e.g., 1 year Python, basic NumPy"
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Background</label>
              <textarea
                rows={2}
                value={profile.background}
                onChange={(e) => setProfile({ ...profile, background: e.target.value })}
                placeholder="Educational and professional background"
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Learning Objectives</label>
              <textarea
                rows={2}
                value={profile.learning_objectives}
                onChange={(e) =>
                  setProfile({ ...profile, learning_objectives: e.target.value })
                }
                placeholder="Short-term skills to build"
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Long-Term Goals &amp; Teaching Preference</label>
              <textarea
                rows={2}
                value={profile.long_term_goals}
                onChange={(e) => setProfile({ ...profile, long_term_goals: e.target.value })}
                placeholder="Long-term AI/ML engineering goals"
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
              />
            </div>
          </div>
        </form>
      )}

      {/* Skill Registry + Evidence */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Skill Registry ({skills.length} Competencies)
          </h2>
          <div className="mt-3 divide-y divide-slate-800/80">
            {skills.map((skill) => (
              <button
                key={skill.id}
                onClick={() => void handleSelectSkill(skill)}
                className={`flex w-full items-center justify-between py-2.5 px-2 text-left transition hover:bg-slate-800/40 ${
                  selectedSkill?.id === skill.id ? "bg-slate-800/60" : ""
                }`}
              >
                <div>
                  <p className="text-sm font-medium text-slate-200">{skill.name}</p>
                  <p className="text-[11px] text-slate-400">
                    {skill.category} · {skill.successful_demonstrations} passed /{" "}
                    {skill.failed_attempts} failed
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-amber-300">
                    {skill.proficiency_state}
                  </span>
                  <ChevronRight className="h-4 w-4 text-slate-500" />
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <div className="flex items-center gap-2">
            <Award className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Assessment Evidence
            </h2>
          </div>
          {!selectedSkill ? (
            <p className="mt-4 text-xs text-slate-400">
              Select a skill to inspect verified assessment evidence and known weaknesses.
            </p>
          ) : (
            <div className="mt-4 space-y-4">
              <div>
                <p className="text-sm font-semibold text-slate-100">{selectedSkill.name}</p>
                <p className="text-xs text-slate-400">
                  State: {selectedSkill.proficiency_state} · Confidence:{" "}
                  {Math.round(selectedSkill.confidence_level * 100)}%
                </p>
              </div>
              {selectedSkill.known_weaknesses.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-rose-300">Known Weaknesses</p>
                  <ul className="mt-1 list-disc pl-4 text-xs text-slate-300">
                    {selectedSkill.known_weaknesses.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div>
                <p className="text-xs font-semibold text-slate-300">Evidence Log</p>
                {evidence.length === 0 ? (
                  <p className="mt-1 text-xs text-slate-500">No evidence recorded yet.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {evidence.map((ev) => (
                      <li
                        key={ev.id}
                        className="rounded border border-slate-800 bg-slate-950/60 p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between text-[11px] text-slate-400">
                          <span>{ev.evidence_type}</span>
                          <span className="font-mono text-amber-300">{ev.assistance_level}</span>
                        </div>
                        <p className="mt-1 text-slate-200">{ev.summary}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
