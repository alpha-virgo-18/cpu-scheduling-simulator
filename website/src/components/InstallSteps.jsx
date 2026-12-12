import { installSteps } from '../data/site.js';
import styles from './InstallSteps.module.css';

export default function InstallSteps({ steps = installSteps, headingLevel = 3 }) {
  const Heading = `h${headingLevel}`;
  return (
    <ol className={styles.steps}>
      {steps.map((step, index) => (
        <li key={step.title} className={styles.step}>
          <span className={styles.number} aria-hidden="true">
            {index + 1}
          </span>
          <div>
            <Heading className={styles.title}>
              <span className="visually-hidden">Step {index + 1}: </span>
              {step.title}
            </Heading>
            <p className={styles.text}>{step.text}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
