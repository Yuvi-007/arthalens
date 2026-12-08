import { Link, useLocation } from "react-router-dom";
import { usePageMeta } from "../lib/seo";

export function NotFound() {
  const { pathname } = useLocation();
  usePageMeta({ title: "Page not found", description: "This page doesn't exist on ArthaLens.", path: pathname, noindex: true });
  return (
    <section className="mkt-wrap mkt-doc__head">
      <h1 className="mkt-display mkt-display--md">Not disclosed in indexed pages.</h1>
      <p className="mkt-hero__lede">
        There's nothing at <span className="num">{pathname}</span>. The workspace and the homepage are the two places to start.
      </p>
      <div className="mkt-hero__ctas">
        <Link to="/workspace" className="mkt-btn mkt-btn--primary mkt-btn--lg">
          Open the workspace
        </Link>
        <Link to="/" className="mkt-btn mkt-btn--ghost mkt-btn--lg">
          Go to the homepage
        </Link>
      </div>
    </section>
  );
}
