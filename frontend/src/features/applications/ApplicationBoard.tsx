import { useMutation, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ArrowRightLeft } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { Alert, Badge, Button, InputField, Modal } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import { APPLICATION_STATUS, countryFlag } from "@/lib/reference";
import type { Application } from "@/lib/types";

const KEY = ["applications"];

/** Today as YYYY-MM-DD in the user's own time zone. */
function today(): string {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

type Move = { app: Application; status: string; appliedOn?: string; viaMenu?: boolean };
type Asking = { app: Application; resolve: (date: string | null) => void };

/** Asks for the date applied when a card without one moves into Applied (today is filled in). */
function AppliedDateModal({ asking, onDone }: { asking: Asking; onDone: (date: string | null) => void }) {
  const [date, setDate] = useState(today);
  const cancel = useCallback(() => onDone(null), [onDone]);
  return (
    <Modal open onClose={cancel} title="When did you apply?"
      footer={<>
        <Button variant="ghost" onClick={cancel}>Cancel</Button>
        <Button variant="secondary" onClick={() => onDone(today())}>Use today</Button>
        <Button type="submit" form="applied-date-form">Save date</Button>
      </>}>
      <form id="applied-date-form" onSubmit={(e) => { e.preventDefault(); onDone(date || today()); }}>
        <p className="mb-3 text-sm text-muted">{asking.app.role} — {asking.app.company}</p>
        <InputField label="Date applied" type="date" value={date} max={today()} className="max-w-[220px]"
          onChange={(e) => setDate(e.target.value)} />
      </form>
    </Modal>
  );
}

/** The tracker board: one column per stage. Cards move by drag and drop or with their "Move to" menu
 * (keyboard, screen readers and touch screens). Only the status — and, for Applied, the date — changes. */
export function ApplicationBoard({ apps }: { apps: Application[] }) {
  const qc = useQueryClient();
  const [error, setError] = useState("");
  const [announce, setAnnounce] = useState("");
  const [pending, setPending] = useState<Set<string>>(() => new Set());
  const [menuFor, setMenuFor] = useState<string | null>(null);
  const [asking, setAsking] = useState<Asking | null>(null);
  const [dragging, setDragging] = useState<string | null>(null);
  const [over, setOver] = useState<string | null>(null);
  const justDragged = useRef(false);
  const focusAfter = useRef<string | null>(null);

  const setBusy = (id: string, busy: boolean) =>
    setPending((cur) => { const next = new Set(cur); if (busy) next.add(id); else next.delete(id); return next; });

  const mutation = useMutation({
    // The existing update path: it records the status history and leaves every other field alone.
    mutationFn: ({ app, status, appliedOn }: Move) =>
      api.patch<Application>(`/applications/${app.id}`, appliedOn ? { status, applied_on: appliedOn } : { status }),
    onMutate: async ({ app, status, appliedOn, viaMenu }: Move) => {
      setError("");
      setBusy(app.id, true);
      await qc.cancelQueries({ queryKey: KEY });
      const list = qc.getQueryData<Application[]>(KEY) ?? [];
      const index = list.findIndex((a) => a.id === app.id);
      const before = list[index] ?? app;
      // Optimistic: the card goes to the top of its new column straight away.
      qc.setQueryData<Application[]>(KEY, (cur = []) => [
        { ...before, status, applied_on: appliedOn || before.applied_on, updated_at: new Date().toISOString() },
        ...cur.filter((a) => a.id !== app.id),
      ]);
      if (viaMenu) focusAfter.current = app.id;
      return { before, index };
    },
    onError: (e, { app, status, viaMenu }, ctx) => {
      if (ctx) {
        qc.setQueryData<Application[]>(KEY, (cur = []) => {
          const rest = cur.filter((a) => a.id !== ctx.before.id);
          rest.splice(Math.max(0, Math.min(ctx.index, rest.length)), 0, ctx.before);
          return rest;
        });
        if (viaMenu) focusAfter.current = app.id;
      }
      const label = APPLICATION_STATUS[status]?.label ?? status;
      setError(`Couldn't move “${app.role}” to ${label}. ${errorMessage(e)} Please try again.`);
      setAnnounce("");
    },
    onSuccess: (saved, { app, status }) => {
      qc.setQueryData<Application[]>(KEY, (cur = []) => cur.map((a) => (a.id === saved.id ? { ...a, ...saved } : a)));
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["application-pack", app.id] });
      setAnnounce(`Moved ${app.role} at ${app.company} to ${APPLICATION_STATUS[status]?.label ?? status}.`);
    },
    onSettled: (_d, _e, { app }) => setBusy(app.id, false),
  });

  const askingRef = useRef<Asking | null>(null);
  const askDate = (app: Application) => new Promise<string | null>((resolve) => {
    askingRef.current = { app, resolve };
    setAsking(askingRef.current);
  });

  const move = async (app: Application, status: string, viaMenu = false) => {
    setMenuFor(null);
    if (viaMenu) focusAfter.current = app.id; // back to the card's "Move to" button, wherever it ends up
    if (app.status === status || pending.has(app.id)) return;
    let appliedOn: string | undefined;
    if (status === "applied" && !app.applied_on) {
      const date = await askDate(app);
      if (date === null) return; // cancelled: the card stays where it was
      appliedOn = date;
    }
    mutation.mutate({ app, status, appliedOn, viaMenu });
  };

  // A card moved from its menu is re-rendered in another column; keep keyboard focus on it.
  // (Not cleared on re-render: the id is looked up when the timer fires, so it finds the card's current place.)
  useEffect(() => {
    const id = focusAfter.current;
    if (!id || asking) return;
    focusAfter.current = null;
    setTimeout(() => document.getElementById(`move-${id}`)?.focus(), 0);
  });

  const closeAsking = useCallback((date: string | null) => {
    askingRef.current?.resolve(date);
    askingRef.current = null;
    setAsking(null);
  }, []);

  const onDrop = (e: DragEvent, status: string) => {
    e.preventDefault();
    setOver(null);
    const app = apps.find((a) => a.id === (dragging ?? e.dataTransfer.getData("text/plain")));
    if (app) void move(app, status);
  };

  const stages = Object.entries(APPLICATION_STATUS);
  return (
    <div>
      <p className="mb-2 text-sm text-muted">Drag a card to another column to change its stage, or use “Move to” on the card.</p>
      {error && <div className="mb-3"><Alert>{error}</Alert></div>}
      <p className="sr-only" aria-live="polite">{announce}</p>
      <h2 className="sr-only">Applications by stage</h2>
      <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-3 sm:mx-0 sm:px-0">
        {stages.map(([status, s]) => {
          const cards = apps.filter((a) => a.status === status);
          return (
            <section key={status} aria-label={s.label}
              className={clsx(
                "flex w-64 shrink-0 snap-start flex-col rounded-[var(--radius-card)] border border-line bg-slate-50/70 p-2 transition-colors motion-reduce:transition-none",
                over === status && "border-dashed border-brand-500 bg-brand-50",
              )}
              onDragOver={(e) => { if (!dragging) return; e.preventDefault(); e.dataTransfer.dropEffect = "move"; if (over !== status) setOver(status); }}
              onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver((o) => (o === status ? null : o)); }}
              onDrop={(e) => onDrop(e, status)}>
              <h3 className="mb-2 flex items-center justify-between px-1 text-sm font-semibold">
                {s.label} <Badge tone={s.tone}>{cards.length}</Badge>
              </h3>
              <div className="flex min-h-20 flex-1 flex-col gap-2">
                {cards.map((a) => (
                  <div key={a.id} draggable
                    className={clsx(
                      "cursor-grab rounded-lg border border-line bg-white p-3 text-sm shadow-[var(--shadow-card)] hover:border-brand-200",
                      dragging === a.id && "cursor-grabbing opacity-50",
                      pending.has(a.id) && "opacity-70",
                    )}
                    aria-busy={pending.has(a.id) || undefined}
                    onDragStart={(e) => { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", a.id); setDragging(a.id); setMenuFor(null); }}
                    onDragEnd={() => {
                      setDragging(null); setOver(null);
                      justDragged.current = true;
                      setTimeout(() => { justDragged.current = false; }, 50);
                    }}>
                    <Link to={`/app/applications/${a.id}`} draggable={false} className="group block"
                      onClick={(e) => { if (justDragged.current) e.preventDefault(); }}>
                      <strong className="block font-semibold group-hover:text-brand-700">{a.role}</strong>
                      <span className="mt-0.5 block text-muted">
                        {a.company}{a.country_code && <span aria-hidden> · {countryFlag(a.country_code)}</span>}
                      </span>
                      {a.applied_on && <span className="mt-0.5 block text-xs text-muted">Applied {shortDate(a.applied_on)}</span>}
                    </Link>
                    <button id={`move-${a.id}`} type="button" aria-expanded={menuFor === a.id} aria-controls={`move-menu-${a.id}`}
                      className="mt-2 inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-xs font-medium text-muted hover:bg-slate-100 hover:text-ink"
                      disabled={pending.has(a.id)}
                      onClick={() => setMenuFor((cur) => (cur === a.id ? null : a.id))}>
                      <ArrowRightLeft className="h-3.5 w-3.5" aria-hidden /> Move to…
                      <span className="sr-only"> ({a.role} at {a.company}, now {s.label})</span>
                    </button>
                    {menuFor === a.id && (
                      <ul id={`move-menu-${a.id}`} aria-label={`Move ${a.role} to`} className="mt-1 grid grid-cols-2 gap-1"
                        onKeyDown={(e) => { if (e.key === "Escape") { setMenuFor(null); document.getElementById(`move-${a.id}`)?.focus(); } }}>
                        {stages.filter(([k]) => k !== status).map(([k, t], i) => (
                          <li key={k}>
                            <button type="button" autoFocus={i === 0}
                              className="w-full truncate rounded-md border border-line px-2 py-1 text-left text-xs hover:border-brand-200 hover:bg-brand-50"
                              onClick={() => void move(a, k, true)}>
                              {t.label}
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
                {!cards.length && <p className="px-1 text-xs text-muted">None</p>}
              </div>
            </section>
          );
        })}
      </div>
      {asking && <AppliedDateModal asking={asking} onDone={closeAsking} />}
    </div>
  );
}
