/** Route-loading state: a citation box draws itself around a line of filing text. */
export function BrandLoader() {
  return (
    <div className="brand-loader" role="status" aria-live="polite">
      <svg viewBox="0 0 72 44" width="72" height="44" aria-hidden="true">
        <rect className="brand-loader__line" x="8" y="8" width="56" height="3" rx="1.5" />
        <rect className="brand-loader__line brand-loader__line--hit" x="8" y="20" width="42" height="3" rx="1.5" />
        <rect className="brand-loader__line" x="8" y="32" width="48" height="3" rx="1.5" />
        <rect className="brand-loader__box" x="3" y="15" width="52" height="13" rx="3" pathLength="100" />
      </svg>
      <span className="sr-only">Loading RetailEdge</span>
    </div>
  );
}
