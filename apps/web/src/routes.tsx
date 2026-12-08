import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { BrandLoader } from "./components/BrandLoader";

// Marketing pages share one chunk; the workspace (and pdf.js behind it) loads only on /workspace and /matrix.
const marketing = () => import("./marketing");
const MarketingLayout = lazy(() => marketing().then((m) => ({ default: m.MarketingLayout })));
const Home = lazy(() => marketing().then((m) => ({ default: m.Home })));
const HowItWorks = lazy(() => marketing().then((m) => ({ default: m.HowItWorks })));
const NotFound = lazy(() => marketing().then((m) => ({ default: m.NotFound })));
const WorkspaceApp = lazy(() => import("./App").then((m) => ({ default: m.WorkspaceApp })));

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
        <Route element={<MarketingLayout />}>
          <Route index element={<Home />} />
          <Route path="how-it-works" element={<HowItWorks />} />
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
