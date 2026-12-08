/** The mark is the product's one gesture: a citation box drawn around a line of filing text. */
export function Wordmark() {
  return (
    <span className="mkt-wordmark">
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" className="mkt-wordmark__glyph">
        <rect x="4" y="5" width="16" height="1.6" rx="0.8" className="mkt-wordmark__line" />
        <rect x="4" y="11.2" width="12" height="1.6" rx="0.8" className="mkt-wordmark__hit" />
        <rect x="4" y="17.4" width="14" height="1.6" rx="0.8" className="mkt-wordmark__line" />
        <rect x="1.75" y="8.6" width="17" height="6.8" rx="1.6" className="mkt-wordmark__box" />
      </svg>
      <span className="mkt-wordmark__text">ArthaLens</span>
    </span>
  );
}
