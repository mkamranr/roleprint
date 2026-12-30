import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const UPDATED = "21 December 2026";

/** Footer shared by the landing page and the public information pages. */
export function PublicFooter() {
  return (
    <footer className="border-t border-line py-8">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-sm text-muted">
        <Logo />
        <nav aria-label="Legal and help" className="flex flex-wrap gap-4">
          <Link to="/help" className="hover:text-ink hover:underline">Help</Link>
          <Link to="/privacy" className="hover:text-ink hover:underline">Privacy</Link>
          <Link to="/terms" className="hover:text-ink hover:underline">Terms</Link>
        </nav>
        <p>© {new Date().getFullYear()} Roleprint. Your career, your data.</p>
      </div>
    </footer>
  );
}

function InfoLayout({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  const { me } = useAuth();
  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Link to="/" aria-label="Roleprint home"><Logo /></Link>
          <Link to={me ? "/app" : "/login"} className="text-sm font-medium text-brand-700 hover:underline">
            {me ? "Back to the app" : "Sign in"}
          </Link>
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10">
        <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-muted">Last updated {UPDATED}</p>
        <p className="mt-4 text-slate-700">{intro}</p>
        <div className="mt-8 space-y-8">{children}</div>
      </main>
      <PublicFooter />
    </div>
  );
}

function Section({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-h` : undefined} className="scroll-mt-20">
      <h2 id={id ? `${id}-h` : undefined} className="text-xl font-semibold">{title}</h2>
      <div className="mt-3 space-y-3 leading-relaxed text-slate-700 [&_a]:text-brand-700 [&_a]:underline [&_li]:ml-5 [&_li]:list-disc [&_ul]:space-y-1.5">{children}</div>
    </section>
  );
}

export function PrivacyPage() {
  return (
    <InfoLayout title="Privacy Policy"
      intro="Roleprint exists to help you present your own career accurately. This policy explains what this installation stores, why, and the controls you have. If your organisation runs Roleprint for you, it is the data controller and may add its own terms.">
      <Section title="What we store">
        <ul>
          <li><strong>Account details</strong>: your email address, name, a salted password hash (never the password itself) and your settings.</li>
          <li><strong>Career content you enter</strong>: your Career DNA profile, resumes and their version history, applications, job descriptions you paste, cover letters and job-match analyses.</li>
          <li><strong>Files</strong>: resumes you upload for import, and the PDF and DOCX files you export. These are kept in private storage and served only to you.</li>
          <li><strong>Security records</strong>: active sessions and an audit log of security-relevant actions (for example sign-in, export or account deletion). Audit entries record the action and time, not your document content.</li>
        </ul>
      </Section>
      <Section title="Cookies">
        <p>We use two strictly necessary cookies: a session cookie that keeps you signed in (it expires after 14 days at most, or when you sign out) and a CSRF token that protects your account from forged requests. There are no advertising, tracking or third-party cookies.</p>
      </Section>
      <Section id="analytics" title="Product analytics">
        <p>To understand which features are used, the server keeps <strong>anonymous daily counters</strong> such as “resumes exported today: 12”. The counters contain no user ID, IP address, device fingerprint or content, so they cannot be linked to you. The operator can switch them off entirely. There are no third-party analytics scripts.</p>
      </Section>
      <Section id="ai" title="Optional AI features">
        <p>AI is off by default and every core feature works without it. If the operator enables AI and you turn it on in Settings:</p>
        <ul>
          <li>Nothing is sent until you consent to the specific provider. You can preview exactly what will be sent before each request.</li>
          <li>By default your name, email, phone number and location are replaced with placeholders before sending, then restored in the reply.</li>
          <li>Only the content needed for the task is sent to the provider you chose. That might be a model hosted by your organisation or a third-party API such as OpenRouter. Its own privacy terms apply to that request.</li>
          <li>Suggestions never change your documents until you approve them, and each approval is saved as a new version you can roll back.</li>
          <li>Roleprint never uses your content to train models. We record usage counts (action, model and token counts) for quotas, not the prompts or replies.</li>
          <li>You can withdraw consent at any time in Settings.</li>
        </ul>
      </Section>
      <Section title="Why we process it">
        <p>We process your data to provide the service you asked for (contract), to keep it secure (legitimate interest), and, for optional AI, on the basis of your consent. We do not sell your data or use it for advertising.</p>
      </Section>
      <Section title="Your rights and controls">
        <ul>
          <li><strong>Access and portability</strong>: download your full account or your Career DNA as JSON from Settings at any time.</li>
          <li><strong>Correction</strong>: edit anything in your profile and documents directly.</li>
          <li><strong>Deletion</strong>: delete individual items, or permanently delete your account from Settings. This removes your content, uploaded and exported files, and sessions immediately. Encrypted backups are overwritten on the operator's backup rotation.</li>
          <li><strong>Withdraw consent</strong>: turn off AI or withdraw provider consent in Settings.</li>
        </ul>
      </Section>
      <Section title="Security">
        <p>Passwords are hashed, AI provider keys are encrypted at rest, and sessions are HTTP-only cookies with CSRF protection. Uploads are size-limited and validated before parsing, and each account can only reach its own data, which our automated tests check on every route.</p>
      </Section>
      <Section title="Contact">
        <p>For privacy questions or requests, contact the operator of this Roleprint installation.</p>
      </Section>
    </InfoLayout>
  );
}

export function TermsPage() {
  return (
    <InfoLayout title="Terms of Use"
      intro="These terms govern your use of this Roleprint installation. By creating an account you agree to them.">
      <Section title="Your account">
        <ul>
          <li>Keep your password secure. You are responsible for activity under your account.</li>
          <li>You must provide a valid email address and be legally able to accept these terms.</li>
        </ul>
      </Section>
      <Section title="Your content">
        <p>You own everything you put into Roleprint. You grant the operator only the rights needed to store, process and display it for you, including sending it to an AI provider when you explicitly request an AI suggestion. You can export or delete it at any time.</p>
      </Section>
      <Section title="Accuracy of what you submit">
        <p>Roleprint is built to help you describe real experience. You are responsible for making sure your resumes and cover letters are truthful. Do not use the service to fabricate qualifications, employment or credentials. AI suggestions are drafts. Review them before applying, especially anything the app flags as unconfirmed.</p>
      </Section>
      <Section title="No guarantees about hiring outcomes">
        <p>Coverage indicators, quality checks and country guidance are advisory. Applicant tracking systems differ by vendor and employer configuration, so we can't guarantee that any document will be parsed, shortlisted or result in an interview. Country conventions are general guidance. Employer instructions always take precedence.</p>
      </Section>
      <Section title="Acceptable use">
        <ul>
          <li>Don't attempt to access other users' data, probe or disrupt the service, or bypass rate limits and quotas.</li>
          <li>Don't upload malware, or content you have no right to use.</li>
          <li>Automated scraping and resale of the service are not permitted.</li>
        </ul>
      </Section>
      <Section title="Availability and changes">
        <p>We aim for reliable service but can't promise it will be uninterrupted. Features may change. We'll update this page and its date when these terms change in a meaningful way.</p>
      </Section>
      <Section title="Ending your use">
        <p>You can delete your account at any time from Settings. The operator may suspend accounts that break these terms.</p>
      </Section>
      <Section title="Liability">
        <p>The service is provided “as is”. To the extent permitted by law, the operator isn't liable for indirect or consequential losses arising from its use. Nothing in these terms limits rights you have under applicable consumer law.</p>
      </Section>
    </InfoLayout>
  );
}

const HELP: { id: string; title: string; body: ReactNode }[] = [
  { id: "start", title: "Getting started", body: <>
    <p>Roleprint keeps one <strong>Career DNA</strong> profile (your experience, achievements, skills and evidence) and builds every resume from it. Start in <Link to="/app/profile">Career Profile</Link> or <Link to="/app/import">import an existing resume</Link>.</p>
    <p>Imported content is never saved automatically. You review each field, and low-confidence items start unticked.</p>
  </> },
  { id: "resumes", title: "Resumes, versions and templates", body: <>
    <p>Create as many resumes as you like from <Link to="/app/resumes">Resumes</Link>. Editing a resume never changes your Career DNA.</p>
    <p>Changes save automatically, and save points appear under <em>History</em> in the editor, where you can compare and restore any version. You can switch templates at any time without losing content.</p>
  </> },
  { id: "export", title: "Exporting PDF and DOCX", body: <>
    <p>Exports are real text, not images. After each export, Roleprint reads the file back and reports whether the text and section order came through. If a check warns you, the Quality tab explains why.</p>
    <p>The Word file uses the same fonts, colours and headings as the PDF (Arial or Times New Roman, which every word processor has). Two-column templates are laid out in one column in Word, so the file stays easy to edit. Long entries can continue on the next page between bullet points; short ones are kept together.</p>
  </> },
  { id: "job-match", title: "Job Match and tailoring", body: <>
    <p>Paste a job description in <Link to="/app/job-match">Job Match</Link>. Each requirement is marked Supported, Partial or Gap, with the evidence from your profile. The coverage indicator is a content comparison, not an ATS score, and the formula is shown with it.</p>
    <p>Tailoring creates a new resume using only the suggestions you accept. Gaps are never filled with claims you haven't made.</p>
  </> },
  { id: "country", title: "Country conventions", body: <>
    <p>The Country tab in the editor shows conventions for the target country: page size, spelling, length, photos and personal details, each with its source and review date. Employer instructions always take precedence.</p>
  </> },
  { id: "ai", title: "Optional AI assistance", body: <>
    <p>If your administrator has enabled AI, turn it on in <Link to="/app/settings#ai">Settings → AI assistance</Link>, choose a provider and give consent. You can also add your own provider. That can be a local model (Ollama, LM Studio or any OpenAI-compatible server) or an API such as OpenRouter (base URL <code>https://openrouter.ai/api/v1</code>, model id as shown there, e.g. <code>vendor/model-name</code>). Until AI is ready, the AI tab tells you exactly what is missing.</p>
    <p><strong>Reasoning / thinking</strong> controls how much reasoning models (Claude, OpenAI o-series and GPT-5, DeepSeek-R1, Qwen…) think before answering. <em>Automatic</em> asks for a low level where the provider supports it. Choose <em>Off</em> if requests time out; higher levels can give better suggestions but are slower and cost more. Plain models ignore it.</p>
    <p><em>Test</em> next to a provider sends a tiny request and shows the model, response time, a short reply, whether the model used reasoning, token usage, and any settings Roleprint had to adjust for that model.</p>
    <p>Use <em>What will be sent?</em> to preview a request. Suggestions that add numbers, tools or claims not found in your profile are flagged and start unticked. Nothing changes until you approve it.</p>
  </> },
  { id: "data", title: "Your data", body: <>
    <p>Download everything as JSON, or permanently delete your account, from <Link to="/app/settings">Settings</Link>. See the <Link to="/privacy">Privacy Policy</Link> for details.</p>
  </> },
  { id: "troubleshooting", title: "Troubleshooting", body: <>
    <ul>
      <li><strong>“This resume was changed in another tab or device”</strong>: reload to get the latest version, then reapply your change.</li>
      <li><strong>Scanned PDF can't be imported</strong>: the file contains images of text. Upload the original DOCX, or a PDF saved from a word processor.</li>
      <li><strong>AI request failed or timed out</strong>: local models can be slow on first load, so try again. A reasoning model may think for longer than the timeout: set <em>Reasoning / thinking</em> to Off or Low, choose a faster model, or raise the timeout (up to 300 seconds). Use <em>Test</em> next to the provider in Settings to see the exact error.</li>
      <li><strong>Too many requests</strong>: rate limits protect the service. Wait a minute and retry.</li>
    </ul>
  </> },
];

export function HelpPage() {
  return (
    <InfoLayout title="Help" intro="How Roleprint works, and answers to common questions.">
      <nav aria-label="Help topics" className="rounded-xl border border-line bg-white p-4">
        <p className="text-sm font-medium">On this page</p>
        <ul className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
          {HELP.map((h) => <li key={h.id}><a href={`#${h.id}`} className="text-brand-700 hover:underline">{h.title}</a></li>)}
        </ul>
      </nav>
      {HELP.map((h) => <Section key={h.id} id={h.id} title={h.title}>{h.body}</Section>)}
    </InfoLayout>
  );
}
