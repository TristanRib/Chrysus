import type { CSSProperties, ReactNode } from "react";

/** Titre de page + sous-titre, avec un emplacement optionnel à droite (boutons, onglets…). */
export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: ReactNode; children?: ReactNode }) {
  return (
    <div className="page-header">
      <div>
        <h1 className="page-header__title">{title}</h1>
        {subtitle && <p className="page-header__subtitle">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}

/** Texte secondaire grisé (liste vide, information). */
export function MutedText({ children }: { children: ReactNode }) {
  return <p className="muted-text">{children}</p>;
}

export function ErrorText({ children = "Impossible de charger les données. L’API est-elle démarrée ?" }: { children?: ReactNode }) {
  return <MutedText>{children}</MutedText>;
}

/** Barre grise de chargement. */
export function SkeletonBar({ width = "100%", height = 11, style }: { width?: number | string; height?: number; style?: CSSProperties }) {
  return <div className="skeleton-bar" style={{ width, height, ...style }} />;
}

/** Plusieurs lignes de texte en cours de chargement (largeurs en %). */
export function SkeletonLines({ widths = [60, 85, 45] }: { widths?: number[] }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {widths.map((w, i) => <SkeletonBar key={i} width={`${w}%`} />)}
    </div>
  );
}
