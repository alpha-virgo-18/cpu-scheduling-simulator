import { CircleCheck, X } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { downloadUrl, latest } from '../data/site.js';
import { useDownload } from '../lib/download.jsx';
import styles from './DownloadStarted.module.css';

/** "Your download has started" panel: inline on the Download page, floating elsewhere. */
export default function DownloadStarted({ variant = 'inline' }) {
  const { started, dismiss } = useDownload();
  const ref = useRef(null);

  useEffect(() => {
    if (started && variant === 'inline') {
      ref.current?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
    }
  }, [started, variant]);

  if (!started) return null;
  return (
    <section
      ref={ref}
      className={`${styles.panel} ${styles[variant]}`}
      aria-labelledby="download-started-title"
      data-testid="download-started"
    >
      <div className={styles.head}>
        <CircleCheck size={22} className={styles.icon} aria-hidden="true" />
        <h2 id="download-started-title" className={styles.title} aria-live="polite">
          Your download has started
        </h2>
        <button type="button" className={styles.close} onClick={dismiss} aria-label="Close">
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <ol className={styles.steps}>
        <li>
          Open <strong>{latest.fileName}</strong> from your Downloads folder.
        </li>
        <li>
          If Windows shows “Windows protected your PC”, select <strong>More info</strong> →{' '}
          <strong>Run anyway</strong>.
        </li>
        <li>Follow the setup wizard, then start the app from the Start menu.</li>
      </ol>
      <p className={styles.foot}>
        Didn’t start? <a href={downloadUrl()}>Click here to download it again</a>.
        {variant === 'floating' ? (
          <>
            {' '}
            <Link to="/download#install" onClick={dismiss}>
              Installation help
            </Link>
          </>
        ) : (
          <>
            {' '}
            <a href="#verify">Verify the checksum</a>
          </>
        )}
      </p>
    </section>
  );
}
