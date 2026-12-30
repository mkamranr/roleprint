import { useMutation, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { HelpCircle, Plus, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Alert, Badge, Button, Card, InputField, Modal, SelectField, useToast } from "@/components/ui";
import { AIGate, AskUser, DataPreviewButton, useAIStatus } from "@/features/ai/AIAssist";
import { api, errorMessage } from "@/lib/api";
import type { AIGapBulletResult, AIRunResult, GapAnswerResult, GapQuestion, JobAnalysis } from "@/lib/types";

type Answer = { answer: "" | "yes" | "no"; where: string; detail: string };
const BLANK: Answer = { answer: "", where: "skills", detail: "" };
const MAX_DETAIL = 300;

/** "Write it with AI": drafts one achievement line for the chosen role or project. The user still edits and saves it. */
function DraftModal({ analysisId, q, where, draft, placeLabel, onUse, onClose }: {
  analysisId: string; q: GapQuestion; where: string; draft: string; placeLabel: string;
  onUse: (text: string) => void; onClose: () => void;
}) {
  const [res, setRes] = useState<AIGapBulletResult | null>(null);
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState("");
  const params = { job_analysis_id: analysisId, question_key: q.key, where, draft };
  const run = async () => {
    setRunning(true);
    setErr("");
    try {
      setRes((await api.post<AIRunResult<AIGapBulletResult>>("/ai/actions/gap_bullet", params)).result);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setRunning(false);
    }
  };
  return (
    <Modal open onClose={onClose} title={`Write it with AI: ${q.requirement}`} wide
      footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <AIGate>
        {() => (
          <div className="space-y-4 text-sm">
            <p className="text-muted">
              The assistant drafts one line for <strong className="text-ink">{placeLabel}</strong> in the style of its other
              bullets, using only your Career DNA{draft ? " and what you wrote" : ""}. Drafts that add numbers or tools
              you haven't mentioned are removed.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Button icon={<Sparkles className="h-4 w-4" />} loading={running} onClick={run}>{res ? "Try again" : "Draft a line"}</Button>
              <DataPreviewButton action="gap_bullet" params={params} />
            </div>
            {err && <Alert>{err}</Alert>}
            {res && (
              <>
                {res.suggestions.length ? (
                  <ul className="space-y-2">
                    {res.suggestions.map((s) => (
                      <li key={s.text} className="flex items-start gap-3 rounded-lg border border-line p-3">
                        <div className="min-w-0 flex-1">
                          <p>{s.text}</p>
                          {s.rationale && <p className="mt-1 text-xs text-muted">Why: {s.rationale}</p>}
                        </div>
                        <Button size="sm" variant="soft" onClick={() => { onUse(s.text); onClose(); }}>Use this</Button>
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-muted">No draft could be backed up by your Career DNA. Describe what you did in your own words instead.</p>}
                {res.removed > 0 && (
                  <p className="text-xs text-muted">
                    {res.removed} draft{res.removed === 1 ? " was" : "s were"} removed because{" "}
                    {res.removed_reasons.slice(0, 2).join("; ").toLowerCase() || "they added details you haven't given"}.
                  </p>
                )}
                <AskUser questions={res.ask_user} />
              </>
            )}
          </div>
        )}
      </AIGate>
    </Modal>
  );
}

function QuestionRow({ q, a, places, aiReady, onChange, onDraft }: {
  q: GapQuestion; a: Answer; places: { value: string; label: string }[]; aiReady: boolean;
  onChange: (a: Answer) => void; onDraft: () => void;
}) {
  const yesLabel = q.strengthen ? "Yes, add it to a role" : "Yes";
  const placed = a.where.startsWith("exp:") || a.where.startsWith("proj:");
  return (
    <li className={clsx("rounded-lg border p-3", a.answer === "yes" ? "border-brand-200 bg-brand-50/40" : "border-line bg-white")}>
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{q.question}</p>
          <p className="mt-0.5 line-clamp-2 text-xs text-muted" title={q.context}>The job says: “{q.context}”</p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {q.importance === "preferred" && <Badge>Preferred</Badge>}
            {q.previous === "no" && <Badge>You said no before</Badge>}
            {q.previous === "resume" && <Badge tone="blue">Used for tailored resumes only</Badge>}
          </div>
        </div>
        <div className="flex shrink-0 overflow-hidden rounded-md border border-line text-xs" role="group" aria-label={`Answer for ${q.requirement}`}>
          {(["yes", "no", ""] as const).map((v) => (
            <button key={v || "skip"} type="button" aria-pressed={a.answer === v}
              className={clsx("px-2.5 py-1", a.answer === v && (v === "yes" ? "bg-brand-600 text-white" : "bg-slate-200"))}
              onClick={() => onChange({
                ...a, answer: v,
                // Already listed: the point is to show where it was used, so start with the first role or project.
                where: q.strengthen && a.where === "skills" ? places.find((p) => p.value !== "skills")?.value ?? "skills" : a.where,
              })}>
              {v === "yes" ? yesLabel : v === "no" ? "No" : "Skip"}
            </button>
          ))}
        </div>
      </div>
      {a.answer === "yes" && (q.kind === "language" ? (
        <InputField className="mt-3" label="Your level (optional)" maxLength={40} placeholder="e.g. Fluent, Native, B2"
          value={a.detail} onChange={(e) => onChange({ ...a, detail: e.target.value })} />
      ) : (
        <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,220px)_1fr]">
          <SelectField label="Where did you use it?" value={a.where} onChange={(e) => onChange({ ...a, where: e.target.value })}
            options={places.filter((p) => !(q.strengthen && p.value === "skills"))} />
          <div>
            <InputField label="What did you do? (optional, becomes an achievement)" maxLength={MAX_DETAIL}
              disabled={!placed} placeholder={placed ? "e.g. Built a support assistant used by 3 teams" : "Choose a role or project first"}
              value={a.detail} onChange={(e) => onChange({ ...a, detail: e.target.value })} />
            {aiReady && placed && (
              <button type="button" className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-brand-700" onClick={onDraft}>
                <Sparkles className="h-3.5 w-3.5" aria-hidden /> Write it with AI
              </button>
            )}
          </div>
        </div>
      ))}
    </li>
  );
}

/**
 * "Do you have this experience?" — yes/no questions for job requirements that Career DNA does not show yet.
 * A "yes" is saved to Career DNA (with the role or project it came from) or kept for tailored resumes only.
 */
export function GapQuestions({ a }: { a: JobAnalysis }) {
  const qc = useQueryClient();
  const toast = useToast();
  const ai = useAIStatus();
  const aiReady = !!(ai.data?.available && ai.data.enabled && ai.data.selected);
  const questions = useMemo(() => a.questions ?? [], [a.questions]);
  const places = a.places ?? [{ value: "skills", label: "Add to my skills list only" }];
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [custom, setCustom] = useState({ open: false, skill: "", where: "skills", detail: "" });
  const [drafting, setDrafting] = useState<GapQuestion | null>(null);
  useEffect(() => { setAnswers({}); setCustom({ open: false, skill: "", where: "skills", detail: "" }); }, [a.id]);

  const save = useMutation({
    mutationFn: (saveTo: "profile" | "resume") => {
      const chosen = Object.fromEntries(Object.entries(answers).filter(([, v]) => v.answer));
      return api.post<GapAnswerResult>(`/job-match/${a.id}/answers`, {
        save_to: saveTo, answers: chosen,
        custom: custom.open && custom.skill.trim() ? { skill: custom.skill, where: custom.where, detail: custom.detail } : null,
      });
    },
    onSuccess: (d, saveTo) => {
      qc.setQueryData(["job-match", a.id], d.analysis);
      qc.invalidateQueries({ queryKey: ["job-match", "list"] });
      if (saveTo === "profile") qc.invalidateQueries({ queryKey: ["profile"] });
      setAnswers({});
      setCustom({ open: false, skill: "", where: "skills", detail: "" });
      toast(d.message);
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  const gaps = questions.filter((q) => !q.strengthen);
  const stronger = questions.filter((q) => q.strengthen);
  const get = (q: GapQuestion) => answers[q.key] ?? BLANK;
  const setOne = (q: GapQuestion, v: Answer) => setAnswers((cur) => ({ ...cur, [q.key]: v }));
  const picked = Object.values(answers).filter((v) => v.answer).length + (custom.open && custom.skill.trim() ? 1 : 0);
  const anyYes = Object.values(answers).some((v) => v.answer === "yes") || (custom.open && !!custom.skill.trim());
  const row = (q: GapQuestion) => (
    <QuestionRow key={q.key} q={q} a={get(q)} places={places} aiReady={aiReady}
      onChange={(v) => setOne(q, v)} onDraft={() => setDrafting(q)} />
  );
  const draftAnswer = drafting ? get(drafting) : BLANK;

  return (
    <Card className="p-5">
      <h2 className="flex items-center gap-2 font-semibold"><HelpCircle className="h-5 w-5 text-brand-600" aria-hidden /> Do you have this experience?</h2>
      <p className="mt-1 text-sm text-muted">
        The job asks for these, but your Career DNA doesn't show them yet. Answer honestly — only a “yes” adds anything,
        and you choose whether it goes to your Career DNA or only to the tailored resume for this job.
      </p>
      {a.resume_answers && a.resume_answers.length > 0 && (
        <p className="mt-2 text-xs text-muted">
          Kept for tailored resumes only: {a.resume_answers.map((x) => x.requirement).join(", ")}.
        </p>
      )}
      {gaps.length > 0 ? <ul className="mt-4 space-y-2">{gaps.map(row)}</ul>
        : <p className="mt-4 text-sm text-muted">No open questions — every skill this job names is in your Career DNA.</p>}
      {stronger.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-semibold">Make it stronger (optional)</h3>
          <p className="mt-0.5 text-xs text-muted">These are in your Skills list but not linked to a role or project. Showing where you used them counts for more.</p>
          <ul className="mt-2 space-y-2">{stronger.map(row)}</ul>
        </>
      )}

      {custom.open ? (
        <div className="mt-4 grid gap-3 rounded-lg border border-dashed border-line p-3 sm:grid-cols-3">
          <InputField label="Skill or tool" maxLength={80} value={custom.skill} onChange={(e) => setCustom({ ...custom, skill: e.target.value })} />
          <SelectField label="Where did you use it?" value={custom.where} onChange={(e) => setCustom({ ...custom, where: e.target.value })} options={places} />
          <InputField label="What did you do? (optional)" maxLength={MAX_DETAIL} value={custom.detail}
            disabled={custom.where === "skills"} onChange={(e) => setCustom({ ...custom, detail: e.target.value })} />
        </div>
      ) : (
        <button type="button" className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-brand-700" onClick={() => setCustom({ ...custom, open: true })}>
          <Plus className="h-4 w-4" aria-hidden /> Add something else this job asks for
        </button>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Button disabled={!picked} loading={save.isPending && save.variables === "profile"} onClick={() => save.mutate("profile")}>
          Save to Career DNA{picked ? ` (${picked})` : ""}
        </Button>
        <Button variant="secondary" disabled={!anyYes} loading={save.isPending && save.variables === "resume"} onClick={() => save.mutate("resume")}
          title="Your Career DNA stays as it is; tailored resumes for this job include these answers">
          Use in tailored resume only
        </Button>
      </div>

      {drafting && (
        <DraftModal analysisId={a.id} q={drafting} where={draftAnswer.where} draft={draftAnswer.detail}
          placeLabel={places.find((p) => p.value === draftAnswer.where)?.label ?? ""}
          onUse={(text) => setOne(drafting, { ...draftAnswer, answer: "yes", detail: text.slice(0, MAX_DETAIL) })}
          onClose={() => setDrafting(null)} />
      )}
    </Card>
  );
}
