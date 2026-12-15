import Link from "next/link";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 text-center">
      <div className="mb-6">
        <BrandLogo />
      </div>
      <div className="max-w-md space-y-4 rounded-xl border border-border bg-card p-8">
        <span className="text-xs font-semibold uppercase tracking-widest text-gold">
          404 · Not Found
        </span>
        <h1 className="text-2xl font-semibold text-primary">
          Page could not be located
        </h1>
        <p className="text-sm text-secondary">
          The requested route does not exist or has been moved.
        </p>
        <div className="pt-2 flex justify-center gap-3">
          <Link href="/">
            <Button variant="outline" size="sm">
              Home
            </Button>
          </Link>
          <Link href="/dashboard">
            <Button size="sm">Dashboard</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
