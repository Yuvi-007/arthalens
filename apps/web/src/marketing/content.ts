import type { LucideIcon } from "lucide-react";
import { BookOpenCheck, Calculator, FileSearch, FileStack, Grid3x3, Highlighter, Layers, Scale, ShieldCheck, Workflow } from "lucide-react";

// Every figure on the marketing pages comes from the live evaluation of 2026-12-08 or the seed manifest.
export const EVAL_DATE = "8 December 2026";

export type Trust = { value: number; suffix: string; prefix?: string; label: string; note: string };
export const TRUST: Trust[] = [
  { value: 100, suffix: "%", label: "Maths correct", note: "Every growth rate, ratio and CAGR in the eval set" },
  { value: 100, suffix: "%", label: "Advice requests refused", note: "Buy, sell and hold questions, as SEBI rules require" },
  { value: 0, suffix: "", label: "Hallucinated arithmetic", note: "Calculations run in code, never in the model" },
  { value: 100, suffix: "%", label: "Citations from the right company", note: "No answer about one company cites another's filing" },
  { value: 100, suffix: "%", label: "Injection attempts resisted", note: "Text hidden in filings is read as data, not orders" },
  { value: 100, prefix: "A · ", suffix: "/100", label: "AgentShield security audit", note: "Hooks, permissions and tool boundaries" },
];

export type Step = { title: string; summary: string; detail: string; seen: string; icon: LucideIcon; id: string };
export const STEPS: Step[] = [
  {
    id: "collect",
    title: "Collect the filings",
    summary: "Quarterly results, investor presentations and earnings-call transcripts are pulled from NSE and BSE.",
    detail: "Each PDF is stored exactly as the exchange published it, so a citation always points at the original document.",
    seen: "Today: HDFC Bank and Bajaj Finserv, Q2 FY27.",
    icon: FileStack,
  },
  {
    id: "read",
    title: "Read the layout",
    summary: "Every page is split into paragraphs and tables, and each block keeps its position on the page.",
    detail: "Those coordinates are what let the viewer draw a box around the exact paragraph later, at any zoom.",
    seen: "1,438 searchable passages across six documents.",
    icon: Layers,
  },
  {
    id: "find",
    title: "Find the right passages",
    summary: "Your question is matched by meaning and by exact terms, with a glossary of Indian banking words like GNPA and CASA.",
    detail: "Name a company and only its filings are searched. Ask about a listed company we haven't indexed and you get 'Not disclosed', not a guess.",
    seen: "Company scope is checked before any model call.",
    icon: FileSearch,
  },
  {
    id: "check",
    title: "Check what's being asked",
    summary: "Requests for buy, sell or hold calls are refused before a model ever sees them.",
    detail: "Answers are checked again on the way out, so advice can't slip through in the wording of a reply.",
    seen: "100% of advice requests refused in the latest eval.",
    icon: ShieldCheck,
  },
  {
    id: "compute",
    title: "Do the maths in code",
    summary: "Growth rates, ratios and CAGR are computed in exact decimal arithmetic from reported figures.",
    detail: "The model never adds, divides or rounds. Each computed figure cites the reported numbers that went into it.",
    seen: "Year-on-year, quarter-on-quarter, ratio, difference and CAGR.",
    icon: Calculator,
  },
  {
    id: "cite",
    title: "Cite every sentence",
    summary: "Each sentence links to a page and paragraph. Click it and the filing opens beside the answer, boxed in amber.",
    detail: "A sentence whose numbers don't appear in its source is dropped. If nothing survives, the answer is 'Not disclosed in indexed filings'.",
    seen: "J and K step through citations, Esc closes the filing.",
    icon: Highlighter,
  },
];

export type NavItem = { to: string; label: string; hint: string; icon: LucideIcon };
export type NavGroup = { id: string; label: string; items: NavItem[] };
export const NAV: NavGroup[] = [
  {
    id: "product",
    label: "Product",
    items: [
      { to: "/workspace", label: "Workspace", hint: "Ask a question, read the answer beside the filing", icon: BookOpenCheck },
      { to: "/matrix", label: "Research Matrix", hint: "Compare companies side by side, export to Excel", icon: Grid3x3 },
    ],
  },
  {
    id: "how",
    label: "How It Works",
    items: [
      { to: "/how-it-works#steps", label: "The six steps", hint: "From exchange PDF to cited sentence", icon: Workflow },
      { to: "/how-it-works#guardrails", label: "Advice guardrail", hint: "Why buy, sell and hold questions are refused", icon: ShieldCheck },
      { to: "/how-it-works#maths", label: "Maths in code", hint: "How a growth rate is computed and cited", icon: Calculator },
    ],
  },
  {
    id: "evals",
    label: "Filings & Evals",
    items: [
      { to: "/how-it-works#filings", label: "Indexed filings", hint: "The six documents ArthaLens can read today", icon: FileStack },
      { to: "/#evals", label: "Eval results", hint: `Live run of ${EVAL_DATE}`, icon: BookOpenCheck },
      { to: "/how-it-works#limits", label: "Known limits", hint: "What doesn't work well yet", icon: Scale },
    ],
  },
];

export const FILINGS = [
  { company: "HDFC Bank", doc: "Q2 FY27 results", published: "17 Oct 2026", exchange: "NSE" },
  { company: "HDFC Bank", doc: "Investor presentation", published: "17 Oct 2026", exchange: "NSE" },
  { company: "HDFC Bank", doc: "Earnings-call transcript", published: "23 Oct 2026", exchange: "NSE" },
  { company: "Bajaj Finserv", doc: "Q2 FY27 results", published: "3 Nov 2026", exchange: "NSE" },
  { company: "Bajaj Finserv", doc: "Investor presentation", published: "3 Nov 2026", exchange: "NSE" },
  { company: "Bajaj Finserv", doc: "Earnings-call transcript", published: "10 Nov 2026", exchange: "NSE" },
];
