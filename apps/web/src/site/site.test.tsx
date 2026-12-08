import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { applyPageMeta, breadcrumbJsonLd } from "../lib/seo";
import { CommandPalette } from "./CommandPalette";
import { Filings } from "./Filings";
import { growth, HowItWorks } from "./HowItWorks";
import { Navbar } from "./Navbar";
import { Product } from "./Product";
import { VerifyDemo } from "./VerifyDemo";

let path = "";
function Probe() {
  const l = useLocation();
  path = `${l.pathname}${l.search}${l.hash}`;
  return null;
}
const wrap = (ui: ReactNode, at = "/") =>
  render(
    <MemoryRouter initialEntries={[at]}>
      {ui}
      <Probe />
    </MemoryRouter>,
  );

describe("Navbar", () => {
  it("opens a dropdown on click, moves with arrows and closes on Escape", async () => {
    const user = userEvent.setup();
    wrap(<Navbar onOpenPalette={() => undefined} />);
    const trigger = screen.getByRole("button", { name: "Product" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: /Research Matrix/ })).toBeVisible();

    await user.keyboard("{Escape}");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(trigger).toHaveFocus();

    await user.keyboard("{ArrowDown}");
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: /^Workspace/ })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("link", { name: /^Research Matrix/ })).toHaveFocus();
  });

  it("closes the dropdown on an outside click and after following a link", async () => {
    const user = userEvent.setup();
    wrap(<Navbar onOpenPalette={() => undefined} />);
    const trigger = screen.getByRole("button", { name: "Explore" });
    await user.click(trigger);
    await user.click(document.body);
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    await user.click(trigger);
    await user.click(screen.getByRole("link", { name: /Filing explorer/ }));
    expect(path).toBe("/filings");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });

  it("opens and closes the mobile menu", async () => {
    const user = userEvent.setup();
    wrap(<Navbar onOpenPalette={() => undefined} />);
    await user.click(screen.getByRole("button", { name: "Open menu" }));
    const drawer = document.getElementById("site-drawer")!;
    expect(within(drawer).getByRole("link", { name: /Known limits/ })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("button", { name: "Open menu" })).toHaveAttribute("aria-expanded", "false");
  });

  it("toggles and remembers the theme", async () => {
    const user = userEvent.setup();
    const { setTheme } = await import("../lib/theme");
    setTheme("light");
    wrap(<Navbar onOpenPalette={() => undefined} />);
    await user.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("retailedge:theme:v1")).toBe("dark");
    await user.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("shows app controls and no quick jump inside the workspace", () => {
    wrap(<Navbar app={<button type="button">Question</button>} />);
    expect(screen.getByRole("button", { name: "Question" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Quick jump/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open workspace" })).not.toBeInTheDocument();
  });
});

describe("CommandPalette", () => {
  it("filters, moves with arrows and navigates on Enter", async () => {
    const user = userEvent.setup();
    let closed = 0;
    wrap(<CommandPalette open onClose={() => (closed += 1)} />);
    const box = await screen.findByRole("combobox", { name: "Search pages and example questions" });
    await user.type(box, "matrix");
    const options = screen.getAllByRole("option");
    expect(options[0]).toHaveTextContent("Research Matrix");
    expect(options[0]).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Enter}");
    expect(path).toBe("/matrix");
    expect(closed).toBe(1);
  });

  it("starts an example question in the workspace", async () => {
    const user = userEvent.setup();
    wrap(<CommandPalette open onClose={() => undefined} />);
    await user.type(await screen.findByRole("combobox"), "GIFT");
    await user.keyboard("{Enter}");
    expect(path).toBe(`/workspace?q=${encodeURIComponent("When did Bajaj Life start operations in GIFT City?")}`);
  });

  it("says when nothing matches", async () => {
    const user = userEvent.setup();
    wrap(<CommandPalette open onClose={() => undefined} />);
    await user.type(await screen.findByRole("combobox"), "zzzz");
    expect(screen.getByText(/Nothing matches/)).toBeInTheDocument();
  });
});

describe("VerifyDemo", () => {
  it("reveals the cited source paragraph when the figure is clicked", async () => {
    const user = userEvent.setup();
    wrap(<VerifyDemo />);
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "1.11%" }));
    const source = screen.getByRole("article", { name: "Source: page 21 of the HDFC Bank results" });
    expect(within(source).getByText("1.11%", { selector: "mark" })).toBeInTheDocument();

    await user.click(screen.getByRole("radio", { name: "What is HDFC Bank's net interest margin?" }));
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /HDFC Bank Results FY27:p19/ }));
    expect(screen.getByRole("article", { name: /page 19/ })).toBeInTheDocument();
  });
});

describe("Filings", () => {
  it("filters by company, type and text, and links questions to the workspace", async () => {
    const user = userEvent.setup();
    wrap(<Filings />, "/filings");
    expect(screen.getByText("6 filings")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Bajaj Finserv" }));
    expect(screen.getByText("3 filings")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: "Document type" }), "Earnings call");
    expect(screen.getByText("1 filing")).toBeInTheDocument();
    await user.type(screen.getByRole("searchbox", { name: "Search filings" }), "nothing like this");
    expect(await screen.findByText("No filing matches those filters.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByText("6 filings")).toBeInTheDocument();

    const link = screen.getByRole("link", { name: "What is HDFC Bank's gross NPA ratio?" });
    expect(link).toHaveAttribute("href", `/workspace?q=${encodeURIComponent("What is HDFC Bank's gross NPA ratio?")}`);
  });
});

describe("How it works", () => {
  it("computes growth like the sandbox", () => {
    expect(growth(9712, 8770)).toBe(10.7);
    expect(growth(31664, 27105)).toBe(16.8);
    expect(growth(346.2, 315.5)).toBe(9.7);
    expect(growth(5, 0)).toBeNull();
    expect(growth(Number.NaN, 4)).toBeNull();
  });

  it("steps through the pipeline with buttons and arrow keys", async () => {
    const user = userEvent.setup();
    wrap(<HowItWorks />, "/how-it-works");
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(8);
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Step 1 of 8");
    await user.click(screen.getByRole("button", { name: "Next step" }));
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Step 2 of 8");
    tabs[1].focus();
    await user.keyboard("{End}");
    expect(tabs[7]).toHaveFocus();
    expect(tabs[7]).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{ArrowDown}");
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
  });

  it("matches reported figures and handles custom input", async () => {
    const user = userEvent.setup();
    wrap(<HowItWorks />, "/how-it-works");
    expect(screen.getByTestId("growth-result")).toHaveTextContent("+10.7%");
    expect(screen.getByText(/Matches the 10.7% HDFC Bank reported on page 20/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Net interest income" }));
    expect(screen.getByTestId("growth-result")).toHaveTextContent("+9.7%");
    const prior = screen.getByRole("spinbutton", { name: "Last year" });
    await user.clear(prior);
    await user.type(prior, "0");
    expect(screen.getByTestId("growth-result")).toHaveTextContent("—");
    expect(screen.getByText("Enter a last-year value above zero.")).toBeInTheDocument();
  });
});

describe("Product tour", () => {
  it("marks the scene a jump button selects", async () => {
    const user = userEvent.setup();
    wrap(<Product />, "/product");
    const jump = screen.getByRole("button", { name: "Export" });
    await user.click(jump);
    expect(jump).toHaveAttribute("aria-current", "step");
    expect(screen.getAllByRole("heading", { level: 2 }).some((h) => h.textContent?.includes("Excel"))).toBe(true);
  });
});

describe("SEO helpers", () => {
  it("writes title, description, canonical, OpenGraph and breadcrumbs", () => {
    applyPageMeta({ title: "Trust", description: "d", path: "/trust", crumbs: [{ name: "Home", path: "/" }] });
    expect(document.title).toBe("Trust | RetailEdge");
    expect(document.head.querySelector('meta[property="og:url"]')?.getAttribute("content")).toMatch(/\/trust$/);
    const ld = JSON.parse(document.getElementById("route-jsonld")!.textContent!);
    expect(ld["@type"]).toBe("BreadcrumbList");
    applyPageMeta({ title: "X", description: "d", path: "/x", noindex: true });
    expect(document.getElementById("route-jsonld")).toBeNull();
    expect(document.head.querySelector('meta[name="robots"]')?.getAttribute("content")).toBe("noindex, nofollow");
    expect(breadcrumbJsonLd([{ name: "Home", path: "/" }]).itemListElement[0].position).toBe(1);
  });
});
