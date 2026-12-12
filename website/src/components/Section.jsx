import styles from './Section.module.css';

/**
 * A page section with its own heading and anchor. `tone` sets the background band so
 * neighbouring sections are clearly separated.
 */
export default function Section({
  id,
  eyebrow,
  title,
  lead,
  children,
  tone = 'plain',
  align = 'left',
  narrow = false,
  headingLevel = 2,
  className = '',
  actions,
}) {
  const Heading = `h${headingLevel}`;
  const headingId = id ? `${id}-title` : undefined;
  return (
    <section
      id={id}
      aria-labelledby={title ? headingId : undefined}
      className={`${styles.section} ${styles[tone]} ${className}`}
    >
      <div className={`container ${narrow ? 'container-narrow' : ''}`}>
        {(title || eyebrow || lead) && (
          <header className={`${styles.header} ${align === 'center' ? styles.center : ''}`}>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            {title && (
              <Heading id={headingId} className={styles.title}>
                {title}
              </Heading>
            )}
            {lead && <p className={`lead ${styles.lead}`}>{lead}</p>}
            {actions && <div className={styles.actions}>{actions}</div>}
          </header>
        )}
        {children}
      </div>
    </section>
  );
}
