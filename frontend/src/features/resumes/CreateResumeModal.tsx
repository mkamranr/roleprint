import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Button, InputField, Modal, SelectField } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { COUNTRIES } from "@/lib/reference";
import type { Resume, Template } from "@/lib/types";

export function useTemplates() {
  return useQuery({ queryKey: ["templates"], queryFn: () => api.get<Template[]>("/templates"), staleTime: 10 * 60_000 });
}

export function CreateResumeModal({ open, onClose, defaultTemplate }: { open: boolean; onClose: () => void; defaultTemplate?: string }) {
  const { me } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const templates = useTemplates();
  const [form, setForm] = useState({
    title: "",
    target_role: "",
    target_country: me?.settings.country_code ?? "",
    template_slug: defaultTemplate ?? "meridian",
  });

  const create = useMutation({
    mutationFn: () => api.post<Resume>("/resumes", { ...form, title: form.title || form.target_role || "My resume" }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ["resumes"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
      navigate(`/app/resumes/${r.id}`);
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate();
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create a resume from your Career DNA"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="create-resume" loading={create.isPending}>Create resume</Button>
        </>
      }
    >
      <form id="create-resume" onSubmit={submit} className="space-y-4">
        {create.error && <Alert>{errorMessage(create.error)}</Alert>}
        <p className="text-sm text-muted">
          We copy your current profile into a new, independent version. Later profile edits won't silently change it.
        </p>
        <InputField label="Resume name" placeholder="e.g. Senior AI Engineer – Netherlands" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} maxLength={200} />
        <div className="grid gap-4 sm:grid-cols-2">
          <InputField label="Target role" placeholder="e.g. Senior AI Engineer" value={form.target_role} onChange={(e) => setForm({ ...form, target_role: e.target.value })} maxLength={200} />
          <SelectField
            label="Target country"
            value={form.target_country}
            onChange={(e) => setForm({ ...form, target_country: e.target.value })}
            options={[{ value: "", label: "Not specific" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]}
          />
        </div>
        <SelectField
          label="Template"
          value={form.template_slug}
          onChange={(e) => setForm({ ...form, template_slug: e.target.value })}
          options={(templates.data ?? []).map((t) => ({
            value: t.slug,
            label: `${t.name} — ${t.ats_level === "strong" ? "ATS-oriented" : t.ats_level === "moderate" ? "Moderate ATS" : "Visual (lower ATS)"}`,
          }))}
          hint="You can switch templates at any time without losing content."
        />
      </form>
    </Modal>
  );
}
