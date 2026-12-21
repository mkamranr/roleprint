import { CheckCircle2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Alert, Button, InputField } from "@/components/ui";
import { AuthLayout } from "@/layouts/AuthLayout";
import { ApiError, api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Me } from "@/lib/types";

function useFormErrors() {
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const capture = (e: unknown) => {
    setFields(e instanceof ApiError ? e.fieldErrors() : {});
    setError(errorMessage(e));
  };
  const reset = () => {
    setError("");
    setFields({});
  };
  return { error, fields, capture, reset };
}

export function LoginPage() {
  const { setMe } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const f = useFormErrors();
  const justReset = (location.state as { reset?: boolean } | null)?.reset;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    f.reset();
    setBusy(true);
    try {
      const me = await api.post<Me>("/auth/login", { email, password });
      setMe(me);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(me.user.onboarded ? from || "/app" : "/onboarding", { replace: true });
    } catch (err) {
      f.capture(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to continue building your next opportunity."
      footer={<>New to Roleprint? <Link className="font-medium text-brand-700 hover:underline" to="/register">Create an account</Link></>}
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {justReset && !f.error && <Alert tone="green">Password updated. Sign in with your new password.</Alert>}
        {f.error && <Alert>{f.error}</Alert>}
        <InputField label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} error={f.fields.email} />
        <InputField label="Password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} error={f.fields.password} />
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-sm font-medium text-brand-700 hover:underline">Forgot password?</Link>
        </div>
        <Button type="submit" className="w-full" loading={busy}>Sign in</Button>
      </form>
    </AuthLayout>
  );
}

export function RegisterPage() {
  const { setMe } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const f = useFormErrors();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    f.reset();
    setBusy(true);
    try {
      const me = await api.post<Me>("/auth/register", form);
      setMe(me);
      navigate("/onboarding", { replace: true });
    } catch (err) {
      f.capture(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Create your Roleprint account"
      subtitle="Free to start. No AI required — your data stays yours."
      footer={<>Already have an account? <Link className="font-medium text-brand-700 hover:underline" to="/login">Sign in</Link></>}
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {f.error && <Alert>{f.error}</Alert>}
        <InputField label="Full name" autoComplete="name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} error={f.fields.full_name} />
        <InputField label="Email" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} error={f.fields.email} />
        <InputField
          label="Password"
          type="password"
          autoComplete="new-password"
          required
          minLength={10}
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
          error={f.fields.password}
          hint="At least 10 characters, mixing letters with numbers or symbols."
        />
        <Button type="submit" className="w-full" loading={busy}>Create account</Button>
        <p className="text-center text-xs text-muted">
          By creating an account you agree to the <Link className="underline hover:text-ink" to="/terms">Terms</Link> and <Link className="underline hover:text-ink" to="/privacy">Privacy Policy</Link>. We never use your resume content to train AI models.
        </p>
      </form>
    </AuthLayout>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const f = useFormErrors();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    f.reset();
    setBusy(true);
    try {
      await api.post("/auth/forgot-password", { email });
      setSent(true);
    } catch (err) {
      f.capture(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your account email and we'll send you a secure reset link."
      footer={<Link className="font-medium text-brand-700 hover:underline" to="/login">Back to sign in</Link>}
    >
      {sent ? (
        <Alert tone="green">If an account exists for {email}, a reset link is on its way. It expires in 30 minutes.</Alert>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          {f.error && <Alert>{f.error}</Alert>}
          <InputField label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} error={f.fields.email} />
          <Button type="submit" className="w-full" loading={busy}>Send reset link</Button>
        </form>
      )}
    </AuthLayout>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const f = useFormErrors();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    f.reset();
    setBusy(true);
    try {
      await api.post("/auth/reset-password", { token, password });
      navigate("/login", { replace: true, state: { reset: true } });
    } catch (err) {
      f.capture(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout title="Choose a new password" subtitle="For your security, this signs you out on every device.">
      {!token ? (
        <Alert>This reset link is missing its token. Request a new one.</Alert>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          {f.error && <Alert>{f.error}</Alert>}
          <InputField label="New password" type="password" autoComplete="new-password" minLength={10} required value={password} onChange={(e) => setPassword(e.target.value)} error={f.fields.password} hint="At least 10 characters." />
          <Button type="submit" className="w-full" loading={busy}>Update password</Button>
        </form>
      )}
    </AuthLayout>
  );
}

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const { refresh } = useAuth();
  const [state, setState] = useState<"pending" | "ok" | "error">("pending");
  const [message, setMessage] = useState("");
  const ran = useRef(false);

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    if (!token) {
      setState("error");
      setMessage("This verification link is incomplete.");
      return;
    }
    api
      .post("/auth/verify-email", { token })
      .then(() => {
        setState("ok");
        refresh();
      })
      .catch((e) => {
        setState("error");
        setMessage(errorMessage(e));
      });
  }, [token, refresh]);

  return (
    <AuthLayout title="Email verification">
      {state === "pending" && <p className="text-sm text-muted">Verifying…</p>}
      {state === "ok" && (
        <div className="space-y-4">
          <Alert tone="green">
            <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4" /> Your email address is verified.</span>
          </Alert>
          <Link to="/app"><Button className="w-full">Continue to Roleprint</Button></Link>
        </div>
      )}
      {state === "error" && <Alert>{message}</Alert>}
    </AuthLayout>
  );
}
