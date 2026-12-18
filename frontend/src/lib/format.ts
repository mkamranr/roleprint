const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2019-01" -> "Jan 2019"; "2019" -> "2019". Mirrors backend document_model.fmt_date. */
export function fmtDate(v: string): string {
  if (!v) return "";
  if (v.length === 7) return `${MONTHS[Number(v.slice(5, 7)) - 1]} ${v.slice(0, 4)}`;
  return v;
}

export function fmtRange(start: string, end: string, current = false): string {
  const s = fmtDate(start);
  const e = current ? "Present" : fmtDate(end);
  if (s && e) return `${s} – ${e}`;
  return s || e;
}

/** Duration like "7 yrs 11 mos" for a YYYY-MM range. */
export function duration(start: string, end: string, current: boolean): string {
  if (start.length < 4) return "";
  const s = new Date(Number(start.slice(0, 4)), start.length === 7 ? Number(start.slice(5, 7)) - 1 : 0);
  const e = current || !end ? new Date() : new Date(Number(end.slice(0, 4)), end.length === 7 ? Number(end.slice(5, 7)) - 1 : 11);
  let months = (e.getFullYear() - s.getFullYear()) * 12 + e.getMonth() - s.getMonth() + 1;
  if (months <= 0) return "";
  const y = Math.floor(months / 12);
  months %= 12;
  return [y ? `${y} yr${y > 1 ? "s" : ""}` : "", months ? `${months} mo${months > 1 ? "s" : ""}` : ""]
    .filter(Boolean)
    .join(" ");
}

export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function timeAgo(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 45) return "just now";
  if (diff < 3600) return `${Math.round(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)} hours ago`;
  const days = Math.round(diff / 86400);
  if (days < 7) return `${days} day${days > 1 ? "s" : ""} ago`;
  const weeks = Math.round(days / 7);
  if (weeks < 5) return `${weeks} week${weeks > 1 ? "s" : ""} ago`;
  return shortDate(iso);
}

export function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}
