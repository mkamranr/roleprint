import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileSearch, ListChecks, Sparkles, Target } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Alert, Button, Card, PageHeader, SelectField, TextareaField } from "@/components/ui";
import { api } from "@/lib/api";
import type { ResumeSummary } from "@/lib/types";

const COMING = [
  { icon: <ListChecks className="h-5 w-5" />, title: "Requirement extraction", body: "Must-haves, nice-to-haves, tools and seniority signals pulled from the job description." },
  { icon: <Target className="h-5 w-5" />, title: "Evidence-based match", body: "Each requirement mapped to the experiences, projects and skills in your Career DNA — with gaps shown honestly." },
  { icon: <CheckCircle2 className="h-5 w-5" />, title: "Tailoring checklist", body: "Suggested section order, achievements to surface and keywords you can truthfully include." },
];

export function JobMatchPage() {
  const resumes = useQuery({ queryKey: ["resumes", "active"], queryFn: () => api.get<ResumeSummary[]>("/resumes?status=active") });
  const [jd, setJd] = useState("");
  const [resumeId, setResumeId] = useState("");

  return (
    <div>
      <PageHeader icon={<FileSearch className="h-6 w-6" />} title="Job Match Studio" subtitle="Compare a job description with your Career DNA and tailor with evidence." />
      <Alert tone="blue">
        Job Match analysis arrives in the next iteration. You can already paste a job description into an application in the
        {" "}<Link className="font-medium underline" to="/app/applications">Application Tracker</Link> so it's ready when matching launches.
      </Alert>

      <div className="mt-5 grid gap-5 lg:grid-cols-5">
        <Card className="p-5 lg:col-span-3">
          <h2 className="font-semibold">Job description</h2>
          <p className="mt-1 text-sm text-muted">Paste the full posting. Nothing is sent anywhere until analysis is available.</p>
          <TextareaField className="mt-4" label="Job description text" rows={12} maxLength={20000} value={jd} onChange={(e) => setJd(e.target.value)}
            placeholder="Paste the job posting here…" />
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <SelectField label="Compare with resume" value={resumeId} onChange={(e) => setResumeId(e.target.value)}
              options={[{ value: "", label: "Career DNA (all evidence)" }, ...(resumes.data ?? []).map((r) => ({ value: r.id, label: r.title }))]} />
            <div className="flex items-end">
              <Button icon={<Sparkles className="h-4 w-4" />} disabled title="Available in the next iteration">Analyze match</Button>
            </div>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-2">
          <h2 className="font-semibold">What you'll get</h2>
          <ul className="mt-4 space-y-4">
            {COMING.map((c) => (
              <li key={c.title} className="flex gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">{c.icon}</span>
                <div>
                  <p className="text-sm font-medium">{c.title}</p>
                  <p className="text-sm text-muted">{c.body}</p>
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-xs text-muted">
            Roleprint never promises an "ATS score". Matching shows which requirements your real experience supports — and which it doesn't.
          </p>
        </Card>
      </div>
    </div>
  );
}
