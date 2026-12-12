import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { AppIcon } from '../lib/icons.jsx';
import styles from './FeatureCard.module.css';

export default function FeatureCard({ icon, title, text, to, linkLabel }) {
  return (
    <article className={styles.card}>
      <span className={styles.icon} aria-hidden="true">
        <AppIcon name={icon} size={22} strokeWidth={1.9} />
      </span>
      <h3 className={styles.title}>{title}</h3>
      <p className={styles.text}>{text}</p>
      {to && (
        <Link to={to} className={styles.link}>
          {linkLabel ?? `More about ${title.toLowerCase()}`}
          <ArrowRight size={16} aria-hidden="true" />
        </Link>
      )}
    </article>
  );
}
