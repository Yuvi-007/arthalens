import { ArrowRight, FileSpreadsheet, MessageSquareText, ScanSearch } from "lucide-react";
import { Link } from "react-router-dom";
import { EXAMPLE_QUESTIONS, workspaceLink } from "../lib/examples";
import { usePageMeta } from "../lib/seo";
import { EVAL_DATE, EVAL_QUESTIONS, HEADLINE_FIGURES, WONT } from "./content";
import { useHashScroll } from "./scroll";
import { Counter, SectionHead, TraceBox } from "./ui";
import { VerifyDemo } from "./VerifyDemo";

const STORY = [
  {
    icon: MessageSquareText,
    title: "Ask in plain English",
    body: "“What is HDFC Bank's gross NPA ratio?” ArthaLens searches only that company's filings and writes a short answer.",
  },
  {
    icon: ScanSearch,
    title: "Check the proof",
    body: "Every sentence carries a citation. Click it and the original PDF opens beside the answer, with the paragraph outlined.",
  },
  {
    icon: FileSpreadsheet,
    title: "Compare and export",
    body: "Put several companies in a grid, fill it in one go, and download an Excel file where every cell links back to its page.",
  },
];

export function Home() {
  usePageMeta({
    title: "ArthaLens",
    description:
      "Ask a question about an Indian company's filings and get a short answer where every number links to the exact page and paragraph it came from.",
    path: "/",
    crumbs: [{ name: "Home", path: "/" }],
  });
  useHashScroll();

  return (
    <>
      <section className="hero" aria-labelledby="hero-title">
        <div className="wrap hero__grid">
          <div className="hero__copy">
            <p className="eyebrow">For research on NSE and BSE filings</p>
            <h1 id="hero-title" className="display">
              Answers from company filings. Every number shows its source.
            </h1>
            <p className="hero__lede">
              Ask about any figure in a company's results. ArthaLens answers in a few sentences, and one click opens the
              exact paragraph on the exact page it came from.
            </p>
            <div className="hero__ctas">
              <Link to="/workspace" className="btn btn--primary btn--lg">
                Ask your first question
              </Link>
              <Link to="/product" className="btn btn--ghost btn--lg">
                Take the tour
              </Link>
            </div>
          </div>
          <VerifyDemo />
        </div>
      </section>

      <section className="band" aria-labelledby="figures-title">
        <div className="wrap">
          <h2 id="figures-title" className="band__title">
            Tested on {EVAL_QUESTIONS} questions on {EVAL_DATE}
          </h2>
          <ul className="figures">
            {HEADLINE_FIGURES.map((f) => (
              <li key={f.label} className="figure">
                <span className="figure__value">
                  <Counter value={f.value} prefix={f.prefix} suffix={f.suffix} />
                </span>
                <span className="figure__label">{f.label}</span>
                <span className="figure__note">{f.note}</span>
              </li>
            ))}
          </ul>
          <Link to="/trust" className="link-arrow">
            Read every result, including the weak ones <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </section>

      <section className="section" aria-labelledby="story-title">
        <div className="wrap">
          <SectionHead
            id="story-title"
            title="Three steps, and you never have to take its word for it"
            lede="ArthaLens reads quarterly results, investor slides and earnings-call transcripts so you don't have to scroll through 40-page PDFs."
          />
          <ol className="story">
            {STORY.map(({ icon: Icon, title, body }, i) => (
              <li key={title}>
                <TraceBox className="story__card" delay={i * 0.15}>
                  <span className="story__step num" aria-hidden="true">
                    {i + 1}
                  </span>
                  <Icon size={22} aria-hidden="true" className="story__icon" />
                  <h3>{title}</h3>
                  <p>{body}</p>
                </TraceBox>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="section section--inverse" aria-labelledby="wont-title">
        <div className="wrap">
          <SectionHead id="wont-title" title="What ArthaLens won't do" lede="Saying no is part of the product. These rules are checked in code, not left to the AI." />
          <ul className="wont">
            {WONT.map(({ title, body, icon: Icon }) => (
              <li key={title} className="wont__item">
                <Icon size={20} aria-hidden="true" />
                <h3>{title}</h3>
                <p>{body}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="section" aria-labelledby="next-title">
        <div className="wrap">
          <SectionHead id="next-title" title="Pick a place to start" />
          <div className="teasers">
            <Link to="/filings" className="teaser">
              <span className="teaser__kicker">Filing explorer</span>
              <span className="teaser__title">See the six documents ArthaLens has read</span>
              <span className="teaser__body">HDFC Bank and Bajaj Finserv, Q2 FY27, with questions you can try on each.</span>
            </Link>
            <Link to="/how-it-works" className="teaser">
              <span className="teaser__kicker">How it works</span>
              <span className="teaser__title">Follow one question from start to answer</span>
              <span className="teaser__body">Eight steps, and a calculator you can try yourself.</span>
            </Link>
            <Link to="/matrix" className="teaser">
              <span className="teaser__kicker">Research Matrix</span>
              <span className="teaser__title">Compare companies in a grid</span>
              <span className="teaser__body">Fill it in, then export to Excel with links back to every page.</span>
            </Link>
          </div>
        </div>
      </section>

      <section className="cta" aria-labelledby="cta-title">
        <div className="wrap cta__inner">
          <h2 id="cta-title" className="s-h2">
            Try one of these
          </h2>
          <ul className="cta__questions">
            {EXAMPLE_QUESTIONS.map((q) => (
              <li key={q}>
                <Link to={workspaceLink(q)} className="pill-link">
                  {q}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </>
  );
}
