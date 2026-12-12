import { Info } from 'lucide-react';
import { product } from '../data/site.js';
import styles from './Notice.module.css';

/** The educational-simulation notice shown on the home page, the download page and footer. */
export default function Notice({ title = 'An educational simulator', children, compact = false }) {
  return (
    <aside
      className={`${styles.notice} ${compact ? styles.compact : ''}`}
      aria-label="Educational simulation notice"
      data-testid="honesty-notice"
    >
      <Info size={compact ? 18 : 22} className={styles.icon} aria-hidden="true" />
      <div>
        {!compact && <p className={styles.title}>{title}</p>}
        <p className={styles.text}>{children ?? product.honesty}</p>
      </div>
    </aside>
  );
}
