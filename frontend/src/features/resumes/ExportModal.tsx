import { AlertTriangle, CheckCircle2, Download, XCircle } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, Modal } from "@/components/ui";
import type { ExportResult } from "@/lib/types";

const ICON = {
  pass: <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-label="Passed" />,
  warn: <AlertTriangle className="h-4 w-4 text-amber-600" aria-label="Warning" />,
  fail: <XCircle className="h-4 w-4 text-red-600" aria-label="Failed" />,
};

export function ExportModal({ result, onClose, atsNote }: { result: ExportResult | null; onClose: () => void; atsNote?: string }) {
  const [showText, setShowText] = useState(false);
  if (!result) return null;
  const v = result.validation;
  return (
    <Modal
      open
      onClose={onClose}
      title={`Your ${result.format.toUpperCase()} is ready`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Close</Button>
          <a href={result.download_url} download={result.filename}>
            <Button icon={<Download className="h-4 w-4" />}>Download {result.format.toUpperCase()}</Button>
          </a>
        </>
      }
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3 text-sm">
          <span className="truncate font-medium">{result.filename}</span>
          <span className="shrink-0 text-muted">
            {(result.size_bytes / 1024).toFixed(0)} KB{v.page_count ? ` · ${v.page_count} page${v.page_count > 1 ? "s" : ""}` : ""} · version {v.version_no}
          </span>
        </div>
        {v.passed ? (
          <Alert tone="green">Text extraction check passed. The exported file was re-opened and its text verified.</Alert>
        ) : (
          <Alert tone="amber">Potential parsing risk detected. Review the checks below before sending this file.</Alert>
        )}
        <ul className="space-y-1.5">
          {v.checks.map((c) => (
            <li key={c.key} className="flex items-start gap-2 text-sm">
              <span className="mt-0.5">{ICON[c.status]}</span>
              <span>
                {c.label}
                {c.detail && <span className="text-muted"> — {c.detail}</span>}
              </span>
            </li>
          ))}
        </ul>
        {atsNote && <p className="text-xs text-muted"><Badge>Template</Badge> {atsNote}</p>}
        <button className="text-sm font-medium text-brand-700 hover:underline" onClick={() => setShowText((s) => !s)} aria-expanded={showText}>
          {showText ? "Hide" : "Show"} extracted plain text
        </button>
        {showText && (
          <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-line bg-slate-50 p-3 text-xs leading-relaxed">{v.text_preview}</pre>
        )}
        <p className="text-xs text-muted">
          This is a diagnostic of machine readability, not a guarantee of how any specific applicant tracking system will rank your resume. Follow employer instructions on file format.
        </p>
      </div>
    </Modal>
  );
}
