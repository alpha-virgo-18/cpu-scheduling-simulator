import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import DownloadButton from '../components/DownloadButton.jsx';
import PageHeader, { OnThisPage } from '../components/PageHeader.jsx';
import WindowShot from '../components/Screenshot.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { algorithms, featureGroups } from '../data/site.js';
import styles from './Features.module.css';

export default function Features() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="Features"
        title="Everything the simulator can do"
        lead="Seven algorithms, a Gantt chart you can replay, the numbers behind every schedule and the tools to compare them fairly."
      >
        <OnThisPage
          items={[
            ...featureGroups.map((group) => ({ id: group.id, label: group.title })),
            { id: 'comparison', label: 'Algorithm comparison' },
          ]}
        />
      </PageHeader>

      {featureGroups.map((group, index) => (
        <Section
          key={group.id}
          id={group.id}
          tone={index % 2 === 0 ? 'plain' : 'raised'}
          className={styles.featureSection}
        >
          <div className={`${styles.row} ${index % 2 === 1 ? styles.reverse : ''}`}>
            <div className={styles.copy}>
              <span className="eyebrow">{String(index + 1).padStart(2, '0')}</span>
              <h2 id={`${group.id}-title`} className={styles.title}>
                {group.title}
              </h2>
              <p className={`lead ${styles.lead}`}>{group.lead}</p>
              <ul className={`check-list ${styles.bullets}`}>
                {group.bullets.map((bullet) => (
                  <li key={bullet}>{bullet}</li>
                ))}
              </ul>
            </div>
            <div className={styles.media}>
              <WindowShot
                name={group.shot}
                sizes="(min-width: 1200px) 660px, (min-width: 1024px) 55vw, 100vw"
              />
            </div>
          </div>
        </Section>
      ))}

      <Section
        id="comparison"
        eyebrow="Reference"
        title="Algorithm comparison"
        lead="The same descriptions the app shows on its algorithm cards. Ties are always broken by the algorithm’s key, then arrival time, then natural process ID order (P2 before P10)."
        tone="subtle"
      >
        <div className="table-wrap">
          <table className={`table ${styles.algoTable}`}>
            <caption className="visually-hidden">
              The seven scheduling algorithms: preemption, selection rule, tie-breaking, strengths
              and weaknesses
            </caption>
            <thead>
              <tr>
                <th scope="col">Algorithm</th>
                <th scope="col">Preemptive</th>
                <th scope="col">Selects</th>
                <th scope="col">Tie-breaking</th>
                <th scope="col">Strengths</th>
                <th scope="col">Weaknesses</th>
              </tr>
            </thead>
            <tbody>
              {algorithms.map((algo) => (
                <tr key={algo.short}>
                  <th scope="row">
                    <span className={styles.algoShort}>{algo.short}</span>
                    <span className={styles.algoName}>{algo.name}</span>
                  </th>
                  <td>
                    <span className={algo.preemptive ? styles.yes : styles.no}>
                      {algo.preemptive ? 'Yes' : 'No'}
                    </span>
                  </td>
                  <td>{algo.selects}</td>
                  <td>{algo.ties}</td>
                  <td>{algo.strengths}</td>
                  <td>{algo.weaknesses}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className={styles.tableNote}>
          Preemption happens only when the challenger is strictly better. Aging (both priority
          algorithms) improves a waiting process’s priority by one step for every <em>k</em> time
          units it has waited.
        </p>
      </Section>

      <Section
        id="try-it"
        title="See it on your own workload"
        lead="Free for Windows 10 and 11. No administrator rights, no account required."
        tone="band"
        align="center"
      >
        <DownloadButton align="center" tone="onBand" />
        <p className={styles.after}>
          <Link to="/guide">
            Read the quick-start guide <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </p>
      </Section>
    </>
  );
}
