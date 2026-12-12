import { Download, Menu, X } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { nav } from '../data/site.js';
import Brand from './Brand.jsx';
import ThemeToggle from './ThemeToggle.jsx';
import styles from './Navbar.module.css';

const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function Navbar() {
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const buttonRef = useRef(null);

  const close = useCallback((restoreFocus = true) => {
    setOpen(false);
    if (restoreFocus) buttonRef.current?.focus();
  }, []);

  // Focus trap, Esc to close and no page scrolling behind the open menu.
  useEffect(() => {
    if (!open) return undefined;
    const menu = menuRef.current;
    const items = () => [...menu.querySelectorAll(FOCUSABLE)];
    items()[0]?.focus();
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        close();
        return;
      }
      if (event.key !== 'Tab') return;
      const list = items();
      const first = list[0];
      const last = list[list.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = overflow;
    };
  }, [open, close]);

  return (
    <header className={styles.header}>
      <div className={`container ${styles.bar}`}>
        <Brand />
        <nav className={styles.desktopNav} aria-label="Main">
          <ul className={styles.links}>
            {nav.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to} className={styles.link}>
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className={styles.actions}>
          <ThemeToggle />
          <Link to="/download" className={`btn btn-primary btn-sm ${styles.download}`}>
            <Download size={16} aria-hidden="true" />
            <span>Download</span>
          </Link>
          <button
            ref={buttonRef}
            type="button"
            className={styles.menuButton}
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => (open ? close() : setOpen(true))}
          >
            {open ? <X size={22} aria-hidden="true" /> : <Menu size={22} aria-hidden="true" />}
          </button>
        </div>
      </div>

      {open && (
        <div
          id="mobile-menu"
          ref={menuRef}
          className={styles.mobileMenu}
          role="dialog"
          aria-modal="true"
          aria-label="Menu"
        >
          <div className={styles.mobileHead}>
            <Brand onNavigate={() => close(false)} />
            <button
              type="button"
              className={styles.menuButton}
              onClick={() => close()}
              aria-label="Close menu"
            >
              <X size={22} aria-hidden="true" />
            </button>
          </div>
          <nav aria-label="Mobile">
            <ul className={styles.mobileLinks}>
              <li>
                <NavLink to="/" end className={styles.mobileLink} onClick={() => close(false)}>
                  Home
                </NavLink>
              </li>
              {nav.map((item) => (
                <li key={item.to}>
                  <NavLink to={item.to} className={styles.mobileLink} onClick={() => close(false)}>
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className={styles.mobileFoot}>
            <ThemeToggle />
            <Link to="/download" className="btn btn-primary" onClick={() => close(false)}>
              <Download size={18} aria-hidden="true" /> Download for Windows
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
