import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, citeRedirect } from "./routes";
import { motionPrefs } from "./test/setup";

const lenis = vi.hoisted(() => ({ created: 0, destroyed: 0 }));
vi.mock("lenis", () => ({
  default: class {
    constructor() {
      lenis.created += 1;
    }
    scrollTo() {}
    destroy() {
      lenis.destroyed += 1;
    }
  },
}));

function Probe() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="location">{`${pathname}${search}${hash}`}</output>;
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
      <Probe />
    </MemoryRouter>,
  );
}

const CITE = "[1a25f460842bbd8e:2:270.76,360.96,300.54,365.84]";

beforeAll(async () => {
  // Warm the lazy route chunks so each test measures behaviour, not first-transform time.
  await Promise.all([import("./marketing"), import("./App")]);
}, 30_000);

beforeEach(() => {
  lenis.created = 0;
  lenis.destroyed = 0;
  // The workspace asks for a dev token on mount; keep it offline.
  vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("offline in tests"))));
});

describe("citeRedirect", () => {
  it("sends / with a cite parameter to the workspace, keeping the full query and hash", () => {
    const search = `?cite=${encodeURIComponent(CITE)}&utm=xlsx`;
    expect(citeRedirect("/", search, "#x")).toBe(`/workspace${search}#x`);
  });

  it("leaves other paths and queries alone", () => {
    expect(citeRedirect("/", "")).toBeNull();
    expect(citeRedirect("/", "?q=npa")).toBeNull();
    expect(citeRedirect("/how-it-works", "?cite=x")).toBeNull();
    expect(citeRedirect("/workspace", "?cite=x")).toBeNull();
  });
});

describe("routes", () => {
  it("redirects an Excel deep link from / to /workspace with the query string intact", async () => {
    const search = `?cite=${encodeURIComponent(CITE)}&sheet=Matrix`;
    renderAt(`/${search}`);
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent(`/workspace${search}`));
    expect(await screen.findByLabelText("Question about the indexed filings")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1, name: /Ask India's company filings/ })).not.toBeInTheDocument();
  });

  it("renders the homepage at /", async () => {
    renderAt("/");
    expect(await screen.findByRole("heading", { level: 1, name: /Ask India's company filings a question/ })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
    await waitFor(() => expect(document.title).toBe("ArthaLens"));
  });

  it("renders How it works with its own title", async () => {
    renderAt("/how-it-works");
    expect(await screen.findByRole("heading", { level: 1, name: "How ArthaLens answers a question" })).toBeInTheDocument();
    await waitFor(() => expect(document.title).toBe("How it works | ArthaLens"));
    expect(document.querySelector('link[rel="canonical"]')).toHaveAttribute("href", "https://arthalens.app/how-it-works");
  });

  it("renders the workspace at /workspace and the matrix at /matrix in the same app", async () => {
    renderAt("/workspace");
    expect(await screen.findByLabelText("Question about the indexed filings")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Question" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Matrix" }));
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent("/matrix"));
    expect(screen.getByRole("button", { name: "Matrix" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(document.title).toBe("Research Matrix | ArthaLens"));
  });

  it("shows a not-found page for unknown paths", async () => {
    renderAt("/nope");
    expect(await screen.findByRole("heading", { level: 1, name: /Not disclosed in indexed pages/ })).toBeInTheDocument();
  });
});

describe("Lenis smooth scrolling", () => {
  it("runs on marketing routes and is torn down before the workspace", async () => {
    motionPrefs.reduce = false;
    renderAt("/");
    await screen.findByRole("heading", { level: 1, name: /Ask India's company filings/ });
    expect(lenis.created).toBe(1);

    await userEvent.click(screen.getAllByRole("link", { name: "Launch app" })[0]);
    expect(await screen.findByLabelText("Question about the indexed filings")).toBeInTheDocument();
    expect(lenis.destroyed).toBe(1);
  });

  it("never starts on /workspace or /matrix", async () => {
    motionPrefs.reduce = false;
    renderAt("/matrix");
    await screen.findByRole("button", { name: "Matrix" });
    renderAt("/workspace");
    await screen.findAllByLabelText("Question about the indexed filings");
    expect(lenis.created).toBe(0);
  });

  it("is skipped when the user prefers reduced motion", async () => {
    renderAt("/how-it-works");
    await screen.findByRole("heading", { level: 1, name: "How ArthaLens answers a question" });
    expect(lenis.created).toBe(0);
  });
});
