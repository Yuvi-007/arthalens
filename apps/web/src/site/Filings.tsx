import { Search } from "lucide-react";
import { useDeferredValue, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { workspaceLink } from "../lib/examples";
import { usePageMeta } from "../lib/seo";
import { FILINGS, type Filing } from "./content";
import { IsoIcon } from "./iso";
import { useHashScroll } from "./scroll";

const COMPANIES = ["All", "HDFC Bank", "Bajaj Finserv"] as const;
const KINDS = ["All types", "Results", "Investor presentation", "Earnings call"] as const;

export function Filings() {
  usePageMeta({
    title: "Filing explorer",
    description:
      "Browse the NSE filings RetailEdge has read for HDFC Bank and Bajaj Finserv (Q2 FY27 results, investor presentations and earnings calls) and try a question on each.",
    path: "/filings",
    crumbs: [
      { name: "Home", path: "/" },
      { name: "Filing explorer", path: "/filings" },
    ],
  });
  useHashScroll();
  const [company, setCompany] = useState<(typeof COMPANIES)[number]>("All");
  const [kind, setKind] = useState<(typeof KINDS)[number]>("All types");
  const [text, setText] = useState("");
  const query = useDeferredValue(text.trim().toLowerCase());

  const shown = useMemo(
    () =>
      FILINGS.filter(
        (f: Filing) =>
          (company === "All" || f.company === company) &&
          (kind === "All types" || f.kind === kind) &&
          (!query || `${f.company} ${f.kind} ${f.title} ${f.about} ${f.questions.join(" ")}`.toLowerCase().includes(query)),
      ),
    [company, kind, query],
  );

  const reset = () => {
    setCompany("All");
    setKind("All types");
    setText("");
  };

  return (
    <>
      <section className="page-hero" aria-labelledby="filings-title">
        <div className="wrap page-hero__grid">
          <div>
          <p className="eyebrow">Filing explorer</p>
          <h1 id="filings-title" className="display display--md">
            The documents behind every answer
          </h1>
          <p className="page-hero__lede">
            RetailEdge answers only from filings it has read. Right now that is six NSE filings for the quarter ended 30
            September 2026. Pick one and try a question.
          </p>
          </div>
          <div className="page-hero__art">
            <IsoIcon kind="stack" size={148} />
          </div>
        </div>
      </section>

      <section className="section section--tight" aria-label="Filings">
        <div className="wrap">
          <div className="filters" role="search">
            <div className="segmented" role="group" aria-label="Company">
              {COMPANIES.map((c) => (
                <button key={c} type="button" aria-pressed={company === c} onClick={() => setCompany(c)}>
                  {c}
                </button>
              ))}
            </div>
            <label className="field">
              <span className="sr-only">Document type</span>
              <select value={kind} onChange={(e) => setKind(e.target.value as (typeof KINDS)[number])}>
                {KINDS.map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <label className="field field--search">
              <Search size={15} aria-hidden="true" />
              <span className="sr-only">Search filings</span>
              <input type="search" placeholder="Search, e.g. NPA or insurance" value={text} onChange={(e) => setText(e.target.value)} />
            </label>
          </div>

          <p className="filters__count num" aria-live="polite">
            {shown.length === 1 ? "1 filing" : `${shown.length} filings`}
          </p>

          {shown.length === 0 ? (
            <div className="empty">
              <p>No filing matches those filters.</p>
              <button type="button" className="btn btn--ghost" onClick={reset}>
                Clear filters
              </button>
            </div>
          ) : (
            <ul className="filings">
              {shown.map((f) => (
                <li key={f.id} className="filing">
                  <article aria-labelledby={`${f.id}-title`}>
                    <div className="filing__head">
                      <p className="filing__meta">
                        <span className="tag" data-company={f.company === "HDFC Bank" ? "hdfc" : "bajaj"}>
                          {f.company}
                        </span>
                        <span className="tag tag--quiet">{f.kind}</span>
                      </p>
                      <IsoIcon kind={f.kind === "Results" ? "bars" : f.kind === "Earnings call" ? "sphere" : "stack"} size={44} />
                    </div>
                    <h2 id={`${f.id}-title`} className="filing__title">
                      {f.title}
                    </h2>
                    <p className="filing__about">{f.about}</p>
                    <p className="filing__date num">
                      Published on {f.exchange}, <time dateTime={f.iso}>{f.published}</time>
                    </p>
                    <h3 className="filing__try">Try asking</h3>
                    <ul className="filing__qs">
                      {f.questions.map((q) => (
                        <li key={q}>
                          <Link to={workspaceLink(q)} className="pill-link">
                            {q}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </article>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </>
  );
}
