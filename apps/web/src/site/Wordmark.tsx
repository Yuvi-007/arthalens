/** The name, then अर्थ ("artha": meaning, wealth) in an inverted ink box. Shared by the site and the app. */
export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="wordmark">
      {compact ? <span className="sr-only">ArthaLens</span> : <span className="wordmark__text">ArthaLens</span>}
      <span className="wordmark__glyph" aria-hidden="true" lang="hi">
        अर्थ
      </span>
    </span>
  );
}
