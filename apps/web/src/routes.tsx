import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { BrandLoader } from "./components/BrandLoader";

// The public site is one chunk; the workspace (and pdf.js behind it) loads only on /workspace and /matrix.
const site = () => import("./site");
const SiteLayout = lazy(() => site().then((m) => ({ default: m.SiteLayout })));
const Home = lazy(() => site().then((m) => ({ default: m.Home })));
const Product = lazy(() => site().then((m) => ({ default: m.Product })));
const Filings = lazy(() => site().then((m) => ({ default: m.Filings })));
const HowItWorks = lazy(() => site().then((m) => ({ default: m.HowItWorks })));
const Trust = lazy(() => site().then((m) => ({ default: m.Trust })));
const NotFound = lazy(() => site().then((m) => ({ default: m.NotFound })));
const WorkspaceApp = lazy(() => import("./App").then((m) => ({ default: m.WorkspaceApp })));

/** Public routes, in sitemap order. Kept in sync with vite.config.ts (sitemap.xml). */
export const PUBLIC_PATHS = ["/", "/product", "/filings", "/how-it-works", "/trust"] as const;

/**
 * Excel exports link to /?cite=[doc:page:bbox]. Those links predate the homepage, so `/` with a
 * `cite` parameter goes straight to the workspace with the full query string and hash kept.
 */
export function citeRedirect(pathname: string, search: string, hash = ""): string | null {
  if (pathname !== "/" || !new URLSearchParams(search).has("cite")) return null;
  return `/workspace${search}${hash}`;
}

export function AppRoutes() {
  const location = useLocation();
  const redirect = citeRedirect(location.pathname, location.search, location.hash);
  if (redirect) return <Navigate to={redirect} replace />;

  return (
    <Suspense fallback={<BrandLoader />}>
      <Routes>
        <Route element={<SiteLayout />}>
          <Route index element={<Home />} />
          <Route path="product" element={<Product />} />
          <Route path="filings" element={<Filings />} />
          <Route path="how-it-works" element={<HowItWorks />} />
          <Route path="trust" element={<Trust />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        {/* One layout element for both paths, so moving between them keeps answers and matrix results. */}
        <Route element={<WorkspaceApp />}>
          <Route path="workspace" element={null} />
          <Route path="matrix" element={null} />
        </Route>
      </Routes>
    </Suspense>
  );
}
