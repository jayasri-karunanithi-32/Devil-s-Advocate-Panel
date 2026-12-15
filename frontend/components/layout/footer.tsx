import Link from "next/link";
import { BrandLogo } from "@/components/layout/brand-logo";
import { SITE_CONFIG } from "@/config/site";

export function Footer() {
  return (
    <footer className="border-t border-border bg-surface">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-8 md:grid-cols-4">
          <div className="md:col-span-2 space-y-3">
            <BrandLogo showTagline />
            <p className="max-w-md text-sm text-secondary leading-relaxed">
              {SITE_CONFIG.description}
            </p>
            <p className="text-xs font-medium uppercase tracking-widest text-gold">
              {SITE_CONFIG.tagline}
            </p>
          </div>

          <div className="space-y-3">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted">
              Platform
            </h4>
            <ul className="space-y-2 text-sm text-secondary">
              <li>
                <Link href="/dashboard" className="hover:text-primary transition-colors">
                  Founder Dashboard
                </Link>
              </li>
              <li>
                <Link href="/pitch/new" className="hover:text-primary transition-colors">
                  Submit a Pitch
                </Link>
              </li>
              <li>
                <Link
                  href="/pitch/demo_aether_grid"
                  className="hover:text-primary transition-colors"
                >
                  Sample Panel Room
                </Link>
              </li>
              <li>
                <Link
                  href="/evaluation/demo_aether_grid"
                  className="hover:text-primary transition-colors"
                >
                  Sample Evaluation
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted">
              Access
            </h4>
            <ul className="space-y-2 text-sm text-secondary">
              <li>
                <Link href="/login" className="hover:text-primary transition-colors">
                  Sign In
                </Link>
              </li>
              <li>
                <Link href="/signup" className="hover:text-primary transition-colors">
                  Create Account
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-border pt-6 text-xs text-muted sm:flex-row sm:items-center">
          <p>© 2026 DEVIL – Devil&apos;s Advocate Panel.</p>
          <p>Built for founders preparing for institutional due diligence.</p>
        </div>
      </div>
    </footer>
  );
}
