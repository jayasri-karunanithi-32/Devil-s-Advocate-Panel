import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  href?: string;
  showTagline?: boolean;
  className?: string;
}

export function BrandLogo({
  href = "/",
  showTagline = false,
  className,
}: BrandLogoProps) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gold/50 rounded-md",
        className
      )}
    >
      <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-gold/35 bg-card text-gold transition-colors group-hover:border-gold/60">
        <ShieldAlert className="h-5 w-5" />
      </div>
      <div className="flex flex-col">
        <span className="text-base font-semibold tracking-wider text-primary">
          DEVIL
        </span>
        {showTagline && (
          <span className="text-[10px] font-medium uppercase tracking-widest text-muted">
            Devil&apos;s Advocate Panel
          </span>
        )}
      </div>
    </Link>
  );
}
