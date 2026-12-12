import { ChevronDown } from 'lucide-react';
import { useId, useRef, useState } from 'react';
import styles from './Accordion.module.css';

/**
 * WAI-ARIA accordion: each header is a button (Enter / Space toggle); ↑ / ↓ move between
 * headers, Home / End jump to the first / last one.
 */
export default function Accordion({ items, headingLevel = 3, defaultOpen = [] }) {
  const baseId = useId();
  const [open, setOpen] = useState(() => new Set(defaultOpen));
  const buttons = useRef([]);
  const Heading = `h${headingLevel}`;

  const toggle = (id) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const onKeyDown = (event, index) => {
    const last = items.length - 1;
    let target = null;
    if (event.key === 'ArrowDown') target = index === last ? 0 : index + 1;
    else if (event.key === 'ArrowUp') target = index === 0 ? last : index - 1;
    else if (event.key === 'Home') target = 0;
    else if (event.key === 'End') target = last;
    if (target !== null) {
      event.preventDefault();
      buttons.current[target]?.focus();
    }
  };

  return (
    <div className={styles.accordion}>
      {items.map((item, index) => {
        const isOpen = open.has(item.id);
        const buttonId = `${baseId}-${item.id}-button`;
        const panelId = `${baseId}-${item.id}-panel`;
        return (
          <div key={item.id} className={`${styles.item} ${isOpen ? styles.open : ''}`} id={item.id}>
            <Heading className={styles.heading}>
              <button
                ref={(el) => {
                  buttons.current[index] = el;
                }}
                type="button"
                id={buttonId}
                className={styles.trigger}
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggle(item.id)}
                onKeyDown={(event) => onKeyDown(event, index)}
              >
                <span>{item.q}</span>
                <ChevronDown size={20} className={styles.chevron} aria-hidden="true" />
              </button>
            </Heading>
            <div
              id={panelId}
              role="region"
              aria-labelledby={buttonId}
              className={styles.panel}
              hidden={!isOpen}
            >
              <p>{item.a}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
