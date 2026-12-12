import { screenshots } from '../data/site.js';
import { useTheme } from '../lib/theme.jsx';
import smallLogo from '../assets/brand/logo.svg';
import styles from './Screenshot.module.css';

export const SHOT_WIDTH = 1080;
export const SHOT_HEIGHT = 675;

/** A real app screenshot as WebP (with PNG fallback) at 1x and 2x. Follows the site theme. */
export function Screenshot({
  name,
  theme,
  alt,
  eager = false,
  sizes = '(min-width: 1200px) 1080px, 100vw',
  className = '',
}) {
  const { theme: siteTheme } = useTheme();
  const variant = theme ?? siteTheme;
  const base = `/screenshots/${variant}_${name}`;
  return (
    <picture className={className}>
      <source
        type="image/webp"
        srcSet={`${base}-1x.webp ${SHOT_WIDTH}w, ${base}-2x.webp ${SHOT_WIDTH * 2}w`}
        sizes={sizes}
      />
      <img
        src={`${base}-1x.png`}
        srcSet={`${base}-1x.png ${SHOT_WIDTH}w, ${base}-2x.png ${SHOT_WIDTH * 2}w`}
        sizes={sizes}
        width={SHOT_WIDTH}
        height={SHOT_HEIGHT}
        alt={alt ?? screenshots[name] ?? ''}
        loading={eager ? 'eager' : 'lazy'}
        fetchPriority={eager ? 'high' : undefined}
        decoding={eager ? 'sync' : 'async'}
        className={styles.image}
      />
    </picture>
  );
}

/** The screenshot inside a Windows 11 style window, like the app on the desktop. */
export default function WindowShot({ name, theme, alt, eager, sizes, title }) {
  const { theme: siteTheme } = useTheme();
  const variant = theme ?? siteTheme;
  return (
    <div className={`${styles.window} ${variant === 'dark' ? styles.dark : styles.light}`}>
      <div className={styles.titlebar} aria-hidden="true">
        <img src={smallLogo} width="16" height="16" alt="" className={styles.titleIcon} />
        <span className={styles.titleText}>{title ?? 'CPU Scheduling Simulator'}</span>
        <span className={styles.captions}>
          <span className={styles.min} />
          <span className={styles.max} />
          <span className={styles.close} />
        </span>
      </div>
      <Screenshot name={name} theme={variant} alt={alt} eager={eager} sizes={sizes} />
    </div>
  );
}
