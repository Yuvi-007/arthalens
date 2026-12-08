import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { AppRoutes, citeRedirect, PUBLIC_PATHS } from "./routes";
import { motionPrefs } from "./test/setup";

const api = vi.hoisted(() => ({
  asked: [] as string[],
}));

vi.mock("./lib/api", () => ({
  devToken: () => Promise.resolve("test-token"),
  companies: () => Promise.resolve([]),
  docLink: () => Promise.reject(new Error("no network in tests")),
  shortLabel: () => "label",
  exportMatrix: () => Promise.resolve(),
  runMatrix: async function* () {},
  ask: async function* (q: string) {
    api.asked.push(q);
    yield { type: "done", status: "not_disclosed", reason: "no_evidence", text: "" };
  },
}));

const lenis = vi.hoisted(() => ({ created: 0, destroyed: 0 }));
vi.mock("lenis", () => ({
  default: class {
    constructor() {
      lenis.created += 1;
    }
    destroy() {
      lenis.destroyed += 1;
    }
    scrollTo() {}
  },
}));

let location = { pathname: "", search: "", hash: "" };
function Probe() {
  location = useLocation();
  return null;
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
      <Probe />
    </MemoryRouter>,
  );
}

// Cold-cache compile of the lazy chunks can exceed the default 10 s hook timeout.
beforeAll(() => Promise.all([import("./site"), import("./App")]), 30_000);
afterEach(() => {
  motionPrefs.reduce = true;
  api.asked.length = 0;
});

describe("citeRedirect", () => {
  it("sends /?cite= to the workspace keeping the query and hash", () => {
    expect(citeRedirect("/", "?cite=%5Bab%3A2%3A1%2C2%2C3%2C4%5D", "#x")).toBe("/workspace?cite=%5Bab%3A2%3A1%2C2%2C3%2C4%5D#x");
  });
  it("leaves other URLs alone", () => {
    expect(citeRedirect("/", "")).toBeNull();
    expect(citeRedirect("/", "?q=hello")).toBeNull();
    expect(citeRedirect("/product", "?cite=x")).toBeNull();
  });
});

describe("routes", () => {
  it("redirects an Excel deep link to the workspace", async () => {
    const cite = "[1a25f460842bbd8e:2:270.76,360.96,300.54,365.84]";
    renderAt(`/?cite=${encodeURIComponent(cite)}`);
    await screen.findByLabelText("Question about the indexed filings");
    expect(location.pathname).toBe("/workspace");
    expect(new URLSearchParams(location.search).get("cite")).toBe(cite);
  });

  const titles: Record<string, RegExp> = {
    "/": /^RetailEdge: answers from company filings, with proof$/,
    "/product": /^Product tour \| RetailEdge$/,
    "/filings": /^Filing explorer \| RetailEdge$/,
    "/how-it-works": /^How it works \| RetailEdge$/,
    "/trust": /^Test results and safety \| RetailEdge$/,
  };

  it.each(PUBLIC_PATHS)("%s has one h1, a title, a canonical link and landmarks", async (path) => {
    renderAt(path);
    const h1 = await screen.findAllByRole("heading", { level: 1 });
    expect(h1).toHaveLength(1);
    await waitFor(() => expect(document.title).toMatch(titles[path]));
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toMatch(new RegExp(`${path === "/" ? "/" : path}$`));
    expect(document.head.querySelector('meta[name="robots"]')?.getAttribute("content")).toBe("index, follow");
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  });

  it("shows a noindex 404 for unknown paths", async () => {
    renderAt("/nope");
    expect(await screen.findByRole("heading", { level: 1, name: "This page isn't in any filing" })).toBeInTheDocument();
    await waitFor(() => expect(document.head.querySelector('meta[name="robots"]')?.getAttribute("content")).toBe("noindex, nofollow"));
  });

  it("switches between workspace and matrix by URL", async () => {
    const user = userEvent.setup();
    renderAt("/workspace");
    const matrix = await screen.findByRole("button", { name: "Matrix" });
    expect(screen.getByRole("button", { name: "Question" })).toHaveAttribute("aria-pressed", "true");
    await user.click(matrix);
    expect(location.pathname).toBe("/matrix");
    expect(await screen.findByRole("button", { name: "Run matrix" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Matrix" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(document.title).toBe("Research Matrix | RetailEdge"));
    await user.click(screen.getByRole("button", { name: "Question" }));
    expect(location.pathname).toBe("/workspace");
  });

  it("starts a question passed from the site in ?q=", async () => {
    renderAt(`/workspace?q=${encodeURIComponent("What is HDFC Bank's gross NPA ratio?")}`);
    await waitFor(() => expect(api.asked).toEqual(["What is HDFC Bank's gross NPA ratio?"]));
    expect(await screen.findByRole("heading", { level: 1, name: "What is HDFC Bank's gross NPA ratio?" })).toBeInTheDocument();
  });

  it("runs smooth scrolling on the site only, and never under reduced motion", async () => {
    motionPrefs.reduce = false;
    lenis.created = 0;
    lenis.destroyed = 0;
    const user = userEvent.setup();
    const first = renderAt("/");
    await screen.findByRole("heading", { level: 1 });
    expect(lenis.created).toBe(1);
    await act(async () => {
      await user.click(screen.getAllByRole("link", { name: "Ask your first question" })[0]);
    });
    await screen.findByLabelText("Question about the indexed filings");
    expect(lenis.destroyed).toBe(1);
    first.unmount();

    motionPrefs.reduce = true;
    lenis.created = 0;
    renderAt("/product");
    await screen.findByRole("heading", { level: 1 });
    expect(lenis.created).toBe(0);
  });
});
