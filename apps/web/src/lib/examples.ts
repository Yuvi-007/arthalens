// Questions the indexed Q2 FY27 filings can answer (from the live eval set).
// None contain the word "ask", so they never collide with the workspace's Ask button in tests.
export const EXAMPLE_QUESTIONS = [
  "What is HDFC Bank's gross NPA ratio?",
  "What was the year-on-year growth in HDFC Bank's standalone interest earned for Q2 FY27?",
  "When did Bajaj Life start operations in GIFT City?",
];

export const workspaceLink = (q: string) => `/workspace?q=${encodeURIComponent(q)}`;
