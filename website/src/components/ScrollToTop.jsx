import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

function scrollToTarget(target) {
  target.scrollIntoView({ block: 'start' });
  if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
  target.focus({ preventScroll: true });
}

/**
 * Scrolls to the top on every route change, or to the anchor when the URL has a hash.
 * Pages load lazily, so an anchor's section may appear a moment after the route changes:
 * wait for it (up to 3 s) instead of giving up.
 */
export default function ScrollToTop() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (!hash) {
      window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
      return undefined;
    }
    const id = decodeURIComponent(hash.slice(1));
    const found = document.getElementById(id);
    if (found) {
      scrollToTarget(found);
      return undefined;
    }
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
    const observer = new MutationObserver(() => {
      const target = document.getElementById(id);
      if (target) {
        observer.disconnect();
        requestAnimationFrame(() => scrollToTarget(target));
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    const timer = setTimeout(() => observer.disconnect(), 3000);
    return () => {
      observer.disconnect();
      clearTimeout(timer);
    };
  }, [pathname, hash]);

  return null;
}
