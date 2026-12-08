import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { CommandPalette } from "./CommandPalette";
import { FeatureTabs } from "./FeatureTabs";
import { Navbar } from "./Navbar";
import { StepCards } from "./StepCards";

function Probe() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="location">{`${pathname}${search}${hash}`}</output>;
}

const inRouter = (ui: ReactNode) =>
  render(
    <MemoryRouter initialEntries={["/"]}>
      {ui}
      <Probe />
    </MemoryRouter>,
  );

describe("navbar dropdowns", () => {
  it("opens on click, lists its links and closes on Escape with focus back on the trigger", async () => {
    const user = userEvent.setup();
    inRouter(<Navbar onOpenPalette={() => undefined} />);
    const product = screen.getByRole("button", { name: "Product" });
    expect(product).toHaveAttribute("aria-expanded", "false");

    await user.click(product);
    expect(product).toHaveAttribute("aria-expanded", "true");
    const panel = document.getElementById(product.getAttribute("aria-controls")!)!;
    expect(within(panel).getByRole("link", { name: /Workspace/ })).toHaveAttribute("href", "/workspace");
    expect(within(panel).getByRole("link", { name: /Research Matrix/ })).toHaveAttribute("href", "/matrix");

    await user.keyboard("{Escape}");
    await waitFor(() => expect(product).toHaveAttribute("aria-expanded", "false"));
    expect(product).toHaveFocus();
  });

  it("opens with ArrowDown, moves through links with the arrow keys and wraps", async () => {
    const user = userEvent.setup();
    inRouter(<Navbar onOpenPalette={() => undefined} />);
    const how = screen.getByRole("button", { name: "How It Works" });
    how.focus();
    await user.keyboard("{ArrowDown}");
    expect(how).toHaveAttribute("aria-expanded", "true");
    await waitFor(() => expect(screen.getByRole("link", { name: /The six steps/ })).toHaveFocus());
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("link", { name: /Advice guardrail/ })).toHaveFocus();
    await user.keyboard("{ArrowUp}{ArrowUp}");
    expect(screen.getByRole("link", { name: /Maths in code/ })).toHaveFocus();
  });

  it("keeps only one dropdown open and closes on an outside click", async () => {
    const user = userEvent.setup();
    inRouter(
      <>
        <Navbar onOpenPalette={() => undefined} />
        <p>outside</p>
      </>,
    );
    const product = screen.getByRole("button", { name: "Product" });
    const evals = screen.getByRole("button", { name: "Filings & Evals" });
    await user.click(product);
    await user.click(evals);
    expect(product).toHaveAttribute("aria-expanded", "false");
    expect(evals).toHaveAttribute("aria-expanded", "true");

    await user.click(screen.getByText("outside"));
    await waitFor(() => expect(evals).toHaveAttribute("aria-expanded", "false"));
  });

  it("navigates and closes when a link is chosen", async () => {
    const user = userEvent.setup();
    inRouter(<Navbar onOpenPalette={() => undefined} />);
    await user.click(screen.getByRole("button", { name: "Filings & Evals" }));
    await user.click(screen.getByRole("link", { name: /Known limits/ }));
    expect(screen.getByTestId("location")).toHaveTextContent("/how-it-works#limits");
    await waitFor(() => expect(screen.getByRole("button", { name: "Filings & Evals" })).toHaveAttribute("aria-expanded", "false"));
  });

  it("toggles the theme and opens the quick-jump palette", async () => {
    const user = userEvent.setup();
    let opened = 0;
    inRouter(<Navbar onOpenPalette={() => (opened += 1)} />);
    const before = document.documentElement.dataset.theme;
    await user.click(screen.getByRole("button", { name: /Switch to (light|dark) theme/ }));
    expect(document.documentElement.dataset.theme).not.toBe(before);
    await user.click(screen.getByRole("button", { name: /Open quick jump/ }));
    expect(opened).toBe(1);
    expect(screen.getByRole("link", { name: "Launch app" })).toHaveAttribute("href", "/workspace");
  });
});

describe("step flashcards", () => {
  it("renders six steps in order", () => {
    inRouter(<StepCards />);
    const cards = screen.getAllByRole("button", { pressed: false });
    expect(cards).toHaveLength(6);
    expect(cards[0]).toHaveTextContent("Collect the filings");
    expect(cards[5]).toHaveTextContent("Cite every sentence");
  });

  it("flips on click and back again, swapping which face is exposed", async () => {
    const user = userEvent.setup();
    inRouter(<StepCards />);
    const card = screen.getByTestId("step-card-compute");
    const [front, back] = card.querySelectorAll(".mkt-flip__face");
    expect(back).toHaveAttribute("aria-hidden", "true");

    await user.click(card);
    expect(card).toHaveAttribute("aria-pressed", "true");
    expect(card).toHaveAttribute("data-flipped", "true");
    expect(front).toHaveAttribute("aria-hidden", "true");
    expect(back).toHaveAttribute("aria-hidden", "false");
    expect(card).toHaveAccessibleName(expect.stringContaining("The model never adds"));

    await user.click(card);
    expect(card).toHaveAttribute("aria-pressed", "false");
  });

  it("flips with Enter and Space, independently per card", async () => {
    const user = userEvent.setup();
    inRouter(<StepCards />);
    const a = screen.getByTestId("step-card-collect");
    const b = screen.getByTestId("step-card-cite");
    a.focus();
    await user.keyboard("{Enter}");
    b.focus();
    await user.keyboard(" ");
    expect(a).toHaveAttribute("aria-pressed", "true");
    expect(b).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("step-card-read")).toHaveAttribute("aria-pressed", "false");
  });
});

describe("feature tabs", () => {
  it("switches panels with clicks and arrow keys", async () => {
    const user = userEvent.setup();
    inRouter(<FeatureTabs />);
    const answers = screen.getByRole("tab", { name: "Cited answers" });
    expect(answers).toHaveAttribute("aria-selected", "true");
    await user.click(screen.getByRole("tab", { name: "Research Matrix" }));
    expect(await screen.findByRole("heading", { name: "Many companies, one grid." })).toBeInTheDocument();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("tab", { name: "Excel export" })).toHaveFocus();
    expect(await screen.findByRole("heading", { name: "A spreadsheet you can audit." })).toBeInTheDocument();
  });
});

describe("command palette", () => {
  it("filters, then runs the chosen example question in the workspace", async () => {
    const user = userEvent.setup();
    inRouter(<CommandPalette open onClose={() => undefined} />);
    const input = screen.getByRole("combobox");
    await waitFor(() => expect(input).toHaveFocus());
    await user.type(input, "npa");
    expect(screen.getAllByRole("option")).toHaveLength(1);
    await user.keyboard("{Enter}");
    expect(screen.getByTestId("location")).toHaveTextContent("/workspace?q=What%20is%20HDFC%20Bank's%20gross%20NPA%20ratio%3F");
  });
});
