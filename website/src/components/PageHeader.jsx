import styles from './PageHeader.module.css';

export default function PageHeader({ eyebrow, title, lead, children }) {
  return (
    <header className={styles.header}>
      <div className="container">
        <div className={`${styles.inner} reveal`}>
          {eyebrow && <span className="eyebrow">{eyebrow}</span>}
          <h1 className={styles.title}>{title}</h1>
          {lead && <p className={`lead ${styles.lead}`}>{lead}</p>}
          {children && <div className={styles.extra}>{children}</div>}
        </div>
      </div>
    </header>
  );
}

/** "On this page" links to the sections below. */
export function OnThisPage({ items }) {
  return (
    <nav aria-label="On this page" className={styles.toc}>
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <a href={`#${item.id}`}>{item.label}</a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
