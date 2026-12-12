import { ExternalLink, GraduationCap, MapPin } from 'lucide-react';
import PageHeader from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import TechLogo from '../components/TechLogo.jsx';
import { profile } from '../data/developer-profile.js';
import { developer, repo, technologies } from '../data/site.js';
import styles from './Developer.module.css';

function TechList({ items }) {
  return (
    <ul className={styles.techGrid}>
      {items.map((tech) => (
        <li key={tech.name} className={styles.tech}>
          <span className={styles.techLogo}>
            {tech.logo ? (
              <TechLogo name={tech.logo} size={34} />
            ) : (
              <span className={styles.techMonogram} aria-hidden="true">
                {tech.name.slice(0, 2)}
              </span>
            )}
          </span>
          <span>
            <span className={styles.techName}>{tech.name}</span>
            <span className={styles.techRole}>{tech.role}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function Developer() {
  return (
    <>
      <Seo />
      <PageHeader eyebrow="Developer" title="Who built it" />

      <Section id="profile" tone="raised">
        <h2 id="profile-title" className="visually-hidden">
          Profile
        </h2>
        <div className={styles.profile}>
          <div className={styles.avatar} aria-hidden="true">
            {developer.initials}
          </div>
          <div className={styles.info}>
            <p className={styles.name}>{developer.name}</p>
            <ul className={styles.facts}>
              <li>
                <GraduationCap size={18} aria-hidden="true" />
                {developer.degree}, {profile.semester}
              </li>
              <li>
                <MapPin size={18} aria-hidden="true" />
                {developer.university}
              </li>
            </ul>
            <div className={styles.bio}>
              {profile.bio.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))}
            </div>
            <div className={styles.links}>
              <a
                className={`btn ${styles.social}`}
                href={developer.github}
                target="_blank"
                rel="noopener noreferrer"
              >
                <TechLogo name="github" size={20} />
                GitHub
                <span className="visually-hidden">
                  {' '}
                  profile of {developer.name} (opens in a new tab)
                </span>
                <ExternalLink size={14} aria-hidden="true" />
              </a>
              <a
                className={`btn ${styles.social}`}
                href={developer.linkedin}
                target="_blank"
                rel="noopener noreferrer"
              >
                <TechLogo name="linkedin" size={20} />
                LinkedIn
                <span className="visually-hidden">
                  {' '}
                  profile of {developer.name} (opens in a new tab)
                </span>
                <ExternalLink size={14} aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>
      </Section>

      <Section
        id="technologies"
        eyebrow="Technologies"
        title="Built with"
        lead="Open-source tools, chosen so the app runs entirely on your PC."
      >
        <h3 className={styles.techHeading}>The desktop app</h3>
        <TechList items={technologies.app} />
        <h3 className={styles.techHeading}>This website</h3>
        <TechList items={technologies.website} />
        <p className={styles.note}>
          Source code for both:{' '}
          <a href={repo.url}>
            github.com/{repo.owner}/{repo.name}
          </a>
          . Product names and logos are trademarks of their respective owners.
        </p>
      </Section>
    </>
  );
}
