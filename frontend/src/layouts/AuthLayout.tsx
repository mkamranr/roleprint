import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/ui";

export function AuthLayout({ title, subtitle, children, footer }: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="flex min-h-screen">
      <div className="flex flex-1 flex-col justify-center px-6 py-12 sm:px-12">
        <div className="mx-auto w-full max-w-sm">
          <Link to="/" aria-label="Roleprint home">
            <Logo />
          </Link>
          <h1 className="mt-10 text-2xl font-bold tracking-tight">{title}</h1>
          {subtitle && <p className="mt-2 text-sm text-muted">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 text-center text-sm text-muted">{footer}</div>}
        </div>
      </div>
      <div className="relative hidden flex-1 overflow-hidden bg-[#050b1f] lg:block">
        <img src="/logo-full.png" alt="" className="absolute inset-0 h-full w-full object-cover opacity-90" />
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#050b1f] to-transparent p-12">
          <p className="max-w-md text-2xl font-semibold leading-snug text-white">
            One career profile. Every application, tailored honestly.
          </p>
          <p className="mt-3 max-w-md text-sm text-slate-300">
            Build your Career DNA once, then create role- and country-specific resumes without rewriting your history.
          </p>
        </div>
      </div>
    </div>
  );
}
