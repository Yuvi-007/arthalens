import { Link } from "react-router-dom";
import { usePageMeta } from "../lib/seo";
import { Comparison } from "./Comparison";
import { FeatureTabs } from "./FeatureTabs";
import { useHashScroll } from "./MarketingLayout";
import { StepCards } from "./StepCards";
import { TiltPreview } from "./TiltPreview";
import { TrustStrip } from "./TrustStrip";

export function Home() {
  usePageMeta({
    title: "ArthaLens",
    description:
      "Ask questions about Indian company filings and check every answer on the page it came from. Cited sentences, maths done in code, and no investment advice.",
    path: "/",
  });
  useHashScroll();

  return (
    <>
      <section className="mkt-hero" aria-labelledby="hero-title">
        <div className="mkt-wrap mkt-hero__grid">
          <div className="mkt-hero__copy">
            <h1 id="hero-title" className="mkt-display">
              Ask India's company filings a question. Check the answer on the page it came from.
            </h1>
            <p className="mkt-hero__lede">
              ArthaLens reads NSE and BSE filings and answers in plain English. Every sentence links to the exact paragraph in the
              original PDF, and any arithmetic is done by code, not guessed by a model.
            </p>
            <div className="mkt-hero__ctas">
              <Link to="/workspace" className="mkt-btn mkt-btn--primary mkt-btn--lg">
                Open the workspace
              </Link>
              <Link to="/how-it-works" className="mkt-btn mkt-btn--ghost mkt-btn--lg">
                See how it works
              </Link>
            </div>
            <p className="mkt-hero__scope">
              Indexed now: HDFC Bank and Bajaj Finserv Q2 FY27 results, investor presentations and earnings-call transcripts.
            </p>
          </div>
          <TiltPreview />
        </div>
      </section>

      <TrustStrip />

      <section id="steps" className="mkt-section" aria-labelledby="steps-title">
        <div className="mkt-wrap">
          <div className="mkt-section__head">
            <h2 id="steps-title" className="mkt-h2">
              From exchange PDF to a sentence you can check.
            </h2>
            <p className="mkt-lede">Six steps run for every question. Flip a card to see what each one guarantees.</p>
          </div>
          <StepCards />
        </div>
      </section>

      <section id="product" className="mkt-section" aria-labelledby="product-title">
        <div className="mkt-wrap">
          <div className="mkt-section__head">
            <h2 id="product-title" className="mkt-h2">
              Built for the way analysts actually check numbers.
            </h2>
          </div>
          <FeatureTabs />
        </div>
      </section>

      <section id="compare" className="mkt-section" aria-labelledby="compare-title">
        <div className="mkt-wrap">
          <div className="mkt-section__head">
            <h2 id="compare-title" className="mkt-h2">
              Why not just ask a general AI chat?
            </h2>
            <p className="mkt-lede">Because with filings, a confident wrong number is worse than no number.</p>
          </div>
          <Comparison />
        </div>
      </section>

      <section className="mkt-section mkt-cta" aria-labelledby="cta-title">
        <div className="mkt-wrap mkt-cta__inner">
          <h2 id="cta-title" className="mkt-h2">
            Open a filing and check it yourself.
          </h2>
          <div className="mkt-hero__ctas">
            <Link to="/workspace" className="mkt-btn mkt-btn--primary mkt-btn--lg">
              Open the workspace
            </Link>
            <Link to="/matrix" className="mkt-btn mkt-btn--ghost mkt-btn--lg">
              Build a matrix
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
