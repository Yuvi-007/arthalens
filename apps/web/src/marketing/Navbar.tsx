import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ChevronDown, Menu, Moon, Search, Sun, X } from "lucide-react";
import { type KeyboardEvent as ReactKeyboardEvent, useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useTheme } from "../lib/theme";
import { NAV, type NavGroup } from "./content";
import { Wordmark } from "./Wordmark";

function focusItem(panel: HTMLElement | null, index: number | "first" | "last") {
  const links = Array.from(panel?.querySelectorAll<HTMLAnchorElement>("a") ?? []);
  if (!links.length) return;
  const i = index === "first" ? 0 : index === "last" ? links.length - 1 : (index + links.length) % links.length;
  links[i].focus();
}

type DropdownProps = {
  group: NavGroup;
  open: boolean;
  onOpen: (focus?: "first" | "last") => void;
  onClose: (returnFocus?: boolean) => void;
  pendingFocus: "first" | "last" | null;
  onFocused: () => void;
};

/** Disclosure-style navigation dropdown: button + list of links (WAI-ARIA disclosure navigation pattern). */
function NavDropdown({ group, open, onOpen, onClose, pendingFocus, onFocused }: DropdownProps) {
  const panelId = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const hoverTimer = useRef<number | undefined>(undefined);
  const hoverOpenedAt = useRef(0);
  const reduce = useReducedMotion();

  useEffect(() => {
    if (open && pendingFocus) {
      focusItem(panel.current, pendingFocus);
      onFocused();
    }
  });

  const close = (returnFocus = false) => {
    window.clearTimeout(hoverTimer.current);
    onClose(false);
    if (returnFocus) button.current?.focus();
  };

  const onButtonKey = (e: ReactKeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      onOpen("first");
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      onOpen("last");
    }
  };

  const onPanelKey = (e: ReactKeyboardEvent) => {
    const links = Array.from(panel.current?.querySelectorAll("a") ?? []);
    const i = links.indexOf(document.activeElement as HTMLAnchorElement);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      focusItem(panel.current, i + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      focusItem(panel.current, i - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      focusItem(panel.current, "first");
    } else if (e.key === "End") {
      e.preventDefault();
      focusItem(panel.current, "last");
    }
  };

  const hover = (next: boolean) => {
    window.clearTimeout(hoverTimer.current);
    hoverTimer.current = window.setTimeout(() => {
      if (next) {
        hoverOpenedAt.current = Date.now();
        onOpen();
      } else {
        onClose();
      }
    }, next ? 60 : 160);
  };

  return (
    <div
      className="mkt-dd"
      data-dropdown={group.id}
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
        className="mkt-dd__trigger"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => {
          window.clearTimeout(hoverTimer.current);
          // A mouse user who hovered then clicked meant "open", not "toggle closed".
          if (open && Date.now() - hoverOpenedAt.current > 400) close();
          else onOpen();
        }}
        onKeyDown={onButtonKey}
      >
        {group.label}
        <ChevronDown size={14} aria-hidden="true" className="mkt-dd__chev" />
      </button>
      <AnimatePresence>
        {open ? (
          <motion.div
            ref={panel}
            id={panelId}
            className="mkt-dd__panel"
            onKeyDown={onPanelKey}
            initial={{ opacity: 0, y: reduce ? 0 : -6, scale: reduce ? 1 : 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: reduce ? 0 : -4 }}
            transition={{ duration: reduce ? 0 : 0.16, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <ul>
              {group.items.map(({ to, label, hint, icon: Icon }) => (
                <li key={to}>
                  <Link to={to} className="mkt-dd__item" onClick={() => close()}>
                    <Icon size={18} aria-hidden="true" className="mkt-dd__icon" />
                    <span>
                      <span className="mkt-dd__label">{label}</span>
                      <span className="mkt-dd__hint">{hint}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

export function Navbar({ onOpenPalette }: { onOpenPalette: () => void }) {
  const { theme, toggle } = useTheme();
  const location = useLocation();
  const [openId, setOpenId] = useState<string | null>(null);
  const [pendingFocus, setPendingFocus] = useState<"first" | "last" | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const nav = useRef<HTMLElement>(null);

  // Close everything on navigation.
  useEffect(() => {
    setOpenId(null);
    setSheetOpen(false);
  }, [location.pathname, location.hash]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Click or tap outside closes an open dropdown.
  useEffect(() => {
    if (!openId) return;
    const onDown = (e: PointerEvent) => {
      if (!nav.current?.contains(e.target as Node)) setOpenId(null);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [openId]);

  useEffect(() => {
    if (!sheetOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setSheetOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sheetOpen]);

  return (
    <header className="mkt-nav" data-scrolled={scrolled || undefined}>
      <nav ref={nav} aria-label="Main" className="mkt-nav__inner">
        <Link to="/" className="mkt-nav__brand" aria-label="ArthaLens home">
          <Wordmark />
        </Link>

        <div className="mkt-nav__groups">
          {NAV.map((group) => (
            <NavDropdown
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
        </div>

        <div className="mkt-nav__actions">
          <button type="button" className="mkt-nav__search" onClick={onOpenPalette} aria-label="Open quick jump (Ctrl K)">
            <Search size={15} aria-hidden="true" />
            <span className="mkt-nav__search-text">Jump to</span>
            <kbd className="num">Ctrl K</kbd>
          </button>
          <button
            type="button"
            className="mkt-icon-btn"
            onClick={toggle}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            {theme === "dark" ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
          </button>
          <Link to="/workspace" className="mkt-btn mkt-btn--primary mkt-nav__cta">
            Launch app
          </Link>
          <button
            type="button"
            className="mkt-icon-btn mkt-nav__menu"
            aria-expanded={sheetOpen}
            aria-controls="mkt-sheet"
            aria-label={sheetOpen ? "Close menu" : "Open menu"}
            onClick={() => setSheetOpen((o) => !o)}
          >
            {sheetOpen ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />}
          </button>
        </div>
      </nav>

      {sheetOpen ? (
        <div id="mkt-sheet" className="mkt-sheet">
          {NAV.map((group) => (
            <section key={group.id} aria-label={group.label}>
              <h2 className="mkt-sheet__title">{group.label}</h2>
              <ul>
                {group.items.map(({ to, label, hint }) => (
                  <li key={to}>
                    <Link to={to} className="mkt-sheet__link">
                      {label}
                      <span>{hint}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          <Link to="/workspace" className="mkt-btn mkt-btn--primary">
            Launch app
          </Link>
        </div>
      ) : null}
    </header>
  );
}
