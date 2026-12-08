/** The name, then a rising-bars mark (the favicon's shape) in an inverted ink box. Shared by the site and the app. */
export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="wordmark">
      {compact ? <span className="sr-only">RetailEdge</span> : <span className="wordmark__text">RetailEdge</span>}
      <span className="wordmark__glyph" aria-hidden="true">
        <svg viewBox="0 0 16 16" width="14" height="14">
          <rect x="1.5" y="9" width="3.5" height="5.5" rx="0.75" fill="currentColor" opacity="0.6" />
          <rect x="6.25" y="2" width="3.5" height="12.5" rx="0.75" fill="var(--amber)" />
          <rect x="11" y="5.5" width="3.5" height="9" rx="0.75" fill="currentColor" />
        </svg>
      </span>
    </span>
  );
}
