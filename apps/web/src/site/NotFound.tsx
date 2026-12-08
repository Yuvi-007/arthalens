import { Link, useLocation } from "react-router-dom";
import { usePageMeta } from "../lib/seo";

export function NotFound() {
  const { pathname } = useLocation();
  usePageMeta({ title: "Page not found", description: "This page doesn't exist on RetailEdge.", path: pathname, noindex: true });

  return (
    <section className="page-hero notfound" aria-labelledby="nf-title">
      <div className="wrap">
        <p className="eyebrow num">404</p>
        <h1 id="nf-title" className="display display--md">
          This page isn't in any filing
        </h1>
        <p className="page-hero__lede">
          We couldn't find <code className="num">{pathname}</code>. It may have moved, or the link may be wrong.
        </p>
        <div className="hero__ctas">
          <Link to="/" className="btn btn--primary btn--lg">
            Go to the home page
          </Link>
          <Link to="/workspace" className="btn btn--ghost btn--lg">
            Open the workspace
          </Link>
        </div>
      </div>
    </section>
  );
}
