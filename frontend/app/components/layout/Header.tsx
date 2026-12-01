"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { label: "Tableau de bord", href: "/"           },
  { label: "Calendrier",      href: "/calendrier" },
  { label: "Marchés",         href: "/marches"    },
  { label: "Nations",         href: "/nations"    },
];

// "/" doit correspondre exactement, sinon l'accueil serait actif sur toutes les pages
function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

export default function Header() {
  const pathname = usePathname();

  return (
    <header className="header">
      <div className="header-inner">
        <Link href="/" className="brand">
          Chrysus
        </Link>
        <nav className="nav">
          {NAV.map(({ label, href }) => (
            <Link
              key={href}
              href={href}
              className={`nav-link${isActive(pathname, href) ? " nav-link--active" : ""}`}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
