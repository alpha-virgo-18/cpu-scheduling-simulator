import { Download as DownloadIcon, ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { changelog, formatDate, latest, releasePageUrl, releases, repo } from '../data/site.js';
import styles from './Changelog.module.css';

const anchor = (version) => `v${version.replaceAll('.', '-')}`;

export default function Changelog() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="Changelog"
        title="Release notes"
        lead="What changed in each version of CPU Scheduling Simulator. Every release, with its installer and checksum, is also on GitHub."
      />
      <Section id="releases">
        <h2 className="visually-hidden" id="releases-title">
          Releases
        </h2>
        <ol className={styles.timeline}>
          {changelog.map((entry) => {
            const release = releases.find((r) => r.version === entry.version);
            const isLatest = entry.version === latest.version;
            return (
              <li key={entry.version} className={styles.entry} id={anchor(entry.version)}>
                <div className={styles.meta}>
                  <span className={styles.version}>v{entry.version}</span>
                  <time dateTime={entry.date} className={styles.date}>
                    {formatDate(entry.date)}
                  </time>
                  {isLatest && <span className={styles.latest}>Latest</span>}
                </div>
                <article className={styles.card} aria-labelledby={`${anchor(entry.version)}-title`}>
                  <h3 id={`${anchor(entry.version)}-title`} className={styles.title}>
                    {entry.title}
                  </h3>
                  {entry.sections.map((section) => (
                    <div key={section.heading} className={styles.group}>
                      <h4 className={styles.groupTitle}>{section.heading}</h4>
                      <ul className={styles.items}>
                        {section.items.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                  {release && (
                    <div className={styles.actions}>
                      {isLatest && (
                        <Link to="/download" className="btn btn-primary btn-sm">
                          <DownloadIcon size={16} aria-hidden="true" /> Download v{entry.version}
                        </Link>
                      )}
                      <a className="btn btn-sm" href={releasePageUrl(release)}>
                        Release on GitHub <ExternalLink size={14} aria-hidden="true" />
                      </a>
                    </div>
                  )}
                </article>
              </li>
            );
          })}
        </ol>
        <p className={styles.all}>
          All releases:{' '}
          <a href={repo.releases}>
            github.com/{repo.owner}/{repo.name}/releases
          </a>
        </p>
      </Section>
    </>
  );
}
