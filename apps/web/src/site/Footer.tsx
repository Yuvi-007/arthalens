import { ArrowUp } from "lucide-react";
import { Link } from "react-router-dom";
import { EVAL_DATE, NAV } from "./content";
import { useScrollTo } from "./scroll";
import { Wordmark } from "./Wordmark";

export function Footer() {
  const scrollTo = useScrollTo();
  return (
    <footer className="footer">
      <div className="wrap footer__top">
        <div className="footer__brand">
          <Wordmark />
          <p>Answers from Indian company filings, with the proof one click away.</p>
          <Link to="/workspace" className="btn btn--primary">
            Open workspace
          </Link>
        </div>
        {NAV.map((group) => (
          <nav key={group.id} aria-label={group.label} className="footer__col">
            <h2>{group.label}</h2>
            <ul>
              {group.items.map((item) => (
                <li key={item.to}>
                  <Link to={item.to}>{item.label}</Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="wrap footer__bottom">
        <p className="footer__legal">
          RetailEdge reports what public NSE and BSE filings say. It is not investment advice and never recommends buying, selling
          or holding a security. Test results from {EVAL_DATE}.
        </p>
        <div className="footer__meta">
          <span className="num">© 2026 RetailEdge</span>
          <button type="button" className="footer__top-btn" onClick={() => scrollTo(0)}>
            <ArrowUp size={14} aria-hidden="true" /> Back to top
          </button>
        </div>
      </div>
    </footer>
  );
}
