/** Shown while a route's code loads: the citation box tracing itself around a line of filing text. */
export function BrandLoader() {
  return (
    <div className="brand-loader" role="status" aria-live="polite">
      <svg viewBox="0 0 64 48" width="64" height="48" aria-hidden="true">
        <rect className="brand-loader__line" x="6" y="10" width="52" height="3" rx="1.5" />
        <rect className="brand-loader__line brand-loader__line--hit" x="6" y="22" width="40" height="3" rx="1.5" />
        <rect className="brand-loader__line" x="6" y="34" width="46" height="3" rx="1.5" />
        <rect className="brand-loader__box" x="2" y="17" width="48" height="13" rx="2.5" pathLength="100" />
      </svg>
      <span className="sr-only">Loading ArthaLens</span>
    </div>
  );
}
