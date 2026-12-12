import { Link } from 'react-router-dom';
import ChecksumBox from '../components/ChecksumBox.jsx';
import PageHeader, { OnThisPage } from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { repo } from '../data/site.js';
import page from './Page.module.css';

export default function Security() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="Security"
        title="Security"
        lead="How to check that your download is genuine, how the app protects accounts, and how to report a problem."
      >
        <OnThisPage
          items={[
            { id: 'checksum', label: 'Verify the installer' },
            { id: 'unsigned', label: 'Why it is unsigned' },
            { id: 'accounts', label: 'Account protection' },
            { id: 'dependencies', label: 'Dependency audits' },
            { id: 'report', label: 'Report a problem' },
          ]}
        />
      </PageHeader>

      <Section
        id="checksum"
        eyebrow="Checksum"
        title="Verify the installer"
        lead="Download the installer only from this site or the project’s GitHub release, and compare its SHA-256 checksum before running it."
        tone="raised"
      >
        <ChecksumBox />
      </Section>

      <Section id="security-text">
        <div className={page.legal}>
          <h2 id="unsigned">Why the installer is unsigned</h2>
          <p>
            Code-signing certificates are a paid service, and this free, open-source project does
            not use one. Windows therefore shows “Windows protected your PC” and “Unknown publisher”
            when you start the installer. That is why the SHA-256 checksum is published with every
            release: if it matches, your file is exactly the one that was built and published. You
            can also read the full source code and build the app yourself (see{' '}
            <Link to="/download#source">Run from source</Link>).
          </p>

          <h2 id="accounts">How accounts are protected</h2>
          <ul>
            <li>
              <strong>Passwords are never stored.</strong> Only a salted <strong>scrypt</strong>{' '}
              hash is kept, and comparisons are constant-time.
            </li>
            <li>
              <strong>Lockout.</strong> After 5 wrong passwords, the account is locked for 5
              minutes.
            </li>
            <li>
              <strong>Recovery code.</strong> A one-time code is shown at sign-up; it is the only
              way to reset a forgotten password, and a new code is issued after each reset.
            </li>
            <li>
              <strong>“Remember me”.</strong> A random token keeps you signed in for 30 days. The
              database stores only its SHA-256 digest, and the token file is encrypted with{' '}
              <strong>Windows DPAPI</strong> for your Windows account, so a copied file does not
              work for another user or on another computer.
            </li>
            <li>
              <strong>Google sign-in</strong> uses OAuth 2.0 for desktop apps with PKCE; the app
              never sees your Google password.
            </li>
            <li>
              <strong>Private history.</strong> Each account sees only its own runs. All data stays
              on your PC; the app has no servers.
            </li>
            <li>The database is accessed with parameterized SQL queries only.</li>
          </ul>

          <h2 id="dependencies">Dependency audits and testing</h2>
          <ul>
            <li>
              Before every build, <code>pip-audit</code> checks every installed Python library
              against the public vulnerability database and stops the build if one is affected.
            </li>
            <li>
              Every build runs the app’s own <code>--self-test</code> (all 7 algorithms, every page,
              PDF and CSV export, token encryption) before the installer is made.
            </li>
            <li>
              414 automated tests run against the source, including regression tests for every bug
              found during quality assurance.
            </li>
            <li>
              This website loads no third-party scripts and sends a strict Content-Security-Policy.
            </li>
          </ul>

          <h2 id="report">Report a problem</h2>
          <p>
            Found a bug or a security issue? Open an issue at{' '}
            <a href={repo.issues}>
              github.com/{repo.owner}/{repo.name}/issues
            </a>
            . Describe what happened and how to reproduce it, but do not include passwords, recovery
            codes or other personal data.
          </p>
        </div>
      </Section>
    </>
  );
}
