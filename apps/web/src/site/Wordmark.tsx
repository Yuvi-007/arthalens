/** अर्थ ("artha": meaning, wealth) inside a citation box, then the name. Shared by the site and the app. */
export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="wordmark">
      <span className="wordmark__glyph" aria-hidden="true" lang="hi">
        अर्थ
      </span>
      {compact ? <span className="sr-only">ArthaLens</span> : <span className="wordmark__text">ArthaLens</span>}
    </span>
  );
}
