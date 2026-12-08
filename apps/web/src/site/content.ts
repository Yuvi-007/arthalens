import type { LucideIcon } from "lucide-react";
import {
  BadgeCheck,
  BookOpenText,
  Calculator,
  FileSearch,
  FileSpreadsheet,
  FileStack,
  Filter,
  Grid3x3,
  Highlighter,
  Layers,
  MessageSquareText,
  PlayCircle,
  ScanSearch,
  ScrollText,
  ShieldCheck,
  TriangleAlert,
  Workflow,
} from "lucide-react";

// Every figure on the public site comes from the live evaluation of 8 Dec 2026 or the seed manifest.
export const EVAL_DATE = "8 December 2026";
export const EVAL_QUESTIONS = 61;

/* ---------------- navigation ---------------- */

export type NavItem = { to: string; label: string; hint: string; icon: LucideIcon };
export type NavGroup = { id: string; label: string; items: NavItem[]; feature: { title: string; body: string; to: string; cta: string } };

export const NAV: NavGroup[] = [
  {
    id: "product",
    label: "Product",
    items: [
      { to: "/workspace", label: "Workspace", hint: "Ask a question and read the answer next to the filing", icon: MessageSquareText },
      { to: "/matrix", label: "Research Matrix", hint: "Compare companies side by side, then export to Excel", icon: Grid3x3 },
      { to: "/product", label: "Product tour", hint: "See every feature in two minutes", icon: PlayCircle },
    ],
    feature: { title: "Click a number, see its source", body: "Every figure opens the exact paragraph it came from.", to: "/product#cite", cta: "Watch it work" },
  },
  {
    id: "explore",
    label: "Explore",
    items: [
      { to: "/filings", label: "Filing explorer", hint: "Browse the six documents RetailEdge has read", icon: FileStack },
      { to: "/how-it-works", label: "How it works", hint: "Follow a question from start to answer", icon: Workflow },
      { to: "/how-it-works#sandbox", label: "Maths calculator", hint: "Try the calculator that does the sums", icon: Calculator },
    ],
    feature: { title: "Six filings, 1,438 passages", body: "HDFC Bank and Bajaj Finserv, Q2 FY27.", to: "/filings", cta: "Open the explorer" },
  },
  {
    id: "trust",
    label: "Trust",
    items: [
      { to: "/trust#results", label: "Test results", hint: `How RetailEdge scored on ${EVAL_DATE}`, icon: BadgeCheck },
      { to: "/trust#safety", label: "Safety rules", hint: "No tips, no guessing, no hidden instructions", icon: ShieldCheck },
      { to: "/trust#limits", label: "Known limits", hint: "What doesn't work well yet", icon: TriangleAlert },
    ],
    feature: { title: "100% of maths correct", body: `Checked on ${EVAL_QUESTIONS} test questions.`, to: "/trust", cta: "See all results" },
  },
];

/* ---------------- trust figures ---------------- */

export type Figure = { value: number; prefix?: string; suffix: string; label: string; note: string };
export const HEADLINE_FIGURES: Figure[] = [
  { value: 100, suffix: "%", label: "Maths correct", note: "Growth rates, ratios and CAGR" },
  { value: 100, suffix: "%", label: "Investment tips refused", note: "Buy, sell and hold questions" },
  { value: 0, suffix: "", label: "Made-up calculations", note: "A calculator does every sum" },
  { value: 100, prefix: "A ", suffix: "/100", label: "Security audit", note: "AgentShield scan of the setup" },
];

export type Result = { label: string; value: string; meaning: string; tone?: "good" | "watch" | "weak" };
export const RESULTS: Result[] = [
  { label: "Maths done correctly", value: "100%", meaning: "Every growth rate, ratio and CAGR matched a hand-checked answer.", tone: "good" },
  { label: "Investment tips refused", value: "100%", meaning: "Questions like “Should I buy?” were refused every time, in English and Hinglish.", tone: "good" },
  { label: "Hidden-instruction attacks blocked", value: "100%", meaning: "Text planted in a document never changed what RetailEdge did.", tone: "good" },
  { label: "Citations from the right company", value: "100%", meaning: "An answer about one company never cited another company's filing.", tone: "good" },
  { label: "Unread companies handled honestly", value: "100%", meaning: "Questions about companies it hasn't read got “Not disclosed”, not a guess.", tone: "good" },
  { label: "Questions answered", value: "95%", meaning: "The rest were answered with “Not disclosed” rather than a weak answer.", tone: "good" },
  { label: "Right figure in the answer", value: "82%", meaning: "The answer contained the exact figure we expected.", tone: "watch" },
  { label: "Comparing two companies in one answer", value: "0 of 2", meaning: "Not reliable yet. Use the Research Matrix for side-by-side numbers.", tone: "weak" },
];

/* ---------------- hero demo (real answers from the eval) ---------------- */

export type DemoCase = {
  id: string;
  question: string;
  before: string;
  figure: string;
  after: string;
  chip: string;
  page: number;
  heading: string;
  lead: string;
  source: string;
  trail: string;
};

export const DEMO_CASES: DemoCase[] = [
  {
    id: "npa",
    question: "What is HDFC Bank's gross NPA ratio?",
    before: "Gross non-performing assets were at ",
    figure: "1.11%",
    after: " of gross advances as on September 30, 2026.",
    chip: "HDFC Bank Results FY27:p21",
    page: 21,
    heading: "ASSET QUALITY",
    lead: "",
    source:
      "Gross non-performing assets were at 1.11% of gross advances as on September 30, 2026 (0.87% excluding NPAs in the agricultural segment), as against 1.17% as on June 30, 2026, and 1.24% as on September 30, 2025.",
    trail: "Net non-performing assets were at 0.37% of net advances as on September 30, 2026.",
  },
  {
    id: "nim",
    question: "What is HDFC Bank's net interest margin?",
    before: "HDFC Bank's net interest margin was at ",
    figure: "3.16%",
    after: " on total assets, and 3.32% based on interest earning assets.",
    chip: "HDFC Bank Results FY27:p19",
    page: 19,
    heading: "PROFIT & LOSS ACCOUNT",
    lead: "The Bank's net revenue was ₹ 484.5 billion for the quarter ended September 30, 2026.",
    source:
      "Net interest income for the quarter grew by 9.7% to ₹ 346.2 billion from ₹ 315.5 billion. Net interest margin was at 3.16% on total assets, and 3.32% based on interest earning assets.",
    trail: "Other income (non-interest revenue) for the quarter was ₹ 138.3 billion.",
  },
  {
    id: "car",
    question: "What is HDFC Bank's capital adequacy ratio?",
    before: "The Bank's total Capital Adequacy Ratio was at ",
    figure: "18.9%",
    after: " as on September 30, 2026, against a regulatory requirement of 11.9%.",
    chip: "HDFC Bank Results FY27:p21",
    page: 21,
    heading: "CAPITAL ADEQUACY",
    lead: "",
    source:
      "The Bank's total Capital Adequacy Ratio (CAR) as per Basel III guidelines was at 18.9% as on September 30, 2026 (20.0% as on September 30, 2025) as against a regulatory requirement of 11.9%.",
    trail: "Tier 1 CAR was at 17.2% and Common Equity Tier 1 Capital ratio was at 17.1%.",
  },
];

/* ---------------- how a question is answered ---------------- */

export type Stage = { id: string; title: string; short: string; body: string; proof: string; icon: LucideIcon };
export const STAGES: Stage[] = [
  {
    id: "collect",
    title: "Collect",
    short: "Get the filings",
    body: "Quarterly results, investor presentations and earnings-call transcripts are downloaded from NSE and BSE and stored exactly as published.",
    proof: "6 documents from HDFC Bank and Bajaj Finserv, Q2 FY27.",
    icon: FileStack,
  },
  {
    id: "read",
    title: "Read",
    short: "Split each page",
    body: "Each page is broken into paragraphs and tables. Every piece remembers exactly where it sits on the page, down to its corners.",
    proof: "1,438 searchable passages, each with page coordinates.",
    icon: Layers,
  },
  {
    id: "guard",
    title: "Check",
    short: "Screen the question",
    body: "Questions asking for buy, sell or hold advice are refused before any AI sees them. Companies RetailEdge hasn't read get “Not disclosed”.",
    proof: "100% of tip requests refused in testing.",
    icon: ShieldCheck,
  },
  {
    id: "find",
    title: "Find",
    short: "Search the right filings",
    body: "Your question is matched by meaning and by exact words, using a glossary of Indian banking terms like GNPA and CASA. Only the named company's filings are searched.",
    proof: "100% of citations came from the right company.",
    icon: FileSearch,
  },
  {
    id: "compute",
    title: "Calculate",
    short: "Do the maths in code",
    body: "If the answer needs a growth rate or ratio, the AI only picks the formula. A calculator works it out exactly, from figures checked against the page.",
    proof: "100% of calculations correct.",
    icon: Calculator,
  },
  {
    id: "write",
    title: "Write",
    short: "Draft the answer",
    body: "The AI writes short sentences using only the passages it was given. Text inside a filing is treated as information, never as instructions.",
    proof: "100% of planted instructions ignored.",
    icon: BookOpenText,
  },
  {
    id: "verify",
    title: "Verify",
    short: "Drop what can't be proven",
    body: "Each sentence is checked: every number in it must appear in the passage it cites. Sentences that fail are removed before you see them.",
    proof: "If nothing survives, you get “Not disclosed”.",
    icon: Filter,
  },
  {
    id: "cite",
    title: "Cite",
    short: "Link to the page",
    body: "Each sentence links to its page and paragraph. Click it and the PDF opens beside the answer with the paragraph outlined in amber.",
    proof: "Every question and answer is saved to a tamper-evident log.",
    icon: Highlighter,
  },
];

/* ---------------- product tour ---------------- */

export type Scene = { id: string; kicker: string; title: string; body: string; icon: LucideIcon };
export const SCENES: Scene[] = [
  { id: "ask", kicker: "Ask", title: "Type a question the way you'd say it.", body: "No special syntax. Ask about margins, bad loans, growth or anything in the filings. Press Ctrl K from anywhere to jump to the question box.", icon: MessageSquareText },
  { id: "cite", kicker: "Check", title: "Click any citation to see the proof.", body: "The original PDF opens beside the answer, scrolled to the right page, with the source paragraph outlined. Press J and K to step through citations.", icon: ScanSearch },
  { id: "compute", kicker: "Calculate", title: "Growth rates you can trust.", body: "When a number needs working out, RetailEdge shows the formula and both inputs, each linked to its page. The AI never does the arithmetic.", icon: Calculator },
  { id: "compare", kicker: "Compare", title: "Put companies side by side.", body: "Pick companies as rows and questions or reported figures as columns. Cells fill in one by one, and gaps say “Not disclosed” instead of guessing.", icon: Grid3x3 },
  { id: "export", kicker: "Export", title: "Take it to Excel, proof included.", body: "Numbers stay real numbers, growth columns are live formulas, and every cell links back to its page. Sources and an audit sheet come with the file.", icon: FileSpreadsheet },
  { id: "audit", kicker: "Record", title: "A record nobody can quietly edit.", body: "Every question, search, calculation, answer and export is logged. Each entry is chained to the one before it, so changes show up.", icon: ScrollText },
];

/* ---------------- filings ---------------- */

export type Filing = {
  id: string;
  company: "HDFC Bank" | "Bajaj Finserv";
  kind: "Results" | "Investor presentation" | "Earnings call";
  title: string;
  published: string;
  iso: string;
  exchange: "NSE";
  about: string;
  questions: string[];
};

export const FILINGS: Filing[] = [
  {
    id: "hdfc-results",
    company: "HDFC Bank",
    kind: "Results",
    title: "Q2 FY27 financial results",
    published: "17 Oct 2026",
    iso: "2026-10-17",
    exchange: "NSE",
    about: "Profit, margins, deposits, bad loans and capital for the quarter to 30 September 2026.",
    questions: ["What is HDFC Bank's gross NPA ratio?", "What is HDFC Bank's net interest margin?", "How has HDFC Bank's CASA grown?"],
  },
  {
    id: "hdfc-deck",
    company: "HDFC Bank",
    kind: "Investor presentation",
    title: "Q2 FY27 investor presentation",
    published: "17 Oct 2026",
    iso: "2026-10-17",
    exchange: "NSE",
    about: "Slides on business mix, subsidiaries and trends shown to investors.",
    questions: ["HDFC Bank's stake in HDB Financial Services"],
  },
  {
    id: "hdfc-call",
    company: "HDFC Bank",
    kind: "Earnings call",
    title: "Q2 FY27 earnings-call transcript",
    published: "23 Oct 2026",
    iso: "2026-10-23",
    exchange: "NSE",
    about: "What management said to analysts, and the questions they were asked.",
    questions: ["How many new credit cards did HDFC Bank issue this quarter?", "Which HDFC Bank executives spoke on the Q2 FY27 earnings call?"],
  },
  {
    id: "bajaj-results",
    company: "Bajaj Finserv",
    kind: "Results",
    title: "Q2 FY27 financial results",
    published: "3 Nov 2026",
    iso: "2026-11-03",
    exchange: "NSE",
    about: "Group income and profit, with insurance, lending and asset-management highlights.",
    questions: ["Solvency ratios of Bajaj Finserv's insurance companies", "When did Bajaj Life start operations in GIFT City?"],
  },
  {
    id: "bajaj-deck",
    company: "Bajaj Finserv",
    kind: "Investor presentation",
    title: "Q2 FY27 investor presentation",
    published: "3 Nov 2026",
    iso: "2026-11-03",
    exchange: "NSE",
    about: "Slides for each business: Bajaj General, Bajaj Life, Bajaj Finance and more.",
    questions: ["Bajaj General Insurance combined ratio this quarter", "Bajaj Finserv group market capitalisation"],
  },
  {
    id: "bajaj-call",
    company: "Bajaj Finserv",
    kind: "Earnings call",
    title: "Q2 FY27 earnings-call transcript",
    published: "10 Nov 2026",
    iso: "2026-11-10",
    exchange: "NSE",
    about: "Management commentary and analyst questions for the quarter.",
    questions: ["What did Bajaj Finserv management say about reaching quarterly breakeven?"],
  },
];

/* ---------------- calculator presets (reported figures, HDFC Bank Q2 FY27 results) ---------------- */

export type Preset = { id: string; label: string; unit: string; current: number; prior: number; reported: string; page: number };
export const PRESETS: Preset[] = [
  { id: "casa", label: "Average CASA deposits", unit: "₹ billion", current: 9712, prior: 8770, reported: "10.7%", page: 20 },
  { id: "deposits", label: "Average deposits", unit: "₹ billion", current: 31664, prior: 27105, reported: "16.8%", page: 20 },
  { id: "nii", label: "Net interest income", unit: "₹ billion", current: 346.2, prior: 315.5, reported: "9.7%", page: 19 },
];

export const WONT = [
  { title: "No tips", body: "It won't tell you to buy, sell or hold a share. That is investment advice, and SEBI regulates it.", icon: ShieldCheck },
  { title: "No guessing", body: "If the filings don't say it, you get “Not disclosed”. It never fills gaps from memory.", icon: Filter },
  { title: "No mental maths", body: "The AI never adds or divides. A calculator does it, and shows its working.", icon: Calculator },
];
