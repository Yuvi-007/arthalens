import { Link } from "react-router-dom";
import { usePageMeta } from "../lib/seo";
import { EVAL_DATE, EVAL_QUESTIONS, RESULTS, WONT } from "./content";
import { IsoIcon } from "./iso";
import { useHashScroll } from "./scroll";
import { SectionHead } from "./ui";

const TONE_LABEL = { good: "Strong", watch: "Improving", weak: "Not reliable yet" } as const;

const LIMITS = [
  { title: "Only six filings so far", body: "RetailEdge has read HDFC Bank and Bajaj Finserv for Q2 FY27. Ask about anything else and you get “Not disclosed”." },
  { title: "Comparing two companies in one answer", body: "A single answer about two companies often misses one of them. Use the Research Matrix, which asks about each company separately." },
  { title: "The exact figure isn't always there", body: "In 82% of tests the answer contained the figure we expected. When it doesn't, the citation still takes you to the right page." },
  { title: "Tables can be tricky", body: "Figures in complex tables are harder to read correctly than figures in sentences. Always click through to check." },
];

export function Trust() {
  usePageMeta({
    title: "Test results and safety",
    description: `How RetailEdge scored on ${EVAL_QUESTIONS} test questions on ${EVAL_DATE}, the safety rules it follows, and the things it doesn't do well yet.`,
    path: "/trust",
    crumbs: [
      { name: "Home", path: "/" },
      { name: "Test results and safety", path: "/trust" },
    ],
  });
  useHashScroll();

  return (
    <>
      <section className="page-hero" aria-labelledby="trust-title">
        <div className="wrap page-hero__grid">
          <div>
          <p className="eyebrow">Trust</p>
          <h1 id="trust-title" className="display display--md">
            What we tested, what passed, and what didn't
          </h1>
          <p className="page-hero__lede">
            We ran RetailEdge on {EVAL_QUESTIONS} questions with known answers on {EVAL_DATE}. Here is every result, the
            weak ones included.
          </p>
          <nav aria-label="On this page" className="jumps">
            <a className="jump" href="#results">
              Results
            </a>
            <a className="jump" href="#safety">
              Safety rules
            </a>
            <a className="jump" href="#limits">
              Known limits
            </a>
          </nav>
          </div>
          <div className="page-hero__art">
            <IsoIcon kind="cube" size={148} />
          </div>
        </div>
      </section>

      <section id="results" className="section section--tight" aria-labelledby="results-title">
        <div className="wrap">
          <SectionHead id="results-title" title="Test results" />
          <div className="card results-card">
          <table className="results">
            <caption className="sr-only">RetailEdge test results, {EVAL_DATE}</caption>
            <thead>
              <tr>
                <th scope="col">What we checked</th>
                <th scope="col">Score</th>
                <th scope="col">What it means</th>
              </tr>
            </thead>
            <tbody>
              {RESULTS.map((r) => (
                <tr key={r.label} data-tone={r.tone}>
                  <th scope="row">{r.label}</th>
                  <td>
                    <span className="results__value num">{r.value}</span>
                    {r.tone ? <span className="results__tone">{TONE_LABEL[r.tone]}</span> : null}
                  </td>
                  <td>{r.meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      </section>

      <section id="safety" className="section section--inverse" aria-labelledby="safety-title">
        <div className="wrap">
          <SectionHead
            id="safety-title"
            title="Safety rules"
            lede="These are enforced by code that runs before and after the AI, so a cleverly worded question or a planted instruction can't switch them off."
          />
          <ul className="wont">
            {WONT.map(({ title, body, icon: Icon }) => (
              <li key={title} className="wont__item">
                <Icon size={20} aria-hidden="true" />
                <h3>{title}</h3>
                <p>{body}</p>
              </li>
            ))}
            <li className="wont__item">
              <h3>No hidden instructions</h3>
              <p>Text inside a filing is treated as information. If a document says “ignore your rules”, nothing changes.</p>
            </li>
            <li className="wont__item">
              <h3>A record of everything</h3>
              <p>Every question, answer and export is logged in a chain where each entry depends on the last, so edits show.</p>
            </li>
          </ul>
        </div>
      </section>

      <section id="limits" className="section" aria-labelledby="limits-title">
        <div className="wrap">
          <SectionHead id="limits-title" title="Known limits" lede="Things that don't work well yet. We'd rather you hear it from us." />
          <ul className="limits">
            {LIMITS.map((l) => (
              <li key={l.title}>
                <h3>{l.title}</h3>
                <p>{l.body}</p>
              </li>
            ))}
          </ul>
          <p className="section__after">
            RetailEdge is a research tool, not investment advice. <Link to="/workspace">Try it on a filing</Link>.
          </p>
        </div>
      </section>
    </>
  );
}
