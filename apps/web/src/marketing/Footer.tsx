import { Link } from "react-router-dom";
import { Wordmark } from "./Wordmark";

export function Footer() {
  return (
    <footer className="mkt-footer">
      <div className="mkt-wrap mkt-footer__grid">
        <div className="mkt-footer__brand">
          <Wordmark />
          <p>Answers from Indian company filings, each one cited to the page it came from.</p>
        </div>
        <nav aria-label="Product">
          <h2>Product</h2>
          <ul>
            <li><Link to="/workspace">Workspace</Link></li>
            <li><Link to="/matrix">Research Matrix</Link></li>
          </ul>
        </nav>
        <nav aria-label="Learn">
          <h2>Learn</h2>
          <ul>
            <li><Link to="/how-it-works">How it works</Link></li>
            <li><Link to="/#evals">Eval results</Link></li>
            <li><Link to="/how-it-works#limits">Known limits</Link></li>
          </ul>
        </nav>
        <div>
          <h2>Indexed today</h2>
          <ul className="mkt-footer__plain">
            <li>HDFC Bank, Q2 FY27</li>
            <li>Bajaj Finserv, Q2 FY27</li>
            <li><Link to="/how-it-works#filings">All six documents</Link></li>
          </ul>
        </div>
      </div>
      <div className="mkt-wrap mkt-footer__legal">
        <p>
          ArthaLens reports what public NSE and BSE filings say. It is not investment advice and does not recommend buying,
          selling or holding any security.
        </p>
        <p className="num">© 2026 ArthaLens</p>
      </div>
    </footer>
  );
}
