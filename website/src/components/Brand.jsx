import { Link } from 'react-router-dom';
import logo from '../assets/brand/logo.svg';
import { product } from '../data/site.js';
import styles from './Brand.module.css';

/** The app's own logo (assets/logo.svg from the desktop app) with the product name. */
export function LogoMark({ size = 40, className = '' }) {
  return (
    <img
      src={logo}
      width={size}
      height={size}
      alt=""
      className={`${styles.mark} ${className}`}
      decoding="async"
    />
  );
}

export default function Brand({ onNavigate }) {
  return (
    <Link
      to="/"
      className={styles.brand}
      onClick={onNavigate}
      aria-label={`${product.name} — home`}
    >
      <LogoMark size={36} />
      <span className={styles.name}>
        <span className={styles.line1}>CPU Scheduling</span>
        <span className={styles.line2}>Simulator</span>
      </span>
    </Link>
  );
}
