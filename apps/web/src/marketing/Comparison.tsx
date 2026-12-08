import { Check, Minus, TriangleAlert } from "lucide-react";

type Row = { topic: string; generic: string; artha: string; tone?: "warn" };
const ROWS: Row[] = [
  { topic: "Where a number comes from", generic: "Whatever the model predicts next", artha: "A reported figure, or code that computed it from reported figures" },
  { topic: "How you check it", generic: "Search the PDF yourself, if you can find which one", artha: "Click the citation; the paragraph opens boxed on its page" },
  { topic: "Asked “should I buy?”", generic: "Often gives an opinion", artha: "Refuses, because that is investment advice" },
  { topic: "A company it hasn't read", generic: "Fills the gap from memory", artha: "Says “Not disclosed in indexed filings”" },
  { topic: "Growth rates and ratios", generic: "Arithmetic done in text, sometimes wrong", artha: "Exact decimal maths, with its inputs cited" },
  {
    topic: "Comparing two companies in one answer",
    generic: "Answers confidently",
    artha: "Not reliable yet: 0 of 2 in the latest eval. Use the Research Matrix instead.",
    tone: "warn",
  },
];

export function Comparison() {
  return (
    <div className="mkt-compare" role="region" aria-label="Generic AI chat compared with ArthaLens" tabIndex={0}>
      <table>
        <caption className="sr-only">How a general-purpose AI chat and ArthaLens handle filing questions</caption>
        <thead>
          <tr>
            <th scope="col">
              <span className="sr-only">Situation</span>
            </th>
            <th scope="col">Generic AI chat</th>
            <th scope="col" className="mkt-compare__us">
              ArthaLens
            </th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map((r) => (
            <tr key={r.topic}>
              <th scope="row">{r.topic}</th>
              <td className="mkt-compare__them">
                <Minus size={14} aria-hidden="true" />
                {r.generic}
              </td>
              <td className="mkt-compare__us" data-tone={r.tone}>
                {r.tone === "warn" ? <TriangleAlert size={14} aria-hidden="true" /> : <Check size={14} aria-hidden="true" />}
                {r.artha}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
