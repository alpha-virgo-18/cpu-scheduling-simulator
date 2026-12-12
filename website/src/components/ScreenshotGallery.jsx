import { ChevronLeft, ChevronRight, Maximize2, X } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { screenshots } from '../data/site.js';
import { useTheme } from '../lib/theme.jsx';
import { Screenshot } from './Screenshot.jsx';
import styles from './ScreenshotGallery.module.css';

/**
 * Grid of screenshots; each opens a lightbox (a modal <dialog>: focus stays inside,
 * Esc closes, ← / → move between images).
 */
export default function ScreenshotGallery({ items }) {
  const { theme } = useTheme();
  const dialogRef = useRef(null);
  const openerRef = useRef(null);
  const [index, setIndex] = useState(null);
  const open = index !== null;

  const show = (i, event) => {
    openerRef.current = event.currentTarget;
    setIndex(i);
  };

  const close = useCallback(() => setIndex(null), []);
  const step = useCallback(
    (delta) => setIndex((i) => (i === null ? i : (i + delta + items.length) % items.length)),
    [items.length],
  );

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      if (dialog.showModal) dialog.showModal();
      else dialog.setAttribute('open', '');
    } else if (!open && dialog.open) {
      if (dialog.close) dialog.close();
      else dialog.removeAttribute('open');
      openerRef.current?.focus();
    }
  }, [open]);

  const onKeyDown = (event) => {
    if (event.key === 'ArrowRight') {
      event.preventDefault();
      step(1);
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      step(-1);
    }
  };

  const current = open ? items[index] : null;

  return (
    <>
      <ul className={styles.grid}>
        {items.map((item, i) => (
          <li key={item.name}>
            <figure className={styles.figure}>
              <button
                type="button"
                className={styles.thumb}
                onClick={(event) => show(i, event)}
                aria-label={`Enlarge screenshot: ${item.caption}`}
              >
                <Screenshot
                  name={item.name}
                  theme={theme}
                  sizes="(min-width: 1024px) 360px, (min-width: 640px) 50vw, 100vw"
                />
                <span className={styles.zoom} aria-hidden="true">
                  <Maximize2 size={16} />
                </span>
              </button>
              <figcaption className={styles.caption}>{item.caption}</figcaption>
            </figure>
          </li>
        ))}
      </ul>

      <dialog
        ref={dialogRef}
        className={styles.dialog}
        aria-label={current ? `Screenshot: ${current.caption}` : 'Screenshot'}
        onClose={close}
        onCancel={close}
        onKeyDown={onKeyDown}
        onClick={(event) => {
          if (event.target === dialogRef.current) close();
        }}
      >
        {current && (
          <div className={styles.viewer}>
            <div className={styles.toolbar}>
              <p className={styles.counter}>
                {index + 1} / {items.length} · {current.caption}
              </p>
              <button type="button" className={styles.iconBtn} onClick={close} aria-label="Close">
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <div className={styles.stage}>
              <Screenshot
                name={current.name}
                theme={theme}
                eager
                sizes="(min-width: 1400px) 1300px, 96vw"
                alt={screenshots[current.name] ?? current.caption}
              />
            </div>
            <div className={styles.nav}>
              <button
                type="button"
                className={`btn btn-sm ${styles.navBtn}`}
                onClick={() => step(-1)}
              >
                <ChevronLeft size={18} aria-hidden="true" /> Previous
              </button>
              <button
                type="button"
                className={`btn btn-sm ${styles.navBtn}`}
                onClick={() => step(1)}
              >
                Next <ChevronRight size={18} aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </dialog>
    </>
  );
}
