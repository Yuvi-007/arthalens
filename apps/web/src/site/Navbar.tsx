import "./chrome.css";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ArrowUpRight, ChevronDown, Menu, Moon, Search, Sun, X } from "lucide-react";
import { type KeyboardEvent as ReactKeyboardEvent, type ReactNode, useEffect, useId, useRef, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useTheme } from "../lib/theme";
import { NAV, type NavGroup } from "./content";
import { type IconKind, IsoIcon } from "./iso";
import { Wordmark } from "./Wordmark";

function focusLink(panel: HTMLElement | null, index: number | "first" | "last") {
  const links = Array.from(panel?.querySelectorAll<HTMLAnchorElement>("a[data-menu-item]") ?? []);
  if (!links.length) return;
  const i = index === "first" ? 0 : index === "last" ? links.length - 1 : (index + links.length) % links.length;
  links[i].focus();
}

const FEATURE_ICON: Record<string, IconKind> = { product: "bars", explore: "stack", trust: "cube" };

type MenuProps = {
  group: NavGroup;
  open: boolean;
  pendingFocus: "first" | "last" | null;
  onFocused: () => void;
  onOpen: (focus?: "first" | "last") => void;
  onClose: () => void;
};

/** A navigation dropdown using the WAI-ARIA disclosure pattern: a button that shows a panel of links. */
function MegaMenu({ group, open, pendingFocus, onFocused, onOpen, onClose }: MenuProps) {
  const panelId = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const hoverTimer = useRef<number | undefined>(undefined);
  const hoverOpenedAt = useRef(0);
  const reduce = useReducedMotion();
  const { pathname } = useLocation();
  const current = group.items.some((i) => i.to.split("#")[0] === pathname);

  useEffect(() => {
    if (open && pendingFocus) {
      focusLink(panel.current, pendingFocus);
      onFocused();
    }
  });

  const close = (returnFocus = false) => {
    window.clearTimeout(hoverTimer.current);
    onClose();
    if (returnFocus) button.current?.focus();
  };

  const hover = (next: boolean) => {
    window.clearTimeout(hoverTimer.current);
    hoverTimer.current = window.setTimeout(
      () => {
        if (next) {
          hoverOpenedAt.current = Date.now();
          onOpen();
        } else onClose();
      },
      next ? 70 : 180,
    );
  };

  const onPanelKey = (e: ReactKeyboardEvent) => {
    const links = Array.from(panel.current?.querySelectorAll("a[data-menu-item]") ?? []);
    const i = links.indexOf(document.activeElement as HTMLAnchorElement);
    const move: Record<string, number | "first" | "last"> = { ArrowDown: i + 1, ArrowUp: i - 1, Home: "first", End: "last" };
    if (e.key in move) {
      e.preventDefault();
      focusLink(panel.current, move[e.key]);
    }
  };

  return (
    <div
      className="mm"
      onPointerEnter={(e) => e.pointerType === "mouse" && hover(true)}
      onPointerLeave={(e) => e.pointerType === "mouse" && hover(false)}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) onClose();
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          e.stopPropagation();
          close(true);
        }
      }}
    >
      <button
        ref={button}
        type="button"
        className="mm__trigger"
        aria-expanded={open}
        aria-controls={panelId}
        data-current={current || undefined}
        onClick={() => {
          window.clearTimeout(hoverTimer.current);
          // A mouse user who hovered and then clicked meant "open", not "toggle closed".
          if (open && Date.now() - hoverOpenedAt.current > 400) close();
          else onOpen();
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            onOpen(e.key === "ArrowDown" ? "first" : "last");
          }
        }}
      >
        {group.label}
        <ChevronDown size={14} aria-hidden="true" className="mm__chev" />
      </button>
      <AnimatePresence>
        {open ? (
          <motion.div
            ref={panel}
            id={panelId}
            className="mm__panel"
            onKeyDown={onPanelKey}
            initial={{ opacity: 0, y: reduce ? 0 : -8, scale: reduce ? 1 : 0.985 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: reduce ? 0 : -4 }}
            transition={{ duration: reduce ? 0 : 0.18, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <ul className="mm__list">
              {group.items.map(({ to, label, hint, icon: Icon }) => (
                <li key={to}>
                  <Link to={to} className="mm__item" data-menu-item onClick={() => close()}>
                    <span className="mm__icon">
                      <Icon size={17} aria-hidden="true" />
                    </span>
                    <span>
                      <span className="mm__label">{label}</span>
                      <span className="mm__hint">{hint}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            <Link to={group.feature.to} className="mm__feature" data-menu-item onClick={() => close()}>
              <IsoIcon kind={FEATURE_ICON[group.id] ?? "cube"} size={52} />
              <span className="mm__feature-title">{group.feature.title}</span>
              <span className="mm__feature-body">{group.feature.body}</span>
              <span className="mm__feature-cta">
                {group.feature.cta} <ArrowUpRight size={14} aria-hidden="true" />
              </span>
            </Link>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

type NavbarProps = {
  /** Opens the site's Ctrl K quick jump. Omitted in the app, where Ctrl K focuses the question. */
  onOpenPalette?: () => void;
  /** App controls (question/matrix switch) shown in the bar on /workspace and /matrix. */
  app?: ReactNode;
};

/** One navbar for every page: the public site and the workspace and matrix. */
export function Navbar({ onOpenPalette, app }: NavbarProps) {
  const { theme, toggle } = useTheme();
  const location = useLocation();
  const [openId, setOpenId] = useState<string | null>(null);
  const [pendingFocus, setPendingFocus] = useState<"first" | "last" | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const nav = useRef<HTMLElement>(null);
  const drawerButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setOpenId(null);
    setDrawer(false);
  }, [location.pathname, location.hash]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!openId) return;
    const onDown = (e: PointerEvent) => {
      if (!nav.current?.contains(e.target as Node)) setOpenId(null);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [openId]);

  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setDrawer(false);
        drawerButton.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [drawer]);

  return (
    <header className={app ? "nav nav--app" : "nav"} data-scrolled={scrolled || undefined}>
      <nav ref={nav} aria-label="Main" className="nav__inner">
        <Link to="/" className="nav__brand" aria-label="RetailEdge home">
          <Wordmark />
        </Link>

        <div className="nav__menus">
          {NAV.map((group) => (
            <MegaMenu
              key={group.id}
              group={group}
              open={openId === group.id}
              pendingFocus={openId === group.id ? pendingFocus : null}
              onFocused={() => setPendingFocus(null)}
              onOpen={(focus) => {
                setOpenId(group.id);
                setPendingFocus(focus ?? null);
              }}
              onClose={() => setOpenId((id) => (id === group.id ? null : id))}
            />
          ))}
          <NavLink to="/filings" className="nav__plain">
            Filings
          </NavLink>
        </div>

        {app ? <div className="nav__app">{app}</div> : null}

        <div className="nav__actions">
          {onOpenPalette ? (
            <button type="button" className="nav__jump" onClick={onOpenPalette} aria-label="Quick jump (Ctrl K)">
              <Search size={15} aria-hidden="true" />
              <span className="nav__jump-text">Jump to…</span>
              <kbd className="kbd">Ctrl K</kbd>
            </button>
          ) : null}
          <button type="button" className="icon-btn" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
            {theme === "dark" ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
          </button>
          {app ? null : (
            <Link to="/workspace" className="btn btn--primary nav__cta">
              Open workspace
            </Link>
          )}
          <button
            ref={drawerButton}
            type="button"
            className="icon-btn nav__burger"
            aria-expanded={drawer}
            aria-controls="site-drawer"
            aria-label={drawer ? "Close menu" : "Open menu"}
            onClick={() => setDrawer((d) => !d)}
          >
            {drawer ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />}
          </button>
        </div>
      </nav>

      <AnimatePresence>
        {drawer ? (
          <motion.div
            id="site-drawer"
            className="drawer"
            data-lenis-prevent
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.18 }}
          >
            <div className="drawer__groups">
              {NAV.map((group) => (
                <section key={group.id} aria-labelledby={`drawer-${group.id}`}>
                  <h2 id={`drawer-${group.id}`} className="drawer__title">
                    {group.label}
                  </h2>
                  <ul>
                    {group.items.map(({ to, label, hint, icon: Icon }) => (
                      <li key={to}>
                        <Link to={to} className="drawer__link">
                          <Icon size={18} aria-hidden="true" />
                          <span>
                            {label}
                            <span className="drawer__hint">{hint}</span>
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
            <div className="drawer__foot">
              {onOpenPalette ? (
                <button type="button" className="btn btn--ghost" onClick={onOpenPalette}>
                  <Search size={15} aria-hidden="true" /> Jump to a page
                </button>
              ) : null}
              <Link to="/workspace" className="btn btn--primary">
                Open workspace
              </Link>
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </header>
  );
}
