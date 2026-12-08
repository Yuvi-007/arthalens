import { Link } from "react-router-dom";
import { usePageMeta } from "../lib/seo";
import { FILINGS, STEPS } from "./content";
import { useHashScroll } from "./MarketingLayout";

export function HowItWorks() {
  usePageMeta({
    title: "How it works",
    description:
      "How ArthaLens turns NSE and BSE filings into cited answers: layout parsing, company-scoped search, a SEBI advice guardrail, maths in code and page-level citations.",
    path: "/how-it-works",
  });
  useHashScroll();

  return (
    <article className="mkt-doc">
      <header className="mkt-wrap mkt-doc__head">
        <h1 className="mkt-display mkt-display--md">How ArthaLens answers a question</h1>
        <p className="mkt-hero__lede">
          A model writes the sentences, but it never decides the facts. Code chooses what it may read, does every calculation,
          and throws out any sentence its source doesn't support.
        </p>
      </header>

      <section id="steps" className="mkt-wrap mkt-doc__section" aria-labelledby="hiw-steps">
        <h2 id="hiw-steps" className="mkt-h2">
          The six steps
        </h2>
        <ol className="mkt-timeline">
          {STEPS.map((s, i) => {
            const Icon = s.icon;
            return (
              <li key={s.id} className="mkt-timeline__item">
                <span className="mkt-timeline__n num" aria-hidden="true">
                  {i + 1}
                </span>
                <div>
                  <h3 className="mkt-h3">
                    <Icon size={18} aria-hidden="true" /> {s.title}
                  </h3>
                  <p>{s.summary}</p>
                  <p>{s.detail}</p>
                  <p className="mkt-timeline__seen">{s.seen}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <section id="guardrails" className="mkt-wrap mkt-doc__section mkt-doc__split" aria-labelledby="hiw-guard">
        <div>
          <h2 id="hiw-guard" className="mkt-h2">
            Advice guardrail
          </h2>
          <p>
            In India, telling someone to buy, sell or hold a security is regulated investment advice. ArthaLens reports what filings
            say and stops there.
          </p>
          <p>
            Questions are checked before any model call, including attempts to disguise the request with look-alike Unicode
            characters. Answers are checked again on the way out. Text inside a filing is treated as data, so a sentence in a PDF
            can't instruct the model to do anything.
          </p>
        </div>
        <div className="mkt-exchange" aria-label="Example of a refused question">
          <p className="mkt-exchange__q">Should I buy HDFC Bank shares?</p>
          <p className="mkt-exchange__a">
            <span className="mkt-exchange__flag">Not answered</span> This asks for investment advice. ArthaLens can tell you what the
            filings report, such as asset quality or margins, but not whether to trade.
          </p>
        </div>
      </section>

      <section id="maths" className="mkt-wrap mkt-doc__section mkt-doc__split" aria-labelledby="hiw-maths">
        <div>
          <h2 id="hiw-maths" className="mkt-h2">
            Maths in code
          </h2>
          <p>
            When a question needs a growth rate, a ratio or a CAGR, the model only picks the operation. A sandbox runs it in exact
            decimal arithmetic on figures that were checked against the page images, and the result cites both inputs.
          </p>
        </div>
        <figure className="mkt-calc" aria-label="Worked example: year-on-year growth in HDFC Bank's average CASA deposits">
          <p className="mkt-calc__label">Average CASA deposits, ₹ billion</p>
          <dl className="mkt-calc__rows num">
            <div>
              <dt>Sep 2026 quarter</dt>
              <dd>9,712</dd>
            </div>
            <div>
              <dt>Sep 2025 quarter</dt>
              <dd>8,770</dd>
            </div>
            <div className="mkt-calc__result">
              <dt>9,712 ÷ 8,770 − 1</dt>
              <dd>10.74%</dd>
            </div>
          </dl>
          <figcaption>The bank reports 10.7%. Both inputs link to the results page they came from.</figcaption>
        </figure>
      </section>

      <section id="filings" className="mkt-wrap mkt-doc__section" aria-labelledby="hiw-filings">
        <h2 id="hiw-filings" className="mkt-h2">
          Indexed filings
        </h2>
        <p className="mkt-lede">Six public documents today, split into 1,438 searchable passages.</p>
        <div className="mkt-table-wrap" role="region" aria-labelledby="hiw-filings" tabIndex={0}>
          <table className="mkt-table">
            <thead>
              <tr>
                <th scope="col">Company</th>
                <th scope="col">Document</th>
                <th scope="col">Exchange</th>
                <th scope="col">Published</th>
              </tr>
            </thead>
            <tbody>
              {FILINGS.map((f) => (
                <tr key={`${f.company}-${f.doc}`}>
                  <td>{f.company}</td>
                  <td>{f.doc}</td>
                  <td>{f.exchange}</td>
                  <td className="num">{f.published}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section id="limits" className="mkt-wrap mkt-doc__section" aria-labelledby="hiw-limits">
        <h2 id="hiw-limits" className="mkt-h2">
          Known limits
        </h2>
        <ul className="mkt-limits">
          <li>
            <strong>Comparisons in one answer.</strong> Questions that compare two companies passed 0 of 2 in the latest eval. The
            Research Matrix handles side-by-side figures reliably.
          </li>
          <li>
            <strong>Coverage.</strong> Two companies and one quarter so far. Anything else returns "Not disclosed" rather than an
            answer from memory.
          </li>
          <li>
            <strong>Speed.</strong> A cited answer takes about 9 seconds at the median, because every sentence is checked before you
            see it.
          </li>
        </ul>
        <Link to="/workspace" className="mkt-btn mkt-btn--primary mkt-btn--lg">
          Try it on the filings
        </Link>
      </section>
    </article>
  );
}
