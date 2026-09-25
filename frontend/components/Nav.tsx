"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import {
  Brain,
  LayoutDashboard,
  Network,
  Target,
  Library,
  MessageCircle,
} from "lucide-react";
import ThemeToggle from "./ThemeToggle";

const LINKS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/graph", label: "Knowledge Graph", icon: Network },
  { href: "/probes", label: "Active Probe", icon: Target },
  { href: "/materials", label: "Materials", icon: Library },
  { href: "/chat", label: "Chat", icon: MessageCircle },
];

export default function Nav() {
  const pathname = usePathname();
  return (
    <nav className="sticky top-0 z-20 border-b border-border bg-background/80 backdrop-blur-md">
      <div className="max-w-6xl mx-auto px-4 h-14 flex items-center gap-6">
        <Link href="/dashboard" className="flex items-center gap-2 font-semibold text-foreground shrink-0">
          <span className="flex items-center justify-center w-7 h-7 rounded-md bg-primary text-primary-foreground">
            <Brain size={16} />
          </span>
          PersonaLens
        </Link>
        <div className="flex gap-1 overflow-x-auto">
          {LINKS.map((link) => {
            const Icon = link.icon;
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={clsx(
                  "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm whitespace-nowrap transition-colors",
                  active
                    ? "bg-primary/10 text-primary font-medium"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <Icon size={15} />
                {link.label}
              </Link>
            );
          })}
        </div>
        <div className="ml-auto shrink-0">
          <ThemeToggle />
        </div>
      </div>
    </nav>
  );
}
