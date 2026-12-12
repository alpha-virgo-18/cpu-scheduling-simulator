import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import ChecksumBox from '../components/ChecksumBox.jsx';
import CopyButton from '../components/CopyButton.jsx';
import DownloadButton from '../components/DownloadButton.jsx';
import DownloadStarted from '../components/DownloadStarted.jsx';
import InstallSteps from '../components/InstallSteps.jsx';
import Notice from '../components/Notice.jsx';
import { LogoMark } from '../components/Brand.jsx';
import { OnThisPage } from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import TechLogo from '../components/TechLogo.jsx';
import {
  formatDate,
  formatSize,
  latest,
  paths,
  product,
  releasePageUrl,
  repo,
  requirements,
  sourceSteps,
  uninstallSteps,
} from '../data/site.js';
import styles from './Download.module.css';

const sections = [
  { id: 'verify', label: 'Verify the download' },
  { id: 'requirements', label: 'System requirements' },
  { id: 'install', label: 'Install' },
  { id: 'uninstall', label: 'Update and uninstall' },
  { id: 'source', label: 'Run from source' },
];

export default function Download() {
  return (
    <>
      <Seo />
      <section className={styles.hero} aria-labelledby="download-title">
        <div className={`container ${styles.heroGrid}`}>
          <div className={`${styles.heroMain} reveal`}>
            <div className={styles.titleRow}>
              <LogoMark size={64} />
              <div>
                <h1 id="download-title" className={styles.title}>
                  Download {product.name}
                </h1>
                <p className={styles.subtitle}>
                  <TechLogo name="windows" size={16} /> For Windows 10 and 11 (64-bit)
                </p>
              </div>
            </div>
            <p className="lead">
              A free, per-user installer: no administrator rights, no Python, no account required.
              The download comes straight from the project’s GitHub release.
            </p>
            <div className={styles.cta}>
              <DownloadButton />
            </div>
            <DownloadStarted variant="inline" />
          </div>

          <aside className={styles.facts} aria-label="Release details">
            <h2 className={styles.factsTitle}>Release details</h2>
            <dl className={styles.factList}>
              <div>
                <dt>Version</dt>
                <dd>{latest.version}</dd>
              </div>
              <div>
                <dt>Released</dt>
                <dd>
                  <time dateTime={latest.date}>{formatDate(latest.date)}</time>
                </dd>
              </div>
              <div>
                <dt>File</dt>
                <dd className={styles.file}>{latest.fileName}</dd>
              </div>
              <div>
                <dt>Size</dt>
                <dd>
                  {formatSize(latest.sizeBytes)}{' '}
                  <span className="muted">({latest.sizeBytes.toLocaleString('en-US')} bytes)</span>
                </dd>
              </div>
              <div>
                <dt>Licence</dt>
                <dd>
                  <Link to="/license">MIT</Link> — free and open source
                </dd>
              </div>
            </dl>
            <p className={styles.factLinks}>
              <Link to="/changelog">What’s new</Link>
              <a href={releasePageUrl()}>
                Release on GitHub <ExternalLink size={14} aria-hidden="true" />
              </a>
            </p>
          </aside>
        </div>
        <div className={`container ${styles.toc}`}>
          <OnThisPage items={sections} />
        </div>
      </section>

      <section className={styles.noticeWrap} aria-label="About this simulator">
        <div className="container">
          <Notice title="Before you install">{product.honesty}</Notice>
        </div>
      </section>

      <Section
        id="verify"
        eyebrow="Checksum"
        title="Verify the download"
        lead="The installer is not code-signed, so check that your copy is exactly the published file. If the SHA-256 matches, the file was not changed or damaged."
        tone="raised"
      >
        <ChecksumBox />
      </Section>

      <Section id="requirements" eyebrow="Requirements" title="System requirements">
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">System requirements</caption>
            <tbody>
              {requirements.map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  <td>{row.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="install"
        eyebrow="Install"
        title="Install in three steps"
        lead={`The program goes to ${paths.program}, with a Start-menu entry and an uninstaller.`}
        tone="subtle"
      >
        <InstallSteps />
        <div className={styles.smartscreen}>
          <h3>About the “Windows protected your PC” message</h3>
          <p>
            Microsoft Defender SmartScreen warns about programs whose publisher it does not know
            yet. Because the installer is not code-signed, select <strong>More info</strong> and
            then <strong>Run anyway</strong>. Check the SHA-256 above first if you want to be sure
            the file is genuine. <Link to="/security#unsigned">Why it is unsigned</Link>.
          </p>
        </div>
      </Section>

      <Section id="uninstall" eyebrow="Maintenance" title="Update and uninstall">
        <div className={styles.twoCol}>
          <div className={`card ${styles.cardPad}`}>
            <h3 className={styles.cardTitle}>Update</h3>
            <p className={styles.cardText}>
              Download the newer installer from this page and run it. It replaces the program and
              keeps your accounts, settings and history.
            </p>
          </div>
          <div className={`card ${styles.cardPad}`}>
            <h3 className={styles.cardTitle}>Uninstall</h3>
            <ol className={styles.list}>
              {uninstallSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </div>
        </div>
      </Section>

      <Section
        id="source"
        eyebrow="For developers"
        title="Run from source"
        lead="Prefer to read the code first? The full source is on GitHub under the MIT licence."
        tone="raised"
      >
        <ol className={styles.sourceSteps}>
          {sourceSteps.map((step, index) => (
            <li key={step.text}>
              <span className={styles.sourceNumber} aria-hidden="true">
                {index + 1}
              </span>
              <div className={styles.sourceBody}>
                <p>{step.text}</p>
                {step.code && (
                  <div className={styles.codeRow}>
                    <pre>
                      <code>{step.code}</code>
                    </pre>
                    <CopyButton text={step.code} what="Command" />
                  </div>
                )}
              </div>
            </li>
          ))}
        </ol>
        <p className={styles.sourceNote}>
          From source, the app keeps its data in the project folder. “Continue with Google” needs
          your own Google OAuth client file there (see <code>docs/GOOGLE_SIGN_IN_SETUP.md</code> in
          the repository); local accounts and guest mode work without it.{' '}
          <a href={repo.url}>Browse the repository</a>.
        </p>
      </Section>
    </>
  );
}
