import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { History, RotateCcw, Save } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, InputField, Modal, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { Resume, ResumeVersion } from "@/lib/types";

const SOURCE_LABEL: Record<string, string> = {
  profile: "From Career DNA",
  manual: "Saved version",
  duplicated: "Duplicated",
  restored: "Restored",
  export: "Exported",
  imported: "Imported",
  tailored: "Tailored",
  country: "Country adaptation",
};

interface CompareResult {
  reordered: boolean;
  template_changed: boolean;
  sections: { section: string; status: "added" | "removed" | "changed" | "unchanged"; added: string[]; removed: string[] }[];
}

export function VersionsModal({
  resumeId,
  open,
  onClose,
  beforeAction,
  onRestored,
}: {
  resumeId: string;
  open: boolean;
  onClose: () => void;
  beforeAction: () => Promise<void>;
  onRestored: (r: Resume) => void;
}) {
  const qc = useQueryClient();
  const [summary, setSummary] = useState("");
  const [compare, setCompare] = useState<string[]>([]);
  const versions = useQuery({
    queryKey: ["resume", resumeId, "versions"],
    queryFn: () => api.get<ResumeVersion[]>(`/resumes/${resumeId}/versions`),
    enabled: open,
  });

  const save = useMutation({
    mutationFn: async () => {
      await beforeAction();
      return api.post(`/resumes/${resumeId}/versions`, { change_summary: summary });
    },
    onSuccess: () => {
      setSummary("");
      qc.invalidateQueries({ queryKey: ["resume", resumeId, "versions"] });
    },
  });

  const restore = useMutation({
    mutationFn: async (versionId: string) => {
      await beforeAction();
      return api.post<Resume>(`/resumes/${resumeId}/versions/${versionId}/restore`);
    },
    onSuccess: (r) => {
      onRestored(r);
      qc.invalidateQueries({ queryKey: ["resume", resumeId, "versions"] });
    },
  });

  const diff = useQuery({
    queryKey: ["resume", resumeId, "compare", ...compare],
    queryFn: () => api.get<CompareResult>(`/resumes/${resumeId}/versions/compare?a=${compare[0]}&b=${compare[1]}`),
    enabled: compare.length === 2,
  });

  const toggleCompare = (id: string) =>
    setCompare((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c.slice(-1), id]));

  return (
    <Modal open={open} onClose={onClose} title="Version history" wide>
      <div className="space-y-5">
        <div className="flex flex-wrap items-end gap-2">
          <InputField className="min-w-[240px] flex-1" label="Save a named version" placeholder="e.g. Before tailoring for Booking.com" value={summary} maxLength={500} onChange={(e) => setSummary(e.target.value)} />
          <Button icon={<Save className="h-4 w-4" />} loading={save.isPending} onClick={() => save.mutate()}>Save version</Button>
        </div>
        {(save.error || restore.error) && <Alert>{errorMessage(save.error || restore.error)}</Alert>}
        <p className="text-xs text-muted">Versions are immutable snapshots. Restoring creates a new version — history is never overwritten. Select two versions to compare.</p>
        {versions.isLoading ? (
          <Spinner />
        ) : (
          <ul className="divide-y divide-line rounded-lg border border-line">
            {versions.data?.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
                <input type="checkbox" className="h-4 w-4" aria-label={`Compare version ${v.version_no}`} checked={compare.includes(v.id)} onChange={() => toggleCompare(v.id)} />
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">v{v.version_no}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">{v.change_summary || SOURCE_LABEL[v.source_type]}</span>
                  <span className="text-xs text-muted">{shortDate(v.created_at)} · template {v.template_slug}</span>
                </span>
                <Badge>{SOURCE_LABEL[v.source_type] ?? v.source_type}</Badge>
                <Button size="sm" variant="ghost" icon={<RotateCcw className="h-4 w-4" />} loading={restore.isPending && restore.variables === v.id} onClick={() => restore.mutate(v.id)}>
                  Restore
                </Button>
              </li>
            ))}
          </ul>
        )}
        {compare.length === 2 && (
          <div className="rounded-lg border border-line p-4">
            <p className="mb-3 flex items-center gap-2 text-sm font-semibold"><History className="h-4 w-4" /> Comparison</p>
            {diff.isLoading && <Spinner />}
            {diff.data && (
              <div className="space-y-3 text-sm">
                {diff.data.reordered && <Alert tone="blue">Sections were reordered.</Alert>}
                {diff.data.template_changed && <Alert tone="blue">The template changed.</Alert>}
                {diff.data.sections.filter((s) => s.status !== "unchanged").length === 0 && <p className="text-muted">No content differences.</p>}
                {diff.data.sections.filter((s) => s.status !== "unchanged").map((s) => (
                  <div key={s.section}>
                    <p className="font-medium">{s.section} <Badge tone={s.status === "added" ? "green" : s.status === "removed" ? "red" : "amber"}>{s.status}</Badge></p>
                    <ul className="mt-1 space-y-1">
                      {s.removed.map((x, i) => <li key={`r${i}`} className="rounded bg-red-50 px-2 py-1 text-red-800"><span className="sr-only">Removed: </span>− {x}</li>)}
                      {s.added.map((x, i) => <li key={`a${i}`} className="rounded bg-emerald-50 px-2 py-1 text-emerald-800"><span className="sr-only">Added: </span>+ {x}</li>)}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}
